"""Tests for imagery geometric calculations (tiles, bearings, hfov, b64 polygon decoding)."""

import math

from gridtrust.sources.imagery.geometry import (
    compute_bearing,
    compute_hfov,
    decode_b64_polygon_to_bbox,
    lonlat_to_tile,
    tile_to_lonlat,
    tiles_for_bbox,
)


def test_lonlat_tile_roundtrip():
    lon, lat = 26.0601, 44.2856
    zoom = 14
    xtile, ytile = lonlat_to_tile(lon, lat, zoom)
    recovered_lon, recovered_lat = tile_to_lonlat(xtile, ytile, zoom, px=0, py=0)
    # At zoom 14, tile width is ~0.022 degrees lon, so recovered lon is within tile span
    assert abs(recovered_lon - lon) < 0.03
    assert abs(recovered_lat - lat) < 0.03


def test_tiles_for_bbox():
    bbox = [26.0597, 44.2753, 26.0694, 44.2858]
    tiles = tiles_for_bbox(bbox, zoom=14)
    assert len(tiles) >= 1
    for xtile, ytile in tiles:
        assert isinstance(xtile, int)
        assert isinstance(ytile, int)


def test_compute_hfov():
    # If focal length parameter is None or zero, fallback to default
    assert compute_hfov(None, 1024, 768) == 72.5
    assert compute_hfov(0.0, 1024, 768) == 72.5

    # Known calculation: f = 1.0 (landscape 1024 x 768)
    # hfov = 2 * atan(1 / 2) = 2 * 0.4636 rad = ~53.1 deg
    hfov = compute_hfov(1.0, 1024, 768)
    assert round(hfov, 1) == 53.1

    # Portrait (768 x 1024):
    # hfov = 2 * atan((768/1024) / 2) = 2 * atan(0.375) = 2 * 0.3587 rad = ~41.1 deg
    hfov_p = compute_hfov(1.0, 768, 1024)
    assert round(hfov_p, 1) == 41.1


def test_compute_bearing_perspective():
    # Center of image (x = 512, width = 1024): delta is 0
    bearing_center = compute_bearing(
        compass_deg=90.0,
        bbox_px=[500, 100, 524, 200],  # cx = 512
        width=1024,
        height=768,
        hfov_deg=60.0,
        camera_type="perspective",
    )
    assert math.isclose(bearing_center, 90.0, abs_tol=0.2)

    # Right edge of image (x = 1024): delta is +hfov/2 (+30 deg)
    bearing_right = compute_bearing(
        compass_deg=90.0,
        bbox_px=[1020, 100, 1024, 200],  # cx ~ 1022 -> rel_x ~ 0.5
        width=1024,
        height=768,
        hfov_deg=60.0,
        camera_type="perspective",
    )
    assert math.isclose(bearing_right, 120.0, abs_tol=0.5)

    # Left edge of image (x = 0): delta is -hfov/2 (-30 deg) -> 90 - 30 = 60 deg
    bearing_left = compute_bearing(
        compass_deg=90.0,
        bbox_px=[0, 100, 8, 200],  # cx ~ 4 -> rel_x ~ -0.5
        width=1024,
        height=768,
        hfov_deg=60.0,
        camera_type="perspective",
    )
    assert math.isclose(bearing_left, 60.0, abs_tol=0.5)


def test_compute_bearing_spherical():
    # In spherical pano, 360 degrees covers the entire width
    bearing_right = compute_bearing(
        compass_deg=10.0,
        bbox_px=[1024, 100, 1024, 200],
        width=1024,
        height=512,
        camera_type="spherical",
    )
    # (10 + 0.5 * 360) % 360 = 190.0
    assert math.isclose(bearing_right, 190.0, abs_tol=0.5)


def test_decode_b64_polygon_fallback():
    # Invalid or empty geometry falls back to default center box
    box = decode_b64_polygon_to_bbox("", 1000, 1000)
    assert len(box) == 4
    assert box[0] < box[2]
    assert box[1] < box[3]
