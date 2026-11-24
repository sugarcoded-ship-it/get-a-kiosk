"""Staff order queue (PLAN step 11, queue part): GET /staff/queue. Staff only, read-only.

The orders the shop still has to make or hand over: PAID, PREPARING and READY, oldest payment
first. Orders stay in the queue across days until staff move them out (PLAN step 12): Collected,
or Can't make before the drink is ready. So an order nobody picked up is never hidden at
midnight; a READY order leaves only through Collected.
"""
from fastapi import APIRouter, Depends

from app.staff.auth import require_staff
from app.core.db import connect

router = APIRouter(prefix="/staff", tags=["staff"])

QUEUE_STATUSES = ("PAID", "PREPARING", "READY")


@router.get("/queue")
def order_queue(username: str = Depends(require_staff)):
    # paid_at is always written by utc_now().isoformat() (UTC), so text order = time order.
    # id breaks ties. Columns are listed by name so customer_token never leaves the server.
    marks = ",".join("?" * len(QUEUE_STATUSES))
    conn = connect()
    try:
        orders = [
            dict(row)
            for row in conn.execute(
                "SELECT id, queue_date, queue_number, customer_name, status, total_baht, paid_at "
                f"FROM orders WHERE status IN ({marks}) ORDER BY paid_at, id",
                QUEUE_STATUSES,
            ).fetchall()
        ]
        items_by_order: dict[int, list] = {o["id"]: [] for o in orders}
        if orders:
            ids = ",".join("?" * len(orders))
            rows = conn.execute(
                f"""
                SELECT oi.order_id, i.name, v.temperature, v.size, oi.sweetness_percent,
                       oi.quantity
                FROM order_items oi
                JOIN menu_variants v ON v.id = oi.variant_id
                JOIN menu_items i ON i.id = v.menu_item_id
                WHERE oi.order_id IN ({ids})
                ORDER BY oi.id
                """,
                list(items_by_order),
            ).fetchall()
            for row in rows:
                item = dict(row)
                items_by_order[item.pop("order_id")].append(item)
    finally:
        conn.close()

    for order in orders:
        order["items"] = items_by_order[order["id"]]
    return {"orders": orders}
