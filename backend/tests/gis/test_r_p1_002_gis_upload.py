"""R-p1-002: an uploaded GIS file (.kmz, .kml, .geojson) becomes the active dataset the engine compares
against, keeping every raw attribute (Node.attrs["raw"] / Edge.attrs["raw"]). No database: the engine
rebuild is faked (and made to fail once to check activation still switches the network)."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gridtrust.engine import service
from gridtrust.main import app
from gridtrust.network import store

REPO = Path(__file__).resolve().parents[3]
PPC_KMZ = REPO / "data" / "raw" / "ppc_sample" / "Retea_JT_PTAB_7812.kmz"

GEOJSON = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [26.0650, 44.2800]},
            "properties": {"id": "PT-1", "kind": "transformer_post", "OBJECTID": 7, "Denumire": "PT test"},
        },
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [26.0660, 44.2800]},
            "properties": {"id": "P-1", "type": "stalp beton", "OBJECTID": 8},
        },
        {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [[26.0650, 44.2800], [26.0660, 44.2800]]},
            "properties": {"OBJECTID": 9, "Tip": "LEA"},
        },
        {"type": "Feature", "geometry": None, "properties": {"OBJECTID": 10}},
    ],
}

KML = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><Folder><name>Stalpi</name>
<Placemark><name>S1</name><ExtendedData><Data name="Cod"><value>A1</value></Data></ExtendedData>
<Point><coordinates>26.0650,44.2800,0</coordinates></Point></Placemark>
<Placemark><name>S2</name><ExtendedData><Data name="Cod"><value>A2</value></Data></ExtendedData>
<Point><coordinates>26.0655,44.2800,0</coordinates></Point></Placemark>
<Placemark><name>L1</name><LineString>
<coordinates>26.0650,44.2800 26.0655,44.2800 26.0657,44.2801</coordinates>
</LineString></Placemark>
</Folder></Document></kml>"""


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("GIS_DATASETS_DIR", str(tmp_path / "datasets"))
    monkeypatch.delenv("NETWORK_DIR", raising=False)
    calls: list[int] = []
    monkeypatch.setattr(service, "rebuild", lambda: calls.append(1) or {"assets_changed": 0})
    monkeypatch.setattr(service, "reset_state", lambda: calls.append(0))
    monkeypatch.setattr(service, "get_state", lambda: type("S", (), {"discrepancies": []})())
    with TestClient(app) as c:
        c.rebuild_calls = calls
        yield c
    monkeypatch.delenv("NETWORK_DIR", raising=False)
    store.reload_network()


def _up(c, name, data, role="legacy", label="Legacy GIS (test)"):
    return c.post("/api/gis/upload", files={"file": (name, data)}, data={"name": label, "role": role})


def test_geojson_upload_list_activate_keeps_raw(client):
    r = _up(client, "legacy.geojson", json.dumps(GEOJSON).encode())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["dataset_id"] == "ds-legacy-01"
    assert (body["n_nodes"], body["n_edges"]) == (2, 1)
    assert any("geometry" in w for w in body["warnings"])  # the feature without geometry is reported

    lst = client.get("/api/gis/datasets").json()
    assert lst["active"] is None
    item = lst["items"][0]
    assert item["dataset_id"] == "ds-legacy-01" and item["role"] == "legacy"
    assert item["source_file"] == "legacy.geojson" and item["uploaded_at"]

    a = client.post("/api/gis/datasets/ds-legacy-01/activate")
    assert a.status_code == 200, a.text
    assert a.json()["active"] == "ds-legacy-01" and a.json()["open_discrepancies"] == 0
    assert isinstance(a.json()["rebuild_ms"], int) and client.rebuild_calls == [0, 1]
    assert client.get("/api/gis/datasets").json()["active"] == "ds-legacy-01"

    net = store.get_network()
    pt = net.get("PT-1")
    assert pt.kind == "transformer_post" and pt.attrs["raw"] == GEOJSON["features"][0]["properties"]
    assert net.get("P-1").kind == "pole"  # "stalp beton" is no NodeKind: default pole
    (edge,) = net.edges()
    assert edge.attrs["raw"] == {"OBJECTID": 9, "Tip": "LEA"}
    assert {edge.from_node, edge.to_node} == {"PT-1", "P-1"}  # endpoints snapped, no junctions added

    feats = client.get("/api/network?layers=nodes").json()["nodes"]["features"]
    assert {f["properties"]["id"] for f in feats} == {"PT-1", "P-1"}


def test_second_upload_numbers_up(client):
    data = json.dumps(GEOJSON).encode()
    assert _up(client, "a.geojson", data).json()["dataset_id"] == "ds-legacy-01"
    assert _up(client, "b.geojson", data).json()["dataset_id"] == "ds-legacy-02"
    assert _up(client, "c.geojson", data, role="observed").json()["dataset_id"] == "ds-observed-01"


def test_kml_and_kmz_upload(client):
    r = _up(client, "net.kml", KML.encode(), role="reference")
    assert r.status_code == 200, r.text
    assert (r.json()["n_nodes"], r.json()["n_edges"]) == (3, 1)  # far line end -> junction node
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("doc.kml", KML)
    r2 = _up(client, "net.kmz", buf.getvalue(), role="reference")
    assert r2.status_code == 200, r2.text
    ds = r2.json()["dataset_id"]
    assert client.post(f"/api/gis/datasets/{ds}/activate").status_code == 200
    raws = [n.attrs.get("raw") for n in store.get_network().nodes()]
    assert {"Cod": "A1", "name": "S1"} in raws and {"Cod": "A2", "name": "S2"} in raws


def test_activate_without_database_still_switches(client, monkeypatch):
    def boom():
        raise RuntimeError("no database")

    monkeypatch.setattr(service, "rebuild", boom)
    ds = _up(client, "x.geojson", json.dumps(GEOJSON).encode()).json()["dataset_id"]
    a = client.post(f"/api/gis/datasets/{ds}/activate")
    assert a.status_code == 200
    assert a.json()["open_discrepancies"] is None and a.json()["warnings"]
    assert store.get_network().get("PT-1") is not None


def test_restore_active_after_restart(client):
    from gridtrust.gisio import datasets

    ds = _up(client, "x.geojson", json.dumps(GEOJSON).encode()).json()["dataset_id"]
    client.post(f"/api/gis/datasets/{ds}/activate")
    store.reload_network()
    import os

    os.environ.pop("NETWORK_DIR")
    assert datasets.restore_active() == ds
    assert store.get_network().get("PT-1") is not None


def test_bad_inputs(client):
    assert _up(client, "x.shp", b"abc").status_code == 400
    assert "not valid" in _up(client, "x.geojson", b"{nope").json()["detail"]
    assert _up(client, "x.kml", b"<kml").status_code == 400
    assert _up(client, "x.geojson", b"{}", role="boss").status_code == 400
    assert client.post("/api/gis/datasets/ds-none-01/activate").status_code == 404


def test_too_large(client, monkeypatch):
    from gridtrust.gisio import datasets

    monkeypatch.setattr(datasets, "MAX_BYTES", 10)
    assert _up(client, "x.geojson", json.dumps(GEOJSON).encode()).status_code == 413


@pytest.mark.skipif(not PPC_KMZ.exists(), reason="real PPC KMZ not present (data/raw is gitignored)")
def test_real_ppc_kmz(client):
    r = _up(client, PPC_KMZ.name, PPC_KMZ.read_bytes())
    assert r.status_code == 200, r.text
    body = r.json()
    print("PPC KMZ:", body["n_nodes"], "nodes,", body["n_edges"], "edges,", len(body["warnings"]), "warnings")
    assert body["n_nodes"] > 200 and body["n_edges"] > 100
    client.post(f"/api/gis/datasets/{body['dataset_id']}/activate")
    net = store.get_network()
    assert any(n.kind == "transformer_post" for n in net.nodes())
    with_raw = [a for a in [*net.nodes(), *net.edges()] if a.attrs.get("raw")]
    assert len(with_raw) > 200
