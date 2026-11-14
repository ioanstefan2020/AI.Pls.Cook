"""R-016 & R-018: Review decisions, trust re-scoring, observation statuses and Beta reliability."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from gridtrust.contracts.evidence import Observation, RawRef, load_trust_config
from gridtrust.db import connect
from gridtrust.engine import service
from gridtrust.engine.review import AlreadyDecidedError, batch_decide, decide, verify_chain
from gridtrust.engine.trust import gis_prior
from gridtrust.lake import add_observations, get_observations, get_sources, set_on_ingest

pytestmark = pytest.mark.db

NOW = datetime(2026, 11, 14, 18, 0, tzinfo=UTC)
MOVED_GEOM = {
    "type": "LineString",
    "coordinates": [[26.1021, 44.4305], [26.102685, 44.430800000000005], [26.1026, 44.431]],
}
UNMATCHED_POLE = {"type": "Point", "coordinates": [26.090, 44.420]}


@pytest.fixture(autouse=True)
def _clean_state(testdb):
    service.reset_state()
    set_on_ingest(lambda ids: service.rebuild()["assets_changed"])
    yield
    service.reset_state()


def _demo_cable_obs() -> list[Observation]:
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


def test_R016_demo_cable_flow_approve():
    ingest = add_observations(_demo_cable_obs())
    assert ingest["rescored_assets"] >= 1
    state = service.get_state()
    non_stale = [d for d in state.discrepancies if d.kind != "stale"]
    assert len(non_stale) == 1
    disc = non_stale[0]
    assert (disc.kind, disc.asset_id, disc.zone_id) == ("moved", "E-0451", "Z-N-PT-0012")
    assert state.provider.claim_trust("E-0451", "position") < 50

    out = decide(disc.id, "approve", "desk", "ana", "reviewer", "matches PIF", now=NOW)
    wo_change = next(s for s in out["sources_changed"] if s["id"] == "work_order")
    assert wo_change["mean_before"] == pytest.approx(0.750, abs=1e-3)
    assert wo_change["mean_after"] == pytest.approx(0.762, abs=1e-3)
    assert round(get_sources()["work_order"].mean, 3) == 0.762

    after = service.get_state()
    assert after.provider.claim_trust("E-0451", "position") > 80
    zc = next(z for z in out["zones_changed"] if z["id"] == "Z-N-PT-0012")
    assert zc["trust_after"] > zc["trust_before"]

    with connect() as conn:
        n_dec = conn.execute("select count(*) as n from gold.decisions").fetchone()["n"]
        status = conn.execute("select status from gold.discrepancies where id = %s", (disc.id,)).fetchone()[
            "status"
        ]
        events = conn.execute("select type, text, assets_changed from gold.events order by id").fetchall()
    assert n_dec == 1
    assert status == "approved"
    assert verify_chain() == (True, None)
    assert all(o.status == "accepted" for o in get_observations(asset_ids=["E-0451"]))
    assert any(e["type"] == "decision" and disc.id in e["text"] for e in events)
    assert any(e["type"] == "rescore" for e in events)


def test_R016_approve_refutes_contradicting_observations_of_other_sources():
    gis_geom = service.get_state().network.get("E-0451").geom
    obs = _demo_cable_obs() + [
        Observation(
            source_id="osm",
            lineage_id="OSM-OLD-1",
            observed_at="2026-10-20T10:00:00+03:00",
            target_asset_id="E-0451",
            geom=gis_geom,
            claim="position",
            value={"route": "gis"},
            raw_ref=RawRef(uri="osm://old", snippet="old route"),
        )
    ]
    add_observations(obs)
    service.rebuild(now=NOW)
    disc = next(d for d in service.get_state().discrepancies if d.kind == "moved")
    assert len(disc.contradicting) == 1

    decide(disc.id, "approve", "desk", "ana", "reviewer", "new route wins", now=NOW)
    by_src = {o.source_id: o for o in get_observations(asset_ids=["E-0451"])}
    assert by_src["work_order"].status == "accepted"
    assert by_src["atr"].status == "accepted"
    assert by_src["osm"].status == "refuted"


def test_R016_reject_mapillary_exists_observation():
    add_observations(
        [
            Observation(
                source_id="mapillary",
                lineage_id="MAP-101",
                observed_at="2026-11-01T10:00:00+02:00",
                geom=UNMATCHED_POLE,
                claim="exists",
                value={"kind": "pole"},
                raw_ref=RawRef(uri="mapillary://101", snippet="detected pole"),
            )
        ]
    )
    service.rebuild(now=NOW)
    disc = next(d for d in service.get_state().discrepancies if d.kind == "missing_in_gis")

    out = decide(disc.id, "reject", "desk", "ana", "reviewer", "basketball hoop", now=NOW)
    mc = next(s for s in out["sources_changed"] if s["id"] == "mapillary")
    assert mc["mean_before"] == pytest.approx(0.600, abs=1e-3)
    assert mc["mean_after"] == pytest.approx(0.571, abs=1e-3)
    assert round(get_sources()["mapillary"].mean, 3) == 0.571
    assert get_observations()[0].status == "refuted"


def test_R016_field_check_persists_and_field_reject_rebases_prior():
    add_observations(
        [
            Observation(
                source_id="work_order",
                lineage_id="WO-GHOST",
                observed_at="2026-11-10T10:00:00+02:00",
                target_asset_id="E-0451",
                claim="absent",
                value={},
                raw_ref=RawRef(uri="wo://ghost", snippet="cable removed?"),
            )
        ]
    )
    service.rebuild(now=NOW)
    disc = next(d for d in service.get_state().discrepancies if d.kind == "ghost_in_gis")

    fc = decide(disc.id, "field_check", "desk", "ana", "reviewer", "verify on site", now=NOW)
    assert fc["sources_changed"] == []
    service.rebuild(now=NOW)
    reloaded = next(d for d in service.get_state().discrepancies if d.id == disc.id)
    assert reloaded.status == "field_check"

    decide(disc.id, "reject", "field", "ion", "field", "cable is present", now=NOW)
    assert service.get_state().provider.claim_trust("E-0451", "exists") == pytest.approx(90.0, abs=0.1)


def test_R016_viewer_forbidden_and_second_decision_rejected():
    add_observations(_demo_cable_obs())
    service.rebuild(now=NOW)
    disc = next(d for d in service.get_state().discrepancies if d.kind == "moved")

    with pytest.raises(PermissionError):
        decide(disc.id, "approve", "desk", "bob", "viewer", "", now=NOW)

    decide(disc.id, "approve", "desk", "ana", "reviewer", "", now=NOW)
    with pytest.raises(AlreadyDecidedError):
        decide(disc.id, "reject", "desk", "ana", "reviewer", "", now=NOW)


def test_R016_batch_decide_sums_changes():
    add_observations(
        _demo_cable_obs()
        + [
            Observation(
                source_id="mapillary",
                lineage_id="MAP-202",
                observed_at="2026-11-01T10:00:00+02:00",
                geom=UNMATCHED_POLE,
                claim="exists",
                value={"kind": "pole"},
                raw_ref=RawRef(uri="mapillary://202", snippet="new pole"),
            )
        ]
    )
    service.rebuild(now=NOW)
    discs = [d for d in service.get_state().discrepancies if d.kind != "stale"]
    assert len(discs) == 2

    out = batch_decide([d.id for d in discs], "approve", "desk", "ana", "reviewer", "batch ok", now=NOW)
    assert len(out["decisions"]) == 2
    assert out["assets_changed"] >= 1
    assert verify_chain() == (True, None)


def test_R016_approve_rebases_only_decided_claim():
    add_observations(_demo_cable_obs())
    service.rebuild(now=NOW)
    state = service.get_state()
    cable = state.network.get("E-0451")
    prior = 100 * gis_prior(cable.gis_last_update, NOW, load_trust_config())[0]
    assert prior < 85
    disc = next(d for d in state.discrepancies if d.kind == "moved")

    decide(disc.id, "approve", "desk", "ana", "reviewer", "route ok", now=NOW)
    after = service.get_state()
    assert after.provider.claim_trust("E-0451", "position") > 80
    for claim in ("exists", "connectivity", "attribute"):
        assert after.provider.claim_trust("E-0451", claim) == pytest.approx(prior)
