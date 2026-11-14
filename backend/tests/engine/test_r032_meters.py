"""R-032: smart-meter analytics (meters per PT, reverse flow, outage co-occurrence)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from gridtrust.contracts.network import load_network
from gridtrust.engine.meters import meter_observations, outage_observations, pt_meter_counts

MINI_FIXTURE = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "mini"
NOW = datetime(2026, 11, 14, 20, 0, tzinfo=timezone(timedelta(hours=2)))


def _meter_record(client, *, pt_id: str | None = None, export_kwh: float = 0.0, reverse: bool = False):
    rec = {
        "meter_id": f"MTR-{client.code}",
        "pod": client.pod,
        "node_id": client.node_id,
        "active_import_kwh": 310.0,
        "active_export_kwh": export_kwh,
        "has_reverse_flow": reverse,
        "ts": NOW.isoformat(),
    }
    if pt_id is not None:
        rec["pt_id"] = pt_id
    return rec


def test_R032_pt_meter_counts_compares_meters_with_gis_clients():
    net = load_network(str(MINI_FIXTURE))
    records = []
    for c in net.clients():
        # Reassign one client from N-PT-0012 to N-PT-0013 on the meter side
        reported_pt = "N-PT-0013" if c.code == "C-010002" else None
        records.append(_meter_record(c, pt_id=reported_pt))

    counts = pt_meter_counts(net, records)
    assert counts["N-PT-0012"] == {"meters": 13, "gis_clients": 14}
    assert counts["N-PT-0013"] == {"meters": 14, "gis_clients": 13}
    assert counts["N-PT-0014"] == {"meters": 13, "gis_clients": 13}


def test_R032_meter_reporting_another_pt_emits_one_connectivity_observation():
    net = load_network(str(MINI_FIXTURE))
    records = []
    for c in net.clients():
        if c.code == "C-010002":
            records.append(_meter_record(c, pt_id="N-PT-0013"))
        else:
            gis_pt = net.zone_of(c.node_id).removeprefix("Z-")
            records.append(_meter_record(c, pt_id=gis_pt))

    obs = meter_observations(net, records, NOW)
    assert len(obs) == 1
    o = obs[0]
    assert o.source_id == "smart_meter"
    assert o.lineage_id == "MTR-C-010002"
    assert o.target_asset_id == "N-SP-0102"
    assert o.claim == "connectivity"
    assert o.value == {"parent": "N-PT-0013"}
    assert o.observed_at == NOW.isoformat()
    assert o.raw_ref.uri == "meters://MTR-C-010002"
    assert o.raw_ref.snippet and "N-PT-0013" in o.raw_ref.snippet


def test_R032_reverse_flow_on_consumer_emits_one_attribute_observation():
    net = load_network(str(MINI_FIXTURE))
    by_code = {c.code: c for c in net.clients()}
    records = [
        # Already a prosumer in GIS -> no observation
        _meter_record(by_code["C-000123"], export_kwh=185.0, reverse=True),
        # Consumer with zero export -> no observation
        _meter_record(by_code["C-010003"], export_kwh=0.0, reverse=False),
        # Consumer with reverse flow export > 0 -> 1 attribute observation
        _meter_record(by_code["C-010004"], export_kwh=42.5, reverse=True),
    ]

    obs = meter_observations(net, records, NOW)
    assert len(obs) == 1
    o = obs[0]
    assert o.source_id == "smart_meter"
    assert o.lineage_id == "MTR-C-010004"
    assert o.target_asset_id == "N-SP-0104"
    assert o.claim == "attribute"
    assert o.value == {"attribute": "client_type", "value": "prosumer"}
    assert o.raw_ref.uri == "meters://MTR-C-010004"
    assert o.raw_ref.snippet and "prosumer" in o.raw_ref.snippet.lower()


def test_R032_outage_cooccurrence_flags_only_gis_misassigned_client():
    net = load_network(str(MINI_FIXTURE))
    events = [
        {
            "event_id": "OUT-2026-001",
            "ts": NOW.isoformat(),
            "pods": [
                "POD-RO-010002",  # N-PT-0012
                "POD-RO-010003",  # N-PT-0012
                "POD-RO-010004",  # N-PT-0012
                "POD-RO-020001",  # GIS says N-PT-0013 (N-SP-0201)
            ],
        }
    ]

    obs = outage_observations(net, events, NOW)
    assert len(obs) == 1
    o = obs[0]
    assert o.source_id == "outage_inference"
    assert o.lineage_id == "OUT-2026-001"
    assert o.target_asset_id == "N-SP-0201"
    assert o.claim == "connectivity"
    assert o.value == {"parent": "N-PT-0012"}
    assert o.raw_ref.uri == "outages://OUT-2026-001"
    assert o.raw_ref.snippet and "N-PT-0012" in o.raw_ref.snippet


def test_R032_outage_groups_within_two_minutes_and_skips_ties_and_far_events():
    net = load_network(str(MINI_FIXTURE))
    t0 = NOW
    events = [
        # Three PODs on N-PT-0012 + one on N-PT-0013 arriving across 90s (<= 2 min)
        {"event_id": "OUT-A1", "ts": t0.isoformat(), "pods": ["POD-RO-010002", "POD-RO-010003"]},
        {
            "event_id": "OUT-A2",
            "ts": (t0 + timedelta(seconds=90)).isoformat(),
            "pods": ["POD-RO-010004", "POD-RO-020001"],
        },
        # Separate event 5 minutes later: 1-vs-1 tie between N-PT-0013 and N-PT-0014 -> no majority
        {
            "event_id": "OUT-B1",
            "ts": (t0 + timedelta(minutes=5)).isoformat(),
            "pods": ["POD-RO-020002", "POD-RO-030001"],
        },
    ]

    obs = outage_observations(net, events, NOW)
    assert len(obs) == 1
    assert obs[0].target_asset_id == "N-SP-0201"
    assert obs[0].value == {"parent": "N-PT-0012"}
    assert obs[0].lineage_id == "OUT-A1"
    assert obs[0].raw_ref.uri == "outages://OUT-A1"
