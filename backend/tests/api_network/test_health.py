"""R-001 /api/health answers; unknown /api paths 404 (not the SPA)."""

from fastapi.testclient import TestClient

from gridtrust.main import app

client = TestClient(app)


def test_r001_health_ok():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["llm_mode"] == "replay"


def test_r001_unknown_api_path_404():
    assert client.get("/api/does-not-exist").status_code == 404


def test_r001_health_reports_db_state():
    assert client.get("/api/health").json()["db"] in ("ok", "down", "absent")
