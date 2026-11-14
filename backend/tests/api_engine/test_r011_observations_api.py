"""R-011: POST /api/observations stores observations; GET /api/sources serves the registry."""

import json

import pytest
from fastapi.testclient import TestClient

from gridtrust.lake import get_observations
from gridtrust.main import app

pytestmark = pytest.mark.db

OBS = {
    "source_id": "field_crew",
    "observed_at": "2026-11-14T18:00:00+02:00",
    "target_asset_id": "N-PL-0101",
    "claim": "exists",
    "value": {"kind": "pole"},
    "geom": {"type": "Point", "coordinates": [26.1021, 44.4305]},
    "raw_ref": {"uri": "field://report/1", "snippet": "stalp beton fisurat"},
}
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture
def client(testdb):
    return TestClient(app)


def test_R011_post_one_observation(client):
    r = client.post("/api/observations", json=OBS)
    assert r.status_code == 200, r.text
    assert r.json() == {"ids": ["OBS-1"], "rescored_assets": 0}
    assert get_observations(asset_ids=["N-PL-0101"])[0].source_id == "field_crew"


def test_R011_post_many_and_server_assigns_ids(client):
    r = client.post("/api/observations", json={"observations": [{**OBS, "id": "EVIL-1"}, OBS]})
    assert r.status_code == 200 and r.json()["ids"] == ["OBS-1", "OBS-2"]


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({**OBS, "claim": "nope"}, 422),
        ({**OBS, "source_id": "drone"}, 422),
        ({"observations": []}, 422),
        ([1, 2], 422),
    ],
)
def test_R011_post_rejects_bad_bodies(client, body, code):
    assert client.post("/api/observations", json=body).status_code == code
    assert get_observations() == []


def test_R011_post_photo_multipart(client, tmp_path, monkeypatch):
    from gridtrust.lake import store

    monkeypatch.setattr(store, "REPO", tmp_path)
    monkeypatch.setattr(store, "BRONZE", tmp_path / "data" / "lake" / "bronze")
    r = client.post(
        "/api/observations",
        files={"file": ("pole.png", PNG, "image/png")},
        data={"observation": json.dumps(OBS)},
    )
    assert r.status_code == 200, r.text
    stored = get_observations()[0]
    assert stored.raw_ref.photo.startswith("data/lake/bronze/field_crew/")
    assert (tmp_path / stored.raw_ref.photo).read_bytes() == PNG


def test_R011_photo_checks_type_size_and_magic(client):
    def post(content, ctype):
        return client.post(
            "/api/observations", files={"file": ("x", content, ctype)}, data={"observation": json.dumps(OBS)}
        ).status_code

    assert post(b"GIF89a", "image/gif") == 415
    assert post(b"not a png", "image/png") == 415
    assert post(PNG + b"\x00" * (10 * 1024 * 1024), "image/png") == 413
    assert get_observations() == []


def test_R011_get_sources(client):
    items = client.get("/api/sources").json()["items"]
    assert len(items) == 11
    wo = next(i for i in items if i["id"] == "work_order")
    assert set(wo) >= {
        "id",
        "kind",
        "label",
        "synthetic",
        "prior",
        "alpha",
        "beta",
        "half_life_days",
        "position_sigma_m",
        "mean",
        "ci90",
        "n_obs",
        "n_decisions",
    }
