"""Customer orders (PLAN step 8): create an order. No login needed.

The server looks up every price itself; any price or total sent by the client is ignored.
The customer gets a random `customer_token`, which is the only key to their own order.
"""
import secrets
import sqlite3
from datetime import timedelta, timezone

from fastapi import APIRouter, HTTPException

from app.staff import auth
from app.core.availability import SOLD_OUT_STATUS, sold_out_detail
from app.core.db import connect
from app.customer.validation import (
    UNAVAILABLE_VARIANT, VALIDATION_STATUS, OrderIn, PaymentIn, ValidationRoute,
)

# Invalid input on these routes -> VALIDATION_STATUS with a clear reason (see validation.py).
router = APIRouter(route_class=ValidationRoute)

# Shop time is Bangkok (UTC+7, no daylight saving). The queue number restarts every Bangkok day.
BANGKOK = timezone(timedelta(hours=7))


@router.post("/orders", status_code=201)
def create_order(order: OrderIn):
    """Create a PENDING_PAYMENT order with a server-calculated total."""
    conn = connect()
    try:
        priced = []
        for item in order.items:
            row = conn.execute(
                "SELECT price_baht FROM menu_variants WHERE id = ?",
                (item.variant_id,),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=VALIDATION_STATUS, detail=UNAVAILABLE_VARIANT)
            priced.append((item, row["price_baht"]))
        # Known but sold out (step 18): a conflict with the shop's state -> 409, nothing stored.
        sold_out = sold_out_detail(conn, [item.variant_id for item in order.items])
        if sold_out:
            raise HTTPException(status_code=SOLD_OUT_STATUS, detail=sold_out)

        total = sum(price * item.quantity for item, price in priced)
        token = secrets.token_urlsafe(16)
        try:
            cur = conn.execute(
                "INSERT INTO orders (status, customer_name, customer_token, total_baht, created_at) "
                "VALUES ('PENDING_PAYMENT', ?, ?, ?, ?)",
                (order.customer_name, token, total, auth.utc_now().isoformat()),
            )
            order_id = cur.lastrowid
            for item, price in priced:
                conn.execute(
                    "INSERT INTO order_items (order_id, variant_id, quantity, sweetness_percent, "
                    "unit_price_baht, line_total_baht) VALUES (?, ?, ?, ?, ?, ?)",
                    (order_id, item.variant_id, item.quantity, item.sweetness_percent,
                     price, price * item.quantity),
                )
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
    finally:
        conn.close()

    return {
        "customer_token": token,
        "status": "PENDING_PAYMENT",
        "customer_name": order.customer_name,
        "total_baht": total,
    }


def _order_view(conn: sqlite3.Connection, token: str) -> dict:
    """The one order that belongs to this token, as the customer sees it. Unknown token -> 404."""
    order = conn.execute(
        "SELECT id, status, customer_name, total_baht, queue_date, queue_number, created_at, "
        "cancel_reason, refund_status "
        "FROM orders WHERE customer_token = ?",
        (token,),
    ).fetchone()
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    items = conn.execute(
        """
        SELECT i.name, i.category, v.temperature, v.size, oi.quantity, oi.sweetness_percent,
               oi.unit_price_baht, oi.line_total_baht
        FROM order_items oi
        JOIN menu_variants v ON v.id = oi.variant_id
        JOIN menu_items i ON i.id = v.menu_item_id
        WHERE oi.order_id = ?
        ORDER BY oi.id
        """,
        (order["id"],),
    ).fetchall()

    orders_ahead = None
    if order["status"] in ("PAID", "PREPARING"):
        # Paid orders of the same day with a smaller queue number that are not ready yet.
        orders_ahead = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE queue_date = ? AND queue_number < ? "
            "AND status IN ('PAID', 'PREPARING')",
            (order["queue_date"], order["queue_number"]),
        ).fetchone()[0]

    return {
        "order_number": order["id"],
        "status": order["status"],
        "customer_name": order["customer_name"],
        "total_baht": order["total_baht"],
        "queue_number": order["queue_number"],
        "queue_date": order["queue_date"],
        "orders_ahead": orders_ahead,
        "created_at": order["created_at"],
        "cancel_reason": order["cancel_reason"],  # step 22: why "Can't make" was pressed
        "refund_status": order["refund_status"],  # NONE, PENDING or REFUNDED
        "items": [dict(row) for row in items],
    }


@router.get("/orders/{token}")
def get_order(token: str):
    """Return the one order that belongs to this token. Unknown token -> 404.

    The token is the only key, so a customer can never see another customer's order.
    """
    conn = connect()
    try:
        return _order_view(conn, token)
    finally:
        conn.close()


@router.post("/orders/{token}/pay")
def pay_order(token: str, payment: PaymentIn):
    """Simulated payment (no real gateway). Success -> PAID with the next queue number of the
    Bangkok day; failure -> PAYMENT_FAILED with no queue number. A failed order can be paid again.
    Paying an order that is already paid (or further along) changes nothing.
    """
    conn = connect()
    try:
        # BEGIN IMMEDIATE takes the write lock first, so two payments can't pick the same number.
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute(
                "SELECT status FROM orders WHERE customer_token = ?", (token,)
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Order not found")
            if row["status"] == "CANCELLED":
                raise HTTPException(status_code=409, detail="Order was cancelled")

            if row["status"] in ("PENDING_PAYMENT", "PAYMENT_FAILED"):
                # A drink went sold out after the order was made (step 18): refuse before any
                # payment is recorded, success or failure. The rollback leaves the order as it was.
                variant_ids = [r["variant_id"] for r in conn.execute(
                    "SELECT oi.variant_id FROM order_items oi JOIN orders o ON o.id = oi.order_id "
                    "WHERE o.customer_token = ? ORDER BY oi.id",
                    (token,),
                ).fetchall()]
                sold_out = sold_out_detail(conn, variant_ids)
                if sold_out:
                    raise HTTPException(status_code=SOLD_OUT_STATUS, detail=sold_out)
                if payment.result == "failure":
                    conn.execute(
                        "UPDATE orders SET status = 'PAYMENT_FAILED' WHERE customer_token = ?",
                        (token,),
                    )
                else:
                    now = auth.utc_now()
                    queue_date = now.astimezone(BANGKOK).date().isoformat()
                    next_number = conn.execute(
                        "SELECT COALESCE(MAX(queue_number), 0) + 1 FROM orders WHERE queue_date = ?",
                        (queue_date,),
                    ).fetchone()[0]
                    conn.execute(
                        "UPDATE orders SET status = 'PAID', paid_at = ?, queue_date = ?, "
                        "queue_number = ? WHERE customer_token = ?",
                        (now.isoformat(), queue_date, next_number, token),
                    )
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        return _order_view(conn, token)
    finally:
        conn.close()
