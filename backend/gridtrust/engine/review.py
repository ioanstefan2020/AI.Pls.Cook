"""Human review decisions, hash-chained audit log and Beta reliability updates (R-016, R-017, R-018)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from gridtrust.contracts.evidence import (
    DECIDING_ROLES,
    GENESIS_HASH,
    Decision,
    Method,
    Outcome,
    Role,
    Source,
    decision_hash,
    load_trust_config,
)
from gridtrust.db import connect
from gridtrust.engine import reliability, service
from gridtrust.lake.store import set_status

_OUTCOME_STATUS: dict[str, str] = {
    "approve": "approved",
    "reject": "rejected",
    "field_check": "field_check",
}
_TERMINAL_STATUSES: frozenset[str] = frozenset({"approved", "rejected"})
_EVENT_VERB: dict[str, str] = {
    "approve": "Approved",
    "reject": "Rejected",
    "field_check": "Sent to field check",
}


class AlreadyDecidedError(ValueError):
    """Raised when attempting to decide a discrepancy that is already approved or rejected."""


def _sources_in_tx(conn) -> dict[str, Source]:
    rows = conn.execute("select * from silver.sources").fetchall()
    return {r["id"]: Source(**{k: r[k] for k in Source.model_fields if k in r}) for r in rows}


def decide(
    discrepancy_id: str,
    outcome: Outcome,
    method: Method,
    actor: str,
    role: Role,
    note: str = "",
    now: datetime | None = None,
    database: str | None = None,
) -> dict[str, Any]:
    """Record a human decision in one transaction, update source Beta counts, then rebuild trust."""
    if role not in DECIDING_ROLES:
        raise PermissionError(f"role {role!r} is not permitted to decide")
    if outcome not in _OUTCOME_STATUS:
        raise ValueError(f"unknown outcome: {outcome!r}")
    if method not in ("desk", "field"):
        raise ValueError(f"unknown method: {method!r}")

    ts_dt = now or datetime.now(UTC)
    if ts_dt.tzinfo is None:
        ts_dt = ts_dt.replace(tzinfo=UTC)
    ts_text = ts_dt.isoformat()
    cfg = load_trust_config()

    with connect(database) as conn:
        conn.execute("lock table gold.decisions in exclusive mode")
        disc = conn.execute(
            "select id, status, supporting, contradicting from gold.discrepancies where id = %s for update",
            (discrepancy_id,),
        ).fetchone()
        if disc is None:
            raise KeyError(discrepancy_id)
        if disc["status"] in _TERMINAL_STATUSES:
            raise AlreadyDecidedError(f"discrepancy {discrepancy_id} is already {disc['status']}")

        last = conn.execute("select seq, hash from gold.decisions order by seq desc limit 1").fetchone()
        prev_hash = last["hash"] if last else GENESIS_HASH
        next_num = (last["seq"] + 1) if last else 1
        dec_id = f"DEC-{next_num:04d}"

        dec = Decision(
            id=dec_id,
            discrepancy_id=discrepancy_id,
            actor=actor,
            role=role,
            outcome=outcome,
            method=method,
            note=note or "",
            ts=ts_text,
            prev_hash=prev_hash,
            hash="",
        )
        dec.hash = decision_hash(dec)

        conn.execute(
            """insert into gold.decisions
                   (id, discrepancy_id, actor, role, outcome, method, note, ts, ts_text, prev_hash, hash)
               values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                dec.id,
                dec.discrepancy_id,
                dec.actor,
                dec.role,
                dec.outcome,
                dec.method,
                dec.note,
                ts_dt,
                dec.ts,
                dec.prev_hash,
                dec.hash,
            ),
        )

        supporting: list[str] = list(disc["supporting"] or [])
        contradicting: list[str] = list(disc["contradicting"] or [])
        all_obs_ids = supporting + contradicting
        obs_source: dict[str, str] = {}
        if all_obs_ids:
            obs_rows = conn.execute(
                "select id, source_id from silver.observations where id = any(%s)", (all_obs_ids,)
            ).fetchall()
            obs_source = {r["id"]: r["source_id"] for r in obs_rows}

        sup_sources = [obs_source[oid] for oid in supporting if oid in obs_source]
        con_sources = [obs_source[oid] for oid in contradicting if oid in obs_source]

        sources = _sources_in_tx(conn)
        agreeing, disagreeing = reliability.agreement_for(outcome, sup_sources, con_sources)
        deltas = reliability.beta_update(sources, agreeing, disagreeing, method, cfg)
        sources_changed = []
        for sid, (da, db_) in deltas.items():
            if da == 0 and db_ == 0:
                continue
            s = sources[sid]
            sources_changed.append(
                {
                    "id": sid,
                    "mean_before": round(s.mean, 4),
                    "mean_after": round((s.alpha + da) / (s.alpha + da + s.beta + db_), 4),
                }
            )
        reliability.apply(conn, deltas)

        if outcome == "approve":
            if supporting:
                set_status(supporting, "accepted", conn)
            if contradicting:
                # Observations of other sources that supported the old GIS claim no longer match the
                # approved working model, so mark them refuted to exclude them from fusion and coverage.
                set_status(contradicting, "refuted", conn)
        elif outcome == "reject" and supporting:
            set_status(supporting, "refuted", conn)

        conn.execute(
            "update gold.discrepancies set status = %s, updated_at = now() where id = %s",
            (_OUTCOME_STATUS[outcome], discrepancy_id),
        )

        verb = _EVENT_VERB[outcome]
        ev_id = conn.execute(
            "insert into gold.events (type, text, assets_changed) values ('decision', %s, 0) returning id",
            (f"{verb} {discrepancy_id}",),
        ).fetchone()["id"]

    res = service.rebuild(database=database, now=ts_dt)
    n_changed = res["assets_changed"]
    with connect(database) as conn:
        conn.execute(
            "update gold.events set text = %s, assets_changed = %s where id = %s",
            (f"{verb} {discrepancy_id}; {n_changed} assets changed", n_changed, ev_id),
        )

    return {
        "decision": dec.model_dump(),
        "sources_changed": sources_changed,
        "assets_changed": n_changed,
        "zones_changed": res["zones_changed"],
    }


def batch_decide(
    ids: list[str],
    outcome: Outcome,
    method: Method,
    actor: str,
    role: Role,
    note: str = "",
    now: datetime | None = None,
    database: str | None = None,
) -> dict[str, Any]:
    """Apply decide() to each discrepancy id in order and aggregate the result."""
    if role not in DECIDING_ROLES:
        raise PermissionError(f"role {role!r} is not permitted to decide")
    if not ids:
        return {
            "decision": None,
            "decisions": [],
            "sources_changed": [],
            "assets_changed": 0,
            "zones_changed": [],
        }

    with connect(database) as conn:
        rows = conn.execute("select id, status from gold.discrepancies where id = any(%s)", (ids,)).fetchall()
    by_id = {r["id"]: r["status"] for r in rows}
    for did in ids:
        if did not in by_id:
            raise KeyError(did)
        if by_id[did] in _TERMINAL_STATUSES:
            raise AlreadyDecidedError(f"discrepancy {did} is already {by_id[did]}")

    results = [
        decide(did, outcome, method, actor, role, note=note, now=now, database=database) for did in ids
    ]

    src_agg: dict[str, dict[str, Any]] = {}
    zone_agg: dict[str, dict[str, Any]] = {}
    for r in results:
        for sc in r["sources_changed"]:
            sid = sc["id"]
            if sid not in src_agg:
                src_agg[sid] = dict(sc)
            else:
                src_agg[sid]["mean_after"] = sc["mean_after"]
        for zc in r["zones_changed"]:
            zid = zc["id"]
            if zid not in zone_agg:
                zone_agg[zid] = dict(zc)
            else:
                zone_agg[zid]["trust_after"] = zc["trust_after"]
                zone_agg[zid]["band_after"] = zc["band_after"]

    zones_changed = [
        z
        for z in zone_agg.values()
        if (z["trust_before"], z["band_before"]) != (z["trust_after"], z["band_after"])
    ]
    return {
        "decision": results[-1]["decision"],
        "decisions": [r["decision"] for r in results],
        "sources_changed": list(src_agg.values()),
        "assets_changed": sum(r["assets_changed"] for r in results),
        "zones_changed": zones_changed,
    }


def verify_chain(database: str | None = None) -> tuple[bool, str | None]:
    """Recompute every decision hash in seq order. Returns (True, None) or (False, first_bad_id)."""
    with connect(database) as conn:
        rows = conn.execute(
            """select id, discrepancy_id, actor, role, outcome, method, note, ts_text, prev_hash, hash
               from gold.decisions order by seq asc"""
        ).fetchall()
    expected_prev = GENESIS_HASH
    for r in rows:
        if r["prev_hash"] != expected_prev:
            return False, r["id"]
        d = Decision(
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
        if decision_hash(d) != r["hash"]:
            return False, r["id"]
        expected_prev = r["hash"]
    return True, None
