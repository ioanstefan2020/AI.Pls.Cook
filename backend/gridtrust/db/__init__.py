"""Database access for every agent (D-36, owner p2). PostgreSQL 16 + PostGIS, psycopg 3, no ORM.

    from gridtrust.db import connect, migrate
    migrate()                      # idempotent: database, PostGIS, schemas, tables
    with connect() as conn:        # commits on clean exit, rolls back on error
        conn.execute("select 1")

DATABASE_URL picks the server (Makefile / .env). `database=` swaps only the database name:
"gridtrust" (server, demo), "gridtrust_eval" (make eval), "gridtrust_test" (pytest).
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row

DEFAULT_URL = "postgresql://gridtrust:gridtrust@127.0.0.1:54001/gridtrust"
SCHEMA_SQL = Path(__file__).with_name("schema.sql")
_DB_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def database_url(database: str | None = None) -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        try:
            from dotenv import load_dotenv

            load_dotenv()
            url = os.environ.get("DATABASE_URL")
        except Exception:
            pass
    if not url:
        db_port = os.environ.get("DB_PORT", "54001")
        url = f"postgresql://gridtrust:gridtrust@127.0.0.1:{db_port}/gridtrust"
    if not database:
        return url
    if not _DB_NAME.match(database):
        raise ValueError(f"invalid database name: {database!r}")
    parts = urlsplit(url)
    return urlunsplit(parts._replace(path="/" + database))


def connect(database: str | None = None, **kwargs) -> psycopg.Connection:
    """A new connection with dict rows. Use as a context manager."""
    kwargs.setdefault("row_factory", dict_row)
    kwargs.setdefault("connect_timeout", 5)
    return psycopg.connect(database_url(database), **kwargs)


def _admin_connection(wait_s: float = 60) -> psycopg.Connection:
    """The postgis image restarts once after its first init, while already reporting healthy: retry."""
    deadline = time.monotonic() + wait_s
    while True:
        try:
            return psycopg.connect(database_url("postgres"), autocommit=True, connect_timeout=5)
        except psycopg.OperationalError:
            if time.monotonic() > deadline:
                raise
            time.sleep(1)


def _ensure_database(database: str) -> None:
    with _admin_connection() as conn:
        if not conn.execute("select 1 from pg_database where datname = %s", (database,)).fetchone():
            conn.execute(sql.SQL("create database {}").format(sql.Identifier(database)))


def migrate(database: str | None = None) -> None:
    """Create the database if missing, then apply schema.sql (every statement is idempotent)."""
    name = database or urlsplit(database_url()).path.lstrip("/") or "gridtrust"
    _ensure_database(name)
    with connect(name) as conn:
        conn.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
    from gridtrust.lake.registry import seed_sources  # registry rows from config/sources.yaml

    seed_sources(database=name)


def _drop_and_migrate(database: str | None = None) -> None:
    name = database or conninfo_to_dict(database_url()).get("dbname") or "gridtrust"
    _ensure_database(name)
    with connect(database) as conn:
        conn.execute(
            "drop schema if exists gold cascade; drop schema if exists silver cascade; "
            "drop schema if exists bronze cascade"
        )
    migrate(database)


def reset(database: str) -> None:
    """Drop GridTrust data only in an explicitly named test/evaluation database."""
    server = conninfo_to_dict(database_url()).get("dbname", "gridtrust")
    if (
        not database
        or not re.fullmatch(r"gridtrust_(?:test|eval)(?:_[a-z0-9_]+)?", database)
        or database == server
        or conninfo_to_dict(database_url(database)).get("dbname") != database
    ):
        raise ValueError("refusing to reset a server or non-test/evaluation database")
    _drop_and_migrate(database)


def reset_demo() -> None:
    """Drop schemas bronze/silver/gold of the server database (DATABASE_URL) and migrate again.

    Only ``make demo-data`` should call this.
    """
    _drop_and_migrate(None)
