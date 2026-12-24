"""SQLite connection, schema initialization and transaction helpers."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = 1


def _coerce_path(db_path: str | Path) -> str | Path:
    """Return a SQLite path string while preserving the in-memory sentinel."""
    if isinstance(db_path, str) and db_path == ":memory:":
        return db_path
    return Path(db_path)


def get_schema_sql() -> str:
    """Read the canonical SQLite schema from disk."""
    return SCHEMA_PATH.read_text(encoding="utf-8")


def connect(db_path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys and row access enabled.

    Autocommit mode is used so write operations can be grouped explicitly with
    :func:`transaction`. Every connection enables foreign-key enforcement and a
    busy timeout suitable for local concurrent operations.
    """
    target = _coerce_path(db_path)
    connection = sqlite3.connect(str(target), isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def init_db(db_path: str | Path) -> Path:
    """Create the database file (if needed) and apply the idempotent schema."""
    target = _coerce_path(db_path)
    if target != ":memory:":
        path = Path(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = connect(path)
        try:
            connection.executescript(get_schema_sql())
        finally:
            connection.close()
        return path

    connection = connect(target)
    try:
        connection.executescript(get_schema_sql())
    finally:
        connection.close()
    return Path(":memory:")


@contextmanager
def transaction(connection: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Run a write transaction with commit on success and rollback on failure."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield connection
    except BaseException:
        connection.rollback()
        raise
    else:
        connection.commit()


def get_schema_version(connection: sqlite3.Connection) -> int:
    """Return the highest applied schema version, or 0 when none is recorded."""
    row = connection.execute("SELECT MAX(version) FROM schema_version").fetchone()
    if row is None or row[0] is None:
        return 0
    return int(row[0])


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def format_utc_timestamp(value: datetime) -> str:
    """Format an aware UTC datetime as ISO-8601 text for SQLite storage."""
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("timestamp must be timezone-aware UTC")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


__all__ = [
    "SCHEMA_PATH",
    "SCHEMA_VERSION",
    "connect",
    "format_utc_timestamp",
    "get_schema_sql",
    "get_schema_version",
    "init_db",
    "transaction",
    "utc_now",
]
