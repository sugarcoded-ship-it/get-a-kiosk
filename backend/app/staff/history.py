"""Staff order history (PLAN step 11, history part): GET /staff/orders. Staff only, read-only.

Lists every order of one business day, in any status, newest first. The business day is the
queue_date for paid orders and the Bangkok date of created_at otherwise (see core/shop_time.py). The
queue and the status changes live elsewhere (staff/status.py); this module only reads.
"""
import re
from datetime import date as Date

from fastapi import APIRouter, Depends, HTTPException

from app.staff.auth import require_staff
from app.core.db import connect
from app.core.shop_time import BUSINESS_DAY_SQL, today_in_bangkok

router = APIRouter(prefix="/staff", tags=["staff"])

STATUSES = (
    "PENDING_PAYMENT", "PAYMENT_FAILED", "PAID", "PREPARING", "READY", "COLLECTED", "CANCELLED",
)
_DATE_FORMAT = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_day(value: str | None) -> str:
    """The Bangkok day as YYYY-MM-DD: the given one, or today. Anything else -> 400."""
    if value is None:
        return today_in_bangkok().isoformat()
    # fromisoformat alone would also accept forms like 20261120, so check the shape first.
    if not _DATE_FORMAT.match(value):
        raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD")
    try:
        return Date.fromisoformat(value).isoformat()
    except ValueError:
        raise HTTPException(status_code=400, detail="date must be a real date (YYYY-MM-DD)")


@router.get("/orders")
def order_history(
    date: str | None = None,
    status: str | None = None,
    username: str = Depends(require_staff),
):
    day = _parse_day(date)
    if status is not None and status not in STATUSES:
        raise HTTPException(status_code=400, detail=f"status must be one of {', '.join(STATUSES)}")

    # Filter on the business day (queue_date if paid, else Bangkok date of created_at), so an
    # order is listed on the same day as its queue number. Columns are listed by name so
    # customer_token never leaves.
    sql = (
        "SELECT id, queue_date, queue_number, customer_name, status, total_baht, created_at, "
        "paid_at, ready_at, collected_at, cancelled_at, cancel_reason, refund_status, refunded_at "
        "FROM orders "
        f"WHERE {BUSINESS_DAY_SQL} = ?"
    )
    params: list = [day]
    if status is not None:
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY created_at DESC, id DESC"

    conn = connect()
    try:
        orders = [dict(row) for row in conn.execute(sql, params).fetchall()]
        items_by_order: dict[int, list] = {o["id"]: [] for o in orders}
        if orders:
            marks = ",".join("?" * len(orders))
            rows = conn.execute(
                f"""
                SELECT oi.order_id, i.name, v.temperature, v.size, oi.sweetness_percent,
                       oi.quantity, oi.line_total_baht
                FROM order_items oi
                JOIN menu_variants v ON v.id = oi.variant_id
                JOIN menu_items i ON i.id = v.menu_item_id
                WHERE oi.order_id IN ({marks})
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
    return {"date": day, "status": status, "orders": orders}
