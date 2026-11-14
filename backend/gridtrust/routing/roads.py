"""OSM road network around a point, from Overpass, cached per tile.

Tiles instead of the config area bbox: the active network may lie outside the demo area (the fixture
town is in Bucharest, the PPC sample near 26.06,44.28), so roads are fetched for the 0.01 deg tile
that holds the asset, expanded by MARGIN_DEG (~330 m) on every side. One Overpass call per tile, ever.
"""

from __future__ import annotations

import math
import os
import time
from typing import Any

from gridtrust import routing

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
TILE_DEG = 0.01
MARGIN_DEG = 0.003
TIMEOUT_S = float(os.environ.get("OVERPASS_TIMEOUT_S", "6"))  # live clicks must not hang; make roads uses 25
RETRY_AFTER_S = 300.0  # after a failure, do not hit Overpass again for this tile (a request would block 25 s)

Road = dict[str, Any]  # {"id": int, "highway": str, "coords": [[lon, lat], ...]}

_memo: dict[tuple[float, ...], list[Road]] = {}
_failed: dict[tuple[float, ...], float] = {}
_clock = time.monotonic


def clear_memo() -> None:
    _memo.clear()
    _failed.clear()


def overpass_url() -> str:
    return os.environ.get("OVERPASS_URL", "").strip() or OVERPASS_URL


def tile_bbox(lon: float, lat: float) -> tuple[float, float, float, float]:
    i, j = math.floor(lon / TILE_DEG), math.floor(lat / TILE_DEG)
    return (
        round(i * TILE_DEG - MARGIN_DEG, 4),
        round(j * TILE_DEG - MARGIN_DEG, 4),
        round((i + 1) * TILE_DEG + MARGIN_DEG, 4),
        round((j + 1) * TILE_DEG + MARGIN_DEG, 4),
    )


def _fetch(bbox: tuple[float, float, float, float]) -> list[Road]:
    minx, miny, maxx, maxy = bbox
    query = f'[out:json][timeout:25];way["highway"]({miny},{minx},{maxy},{maxx});out geom;'
    with routing.http_client(TIMEOUT_S) as c:
        r = c.post(overpass_url(), data={"data": query})
        r.raise_for_status()
        body = r.json()
        elements = body.get("elements", [])
    if not elements and "error" in str(body.get("remark", "")).lower():
        raise RuntimeError(f"Overpass remark: {body['remark']}")  # partial/failed answer: never cache it
    out: list[Road] = []
    for el in elements:
        geom = el.get("geometry") or []
        if el.get("type") != "way" or len(geom) < 2:
            continue
        out.append(
            {
                "id": el.get("id"),
                "highway": (el.get("tags") or {}).get("highway", ""),
                "coords": [[p["lon"], p["lat"]] for p in geom],
            }
        )
    return out


def load_roads(bbox: tuple[float, float, float, float]) -> tuple[list[Road], list[str]]:
    """Roads in bbox from memo, disk cache or Overpass (unless offline). Returns (roads, warnings)."""
    if bbox in _memo:
        return _memo[bbox], []
    path = routing.key("roads", list(bbox))
    cached = routing.read_cache(path)
    if cached is not None:
        _memo[bbox] = cached
        return cached, []
    if routing.offline():
        return [], ["roads: offline and no cached road network for this area; access point = asset position"]
    if bbox in _failed and _clock() - _failed[bbox] < RETRY_AFTER_S:
        return [], ["roads: Overpass failed recently; access point = asset position"]
    try:
        ways = _fetch(bbox)
    except Exception as exc:  # noqa: BLE001 - any network/parse failure means: no roads
        _failed[bbox] = _clock()
        return [], [f"roads: Overpass failed ({type(exc).__name__}); access point = asset position"]
    routing.write_cache(path, ways)
    _memo[bbox] = ways
    return ways, []
