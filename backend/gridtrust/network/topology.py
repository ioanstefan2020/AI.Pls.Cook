"""Topology validation report (R-005): orphans, dangles, loops, broken edges, voltage hierarchy breaks.

uv run python -m gridtrust.network.topology [folder]     # prints the JSON report
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from typing import Any

import networkx as nx

from gridtrust.contracts.network import FEEDING_KINDS, NetworkModel, load_network

# A dangle is a degree-1 node where the network should continue; these kinds legitimately end a line.
_LEAF_OK = {"service_point", "substation"} | FEEDING_KINDS
_V_RANK = {"HV": 3, "MV": 2, "LV": 1}


def validate(model: NetworkModel) -> dict[str, Any]:
    g = model.graph()
    node_ids = {n.id for n in model.nodes()}
    kinds = {n.id: n.kind for n in model.nodes()}
    volt = {n.id: n.voltage for n in model.nodes()}

    broken = [e.id for e in model.edges() if e.from_node not in node_ids or e.to_node not in node_ids]
    self_loops = [e.id for e in model.edges() if e.from_node == e.to_node]
    orphans = sorted(n for n in g.nodes if g.degree(n) == 0)
    dangles = sorted(n for n in g.nodes if g.degree(n) == 1 and kinds.get(n) not in _LEAF_OK)

    # loops inside one zone's LV network (meshed LV is unusual; MV rings are normal and ignored)
    lv = g.edge_subgraph(
        (u, v) for u, v, d in g.edges(data=True) if model.zone_of(d["id"]) is not None
    ).copy()
    loops = [sorted(c) for c in nx.cycle_basis(lv)]

    # an LV edge touching an HV node, or an MV edge between two LV nodes, breaks the hierarchy
    hierarchy = []
    for e in model.edges():
        if e.voltage and e.from_node in volt and e.to_node in volt:
            ends = [volt[e.from_node], volt[e.to_node]]
            if e.voltage == "LV" and "HV" in ends:
                hierarchy.append(e.id)
            if e.voltage in ("MV", "HV") and all(v == "LV" for v in ends):
                hierarchy.append(e.id)

    comps = list(nx.connected_components(g))
    no_zone_lv = sorted(
        a.id for a in [*model.nodes(), *model.edges()] if a.voltage == "LV" and model.zone_of(a.id) is None
    )
    return {
        "counts": {
            "nodes": g.number_of_nodes(),
            "edges": len(model.edges()),
            "components": len(comps),
            "zones": len({z for a in [*model.nodes()] if (z := model.zone_of(a.id))}),
            "by_kind": dict(Counter(kinds.values())),
        },
        "orphans": orphans,
        "dangles": dangles,
        "loops": loops,
        "broken_edges": broken,
        "self_loops": self_loops,
        "voltage_hierarchy_breaks": hierarchy,
        "lv_without_zone": no_zone_lv,
        "component_sizes": sorted((len(c) for c in comps), reverse=True)[:10],
        "ok": g.number_of_nodes() > 0 and not (orphans or broken or self_loops or hierarchy),
    }


if __name__ == "__main__":
    from gridtrust.network.store import network_dir

    folder = sys.argv[1] if len(sys.argv) > 1 else str(network_dir())
    print(json.dumps(validate(load_network(folder)), indent=1))
