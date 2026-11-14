"""Trace an asset to its feeding transformer post (R-033): path, length, path trust; low trust -> candidates.

Path trust = minimum asset trust along the path (connectivity is only as good as its weakest link,
MASTER-PLAN 8.1). Candidates (when path_trust < LOW_TRUST): the other feeding posts nearest in a
straight line (EPSG:3844), max 3, each with reasons and a navigation link.
"""

from __future__ import annotations

from typing import Any

from gridtrust.contracts.evidence import TrustProvider
from gridtrust.contracts.network import FEEDING_KINDS, Edge, NetworkModel, Node, to_metric

LOW_TRUST = 50.0
MAX_CANDIDATES = 3


def nav_url(lon: float, lat: float) -> str:
    return f"https://www.google.com/maps/dir/?api=1&destination={lat:.6f},{lon:.6f}"


def _point(a: Node | Edge) -> list[float]:
    c = a.geom["coordinates"]
    return c if a.geom["type"] == "Point" else c[len(c) // 2]


def _path_geom(model: NetworkModel, path: list[str]) -> dict[str, Any]:
    """Chain edge geometries in path order (asset -> PT), flipping an edge when needed."""
    coords: list[list[float]] = []
    for aid in path:
        a = model.get(aid)
        if isinstance(a, Edge):
            seg = list(a.geom["coordinates"])
            if coords and _d2(seg[-1], coords[-1]) < _d2(seg[0], coords[-1]):
                seg.reverse()
            elif not coords:
                nxt = next(
                    (model.get(p) for p in path[path.index(aid) + 1 :] if isinstance(model.get(p), Node)),
                    None,
                )
                if nxt is not None and _d2(seg[0], _point(nxt)) < _d2(seg[-1], _point(nxt)):
                    seg.reverse()
            coords += seg if not coords or coords[-1] != seg[0] else seg[1:]
        elif isinstance(a, Node) and not coords:
            coords.append(a.geom["coordinates"])
    return {"type": "LineString", "coordinates": coords}


def _d2(a: list[float], b: list[float]) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def trace(model: NetworkModel, trust: TrustProvider, asset_id: str) -> dict[str, Any] | None:
    asset = model.get(asset_id)
    if asset is None:
        return None
    path = model.upstream_path(asset_id)
    pt_id = path[-1] if path else None
    length = sum((a.length_m or 0.0) for a in (model.get(p) for p in path) if isinstance(a, Edge))
    scores = trust.trust_for(path) if path else {}
    path_trust = min((t.score for t in scores.values()), default=None)

    candidates: list[dict[str, Any]] = []
    if path_trust is None or path_trust < LOW_TRUST:
        here = to_metric(*_point(asset)[:2])
        pts = [n for n in model.nodes() if n.kind in FEEDING_KINDS and n.id != pt_id]
        ranked = sorted(pts, key=lambda n: _d2(to_metric(*n.geom["coordinates"][:2]), here))
        for i, n in enumerate(ranked[:MAX_CANDIDATES], start=1):
            d = _d2(to_metric(*n.geom["coordinates"][:2]), here) ** 0.5
            reasons = [f"straight-line distance {d:.0f} m"]
            if path_trust is None:
                reasons.append("no connected path to a transformer post in the GIS")
            candidates.append(
                {"pt_id": n.id, "rank": i, "reasons": reasons, "nav_url": nav_url(*n.geom["coordinates"][:2])}
            )

    pt = model.get(pt_id) if pt_id else None
    return {
        "asset_id": asset_id,
        "pt_id": pt_id,
        "path": path,
        "geom": _path_geom(model, path) if path else None,
        "length_m": round(length, 1),
        "path_trust": path_trust,
        "candidates": candidates,
        "nav_url": nav_url(*pt.geom["coordinates"][:2]) if isinstance(pt, Node) else None,
    }
