"""GIS dataset routes (p1, T-51, R-p1-002): upload, list, activate (CONTRACTS.md section 5)."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from gridtrust.gisio import datasets

router = APIRouter(tags=["gis"])
log = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[3]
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


@router.post("/gis/demo_updated")
def demo_updated() -> dict[str, Any]:
    """Helper for demo: load the generated updated GIS (updated_gis_2026.geojson) and activate it."""
    updated_file = REPO / "data" / "fixtures" / "real_demo" / "updated_gis_2026.geojson"
    if not updated_file.exists():
        from gridtrust.scenarios.legacy_maker import build_legacy_scenario

        build_legacy_scenario()
    data = updated_file.read_bytes()
    ds_res = _call(
        datasets.add_dataset, "updated_gis_2026.geojson", data, "PPC PTAB 7812 Actualizat 2026", "observed"
    )
    act_res = _call(datasets.activate, ds_res["dataset_id"])
    return {**ds_res, **act_res}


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


@router.get("/export/observed.geojson")
def export_observed_geojson() -> dict[str, Any]:
    """T-52: the as-observed map, 100% from DetectedAssets (empty until T-81 output exists)."""
    from gridtrust.api.imagery.store import load_detected_assets
    from gridtrust.gisio.export_observed import to_geojson

    return to_geojson(load_detected_assets())


@router.get("/export/observed.kml")
def export_observed_kml() -> Response:
    from gridtrust.api.imagery.store import load_detected_assets
    from gridtrust.gisio.export_observed import to_kml

    return Response(
        to_kml(load_detected_assets()),
        media_type="application/vnd.google-earth.kml+xml",
        headers={"Content-Disposition": 'attachment; filename="observed.kml"'},
    )
