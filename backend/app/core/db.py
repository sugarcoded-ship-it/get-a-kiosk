"""SQLite helpers (built-in sqlite3, no ORM)."""
import os
import sqlite3
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema.sql"
DEFAULT_DB_PATH = BACKEND_DIR / "geta.db"


def get_db_path() -> str:
    """Return the DB path. Reads GETA_DB on every call so tests can override it."""
    return os.environ.get("GETA_DB", str(DEFAULT_DB_PATH))


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()
