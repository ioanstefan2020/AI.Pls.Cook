"""R-034: fieldwork planner and GET /api/fieldwork endpoint."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from gridtrust.contracts.evidence import AssetTrust, Discrepancy, FakeTrustProvider
from gridtrust.contracts.network import load_network
from gridtrust.fieldwork.planner import plan
from gridtrust.main import app

MINI = str(Path(__file__).resolve().parents[3] / "data" / "fixtures" / "mini")


@pytest.fixture(scope="module")
def mini_net():
    return load_network(MINI)


def _disc(
    disc_id: str,
    asset_id: str | None,
    *,
    kind: str = "moved",
    lane: str = "field",
    status: str = "open",
    impact_clients: int = 0,
    zone_id: str | None = None,
    proposed_change: dict | None = None,
) -> Discrepancy:
    return Discrepancy(
        id=disc_id,
        kind=kind,
        asset_id=asset_id,
        zone_id=zone_id,
        proposed_change=proposed_change,
        confidence=0.4,
        lane=lane,
        status=status,
        impact_clients=impact_clients,
    )


def test_R034_empty_input_returns_empty_groups_and_visit_order(mini_net):
    assert plan(mini_net, [], FakeTrustProvider()) == {"groups": [], "visit_order": []}
    non_field = [
        _disc("D-1", "E-0451", lane="desk", status="open"),
        _disc("D-2", "E-0451", lane="field", status="approved"),
        _disc("D-3", "E-0451", lane="field", status="rejected"),
    ]
    assert plan(mini_net, non_field, FakeTrustProvider()) == {"groups": [], "visit_order": []}


def test_R034_groups_by_pt_and_filters_field_tasks(mini_net):
    discs = [
        _disc("D-0001", "E-0451", kind="moved", lane="field", status="open", impact_clients=5),
        _disc("D-0002", "N-CD-0201", kind="attribute_mismatch", lane="desk", status="field_check"),
        _disc("D-0003", "N-CD-0301", kind="stale", lane="desk", status="open"),
        _disc("D-0004", "N-CD-0102", kind="ghost_in_gis", lane="field", status="approved"),
        _disc(
            "D-0005",
            None,
            kind="missing_in_gis",
            lane="field",
            zone_id="Z-N-PT-0012",
            proposed_change={
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [26.1023, 44.4307]},
                "properties": {"diff": {"add": "pole"}},
            },
        ),
    ]
    res = plan(mini_net, discs, FakeTrustProvider())
    by_pt = {g["pt_id"]: g for g in res["groups"]}
    assert set(by_pt) == {"N-PT-0012", "N-PT-0013"}

    g12 = by_pt["N-PT-0012"]
    assert {t["discrepancy_id"] for t in g12["tasks"]} == {"D-0001", "D-0005"}
    for task in g12["tasks"]:
        assert set(task) == {"discrepancy_id", "asset_id", "kind", "geom"}
        assert task["geom"]["type"] == "Point"
        assert len(task["geom"]["coordinates"]) == 2

    g13 = by_pt["N-PT-0013"]
    assert [t["discrepancy_id"] for t in g13["tasks"]] == ["D-0002"]
    assert g13["tasks"][0]["geom"]["type"] == "Point"


def test_R034_priority_formula_pinned_by_hand(mini_net):
    # FakeTrustProvider gives score=70.0 for every asset.
    # N-PT-0012: (1 - 70/100)*max(1, 0) + (1 - 70/100)*10 = 0.3 + 3.0 = 3.3
    # N-PT-0013: (1 - 70/100)*20 = 6.0 -> higher priority, comes first when near is omitted.
    discs = [
        _disc("D-1", "E-0451", impact_clients=0),
        _disc("D-2", "N-CD-0102", impact_clients=10),
        _disc("D-3", "N-CD-0201", impact_clients=20),
    ]
    res = plan(mini_net, discs, FakeTrustProvider())
    assert [(g["pt_id"], g["priority"]) for g in res["groups"]] == [
        ("N-PT-0013", pytest.approx(6.0)),
        ("N-PT-0012", pytest.approx(3.3)),
    ]
    assert res["visit_order"] == ["N-PT-0013", "N-PT-0012"]

    class CustomProvider:
        def trust_for(self, asset_ids):
            scores = {"N-CD-0102": 20.0, "E-0451": 60.0}
            return {
                aid: AssetTrust(asset_id=aid, score=scores[aid], band="red", coverage=1)
                for aid in asset_ids
                if aid in scores
            }

        def zone_trust(self, zone_ids=None):
            return {}

    # N-PT-0012: (1 - 20/100)*10 + (1 - 60/100)*max(1, 0) = 8.0 + 0.4 = 8.4
    res_custom = plan(mini_net, discs[:2], CustomProvider())
    assert len(res_custom["groups"]) == 1
    assert res_custom["groups"][0]["priority"] == pytest.approx(8.4)


def test_R034_visit_order_nearest_neighbour_from_near_in_3844(mini_net):
    discs = [
        _disc("D-1", "E-0451", impact_clients=30),  # N-PT-0012 (highest priority)
        _disc("D-2", "N-CD-0201", impact_clients=5),  # N-PT-0013
        _disc("D-3", "N-CD-0301", impact_clients=1),  # N-PT-0014
    ]
    # Near N-PT-0014 (NE): tour moves N-PT-0014 -> N-PT-0013 -> N-PT-0012
    assert plan(mini_net, discs, FakeTrustProvider(), near=(26.108, 44.434))["visit_order"] == [
        "N-PT-0014",
        "N-PT-0013",
        "N-PT-0012",
    ]
    # Just NE of N-PT-0013: N-PT-0014 is closer to `near` than N-PT-0012 is,
    # yet from N-PT-0013 the nearest neighbour is N-PT-0012 (165 m vs 358 m).
    assert plan(mini_net, discs, FakeTrustProvider(), near=(26.1055, 44.4322))["visit_order"] == [
        "N-PT-0013",
        "N-PT-0012",
        "N-PT-0014",
    ]


def _stub_service(monkeypatch, net, discrepancies):
    state = SimpleNamespace(network=net, discrepancies=discrepancies, provider=FakeTrustProvider())
    monkeypatch.setitem(sys.modules, "gridtrust.engine.service", SimpleNamespace(get_state=lambda: state))


def test_R034_api_fieldwork_uses_service_state_and_near(mini_net, monkeypatch):
    discs = [
        _disc("D-1", "E-0451", impact_clients=20),
        _disc("D-2", "N-CD-0201", impact_clients=5),
        _disc("D-3", "N-CD-0301", impact_clients=1),
    ]
    _stub_service(monkeypatch, mini_net, discs)

    client = TestClient(app)
    r_no_near = client.get("/api/fieldwork")
    assert r_no_near.status_code == 200
    assert r_no_near.json()["visit_order"] == ["N-PT-0012", "N-PT-0013", "N-PT-0014"]

    r_near = client.get("/api/fieldwork?near=26.108,44.434")
    assert r_near.status_code == 200
    body = r_near.json()
    assert body["visit_order"] == ["N-PT-0014", "N-PT-0013", "N-PT-0012"]
    assert [g["pt_id"] for g in body["groups"]] == ["N-PT-0012", "N-PT-0013", "N-PT-0014"]


@pytest.mark.parametrize(
    "bad_near",
    ["bad", "26.1", "26.1,44.4,1", "26.1,abc", "nan,44.4", "inf,44.4", "200,44.4", "26.1,100"],
)
def test_R034_api_fieldwork_bad_near_returns_422(mini_net, monkeypatch, bad_near):
    _stub_service(monkeypatch, mini_net, [])

    client = TestClient(app)
    assert client.get(f"/api/fieldwork?near={bad_near}").status_code == 422
