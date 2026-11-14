"""GIS dataset registry: store uploads, switch the active NetworkModel (T-51, R-p1-002, CONTRACTS.md 5).

Layout (gitignored lake; real data never in git): $GIS_DATASETS_DIR or data/lake/datasets/
  registry.json                      {"active": id|null, "items": [...]}
  <dataset_id>/source/<file>         the upload as received
  <dataset_id>/network/              contract folder (ingest.writer.write_network)
Activating points gridtrust.network.store at <dataset_id>/network via NETWORK_DIR and rebuilds the engine.
"""

from __future__ import annotations

import json
import os
import shutil
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from xml.etree.ElementTree import ParseError

from gridtrust.gisio.parse import parse_upload
from gridtrust.ingest.writer import write_network
from gridtrust.network import store

REPO = Path(__file__).resolve().parents[3]
MAX_BYTES = 50 * 1024 * 1024
ROLES = ("legacy", "observed", "reference")
EXTS = (".kmz", ".kml", ".geojson")


class DatasetError(Exception):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status, self.detail = status, detail


def root() -> Path:
    return Path(os.environ.get("GIS_DATASETS_DIR") or REPO / "data" / "lake" / "datasets")


def load_registry() -> dict[str, Any]:
    p = root() / "registry.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"active": None, "items": []}


def _save(reg: dict[str, Any]) -> None:
    root().mkdir(parents=True, exist_ok=True)
    tmp = root() / "registry.json.tmp"
    tmp.write_text(json.dumps(reg, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(root() / "registry.json")


def add_dataset(filename: str, data: bytes, name: str | None, role: str) -> dict[str, Any]:
    fname = Path(filename or "").name
    if not fname.lower().endswith(EXTS):
        raise DatasetError(400, f"unsupported file type {fname!r}: use one of {', '.join(EXTS)}")
    if role not in ROLES:
        raise DatasetError(400, f"role must be one of {', '.join(ROLES)}")
    if len(data) > MAX_BYTES:
        raise DatasetError(413, f"file larger than {MAX_BYTES // (1024 * 1024)} MB")
    reg = load_registry()
    n = 1 + sum(1 for it in reg["items"] if it["role"] == role)
    ds_id = f"ds-{role}-{n:02d}"
    folder = root() / ds_id
    shutil.rmtree(folder, ignore_errors=True)
    (folder / "source").mkdir(parents=True)
    src = folder / "source" / fname
    src.write_bytes(data)
    try:
        parts, warnings = parse_upload(fname, data, src)
    except (ValueError, KeyError, TypeError, IndexError, ParseError, zipfile.BadZipFile) as exc:
        shutil.rmtree(folder, ignore_errors=True)
        raise DatasetError(400, f"{fname} is not valid {Path(fname).suffix[1:]}: {exc}") from exc
    write_network(folder / "network", parts)
    item = {
        "dataset_id": ds_id,
        "name": name or Path(fname).stem,
        "role": role,
        "n_nodes": len(parts["nodes"]),
        "n_edges": len(parts["edges"]),
        "uploaded_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source_file": fname,
        "warnings": warnings,
    }
    reg["items"].append(item)
    _save(reg)
    return {k: item[k] for k in ("dataset_id", "name", "n_nodes", "n_edges", "warnings")}


def _point_store(ds_id: str) -> None:
    os.environ["NETWORK_DIR"] = str(root() / ds_id / "network")
    store.reload_network()


def activate(ds_id: str) -> dict[str, Any]:
    reg = load_registry()
    if not any(it["dataset_id"] == ds_id for it in reg["items"]):
        raise DatasetError(404, f"unknown dataset {ds_id}")
    _point_store(ds_id)
    reg["active"] = ds_id
    _save(reg)
    from gridtrust.engine import service  # late: the engine imports the database layer

    t0 = time.perf_counter()
    out: dict[str, Any] = {"active": ds_id, "rebuild_ms": 0, "open_discrepancies": None, "warnings": []}
    try:
        service.reset_state()  # the old provider knows only the old dataset's ids (rebuild indexes them)
        service.rebuild()
        out["open_discrepancies"] = sum(1 for d in service.get_state().discrepancies if d.status == "open")
    except Exception as exc:  # noqa: BLE001 - no database: the network still switches
        out["warnings"].append(f"engine rebuild failed ({type(exc).__name__}: {exc}); trust not recomputed")
    out["rebuild_ms"] = int((time.perf_counter() - t0) * 1000)
    return out


def restore_active() -> str | None:
    """After a restart: point the store at the persisted active dataset (if its folder still exists)."""
    ds_id = load_registry().get("active")
    if not ds_id or not (root() / ds_id / "network" / "nodes.geojson").exists():
        return None
    _point_store(ds_id)
    return ds_id
