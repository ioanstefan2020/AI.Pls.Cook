"""R-035: only human-approved proposals enter the GeoJSON change set."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from gridtrust.db import connect

pytestmark = pytest.mark.db
GEOMETRY = {"type": "Point", "coordinates": [26.1021, 44.4305]}
RAW_REF = {"uri": "fixture://WO-2291", "page": 1, "snippet": "cablu LES mutat pe partea dreapta"}


@pytest.fixture
def client(testdb):
    from gridtrust.api.engine import export

    app = FastAPI()
    app.include_router(export.router, prefix="/api")
    with connect() as conn:
        conn.execute(
            "insert into silver.observations "
            "(id, source_id, lineage_id, observed_at, claim, extractor_confidence, raw_ref) "
            "values ('OBS-1', 'work_order', 'WO-2291', '2026-11-14T00:00:00Z', 'position', 1, %s)",
            (Jsonb(RAW_REF),),
        )
    return TestClient(app)


def seed(discrepancy_id, kind="moved", status="approved", outcomes=("approve",)):
    with connect() as conn:
        conn.execute(
            "insert into gold.discrepancies "
            "(id, kind, asset_id, proposed_change, supporting, confidence, lane, status) "
            "values (%s, %s, 'N-PL-0101', %s, %s, 0.9, 'desk', %s)",
            (discrepancy_id, kind, Jsonb({"type": "Feature", "geometry": GEOMETRY}), ["OBS-1"], status),
        )
        for index, outcome in enumerate(outcomes):
            decision_id = f"DEC-{discrepancy_id}-{index}"
            conn.execute(
                "insert into gold.decisions "
                "(id, discrepancy_id, actor, role, outcome, method, ts, ts_text, prev_hash, hash) "
                "values (%s, %s, 'ana', 'reviewer', %s, 'desk', %s, %s, %s, %s)",
                (
                    decision_id,
                    discrepancy_id,
                    outcome,
                    "2026-11-14T00:00:00Z",
                    "2026-11-14T00:00:00Z",
                    "0" * 64,
                    decision_id,
                ),
            )


def test_R035_empty_export(client):
    response = client.get("/api/export/changeset")
    assert response.status_code == 200
    assert response.json() == {"type": "FeatureCollection", "features": []}


def test_R035_only_current_human_approvals(client):
    for status in ("open", "rejected", "field_check", "auto_candidate"):
        seed(status, status=status)
    seed("no-decision", outcomes=())
    seed("reject-only", outcomes=("reject",))
    seed("superseded", outcomes=("approve", "reject"))
    seed("approved", outcomes=("approve", "approve"))
    response = client.get("/api/export/changeset")
    assert response.status_code == 200
    features = response.json()["features"]
    assert len(features) == 1
    assert features[0]["properties"]["discrepancy_id"] == "approved"
    assert features[0]["properties"]["decision_id"] == "DEC-approved-1"


@pytest.mark.parametrize(
    ("kind", "op"),
    [
        ("moved", "update"),
        ("attribute_mismatch", "update"),
        ("connectivity_mismatch", "update"),
        ("missing_in_gis", "insert"),
        ("ghost_in_gis", "delete"),
    ],
)
def test_R035_operations_geometry_and_provenance(client, kind, op):
    seed("D-1", kind=kind)
    response = client.get("/api/export/changeset")
    assert response.status_code == 200
    assert response.json() == {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": None if kind == "attribute_mismatch" else GEOMETRY,
                "properties": {
                    "op": op,
                    "asset_id": "N-PL-0101",
                    "discrepancy_id": "D-1",
                    "decision_id": "DEC-D-1-0",
                    "provenance": [
                        {"source_id": "work_order", "uri": RAW_REF["uri"], "snippet": RAW_REF["snippet"]}
                    ],
                },
            }
        ],
    }


def test_R035_stale_has_no_export_operation(client):
    seed("D-stale", kind="stale")
    assert client.get("/api/export/changeset").json()["features"] == []
