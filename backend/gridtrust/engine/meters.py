"""Smart-meter and outage co-occurrence analytics (T-24, R-032).

Turns meter records and outage events into silver Observations (source_id smart_meter or
outage_inference) without touching the database.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from gridtrust.contracts.evidence import Observation, RawRef
from gridtrust.contracts.network import FEEDING_KINDS, Client, NetworkModel, zone_id_for

SOURCE_SMART_METER = "smart_meter"
SOURCE_OUTAGE_INFERENCE = "outage_inference"
OUTAGE_WINDOW = timedelta(minutes=2)


@dataclass(frozen=True)
class _ParsedEvent:
    ts: datetime
    raw_ts: Any
    event_id: str
    pods: tuple[str, ...]


def _pt_index(network: NetworkModel) -> tuple[set[str], dict[str, str]]:
    pt_ids = {n.id for n in network.nodes() if n.kind in FEEDING_KINDS}
    zone_to_pt = {zone_id_for(pt_id): pt_id for pt_id in pt_ids}
    for n in network.nodes():
        if n.kind in FEEDING_KINDS and n.zone_id:
            zone_to_pt.setdefault(n.zone_id, n.id)
    return pt_ids, zone_to_pt


def _client_lookups(
    network: NetworkModel,
) -> tuple[dict[str, Client], dict[str, Client], dict[str, Client]]:
    by_pod: dict[str, Client] = {}
    by_node: dict[str, Client] = {}
    by_code: dict[str, Client] = {}
    for c in network.clients():
        if c.pod:
            by_pod[c.pod] = c
        if c.node_id:
            by_node[c.node_id] = c
        by_code[c.code] = c
    return by_pod, by_node, by_code


def _resolve_client(
    record: Mapping[str, Any],
    by_pod: dict[str, Client],
    by_node: dict[str, Client],
    by_code: dict[str, Client],
) -> Client | None:
    pod = record.get("pod")
    if pod and pod in by_pod:
        return by_pod[pod]
    node_id = record.get("node_id")
    if node_id and node_id in by_node:
        return by_node[node_id]
    code = record.get("code")
    if code and code in by_code:
        return by_code[code]
    return None


def _pt_from_upstream(network: NetworkModel, node_id: str | None, pt_ids: set[str]) -> str | None:
    if not node_id:
        return None
    path = network.upstream_path(node_id)
    for asset_id in reversed(path):
        if asset_id in pt_ids:
            return asset_id
        asset = network.get(asset_id)
        if asset is not None and getattr(asset, "kind", None) in FEEDING_KINDS:
            return asset_id
    return None


def _gis_pt_for_node(
    network: NetworkModel,
    node_id: str | None,
    pt_ids: set[str],
    zone_to_pt: dict[str, str],
) -> str | None:
    if not node_id:
        return None
    zone_id = network.zone_of(node_id)
    if zone_id:
        if zone_id in zone_to_pt:
            return zone_to_pt[zone_id]
        if zone_id.startswith("Z-"):
            return zone_id[2:]
    return _pt_from_upstream(network, node_id, pt_ids)


def _parse_ts(raw_ts: Any, now: datetime) -> datetime:
    if raw_ts is None:
        return now
    dt = raw_ts if isinstance(raw_ts, datetime) else datetime.fromisoformat(str(raw_ts))
    if dt.tzinfo is None and now.tzinfo is not None:
        dt = dt.replace(tzinfo=now.tzinfo)
    return dt


def _iso_ts(raw_ts: Any, now: datetime) -> str:
    if raw_ts is None:
        return now.isoformat()
    return raw_ts.isoformat() if isinstance(raw_ts, datetime) else str(raw_ts)


def pt_meter_counts(
    network: NetworkModel,
    meter_records: Iterable[Mapping[str, Any]],
) -> dict[str, dict[str, int]]:
    """Count smart meters per PT vs GIS clients per zone."""
    pt_ids, zone_to_pt = _pt_index(network)
    by_pod, by_node, by_code = _client_lookups(network)
    counts: dict[str, dict[str, int]] = {pt_id: {"meters": 0, "gis_clients": 0} for pt_id in sorted(pt_ids)}

    for client in network.clients():
        gis_pt = _gis_pt_for_node(network, client.node_id, pt_ids, zone_to_pt)
        if gis_pt:
            counts.setdefault(gis_pt, {"meters": 0, "gis_clients": 0})["gis_clients"] += 1

    for rec in meter_records:
        reported_pt = rec.get("pt_id")
        if reported_pt:
            pt_id = str(reported_pt)
        else:
            client = _resolve_client(rec, by_pod, by_node, by_code)
            sp_id = rec.get("node_id") or (client.node_id if client else None)
            pt_id = _gis_pt_for_node(network, sp_id, pt_ids, zone_to_pt) or ""
        if pt_id:
            counts.setdefault(pt_id, {"meters": 0, "gis_clients": 0})["meters"] += 1

    return counts


def meter_observations(
    network: NetworkModel,
    meter_records: Iterable[Mapping[str, Any]],
    now: datetime,
) -> list[Observation]:
    """Produce smart_meter Observations for PT mismatches and unexpected reverse flow."""
    pt_ids, zone_to_pt = _pt_index(network)
    by_pod, by_node, by_code = _client_lookups(network)
    observations: list[Observation] = []

    for rec in meter_records:
        client = _resolve_client(rec, by_pod, by_node, by_code)
        sp_id = rec.get("node_id") or (client.node_id if client else None)
        if not sp_id:
            continue

        meter_id = str(rec.get("meter_id") or rec.get("pod") or sp_id)
        pod = str(rec.get("pod") or (client.pod if client and client.pod else ""))
        observed_at = _iso_ts(rec.get("ts"), now)
        uri = f"meters://{meter_id}"

        reported_pt = rec.get("pt_id")
        if reported_pt:
            gis_pt = _gis_pt_for_node(network, sp_id, pt_ids, zone_to_pt)
            if str(reported_pt) != gis_pt:
                pod_label = f" (POD {pod})" if pod else ""
                snippet = (
                    f"Smart meter {meter_id}{pod_label} reports to PT {reported_pt}, "
                    f"whereas GIS assigns {sp_id} to {gis_pt or 'unassigned'}."
                )
                observations.append(
                    Observation(
                        source_id=SOURCE_SMART_METER,
                        lineage_id=meter_id,
                        observed_at=observed_at,
                        target_asset_id=sp_id,
                        claim="connectivity",
                        value={"parent": str(reported_pt)},
                        extractor_confidence=1.0,
                        raw_ref=RawRef(uri=uri, snippet=snippet),
                    )
                )

        export_kwh = float(rec.get("active_export_kwh") or 0.0)
        has_reverse = bool(rec.get("has_reverse_flow")) or export_kwh > 0
        if has_reverse and client is not None and client.type == "consumer":
            pod_label = f" (POD {pod})" if pod else ""
            export_text = (
                f"{export_kwh:.1f} kWh reverse flow export" if export_kwh > 0 else "reverse flow export"
            )
            snippet = (
                f"Smart meter {meter_id}{pod_label} recorded {export_text}, "
                f"indicating client {client.code} is a prosumer rather than a consumer."
            )
            observations.append(
                Observation(
                    source_id=SOURCE_SMART_METER,
                    lineage_id=meter_id,
                    observed_at=observed_at,
                    target_asset_id=sp_id,
                    claim="attribute",
                    value={"attribute": "client_type", "value": "prosumer"},
                    extractor_confidence=1.0,
                    raw_ref=RawRef(uri=uri, snippet=snippet),
                )
            )

    return observations


def outage_observations(
    network: NetworkModel,
    events: Iterable[Mapping[str, Any]],
    now: datetime,
) -> list[Observation]:
    """Group outage PODs within 2 minutes and flag clients whose GIS PT differs from majority."""
    parsed = [
        _ParsedEvent(
            ts=_parse_ts(ev.get("ts"), now),
            raw_ts=ev.get("ts"),
            event_id=str(ev["event_id"]),
            pods=tuple(str(p) for p in ev.get("pods", ())),
        )
        for ev in events
    ]
    if not parsed:
        return []

    parsed.sort(key=lambda e: e.ts)
    clusters: list[list[_ParsedEvent]] = [[parsed[0]]]
    for ev in parsed[1:]:
        if ev.ts - clusters[-1][0].ts <= OUTAGE_WINDOW:
            clusters[-1].append(ev)
        else:
            clusters.append([ev])

    pt_ids, zone_to_pt = _pt_index(network)
    by_pod, _, by_code = _client_lookups(network)
    observations: list[Observation] = []

    for cluster in clusters:
        event_id = cluster[0].event_id
        observed_at = _iso_ts(cluster[0].raw_ts, now)
        seen_pods: set[str] = set()
        resolved: list[tuple[str, Client, str | None]] = []
        for ev in cluster:
            for pod in ev.pods:
                if pod in seen_pods:
                    continue
                seen_pods.add(pod)
                client = by_pod.get(pod) or by_code.get(pod)
                if client is None or not client.node_id:
                    continue
                gis_pt = _pt_from_upstream(network, client.node_id, pt_ids)
                if gis_pt is None:
                    gis_pt = _gis_pt_for_node(network, client.node_id, pt_ids, zone_to_pt)
                resolved.append((pod, client, gis_pt))

        votes = [pt for _, _, pt in resolved if pt is not None]
        if not votes:
            continue

        majority_pt, majority_count = Counter(votes).most_common(1)[0]
        if majority_count * 2 <= len(votes):
            continue

        for pod, client, gis_pt in resolved:
            if gis_pt != majority_pt:
                snippet = (
                    f"Outage {event_id} affected {len(resolved)} co-occurring PODs "
                    f"({majority_count} on {majority_pt}); {pod} lost power with them "
                    f"but GIS assigns {client.node_id} to {gis_pt or 'unassigned'}."
                )
                observations.append(
                    Observation(
                        source_id=SOURCE_OUTAGE_INFERENCE,
                        lineage_id=event_id,
                        observed_at=observed_at,
                        target_asset_id=client.node_id,
                        claim="connectivity",
                        value={"parent": majority_pt},
                        extractor_confidence=1.0,
                        raw_ref=RawRef(uri=f"outages://{event_id}", snippet=snippet),
                    )
                )

    return observations
