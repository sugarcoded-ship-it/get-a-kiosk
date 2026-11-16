"""Create tables, upsert the menu from data/menu.json, and create a TEST staff account.

Usage: python seed.py
The staff password comes from GETA_STAFF_PASSWORD (default "barista-test-123").
This account is for local testing only.
"""
import json
import os
from pathlib import Path

from app.db import connect, get_db_path, init_db
from app.security import hash_password

MENU_PATH = Path(__file__).resolve().parent / "data" / "menu.json"
STAFF_USERNAME = "barista"
DEFAULT_STAFF_PASSWORD = "barista-test-123"


def seed() -> None:
    items = json.loads(MENU_PATH.read_text(encoding="utf-8"))
    password = os.environ.get("GETA_STAFF_PASSWORD", DEFAULT_STAFF_PASSWORD)
    conn = connect()
    try:
        init_db(conn)
        for item in items:
            conn.execute(
                """
                INSERT INTO menu_items (id, name, price_baht, available)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    price_baht = excluded.price_baht,
                    available = excluded.available
                """,
                (item["id"], item["name"], item["price_baht"], int(item.get("available", 1))),
            )
        conn.execute(
            """
            INSERT INTO staff_users (username, password_hash) VALUES (?, ?)
            ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash
            """,
            (STAFF_USERNAME, hash_password(password)),
        )
        conn.commit()
    finally:
        conn.close()
    print(f"Seeded {len(items)} menu items and test staff user '{STAFF_USERNAME}' into {get_db_path()}")


if __name__ == "__main__":
    seed()
