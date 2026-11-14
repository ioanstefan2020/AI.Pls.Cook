"""Source reliability learning (R-018): Beta updates from decisions. MASTER-PLAN 8.1 item 4."""

from __future__ import annotations

from gridtrust.contracts.evidence import Source
from gridtrust.lake.registry import update_counts


def agreement_for(
    outcome: str, supporting: list[str], contradicting: list[str]
) -> tuple[list[str], list[str]]:
    """(agreeing, disagreeing) source ids for a decision outcome.

    approve: supporting agree, contradicting disagree. reject: the reverse. field_check: nobody."""
    if outcome == "approve":
        return list(supporting), list(contradicting)
    if outcome == "reject":
        return list(contradicting), list(supporting)
    if outcome == "field_check":
        return [], []
    raise ValueError(f"unknown outcome: {outcome!r}")


def beta_update(
    sources: dict[str, Source], agreeing: list[str], disagreeing: list[str], method: str, cfg
) -> dict[str, tuple[float, float]]:
    """{source_id: (d_alpha, d_beta)}: agreeing alpha += m, disagreeing beta += m.

    m = cfg.learn_field for method "field", else cfg.learn_desk. A source listed in both lists gets
    both increments; a source repeated within one list (several observations) counts once. Unknown ids raise
    ValueError."""
    m = cfg.learn_field if method == "field" else cfg.learn_desk
    out: dict[str, tuple[float, float]] = {}
    for ids, side in ((agreeing, 0), (disagreeing, 1)):
        for sid in dict.fromkeys(ids):  # once per source per decision, however many observations it had
            if sid not in sources:
                raise ValueError(f"unknown source id: {sid!r}")
            da, db_ = out.get(sid, (0.0, 0.0))
            out[sid] = (da + m, db_) if side == 0 else (da, db_ + m)
    return out


def apply(conn, deltas: dict[str, tuple[float, float]]) -> None:
    """Persist the deltas in the caller's transaction (silver.sources)."""
    for sid, (da, db_) in deltas.items():
        update_counts(sid, da, db_, conn)
