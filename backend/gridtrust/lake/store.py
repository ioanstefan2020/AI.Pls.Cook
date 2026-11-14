"""Observation store (silver) and bronze file index. Every write of evidence goes through here."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from psycopg.types.json import Jsonb

from gridtrust.contracts.evidence import Observation
from gridtrust.db import connect

REPO = Path(__file__).resolve().parents[3]
BRONZE = REPO / "data" / "lake" / "bronze"

# Called after observations are stored, with their ids; returns the number of re-scored assets.
# The engine (T-22) registers itself here; until then nothing is re-scored.
_on_ingest: Callable[[list[str]], int] | None = None


def set_on_ingest(hook: Callable[[list[str]], int] | None) -> None:
    global _on_ingest
    _on_ingest = hook


class UnknownSourceError(ValueError):
    pass


def _row(o: Observation, obs_id: str) -> tuple:
    return (
        obs_id,
        o.source_id,
        o.lineage_id or obs_id,
        o.observed_at,
        o.target_asset_id,
        json.dumps(o.geom) if o.geom else None,
        o.claim,
        Jsonb(o.value),
        o.extractor_confidence,
        o.position_sigma_m,
        o.status,
        Jsonb(o.raw_ref.model_dump()),
    )


def add_observations(observations: Iterable[Observation], database: str | None = None) -> dict[str, Any]:
    """Store observations in one transaction. Ids are assigned here (OBS-<n>) unless given.
    Returns {"ids": [...], "rescored_assets": n} as POST /api/observations does."""
    obs = list(observations)
    ids: list[str] = []
    supplied_ids = {o.id for o in obs if o.id}
    with connect(database) as conn:
        known = {r["id"] for r in conn.execute("select id from silver.sources").fetchall()}
        unknown = sorted({o.source_id for o in obs} - known)
        if unknown:
            raise UnknownSourceError(f"unknown source_id {unknown}: add it to config/sources.yaml")
        with conn.cursor() as cur:
            for o in obs:
                while True:
                    if o.id:
                        obs_id = o.id
                    else:
                        n = cur.execute("select nextval('silver.observation_seq') as n").fetchone()["n"]
                        obs_id = f"OBS-{n}"
                        if obs_id in supplied_ids:
                            continue
                    # Retry generated IDs atomically; caller-supplied duplicates remain errors.
                    conflict = "" if o.id else " on conflict (id) do nothing"
                    inserted = cur.execute(
                        """insert into silver.observations (id, source_id, lineage_id, observed_at,
                               target_asset_id, geom, claim, value, extractor_confidence, position_sigma_m,
                               status, raw_ref)
                           values (%s,%s,%s,%s,%s, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326),
                                   %s,%s,%s,%s,%s,%s)"""
                        + conflict
                        + " returning id",
                        _row(o, obs_id),
                    ).fetchone()
                    if inserted:
                        break
                ids.append(obs_id)
            cur.execute(
                "insert into gold.events (type, text) values ('observation', %s)",
                (f"{len(ids)} observation(s) ingested from {', '.join(sorted({o.source_id for o in obs}))}",),
            )
    rescored = _on_ingest(ids) if (_on_ingest and ids) else 0
    return {"ids": ids, "rescored_assets": rescored}


_COLS = """id, source_id, lineage_id, observed_at, ingested_at, target_asset_id,
           ST_AsGeoJSON(geom)::jsonb as geom, claim, value, extractor_confidence, position_sigma_m,
           status, raw_ref"""


def _to_obs(r: dict[str, Any]) -> Observation:
    r = dict(r)
    r["observed_at"] = r["observed_at"].isoformat()
    r["ingested_at"] = r["ingested_at"].isoformat()
    return Observation(**r)


def get_observations(
    asset_ids: list[str] | None = None,
    source_id: str | None = None,
    status: list[str] | None = None,
    database: str | None = None,
) -> list[Observation]:
    where, args = [], []
    if asset_ids is not None:
        where.append("target_asset_id = any(%s)")
        args.append(asset_ids)
    if source_id:
        where.append("source_id = %s")
        args.append(source_id)
    if status:
        where.append("status = any(%s)")
        args.append(status)
    q = f"select {_COLS} from silver.observations" + (" where " + " and ".join(where) if where else "")
    with connect(database) as conn:
        rows = conn.execute(q + " order by observed_at, id", args).fetchall()
    return [_to_obs(r) for r in rows]


def observations_near(
    lon: float, lat: float, radius_m: float, database: str | None = None
) -> list[Observation]:
    """Observations with geometry within radius_m (metres, EPSG:3844) of a point."""
    with connect(database) as conn:
        rows = conn.execute(
            f"""select {_COLS} from silver.observations
                where geom is not null and ST_DWithin(ST_Transform(geom, 3844),
                      ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 3844), %s)
                order by observed_at, id""",
            (lon, lat, radius_m),
        ).fetchall()
    return [_to_obs(r) for r in rows]


def set_status(obs_ids: list[str], status: str, conn) -> None:
    """Inside the caller's transaction (decisions, T-23)."""
    conn.execute("update silver.observations set status = %s where id = any(%s)", (status, obs_ids))


def save_bronze(
    source_id: str,
    data: bytes | Path,
    name: str,
    content_type: str | None = None,
    database: str | None = None,
) -> str:
    """Keep a received file as is under data/lake/bronze/<source>/<sha12>-<name>.
    Returns its repo-relative uri.     Same content twice = same file and row (idempotent)."""
    with connect(database) as conn:
        if not conn.execute("select id from silver.sources where id = %s", (source_id,)).fetchone():
            raise UnknownSourceError(f"unknown source_id {source_id!r}: add it to config/sources.yaml")
    raw = data.read_bytes() if isinstance(data, Path) else data
    digest = hashlib.sha256(raw).hexdigest()
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in Path(name).name)[:80] or "file"
    dest = (BRONZE / source_id / f"{digest[:12]}-{safe}").resolve()
    if not dest.is_relative_to(BRONZE.resolve()):
        raise ValueError("file path escapes bronze directory")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        if isinstance(data, Path):
            shutil.copyfile(data, dest)
        else:
            dest.write_bytes(raw)
    uri = dest.relative_to(REPO).as_posix()
    with connect(database) as conn:
        conn.execute(
            """insert into bronze.files (source_id, uri, sha256, bytes, content_type) values (%s,%s,%s,%s,%s)
               on conflict (uri) do nothing""",
            (source_id, uri, digest, len(raw), content_type),
        )
    return uri
