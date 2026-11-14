"""R-009: engine.run_all summary, db.reset_demo, store.get_network + set_evidence_lookup wiring."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from gridtrust import db, engine
from gridtrust.contracts.evidence import Observation, RawRef
from gridtrust.contracts.network import load_network
from gridtrust.engine import service
from gridtrust.engine.review import decide
from gridtrust.lake import add_observations, get_observations, get_sources, set_on_ingest
from gridtrust.network import store

pytestmark = pytest.mark.db

NOW = datetime(2026, 11, 14, 18, 0, tzinfo=UTC)
MOVED_GEOM = {
    "type": "LineString",
    "coordinates": [[26.1021, 44.4305], [26.102685, 44.430800000000005], [26.1026, 44.431]],
}


@pytest.fixture(autouse=True)
def _clean_state(testdb):
    service.reset_state()
    set_on_ingest(lambda ids: service.rebuild()["assets_changed"])
    yield
    service.reset_state()


def _cable_obs() -> list[Observation]:
    return [
        Observation(
            source_id="work_order",
            lineage_id="WO-2291",
            observed_at="2026-10-25T10:00:00+03:00",
            target_asset_id="E-0451",
            geom=MOVED_GEOM,
            claim="position",
            value={"route": "proposed"},
            position_sigma_m=3.0,
            raw_ref=RawRef(uri="data/fixtures/mini/docs/WO-2291.txt", page=1, snippet="cablu LES mutat"),
        ),
        Observation(
            source_id="atr",
            lineage_id="ATR-5530",
            observed_at="2026-09-15T10:00:00+03:00",
            target_asset_id="E-0451",
            geom=MOVED_GEOM,
            claim="position",
            value={"route": "proposed"},
            raw_ref=RawRef(uri="data/fixtures/mini/docs/ATR-5530.txt", page=1, snippet="traseu ATR"),
        ),
    ]


def test_R009_run_all_returns_json_summary():
    set_on_ingest(None)
    add_observations(_cable_obs())
    summary = engine.run_all(database=None)
    assert set(summary) == {"n_observations", "n_discrepancies", "by_kind", "assets_changed", "zones"}
    encoded = json.dumps(summary)
    assert encoded
    assert summary["n_observations"] == 2
    assert summary["by_kind"]["moved"] == 1
    assert summary["n_discrepancies"] == sum(summary["by_kind"].values())
    assert summary["assets_changed"] >= 1
    assert "Z-N-PT-0012" in summary["zones"]
    assert summary["zones"]["Z-N-PT-0012"]["band"] in ("green", "amber", "red", "grey")


def test_R009_reset_demo_drops_and_migrates_target_db_while_reset_refuses_gridtrust():
    add_observations(_cable_obs())
    assert len(get_observations()) == 2

    # testdb points DATABASE_URL at the isolated TEST_DB; reset_demo drops and re-migrates it.
    db.reset_demo()

    with db.connect() as conn:
        schemas = {r["nspname"] for r in conn.execute("select nspname from pg_namespace").fetchall()}
    assert {"bronze", "silver", "gold"} <= schemas
    assert get_observations() == []
    assert "work_order" in get_sources()

    with pytest.raises(ValueError):
        db.reset("gridtrust")


def test_R009_service_uses_store_network_and_falls_back_to_mini(monkeypatch):
    mini = load_network(str(service.REPO / "data" / "fixtures" / "mini"))
    calls = 0

    def fake_get_network():
        nonlocal calls
        calls += 1
        return mini

    monkeypatch.setattr(store, "get_network", fake_get_network)
    service.rebuild(now=NOW)
    assert calls == 1
    assert service.get_state().network is mini

    monkeypatch.setattr(store, "get_network", lambda: None)
    service.rebuild(now=NOW)
    assert service.get_state().network.get("E-0451") is not None


def test_R009_rebuild_registers_evidence_lookup_for_observations_discrepancies_decisions():
    add_observations(
        _cable_obs()
        + [
            Observation(
                source_id="mapillary",
                lineage_id="MAP-999",
                observed_at="2026-11-01T10:00:00+02:00",
                geom={"type": "Point", "coordinates": [26.090, 44.420]},
                claim="exists",
                value={"kind": "pole"},
                raw_ref=RawRef(uri="mapillary://999", snippet="unmatched pole"),
            )
        ]
    )
    service.rebuild(now=NOW)

    ev = store.evidence_for("E-0451")
    assert len(ev["observations"]) == 2
    assert {o["source_id"] for o in ev["observations"]} == {"work_order", "atr"}
    assert all(isinstance(o, dict) and o["target_asset_id"] == "E-0451" for o in ev["observations"])
    moved = next(d for d in ev["discrepancies"] if d["kind"] == "moved")
    assert moved["asset_id"] == "E-0451"
    assert ev["decisions"] == []

    decide(moved["id"], "approve", "desk", "ana", "reviewer", "matches PIF", now=NOW)
    ev_after = store.evidence_for("E-0451")
    assert len(ev_after["decisions"]) == 1
    assert ev_after["decisions"][0]["discrepancy_id"] == moved["id"]
    assert ev_after["decisions"][0]["outcome"] == "approve"
    assert all(o["status"] == "accepted" for o in ev_after["observations"])
