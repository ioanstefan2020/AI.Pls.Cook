"""R-028 Mini town fixture in contract format committed for tests and fallback demo."""

from pathlib import Path

from gridtrust.contracts.network import NetworkModel, load_network

REPO = Path(__file__).resolve().parents[3]
FIXTURE_DIR = str(REPO / "data" / "fixtures" / "mini")


def test_r028_mini_town_loads_via_network_model():
    m = load_network(FIXTURE_DIR)
    assert isinstance(m, NetworkModel)
    assert len(m.nodes()) == 122
    assert len(m.edges()) == 124
    assert len(m.clients()) == 40


def test_r028_mini_town_node_hierarchy():
    m = load_network(FIXTURE_DIR)
    kinds = {}
    for n in m.nodes():
        kinds[n.kind] = kinds.get(n.kind, 0) + 1

    assert kinds["substation"] == 1
    assert kinds["transformer_post"] == 3
    assert kinds["pole"] == 60
    assert kinds["distribution_box"] == 12
    assert kinds["branch_box"] == 6
    assert kinds["service_point"] == 40


def test_r028_mini_town_edge_kinds_and_validity():
    m = load_network(FIXTURE_DIR)
    node_ids = {n.id for n in m.nodes()}
    for e in m.edges():
        assert e.from_node in node_ids, f"Edge {e.id} from_node {e.from_node} missing"
        assert e.to_node in node_ids, f"Edge {e.id} to_node {e.to_node} missing"
        assert e.length_m is not None and e.length_m > 0

    mv_edges = [e for e in m.edges() if e.voltage == "MV"]
    assert len(mv_edges) == 3


def test_r028_mini_town_clients_and_prosumers():
    m = load_network(FIXTURE_DIR)
    clients = m.clients()
    assert len(clients) == 40

    prosumers = [c for c in clients if c.type == "prosumer"]
    consumers = [c for c in clients if c.type == "consumer"]
    assert len(prosumers) == 8
    assert len(consumers) == 32

    # Verify core demo client C-000123
    c123 = next((c for c in clients if c.code == "C-000123"), None)
    assert c123 is not None
    assert c123.pod == "POD-RO-000123"
    assert c123.node_id == "N-SP-0123"
    assert c123.type == "prosumer"
    assert c123.pv_kw == 5.0
    assert c123.contracted_kw == 7.0


def test_r028_mini_town_zones_and_tracing():
    m = load_network(FIXTURE_DIR)

    # Substation is MV, should belong to no zone
    assert m.zone_of("N-SS-0001") is None
    # Inter-PT MV tie edges between two distinct zones have no single zone
    assert m.zone_of("E-0101") is None
    assert m.zone_of("E-0102") is None

    # Core demo path
    assert m.zone_of("N-PT-0012") == "Z-N-PT-0012"
    assert m.zone_of("N-CD-0031") == "Z-N-PT-0012"
    assert m.zone_of("E-0451") == "Z-N-PT-0012"
    assert m.zone_of("N-SP-0123") == "Z-N-PT-0012"

    # Upstream path for client service point
    path = m.upstream_path("N-SP-0123")
    assert path[0] == "N-SP-0123"
    assert path[-1] == "N-PT-0012"

    # All client service points trace back to their feeding PT
    for client in m.clients():
        assert client.node_id is not None
        p = m.upstream_path(client.node_id)
        assert len(p) >= 3, f"Path too short for {client.code}"
        assert p[-1] in ("N-PT-0012", "N-PT-0013", "N-PT-0014")


def test_r028_mini_town_techspecs():
    m = load_network(FIXTURE_DIR)
    specs = m.techspecs()
    assert "TS-88812" in specs
    assert specs["TS-88812"].material == "Al"
    assert specs["TS-88812"].section_mm2 == 150.0
    assert specs["TS-88812"].length_m == 96.4
    assert "TS-20101" in specs
    assert "TS-44101" in specs


def test_r028_mini_town_documents():
    docs_dir = REPO / "data" / "fixtures" / "mini" / "docs"
    assert (docs_dir / "WO-2291.txt").exists()
    assert (docs_dir / "WO-2292.txt").exists()
    assert (docs_dir / "ATR-1044.txt").exists()
    assert (docs_dir / "PIF-1044.txt").exists()

    wo_text = (docs_dir / "WO-2291.txt").read_text(encoding="utf-8")
    assert "cablu LES mutat pe partea dreapta a sensului giratoriu" in wo_text
    assert "E-0451" in wo_text

    atr_text = (docs_dir / "ATR-1044.txt").read_text(encoding="utf-8")
    pif_text = (docs_dir / "PIF-1044.txt").read_text(encoding="utf-8")
    assert "PRJ-1044" in atr_text
    assert "PRJ-1044" in pif_text


def test_r028_stereo70_metric_bounds():
    m = load_network(FIXTURE_DIR)
    for n in m.nodes():
        assert n.geom_m is not None
        x, y = n.geom_m
        # Bucharest region bounds in Stereo 70 (EPSG:3844)
        assert 550_000 < x < 620_000, f"Node {n.id} x coordinate {x} out of range"
        assert 300_000 < y < 360_000, f"Node {n.id} y coordinate {y} out of range"
