"""QA (T-11) topology/zones edge cases."""

import json

from gridtrust.contracts.network import load_network
from gridtrust.network.topology import validate
from gridtrust.network.zones import zones_for


def _empty_dir(tmp_path):
    for n in ("nodes", "edges", "clients"):
        (tmp_path / f"{n}.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": []}))
    return tmp_path


def test_empty_network_has_no_zones(tmp_path):
    assert zones_for(load_network(str(_empty_dir(tmp_path)))) == []


def test_qa_bug_empty_network_is_not_ok(tmp_path):
    """validate() reports ok=True for a network with 0 nodes; an empty build should not pass as valid."""
    r = validate(load_network(str(_empty_dir(tmp_path))))
    assert r["counts"]["nodes"] == 0
    assert r["ok"] is False
