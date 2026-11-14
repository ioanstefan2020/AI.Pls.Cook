"""Dashboard numbers (R-019): /api/kpis, /api/changes and trust snapshots."""

from __future__ import annotations

from datetime import datetime, timedelta

from psycopg.types.json import Jsonb

from gridtrust.db import connect

BANDS = ("green", "amber", "red", "grey")
OPEN_STATUSES = ("open", "field_check", "auto_candidate")


def _zone_ids(network) -> list[str]:
    return sorted({a.zone_id for a in [*network.nodes(), *network.edges()] if a.zone_id})


def _asset_ids(network) -> list[str]:
    return [a.id for a in [*network.nodes(), *network.edges()]]


def _bands(network, provider) -> dict[str, int]:
    out = dict.fromkeys(BANDS, 0)
    for z in provider.zone_trust(_zone_ids(network)).values():
        out[z["band"]] = out.get(z["band"], 0) + 1
    return out


def kpis(network, provider, now: datetime, database: str | None = None) -> dict:
    ids = _asset_ids(network)
    trust = provider.trust_for(ids)
    cutoff = now - timedelta(days=365)
    verified = 0
    for t in trust.values():
        if t.last_verified:
            lv = datetime.fromisoformat(t.last_verified.replace("Z", "+00:00"))
            if lv.tzinfo is None:
                lv = lv.replace(tzinfo=now.tzinfo)
            verified += cutoff <= lv <= now
    with connect(database) as conn:
        rows = conn.execute(
            "select kind, count(*) as n from gold.discrepancies where status = any(%s) group by kind",
            (list(OPEN_STATUSES),),
        ).fetchall()
    by_kind = {r["kind"]: r["n"] for r in rows}
    return {
        "n_assets": len(ids),
        "n_zones": len(_zone_ids(network)),
        "zones_by_band": _bands(network, provider),
        "open_discrepancies": sum(n for k, n in by_kind.items() if k != "stale"),
        "by_kind": by_kind,
        "pct_verified_365d": round(verified / len(ids), 4) if ids else 0.0,
    }


def changes(limit: int = 50, database: str | None = None) -> dict:
    with connect(database) as conn:
        ev = conn.execute(
            "select ts, type, text, assets_changed from gold.events order by ts desc, id desc limit %s",
            (limit,),
        ).fetchall()
        sn = conn.execute(
            "select ts, avg_trust, zones_by_band from gold.trust_snapshots order by ts, id"
        ).fetchall()
    return {
        "feed": [
            {
                "ts": r["ts"].isoformat(),
                "type": r["type"],
                "text": r["text"],
                "assets_changed": r["assets_changed"],
            }
            for r in ev
        ],
        "snapshots": [
            {"ts": r["ts"].isoformat(), "avg_trust": r["avg_trust"], "zones_by_band": r["zones_by_band"]}
            for r in sn
        ],
    }


def snapshot(network, provider, database: str | None = None) -> None:
    trust = provider.trust_for(_asset_ids(network))
    avg = sum(t.score for t in trust.values()) / len(trust) if trust else None
    with connect(database) as conn:
        conn.execute(
            "insert into gold.trust_snapshots (avg_trust, zones_by_band) values (%s, %s)",
            (avg, Jsonb(_bands(network, provider))),
        )
