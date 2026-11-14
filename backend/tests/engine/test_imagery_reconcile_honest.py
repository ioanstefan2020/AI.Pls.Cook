"""R-p1-006: imagery reconciliation uses geometry + camera coverage only (no knowledge of planted edits)."""

import math

from gridtrust.contracts.network import load_network, to_metric
from gridtrust.detection.detector import ImageRecord
from gridtrust.engine.imagery import build_imagery_observations
from gridtrust.gisio.parse import parse_upload
from gridtrust.ingest.writer import write_network

LAT0, LON0 = 44.28, 26.06
M_LAT = 1 / 111_320
M_LON = 1 / (111_320 * math.cos(math.radians(LAT0)))


def _pt(east_m: float, north_m: float) -> list[float]:
    return [LON0 + east_m * M_LON, LAT0 + north_m * M_LAT]


def _network(tmp_path, poles: dict[str, list[float]]):
    import json

    fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"id": k, "kind": "pole"},
                "geometry": {"type": "Point", "coordinates": c},
            }
            for k, c in poles.items()
        ],
    }
    src = tmp_path / "legacy.geojson"
    src.write_text(json.dumps(fc))
    parts, _ = parse_upload(src.name, src.read_bytes(), src)
    write_network(tmp_path / "net", parts)
    return load_network(str(tmp_path / "net"))


def _da(i: str, c: list[float]) -> dict:
    return {
        "id": i,
        "kind": "pole",
        "geom": {"type": "Point", "coordinates": c},
        "geom_m": to_metric(*c),
        "sigma_m": 2.0,
        "score": 0.8,
        "n_images": 2,
        "method": "triangulated",
        "images": [],
        "detections": [],
    }


def _img(i: str, c: list[float], compass: float) -> ImageRecord:
    return ImageRecord(
        id=i,
        captured_at="2025-08-01T10:00:00Z",
        lon=c[0],
        lat=c[1],
        compass_deg=compass,
        hfov_deg=90,
        thumb_path="x.jpg",
    )


def test_moved_missing_ghost_from_geometry_only(tmp_path):
    net = _network(
        tmp_path,
        {
            "N-P-0010": _pt(0, 0),  # matched exactly: no attribute claim although the id was special before
            "P-MOVED": _pt(100, 0),  # detection 12 m east -> position claim
            "N-P-GHOST-01": _pt(300, 0),  # no detection, nobody looked -> nothing
            "P-SEEN-EMPTY": _pt(500, 0),  # no detection, 2 cameras facing it -> absent
        },
    )
    das = [_da("DA-1", _pt(0, 1)), _da("DA-2", _pt(112, 0)), _da("DA-NEW", _pt(800, 0))]
    imgs = [_img("c1", _pt(500, -15), 0.0), _img("c2", _pt(500, 15), 180.0)]
    obs = build_imagery_observations(detected_assets=das, images=imgs, network=net)
    by = {(o.claim, o.target_asset_id) for o in obs}
    assert ("exists", "N-P-0010") in by
    assert not any(o.claim == "attribute" for o in obs)
    assert ("position", "P-MOVED") in by
    assert not any(o.target_asset_id == "N-P-GHOST-01" for o in obs)
    assert ("absent", "P-SEEN-EMPTY") in by
    assert ("exists", None) in by  # DA-NEW: missing in GIS
