"""`make coverage` (T-50): Mapillary coverage of the demo area and nearby candidates, from vector tiles.

Graph API bbox search returns nothing for our token (ROUND2 6c), so this decodes the public z14 vector tiles:
  coverage  mly1_public layer "image"            -> images (properties: id, sequence_id, captured_at, ...)
  features  mly_map_feature_point layer "point"  -> map features (property value = class)
Counts only points inside each bbox. Needs MAPILLARY_TOKEN (server-side env, never printed).

  python -m gridtrust.gisio.coverage [--bbox minx,miny,maxx,maxy] [--json]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

import httpx
import mapbox_vector_tile

from gridtrust.api.config import AREA_BBOX, AREA_NAME

Z = 14
TILE_URLS = {
    "images": "https://tiles.mapillary.com/maps/vtp/mly1_public/2/{z}/{x}/{y}",
    "features": "https://tiles.mapillary.com/maps/vtp/mly_map_feature_point/2/{z}/{x}/{y}",
}
CLASSES = {
    "object--support--utility-pole": "utility_pole",
    "object--street-light": "street_light",
    "object--junction-box": "junction_box",
}


def tile_xy(lon: float, lat: float, z: int = Z) -> tuple[int, int]:
    n = 2**z
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y


def pixel_lonlat(x: int, y: int, px: float, py: float, extent: int, z: int = Z) -> tuple[float, float]:
    """Tile pixel (y down) -> lon, lat (WGS84)."""
    n = 2**z
    lon = (x + px / extent) / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + py / extent) / n))))
    return lon, lat


def tiles_for(bbox: list[float], z: int = Z) -> list[tuple[int, int]]:
    x0, y0 = tile_xy(bbox[0], bbox[3], z)  # top-left
    x1, y1 = tile_xy(bbox[2], bbox[1], z)  # bottom-right
    return [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def points_in(tile_bytes: bytes, x: int, y: int, layer: str, bbox: list[float]) -> list[dict]:
    """Decode one tile; return the properties (+ lon, lat) of Point features of `layer` inside bbox."""
    layers = mapbox_vector_tile.decode(tile_bytes, default_options={"y_coord_down": True})
    lay = layers.get(layer)
    if not lay:
        return []
    ext = lay.get("extent", 4096)
    out = []
    for f in lay["features"]:
        g = f["geometry"]
        if g["type"] != "Point":
            continue
        lon, lat = pixel_lonlat(x, y, g["coordinates"][0], g["coordinates"][1], ext)
        if bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]:
            out.append({**f["properties"], "lon": lon, "lat": lat})
    return out


def summarize(images: list[dict], features: list[dict]) -> dict:
    counts = {v: 0 for v in CLASSES.values()}
    for f in features:
        k = CLASSES.get(f.get("value"))
        if k:
            counts[k] += 1
    dates = sorted(str(i["captured_at"]) for i in images if i.get("captured_at") is not None)
    return {
        "images": len({i.get("id") for i in images}),
        "sequences": len({i.get("sequence_id") for i in images if i.get("sequence_id")}),
        "panoramas": sum(1 for i in images if i.get("is_pano")),
        "features": counts,
        "captured_at_range": [dates[0], dates[-1]] if dates else None,
    }


def candidates(bbox: list[float]) -> dict[str, list[float]]:
    """Demo area plus two neighbours of the same size (west, east): the 'nearby candidate areas'."""
    w = bbox[2] - bbox[0]
    return {
        AREA_NAME: bbox,
        "west neighbour": [bbox[0] - w, bbox[1], bbox[0], bbox[3]],
        "east neighbour": [bbox[2], bbox[1], bbox[2] + w, bbox[3]],
    }


def area_coverage(client: httpx.Client, token: str, bbox: list[float]) -> dict:
    images: list[dict] = []
    features: list[dict] = []
    for x, y in tiles_for(bbox):
        for kind, layer, sink in (("images", "image", images), ("features", "point", features)):
            r = client.get(TILE_URLS[kind].format(z=Z, x=x, y=y), params={"access_token": token})
            if r.status_code == 200 and r.content:
                sink.extend(points_in(r.content, x, y, layer, bbox))
            elif r.status_code not in (200, 204, 404):
                raise RuntimeError(f"{kind} tile {Z}/{x}/{y}: HTTP {r.status_code}")
    return {"bbox": bbox, **summarize(images, features)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bbox", help="minx,miny,maxx,maxy (default: the demo area of /api/config)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    token = os.environ.get("MAPILLARY_TOKEN", "").strip()
    if not token:
        print("coverage: MAPILLARY_TOKEN is not set (put it in .env; never commit it)", file=sys.stderr)
        return 2
    bbox = [float(v) for v in a.bbox.split(",")] if a.bbox else AREA_BBOX
    with httpx.Client(timeout=30, headers={"User-Agent": "gridtrust-coverage/0.1"}) as c:
        report = {name: area_coverage(c, token, b) for name, b in candidates(bbox).items()}
    if a.json:
        print(json.dumps(report, indent=2))
    else:
        for name, r in report.items():
            f = r["features"]
            print(
                f"{name:16s} images={r['images']:5d} sequences={r['sequences']:3d} pano={r['panoramas']:4d} "
                f"poles={f['utility_pole']:4d} street_lights={f['street_light']:4d} "
                f"junction_boxes={f['junction_box']:3d} captured={r['captured_at_range']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
