"""Profile a GIS sample (KML/KMZ, or any file GeoPandas can read) for T-01 / R-003.

    uv run python -m gridtrust.ingest.profile data/raw/ppc_sample/<file> [--md <report.md>]

Reports per layer (KML folder path): feature count, geometry types, CRS, bbox, attribute fields with
null rates, distinct counts and sample values, id-like and date-like fields, name uniqueness, and
total line length in metres (EPSG:3844). Prints only aggregates and field names - never raw values
of client codes, PODs or addresses (field values are truncated samples of non-personal columns).
"""

from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pyproj import Transformer

from gridtrust.ingest.kml import Placemark, read_kml

_TO_3844 = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True)
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}|^\d{1,2}[./]\d{1,2}[./]\d{2,4}$")
_PERSONAL = re.compile(r"pod|cnp|client|abonat|adresa|address|nume|telefon|email", re.I)


@dataclass
class FieldProfile:
    name: str
    n: int = 0
    nulls: int = 0
    values: Counter = field(default_factory=Counter)

    @property
    def null_rate(self) -> float:
        return self.nulls / self.n if self.n else 0.0

    @property
    def is_date(self) -> bool:
        vals = [v for v in self.values if v]
        return bool(vals) and sum(1 for v in vals if _DATE.match(v)) / len(vals) > 0.8

    @property
    def is_id(self) -> bool:
        nonnull = self.n - self.nulls
        return nonnull >= 10 and len(self.values) == nonnull


@dataclass
class LayerProfile:
    name: str
    count: int = 0
    geom_types: Counter = field(default_factory=Counter)
    fields: dict[str, FieldProfile] = field(default_factory=dict)
    names: Counter = field(default_factory=Counter)
    bbox: list[float] = field(default_factory=lambda: [180.0, 90.0, -180.0, -90.0])
    length_m: float = 0.0


def _iter_coords(g: dict[str, Any]):
    t = g["type"]
    if t == "Point":
        yield g["coordinates"]
    elif t == "LineString":
        yield from g["coordinates"]
    elif t == "Polygon":
        yield from g["coordinates"][0]
    elif t == "GeometryCollection":
        for p in g["geometries"]:
            yield from _iter_coords(p)


def _lines(g: dict[str, Any]):
    if g["type"] == "LineString":
        yield g["coordinates"]
    elif g["type"] == "GeometryCollection":
        for p in g["geometries"]:
            yield from _lines(p)


def _len_m(coords: list[list[float]]) -> float:
    pts = [_TO_3844.transform(c[0], c[1]) for c in coords]
    return sum(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 for a, b in zip(pts, pts[1:], strict=False))


def _geom_label(g: dict[str, Any] | None) -> str:
    if g is None:
        return "none"
    if g["type"] == "GeometryCollection":
        inner = Counter(p["type"] for p in g["geometries"])
        return "Multi(" + ",".join(f"{k}x{v}" if v > 1 else k for k, v in sorted(inner.items())) + ")"
    return g["type"]


def profile_placemarks(pms: list[Placemark]) -> dict[str, LayerProfile]:
    layers: dict[str, LayerProfile] = {}
    keys_by_layer: dict[str, set[str]] = defaultdict(set)
    for pm in pms:
        keys_by_layer[pm.folder or "(root)"].update(pm.attrs)
    for pm in pms:
        lname = pm.folder or "(root)"
        lp = layers.setdefault(lname, LayerProfile(lname))
        lp.count += 1
        lp.geom_types[_geom_label(pm.geometry)] += 1
        lp.names[pm.name or ""] += 1
        if pm.geometry:
            for x, y in _iter_coords(pm.geometry):
                lp.bbox = [min(lp.bbox[0], x), min(lp.bbox[1], y), max(lp.bbox[2], x), max(lp.bbox[3], y)]
            lp.length_m += sum(_len_m(c) for c in _lines(pm.geometry))
        for k in keys_by_layer[lname]:
            fp = lp.fields.setdefault(k, FieldProfile(k))
            fp.n += 1
            v = (pm.attrs.get(k) or "").strip()
            if v == "":
                fp.nulls += 1
            else:
                fp.values[v] += 1
    return layers


def profile_file(path: str | Path) -> dict[str, LayerProfile]:
    p = Path(path)
    if p.suffix.lower() in (".kml", ".kmz"):
        return profile_placemarks(read_kml(p))
    import geopandas as gpd  # other formats: one layer per file

    gdf = gpd.read_file(p).to_crs("EPSG:4326")
    pms = [
        Placemark(
            p.stem,
            None,
            row.geometry.__geo_interface__ if row.geometry is not None else None,
            {c: ("" if row[c] is None else str(row[c])) for c in gdf.columns if c != "geometry"},
        )
        for _, row in gdf.iterrows()
    ]
    return profile_placemarks(pms)


def _sample(fp: FieldProfile) -> str:
    if _PERSONAL.search(fp.name):
        return "(personal field: values not shown)"
    top = [v[:24] for v, _ in fp.values.most_common(4)]
    return ", ".join(top)


def to_markdown(path: str, layers: dict[str, LayerProfile]) -> str:
    total = sum(lp.count for lp in layers.values())
    out = [
        f"## Machine profile of `{Path(path).name}`",
        "",
        f"CRS: EPSG:4326 (KML is always WGS84). Layers: {len(layers)}. Features: {total}.",
        "",
        "| layer | features | geometry | distinct names | line length m | bbox (lon/lat) |",
        "|---|---|---|---|---|---|",
    ]
    for lp in layers.values():
        geo = ", ".join(f"{k} {v}" for k, v in lp.geom_types.most_common())
        bb = ", ".join(f"{c:.5f}" for c in lp.bbox) if lp.bbox[0] <= lp.bbox[2] else "-"
        out.append(f"| {lp.name} | {lp.count} | {geo} | {len(lp.names)} | {lp.length_m:.0f} | {bb} |")
    out.append("")
    for lp in layers.values():
        if not lp.fields:
            continue
        hdr = "| field | null rate | distinct | id-like | date-like | sample values |"
        out += [f"### {lp.name}", "", hdr, "|---|---|---|---|---|---|"]
        for fp in sorted(lp.fields.values(), key=lambda f: f.name):
            out.append(
                f"| {fp.name} | {fp.null_rate:.0%} | {len(fp.values)} | {'yes' if fp.is_id else ''} | "
                f"{'yes' if fp.is_date else ''} | {_sample(fp)} |"
            )
        out.append("")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path")
    ap.add_argument("--md", help="write the markdown report here")
    a = ap.parse_args()
    md = to_markdown(a.path, profile_file(a.path))
    if a.md:
        Path(a.md).write_text(md + "\n", encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
