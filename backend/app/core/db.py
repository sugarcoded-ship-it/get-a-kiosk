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


# Columns added to `orders` after the first release (PLAN step 22). `CREATE TABLE IF NOT EXISTS`
# skips a table that already exists, so an older database gets them with ALTER TABLE instead.
# Same definitions as in schema.sql, in the same order.
ADDED_ORDER_COLUMNS = (
    ("cancel_reason",
     "TEXT CHECK (cancel_reason IS NULL OR "
     "(cancel_reason IN ('SOLD_OUT', 'SHOP_CLOSING', 'OTHER') AND status = 'CANCELLED'))"),
    ("refund_status",
     "TEXT NOT NULL DEFAULT 'NONE' "
     "CHECK (refund_status IN ('NONE', 'PENDING', 'REFUNDED') "
     "AND (refund_status = 'NONE' OR status = 'CANCELLED'))"),
    ("refunded_at", "TEXT CHECK ((refunded_at IS NULL) = (refund_status <> 'REFUNDED'))"),
)


def init_db(conn: sqlite3.Connection) -> None:
    """Create missing tables, then add missing order columns. Safe to run again: it never
    deletes or rewrites existing rows."""
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    _add_missing_order_columns(conn)
    conn.commit()


def _add_missing_order_columns(conn: sqlite3.Connection) -> None:
    existing = {row[1] for row in conn.execute("PRAGMA table_info(orders)")}
    missing = [(name, ddl) for name, ddl in ADDED_ORDER_COLUMNS if name not in existing]
    if not missing:
        return
    # One transaction: if any step fails, the database stays as it was.
    conn.execute("BEGIN")
    try:
        for name, ddl in missing:
            conn.execute(f"ALTER TABLE orders ADD COLUMN {name} {ddl}")
            if name == "refund_status":
                # Orders cancelled before step 22 were all paid ("Can't make" only works from PAID
                # or PREPARING) and nothing recorded a refund, so the money is still owed.
                conn.execute(
                    "UPDATE orders SET refund_status = 'PENDING' WHERE status = 'CANCELLED'"
                )
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
