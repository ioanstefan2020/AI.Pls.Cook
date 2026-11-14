"""Dashboard API (R-019); engine state is loaded lazily by the service."""

from fastapi import APIRouter, Query

from gridtrust.engine import kpis

router = APIRouter()


@router.get("/kpis")
def get_kpis() -> dict:
    from gridtrust.engine.service import get_state

    state = get_state()
    return kpis.kpis(state.network, state.provider, state.now)


@router.get("/changes")
def get_changes(limit: int = Query(default=50, ge=0)) -> dict:
    return kpis.changes(limit)
