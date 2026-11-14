"""T-52: as-observed export (GeoJSON + KML) built only from DetectedAssets (contract shape, section 5)."""

import xml.etree.ElementTree as ET

from gridtrust.gisio.export_observed import to_geojson, to_kml
from gridtrust.ingest.kml import read_kml_bytes

DA = {
    "id": "DA-0042",
    "kind": "pole",
    "has_transformer": True,
    "geom": {"type": "Point", "coordinates": [26.06540, 44.28060]},
    "geom_m": [583120.4, 301845.2],
    "sigma_m": 2.8,
    "score": 0.79,
    "n_images": 4,
    "method": "triangulated",
    "detections": ["det:a"],
    "images": ["mly:1"],
    "first_seen": "2024-05-02",
    "last_seen": "2025-08-14",
}


def test_geojson_properties_match_contract():
    fc = to_geojson([DA, {**DA, "id": "DA-x", "geom": None}])
    assert len(fc["features"]) == 1
    p = fc["features"][0]["properties"]
    assert p == {
        "id": "DA-0042",
        "kind": "pole",
        "has_transformer": True,
        "sigma_m": 2.8,
        "score": 0.79,
        "n_images": 4,
        "method": "triangulated",
        "last_seen": "2025-08-14",
        "source": "imagery",
    }
    assert fc["features"][0]["geometry"]["coordinates"] == [26.0654, 44.2806]


def test_kml_is_valid_and_reads_back_with_our_kml_reader():
    kml = to_kml([DA, {**DA, "id": "DA-<&>"}])
    ET.fromstring(kml)  # well-formed
    pms = read_kml_bytes(kml.encode())
    assert len(pms) == 2


def test_export_routes_serve_detected_assets(tmp_path, monkeypatch):
    import json

    from fastapi.testclient import TestClient

    from gridtrust.main import app

    p = tmp_path / "detected_assets.json"
    p.write_text(json.dumps([DA]))
    monkeypatch.setenv("DETECTED_ASSETS_PATH", str(p))
    c = TestClient(app)
    fc = c.get("/api/export/observed.geojson").json()
    assert [f["properties"]["id"] for f in fc["features"]] == ["DA-0042"]
    r = c.get("/api/export/observed.kml")
    assert r.status_code == 200 and "kml" in r.headers["content-type"]
    assert len(read_kml_bytes(r.content)) == 1
