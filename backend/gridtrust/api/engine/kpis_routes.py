"""Dashboard API (R-019); engine state is loaded lazily by the service."""

from fastapi import APIRouter, Query

from gridtrust.engine import kpis

router = APIRouter()


@router.get("/kpis")
def get_kpis(sources: bool = Query(default=False)) -> dict:
    from gridtrust.engine.service import get_state

    state = get_state()
    res = kpis.kpis(state.network, state.provider, state.now)
    if sources:
        try:
            from gridtrust.db import connect

            with connect() as conn:
                rows = conn.execute(
                    "select id, alpha, beta, alpha/(alpha+beta) as mean from silver.sources order by mean desc"
                ).fetchall()
            res["source_reliability"] = [dict(r) for r in rows]
        except Exception:
            res["source_reliability"] = []
    return res


@router.get("/sources")
def get_sources() -> dict:
    try:
        from gridtrust.db import connect

        with connect() as conn:
            rows = conn.execute(
                "select id, alpha, beta, alpha/(alpha+beta) as mean from silver.sources order by mean desc"
            ).fetchall()
        return {"items": [dict(r) for r in rows]}
    except Exception:
        return {"items": []}


@router.get("/changes")
def get_changes(limit: int = Query(default=50, ge=0)) -> dict:
    return kpis.changes(limit)
