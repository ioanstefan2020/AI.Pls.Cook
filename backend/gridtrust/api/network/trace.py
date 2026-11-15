"""Trace and Fault Analysis API routes (R-033 + Fault Isolation & Dispatch).

GET /api/trace/{id}
POST /api/trace/fault
GET /api/trace/fault?assets=id1,id2
"""

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from gridtrust.contracts.evidence import get_trust_provider
from gridtrust.network.store import get_network
from gridtrust.network.trace import analyze_faults, trace

router = APIRouter()


class FaultRequest(BaseModel):
    assets: list[str] = Field(default_factory=list, description="List of faulted node, edge, or client IDs")


@router.post("/trace/fault")
def analyze_fault_post(req: FaultRequest) -> dict[str, Any]:
    return analyze_faults(get_network(), get_trust_provider(), req.assets)


@router.get("/trace/fault")
def analyze_fault_get(
    assets: str = Query(..., description="Comma-separated list of asset IDs"),
) -> dict[str, Any]:
    asset_list = [a.strip() for a in assets.split(",") if a.strip()]
    return analyze_faults(get_network(), get_trust_provider(), asset_list)


@router.get("/trace/{asset_id}")
def trace_route(asset_id: str) -> dict[str, Any]:
    out = trace(get_network(), get_trust_provider(), asset_id)
    if out is None:
        raise HTTPException(404, f"unknown asset {asset_id}")
    return out
