"""Engine routes under /api (owner p2): observations, sources, discrepancies and decisions."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError

from gridtrust.contracts.evidence import Discrepancy, Method, Observation, Outcome, Role
from gridtrust.db import connect
from gridtrust.engine.review import AlreadyDecidedError, batch_decide, decide
from gridtrust.engine.service import get_state
from gridtrust.lake import UnknownSourceError, add_observations, save_bronze, source_stats

router = APIRouter(tags=["engine"])

MAX_PHOTO_BYTES = 10 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg": ".jpg", "image/png": ".png"}
# Magic numbers: the declared content type must match the bytes.
MAGIC = {"image/jpeg": b"\xff\xd8\xff", "image/png": b"\x89PNG\r\n\x1a\n"}


def _parse(items: list[dict[str, Any]]) -> list[Observation]:
    try:
        return [
            Observation(**{k: v for k, v in it.items() if k not in ("id", "ingested_at", "status")})
            for it in items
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
        if upload is None or not isinstance(meta, str) or isinstance(upload, str):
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
        if not isinstance(body, dict):
            raise HTTPException(422, "observation must be a JSON object")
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


class DecisionBody(BaseModel):
    outcome: Outcome
    method: Method = "desk"
    actor: str = Field(min_length=1)
    role: Role
    note: str = ""


class BatchDecisionBody(DecisionBody):
    ids: list[str] = Field(min_length=1)


def _discrepancy_title(d: Discrepancy, asset_kind: str, diff: dict[str, Any]) -> str:
    label = asset_kind.replace("_", " ")
    target = d.asset_id or ""
    if d.kind == "moved":
        off = diff.get("max_offset_m")
        return f"{label} {target} moved ({off} m)" if off is not None else f"{label} {target} moved"
    if d.kind == "missing_in_gis":
        add_item = diff.get("add")
        if add_item in ("consumer", "client"):
            return "Consumator nou necartat în GIS (smart_meter)"
        return f"Missing {label} in GIS"
    if d.kind == "ghost_in_gis":
        return f"{label} {target} absent on site"
    if d.kind == "attribute_mismatch":
        attr = diff.get("attribute") or "attribute"
        if attr == "smart_meter_load":
            return f"Stâlp {target}: consumator nou semnalat de contor inteligent"
        return f"{label} {target} {attr} mismatch"
    if d.kind == "connectivity_mismatch":
        return f"{label} {target} connectivity mismatch"
    if d.kind == "stale":
        return f"{label} {target} stale GIS record"
    return f"{d.kind} {target}".strip()


@router.get("/discrepancies")
def get_discrepancies_route(
    zone: str | None = None,
    status: str | None = None,
    lane: str | None = None,
    kind: str | None = None,
) -> dict[str, Any]:
    state = get_state()
    where, args = [], []
    if zone:
        where.append("zone_id = %s")
        args.append(zone)
    if status:
        where.append("status = %s")
        args.append(status)
    if lane:
        where.append("lane = %s")
        args.append(lane)
    if kind:
        where.append("kind = %s")
        args.append(kind)
    else:
        where.append("kind != 'stale'")

    sql = (
        "select id, kind, asset_id, zone_id, proposed_change, supporting, contradicting, "
        "confidence, lane, status, impact_clients from gold.discrepancies"
        + (" where " + " and ".join(where) if where else "")
        + " order by confidence desc, id asc"
    )
    with connect() as conn:
        rows = conn.execute(sql, args).fetchall()

    obs_source = {o.id: o.source_id for o in state.observations if o.id}
    items: list[dict[str, Any]] = []
    for r in rows:
        d = Discrepancy(**r)
        asset = state.network.get(d.asset_id) if d.asset_id else None
        diff = (d.proposed_change or {}).get("properties", {}).get("diff", {})
        asset_kind = asset.kind if asset is not None else (diff.get("add") or "asset")
        source_id = next((obs_source[oid] for oid in d.supporting if oid in obs_source), None)
        item = d.model_dump()
        item["asset_kind"] = asset_kind
        item["title"] = _discrepancy_title(d, asset_kind, diff)
        if source_id:
            item["source_id"] = source_id
        items.append(item)
    items.sort(
        key=lambda it: (
            1 if it.get("asset_kind") == "street_light" else 0,
            -it.get("confidence", 0.0),
            it.get("id", ""),
        )
    )
    return {"items": items, "total": len(items)}


@router.post("/discrepancies/batch-decision")
def post_batch_decision_route(body: BatchDecisionBody) -> dict[str, Any]:
    try:
        return batch_decide(body.ids, body.outcome, body.method, body.actor, body.role, body.note)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e
    except KeyError as e:
        raise HTTPException(404, f"unknown discrepancy {e.args[0]}") from e
    except AlreadyDecidedError as e:
        raise HTTPException(409, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@router.post("/discrepancies/{discrepancy_id}/decision")
def post_decision_route(discrepancy_id: str, body: DecisionBody) -> dict[str, Any]:
    try:
        return decide(discrepancy_id, body.outcome, body.method, body.actor, body.role, body.note)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e
    except KeyError as e:
        raise HTTPException(404, f"unknown discrepancy {discrepancy_id}") from e
    except AlreadyDecidedError as e:
        raise HTTPException(409, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


# T-25 (/kpis, /changes) and T-15 (/export/changeset) live in their own modules.
from gridtrust.api.engine import export as _export  # noqa: E402
from gridtrust.api.engine import kpis_routes as _kpis_routes  # noqa: E402

router.include_router(_kpis_routes.router)
router.include_router(_export.router)
