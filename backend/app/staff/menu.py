"""Staff sold-out switch (PLAN step 18): GET /staff/menu, PATCH /staff/menu/{drink_id}. Staff only.

The switch works per drink: it sets menu_variants.available on every variant of the drink in one
transaction, because the real reason a drink runs out (a missing ingredient) stops every size and
temperature at once. Orders already paid are never changed here; the customer order router
refuses new orders and payments for a sold-out drink (see core/availability.py).

Invalid input -> 400 with {"detail": "<where>: <reason>"}, the same as the customer order router
(ValidationRoute in customer/validation.py).
"""
from fastapi import APIRouter, Depends, HTTPException

from app.core.db import connect
from app.core.shop_time import today_in_bangkok
from app.customer.validation import AvailabilityIn, ValidationRoute
from app.staff.auth import require_staff

router = APIRouter(prefix="/staff", tags=["staff"], route_class=ValidationRoute)


@router.get("/menu")
def staff_menu(username: str = Depends(require_staff)):
    """Every drink, ordered by category then name, with its availability and every variant
    (available or not). A drink is available when at least one of its variants is."""
    conn = connect()
    try:
        rows = conn.execute(
            """
            SELECT i.id AS item_id, i.name, i.category,
                   v.id AS variant_id, v.temperature, v.size, v.price_baht, v.available
            FROM menu_items i
            JOIN menu_variants v ON v.menu_item_id = i.id
            ORDER BY i.category, i.name, i.id, v.id
            """
        ).fetchall()
    finally:
        conn.close()

    drinks: dict[str, dict] = {}
    for row in rows:
        drink = drinks.setdefault(
            row["item_id"],
            {
                "id": row["item_id"],
                "name": row["name"],
                "category": row["category"],
                "available": False,
                "variants": [],
            },
        )
        available = bool(row["available"])
        drink["available"] = drink["available"] or available
        drink["variants"].append(
            {
                "id": row["variant_id"],
                "temperature": row["temperature"],
                "size": row["size"],
                "price_baht": row["price_baht"],
                "available": available,
            }
        )
    return {"drinks": list(drinks.values())}


@router.patch("/menu/{drink_id}")
def set_drink_available(
    drink_id: str, body: AvailabilityIn, username: str = Depends(require_staff)
):
    """Switch every variant of one drink on or off. Setting the same value again is fine.

    paid_orders_affected: PAID or PREPARING orders of today's business day (queue_date, Bangkok)
    that contain this drink, so the staff page can warn about drinks already paid for. Those
    orders are not changed.
    """
    conn = connect()
    try:
        drink = conn.execute(
            "SELECT id, name FROM menu_items WHERE id = ?", (drink_id,)
        ).fetchone()
        if drink is None:
            raise HTTPException(status_code=404, detail="Drink not found")
        try:
            conn.execute(
                "UPDATE menu_variants SET available = ? WHERE menu_item_id = ?",
                (1 if body.available else 0, drink_id),
            )
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        affected = conn.execute(
            """
            SELECT COUNT(DISTINCT o.id)
            FROM orders o
            JOIN order_items oi ON oi.order_id = o.id
            JOIN menu_variants v ON v.id = oi.variant_id
            WHERE v.menu_item_id = ? AND o.status IN ('PAID', 'PREPARING') AND o.queue_date = ?
            """,
            (drink_id, today_in_bangkok().isoformat()),
        ).fetchone()[0]
    finally:
        conn.close()

    return {
        "id": drink["id"],
        "name": drink["name"],
        "available": body.available,
        "paid_orders_affected": affected,
    }
