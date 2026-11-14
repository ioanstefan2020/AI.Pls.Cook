"""GIS dataset routes (p1, T-51, R-p1-002): upload, list, activate (CONTRACTS.md section 5)."""

from __future__ import annotations

import logging
import os
import sys
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from gridtrust.gisio import datasets

router = APIRouter(tags=["gis"])
log = logging.getLogger(__name__)

_ITEM_KEYS = ("dataset_id", "name", "role", "n_nodes", "n_edges", "uploaded_at", "source_file")


def _call(fn, *args) -> dict[str, Any]:
    try:
        return fn(*args)
    except datasets.DatasetError as exc:
        raise HTTPException(exc.status, exc.detail) from exc


@router.post("/gis/upload")
async def upload(
    file: Annotated[UploadFile, File()],
    name: Annotated[str | None, Form()] = None,
    role: Annotated[str, Form()] = "legacy",
):
    data = await file.read(datasets.MAX_BYTES + 1)
    return _call(datasets.add_dataset, file.filename or "", data, name, role)


@router.get("/gis/datasets")
def list_datasets() -> dict[str, Any]:
    reg = datasets.load_registry()
    return {"active": reg.get("active"), "items": [{k: it[k] for k in _ITEM_KEYS} for it in reg["items"]]}


@router.post("/gis/datasets/{ds_id}/activate")
def activate(ds_id: str) -> dict[str, Any]:
    return _call(datasets.activate, ds_id)


# Restart keeps the active dataset. Not under pytest (a local registry must not leak into other tests)
# and not when NETWORK_DIR is set explicitly.
if "pytest" not in sys.modules and not os.environ.get("NETWORK_DIR"):
    try:
        if ds := datasets.restore_active():
            log.info("GIS dataset %s restored as the active network", ds)
    except Exception as exc:  # noqa: BLE001 - a broken registry must not stop the API
        log.warning("active GIS dataset not restored: %s", exc)
