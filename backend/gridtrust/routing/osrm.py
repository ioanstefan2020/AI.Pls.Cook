"""Driving route via the public OSRM demo server, with a straight-line fallback.

The demo server is non-commercial, max 1 request/s, no SLA (docs/research/imagery.md): calls are
spaced >= MIN_INTERVAL_S in-process and every successful route is cached on disk by its rounded
coordinates. Any failure (or ROUTING_OFFLINE=1 without a cache entry) gives router "straight_line".
"""

from __future__ import annotations

import threading
import time
from typing import Any

from pyproj import Geod

from gridtrust import routing

OSRM_URL = "https://router.project-osrm.org/route/v1/driving/{a};{b}?overview=full&geometries=geojson"
TIMEOUT_S = 10.0
MIN_INTERVAL_S = 1.0

GEOD = Geod(ellps="WGS84")
_lock = threading.Lock()
_last_call = 0.0
_clock = time.monotonic
_sleep = time.sleep

LonLat = tuple[float, float]


def _r(p: LonLat) -> list[float]:
    return [round(p[0], 6), round(p[1], 6)]


def straight_line(start: LonLat, end: LonLat) -> dict[str, Any]:
    _, _, dist = GEOD.inv(start[0], start[1], end[0], end[1])
    return {
        "route": {"type": "LineString", "coordinates": [_r(start), _r(end)]},
        "distance_m": round(dist, 1),
        "duration_s": None,
        "router": "straight_line",
    }


def _call(start: LonLat, end: LonLat) -> dict[str, Any]:
    global _last_call
    a, b = _r(start), _r(end)
    url = OSRM_URL.format(a=f"{a[0]},{a[1]}", b=f"{b[0]},{b[1]}")
    with _lock:
        wait = _last_call + MIN_INTERVAL_S - _clock()
        if _last_call and wait > 0:
            _sleep(wait)
        try:
            with routing.http_client(TIMEOUT_S) as c:
                r = c.get(url)
        finally:
            _last_call = _clock()
    r.raise_for_status()
    body = r.json()
    if body.get("code") != "Ok" or not body.get("routes"):
        raise ValueError(f"OSRM code {body.get('code')}")
    best = body["routes"][0]
    return {
        "route": best["geometry"],
        "distance_m": round(float(best["distance"]), 1),
        "duration_s": round(float(best["duration"])),
        "router": "osrm",
    }


def route(start: LonLat, end: LonLat) -> tuple[dict[str, Any], list[str]]:
    """(route dict, warnings). Route dict keys: route, distance_m, duration_s, router."""
    path = routing.key("osrm", [_r(start), _r(end)])
    cached = routing.read_cache(path)
    if cached is not None:
        return cached, []
    if routing.offline():
        return straight_line(start, end), ["route: offline and no cached route; straight line"]
    try:
        out = _call(start, end)
    except Exception as exc:  # noqa: BLE001 - any failure falls back to the straight line
        return straight_line(start, end), [f"route: OSRM failed ({type(exc).__name__}); straight line"]
    routing.write_cache(path, out)
    return out, []
