"""Uploaded GIS file (.kmz | .kml | .geojson) -> network parts for ingest.writer.write_network (T-51).

KML/KMZ in the PPC sample layout goes through the sample mapping (ingest.sample.ingest_kml, same ids as the
gold network); anything else through a generic mapping. Every original field is kept in attrs["raw"].
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, get_args

from gridtrust.contracts.network import Edge, EdgeKind, Node, NodeKind, to_metric
from gridtrust.ingest.kml import Placemark, read_kml
from gridtrust.ingest.sample import ingest_kml

REPO = Path(__file__).resolve().parents[3]
MAPPING = REPO / "config" / "sample_mapping.yaml"
NODE_KINDS, EDGE_KINDS = set(get_args(NodeKind)), set(get_args(EdgeKind))
SNAP_M = 2.0


def _kml_raw(pm: Placemark) -> dict[str, Any]:
    raw: dict[str, Any] = dict(pm.attrs)
    if pm.name is not None:
        raw.setdefault("name", pm.name)
    return raw


def _line_coords(geom: dict) -> list[list[float]] | None:
    t = geom.get("type")
    if t == "LineString":
        parts = [geom["coordinates"]]
    elif t == "MultiLineString":
        parts = geom["coordinates"]
    elif t == "GeometryCollection":
        parts = [g["coordinates"] for g in geom.get("geometries", []) if g.get("type") == "LineString"]
    else:
        return None
    coords = [[float(c[0]), float(c[1])] for p in parts for c in p]
    return coords if len(coords) >= 2 else None


def _pick(raw: dict, allowed: set[str]) -> str | None:
    return next((raw[k] for k in ("kind", "type", "class") if raw.get(k) in allowed), None)


def build_generic(items: list[tuple[dict | None, dict, str | None]]) -> tuple[dict, list[str]]:
    """items = (geometry, raw fields, name). Point -> Node, line -> Edge (endpoints snapped within 2 m)."""
    warnings: list[str] = []
    ids = [str(raw["id"]) for _, raw, _ in items if raw.get("id") not in (None, "")]
    unique = {i for i in ids if ids.count(i) == 1}
    used: set[str] = set(unique)
    counter = [0]

    def new_id(raw: dict) -> str:
        rid = raw.get("id")
        if rid not in (None, "") and str(rid) in unique:
            return str(rid)
        while True:
            counter[0] += 1
            if (cand := f"ds-{counter[0]}") not in used:
                used.add(cand)
                return cand

    nodes: list[Node] = []
    metric: dict[str, list[float]] = {}
    lines: list[tuple[list[list[float]], dict, str | None]] = []
    for i, (geom, raw, name) in enumerate(items):
        gtype = (geom or {}).get("type")
        if gtype == "Point":
            lon, lat = (float(v) for v in geom["coordinates"][:2])
            n = Node(
                id=new_id(raw),
                kind=_pick(raw, NODE_KINDS) or "pole",
                voltage=raw.get("voltage") if raw.get("voltage") in ("HV", "MV", "LV") else None,
                geom={"type": "Point", "coordinates": [lon, lat]},
                name=name,
                attrs={"raw": raw},
            )
            nodes.append(n)
            metric[n.id] = to_metric(lon, lat)
        elif gtype and (coords := _line_coords(geom)):
            lines.append((coords, raw, name))
        else:
            warnings.append(f"feature {i} skipped: geometry {gtype or 'missing'} is not a point or line")

    def snap(lonlat: list[float]) -> str:
        xy = to_metric(*lonlat)
        best = min(nodes, key=lambda n: math.dist(metric[n.id], xy), default=None)
        if best is not None and math.dist(metric[best.id], xy) <= SNAP_M:
            return best.id
        n = Node(
            id=new_id({}),
            kind="pole",
            geom={"type": "Point", "coordinates": lonlat},
            attrs={"raw": {}, "junction": True},
        )
        nodes.append(n)
        metric[n.id] = xy
        return n.id

    edges: list[Edge] = []
    for coords, raw, _name in lines:
        edges.append(
            Edge(
                id=new_id(raw),
                kind=_pick(raw, EDGE_KINDS) or "overhead_line",
                voltage=raw.get("voltage") if raw.get("voltage") in ("HV", "MV", "LV") else None,
                from_node=snap(coords[0]),
                to_node=snap(coords[-1]),
                geom={"type": "LineString", "coordinates": coords},
                attrs={"raw": raw},
            )
        )
    return {"nodes": nodes, "edges": edges, "clients": [], "techspecs": []}, warnings


def _attach_raw_ppc(parts: dict, placemarks: list[Placemark]) -> list[str]:
    """ingest_kml drops unmapped fields: put each placemark's full field set back on its node/edge."""
    warnings: list[str] = []
    by_xy: dict[tuple[float, float], Placemark] = {}
    lines: list[Placemark] = []
    for pm in placemarks:
        g = pm.geometry or {}
        if g.get("type") == "Point":
            by_xy[(g["coordinates"][0], g["coordinates"][1])] = pm
        elif g.get("type") in ("LineString", "GeometryCollection"):
            lines.append(pm)
    mapped = 0
    for n in parts["nodes"]:
        pm = None if n.attrs.get("synthetic_node") else by_xy.get(tuple(n.geom["coordinates"][:2]))
        n.attrs["raw"] = _kml_raw(pm) if pm else {}
        mapped += pm is not None
    if mapped < len(by_xy):
        warnings.append(f"{len(by_xy) - mapped} point placemark(s) not in the sample mapping: skipped")
    # ingest_kml emits one edge per line placemark, in file order, before its synthetic PT links
    real = [e for e in parts["edges"] if not e.attrs.get("synthetic_link")]
    if len(real) == len(lines):
        for e, pm in zip(real, lines, strict=True):
            e.attrs["raw"] = _kml_raw(pm)
    else:
        warnings.append(f"{len(lines)} line placemarks vs {len(real)} edges: edge raw fields not attached")
    for e in parts["edges"]:
        e.attrs.setdefault("raw", {})
    return warnings


def parse_upload(filename: str, data: bytes, saved_path: Path) -> tuple[dict, list[str]]:
    """Raises ValueError (and json/xml/zip errors) on a file that cannot be read."""
    if filename.lower().endswith(".geojson"):
        doc = json.loads(data)
        if isinstance(doc, dict) and doc.get("type") == "Feature":
            doc = {"features": [doc]}
        if not isinstance(doc, dict) or not isinstance(doc.get("features"), list):
            raise ValueError("GeoJSON must be a FeatureCollection or a Feature")
        if not doc["features"] or not all(isinstance(f, dict) for f in doc["features"]):
            raise ValueError("GeoJSON needs at least one feature, and every feature must be an object")
        items = [(f.get("geometry"), dict(f.get("properties") or {}), None) for f in doc["features"]]
        return build_generic(items)
    placemarks = read_kml(saved_path)  # same reader as ingest_kml (all .kml files of a KMZ, doc.kml first)
    if not placemarks:
        raise ValueError("no placemarks found (a KMZ must hold a .kml file)")
    try:
        parts = ingest_kml(saved_path, MAPPING)
    except ValueError:  # no transformer post: not the PPC layout, use the generic mapping
        items = [(pm.geometry, _kml_raw(pm), pm.name) for pm in placemarks]
        return build_generic(items)
    return parts, _attach_raw_ppc(parts, placemarks)
