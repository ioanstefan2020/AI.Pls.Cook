"""Network routes (p1): /api/network, /assets/{id}, /zones, /search, /trace. Filled in T-12/T-13."""

from fastapi import APIRouter

router = APIRouter(tags=["network"])
