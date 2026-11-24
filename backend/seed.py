"""Create tables, upsert the menu from data/menu.json and staff from data/staff.json.

Usage: python seed.py
Safe to rerun: items upsert on id, variants on (menu_item_id, temperature, size),
staff on username. Re-seeding never changes a variant's `available` flag and never
deletes items or variants that are missing from the JSON (orders may reference them).
data/staff.json holds a TEST account for local testing only.
"""
import json
from pathlib import Path

from app.core.db import connect, get_db_path, init_db
from app.core.security import hash_password

DATA_DIR = Path(__file__).resolve().parent / "data"
MENU_PATH = DATA_DIR / "menu.json"
STAFF_PATH = DATA_DIR / "staff.json"


def seed() -> None:
    items = json.loads(MENU_PATH.read_text(encoding="utf-8"))["items"]
    staff = json.loads(STAFF_PATH.read_text(encoding="utf-8"))["staff"]
    variant_count = 0
    conn = connect()
    try:
        init_db(conn)
        for item in items:
            conn.execute(
                """
                INSERT INTO menu_items (id, name, name_th, category)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    name_th = excluded.name_th,
                    category = excluded.category
                """,
                (item["id"], item["name"], item["name_th"], item["category"]),
            )
            for variant in item["variants"]:
                conn.execute(
                    """
                    INSERT INTO menu_variants (menu_item_id, temperature, size, price_baht)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(menu_item_id, temperature, size) DO UPDATE SET
                        price_baht = excluded.price_baht
                    """,
                    (item["id"], variant["temperature"], variant["size"], variant["price_baht"]),
                )
                variant_count += 1
        for account in staff:
            conn.execute(
                """
                INSERT INTO staff_users (username, password_hash) VALUES (?, ?)
                ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash
                """,
                (account["username"], hash_password(account["password"])),
            )
        conn.commit()
    finally:
        conn.close()
    usernames = ", ".join(a["username"] for a in staff)
    print(
        f"Seeded {len(items)} menu items, {variant_count} variants and "
        f"test staff user(s) '{usernames}' into {get_db_path()}"
    )


if __name__ == "__main__":
    seed()
