"""PPC sample (KML/KMZ) -> network contract parts, driven by config/sample_mapping.yaml (T-10, R-004).

The sample has no from/to, no dates and no clients: topology is snapped from geometry in EPSG:3844,
and gis_last_update, clients and TechSpec are generated (seeded) and flagged synthetic (S prefix,
attrs.synthetic_*). No real names, PODs or addresses are produced.
"""

from __future__ import annotations

import math
import random
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml

from gridtrust.contracts.network import Client, Edge, Node, TechSpec, _line_length_m, to_metric
from gridtrust.ingest.kml import read_kml

KIND_CODE = {
    "substation": "SS",
    "transformer_post": "PT",
    "pole_transformer": "PTA",
    "pole": "P",
    "distribution_box": "CD",
    "branch_box": "CS",
    "switch": "SW",
    "service_point": "SP",
}
_D0, _D1 = date(2012, 1, 1), date(2025, 12, 31)


def _num(v: str | None) -> float | None:
    """First number in the text: "22.7 m" -> 22.7, "96,4" -> 96.4, "" -> None."""
    hit = re.search(r"-?\d+(?:[.,]\d+)?", v or "")
    return float(hit.group(0).replace(",", ".")) if hit else None


def _dist(a: list[float], b: list[float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _first(rules: list[dict] | dict, text: str) -> Any:
    items = rules.items() if isinstance(rules, dict) else ((r["match"], r) for r in rules)
    return next((v for pat, v in items if re.search(pat, text)), None)


def _line(geom: dict, mode: str) -> tuple[list[list[float]], float]:
    """GeoJSON line or GeometryCollection of dash pieces -> (coords, largest gap between pieces in m)."""
    if geom["type"] == "LineString":
        return geom["coordinates"], 0.0
    pieces = [g["coordinates"] for g in geom["geometries"] if g["type"] == "LineString"]
    gaps = [_dist(to_metric(*a[-1]), to_metric(*b[0])) for a, b in zip(pieces, pieces[1:], strict=False)]
    coords = [c for p in pieces for c in p] if mode == "chain" else [pieces[0][0], pieces[-1][-1]]
    return coords, max(gaps, default=0.0)


def ingest_kml(
    path: str | Path, mapping_path: str | Path = "config/sample_mapping.yaml", seed: int = 42
) -> dict:
    m = yaml.safe_load(Path(mapping_path).read_text(encoding="utf-8"))
    em, topo = m["edges"], m["topology"]
    feeder_re = re.compile(m["feeder"]["from_folder"])
    sec_re = re.compile(em["section_mm2_regex"])
    counters: dict[str, int] = {}
    nodes: list[Node] = []
    metric: dict[str, list[float]] = {}

    def feeder_of(folder: str) -> str | None:
        hit = feeder_re.search(folder)
        return hit.group(1) if hit else None

    def add_node(kind: str, voltage: str | None, coords: list[float], code: str | None, attrs: dict) -> Node:
        kc = KIND_CODE[kind]
        counters[kc] = counters.get(kc, 0) + 1
        n = Node(
            id=f"N-S-{kc}-{counters[kc]:04d}",
            kind=kind,
            voltage=voltage,
            geom={"type": "Point", "coordinates": coords[:2]},
            code=code,
            attrs=attrs,
        )
        nodes.append(n)
        metric[n.id] = to_metric(*coords[:2])
        return n

    placemarks = read_kml(path)
    lines = []
    for pm in placemarks:
        g = pm.geometry
        if g is None:
            continue
        if g["type"] == "Point":
            rule = _first(m["nodes"], pm.folder)
            if rule is None:
                continue  # shortcut: unmapped point folders are skipped; add a mapping rule if any show up
            attrs = dict(rule.get("attrs") or {})
            attrs.update(
                {dst: pm.attrs[src] for src, dst in (rule.get("attrs_from") or {}).items() if src in pm.attrs}
            )
            if f := feeder_of(pm.folder):
                attrs["feeder"] = f
            add_node(rule["kind"], rule.get("voltage"), g["coordinates"], pm.name, attrs)
        elif g["type"] in ("LineString", "GeometryCollection"):
            lines.append(pm)

    def snap(xy: list[float], tol: float, feeder: str | None, lonlat: list[float]) -> str:
        best = min(nodes, key=lambda n: _dist(metric[n.id], xy), default=None)
        if best is not None and _dist(metric[best.id], xy) <= tol:
            return best.id
        attrs: dict[str, Any] = {"synthetic_node": True}
        if feeder:
            attrs["feeder"] = feeder
        return add_node("pole", em.get("voltage"), lonlat, None, attrs).id

    edges: list[Edge] = []
    snap_m = float(topo["endpoint_snap_m"])
    for pm in lines:
        coords, gap = _line(pm.geometry, em.get("multigeometry", "endpoints"))
        if len(coords) < 2:
            continue
        tol = max(snap_m, min(gap + snap_m, float(em.get("multigeometry_gap_snap_max_m", snap_m))))
        kind = (
            em["kinds"].get(pm.attrs.get(em["kind_from_field"], ""))
            or _first(em.get("kinds_by_folder") or {}, pm.folder)
            or em.get("default_kind", "overhead_line")
        )
        attrs: dict[str, Any] = {"name_raw": pm.name}
        for src, dst in (em.get("attrs_from") or {}).items():
            if src in pm.attrs:
                attrs[dst] = _num(pm.attrs[src]) if dst == "length_doc_m" else pm.attrs[src]
        sec = sec_re.search(attrs.get("section_raw") or "")
        attrs["section_mm2"] = float(sec.group(1)) if sec else None
        feeder = feeder_of(pm.folder)
        if feeder:
            attrs["feeder"] = feeder
        a = snap(to_metric(*coords[0]), tol, feeder, coords[0])
        b = snap(to_metric(*coords[-1]), tol, feeder, coords[-1])
        geom = {"type": "LineString", "coordinates": [c[:2] for c in coords]}
        edges.append(
            Edge(
                id=f"E-S-{len(edges) + 1:04d}",
                kind=kind,
                voltage=em.get("voltage"),
                from_node=a,
                to_node=b,
                geom=geom,
                length_m=_line_length_m(geom["coordinates"]),
                attrs=attrs,
            )
        )

    # The PT has no edge to the feeder origins: link each nearby line endpoint to it (synthetic).
    by_id = {n.id: n for n in nodes}
    for pt in [n for n in nodes if n.kind == "transformer_post"]:
        linked = {e.from_node for e in edges if pt.id in (e.from_node, e.to_node)}
        linked |= {e.to_node for e in edges if pt.id in (e.from_node, e.to_node)}
        ends = sorted({nid for e in edges if e.voltage == "LV" for nid in (e.from_node, e.to_node)})
        for nid in ends:
            if (
                nid in linked
                or nid == pt.id
                or _dist(metric[nid], metric[pt.id]) > topo["pt_to_feeder_origin_m"]
            ):
                continue
            coords = [pt.geom["coordinates"], by_id[nid].geom["coordinates"]]
            attrs = {"synthetic_link": True, "name_raw": None, "section_mm2": None}
            if f := by_id[nid].attrs.get("feeder"):
                attrs["feeder"] = f
            edges.append(
                Edge(
                    id=f"E-S-{len(edges) + 1:04d}",
                    kind="underground_cable",
                    voltage="LV",
                    from_node=pt.id,
                    to_node=nid,
                    geom={"type": "LineString", "coordinates": coords},
                    length_m=_line_length_m(coords),
                    attrs=attrs,
                )
            )

    # Synthetic enrichment (seeded).
    rng = random.Random(seed)
    span = (_D1 - _D0).days
    for a in [*nodes, *edges]:
        a.gis_last_update = (
            None if rng.random() < 0.15 else (_D0 + timedelta(rng.randint(0, span))).isoformat()
        )
        a.attrs["synthetic_fields"] = ["gis_last_update"]

    specs: dict[tuple, TechSpec] = {}
    for e in edges:
        key = (e.attrs.get("material"), e.attrs.get("section_mm2"))
        if key not in specs:
            specs[key] = TechSpec(spec_code=f"TS-S-{len(specs) + 1:02d}", material=key[0], section_mm2=key[1])
        e.spec_code = specs[key].spec_code

    clients: list[Client] = []
    for n in (n for n in nodes if n.kind == "service_point"):
        i = len(clients) + 1
        r = rng.random()
        ctype = "consumer" if r < 0.85 else "prosumer" if r < 0.97 else "producer"
        ang, dist = rng.uniform(0, 2 * math.pi), rng.uniform(2.0, 5.0)
        lon, lat = n.geom["coordinates"]
        dlat = dist * math.sin(ang) / 111_320
        dlon = dist * math.cos(ang) / (111_320 * math.cos(math.radians(lat)))
        clients.append(
            Client(
                code=f"C-S-{i:06d}",
                pod=f"POD-S-{i:06d}",
                node_id=n.id,
                type=ctype,
                contracted_kw=rng.choice([4.0, 6.0, 7.0, 10.0, 15.0]),
                pv_kw=round(rng.uniform(3.0, 10.0), 1) if ctype == "prosumer" else None,
                address=f"Str. Sintetica {i}",
                geom={"type": "Point", "coordinates": [round(lon + dlon, 7), round(lat + dlat, 7)]},
            )
        )
    if not any(n.kind == "transformer_post" for n in nodes):
        raise ValueError(
            f"no transformer post found in {path}: check the file and config/sample_mapping.yaml"
        )
    return {"nodes": nodes, "edges": edges, "clients": clients, "techspecs": list(specs.values())}
