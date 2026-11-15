"""Network routes (p1, T-12): /api/network, /assets/{id}, /zones, /search (CONTRACTS.md section 3).
Trust comes from TrustProvider (contracts/evidence.py); evidence lists from gridtrust.network.store."""

from __future__ import annotations

import logging
import math
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from gridtrust.contracts.evidence import get_trust_provider, load_sources
from gridtrust.contracts.network import Edge, Node
from gridtrust.network.store import evidence_for, get_network
from gridtrust.network.zones import zones_for

log = logging.getLogger(__name__)

router = APIRouter(tags=["network"])

_LAYERS = ("nodes", "edges", "clients")


def _synthetic_sources() -> set[str]:
    try:
        return {sid for sid, s in load_sources().items() if s.synthetic}
    except Exception:  # config missing in a test env: nothing is known to be synthetic
        return set()


def _bbox(raw: str | None) -> tuple[float, float, float, float] | None:
    if not raw:
        return None
    try:
        a, b, c, d = (float(x) for x in raw.split(","))
    except ValueError as exc:
        raise HTTPException(422, "bbox must be minx,miny,maxx,maxy") from exc
    if not all(math.isfinite(v) for v in (a, b, c, d)) or not (a <= c and b <= d):
        raise HTTPException(422, "bbox must be minx,miny,maxx,maxy with min <= max")
    return a, b, c, d


def _in_bbox(geom: dict | None, bb: tuple[float, float, float, float] | None) -> bool:
    if bb is None:
        return True
    if not geom:
        return False
    try:
        from shapely.geometry import box, shape

        return shape(geom).intersects(box(*bb))  # any geometry type; catches lines that cross the bbox
    except Exception:  # noqa: BLE001 - a broken geometry is just not in the bbox
        return False


def _feature(geom: dict | None, props: dict[str, Any]) -> dict[str, Any]:
    return {"type": "Feature", "geometry": geom, "properties": props}


@router.get("/network")
def network(layers: str = "nodes,edges,clients", bbox: str | None = None) -> dict[str, Any]:
    want = [x for x in layers.split(",") if x in _LAYERS]
    bb = _bbox(bbox)
    m = get_network()
    out: dict[str, Any] = {k: {"type": "FeatureCollection", "features": []} for k in _LAYERS}
    assets: list[Node | Edge] = []
    if "nodes" in want:
        assets += [n for n in m.nodes() if _in_bbox(n.geom, bb)]
    if "edges" in want:
        assets += [e for e in m.edges() if _in_bbox(e.geom, bb)]
    trust = get_trust_provider().trust_for([a.id for a in assets])
    synth = _synthetic_sources()
    for a in assets:
        t = trust.get(a.id)
        props = a.model_dump(exclude={"geom"})
        props.update(
            trust=t.score if t else None,
            band=t.band if t else "grey",
            coverage=t.coverage if t else 0,
            synthetic_evidence=bool(t and any(x.source_id in synth for x in t.explanation)),
        )
        out["nodes" if isinstance(a, Node) else "edges"]["features"].append(_feature(a.geom, props))
    if "clients" in want:
        for c in m.clients():
            if _in_bbox(c.geom, bb):
                out["clients"]["features"].append(_feature(c.geom, c.model_dump(exclude={"geom"})))
    return out


@router.get("/assets/{asset_id}")
def asset(asset_id: str) -> dict[str, Any]:
    m = get_network()
    a = m.get(asset_id)
    if a is None:
        client = next((c for c in m.clients() if c.code == asset_id), None)
        if client is None:
            return _detected_asset(asset_id)
        ev = evidence_for(asset_id)
        t = get_trust_provider().trust_for([asset_id]).get(asset_id)
        return {
            "asset": client.model_dump(),
            "asset_type": "client",
            "techspec": None,
            "trust": t.model_dump() if t else _no_trust(asset_id),
            "observations": ev["observations"],
            "decisions": ev["decisions"],
            "discrepancies": ev["discrepancies"],
            **_imagery(asset_id, client.geom),
        }
    is_edge = isinstance(a, Edge)
    spec = m.techspecs().get(a.spec_code) if is_edge and a.spec_code else None
    t = get_trust_provider().trust_for([asset_id]).get(asset_id)
    ev = evidence_for(asset_id)
    return {
        "asset": a.model_dump(),
        "asset_type": "edge" if is_edge else "node",
        "techspec": spec.model_dump() if spec else None,
        "trust": t.model_dump() if t else _no_trust(asset_id),
        "observations": ev["observations"],
        "decisions": ev["decisions"],
        "discrepancies": ev["discrepancies"],
        **_imagery(asset_id, a.geom),
    }


def _no_trust(asset_id: str, coverage: int = 0) -> dict[str, Any]:
    """Grey placeholder (contract: trust is never null): no GIS evidence scored for this item yet."""
    return {
        "asset_id": asset_id,
        "score": 50.0,
        "band": "grey",
        "coverage": coverage,
        "last_verified": None,
        "explanation": [],
    }


def _detected_asset(asset_id: str) -> dict[str, Any]:
    """A detected asset (DA-*) clicked on the map: its fields, photos and Street View; 404 if unknown."""
    from gridtrust.api.imagery.store import imagery_for_asset, load_detected_assets

    da = next((d for d in load_detected_assets() if d.get("id") == asset_id), None)
    if da is None:
        raise HTTPException(404, f"unknown asset {asset_id}")
    ev = evidence_for(asset_id)
    return {
        "asset": da,
        "asset_type": "detected",
        "techspec": None,
        "trust": _no_trust(asset_id, int(da.get("n_images") or 0)),
        "observations": ev["observations"],
        "decisions": ev["decisions"],
        "discrepancies": ev["discrepancies"],
        **imagery_for_asset(da, include_detections=True),
    }


def _imagery(asset_id: str, geom: dict | None) -> dict[str, Any]:
    """T-55 additive fields: imagery[] (best first, max 8) + street_view; empty when no detection is near."""
    try:
        from shapely.geometry import shape

        from gridtrust.api.imagery.store import imagery_for_asset

        pt = shape(geom).interpolate(0.5, normalized=True) if geom and geom.get("type") != "Point" else None
        lon, lat = (pt.x, pt.y) if pt is not None else (geom["coordinates"][:2] if geom else (None, None))
        return imagery_for_asset(asset_id, lon=lon, lat=lat, include_detections=True)
    except Exception:  # noqa: BLE001 - imagery must never break the asset panel
        log.warning("imagery lookup failed for %s", asset_id, exc_info=True)
        return {"imagery": [], "street_view": None}


@router.get("/zones")
def zones() -> dict[str, Any]:
    zs = zones_for(get_network())
    zt = get_trust_provider().zone_trust([z.id for z in zs])
    feats = []
    for z in zs:
        props = z.model_dump(exclude={"geom"})
        t = zt.get(z.id) or {}
        for k in ("trust", "coverage", "band", "weakest_asset_id"):
            if k in t:
                props[k] = t[k]
        feats.append(_feature(z.geom, props))
    return {"type": "FeatureCollection", "features": feats}


@router.get("/search")
def search(q: str = Query("", max_length=100)) -> dict[str, Any]:
    needle = q.strip().lower()
    if not needle:
        return {"results": []}
    m = get_network()
    results: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(id_: str, kind: str, label: str, geom: dict | None) -> None:
        if id_ not in seen and len(results) < 20:
            seen.add(id_)
            results.append({"id": id_, "kind": kind, "label": label, "geom": geom})

    for n in m.nodes():
        if any(needle in (v or "").lower() for v in (n.id, n.code, n.name)):
            add(n.id, n.kind, n.name or n.code or n.id, n.geom)
    for e in m.edges():
        if needle in e.id.lower() or needle in (e.spec_code or "").lower():
            mid = e.geom["coordinates"][len(e.geom["coordinates"]) // 2]
            add(e.id, e.kind, e.id, {"type": "Point", "coordinates": mid})
    for c in m.clients():
        if any(needle in (v or "").lower() for v in (c.code, c.pod, c.address)) and c.node_id:
            n = m.get(c.node_id)
            add(
                c.node_id,
                "service_point",
                f"{c.address or c.code} ({c.code})",
                c.geom or (n.geom if n else None),
            )
    return {"results": results}


@router.get("/topology")
def topology() -> dict[str, Any]:
    """Validation report (R-005): orphans, dangles, loops, broken edges, voltage hierarchy breaks."""
    from gridtrust.network.topology import validate

    return validate(get_network())


from gridtrust.api.network.trace import router as _trace_router  # noqa: E402

router.include_router(_trace_router)


@router.get("/n1")
def n1() -> dict[str, Any]:
    """N-1 view (R-043): per MV fault, zones lost / restorable by an alternate path."""
    from gridtrust.network.n1 import n1_report

    return n1_report(get_network())
