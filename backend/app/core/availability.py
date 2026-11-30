"""Sold-out check (PLAN step 18): is every drink in an order still available?

Used by the customer order router before an order is stored (POST /orders) and before a payment
is recorded (POST /orders/{token}/pay). A sold-out drink is a conflict with the shop's current
state, not bad input, so callers answer SOLD_OUT_STATUS (409), not 400.
"""
import sqlite3

SOLD_OUT_STATUS = 409


def sold_out_detail(conn: sqlite3.Connection, variant_ids: list[int]) -> str | None:
    """'items[i]: <drink name> is sold out' for the first sold-out item, or None if all are
    available. variant_ids are in item order; unknown ids must already have been refused."""
    for index, variant_id in enumerate(variant_ids):
        row = conn.execute(
            "SELECT v.available, i.name FROM menu_variants v "
            "JOIN menu_items i ON i.id = v.menu_item_id WHERE v.id = ?",
            (variant_id,),
        ).fetchone()
        if row is not None and not row["available"]:
            return f"items[{index}]: {row['name']} is sold out"
    return None
