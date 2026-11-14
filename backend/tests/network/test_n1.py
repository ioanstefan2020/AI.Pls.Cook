"""R-043 N-1 view: zones lost per MV fault and which an alternate path (tie) restores."""

import json
import shutil
from pathlib import Path

from gridtrust.contracts.network import load_network
from gridtrust.network.n1 import n1_report

MINI = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "mini"


def test_r043_radial_fixture_has_no_alternate_path():
    r = n1_report(load_network(str(MINI)))
    by = {f["edge_id"]: f for f in r["faults"]}
    assert by["E-0100"]["zones_lost"] == ["Z-N-PT-0012", "Z-N-PT-0013", "Z-N-PT-0014"]
    assert by["E-0102"]["zones_lost"] == ["Z-N-PT-0014"]
    assert all(f["zones_restorable"] == [] for f in r["faults"])
    assert by["E-0100"]["clients_lost"] == len(load_network(str(MINI)).clients())
    assert r["summary"].startswith("radial")


def test_r043_lv_tie_makes_fault_restorable(tmp_path):
    d = tmp_path / "net"
    shutil.copytree(MINI, d)
    m = load_network(str(MINI))
    a = next(n for n in m.nodes() if n.kind == "pole" and m.zone_of(n.id) == "Z-N-PT-0013")
    b = next(n for n in m.nodes() if n.kind == "pole" and m.zone_of(n.id) == "Z-N-PT-0014")
    edges = json.loads((d / "edges.geojson").read_text())
    edges["features"].append(
        {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [a.geom["coordinates"], b.geom["coordinates"]]},
            "properties": {
                "id": "E-TIE",
                "kind": "underground_cable",
                "voltage": "LV",
                "from_node": a.id,
                "to_node": b.id,
            },
        }
    )
    (d / "edges.geojson").write_text(json.dumps(edges))
    r = n1_report(load_network(str(d)))
    by = {f["edge_id"]: f for f in r["faults"]}
    assert "E-TIE" in r["ties"]
    assert by["E-0102"]["zones_restorable"] == ["Z-N-PT-0014"] and by["E-0102"]["clients_lost"] == 0
