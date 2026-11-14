"""GET /api/trace/{id} (T-13, R-033). Included by api/network/__init__.py."""

from typing import Any

from fastapi import APIRouter, HTTPException

from gridtrust.contracts.evidence import get_trust_provider
from gridtrust.network.store import get_network
from gridtrust.network.trace import trace

router = APIRouter()


@router.get("/trace/{asset_id}")
def trace_route(asset_id: str) -> dict[str, Any]:
    out = trace(get_network(), get_trust_provider(), asset_id)
    if out is None:
        raise HTTPException(404, f"unknown asset {asset_id}")
    return out
