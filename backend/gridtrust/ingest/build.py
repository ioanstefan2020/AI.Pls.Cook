"""Build the gold network folder: fixture town, PPC sample, or both overlaid (D-28) (T-10, R-004)."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from gridtrust.ingest.sample import ingest_kml
from gridtrust.ingest.writer import SPEC_COLUMNS, write_network

REPO = Path(__file__).resolve().parents[3]
MODES = ("fixture", "sample", "overlay")


def repo_path(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else REPO / p


def _merge_fixture(fixture: Path, out: Path) -> None:
    """Put the fixture town's features and spec rows in front of what is already in out (ids untouched)."""
    out.mkdir(parents=True, exist_ok=True)
    for name in ("nodes", "edges", "clients"):
        feats = []
        for src in (fixture / f"{name}.geojson", out / f"{name}.geojson"):
            if src.exists():
                feats += json.loads(src.read_text(encoding="utf-8")).get("features", [])
        fc = {"type": "FeatureCollection", "features": feats}
        (out / f"{name}.geojson").write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")
    rows = []
    for src in (fixture / "techspec.csv", out / "techspec.csv"):
        if src.exists():
            with src.open(encoding="utf-8") as fh:
                rows += list(csv.DictReader(fh))
    with (out / "techspec.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SPEC_COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def build_network(
    data_mode: str,
    sample_path: str | Path | None,
    fixture_dir: str | Path = "data/fixtures/mini",
    out_dir: str | Path = "data/lake/gold/network",
    mapping_path: str | Path = "config/sample_mapping.yaml",
    seed: int = 42,
) -> str:
    """Write the network folder; returns the mode actually used."""
    if data_mode not in MODES:
        raise ValueError(f"data_mode must be one of {MODES}, got {data_mode!r}")
    fixture, out = repo_path(fixture_dir), repo_path(out_dir).resolve()
    sample = repo_path(sample_path) if sample_path else None
    if data_mode != "fixture" and (sample is None or not sample.exists()):
        if data_mode == "sample":
            raise FileNotFoundError(f"sample not found: {sample}")
        print(f"WARNING: sample {sample} not found: falling back to DATA_MODE=fixture (fixture town only)")
        data_mode = "fixture"
    # Real data rule: sample-derived files only under data/lake (gitignored) or outside the repo.
    lake = (REPO / "data" / "lake").resolve()
    if data_mode != "fixture" and out.is_relative_to(REPO) and not out.is_relative_to(lake):
        raise ValueError(f"refusing to write sample-derived data inside the repo outside data/lake: {out}")
    for name in ("nodes.geojson", "edges.geojson", "clients.geojson", "techspec.csv"):
        (out / name).unlink(missing_ok=True)
    if data_mode == "fixture":
        _merge_fixture(fixture, out)
    else:
        write_network(out, ingest_kml(sample, repo_path(mapping_path), seed=seed))
        if data_mode == "overlay":
            _merge_fixture(fixture, out)
    return data_mode


def counts(folder: str | Path) -> dict[str, Counter]:
    folder = Path(folder)
    feats = {
        n: json.loads((folder / f"{n}.geojson").read_text(encoding="utf-8"))["features"]
        for n in ("nodes", "edges", "clients")
    }
    with (folder / "techspec.csv").open(encoding="utf-8") as fh:
        n_specs = sum(1 for _ in csv.DictReader(fh))
    return {
        "nodes": Counter(f["properties"]["kind"] for f in feats["nodes"]),
        "edges": Counter(f["properties"]["kind"] for f in feats["edges"]),
        "other": Counter({"clients": len(feats["clients"]), "techspecs": n_specs}),
    }
