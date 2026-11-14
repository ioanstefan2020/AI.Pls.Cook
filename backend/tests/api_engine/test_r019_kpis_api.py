"""R-019: isolated dashboard routers with real database reads and a fake engine state."""

import sys
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from gridtrust.contracts.evidence import FakeTrustProvider
from gridtrust.contracts.network import load_network
from gridtrust.db import connect

pytestmark = pytest.mark.db


@pytest.fixture
def client(testdb, monkeypatch):
    state = SimpleNamespace(
        network=load_network(str(Path(__file__).resolve().parents[3] / "data/fixtures/mini")),
        provider=FakeTrustProvider(),
        now=datetime(2026, 11, 14, tzinfo=UTC),
    )
    stub = ModuleType("gridtrust.engine.service")
    stub.get_state = lambda: state
    monkeypatch.setitem(sys.modules, "gridtrust.engine.service", stub)
    from gridtrust.api.engine import kpis_routes

    app = FastAPI()
    app.include_router(kpis_routes.router, prefix="/api")
    return TestClient(app), state


def test_R019_kpis_contract(client):
    http, state = client
    with connect() as conn:
        conn.execute(
            "insert into gold.discrepancies (id, kind, confidence, lane, status) values "
            "('D-open', 'moved', 0.8, 'desk', 'open'), "
            "('D-approved', 'moved', 0.8, 'desk', 'approved')"
        )
    response = http.get("/api/kpis")
    assert response.status_code == 200
    assets = [*state.network.nodes(), *state.network.edges()]
    zones = len({a.zone_id for a in assets if a.zone_id})
    assert response.json() == {
        "n_assets": len(assets),
        "n_zones": zones,
        "zones_by_band": {"green": 0, "amber": zones, "red": 0, "grey": 0},
        "open_discrepancies": 1,
        "by_kind": {"moved": 1},
        "pct_verified_365d": 0.0,
    }


def test_R019_changes_contract_and_limit(client):
    http, _ = client
    bands = {"green": 0, "amber": 3, "red": 0, "grey": 0}
    with connect() as conn:
        for day, kind in [(12, "observation"), (13, "rescore"), (14, "decision")]:
            conn.execute(
                "insert into gold.events (ts, type, text, assets_changed) values (%s, %s, %s, 2)",
                (f"2026-11-{day}T00:00:00+00:00", kind, kind),
            )
        conn.execute(
            "insert into gold.trust_snapshots (ts, avg_trust, zones_by_band) values (%s, 70, %s)",
            ("2026-11-14T00:00:00+00:00", Jsonb(bands)),
        )
    response = http.get("/api/changes?limit=1")
    assert response.status_code == 200
    assert response.json() == {
        "feed": [
            {"ts": "2026-11-14T00:00:00+00:00", "type": "decision", "text": "decision", "assets_changed": 2}
        ],
        "snapshots": [{"ts": "2026-11-14T00:00:00+00:00", "avg_trust": 70.0, "zones_by_band": bands}],
    }
    assert len(http.get("/api/changes").json()["feed"]) == 3
    assert http.get("/api/changes?limit=0").json()["feed"] == []
    assert http.get("/api/changes?limit=-1").status_code == 422
    assert http.get("/api/changes?limit=bad").status_code == 422
