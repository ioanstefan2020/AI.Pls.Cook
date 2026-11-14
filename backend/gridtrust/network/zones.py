"""Zones = transformer service areas (R-006). Membership comes from NetworkModel.zone_of; the polygon is
the convex hull of the zone's assets in EPSG:3844, buffered 15 m, returned in EPSG:4326."""

from __future__ import annotations

from collections import defaultdict
from functools import lru_cache

import shapely
from pyproj import Transformer
from shapely.geometry import MultiPoint, mapping

from gridtrust.contracts.network import NetworkModel, Zone

BUFFER_M = 15.0
_TO_M = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True).transform
_TO_DEG = Transformer.from_crs("EPSG:3844", "EPSG:4326", always_xy=True).transform


def _coords(geom: dict) -> list[list[float]]:
    t = geom["type"]
    if t == "Point":
        return [geom["coordinates"]]
    if t == "LineString":
        return geom["coordinates"]
    return []


def build_zones(model: NetworkModel) -> list[Zone]:
    pts: dict[str, list[tuple[float, float]]] = defaultdict(list)
    n_assets: dict[str, int] = defaultdict(int)
    n_clients: dict[str, int] = defaultdict(int)
    names: dict[str, str | None] = {}
    for n in model.nodes():
        z = model.zone_of(n.id)
        if z is None:
            continue
        n_assets[z] += 1
        pts[z] += [(c[0], c[1]) for c in _coords(n.geom)]
        if z == f"Z-{n.id}":
            names[z] = n.name or n.code or n.id
    for e in model.edges():
        z = model.zone_of(e.id)
        if z is None:
            continue
        n_assets[z] += 1
        pts[z] += [(c[0], c[1]) for c in _coords(e.geom)]
    for c in model.clients():
        z = model.zone_of(c.node_id) if c.node_id else None
        if z is None:
            continue
        n_clients[z] += 1
        if c.geom:
            pts[z] += [(x[0], x[1]) for x in _coords(c.geom)]
    zones = []
    for z in sorted(pts):
        hull = shapely.transform(MultiPoint(pts[z]), _TO_M, interleaved=False).convex_hull.buffer(BUFFER_M)
        geom = mapping(shapely.transform(hull, _TO_DEG, interleaved=False))
        zones.append(Zone(id=z, name=names.get(z), geom=geom, n_assets=n_assets[z], n_clients=n_clients[z]))
    return zones


@lru_cache(maxsize=1)
def _cached(model_id: int, model: NetworkModel) -> tuple[Zone, ...]:
    return tuple(build_zones(model))


def zones_for(model: NetworkModel) -> list[Zone]:
    return [z.model_copy() for z in _cached(id(model), model)]


def zones_cache_clear() -> None:
    _cached.cache_clear()
