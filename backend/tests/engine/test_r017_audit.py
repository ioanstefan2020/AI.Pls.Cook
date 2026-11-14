"""R-017: Append-only hash-chained decision log and tamper detection."""

from __future__ import annotations

from datetime import UTC, datetime

import psycopg
import pytest

from gridtrust.contracts.evidence import GENESIS_HASH, Observation, RawRef
from gridtrust.db import connect
from gridtrust.engine import service
from gridtrust.engine.review import decide, verify_chain
from gridtrust.lake import add_observations

pytestmark = pytest.mark.db

NOW = datetime(2026, 11, 14, 18, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _clean_state(testdb):
    service.reset_state()
    yield
    service.reset_state()


def _seed_two_discrepancies() -> list[str]:
    add_observations(
        [
            Observation(
                source_id="mapillary",
                lineage_id="MAP-1",
                observed_at="2026-11-01T10:00:00+02:00",
                geom={"type": "Point", "coordinates": [26.090, 44.420]},
                claim="exists",
                value={"kind": "pole"},
                raw_ref=RawRef(uri="mapillary://1", snippet="pole 1"),
            ),
            Observation(
                source_id="mapillary",
                lineage_id="MAP-2",
                observed_at="2026-11-02T10:00:00+02:00",
                geom={"type": "Point", "coordinates": [26.095, 44.425]},
                claim="exists",
                value={"kind": "pole"},
                raw_ref=RawRef(uri="mapillary://2", snippet="pole 2"),
            ),
        ]
    )
    service.rebuild(now=NOW)
    return [d.id for d in service.get_state().discrepancies if d.kind == "missing_in_gis"]


def test_R017_empty_and_valid_hash_chain():
    assert verify_chain() == (True, None)
    d1, d2 = _seed_two_discrepancies()
    r1 = decide(d1, "approve", "desk", "ana", "reviewer", "first", now=NOW)["decision"]
    r2 = decide(d2, "reject", "desk", "ana", "reviewer", "second", now=NOW)["decision"]

    assert r1["prev_hash"] == GENESIS_HASH
    assert r2["prev_hash"] == r1["hash"]
    assert verify_chain() == (True, None)


def test_R017_append_only_trigger_forbids_update_and_delete():
    d1, _ = _seed_two_discrepancies()
    decide(d1, "approve", "desk", "ana", "reviewer", "immutable", now=NOW)

    with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
        with connect() as conn:
            conn.execute("update gold.decisions set note = 'hacked' where id = 'DEC-0001'")

    with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
        with connect() as conn:
            conn.execute("delete from gold.decisions where id = 'DEC-0001'")


def test_R017_tamper_detection_returns_first_bad_id():
    d1, d2 = _seed_two_discrepancies()
    decide(d1, "approve", "desk", "ana", "reviewer", "first", now=NOW)
    decide(d2, "reject", "desk", "ana", "reviewer", "second", now=NOW)

    with connect() as conn:
        conn.execute("alter table gold.decisions disable trigger decisions_append_only")
        conn.execute("update gold.decisions set note = 'tampered' where id = 'DEC-0001'")
        conn.execute("alter table gold.decisions enable trigger decisions_append_only")

    assert verify_chain() == (False, "DEC-0001")


def test_R017_tamper_second_row_returns_second_id():
    d1, d2 = _seed_two_discrepancies()
    decide(d1, "approve", "desk", "ana", "reviewer", "first", now=NOW)
    decide(d2, "reject", "desk", "ana", "reviewer", "second", now=NOW)

    with connect() as conn:
        conn.execute("alter table gold.decisions disable trigger decisions_append_only")
        conn.execute("update gold.decisions set actor = 'mallory' where id = 'DEC-0002'")
        conn.execute("alter table gold.decisions enable trigger decisions_append_only")

    assert verify_chain() == (False, "DEC-0002")
