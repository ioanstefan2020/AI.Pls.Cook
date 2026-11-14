"""R-011: evidence lake with bronze, silver, gold layers in PostgreSQL+PostGIS; observations stored."""

from unittest.mock import MagicMock

import psycopg
import pytest

from gridtrust import db
from gridtrust.contracts.evidence import GENESIS_HASH, Observation
from gridtrust.lake import (
    UnknownSourceError,
    add_observations,
    get_observations,
    get_sources,
    observations_near,
    save_bronze,
    seed_sources,
    set_on_ingest,
    source_stats,
)
from gridtrust.lake.registry import update_counts

pytestmark = pytest.mark.db


def obs(**kw):
    base = {
        "source_id": "work_order",
        "lineage_id": "WO-2291",
        "observed_at": "2026-10-25T10:00:00+03:00",
        "target_asset_id": "E-0451",
        "claim": "position",
        "value": {"route": "proposed"},
        "geom": {"type": "LineString", "coordinates": [[26.1021, 44.4305], [26.1030, 44.4311]]},
        "extractor_confidence": 0.86,
        "position_sigma_m": 3.0,
        "raw_ref": {"uri": "data/fixtures/mini/docs/WO-2291.txt", "page": 1, "snippet": "cablu LES mutat"},
    }
    base.update(kw)
    return Observation(**base)


def test_R011_lake_layers_exist_with_postgis(testdb):
    with db.connect() as conn:
        schemas = {r["nspname"] for r in conn.execute("select nspname from pg_namespace").fetchall()}
        assert {"bronze", "silver", "gold"} <= schemas
        assert conn.execute("select postgis_version() as v").fetchone()["v"]


def test_R011_migrate_is_idempotent_and_keeps_learned_reliability(testdb):
    with db.connect() as conn:
        update_counts("mapillary", 0.0, 0.5, conn)
    db.migrate(testdb)
    assert seed_sources() == 0
    m = get_sources()["mapillary"]
    assert (m.alpha, m.beta) == pytest.approx((6.0, 4.5))


def test_R011_observations_round_trip_with_geometry_and_ids(testdb):
    res = add_observations([obs(), obs(lineage_id=None, claim="exists", value={}, geom=None)])
    assert res == {"ids": ["OBS-1", "OBS-2"], "rescored_assets": 0}
    stored = get_observations(asset_ids=["E-0451"])
    assert [o.id for o in stored] == ["OBS-1", "OBS-2"]
    first = stored[0]
    assert first.geom["type"] == "LineString" and first.geom["coordinates"][0] == pytest.approx(
        [26.1021, 44.4305]
    )
    assert first.position_sigma_m == 3.0 and first.status == "active" and first.ingested_at
    assert first.raw_ref.snippet == "cablu LES mutat"
    assert stored[1].lineage_id == "OBS-2"  # no lineage given: its own lineage


def test_R011_unknown_source_is_refused_atomically(testdb):
    with pytest.raises(UnknownSourceError):
        add_observations([obs(), obs(source_id="drone")])
    assert get_observations() == []


def test_R011_spatial_query_in_metres(testdb):
    add_observations([obs(geom={"type": "Point", "coordinates": [26.1021, 44.4305]})])
    assert len(observations_near(26.1021, 44.4305, 1.0)) == 1
    # about 80 m east
    assert observations_near(26.1031, 44.4305, 50.0) == []
    assert len(observations_near(26.1031, 44.4305, 100.0)) == 1


def test_R011_ingest_hook_reports_rescored_assets(testdb):
    set_on_ingest(lambda ids: 7)
    try:
        assert add_observations([obs()])["rescored_assets"] == 7
    finally:
        set_on_ingest(None)


def test_R011_bronze_keeps_files_as_received(testdb, tmp_path, monkeypatch):
    from gridtrust.lake import store

    monkeypatch.setattr(store, "BRONZE", tmp_path / "data" / "lake" / "bronze")
    monkeypatch.setattr(store, "REPO", tmp_path)
    uri = save_bronze("work_order", b"ordin de lucru", "WO 2291.txt", "text/plain")
    assert uri.startswith("data/lake/bronze/work_order/") and uri.endswith("-WO_2291.txt")
    assert (tmp_path / uri).read_bytes() == b"ordin de lucru"
    assert save_bronze("work_order", b"ordin de lucru", "WO 2291.txt") == uri  # idempotent


def test_R011_source_stats_for_api(testdb):
    add_observations([obs(), obs()])
    rows = {r["id"]: r for r in source_stats()}
    wo = rows["work_order"]
    assert wo["mean"] == 0.75 and wo["n_obs"] == 2 and wo["n_decisions"] == 0
    assert wo["ci90"][0] < 0.75 < wo["ci90"][1]
    assert rows["citizen"]["synthetic"] is True and rows["osm"]["synthetic"] is False


def test_R017_decision_log_is_append_only_in_the_database(testdb):
    with db.connect() as conn:
        conn.execute(
            """insert into gold.decisions (id, discrepancy_id, actor, role, outcome, method, ts, ts_text,
                   prev_hash, hash)
               values ('DEC-1','D-1','ana','reviewer','approve','desk', now(), 'x', %s, 'h1')""",
            (GENESIS_HASH,),
        )
    with pytest.raises(psycopg.errors.RaiseException), db.connect() as conn:
        conn.execute("update gold.decisions set outcome = 'reject'")
    with pytest.raises(psycopg.errors.RaiseException), db.connect() as conn:
        conn.execute("delete from gold.decisions")


def test_R011_reset_refuses_the_server_database():
    with pytest.raises(ValueError):
        db.reset("gridtrust")
    with pytest.raises(ValueError):
        db.database_url("x; drop")


@pytest.mark.parametrize("name", ["", None, "production", "gridtrust_test_server"])
def test_R011_reset_rejects_unsafe_targets_before_connect(name, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/gridtrust_test_server")

    def forbidden_connect(*args, **kwargs):
        pytest.fail("unsafe reset attempted a connection")

    monkeypatch.setattr(db, "connect", forbidden_connect)
    with pytest.raises(ValueError):
        db.reset(name)


def test_R011_generated_ids_avoid_existing_and_later_explicit_ids(testdb):
    add_observations([obs(id="OBS-1")])
    result = add_observations([obs(), obs(id="OBS-2")])
    assert result["ids"] == ["OBS-3", "OBS-2"]
    assert {o.id for o in get_observations()} == {"OBS-1", "OBS-2", "OBS-3"}


@pytest.mark.parametrize("source", ["../../../config", "unknown_source"])
def test_R011_bronze_rejects_unknown_source_before_writing(testdb, tmp_path, monkeypatch, source):
    from gridtrust.lake import store

    monkeypatch.setattr(store, "REPO", tmp_path)
    monkeypatch.setattr(store, "BRONZE", tmp_path / "data" / "lake" / "bronze")
    with pytest.raises(UnknownSourceError):
        save_bronze(source, b"must not be written", "upload.txt")
    assert list(tmp_path.rglob("*")) == []


def test_R011_bronze_rejects_resolved_path_escape(testdb, tmp_path, monkeypatch):
    from gridtrust.lake import store

    bronze = tmp_path / "bronze"
    bronze.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (bronze / "work_order").symlink_to(outside, target_is_directory=True)
    monkeypatch.setattr(store, "BRONZE", bronze)
    monkeypatch.setattr(store, "REPO", tmp_path)
    with pytest.raises(ValueError, match="bronze"):
        save_bronze("work_order", b"must not escape", "upload.txt")
    assert list(outside.iterdir()) == []


def test_R017_decision_log_refuses_truncate(testdb):
    with pytest.raises(psycopg.errors.RaiseException, match="append-only"), db.connect() as conn:
        conn.execute("truncate gold.decisions")


def test_R011_reset_rejects_database_query_override(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/gridtrust?dbname=gridtrust")

    def forbidden_connect(*args, **kwargs):
        pytest.fail("reset attempted to connect to query-overridden server")

    monkeypatch.setattr(db, "connect", forbidden_connect)
    with pytest.raises(ValueError):
        db.reset("gridtrust_test_fix")


@pytest.mark.parametrize("registered", [False, True])
def test_R011_bronze_checks_source_and_containment_before_io(tmp_path, monkeypatch, registered):
    from gridtrust.lake import store

    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.return_value.fetchone.return_value = {"id": "../escape"} if registered else None
    monkeypatch.setattr(store, "connect", lambda database: connection)
    monkeypatch.setattr(store, "REPO", tmp_path)
    monkeypatch.setattr(store, "BRONZE", tmp_path / "bronze")
    expected = ValueError if registered else UnknownSourceError
    with pytest.raises(expected):
        save_bronze("../escape", b"untrusted upload", "upload.txt")
    assert list(tmp_path.rglob("*")) == []
