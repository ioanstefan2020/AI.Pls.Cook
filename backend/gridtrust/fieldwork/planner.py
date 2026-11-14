"""Fieldwork planner (R-034): group field-check tasks by transformer post, prioritize and order visits."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from shapely.geometry import shape

from gridtrust.contracts.evidence import Discrepancy, TrustProvider
from gridtrust.contracts.network import NetworkModel, Node, to_metric

_CLOSED_STATUSES = frozenset({"approved", "rejected"})


def _to_point(geom: dict[str, Any] | None) -> dict[str, Any] | None:
    if not geom:
        return None
    gtype = geom.get("type")
    if gtype == "Point":
        coords = geom.get("coordinates") or []
        return {"type": "Point", "coordinates": [coords[0], coords[1]]}
    if gtype == "LineString":
        coords = geom.get("coordinates") or []
        if coords:
            mid = coords[len(coords) // 2]
            return {"type": "Point", "coordinates": [mid[0], mid[1]]}
    pt = shape(geom).representative_point()
    return {"type": "Point", "coordinates": [pt.x, pt.y]}


def _task_geom(d: Discrepancy, network: NetworkModel, pt_id: str) -> dict[str, Any] | None:
    asset = network.get(d.asset_id) if d.asset_id else None
    proposed = (d.proposed_change or {}).get("geometry")
    pt = network.get(pt_id)
    raw = (asset.geom if asset is not None else None) or proposed or (pt.geom if pt is not None else None)
    return _to_point(raw)


def _pt_xy(network: NetworkModel, pt_id: str) -> tuple[float, float] | None:
    node = network.get(pt_id)
    if not isinstance(node, Node):
        return None
    if node.geom_m:
        return float(node.geom_m[0]), float(node.geom_m[1])
    x, y = to_metric(node.geom["coordinates"][0], node.geom["coordinates"][1])
    return x, y


def _nearest_neighbour_order(
    groups: list[dict[str, Any]],
    network: NetworkModel,
    near: tuple[float, float],
) -> list[str]:
    cur_x, cur_y = to_metric(near[0], near[1])
    located = {g["pt_id"]: xy for g in groups if (xy := _pt_xy(network, g["pt_id"])) is not None}
    prio = {g["pt_id"]: g["priority"] for g in groups}
    remaining = list(located)
    order: list[str] = []
    while remaining:
        nxt = min(
            remaining,
            key=lambda pid: (
                math.hypot(located[pid][0] - cur_x, located[pid][1] - cur_y),
                -prio[pid],
                pid,
            ),
        )
        order.append(nxt)
        remaining.remove(nxt)
        cur_x, cur_y = located[nxt]
    order.extend(g["pt_id"] for g in groups if g["pt_id"] not in located)
    return order


def plan(
    network: NetworkModel,
    discrepancies: list[Discrepancy],
    provider: TrustProvider,
    near: tuple[float, float] | None = None,
) -> dict[str, Any]:
    """Group open field-check discrepancies by PT, compute priority and visit order."""
    field_discs = [
        d
        for d in discrepancies
        if d.status not in _CLOSED_STATUSES and (d.lane == "field" or d.status == "field_check")
    ]
    if not field_discs:
        return {"groups": [], "visit_order": []}

    asset_ids = sorted({d.asset_id for d in field_discs if d.asset_id})
    trust_map = provider.trust_for(asset_ids) if asset_ids else {}

    grouped: dict[str, list[tuple[float, dict[str, Any]]]] = defaultdict(list)
    for d in field_discs:
        zone_id = d.zone_id or (network.zone_of(d.asset_id) if d.asset_id else None)
        if not zone_id or not zone_id.startswith("Z-"):
            continue
        pt_id = zone_id[2:]
        trust = trust_map[d.asset_id].score if d.asset_id and d.asset_id in trust_map else 0.0
        impact = max(1, d.impact_clients)
        task_prio = (1.0 - trust / 100.0) * impact
        task = {
            "discrepancy_id": d.id,
            "asset_id": d.asset_id,
            "kind": d.kind,
            "geom": _task_geom(d, network, pt_id),
        }
        grouped[pt_id].append((task_prio, task))

    if not grouped:
        return {"groups": [], "visit_order": []}

    groups: list[dict[str, Any]] = []
    for pt_id, entries in grouped.items():
        entries.sort(key=lambda item: (-item[0], item[1]["discrepancy_id"]))
        groups.append(
            {
                "pt_id": pt_id,
                "priority": round(sum(p for p, _ in entries), 6),
                "tasks": [t for _, t in entries],
            }
        )
    groups.sort(key=lambda g: (-g["priority"], g["pt_id"]))

    visit_order = (
        _nearest_neighbour_order(groups, network, near) if near is not None else [g["pt_id"] for g in groups]
    )
    return {"groups": groups, "visit_order": visit_order}
