"""R-p1-009: clicking an asset gives its detection photos with boxes and the Street View camera position
and heading (T-55 Imagery API, CONTRACTS.md section 5)."""

import base64
import json
import os

import pytest
from fastapi.testclient import TestClient

from gridtrust.api.imagery import imagery_for_asset, street_view_for
from gridtrust.api.imagery.store import REPO, bearing_deg
from gridtrust.main import app

# minimal 1x1 JPEG (Pillow is not a dependency)
JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////"
    "////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA="
)

IMG_KEYS = {
    "id",
    "source",
    "captured_at",
    "lon",
    "lat",
    "compass_deg",
    "camera_type",
    "hfov_deg",
    "width",
    "height",
    "thumb_path",
    "sequence_id",
    "licence",
    "attribution",
    "link",
}


def _img(iid, lon, lat, thumb_path):
    return {
        "id": iid,
        "source": "mapillary",
        "captured_at": "2025-08-14T09:12:00Z",
        "lon": lon,
        "lat": lat,
        "compass_deg": 83.4,
        "camera_type": "perspective",
        "hfov_deg": 72.5,
        "width": 1024,
        "height": 768,
        "thumb_path": thumb_path,
        "sequence_id": "seq-abc",
        "licence": "CC BY-SA 4.0",
        "attribution": "Mapillary contributors",
        "link": f"https://www.mapillary.com/app/?pKey={iid[4:]}",
    }


def _det(iid, n, score, label="utility_pole"):
    return {
        "id": f"det:{iid}:{n}",
        "image_id": iid,
        "label": label,
        "score": score,
        "bbox_px": [512, 140, 548, 700],
        "detector": "mapillary",
        "bearing_deg": 86.1,
    }


def _da(i, lon, lat, dets, imgs):
    return {
        "id": f"DA-{i:04d}",
        "kind": "pole",
        "has_transformer": True,
        "geom": {"type": "Point", "coordinates": [lon, lat]},
        "geom_m": [583120.4, 301845.2],
        "sigma_m": 2.8,
        "score": 0.79,
        "n_images": len(imgs),
        "method": "triangulated",
        "detections": dets,
        "images": imgs,
        "first_seen": "2024-05-02",
        "last_seen": "2025-08-14",
    }


def _jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


@pytest.fixture
def bronze(tmp_path, monkeypatch):
    root = tmp_path / "imagery"
    src = root / "mapillary"
    (src / "thumbs").mkdir(parents=True)
    (src / "thumbs" / "mly:1.jpg").write_bytes(JPEG)
    (tmp_path / "secret.txt").write_text("not for you")
    # target pole at (26.0654, 44.2806); mly:1 due west of it, mly:2 north of it
    imgs = [
        _img("mly:1", 26.0644, 44.2806, "data/lake/bronze/imagery/mapillary/thumbs/mly:1.jpg"),
        # repo-relative ../../.. path that really reaches the secret file outside the bronze root
        _img("mly:2", 26.0654, 44.2816, os.path.relpath(tmp_path / "secret.txt", REPO)),
    ]
    # 10 more images for the max-8 check
    imgs += [_img(f"mly:{n}", 26.0650, 44.2800, f"thumbs/mly:{n}.jpg") for n in range(10, 20)]
    for n in range(11, 20):  # mly:10 keeps no thumbnail (404 case)
        (src / "thumbs" / f"mly:{n}.jpg").write_bytes(JPEG)
    _jsonl(src / "images.jsonl", imgs)
    dets = [_det("mly:1", 0, 0.9), _det("mly:1", 1, 0.3, "street_light"), _det("mly:2", 0, 0.5)]
    dets += [_det(f"mly:{n}", 0, n / 100) for n in range(10, 20)]
    _jsonl(src / "detections_2d.jsonl", dets)
    das = [
        _da(1, 26.0654, 44.2806, ["det:mly:1:0", "det:mly:2:0"], ["mly:1", "mly:2"]),
        _da(2, 27.5, 45.5, [d["id"] for d in dets[2:]], [f"mly:{n}" for n in range(10, 20)] + ["mly:2"]),
    ]
    da_path = tmp_path / "detected_assets.json"
    da_path.write_text(json.dumps(das))
    monkeypatch.setenv("IMAGERY_BRONZE_DIR", str(root))
    monkeypatch.setenv("DETECTED_ASSETS_PATH", str(da_path))
    return tmp_path


@pytest.fixture
def client():
    return TestClient(app)


def test_image_metadata_shape(bronze, client):
    r = client.get("/api/imagery/mly:1")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"image", "detections", "thumb_url"}
    assert set(body["image"]) == IMG_KEYS
    assert body["thumb_url"] == "/api/imagery/mly:1.jpg"
    assert [d["id"] for d in body["detections"]] == ["det:mly:1:0", "det:mly:1:1"]
    assert set(body["detections"][0]) == {
        "id",
        "image_id",
        "label",
        "score",
        "bbox_px",
        "detector",
        "bearing_deg",
    }


def test_thumbnail_served_as_jpeg(bronze, client):
    r = client.get("/api/imagery/mly:1.jpg")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"
    assert r.content == JPEG and r.content[:2] == b"\xff\xd8"


def test_unknown_and_missing_404(bronze, client):
    assert client.get("/api/imagery/mly:nope").status_code == 404
    assert client.get("/api/imagery/mly:nope.jpg").status_code == 404
    assert client.get("/api/imagery/mly:10.jpg").status_code == 404  # record exists, no file


def test_traversal_refused(bronze, client):
    # mly:2 has a thumb_path ../../<tmp>/secret.txt; the file exists outside the bronze root
    r = client.get("/api/imagery/mly:2.jpg")
    assert r.status_code == 404
    assert b"not for you" not in r.content
    assert client.get("/api/imagery/..%2F..%2Fsecret.txt").status_code == 404


def test_detections_feature_collection_and_bbox(bronze, client):
    fc = client.get("/api/detections").json()
    assert fc["type"] == "FeatureCollection"
    assert [f["properties"]["id"] for f in fc["features"]] == ["DA-0001", "DA-0002"]
    f = fc["features"][0]
    assert f["type"] == "Feature" and f["geometry"]["type"] == "Point"
    assert "geom" not in f["properties"] and f["properties"]["matched_asset_id"] is None
    assert f["properties"]["kind"] == "pole" and f["properties"]["sigma_m"] == 2.8
    inside = client.get("/api/detections?bbox=26.0,44.2,26.1,44.3").json()
    assert [f["properties"]["id"] for f in inside["features"]] == ["DA-0001"]
    for bad in ("1,2,3", "a,b,c,d", "26.1,44.2,26.0,44.3"):
        assert client.get(f"/api/detections?bbox={bad}").status_code == 400


def test_imagery_for_asset_best_first_with_street_view(bronze):
    out = imagery_for_asset("DA-0001")
    # mly:2's thumbnail is outside the bronze root (traversal case): not servable, so not listed
    assert [r["image_id"] for r in out["imagery"]] == ["mly:1"]
    first = out["imagery"][0]
    assert set(first) == {
        "image_id",
        "thumb_url",
        "bbox_px",
        "label",
        "score",
        "captured_at",
        "compass_deg",
        "attribution",
        "link",
    }
    assert first["score"] == 0.9 and first["thumb_url"] == "/api/imagery/mly:1.jpg"
    sv = out["street_view"]
    assert sv["lat"] == 44.2806 and sv["lon"] == 26.0644 and sv["pitch"] == 5 and sv["fov"] == 70
    assert sv["heading"] == pytest.approx(90.0, abs=0.5)  # camera due west of the pole


def test_imagery_for_asset_max_8_sorted(bronze):
    out = imagery_for_asset("DA-0002")
    scores = [r["score"] for r in out["imagery"]]
    # mly:2 (score 0.5) has no servable thumbnail, so the best listed photo is mly:19 (0.19)
    assert len(scores) == 8 and scores == sorted(scores, reverse=True) and scores[0] == 0.19


def test_imagery_for_gis_asset_by_position_and_none(bronze):
    near = imagery_for_asset("N-PT-0012", lon=26.06541, lat=44.28061)
    assert near["imagery"][0]["image_id"] == "mly:1"
    assert imagery_for_asset("N-PT-9999", lon=20.0, lat=40.0) == {"imagery": [], "street_view": None}
    assert imagery_for_asset("N-PT-9999") == {"imagery": [], "street_view": None}


def test_street_view_bearings():
    assert street_view_for(26.0, 44.0, 26.0, 44.1)["heading"] == pytest.approx(0.0, abs=0.1)
    assert bearing_deg(26.0, 44.0, 25.9, 44.0) == pytest.approx(270.0, abs=0.1)
    assert bearing_deg(26.0, 44.1, 26.0, 44.0) == pytest.approx(180.0, abs=0.1)


def test_gis_asset_prefers_nearby_detected_asset_with_photos(monkeypatch):
    """R-p1-009: a GIS pole next to a photo-less Mapillary feature still gets the photographed detection."""
    from gridtrust.api.imagery import store

    bare = {"id": "DA-bare", "geom": {"type": "Point", "coordinates": [26.06001, 44.28]}, "images": []}
    seen = {"id": "DA-seen", "geom": {"type": "Point", "coordinates": [26.06010, 44.28]}, "images": ["mly:1"]}
    monkeypatch.setattr(store, "servable_images", lambda: {"mly:1": {}})
    monkeypatch.setattr(store, "load_detected_assets", lambda: [bare, seen])
    assert store.find_detected_asset("N-X", 26.06, 44.28)["id"] == "DA-seen"
    far = {**seen, "geom": {"type": "Point", "coordinates": [26.0700, 44.28]}}
    monkeypatch.setattr(store, "load_detected_assets", lambda: [bare, far])
    assert store.find_detected_asset("N-X", 26.06, 44.28)["id"] == "DA-bare"


def test_photo_upload_route_stores_own_photo(tmp_path, monkeypatch):
    """R-p1-009 / T-71: POST /api/imagery/upload (p1 route, p4 handler) stores an own_photo image."""
    from fastapi.testclient import TestClient

    from gridtrust.main import app

    monkeypatch.setenv("IMAGERY_BRONZE_DIR", str(tmp_path))
    c = TestClient(app)
    r = c.post(
        "/api/imagery/upload",
        files={"file": ("p.jpg", JPEG, "image/jpeg")},
        data={"lat": "44.28", "lon": "26.06", "compass_deg": "90"},
    )
    assert r.status_code == 200, r.text
    iid = r.json()["image_id"]
    assert iid.startswith("own:") and r.json()["detections_queued"] is True
    assert (tmp_path / "own_photo" / "images.jsonl").exists()
    assert c.get(f"/api/imagery/{iid}").status_code == 200
    bad = c.post("/api/imagery/upload", files={"file": ("x.jpg", b"notjpeg", "image/jpeg")})
    assert bad.status_code == 400
