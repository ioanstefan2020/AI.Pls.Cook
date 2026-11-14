"""R-016 & R-018: HTTP routes GET /api/discrepancies, POST decision & batch-decision."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from gridtrust.contracts.evidence import Observation, RawRef
from gridtrust.engine import service
from gridtrust.engine.review import verify_chain
from gridtrust.lake import add_observations, get_observations, set_on_ingest
from gridtrust.main import app
from gridtrust.network.store import reload_network

pytestmark = pytest.mark.db

MOVED_GEOM = {
    "type": "LineString",
    "coordinates": [[26.1021, 44.4305], [26.102685, 44.430800000000005], [26.1026, 44.431]],
}


@pytest.fixture
def client(testdb):
    service.reset_state()
    set_on_ingest(lambda ids: service.rebuild()["assets_changed"])
    yield TestClient(app)
    service.reset_state()


def _add_demo_cable():
    add_observations(
        [
            Observation(
                source_id="work_order",
                lineage_id="WO-2291",
                observed_at="2026-10-25T10:00:00+03:00",
                target_asset_id="E-0451",
                geom=MOVED_GEOM,
                claim="position",
                value={"route": "proposed"},
                position_sigma_m=3.0,
                raw_ref=RawRef(uri="wo://2291", snippet="cablu LES mutat"),
            ),
            Observation(
                source_id="atr",
                lineage_id="ATR-5530",
                observed_at="2026-09-15T10:00:00+03:00",
                target_asset_id="E-0451",
                geom=MOVED_GEOM,
                claim="position",
                value={"route": "proposed"},
                raw_ref=RawRef(uri="atr://5530", snippet="traseu ATR"),
            ),
        ]
    )


def test_R016_get_discrepancies_filters_and_stale_gate(client):
    empty = client.get("/api/discrepancies").json()
    assert empty == {"items": [], "total": 0}

    stale = client.get("/api/discrepancies?kind=stale").json()
    assert stale["total"] > 0
    assert all(it["kind"] == "stale" for it in stale["items"])
    assert "asset_kind" in stale["items"][0] and "title" in stale["items"][0]

    _add_demo_cable()
    res = client.get("/api/discrepancies?zone=&status=&lane=&kind=").json()
    assert res["total"] == 1
    item = res["items"][0]
    assert (item["kind"], item["asset_id"], item["zone_id"]) == ("moved", "E-0451", "Z-N-PT-0012")
    assert item["asset_kind"] == "underground_cable"
    assert item["title"]

    assert client.get("/api/discrepancies?zone=Z-N-PT-0012&status=open&lane=desk").json()["total"] == 1
    assert client.get("/api/discrepancies?zone=Z-N-PT-0013").json()["total"] == 0


def test_R016_decision_endpoint_demo_flow_and_status_codes(client):
    assert (
        client.post(
            "/api/discrepancies/D-9999/decision",
            json={"outcome": "approve", "method": "desk", "actor": "ana", "role": "reviewer", "note": ""},
        ).status_code
        == 404
    )

    _add_demo_cable()
    disc_id = client.get("/api/discrepancies").json()["items"][0]["id"]

    assert (
        client.post(
            f"/api/discrepancies/{disc_id}/decision",
            json={"outcome": "approve", "method": "desk", "actor": "bob", "role": "viewer", "note": ""},
        ).status_code
        == 403
    )

    ok = client.post(
        f"/api/discrepancies/{disc_id}/decision",
        json={"outcome": "approve", "method": "desk", "actor": "ana", "role": "reviewer", "note": "PIF ok"},
    )
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["decision"]["discrepancy_id"] == disc_id
    assert body["assets_changed"] >= 1
    wo = next(s for s in body["sources_changed"] if s["id"] == "work_order")
    assert round(wo["mean_after"], 3) == 0.762
    assert any(
        z["id"] == "Z-N-PT-0012" and z["trust_after"] > z["trust_before"] for z in body["zones_changed"]
    )
    assert verify_chain() == (True, None)

    assert (
        client.post(
            f"/api/discrepancies/{disc_id}/decision",
            json={"outcome": "reject", "method": "desk", "actor": "ana", "role": "reviewer", "note": ""},
        ).status_code
        == 409
    )


def test_R016_batch_decision_endpoint(client):
    _add_demo_cable()
    add_observations(
        [
            Observation(
                source_id="mapillary",
                lineage_id="MAP-303",
                observed_at="2026-11-01T10:00:00+02:00",
                geom={"type": "Point", "coordinates": [26.090, 44.420]},
                claim="exists",
                value={"kind": "pole"},
                raw_ref=RawRef(uri="mapillary://303", snippet="pole"),
            )
        ]
    )
    ids = [it["id"] for it in client.get("/api/discrepancies").json()["items"]]
    assert len(ids) == 2

    assert (
        client.post(
            "/api/discrepancies/batch-decision",
            json={"ids": ids, "outcome": "approve", "method": "desk", "actor": "bob", "role": "viewer"},
        ).status_code
        == 403
    )

    res = client.post(
        "/api/discrepancies/batch-decision",
        json={
            "ids": ids,
            "outcome": "approve",
            "method": "desk",
            "actor": "ana",
            "role": "reviewer",
            "note": "all ok",
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["assets_changed"] >= 1
    assert client.get("/api/discrepancies?status=open").json()["total"] == 0
    assert client.get("/api/discrepancies?status=approved").json()["total"] == 2
    assert verify_chain() == (True, None)

    assert (
        client.post(
            "/api/discrepancies/batch-decision",
            json={"ids": ids, "outcome": "approve", "method": "desk", "actor": "ana", "role": "reviewer"},
        ).status_code
        == 409
    )


def test_R011_post_observations_ignores_client_status(client, tmp_path, monkeypatch):
    from gridtrust.lake import store

    monkeypatch.setattr(store, "REPO", tmp_path)
    monkeypatch.setattr(store, "BRONZE", tmp_path / "data" / "lake" / "bronze")
    base = {
        "source_id": "field_crew",
        "observed_at": "2026-11-14T18:00:00+02:00",
        "target_asset_id": "N-PL-0101",
        "claim": "exists",
        "value": {"kind": "pole"},
        "geom": {"type": "Point", "coordinates": [26.1021, 44.4305]},
        "raw_ref": {"uri": "field://report/1", "snippet": "stalp"},
    }
    assert client.post("/api/observations", json={**base, "status": "accepted"}).status_code == 200
    assert (
        client.post("/api/observations", json={"observations": [{**base, "status": "refuted"}]}).status_code
        == 200
    )
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    assert (
        client.post(
            "/api/observations",
            files={"file": ("pole.png", png, "image/png")},
            data={"observation": json.dumps({**base, "status": "accepted"})},
        ).status_code
        == 200
    )
    stored = get_observations()
    assert len(stored) == 3
    assert all(o.status == "active" for o in stored)


@pytest.mark.parametrize("payload", ["[1]", "123", "null", '"text"'])
def test_R011_post_multipart_non_object_json_returns_422(client, payload):
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    r = client.post(
        "/api/observations",
        files={"file": ("pole.png", png, "image/png")},
        data={"observation": payload},
    )
    assert r.status_code == 422
    assert get_observations() == []


def test_R016_get_asset_returns_posted_observation_after_rebuild(client, monkeypatch):
    monkeypatch.setenv("NETWORK_DIR", "data/fixtures/mini")
    reload_network()
    try:
        post = client.post(
            "/api/observations",
            json={
                "source_id": "work_order",
                "lineage_id": "WO-2291",
                "observed_at": "2026-10-25T10:00:00+03:00",
                "target_asset_id": "E-0451",
                "geom": MOVED_GEOM,
                "claim": "position",
                "value": {"route": "proposed"},
                "position_sigma_m": 3.0,
                "raw_ref": {"uri": "wo://2291", "snippet": "cablu LES mutat"},
            },
        )
        assert post.status_code == 200, post.text
        service.rebuild()

        res = client.get("/api/assets/E-0451")
        assert res.status_code == 200, res.text
        body = res.json()
        assert len(body["observations"]) == 1
        obs = body["observations"][0]
        assert obs["target_asset_id"] == "E-0451"
        assert obs["source_id"] == "work_order"
        assert obs["raw_ref"]["snippet"] == "cablu LES mutat"
        assert any(d["kind"] == "moved" and d["asset_id"] == "E-0451" for d in body["discrepancies"])
    finally:
        monkeypatch.delenv("NETWORK_DIR", raising=False)
        reload_network()
