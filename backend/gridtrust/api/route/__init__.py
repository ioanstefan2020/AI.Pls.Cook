"""GET /api/route/{asset_id}?from=lon,lat (T-53, R-p1-008; CONTRACTS.md section 5, Routing)."""

import math

from fastapi import APIRouter, HTTPException, Query

from gridtrust.routing.service import plan_route

router = APIRouter(tags=["routing"])


def _parse_from(raw: str) -> tuple[float, float]:
    try:
        lon, lat = (float(v) for v in raw.split(","))
    except ValueError:
        raise HTTPException(400, "from must be 'lon,lat'") from None
    if not (math.isfinite(lon) and math.isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90):
        raise HTTPException(400, "from out of range")
    return lon, lat


@router.get("/route/{asset_id}")
def get_route(asset_id: str, from_: str | None = Query(None, alias="from")) -> dict:
    start = _parse_from(from_) if from_ is not None else None
    out = plan_route(asset_id, start)
    if out is None:
        raise HTTPException(404, f"unknown asset {asset_id}")
    return out
