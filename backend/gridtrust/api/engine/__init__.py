"""Engine routes under /api (owner p2). T-20: POST /observations, GET /sources."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError

from gridtrust.contracts.evidence import Observation
from gridtrust.lake import UnknownSourceError, add_observations, save_bronze, source_stats

router = APIRouter(tags=["engine"])

MAX_PHOTO_BYTES = 10 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg": ".jpg", "image/png": ".png"}
# Magic numbers: the declared content type must match the bytes.
MAGIC = {"image/jpeg": b"\xff\xd8\xff", "image/png": b"\x89PNG\r\n\x1a\n"}


def _parse(items: list[dict[str, Any]]) -> list[Observation]:
    try:
        return [
            Observation(**{k: v for k, v in it.items() if k not in ("id", "ingested_at")}) for it in items
        ]
    except ValidationError as e:
        raise HTTPException(422, e.errors(include_url=False, include_context=False)) from e


def _store(obs: list[Observation]) -> dict[str, Any]:
    if not obs:
        raise HTTPException(422, "no observations")
    try:
        return add_observations(obs)
    except UnknownSourceError as e:
        raise HTTPException(422, str(e)) from e


@router.post("/observations")
async def post_observations(request: Request) -> dict[str, Any]:
    """One Observation, {"observations": [...]}, or multipart: file (jpeg/png, max 10 MB)
    + observation (JSON). Ids and ingested_at are assigned by the server."""
    ctype = request.headers.get("content-type", "")
    if ctype.startswith("multipart/form-data"):
        form = await request.form()
        upload, meta = form.get("file"), form.get("observation")
        if upload is None or meta is None or isinstance(upload, str):
            raise HTTPException(422, "multipart needs 'file' and 'observation'")
        if upload.content_type not in PHOTO_TYPES:
            raise HTTPException(415, "photo must be image/jpeg or image/png")
        data = await upload.read(MAX_PHOTO_BYTES + 1)
        if len(data) > MAX_PHOTO_BYTES:
            raise HTTPException(413, "photo larger than 10 MB")
        if not data.startswith(MAGIC[upload.content_type]):
            raise HTTPException(415, "file content does not match its image type")
        try:
            body = json.loads(meta)
        except json.JSONDecodeError as e:
            raise HTTPException(422, "observation is not valid JSON") from e
        obs = _parse([body])
        uri = save_bronze(
            obs[0].source_id,
            data,
            (upload.filename or "photo") + PHOTO_TYPES[upload.content_type],
            upload.content_type,
        )
        obs[0].raw_ref.photo = uri
        if not obs[0].raw_ref.uri:
            obs[0].raw_ref.uri = uri
        return _store(obs)
    try:
        body = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise HTTPException(422, "body is not valid JSON") from e
    if isinstance(body, dict) and "observations" in body:
        items = body["observations"]
    elif isinstance(body, dict):
        items = [body]
    else:
        raise HTTPException(422, 'expected an Observation or {"observations": [...]}')
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise HTTPException(422, "observations must be a list of objects")
    return _store(_parse(items))


@router.get("/sources")
def get_sources_route() -> dict[str, Any]:
    return {"items": source_stats()}
