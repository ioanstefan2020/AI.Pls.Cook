"""Geometric calculations for Mapillary vector tiles, coordinates, and camera bearings."""

from __future__ import annotations

import base64
import math
from typing import Any

import mapbox_vector_tile


def tile_to_lonlat(
    xtile: int, ytile: int, zoom: int, px: float, py: float, extent: int = 4096
) -> tuple[float, float]:
    """Convert tile pixel coordinates (px, py) to WGS84 (lon, lat) degrees."""
    n = 2.0**zoom
    lon_deg = (xtile + px / extent) / n * 360.0 - 180.0
    lat_rad = math.atan(math.sinh(math.pi * (1.0 - 2.0 * (ytile + (extent - py) / extent) / n)))
    lat_deg = math.degrees(lat_rad)
    return round(lon_deg, 7), round(lat_deg, 7)


def lonlat_to_tile(lon_deg: float, lat_deg: float, zoom: int) -> tuple[int, int]:
    """Convert WGS84 (lon, lat) to tile coordinates (xtile, ytile)."""
    n = 2.0**zoom
    xtile = int((lon_deg + 180.0) / 360.0 * n)
    lat_rad = math.radians(lat_deg)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return xtile, ytile


def tiles_for_bbox(bbox: list[float], zoom: int = 14) -> list[tuple[int, int]]:
    """Return all (xtile, ytile) pairs covering bbox [minx, miny, maxx, maxy]."""
    minx, miny, maxx, maxy = bbox
    x0, y1 = lonlat_to_tile(minx, miny, zoom)
    x1, y0 = lonlat_to_tile(maxx, maxy, zoom)
    tiles = []
    for x in range(min(x0, x1), max(x0, x1) + 1):
        for y in range(min(y0, y1), max(y0, y1) + 1):
            tiles.append((x, y))
    return tiles


def compute_hfov(focal_param: float | None, width: int, height: int) -> float:
    """Compute horizontal field of view in degrees from OpenSfM normalised focal length f.

    OpenSfM normalises focal length by max(width, height).
    Landscape (W >= H): hfov = 2 * atan(1 / (2 * f))
    Portrait (W < H):  hfov = 2 * atan((W / H) / (2 * f))
    """
    if not focal_param or focal_param <= 0:
        return 72.5  # Standard smartphone perspective default

    if width >= height:
        hfov_rad = 2.0 * math.atan(1.0 / (2.0 * focal_param))
    else:
        hfov_rad = 2.0 * math.atan((width / height) / (2.0 * focal_param))
    return round(math.degrees(hfov_rad), 1)


def decode_b64_polygon_to_bbox(
    b64_geometry: str,
    target_width: int,
    target_height: int,
    extent: int = 4096,
) -> list[int]:
    """Decode Mapillary base64 protobuf vector tile geometry to pixel bounding box [x0, y0, x1, y1]."""
    raw_tile = base64.b64decode(b64_geometry)
    decoded: dict[str, Any] = mapbox_vector_tile.decode(raw_tile)

    xs: list[float] = []
    ys: list[float] = []
    for layer in decoded.values():
        for feat in layer.get("features", []):
            geom = feat.get("geometry", {})
            coords = geom.get("coordinates", [])
            # Coordinates can be Polygon (list of rings) or MultiPolygon
            flat_pts = _flatten_coords(coords)
            for pt in flat_pts:
                xs.append(pt[0])
                ys.append(pt[1])

    if not xs or not ys:
        # Default box in center of thumbnail if polygon is empty
        cx, cy = target_width // 2, target_height // 2
        return [cx - 20, cy - 80, cx + 20, cy + 80]

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    scale_x = target_width / extent
    scale_y = target_height / extent

    x0 = int(round(min_x * scale_x))
    x1 = int(round(max_x * scale_x))
    y0 = int(round(min_y * scale_y))
    y1 = int(round(max_y * scale_y))

    # Clamp bounds to image size
    x0 = max(0, min(target_width - 1, x0))
    x1 = max(x0 + 1, min(target_width, x1))
    y0 = max(0, min(target_height - 1, y0))
    y1 = max(y0 + 1, min(target_height, y1))

    return [x0, y0, x1, y1]


def _flatten_coords(coords: Any) -> list[list[float]]:
    if not coords:
        return []
    if isinstance(coords[0], (int, float)):
        return [coords]
    pts: list[list[float]] = []
    for item in coords:
        pts.extend(_flatten_coords(item))
    return pts


def compute_bearing(
    compass_deg: float,
    bbox_px: list[int],
    width: int,
    height: int,
    hfov_deg: float | None = None,
    camera_type: str = "perspective",
) -> float:
    """Compute azimuth ray from camera location to center of detection box.

    For perspective: bearing = compass + (cx/width - 0.5) * hfov (or atan formula)
    For spherical (360 pano): bearing = compass + (cx/width - 0.5) * 360
    """
    cx = (bbox_px[0] + bbox_px[2]) / 2.0
    rel_x = (cx / width) - 0.5

    if camera_type == "spherical" or hfov_deg is None:
        delta_deg = rel_x * 360.0
    else:
        delta_deg = rel_x * hfov_deg

    bearing = (compass_deg + delta_deg) % 360.0
    return round(bearing, 1)
