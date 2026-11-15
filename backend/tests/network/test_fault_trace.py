"""Tests for fault root-cause analysis, common error isolation, and electrician dispatch."""

from pathlib import Path

from gridtrust.contracts.evidence import FakeTrustProvider
from gridtrust.contracts.network import load_network
from gridtrust.network.trace import analyze_faults

MINI = str(Path(__file__).resolve().parents[3] / "data" / "fixtures" / "mini")


def test_fault_analysis_single_node():
    model = load_network(MINI)
    trust = FakeTrustProvider()
    res = analyze_faults(model, trust, ["N-SP-0123"])

    assert res["has_common_cause"] is False
    assert len(res["reported_assets"]) == 1
    assert res["reported_assets"][0]["id"] == "N-SP-0123"
    assert res["common_pt_id"] == "N-PT-0012"
    assert res["target_station"] is not None
    assert res["target_station"]["id"] == "N-PT-0012"
    assert "https://www.google.com/maps/dir/?api=1" in res["target_station"]["nav_url"]
    assert res["common_root_asset_id"] in ("E-0901", "N-CD-0031")
    assert res["all_geom"]["type"] == "FeatureCollection"
    assert len(res["all_geom"]["features"]) >= 2
    assert "postul" in res["summary_ro"].lower() or "transformare" in res["summary_ro"].lower()


def test_fault_analysis_client_code():
    model = load_network(MINI)
    trust = FakeTrustProvider()
    # C-000123 is connected to N-SP-0123
    res = analyze_faults(model, trust, ["C-000123"])

    assert len(res["reported_assets"]) == 1
    assert res["reported_assets"][0]["resolved_id"] == "N-SP-0123"
    assert res["target_station"]["id"] == "N-PT-0012"


def test_fault_analysis_common_cause_multiple_assets():
    model = load_network(MINI)
    trust = FakeTrustProvider()

    # N-SP-0123 and N-SP-0102 both converge at N-CD-0031 and lead to N-PT-0012
    res = analyze_faults(model, trust, ["N-SP-0123", "N-SP-0102"])

    assert res["has_common_cause"] is True
    assert res["common_pt_id"] == "N-PT-0012"
    assert res["common_root_asset_id"] == "N-CD-0031"
    assert res["target_station"]["id"] == "N-PT-0012"
    assert res["time_savings_min"] >= 30
    assert "Eroare comună" in res["summary_ro"] or "comună" in res["summary_ro"]
    assert res["common_geom"] is not None
    assert res["common_geom"]["type"] == "LineString"

    # Check GeoJSON roles in all_geom
    roles = {f["properties"]["role"] for f in res["all_geom"]["features"]}
    assert "reported_fault" in roles
    assert "fault_branch_line" in roles
    assert "fault_shared_line" in roles
    assert "root_cause_junction" in roles
    assert "target_station" in roles


def test_fault_analysis_different_transformer_zones():
    model = load_network(MINI)
    trust = FakeTrustProvider()

    # N-SP-0123 is on N-PT-0012, find a node on a different PT (e.g. N-PT-0013)
    node_on_pt13 = None
    for n in model.nodes():
        up = model.upstream_path(n.id)
        if up and up[-1] == "N-PT-0013":
            node_on_pt13 = n.id
            break

    assert node_on_pt13 is not None
    res = analyze_faults(model, trust, ["N-SP-0123", node_on_pt13])

    assert res["has_common_cause"] is False
    assert len(res["target_stations"]) == 2
    pts = {s["id"] for s in res["target_stations"]}
    assert pts == {"N-PT-0012", "N-PT-0013"}
    assert res["time_savings_min"] == 0


def test_fault_analysis_empty():
    model = load_network(MINI)
    trust = FakeTrustProvider()

    res = analyze_faults(model, trust, [])
    assert res["reported_assets"] == []
    assert res["has_common_cause"] is False
