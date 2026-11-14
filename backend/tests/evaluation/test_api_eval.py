"""Tests for GET /api/eval endpoint (T-42, CONTRACTS.md)."""

from fastapi.testclient import TestClient

from gridtrust.main import app


def test_get_api_eval():
    client = TestClient(app)
    resp = client.get("/api/eval")
    assert resp.status_code == 200
    data = resp.json()

    assert "seed" in data
    assert "generated_at" in data
    assert "per_kind" in data
    assert "trust_auc" in data
    assert "reliability" in data
    assert data.get("synthetic") is True

    # Check kinds
    per_kind = data["per_kind"]
    for k in [
        "moved",
        "missing_in_gis",
        "ghost_in_gis",
        "attribute_mismatch",
        "connectivity_mismatch",
    ]:
        assert k in per_kind
        assert "precision" in per_kind[k]
        assert "recall" in per_kind[k]
        assert "n" in per_kind[k]
