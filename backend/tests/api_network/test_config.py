"""T-50 / R-p1-001: /api/config exposes only whether keys are set, plus the public embed key."""

from fastapi.testclient import TestClient

from gridtrust.main import app

client = TestClient(app)
KEYS = ("MAPILLARY_TOKEN", "GOOGLE_MAPS_API_KEY", "STREET_VIEW_MODE", "AREA_BBOX", "DEPOT", "DATA_MODE")


def _clear(monkeypatch):
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)


def test_config_without_keys(monkeypatch):
    _clear(monkeypatch)
    c = client.get("/api/config").json()
    assert c["maps_embed_key"] is None
    assert c["mapillary_enabled"] is False
    assert c["street_view_mode"] == "link"
    assert c["area"] == {"name": "PTAB 7812", "bbox": [26.0597, 44.2753, 26.0694, 44.2858]}
    assert c["depot"] == {"lon": 26.0651, "lat": 44.2807}
    assert c["keys"] == {"mapillary_token_set": False, "google_maps_key_set": False}


def test_config_with_keys_never_leaks_mapillary_token(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("MAPILLARY_TOKEN", "MLY|secret-token-123")
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "AIza-public-embed")
    monkeypatch.setenv("DATA_MODE", "real")
    r = client.get("/api/config")
    assert "secret-token-123" not in r.text
    c = r.json()
    assert c["mapillary_enabled"] is True
    assert c["maps_embed_key"] == "AIza-public-embed"
    assert c["street_view_mode"] == "embed"
    assert c["data_mode"] == "real"


def test_config_overrides(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "k")
    monkeypatch.setenv("STREET_VIEW_MODE", "link")
    monkeypatch.setenv("AREA_BBOX", "1,2,3,4")
    monkeypatch.setenv("DEPOT", "5,6")
    c = client.get("/api/config").json()
    assert c["street_view_mode"] == "link"
    assert c["area"]["bbox"] == [1.0, 2.0, 3.0, 4.0]
    assert c["depot"] == {"lon": 5.0, "lat": 6.0}
