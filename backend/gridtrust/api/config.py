"""GET /api/config (T-50, CONTRACTS.md section 5): what the UI needs to start on real data.

Secrets policy (D-46): MAPILLARY_TOKEN never leaves the server; only whether it is set. The only key sent
to the browser is GOOGLE_MAPS_API_KEY, which must be a browser key restricted by HTTP referrer (Maps Embed).
"""

import os

from fastapi import APIRouter

router = APIRouter(tags=["config"])

# Demo area (D-51): PPC PTAB 7812 bbox; depot = the PT. Override with AREA_NAME / AREA_BBOX / DEPOT env.
AREA_NAME = "PTAB 7812"
AREA_BBOX = [26.0597, 44.2753, 26.0694, 44.2858]
DEPOT = {"lon": 26.0651, "lat": 44.2807}


def _env(name: str) -> str | None:
    v = os.environ.get(name, "").strip()
    return v or None


def _floats(raw: str | None, n: int) -> list[float] | None:
    if not raw:
        return None
    try:
        vals = [float(x) for x in raw.split(",")]
    except ValueError:
        return None
    return vals if len(vals) == n else None


def area() -> dict:
    return {"name": _env("AREA_NAME") or AREA_NAME, "bbox": _floats(_env("AREA_BBOX"), 4) or AREA_BBOX}


def depot() -> dict:
    d = _floats(_env("DEPOT"), 2)
    return {"lon": d[0], "lat": d[1]} if d else dict(DEPOT)


def street_view_mode(embed_key: str | None) -> str:
    """embed needs a key (D-50); link is the fallback. STREET_VIEW_MODE=link forces the fallback."""
    if _env("STREET_VIEW_MODE") == "link" or not embed_key:
        return "link"
    return "embed"


@router.get("/config")
def get_config() -> dict:
    embed_key = _env("GOOGLE_MAPS_API_KEY")
    mapillary = _env("MAPILLARY_TOKEN") is not None
    return {
        "data_mode": (_env("DATA_MODE") or "fixture").lower(),
        "area": area(),
        "maps_embed_key": embed_key,
        "mapillary_enabled": mapillary,
        "street_view_mode": street_view_mode(embed_key),
        "depot": depot(),
        "keys": {"mapillary_token_set": mapillary, "google_maps_key_set": embed_key is not None},
    }
