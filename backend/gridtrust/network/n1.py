"""N-1 view (R-043): for each MV/HV edge fault, which zones lose supply and which an alternate path restores.

Normal supply = reachable from a substation over MV/HV edges only. Restorable = still reachable once
inter-zone ties are allowed too (an MV ring, or an LV edge joining two different zones, i.e. a tie the
zone BFS left without a zone). Radial feeders honestly report "no alternate path".
"""

from __future__ import annotations

from typing import Any

import networkx as nx

from gridtrust.contracts.network import FEEDING_KINDS, NetworkModel, zone_id_for


def _reach(g: nx.Graph, sources: list[str]) -> set[str]:
    seen: set[str] = set()
    for s in sources:
        if s in g and s not in seen:
            seen |= nx.node_connected_component(g, s)
    return seen


def n1_report(model: NetworkModel) -> dict[str, Any]:
    edges = {e.id: e for e in model.edges()}
    nodes = {n.id: n for n in model.nodes()}
    subs = [n.id for n in model.nodes() if n.kind == "substation"]
    pts = [n.id for n in model.nodes() if n.kind in FEEDING_KINDS]
    clients_per_zone: dict[str, int] = {}
    for c in model.clients():
        z = model.zone_of(c.node_id) if c.node_id else None
        if z:
            clients_per_zone[z] = clients_per_zone.get(z, 0) + 1

    def is_mv(eid: str) -> bool:
        return edges[eid].voltage in ("MV", "HV")

    def is_tie(eid: str) -> bool:
        e = edges[eid]
        za, zb = model.zone_of(e.from_node), model.zone_of(e.to_node)
        return e.voltage == "LV" and za is not None and zb is not None and za != zb

    g = model.graph()
    mv_edges = [(u, v, d["id"]) for u, v, d in g.edges(data=True) if is_mv(d["id"])]
    tie_edges = [(u, v, d["id"]) for u, v, d in g.edges(data=True) if is_tie(d["id"])]
    base = nx.Graph()
    base.add_nodes_from(subs + pts)
    base.add_edges_from((u, v) for u, v, _ in mv_edges)
    supplied = _reach(base, subs) & set(pts)

    faults = []
    for u, v, eid in sorted(mv_edges, key=lambda x: x[2]):
        cut = base.copy()
        cut.remove_edge(u, v)
        lost = sorted(supplied - _reach(cut, subs))
        if not lost:
            faults.append(
                {
                    "edge_id": eid,
                    "zones_lost": [],
                    "zones_restorable": [],
                    "zones_unserved": [],
                    "clients_lost": 0,
                }
            )
            continue
        # alternate: the whole network minus the faulted edge (MV rings, LV ties between zones)
        alt = g.copy()
        alt.remove_edge(u, v)
        reach_alt = _reach(alt, subs)
        restorable = sorted(p for p in lost if p in reach_alt)
        unserved = [p for p in lost if p not in restorable]
        zl = [zone_id_for(p) for p in lost]
        faults.append(
            {
                "edge_id": eid,
                "zones_lost": zl,
                "zones_restorable": [zone_id_for(p) for p in restorable],
                "zones_unserved": [zone_id_for(p) for p in unserved],
                "clients_lost": sum(clients_per_zone.get(zone_id_for(p), 0) for p in unserved),
            }
        )
    radial = all(not f["zones_restorable"] for f in faults)
    return {
        "substations": subs,
        "supplied_pts": sorted(supplied),
        "unsupplied_pts": sorted(set(pts) - supplied),
        "ties": [eid for _, _, eid in tie_edges],
        "faults": faults,
        "summary": (
            "radial: no MV fault has an alternate path in the GIS"
            if radial
            else f"{sum(1 for f in faults if f['zones_restorable'])} of {len(faults)} MV faults restorable"
        ),
        "names": {p: nodes[p].name for p in pts},
    }
