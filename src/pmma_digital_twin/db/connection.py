"""SQLite connection factory and schema initialization utilities."""

from __future__ import annotations

import sqlite3
from importlib.resources import files
from pathlib import Path

SCHEMA_RESOURCE = "schema.sql"


def load_schema_sql() -> str:
    """Return the SQL DDL script bundled inside the package."""
    return files("pmma_digital_twin.db").joinpath(SCHEMA_RESOURCE).read_text(encoding="utf-8")


def get_connection(db_path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys strictly enforced.

    Parameters
    ----------
    db_path:
        Filesystem path to the SQLite database file, or ``":memory:"`` for an
        in-memory database.
    """
    path_str = str(db_path)
    if path_str != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path_str)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    row = conn.execute("PRAGMA foreign_keys;").fetchone()
    if row is None or row[0] != 1:
        conn.close()
        raise RuntimeError("Failed to enable SQLite foreign key enforcement.")

    return conn


def initialize_database(conn: sqlite3.Connection) -> None:
    """Create all tables and indexes defined in ``schema.sql`` idempotently."""
    schema_sql = load_schema_sql()
    conn.executescript(schema_sql)
    conn.execute("PRAGMA foreign_keys = ON;")
