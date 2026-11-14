"""Read KML/KMZ (the PPC sample format) into flat placemark records. Stdlib only.

Each record: folder path, name, geometry (GeoJSON, EPSG:4326 - KML is always WGS84), and the
attributes parsed from the HTML description table (<td>key</td><td>value</td> rows), plus
ExtendedData/SimpleData if present.
"""

from __future__ import annotations

import html
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

_TD_PAIR = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>\s*<t[dh][^>]*>(.*?)</t[dh]>", re.I | re.S)
_TAG = re.compile(r"<[^>]+>")


@dataclass
class Placemark:
    folder: str
    name: str | None
    geometry: dict[str, Any] | None
    attrs: dict[str, str] = field(default_factory=dict)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child(el: ET.Element, name: str) -> ET.Element | None:
    for c in el:
        if _local(c.tag) == name:
            return c
    return None


def _text(el: ET.Element | None) -> str | None:
    if el is None or el.text is None:
        return None
    t = el.text.strip()
    return t or None


def _coords(text: str | None) -> list[list[float]]:
    out: list[list[float]] = []
    for tok in re.sub(r"\s*,\s*", ",", text or "").split():  # "26.1, 44.4" -> "26.1,44.4"
        parts = tok.split(",")
        if len(parts) >= 2:
            out.append([float(parts[0]), float(parts[1])])
    return out


def _geom(el: ET.Element) -> dict[str, Any] | None:
    kind = _local(el.tag)
    if kind == "Point":
        c = _coords(_text(_child(el, "coordinates")))
        return {"type": "Point", "coordinates": c[0]} if c else None
    if kind == "LineString":
        c = _coords(_text(_child(el, "coordinates")))
        return {"type": "LineString", "coordinates": c} if len(c) >= 2 else None
    if kind == "Polygon":
        outer = el.find(".//{*}outerBoundaryIs//{*}coordinates")
        c = _coords(_text(outer))
        return {"type": "Polygon", "coordinates": [c]} if c else None
    if kind == "MultiGeometry":
        parts = [g for g in (_geom(c) for c in el) if g]
        return {"type": "GeometryCollection", "geometries": parts} if parts else None
    return None


def parse_description(desc: str | None) -> dict[str, str]:
    """HTML table rows -> {key: value}. Empty cells are kept as ''."""
    if not desc:
        return {}
    out: dict[str, str] = {}
    for k, v in _TD_PAIR.findall(desc):
        key = html.unescape(_TAG.sub("", k)).strip().rstrip(":")
        val = html.unescape(_TAG.sub("", v)).strip()
        if key and key not in out:
            out[key] = val
    return out


def _walk(el: ET.Element, path: list[str], out: list[Placemark]) -> None:
    for c in el:
        tag = _local(c.tag)
        if tag in ("Folder", "Document"):
            name = _text(_child(c, "name"))
            _walk(c, path + ([name] if name and tag == "Folder" else []), out)
        elif tag == "Placemark":
            geom = None
            for g in c:
                if _local(g.tag) in ("Point", "LineString", "Polygon", "MultiGeometry"):
                    geom = _geom(g)
                    break
            attrs = parse_description(_text(_child(c, "description")))
            for sd in c.iter():
                if _local(sd.tag) in ("SimpleData", "Data"):
                    key = sd.get("name")
                    val = _text(_child(sd, "value")) if _local(sd.tag) == "Data" else _text(sd)
                    if key:
                        attrs.setdefault(key, val or "")
            out.append(Placemark(" / ".join(path), _text(_child(c, "name")), geom, attrs))


def read_kml_bytes(data: bytes) -> list[Placemark]:
    root = ET.fromstring(data)
    out: list[Placemark] = []
    _walk(root, [], out)
    return out


def read_kml(path: str | Path) -> list[Placemark]:
    """Read a .kml or .kmz file. A KMZ may hold several .kml files: all are read (doc.kml first)."""
    p = Path(path)
    if p.suffix.lower() == ".kmz":
        out: list[Placemark] = []
        with zipfile.ZipFile(p) as z:
            kmls = [n for n in z.namelist() if n.lower().endswith(".kml")]
            names = sorted(kmls, key=lambda n: n != "doc.kml")
            for n in names:
                out.extend(read_kml_bytes(z.read(n)))
        return out
    return read_kml_bytes(p.read_bytes())
