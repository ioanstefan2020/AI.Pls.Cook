"""R-004 sample ingest: KMZ -> network contract (nodes, edges, clients, TechSpec), writer, overlay (T-10)."""

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from gridtrust.contracts.network import load_network
from gridtrust.ingest.build import REPO, build_network
from gridtrust.ingest.sample import ingest_kml
from gridtrust.ingest.writer import write_network

KMZ = Path(__file__).with_name("sample_like.kmz")
MAPPING = REPO / "config" / "sample_mapping.yaml"
FIXTURE = REPO / "data" / "fixtures" / "mini"
BACKEND = REPO / "backend"


@pytest.fixture(scope="module")
def parts():
    return ingest_kml(KMZ, MAPPING, seed=42)


def test_r004_node_kinds(parts):
    kinds = Counter(n.kind for n in parts["nodes"])
    assert kinds["transformer_post"] == 1
    assert kinds["pole"] >= 5 and kinds["service_point"] == 2
    pt = next(n for n in parts["nodes"] if n.kind == "transformer_post")
    assert pt.code == "PTAB 9999" and pt.attrs["subtype"] == "PTAB"


def test_r004_edge_kinds_and_les_rebuilt(parts):
    kinds = {e.kind for e in parts["edges"]}
    assert kinds == {"overhead_line", "underground_cable", "service_drop"}
    les = [e for e in parts["edges"] if e.attrs.get("type_raw") == "LES"]
    assert len(les) == 1
    assert les[0].geom["type"] == "LineString"
    assert 96 <= les[0].length_m <= 126
    assert les[0].attrs["length_doc_m"] == 111.0 and les[0].attrs["section_mm2"] == 150.0
    assert les[0].attrs["feeder"] == "Plecare B" and les[0].attrs["name_raw"] == "Tronson T-001"


def test_r004_ids_unique_prefixed_and_edges_connected(parts):
    node_ids = [n.id for n in parts["nodes"]]
    edge_ids = [e.id for e in parts["edges"]]
    assert len(set(node_ids)) == len(node_ids) and len(set(edge_ids)) == len(edge_ids)
    assert all(i.startswith("N-S-") for i in node_ids) and all(i.startswith("E-S-") for i in edge_ids)
    for e in parts["edges"]:
        assert e.from_node in node_ids and e.to_node in node_ids


def test_r004_les_dash_end_snaps_to_pole_not_junction(parts):
    les = next(e for e in parts["edges"] if e.attrs.get("type_raw") == "LES")
    nodes = {n.id: n for n in parts["nodes"]}
    assert not nodes[les.from_node].attrs.get("synthetic_node")
    assert not nodes[les.to_node].attrs.get("synthetic_node")


def test_r004_synthetic_pt_links_for_both_feeders(parts):
    pt = next(n for n in parts["nodes"] if n.kind == "transformer_post")
    links = [e for e in parts["edges"] if e.attrs.get("synthetic_link")]
    assert {e.attrs["feeder"] for e in links} == {"Plecare A", "Plecare B"}
    assert all(pt.id in (e.from_node, e.to_node) and e.kind == "underground_cable" for e in links)


def test_r004_synthetic_enrichment_clients_and_specs(parts):
    sps = [n for n in parts["nodes"] if n.kind == "service_point"]
    clients = parts["clients"]
    assert len(clients) == len(sps)
    assert {c.node_id for c in clients} == {n.id for n in sps}
    assert all(c.code.startswith("C-S-") and c.pod.startswith("POD-S-") for c in clients)
    assert all(c.address.startswith("Str. Sintetica ") for c in clients)
    codes = {t.spec_code for t in parts["techspecs"]}
    assert all(c.startswith("TS-S-") for c in codes)
    assert all(e.spec_code in codes for e in parts["edges"])
    for a in parts["nodes"] + parts["edges"]:
        assert a.attrs["synthetic_fields"] == ["gis_last_update"]
        assert a.gis_last_update is None or "2012-01-01" <= a.gis_last_update <= "2025-12-31"


def test_r004_seeded_deterministic(parts):
    again = ingest_kml(KMZ, MAPPING, seed=42)
    assert [n.model_dump() for n in again["nodes"]] == [n.model_dump() for n in parts["nodes"]]
    assert [c.model_dump() for c in again["clients"]] == [c.model_dump() for c in parts["clients"]]


def test_r004_round_trip_load_network(parts, tmp_path):
    write_network(tmp_path, parts)
    net = load_network(str(tmp_path))
    pt = next(n for n in net.nodes() if n.kind == "transformer_post")
    assert len(net.edges()) == len(parts["edges"]) and len(net.clients()) == len(parts["clients"])
    for sp in (n for n in net.nodes() if n.kind == "service_point"):
        path = net.upstream_path(sp.id)
        assert path[0] == sp.id and path[-1] == pt.id
        assert net.zone_of(sp.id) == f"Z-{pt.id}"
    assert set(net.techspecs()) == {t.spec_code for t in parts["techspecs"]}


def _zones(net):
    return {net.zone_of(n.id) for n in net.nodes()} - {None}


def test_r004_overlay_fixture_plus_sample(tmp_path):
    build_network("overlay", KMZ, fixture_dir=FIXTURE, out_dir=tmp_path)
    net = load_network(str(tmp_path))
    assert len(_zones(net)) == 4
    assert net.get("E-0451") is not None
    fixture_ids = {
        f["properties"]["id"] for f in json.loads((FIXTURE / "nodes.geojson").read_text())["features"]
    }
    assert fixture_ids <= {n.id for n in net.nodes()}


def test_r004_overlay_missing_sample_falls_back_to_fixture(tmp_path, capsys):
    build_network("overlay", tmp_path / "nope.kmz", fixture_dir=FIXTURE, out_dir=tmp_path / "out")
    assert "WARNING" in capsys.readouterr().out
    net = load_network(str(tmp_path / "out"))
    assert len(_zones(net)) == 3 and not any(n.id.startswith("N-S-") for n in net.nodes())


def test_r004_refuses_sample_output_inside_repo_outside_lake():
    with pytest.raises(ValueError):
        build_network("sample", KMZ, out_dir=REPO / "data" / "fixtures" / "leak")


def test_r004_cli_overlay(tmp_path):
    out = subprocess.run(
        [
            sys.executable,
            "-m",
            "gridtrust.ingest",
            "--mode",
            "overlay",
            "--sample",
            "backend/tests/ingest/sample_like.kmz",
            "--out",
            str(tmp_path),
        ],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "transformer_post" in out and "clients" in out
