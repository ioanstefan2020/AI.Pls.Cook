"""R-005 topology validation report (orphans, dangles, loops) and R-006 zones as PT service areas."""

import json
import shutil
from pathlib import Path

from gridtrust.contracts.network import load_network
from gridtrust.network.topology import validate
from gridtrust.network.zones import build_zones

TINY = Path(__file__).parent / "fixture_tiny"
MINI = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "mini"


def test_r005_clean_tiny_network_report():
    r = validate(load_network(str(TINY)))
    assert r["ok"] and r["orphans"] == [] and r["loops"] == [] and r["broken_edges"] == []
    assert r["counts"]["components"] == 1 and r["counts"]["zones"] == 2
    assert r["dangles"] == ["N-P-3"]  # pole at the end of a line with nothing after it


def test_r005_detects_orphan_loop_and_broken_edge(tmp_path):
    d = tmp_path / "net"
    shutil.copytree(TINY, d)
    nodes = json.loads((d / "nodes.geojson").read_text())
    nodes["features"].append(
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [26.2, 44.5]},
            "properties": {"id": "N-ORPHAN", "kind": "pole", "voltage": "LV"},
        }
    )
    (d / "nodes.geojson").write_text(json.dumps(nodes))
    edges = json.loads((d / "edges.geojson").read_text())
    for eid, a, b in (("E-LOOP", "N-P-2", "N-PT-1"), ("E-BROKEN", "N-P-1", "N-MISSING")):
        edges["features"].append(
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[26.103, 44.431], [26.102, 44.430]]},
                "properties": {
                    "id": eid,
                    "kind": "overhead_line",
                    "voltage": "LV",
                    "from_node": a,
                    "to_node": b,
                },
            }
        )
    (d / "edges.geojson").write_text(json.dumps(edges))
    r = validate(load_network(str(d)))
    assert "N-ORPHAN" in r["orphans"] and "E-BROKEN" in r["broken_edges"]
    assert any("N-PT-1" in loop and "N-P-2" in loop for loop in r["loops"])
    assert not r["ok"]


def test_r006_zones_are_pt_service_areas_on_fixture_town():
    m = load_network(str(MINI))
    zs = build_zones(m)
    assert [z.id for z in zs] == ["Z-N-PT-0012", "Z-N-PT-0013", "Z-N-PT-0014"]
    assert all(z.geom["type"] == "Polygon" and z.n_clients > 0 for z in zs)
    assert sum(z.n_clients for z in zs) == len(m.clients())
    r = validate(m)
    assert r["counts"]["components"] == 1 and r["broken_edges"] == []
