"""As-observed GIS export (T-52, CONTRACTS.md section 5): DetectedAssets -> GeoJSON / KML.

Built 100% from detections: this is the baseline "as-observed" map of the demo. Input = DetectedAsset dicts
(contract shape, producer p2 T-81). Pure functions; the route lives in api/gis.
"""

from __future__ import annotations

from typing import Any
from xml.sax.saxutils import escape

PROPS = ("id", "kind", "has_transformer", "sigma_m", "score", "n_images", "method", "last_seen")


def to_feature(da: dict[str, Any]) -> dict[str, Any]:
    props = {k: da.get(k) for k in PROPS}
    props["source"] = "imagery"
    return {"type": "Feature", "id": da["id"], "geometry": da["geom"], "properties": props}


def to_geojson(assets: list[dict[str, Any]]) -> dict[str, Any]:
    return {"type": "FeatureCollection", "features": [to_feature(a) for a in assets if a.get("geom")]}


def _fmt(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def to_kml(assets: list[dict[str, Any]], name: str = "GridTrust as-observed") -> str:
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
        f"<name>{escape(name)}</name>",
    ]
    for f in to_geojson(assets)["features"]:
        lon, lat = f["geometry"]["coordinates"][:2]
        data = "".join(
            f'<Data name="{k}"><value>{escape(_fmt(v))}</value></Data>' for k, v in f["properties"].items()
        )
        out.append(
            f"<Placemark><name>{escape(str(f['id']))}</name><ExtendedData>{data}</ExtendedData>"
            f"<Point><coordinates>{lon},{lat},0</coordinates></Point></Placemark>"
        )
    out.append("</Document></kml>")
    return "\n".join(out)
