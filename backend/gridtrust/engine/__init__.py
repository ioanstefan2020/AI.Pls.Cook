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
    return {
        "n_observations": len(state.observations),
        "n_discrepancies": len(state.discrepancies),
        "by_kind": dict(Counter(d.kind for d in state.discrepancies)),
        "assets_changed": res["assets_changed"],
        "zones": state.provider.zone_trust(),
    }
