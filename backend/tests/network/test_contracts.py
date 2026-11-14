"""R-001 network contracts + NetworkModel fixture implementation (T-00)."""

from pathlib import Path

from gridtrust.contracts.network import NetworkModel, load_network

FIX = str(Path(__file__).parent / "fixture_tiny")


def test_r001_load_network_satisfies_protocol():
    m = load_network(FIX)
    assert isinstance(m, NetworkModel)
    assert len(m.nodes()) == 7 and len(m.edges()) == 6 and len(m.clients()) == 1
    assert m.techspecs()["TS-1"].material == "Al"


def test_r001_metric_coords_in_stereo70():
    n = load_network(FIX).get("N-PT-1")
    x, y = n.geom_m
    # Bucharest in EPSG:3844 is roughly x 580-600 km, y 320-340 km
    assert 550_000 < x < 620_000 and 300_000 < y < 360_000


def test_r001_edge_length_computed_in_metres():
    e = load_network(FIX).get("E-1")
    assert 50 < e.length_m < 80


def test_r001_graph_has_edge_ids():
    g = load_network(FIX).graph()
    assert g.edges["N-PT-1", "N-P-1"]["id"] == "E-1"


def test_r001_zones_are_pt_service_areas():
    m = load_network(FIX)
    assert m.zone_of("N-SP-1") == "Z-N-PT-1"
    assert m.zone_of("E-2") == "Z-N-PT-1"
    assert m.zone_of("N-P-3") == "Z-N-PT-2"
    assert m.zone_of("N-SS-1") is None  # MV side belongs to no zone
    assert m.zone_of("E-MV-2") is None


def test_r001_upstream_path_to_feeding_pt():
    m = load_network(FIX)
    assert m.upstream_path("N-SP-1") == ["N-SP-1", "E-3", "N-P-2", "E-2", "N-P-1", "E-1", "N-PT-1"]
    assert m.upstream_path("E-2")[-1] == "N-PT-1"
    assert m.upstream_path("N-SS-1") == []


def test_r001_get_unknown_is_none():
    assert load_network(FIX).get("nope") is None
