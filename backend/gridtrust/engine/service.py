"""Engine state lifecycle, rebuild, discrepancy persistence and TrustProvider wiring (T-23)."""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from psycopg.types.json import Jsonb

from gridtrust.contracts.evidence import (
    Decision,
    Discrepancy,
    Observation,
    load_trust_config,
    set_trust_provider,
)
from gridtrust.contracts.network import NetworkModel, load_network
from gridtrust.db import connect, database_url
from gridtrust.engine import kpis
from gridtrust.engine.discrepancy import detect
from gridtrust.engine.match import Match, match_observations, obs_key
from gridtrust.engine.trust import TrustEngine
from gridtrust.lake import get_observations, get_sources, seed_sources, set_on_ingest
from gridtrust.network import store

REPO = Path(__file__).resolve().parents[3]
DECIDED_STATUSES: frozenset[str] = frozenset({"approved", "rejected", "field_check"})
_DISCREPANCY_CLAIM: dict[str, str] = {
    "missing_in_gis": "exists",
    "ghost_in_gis": "exists",
    "stale": "exists",
    "moved": "position",
    "attribute_mismatch": "attribute",
    "connectivity_mismatch": "connectivity",
}

_lock = threading.RLock()
_state: EngineState | None = None
_state_db: str | None = None


@dataclass
class EngineState:
    network: NetworkModel
    observations: list[Observation]
    matches: list[Match]
    discrepancies: list[Discrepancy]
    provider: TrustEngine
    now: datetime


def _load_network() -> NetworkModel:
    get_net = getattr(store, "get_network", None)
    network = get_net() if callable(get_net) else None
    if network is not None:
        return network
    return load_network(str(REPO / "data" / "fixtures" / "mini"))


def _field_check_key(kind: str, asset_id: str | None, proposed_change: dict[str, Any] | None) -> tuple | None:
    if asset_id is None:
        return None
    diff = (proposed_change or {}).get("properties", {}).get("diff", {})
    return (kind, asset_id, diff.get("attribute") if kind == "attribute_mismatch" else None)


def _next_disc_id(used: set[str], counter: list[int]) -> str:
    while True:
        cand = f"D-{counter[0]:04d}"
        counter[0] += 1
        if cand not in used:
            used.add(cand)
            return cand


def _sync_discrepancies(conn, detected: list[Discrepancy]) -> list[Discrepancy]:
    existing = conn.execute(
        """select id, kind, asset_id, zone_id, proposed_change, supporting, contradicting,
                  confidence, lane, status, impact_clients
           from gold.discrepancies order by id"""
    ).fetchall()
    all_existing_ids = {r["id"] for r in existing}
    max_num = max(
        (int(i[2:]) for i in all_existing_ids if i.startswith("D-") and i[2:].isdigit()),
        default=0,
    )
    counter = [max_num + 1]
    used_ids = {r["id"] for r in existing if r["status"] in DECIDED_STATUSES}

    reusable_by_key = {}
    reusable_missing = []
    for r in existing:
        if r["status"] in ("approved", "rejected"):
            continue
        k = _field_check_key(r["kind"], r["asset_id"], r["proposed_change"])
        if k is not None:
            reusable_by_key[k] = r
        elif r["kind"] == "missing_in_gis":
            reusable_missing.append(r)

    resolved: list[Discrepancy] = []
    for d in detected:
        did: str | None = None
        status = d.status
        k = _field_check_key(d.kind, d.asset_id, d.proposed_change)
        if k is not None and k in reusable_by_key:
            prev = reusable_by_key.pop(k)
            did = prev["id"]
            used_ids.add(did)
            if prev["status"] == "field_check":
                status = "field_check"
        elif d.kind == "missing_in_gis":
            sup = set(d.supporting)
            match_prev = next((r for r in reusable_missing if set(r["supporting"]) & sup), None)
            if match_prev is not None:
                reusable_missing.remove(match_prev)
                did = match_prev["id"]
                used_ids.add(did)
                if match_prev["status"] == "field_check":
                    status = "field_check"
        if did is None:
            if d.id not in used_ids and d.id not in all_existing_ids:
                did = d.id
                used_ids.add(did)
            else:
                did = _next_disc_id(used_ids | all_existing_ids, counter)
                used_ids.add(did)
        resolved.append(d.model_copy(update={"id": did, "status": status}))

    active_ids = [d.id for d in resolved]
    if active_ids:
        conn.execute(
            "delete from gold.discrepancies where status != all(%s) and id != all(%s)",
            (list(DECIDED_STATUSES), active_ids),
        )
    else:
        conn.execute("delete from gold.discrepancies where status != all(%s)", (list(DECIDED_STATUSES),))

    for d in resolved:
        conn.execute(
            """insert into gold.discrepancies (
                   id, kind, asset_id, zone_id, proposed_change, supporting, contradicting,
                   confidence, lane, status, impact_clients, updated_at
               ) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, now())
               on conflict (id) do update set
                   kind = excluded.kind,
                   asset_id = excluded.asset_id,
                   zone_id = excluded.zone_id,
                   proposed_change = excluded.proposed_change,
                   supporting = excluded.supporting,
                   contradicting = excluded.contradicting,
                   confidence = excluded.confidence,
                   lane = excluded.lane,
                   status = case
                       when gold.discrepancies.status = any(%s) then gold.discrepancies.status
                       else excluded.status
                   end,
                   impact_clients = excluded.impact_clients,
                   updated_at = now()""",
            (
                d.id,
                d.kind,
                d.asset_id,
                d.zone_id,
                Jsonb(d.proposed_change) if d.proposed_change is not None else None,
                d.supporting,
                d.contradicting,
                d.confidence,
                d.lane,
                d.status,
                d.impact_clients,
                list(DECIDED_STATUSES),
            ),
        )

    rows = conn.execute(
        """select id, kind, asset_id, zone_id, proposed_change, supporting, contradicting,
                  confidence, lane, status, impact_clients
           from gold.discrepancies order by id"""
    ).fetchall()
    return [Discrepancy(**r) for r in rows]


def _verified_assets(conn) -> dict[tuple[str, str], str]:
    rows = conn.execute(
        """select g.asset_id, g.kind, dec.ts_text
           from gold.decisions dec
           join gold.discrepancies g on g.id = dec.discrepancy_id
           where g.asset_id is not null
             and (dec.outcome = 'approve' or (dec.outcome = 'reject' and dec.method = 'field'))
           order by dec.seq asc"""
    ).fetchall()
    return {
        (r["asset_id"], _DISCREPANCY_CLAIM[r["kind"]]): r["ts_text"]
        for r in rows
        if r["kind"] in _DISCREPANCY_CLAIM
    }


def _decisions_by_asset(conn) -> dict[str, list[dict[str, Any]]]:
    rows = conn.execute(
        """select g.asset_id, dec.id, dec.discrepancy_id, dec.actor, dec.role,
                  dec.outcome, dec.method, dec.note, dec.ts_text, dec.prev_hash, dec.hash
           from gold.decisions dec
           join gold.discrepancies g on g.id = dec.discrepancy_id
           where g.asset_id is not null
           order by dec.seq asc"""
    ).fetchall()
    out: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        dec = Decision(
            id=r["id"],
            discrepancy_id=r["discrepancy_id"],
            actor=r["actor"],
            role=r["role"],
            outcome=r["outcome"],
            method=r["method"],
            note=r["note"],
            ts=r["ts_text"],
            prev_hash=r["prev_hash"],
            hash=r["hash"],
        )
        out.setdefault(r["asset_id"], []).append(dec.model_dump())
    return out


def _build_evidence_lookup(
    observations: list[Observation],
    matches: list[Match],
    discrepancies: list[Discrepancy],
    dec_by_asset: dict[str, list[dict[str, Any]]],
):
    obs_by_id = {obs_key(o, i): o for i, o in enumerate(observations)}
    obs_by_asset: dict[str, list[dict[str, Any]]] = {}
    seen_obs: dict[str, set[str]] = {}

    def _add_obs(asset_id: str | None, oid: str, obs: Observation) -> None:
        if not asset_id:
            return
        seen = seen_obs.setdefault(asset_id, set())
        if oid not in seen:
            seen.add(oid)
            obs_by_asset.setdefault(asset_id, []).append(obs.model_dump())

    for m in matches:
        o = obs_by_id.get(m.obs_id)
        if o is not None:
            _add_obs(m.asset_id, m.obs_id, o)
    for i, o in enumerate(observations):
        _add_obs(o.target_asset_id, obs_key(o, i), o)

    disc_by_asset: dict[str, list[dict[str, Any]]] = {}
    for d in discrepancies:
        if d.asset_id is not None:
            disc_by_asset.setdefault(d.asset_id, []).append(d.model_dump())

    def _lookup(asset_id: str) -> dict[str, list[Any]]:
        return {
            "observations": list(obs_by_asset.get(asset_id, ())),
            "decisions": list(dec_by_asset.get(asset_id, ())),
            "discrepancies": list(disc_by_asset.get(asset_id, ())),
        }

    return _lookup


def _empty_evidence(_asset_id: str) -> dict[str, list[Any]]:
    return {"observations": [], "decisions": [], "discrepancies": []}


def reset_state() -> None:
    """Clear the cached EngineState (used by tests after resetting the database)."""
    global _state, _state_db
    with _lock:
        _state = None
        _state_db = None
        store.set_evidence_lookup(_empty_evidence)


def get_state(database: str | None = None) -> EngineState:
    """Return the cached EngineState, building it once per process/database (thread-safe)."""
    db_key = database_url(database)
    with _lock:
        if _state is None or _state_db != db_key:
            rebuild(database=database)
        assert _state is not None
        return _state


def rebuild(database: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    """Re-match observations, detect discrepancies, re-score trust, persist and snapshot."""
    global _state, _state_db
    ts_now = now or datetime.now(UTC)
    if ts_now.tzinfo is None:
        ts_now = ts_now.replace(tzinfo=UTC)
    db_key = database_url(database)

    with _lock:
        network = _load_network()
        cfg = load_trust_config()
        sources = get_sources(database)
        if not sources:
            seed_sources(database)
            sources = get_sources(database)
        observations = get_observations(database=database)
        if os.getenv("DATA_MODE") == "real":
            from gridtrust.engine.imagery import build_imagery_observations

            # Real mode: non-synthetic sources only (imagery, photos, human decisions)
            non_synthetic = [
                o for o in observations if sources.get(o.source_id) and not sources[o.source_id].synthetic
            ]
            has_imagery = any(o.source_id == "imagery_detection" for o in non_synthetic)
            if not has_imagery:
                imagery_obs = build_imagery_observations(network=network)
                non_synthetic.extend(imagery_obs)
            observations = non_synthetic

        matches = match_observations(network, observations, sources, cfg)
        detected = detect(network, observations, matches, sources, cfg, ts_now)

        with connect(database) as conn:
            discrepancies = _sync_discrepancies(conn, detected)
            verified = _verified_assets(conn)
            dec_by_asset = _decisions_by_asset(conn)

        provider = TrustEngine(network, observations, matches, sources, cfg, ts_now, verified=verified)
        before_provider = (
            _state.provider
            if (_state is not None and _state_db == db_key)
            else TrustEngine(network, [], [], sources, cfg, ts_now)
        )

        asset_ids = [a.id for a in [*network.nodes(), *network.edges()]]
        before_trust = before_provider.trust_for(asset_ids)
        after_trust = provider.trust_for(asset_ids)
        assets_changed = sum(
            1
            for aid in asset_ids
            if aid not in before_trust
            or aid not in after_trust
            or before_trust[aid].score != after_trust[aid].score
        )

        before_zones = before_provider.zone_trust()
        after_zones = provider.zone_trust()
        zones_changed = []
        for zid in sorted(after_zones):
            bz = before_zones.get(zid) or {}
            az = after_zones[zid]
            if (bz.get("trust"), bz.get("band")) != (az.get("trust"), az.get("band")):
                zones_changed.append(
                    {
                        "id": zid,
                        "trust_before": bz.get("trust"),
                        "trust_after": az.get("trust"),
                        "band_before": bz.get("band"),
                        "band_after": az.get("band"),
                    }
                )

        with connect(database) as conn:
            conn.execute(
                "insert into gold.events (type, text, assets_changed) values ('rescore', %s, %s)",
                (f"Rescored network: {assets_changed} asset(s) changed", assets_changed),
            )

        _state = EngineState(
            network=network,
            observations=observations,
            matches=matches,
            discrepancies=discrepancies,
            provider=provider,
            now=ts_now,
        )
        _state_db = db_key
        set_trust_provider(provider)
        store.set_evidence_lookup(_build_evidence_lookup(observations, matches, discrepancies, dec_by_asset))
        kpis.snapshot(network, provider, database=database)
        return {"assets_changed": assets_changed, "zones_changed": zones_changed}


set_on_ingest(lambda ids: rebuild()["assets_changed"])
