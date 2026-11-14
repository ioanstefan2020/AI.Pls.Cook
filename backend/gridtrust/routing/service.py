"""plan_route(asset_id, start): the /api/route response (CONTRACTS.md section 5, Routing)."""

from __future__ import annotations

from typing import Any

from pyproj import Transformer
from shapely.geometry import LineString

from gridtrust.api.config import area
from gridtrust.contracts.network import Edge, NetworkModel
from gridtrust.network.store import get_network
from gridtrust.routing import access, osrm, roads

_TO_M = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True)
_TO_DEG = Transformer.from_crs("EPSG:3844", "EPSG:4326", always_xy=True)

LonLat = tuple[float, float]


def asset_position(model: NetworkModel, asset_id: str) -> LonLat | None:
    """Node position, or the metric midpoint of an edge geometry; None for an unknown id."""
    a = model.get(asset_id)
    if a is None:
        return _other_position(model, asset_id)
    coords = a.geom["coordinates"]
    if not isinstance(a, Edge):
        return float(coords[0]), float(coords[1])
    xs, ys = _TO_M.transform([c[0] for c in coords], [c[1] for c in coords])
    mid = LineString(list(zip(xs, ys, strict=True))).interpolate(0.5, normalized=True)
    lon, lat = _TO_DEG.transform(mid.x, mid.y)
    return lon, lat


def _other_position(model: NetworkModel, asset_id: str) -> LonLat | None:
    """Clients and detected assets (DA-*) are clickable too (CONTRACTS 5)."""
    for c in model.clients():
        if c.code == asset_id and c.geom:
            return float(c.geom["coordinates"][0]), float(c.geom["coordinates"][1])
    from gridtrust.api.imagery.store import load_detected_assets

    for da in load_detected_assets():
        if da.get("id") == asset_id and da.get("geom"):
            return float(da["geom"]["coordinates"][0]), float(da["geom"]["coordinates"][1])
    return None


def default_start(model: NetworkModel, asset_id: str, pos: LonLat) -> LonLat:
    """The asset's feeding PT (via zone_of), else the demo area centre."""
    zone = model.zone_of(asset_id)
    if zone and zone.startswith("Z-"):
        pt = asset_position(model, zone.removeprefix("Z-"))
        if pt is not None and (round(pt[0], 6), round(pt[1], 6)) != (round(pos[0], 6), round(pos[1], 6)):
            return pt
    minx, miny, maxx, maxy = area()["bbox"]
    return (minx + maxx) / 2, (miny + maxy) / 2


def plan_route(asset_id: str, start: LonLat | None = None) -> dict[str, Any] | None:
    model = get_network()
    pos = asset_position(model, asset_id)
    if pos is None:
        return None
    if start is None:
        start = default_start(model, asset_id, pos)
    ways, warnings = roads.load_roads(roads.tile_bbox(*pos))
    hit = access.nearest_access(pos[0], pos[1], ways)
    ap: LonLat = (hit[0], hit[1]) if hit else pos
    access_m = round(hit[2], 1) if hit else 0.0
    rt, w2 = osrm.route(start, ap)
    # Street View looks from the access point towards the asset; asset on the road: from the start.
    origin = ap if access_m >= 1.0 else start
    heading, _, _ = osrm.GEOD.inv(origin[0], origin[1], pos[0], pos[1])
    a_lon, a_lat = round(ap[0], 6), round(ap[1], 6)
    s_lon, s_lat = round(pos[0], 6), round(pos[1], 6)
    return {
        "asset_id": asset_id,
        "access_point": {"type": "Point", "coordinates": [a_lon, a_lat]},
        "access_distance_m": access_m,
        **rt,
        "nav_url": f"https://www.google.com/maps/dir/?api=1&destination={a_lat},{a_lon}",
        "street_view_url": (
            "https://www.google.com/maps/@?api=1&map_action=pano"
            f"&viewpoint={s_lat},{s_lon}&heading={round(heading) % 360}"
        ),
        "warnings": warnings + w2,
    }
