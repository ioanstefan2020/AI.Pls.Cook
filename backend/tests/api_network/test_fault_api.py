"""API tests for /api/trace/fault endpoint (GET and POST)."""

from fastapi.testclient import TestClient

from gridtrust.main import app

client = TestClient(app)


def test_api_trace_fault_post_single():
    resp = client.post("/api/trace/fault", json={"assets": ["N-SP-0123"]})
    assert resp.status_code == 200
    data = resp.json()
    assert data["target_station"]["id"] == "N-PT-0012"
    assert data["has_common_cause"] is False
    assert len(data["reported_assets"]) == 1


def test_api_trace_fault_post_multi_common_cause():
    resp = client.post("/api/trace/fault", json={"assets": ["N-SP-0123", "N-SP-0102"]})
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_common_cause"] is True
    assert data["common_root_asset_id"] == "N-CD-0031"
    assert data["target_station"]["id"] == "N-PT-0012"
    assert data["time_savings_min"] >= 30
    assert "google.com/maps/dir" in data["target_station"]["nav_url"]


def test_api_trace_fault_get_query_param():
    resp = client.get("/api/trace/fault?assets=N-SP-0123,N-SP-0102")
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_common_cause"] is True
    assert data["common_pt_id"] == "N-PT-0012"
