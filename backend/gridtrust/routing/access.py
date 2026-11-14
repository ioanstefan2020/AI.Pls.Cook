"""Nearest road access point to an asset, in EPSG:3844 metres (gridtrust-rules 6).

Only drivable classes count (a crew arrives by van); motorway/trunk (no stopping), footway, path,
steps, cycleway etc. are skipped. If a tile has no drivable road at all, any highway is used.
"""

from __future__ import annotations

from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points

from gridtrust.routing.roads import Road

DRIVABLE = frozenset(
    {
        "primary",
        "primary_link",
        "secondary",
        "secondary_link",
        "tertiary",
        "tertiary_link",
        "unclassified",
        "residential",
        "living_street",
        "service",
        "track",
        "road",
    }
)

_TO_M = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True)
_TO_DEG = Transformer.from_crs("EPSG:3844", "EPSG:4326", always_xy=True)


def nearest_access(lon: float, lat: float, roads: list[Road]) -> tuple[float, float, float] | None:
    """(lon, lat, distance_m) of the nearest point on a drivable road; None when there are no roads."""
    cands = [r for r in roads if r["highway"] in DRIVABLE] or roads
    if not cands:
        return None
    p = Point(_TO_M.transform(lon, lat))
    best: tuple[float, Point] | None = None
    for r in cands:
        xs, ys = _TO_M.transform([c[0] for c in r["coords"]], [c[1] for c in r["coords"]])
        q = nearest_points(LineString(list(zip(xs, ys, strict=True))), p)[0]
        d = q.distance(p)
        if best is None or d < best[0]:
            best = (d, q)
    assert best is not None
    alon, alat = _TO_DEG.transform(best[1].x, best[1].y)
    return alon, alat, best[0]
