"""Imagery API (p1, T-55, R-p1-009; CONTRACTS.md section 5 "Imagery API"):
GET /api/imagery/{image_id}, GET /api/imagery/{image_id}.jpg, GET /api/detections?bbox=.
Helpers for /api/assets/{id} (imagery[], street_view): store.imagery_for_asset, store.street_view_for."""

import os
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from gridtrust.api.imagery import store
from gridtrust.api.imagery.store import imagery_for_asset, load_detected_assets, street_view_for

__all__ = ["router", "imagery_for_asset", "street_view_for", "load_detected_assets"]

router = APIRouter()


@router.get("/imagery/{image_id}", response_model=None)
def imagery(image_id: str) -> dict[str, Any] | FileResponse:
    # one route: ids contain ':' (mly:123), so "<id>.jpg" is told apart by its suffix
    want_jpg = image_id.endswith(".jpg")
    iid = image_id[:-4] if want_jpg else image_id
    rec = store.images().get(iid)
    if rec is None:
        raise HTTPException(404, f"unknown image {iid}")
    if want_jpg:
        f = store.thumb_file(rec)
        if f is None:
            raise HTTPException(404, f"no thumbnail for {iid}")
        return FileResponse(f, media_type="image/jpeg")
    return {
        "image": store.public_image(rec),
        "detections": store.detections_for_image(iid),
        "thumb_url": f"/api/imagery/{iid}.jpg",
    }


def _parse_bbox(bbox: str) -> tuple[float, float, float, float]:
    try:
        v = [float(x) for x in bbox.split(",")]
    except ValueError:
        raise HTTPException(400, "bbox must be minx,miny,maxx,maxy") from None
    if len(v) != 4 or v[0] > v[2] or v[1] > v[3]:
        raise HTTPException(400, "bbox must be minx,miny,maxx,maxy")
    return v[0], v[1], v[2], v[3]


@router.get("/detections")
def detections(bbox: str | None = Query(None)) -> dict[str, Any]:
    bb = _parse_bbox(bbox) if bbox is not None else None
    feats = []
    for da in load_detected_assets():
        g = da.get("geom")
        c = (g or {}).get("coordinates")
        if bb and not (c and bb[0] <= c[0] <= bb[2] and bb[1] <= c[1] <= bb[3]):
            continue
        props = {k: v for k, v in da.items() if k != "geom"}
        props.setdefault("matched_asset_id", None)
        feats.append({"type": "Feature", "geometry": g, "properties": props})
    return {"type": "FeatureCollection", "features": feats}


MAX_PHOTO_BYTES = 20 * 1024 * 1024


@router.post("/imagery/upload")
async def upload_photo(
    file: Annotated[UploadFile, File()],
    lat: Annotated[float | None, Form()] = None,
    lon: Annotated[float | None, Form()] = None,
    compass_deg: Annotated[float | None, Form()] = None,
) -> dict[str, Any]:
    """Own photo (CONTRACTS 5, T-71): p1 route, p4 handler; position/compass from the form, else EXIF."""
    data = await file.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(413, "photo larger than 20 MB")
    if not data.startswith(b"\xff\xd8"):
        raise HTTPException(400, "only JPEG photos are accepted")
    from gridtrust.sources.imagery.photos import handle_photo_upload

    env = os.environ.get("IMAGERY_BRONZE_DIR")
    root = Path(env) if env else store.REPO / "data" / "lake" / "bronze" / "imagery"
    try:
        res = handle_photo_upload(
            data,
            file.filename or "photo.jpg",
            lat=lat,
            lon=lon,
            compass_deg=compass_deg,
            out_dir=root / "own_photo",
        )
    except ValueError as exc:
        raise HTTPException(400, f"photo not usable: {exc}") from exc
    return {"image_id": res["image_id"], "detections_queued": res.get("detections_queued", True)}
