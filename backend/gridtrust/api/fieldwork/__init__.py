"""Fieldwork API route under /api (R-034): GET /fieldwork?near=lon,lat."""

from __future__ import annotations

import math
from typing import Any

from fastapi import APIRouter, HTTPException

from gridtrust.fieldwork.planner import plan

router = APIRouter(tags=["fieldwork"])


def _parse_near(raw: str | None) -> tuple[float, float] | None:
    if not raw:
        return None
    parts = raw.split(",")
    if len(parts) != 2:
        raise HTTPException(422, "near must be lon,lat")
    try:
        lon, lat = float(parts[0]), float(parts[1])
    except ValueError as exc:
        raise HTTPException(422, "near must be numeric lon,lat") from exc
    if not (math.isfinite(lon) and math.isfinite(lat) and -180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
        raise HTTPException(422, "near coordinates out of range")
    return lon, lat


@router.get("/fieldwork")
def get_fieldwork(near: str | None = None) -> dict[str, Any]:
    coords = _parse_near(near)
    from gridtrust.engine.service import get_state

    state = get_state()
    return plan(state.network, state.discrepancies, state.provider, near=coords)
