"""FastAPI app: /api/* routers (auto-discovered) + the built frontend (frontend/dist) on $PORT."""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from gridtrust.api import discover_routers
from gridtrust.api.config import router as config_router

REPO = Path(__file__).resolve().parents[2]
DIST = REPO / "frontend" / "dist"

log = logging.getLogger("gridtrust")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Build the trust engine once at startup so every route (zones, network, assets) sees real trust
    from the first request. No database or no engine yet: keep the fake provider and say so."""
    try:
        from gridtrust.engine.service import get_state  # p2

        get_state()
        log.info("trust engine ready")
    except Exception as exc:  # noqa: BLE001 - startup must not die without a database
        log.warning(
            "trust engine not built at startup (%s: %s); using the fake provider", type(exc).__name__, exc
        )
    yield


app = FastAPI(title="GridTrust", version="0.1.0", lifespan=lifespan)


def _db_status() -> str:
    """ok | down | absent (gridtrust.db from T-20 not there yet). Never raises."""
    try:
        from gridtrust.db import connect  # p2, T-20
    except ImportError:
        return "absent"
    try:
        with connect() as conn:
            conn.execute("select 1")
        return "ok"
    except Exception:
        return "down"


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "db": _db_status(),
        "data_mode": os.environ.get("DATA_MODE", "fixture").strip(),
        "llm_mode": os.environ.get("LLM_MODE", "replay").strip(),
    }


for _r in discover_routers():
    app.include_router(_r, prefix="/api")
app.include_router(config_router, prefix="/api")


if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets", check_dir=False), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404)
        target = (DIST / full_path).resolve()
        if full_path and target.is_file() and DIST.resolve() in target.parents:
            return FileResponse(target)
        if not (DIST / "index.html").is_file():
            raise HTTPException(status_code=404, detail="frontend not built: run make build")
        return FileResponse(DIST / "index.html")


def run() -> None:
    import uvicorn

    uvicorn.run("gridtrust.main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "3001")))
