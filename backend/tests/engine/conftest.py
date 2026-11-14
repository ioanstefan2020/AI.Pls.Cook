"""Database fixtures for p2's tests: a fresh `gridtrust_test` database per test (needs `make db`)."""

import os

import pytest

from gridtrust import db


def _reachable() -> bool:
    try:
        with db.connect("postgres") as conn:
            conn.execute("select 1")
        return True
    except Exception:
        return False


@pytest.fixture
def testdb(monkeypatch):
    if not _reachable():
        pytest.skip("PostgreSQL not reachable at DATABASE_URL: run `make db` first")
    name = os.environ.get("TEST_DB", "gridtrust_test")  # parallel agents: one test database each
    db.migrate(name)
    db.reset(name)
    # Every helper called without database= goes to the test database.
    monkeypatch.setenv("DATABASE_URL", db.database_url(name))
    return name
