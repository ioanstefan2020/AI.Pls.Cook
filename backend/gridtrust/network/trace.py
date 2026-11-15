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


def resolve_asset(
    model: NetworkModel, asset_id: str
) -> tuple[Node | Edge | None, str, dict[str, Any] | None]:
    """Resolve an asset ID which can be a node, edge, or client code. Returns (item, kind, geom)."""
    direct = model.get(asset_id)
    if direct is not None:
        return direct, direct.kind, getattr(direct, "geom", None)
    for c in model.clients():
        if c.code == asset_id or (c.pod and c.pod == asset_id):
            if c.node_id:
                node = model.get(c.node_id)
                if node is not None:
                    return node, f"client_{c.type}", c.geom or getattr(node, "geom", None)
            return None, f"client_{c.type}", c.geom
    return None, "unknown", None


def trace(model: NetworkModel, trust: TrustProvider, asset_id: str) -> dict[str, Any] | None:
    item, _, _ = resolve_asset(model, asset_id)
    if item is None:
        return None
    resolved_id = item.id
    path = model.upstream_path(resolved_id)
    if not path and item.kind in FEEDING_KINDS:
        path = [resolved_id]
    pt_id = path[-1] if path else None
    length = sum((a.length_m or 0.0) for a in (model.get(p) for p in path) if isinstance(a, Edge))
    scores = trust.trust_for(path) if path else {}
    path_trust = min((t.score for t in scores.values()), default=None)

    candidates: list[dict[str, Any]] = []
    if path_trust is None or path_trust < LOW_TRUST:
        here = to_metric(*_point(item)[:2])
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
        "resolved_id": resolved_id,
        "pt_id": pt_id,
        "path": path,
        "geom": _path_geom(model, path) if path else None,
        "length_m": round(length, 1),
        "path_trust": path_trust,
        "candidates": candidates,
        "nav_url": nav_url(*pt.geom["coordinates"][:2]) if isinstance(pt, Node) else None,
    }


def analyze_faults(
    model: NetworkModel,
    trust: TrustProvider,
    asset_ids: list[str],
) -> dict[str, Any]:
    """Trace 1 or more faulted assets upstream to find the most probable source of the problem,

    detect common upstream branch errors, and identify the target transformer station (PT) where
    an electrician can isolate and fix the issues at once to save response time.
    """
    clean_ids = [aid.strip() for aid in asset_ids if aid and aid.strip()]
    # Deduplicate while preserving order
    seen: set[str] = set()
    unique_ids: list[str] = []
    for aid in clean_ids:
        if aid not in seen:
            seen.add(aid)
            unique_ids.append(aid)

    reported: list[dict[str, Any]] = []
    for aid in unique_ids:
        item, kind, geom = resolve_asset(model, aid)
        if item is None and geom is None:
            continue
        resolved_id = item.id if item is not None else aid
        path = model.upstream_path(resolved_id) if item is not None else []
        if not path and item is not None and item.kind in FEEDING_KINDS:
            path = [item.id]
        pt_id = path[-1] if path else None
        coords = _point(item) if item is not None else (geom.get("coordinates") if geom else [26.10, 44.43])
        length = sum((a.length_m or 0.0) for a in (model.get(p) for p in path) if isinstance(a, Edge))
        name = getattr(item, "name", None) or getattr(item, "code", None) or aid

        reported.append(
            {
                "id": aid,
                "resolved_id": resolved_id,
                "name": name,
                "kind": kind,
                "coordinates": coords,
                "pt_id": pt_id,
                "path": path,
                "geom": _path_geom(model, path) if path else None,
                "length_m": round(length, 1),
            }
        )

    if not reported:
        return {
            "reported_assets": [],
            "has_common_cause": False,
            "common_pt_id": None,
            "common_root_asset_id": None,
            "common_root_asset_kind": None,
            "common_path": [],
            "common_geom": None,
            "target_station": None,
            "target_stations": [],
            "time_savings_min": 0,
            "all_geom": {"type": "FeatureCollection", "features": []},
            "summary_en": "No valid electrical assets identified for fault analysis.",
            "summary_ro": "Nu s-au identificat active electrice valide pentru analiza avariei.",
            "recommendation_en": "Select at least one valid node, wire, or consumer.",
            "recommendation_ro": "Selectați cel puțin un nod, cablu sau consumator valid.",
        }

    features: list[dict[str, Any]] = []
    for r in reported:
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": r["coordinates"][:2]},
                "properties": {
                    "role": "reported_fault",
                    "id": r["id"],
                    "kind": r["kind"],
                    "name": r["name"],
                },
            }
        )

    # CASE 1: Single Asset Fault
    if len(reported) == 1:
        rep = reported[0]
        path = rep["path"]
        pt_id = rep["pt_id"]
        pt_node = model.get(pt_id) if pt_id else None
        target_station = (
            {
                "id": pt_id,
                "name": getattr(pt_node, "name", None) or getattr(pt_node, "code", None) or pt_id,
                "code": getattr(pt_node, "code", None),
                "kind": getattr(pt_node, "kind", "transformer_post"),
                "voltage": getattr(pt_node, "voltage", "MV/LV"),
                "coordinates": _point(pt_node)[:2],
                "nav_url": nav_url(*_point(pt_node)[:2]),
            }
            if isinstance(pt_node, Node)
            else None
        )

        root_cause_candidate = path[1] if len(path) > 1 else (path[0] if path else rep["id"])
        rc_item = model.get(root_cause_candidate)
        rc_kind = getattr(rc_item, "kind", "unknown") if rc_item else "unknown"
        rc_name = getattr(rc_item, "name", None) or getattr(rc_item, "code", None) or root_cause_candidate

        if rep["geom"]:
            features.append(
                {
                    "type": "Feature",
                    "geometry": rep["geom"],
                    "properties": {
                        "role": "fault_shared_line",
                        "asset_id": rep["id"],
                        "pt_id": pt_id,
                    },
                }
            )

        if rc_item is not None and root_cause_candidate != rep["id"] and root_cause_candidate != pt_id:
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": _point(rc_item)[:2]},
                    "properties": {
                        "role": "root_cause_junction",
                        "id": root_cause_candidate,
                        "kind": rc_kind,
                        "name": rc_name,
                    },
                }
            )

        if target_station:
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": target_station["coordinates"]},
                    "properties": {
                        "role": "target_station",
                        "id": target_station["id"],
                        "name": target_station["name"],
                        "nav_url": target_station["nav_url"],
                    },
                }
            )

        st_name = target_station["name"] if target_station else (pt_id or "necunoscut")
        summary_en = (
            f"Asset {rep['id']} ({rep['kind']}) reported down. Upstream line traces {rep['length_m']} m "
            f"to transformer station {st_name}. Most probable root cause: {rc_name} ({rc_kind})."
        )
        summary_ro = (
            f"Activul {rep['id']} ({rep['kind']}) a fost raportat defect. Linia electrică duce în amonte "
            f"{rep['length_m']} m către postul {st_name}. Sursă probabilă a defecțiunii: "
            f"{rc_name} ({rc_kind})."
        )
        rec_en = (
            f"Dispatch electrician directly to {st_name} for isolation, safety check, and fuse replacement."
            if target_station
            else "Inspect connection on site."
        )
        rec_ro = (
            f"Trimiteți electricianul direct la postul {st_name} pentru izolare, verificare siguranță "
            f"și reconectare."
            if target_station
            else "Verificați racordul la fața locului."
        )

        return {
            "reported_assets": reported,
            "has_common_cause": False,
            "common_pt_id": pt_id,
            "common_root_asset_id": root_cause_candidate,
            "common_root_asset_kind": rc_kind,
            "common_root_asset_name": rc_name,
            "common_path": path,
            "common_geom": rep["geom"],
            "target_station": target_station,
            "target_stations": [target_station] if target_station else [],
            "time_savings_min": 0,
            "all_geom": {"type": "FeatureCollection", "features": features},
            "summary_en": summary_en,
            "summary_ro": summary_ro,
            "recommendation_en": rec_en,
            "recommendation_ro": rec_ro,
        }

    # CASE 2: Multiple Asset Faults
    pt_ids = {r["pt_id"] for r in reported if r["pt_id"]}
    valid_paths = [r["path"] for r in reported if r["path"]]

    # Common transformer station check
    if len(pt_ids) == 1 and len(valid_paths) == len(reported):
        pt_id = next(iter(pt_ids))
        pt_node = model.get(pt_id)
        target_station = (
            {
                "id": pt_id,
                "name": getattr(pt_node, "name", None) or getattr(pt_node, "code", None) or pt_id,
                "code": getattr(pt_node, "code", None),
                "kind": getattr(pt_node, "kind", "transformer_post"),
                "voltage": getattr(pt_node, "voltage", "MV/LV"),
                "coordinates": _point(pt_node)[:2],
                "nav_url": nav_url(*_point(pt_node)[:2]),
            }
            if isinstance(pt_node, Node)
            else None
        )

        # Longest Common Prefix of reversed upstream paths (from PT down into the tree)
        rev_paths = [p[::-1] for p in valid_paths]
        common_rev: list[str] = []
        for items in zip(*rev_paths, strict=False):
            if len(set(items)) == 1:
                common_rev.append(items[0])
            else:
                break
        common_path = common_rev[::-1] if common_rev else [pt_id]
        lca_id = common_path[0]
        lca_item = model.get(lca_id)
        lca_kind = getattr(lca_item, "kind", "unknown") if lca_item else "unknown"
        lca_name = getattr(lca_item, "name", None) or getattr(lca_item, "code", None) or lca_id

        common_geom = _path_geom(model, common_path) if len(common_path) > 1 else None
        if common_geom:
            features.append(
                {
                    "type": "Feature",
                    "geometry": common_geom,
                    "properties": {
                        "role": "fault_shared_line",
                        "lca_id": lca_id,
                        "pt_id": pt_id,
                    },
                }
            )

        # Add unshared branch lines from each asset to the LCA
        for r in reported:
            p = r["path"]
            if lca_id in p:
                idx = p.index(lca_id)
                branch_sub = p[: idx + 1]
                if len(branch_sub) > 1:
                    b_geom = _path_geom(model, branch_sub)
                    if b_geom:
                        features.append(
                            {
                                "type": "Feature",
                                "geometry": b_geom,
                                "properties": {
                                    "role": "fault_branch_line",
                                    "from_asset": r["id"],
                                    "to_lca": lca_id,
                                },
                            }
                        )

        # LCA Root cause point
        if lca_item is not None:
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": _point(lca_item)[:2]},
                    "properties": {
                        "role": "root_cause_junction",
                        "id": lca_id,
                        "kind": lca_kind,
                        "name": lca_name,
                    },
                }
            )

        # Target station point
        if target_station:
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": target_station["coordinates"]},
                    "properties": {
                        "role": "target_station",
                        "id": target_station["id"],
                        "name": target_station["name"],
                        "nav_url": target_station["nav_url"],
                    },
                }
            )

        time_savings = max(30, (len(reported) - 1) * 35)
        st_name = target_station["name"] if target_station else pt_id

        summary_en = (
            f"Common error detected! All {len(reported)} reported assets share an upstream line branch "
            f"converging at {lca_name} ({lca_kind}) and fed by transformer station {st_name}."
        )
        summary_ro = (
            f"Eroare comună detectată! Toate cele {len(reported)} active raportate se află pe o ramură "
            f"comună convergentă în {lca_name} ({lca_kind}) alimentată din postul de transformare {st_name}."
        )
        rec_en = (
            f"Dispatch a single electrician crew directly to station {st_name} to inspect the common "
            f"upstream breaker/fuse. Fixing here resolves all {len(reported)} outages at once, "
            f"saving ~{time_savings} minutes of travel and diagnosis time!"
        )
        rec_ro = (
            f"Trimiteți un singur echipaj de intervenție direct la postul {st_name} pentru verificarea "
            f"siguranțelor ramurii comune. Intervenția în această stație remediază toate cele "
            f"{len(reported)} avarii simultan, economisind ~{time_savings} minute de deplasare!"
        )

        return {
            "reported_assets": reported,
            "has_common_cause": True,
            "common_pt_id": pt_id,
            "common_root_asset_id": lca_id,
            "common_root_asset_kind": lca_kind,
            "common_root_asset_name": lca_name,
            "common_path": common_path,
            "common_geom": common_geom,
            "target_station": target_station,
            "target_stations": [target_station] if target_station else [],
            "time_savings_min": time_savings,
            "all_geom": {"type": "FeatureCollection", "features": features},
            "summary_en": summary_en,
            "summary_ro": summary_ro,
            "recommendation_en": rec_en,
            "recommendation_ro": rec_ro,
        }

    # CASE 3: Assets on Different PT Stations or Disconnected
    stations: list[dict[str, Any]] = []
    for pid in sorted(pt_ids):
        p_node = model.get(pid)
        if isinstance(p_node, Node):
            stations.append(
                {
                    "id": pid,
                    "name": getattr(p_node, "name", None) or getattr(p_node, "code", None) or pid,
                    "code": getattr(p_node, "code", None),
                    "kind": getattr(p_node, "kind", "transformer_post"),
                    "voltage": getattr(p_node, "voltage", "MV/LV"),
                    "coordinates": _point(p_node)[:2],
                    "nav_url": nav_url(*_point(p_node)[:2]),
                }
            )

    for st in stations:
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": st["coordinates"]},
                "properties": {
                    "role": "target_station",
                    "id": st["id"],
                    "name": st["name"],
                    "nav_url": st["nav_url"],
                },
            }
        )

    for r in reported:
        if r["geom"]:
            features.append(
                {
                    "type": "Feature",
                    "geometry": r["geom"],
                    "properties": {
                        "role": "fault_branch_line",
                        "asset_id": r["id"],
                        "pt_id": r["pt_id"],
                    },
                }
            )

    pt_names = ", ".join(s["name"] for s in stations)
    summary_en = (
        f"Multiple independent faults detected. The {len(reported)} reported assets are served by "
        f"{len(stations)} different transformer stations ({pt_names})."
    )
    summary_ro = (
        f"Avarii multiple independente detectate. Cele {len(reported)} active raportate sunt alimentate "
        f"din {len(stations)} posturi de transformare diferite ({pt_names})."
    )
    rec_en = "Separate electrician dispatches required for each transformer circuit."
    rec_ro = "Sunt necesare deplasări separate de echipaje pentru fiecare circuit de transformare."

    return {
        "reported_assets": reported,
        "has_common_cause": False,
        "common_pt_id": None,
        "common_root_asset_id": None,
        "common_root_asset_kind": None,
        "common_root_asset_name": None,
        "common_path": [],
        "common_geom": None,
        "target_station": stations[0] if stations else None,
        "target_stations": stations,
        "time_savings_min": 0,
        "all_geom": {"type": "FeatureCollection", "features": features},
        "summary_en": summary_en,
        "summary_ro": summary_ro,
        "recommendation_en": rec_en,
        "recommendation_ro": rec_ro,
    }
