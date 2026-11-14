"""T-50: coverage tile math + decoding on a synthetic tile (no network)."""

import mapbox_vector_tile

from gridtrust.gisio.coverage import candidates, pixel_lonlat, points_in, summarize, tile_xy, tiles_for

BBOX = [26.0597, 44.2753, 26.0694, 44.2858]


def test_tile_of_ppc_area_matches_recorded_url():
    # ROUND2 6c: tiles.mapillary.com/.../2/14/9378/5939 covers the PPC bbox
    assert tile_xy(26.065, 44.28) == (9378, 5939)
    assert (9378, 5939) in tiles_for(BBOX)


def test_pixel_roundtrip():
    lon, lat = pixel_lonlat(9378, 5939, 0, 0, 4096)
    assert tile_xy(lon + 1e-9, lat - 1e-9) == (9378, 5939)


def test_points_in_bbox_and_summary():
    x, y = 9378, 5939
    inside = tile_xy(26.065, 44.28)
    assert inside == (x, y)
    # put one point at the pixel of (26.065, 44.28) and one far outside the bbox (tile corner)
    import math

    n = 2**14
    px = ((26.065 + 180) / 360 * n - x) * 4096
    py = ((1 - math.asinh(math.tan(math.radians(44.28))) / math.pi) / 2 * n - y) * 4096
    tile = mapbox_vector_tile.encode(
        [
            {
                "name": "point",
                "features": [
                    {
                        "geometry": f"POINT({px:.0f} {py:.0f})",
                        "properties": {"value": "object--support--utility-pole"},
                    },
                    {"geometry": "POINT(4095 4095)", "properties": {"value": "object--street-light"}},
                ],
            }
        ],
        default_options={"y_coord_down": True},
    )
    pts = points_in(tile, x, y, "point", BBOX)
    assert len(pts) == 1
    assert abs(pts[0]["lon"] - 26.065) < 1e-4 and abs(pts[0]["lat"] - 44.28) < 1e-4
    s = summarize([{"id": 1, "sequence_id": "a", "captured_at": 5}], pts)
    assert s["features"]["utility_pole"] == 1 and s["images"] == 1 and s["sequences"] == 1


def test_candidates_are_same_size_neighbours():
    c = candidates(BBOX)
    assert len(c) == 3
    w = c["west neighbour"]
    assert abs((w[2] - w[0]) - (BBOX[2] - BBOX[0])) < 1e-12 and w[2] == BBOX[0]
