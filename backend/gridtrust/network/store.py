"""The one NetworkModel the API serves, plus a hook for evidence lookups by asset.

Folder: $NETWORK_DIR if set, else (in real data mode) the active dataset in
data/lake/datasets/registry.json, else data/lake/gold/network (written by `python -m gridtrust.ingest`),

else the fixture town data/fixtures/mini.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Any

from gridtrust.contracts.network import NetworkModel, load_network

REPO = Path(__file__).resolve().parents[3]
GOLD = REPO / "data" / "lake" / "gold" / "network"
FIXTURE = REPO / "data" / "fixtures" / "mini"


def network_dir() -> Path:
    env = os.environ.get("NETWORK_DIR")
    if env:
        return Path(env) if Path(env).is_absolute() else REPO / env
    if os.environ.get("DATA_MODE", "").strip().lower() == "real":
        reg_file = REPO / "data" / "lake" / "datasets" / "registry.json"
        if reg_file.is_file():
            try:
                reg = json.loads(reg_file.read_text(encoding="utf-8"))
                act = reg.get("active")
                if act:
                    net_dir = REPO / "data" / "lake" / "datasets" / act / "network"
                    if (net_dir / "nodes.geojson").exists():
                        return net_dir
            except Exception:
                pass
    if (GOLD / "nodes.geojson").exists():
        return GOLD
    return FIXTURE


@lru_cache(maxsize=1)
def get_network() -> NetworkModel:
    return load_network(str(network_dir()))


def reload_network() -> NetworkModel:
    get_network.cache_clear()
    from gridtrust.network.zones import zones_cache_clear

    zones_cache_clear()
    return get_network()


# --- evidence hook (p2's engine registers a real one; until then the lists are empty) ----------
EvidenceLookup = Callable[[str], dict[str, list[Any]]]


def _empty(_asset_id: str) -> dict[str, list[Any]]:
    return {"observations": [], "decisions": [], "discrepancies": []}


_evidence: EvidenceLookup = _empty


def set_evidence_lookup(fn: EvidenceLookup) -> None:
    """fn(asset_id) -> {"observations": [...], "decisions": [...], "discrepancies": [...]}."""
    global _evidence
    _evidence = fn


def evidence_for(asset_id: str) -> dict[str, list[Any]]:
    out = _empty(asset_id)
    out.update(_evidence(asset_id) or {})
    return out
