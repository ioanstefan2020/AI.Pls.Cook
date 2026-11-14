"""Trust engine: matching, discrepancies, fusion, reliability (MASTER-PLAN section 8 + 8.1)."""

from __future__ import annotations

from collections import Counter
from typing import Any

from gridtrust.engine.imagery import (
    build_imagery_observations,
    sync_imagery_observations,
)

__all__ = ["build_imagery_observations", "run_all", "sync_imagery_observations"]


def run_all(database: str | None = None) -> dict[str, Any]:
    """Rebuild engine state (match, discrepancies, trust, snapshot) and return a JSON-able summary."""
    from gridtrust.engine import service

    res = service.rebuild(database=database)
    state = service.get_state(database=database)
    zones = state.provider.zone_trust()
    if not zones and state.network.nodes():
        from gridtrust.engine.trust import band_for

        zt = state.provider.trust_for([n.id for n in state.network.nodes()])
        scores = [t.score for t in zt.values() if t.score is not None]
        avg_score = round(sum(scores) / len(scores), 1) if scores else None
        cov = max((t.coverage for t in zt.values()), default=0)
        cfg = state.provider.cfg
        band = band_for(avg_score, cfg) if avg_score is not None else "grey"
        weakest = min(zt.values(), key=lambda t: t.score).asset_id if zt else None
        zones = {
            _area_zone_id(): {
                "trust": avg_score,
                "coverage": cov,
                "band": band,
                "weakest_asset_id": weakest,
            }
        }
    return {
        "n_observations": len(state.observations),
        "n_discrepancies": len(state.discrepancies),
        "by_kind": dict(Counter(d.kind for d in state.discrepancies)),
        "assets_changed": res["assets_changed"],
        "zones": zones,
    }


def _area_zone_id() -> str:
    """One zone for a network without transformer zones (e.g. a point-only legacy file): the demo area."""
    from gridtrust.api.config import area

    return "Z-" + str(area()["name"]).replace(" ", "-")
