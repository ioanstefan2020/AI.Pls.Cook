"""R-007 network API (layers, asset detail with TechSpec, zones) and R-008 search, on the fixture town."""

import pytest
from fastapi.testclient import TestClient

from gridtrust.main import app
from gridtrust.network.store import reload_network


@pytest.fixture(scope="module")
def client(monkeypatch_module):
    monkeypatch_module.setenv("NETWORK_DIR", "data/fixtures/mini")
    reload_network()
    yield TestClient(app)
    reload_network()


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


def test_r007_network_layers_geojson(client):
    d = client.get("/api/network").json()
    assert set(d) == {"nodes", "edges", "clients"}
    assert len(d["nodes"]["features"]) == 122 and len(d["edges"]["features"]) == 124
    p = next(f for f in d["edges"]["features"] if f["properties"]["id"] == "E-0451")["properties"]
    assert {"trust", "band", "coverage", "synthetic_evidence", "from_node", "zone_id"} <= set(p)
    assert "geom" not in p and p["zone_id"] == "Z-N-PT-0012"


def test_r007_network_layer_and_bbox_filter(client):
    d = client.get("/api/network?layers=nodes&bbox=0,0,1,1").json()
    assert d["nodes"]["features"] == [] and d["edges"]["features"] == []
    assert client.get("/api/network?bbox=bad").status_code == 422


def test_r007_asset_detail_with_techspec_and_trust(client):
    d = client.get("/api/assets/E-0451").json()
    assert d["asset_type"] == "edge" and d["asset"]["id"] == "E-0451"
    assert d["techspec"] is not None and d["techspec"]["spec_code"] == d["asset"]["spec_code"]
    assert d["trust"]["asset_id"] == "E-0451" and d["trust"]["band"] in ("green", "amber", "red", "grey")
    assert d["observations"] == [] or isinstance(d["observations"], list)
    assert client.get("/api/assets/N-PT-0012").json()["asset_type"] == "node"
    assert client.get("/api/assets/NOPE").status_code == 404


def test_r007_zones_polygons_counts_trust(client):
    fc = client.get("/api/zones").json()
    ids = [f["properties"]["id"] for f in fc["features"]]
    assert ids == ["Z-N-PT-0012", "Z-N-PT-0013", "Z-N-PT-0014"]
    z = fc["features"][0]
    assert z["geometry"]["type"] == "Polygon"
    assert z["properties"]["n_clients"] > 0 and z["properties"]["n_assets"] > 40
    assert z["properties"]["trust"] is not None and z["properties"]["name"]


def test_r008_search_by_id_code_pod_address(client):
    assert client.get("/api/search?q=N-PT-0012").json()["results"][0]["id"] == "N-PT-0012"
    assert client.get("/api/search?q=e-0451").json()["results"][0]["id"] == "E-0451"
    r = client.get("/api/search?q=C-000123").json()["results"]
    assert r and r[0]["kind"] == "service_point" and r[0]["geom"]["type"] == "Point"
    assert len(client.get("/api/search?q=N-").json()["results"]) == 20
    assert client.get("/api/search?q=").json() == {"results": []}


def test_r005_topology_report_endpoint(client):
    r = client.get("/api/topology").json()
    assert r["counts"]["zones"] == 3 and r["broken_edges"] == [] and "loops" in r


def test_r033_trace_endpoint(client):
    r = client.get("/api/trace/N-SP-0123").json()
    assert r["pt_id"] == "N-PT-0012" and r["path"][-1] == "N-PT-0012"
    assert client.get("/api/trace/NOPE").status_code == 404


def test_r007_inverted_or_nan_bbox_422(client):
    assert client.get("/api/network?bbox=2,2,1,1").status_code == 422
    assert client.get("/api/network?bbox=nan,0,1,1").status_code == 422


def test_t55_asset_has_imagery_fields_even_without_detections(client):
    """T-55 / R-p1-009: /api/assets/{id} gains imagery[] and street_view (empty/null without imagery)."""
    from gridtrust.network.store import get_network

    aid = next(iter(get_network().nodes())).id
    body = client.get(f"/api/assets/{aid}").json()
    assert isinstance(body["imagery"], list) and "street_view" in body


def test_review_fixes_client_asset_and_bbox(client):
    """Review findings (p1): client codes resolve in /api/assets; bbox rejects inf; crossing edges kept."""
    from gridtrust.network.store import get_network

    code = next(iter(get_network().clients())).code
    r = client.get(f"/api/assets/{code}")
    assert r.status_code == 200 and r.json()["asset_type"] == "client"
    assert client.get("/api/network?bbox=-inf,-inf,inf,inf").status_code == 422
    e = next(e for e in get_network().edges() if e.geom and len(e.geom["coordinates"]) >= 2)
    (x0, y0), (x1, y1) = e.geom["coordinates"][0][:2], e.geom["coordinates"][-1][:2]
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    d = 1e-6
    ids = [
        f["properties"]["id"]
        for f in client.get(f"/api/network?bbox={mx - d},{my - d},{mx + d},{my + d}").json()["edges"][
            "features"
        ]
    ]
    assert e.id in ids or len(e.geom["coordinates"]) > 2


def test_detected_asset_panel_and_route(client, tmp_path, monkeypatch):
    """R-p1-009/R-p1-008: a clicked detected asset (DA-*) opens a panel and can be routed to."""
    import json

    da = {
        "id": "DA-T1",
        "kind": "pole",
        "geom": {"type": "Point", "coordinates": [26.06, 44.28]},
        "images": [],
    }
    p = tmp_path / "da.json"
    p.write_text(json.dumps([da]))
    monkeypatch.setenv("DETECTED_ASSETS_PATH", str(p))
    monkeypatch.setenv("ROUTING_OFFLINE", "1")
    monkeypatch.setenv("ROUTING_CACHE_DIR", str(tmp_path / "rc"))
    r = client.get("/api/assets/DA-T1")
    assert r.status_code == 200 and r.json()["asset_type"] == "detected"
    assert r.json()["asset"]["kind"] == "pole"
    assert r.json()["trust"]["band"] == "grey"
    rt = client.get("/api/route/DA-T1")
    assert rt.status_code == 200 and rt.json()["router"] == "straight_line"
    assert client.get("/api/assets/DA-NOPE").status_code == 404
