"""Source registry in silver.sources: priors from config/sources.yaml, learned alpha/beta in the db."""

from __future__ import annotations

from typing import Any

from gridtrust.contracts.evidence import Source, load_sources, load_trust_config
from gridtrust.db import connect


def seed_sources(database: str | None = None) -> int:
    """Insert sources missing from the table. Never overwrites learned alpha/beta of existing rows,
    but refreshes their descriptive fields (label, half-life, sigma) from the YAML."""
    n = 0
    with connect(database) as conn:
        for s in load_sources().values():
            cur = conn.execute(
                """insert into silver.sources (id, kind, label, synthetic, prior, alpha0, beta0, alpha, beta,
                       half_life_days, position_sigma_m, lineage_rule)
                   values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   on conflict (id) do update set kind = excluded.kind, label = excluded.label,
                       synthetic = excluded.synthetic, half_life_days = excluded.half_life_days,
                       position_sigma_m = excluded.position_sigma_m, lineage_rule = excluded.lineage_rule
                   returning (xmax = 0) as inserted""",
                (
                    s.id,
                    s.kind,
                    s.label,
                    s.synthetic,
                    s.prior,
                    s.alpha,
                    s.beta,
                    s.alpha,
                    s.beta,
                    s.half_life_days,
                    s.position_sigma_m,
                    s.lineage_rule,
                ),
            )
            n += bool(cur.fetchone()["inserted"])
    return n


def _to_source(row: dict[str, Any]) -> Source:
    return Source(**{k: row[k] for k in Source.model_fields if k in row})


def get_sources(database: str | None = None) -> dict[str, Source]:
    with connect(database) as conn:
        rows = conn.execute("select * from silver.sources order by prior desc, id").fetchall()
    return {r["id"]: _to_source(r) for r in rows}


def source_stats(database: str | None = None) -> list[dict[str, Any]]:
    """Rows for GET /api/sources: Source + mean, ci90, n_obs, n_decisions (CONTRACTS.md)."""
    from gridtrust.lake.stats import credible_interval

    mass = load_trust_config().credible_interval
    with connect(database) as conn:
        rows = conn.execute(
            """select s.*, coalesce(o.n, 0) as n_obs
               from silver.sources s
               left join (select source_id, count(*) as n from silver.observations group by source_id) o
                 on o.source_id = s.id
               order by s.prior desc, s.id"""
        ).fetchall()
    out = []
    for r in rows:
        src = _to_source(r).model_dump()
        lo, hi = credible_interval(r["alpha"], r["beta"], mass)
        src.update(
            mean=round(r["alpha"] / (r["alpha"] + r["beta"]), 4),
            ci90=[round(lo, 4), round(hi, 4)],
            n_obs=r["n_obs"],
            n_decisions=r["n_decisions"],
        )
        out.append(src)
    return out


def update_counts(source_id: str, d_alpha: float, d_beta: float, conn) -> None:
    """Beta update inside the caller's transaction (T-23 calls this per decision)."""
    conn.execute(
        """update silver.sources set alpha = alpha + %s, beta = beta + %s,
               n_decisions = n_decisions + 1, updated_at = now() where id = %s""",
        (d_alpha, d_beta, source_id),
    )
