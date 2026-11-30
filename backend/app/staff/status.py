"""Staff status changes (PLAN step 12): Start, Done, Collected, Can't make. Staff only.
Refund status (PLAN step 22): Can't make records a reason, and Mark refunded records the refund.

    PAID --start--> PREPARING --done--> READY --collect--> COLLECTED
    PAID or PREPARING --cancel ("Can't make", with a reason)--> CANCELLED, refund PENDING
    refund PENDING --refund ("Mark refunded")--> REFUNDED

Each change is one conditional UPDATE (`WHERE id = ? AND ...`), so the check and the write happen
together in the database. If two shop tabs press the same button at the same time, only the first
UPDATE matches the row; the second finds the new state and gets 409.

Payment is simulated, so a refund is only a recorded status. In production, Mark refunded would
call the payment provider's refund API.
"""
import json

from fastapi import APIRouter, Depends, HTTPException, Request

from app.staff import auth
from app.staff.auth import require_staff
from app.core.db import connect
from app.customer.validation import BODY_REASON, REQUIRED_REASON

router = APIRouter(prefix="/staff", tags=["staff"])

# action -> (statuses it may start from, new status, time column to set or None)
# Start saves no time: the orders table has no started_at column.
TRANSITIONS = {
    "start": (("PAID",), "PREPARING", None),
    "done": (("PREPARING",), "READY", "ready_at"),
    "collect": (("READY",), "COLLECTED", "collected_at"),
    "cancel": (("PAID", "PREPARING"), "CANCELLED", "cancelled_at"),
}

CANCEL_REASONS = ("SOLD_OUT", "SHOP_CLOSING", "OTHER")
CANCEL_REASON_DETAIL = "reason: must be SOLD_OUT, SHOP_CLOSING or OTHER"

_ORDER_COLUMNS = (
    "id, queue_number, customer_name, status, total_baht, "
    "paid_at, ready_at, collected_at, cancelled_at, "
    "cancel_reason, refund_status, refunded_at"
)  # listed by name so customer_token never leaves


def _run_update(order_id: int, sql: str, params: list) -> tuple[int, dict | None]:
    """Run one conditional UPDATE and read the order back. Returns (rows changed, order)."""
    conn = connect()
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        row = conn.execute(
            f"SELECT {_ORDER_COLUMNS} FROM orders WHERE id = ?", (order_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return cur.rowcount, dict(row)


def _change_status(order_id: int, action: str, extra: dict | None = None) -> dict:
    """Move the order one step. `extra` holds more columns to set in the same UPDATE."""
    from_statuses, new_status, time_column = TRANSITIONS[action]

    sets = ["status = ?"]
    params: list = [new_status]
    if time_column is not None:
        sets.append(f"{time_column} = ?")
        params.append(auth.utc_now().isoformat())
    for column, value in (extra or {}).items():
        sets.append(f"{column} = ?")
        params.append(value)
    marks = ",".join("?" * len(from_statuses))
    params += [order_id, *from_statuses]

    changed, order = _run_update(
        order_id,
        f"UPDATE orders SET {', '.join(sets)} WHERE id = ? AND status IN ({marks})",
        params,
    )
    if changed == 0:
        raise HTTPException(
            status_code=409, detail=f"Can't {action} an order that is {order['status']}"
        )
    return order


async def _cancel_reason(request: Request) -> str:
    """The reason in the Can't make body {"reason": ...}. Invalid -> 400 with a reason.

    Read from the raw body so every bad body gets the same {"detail": ...} shape. Declared after
    require_staff on the endpoint, so a request without a valid session gets 401 first.
    """
    raw = await request.body()
    if not raw.strip():
        raise HTTPException(status_code=400, detail=f"reason: {REQUIRED_REASON}")
    try:
        body = json.loads(raw)
    except ValueError:
        raise HTTPException(status_code=400, detail=BODY_REASON)
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail=BODY_REASON)
    if "reason" not in body:
        raise HTTPException(status_code=400, detail=f"reason: {REQUIRED_REASON}")
    reason = body["reason"]
    if not isinstance(reason, str) or reason not in CANCEL_REASONS:
        raise HTTPException(status_code=400, detail=CANCEL_REASON_DETAIL)
    return reason


@router.post("/orders/{order_id}/start")
def start_order(order_id: int, username: str = Depends(require_staff)):
    """PAID -> PREPARING."""
    return _change_status(order_id, "start")


@router.post("/orders/{order_id}/done")
def finish_order(order_id: int, username: str = Depends(require_staff)):
    """PREPARING -> READY, saves ready_at."""
    return _change_status(order_id, "done")


@router.post("/orders/{order_id}/collect")
def collect_order(order_id: int, username: str = Depends(require_staff)):
    """READY -> COLLECTED, saves collected_at."""
    return _change_status(order_id, "collect")


@router.post("/orders/{order_id}/cancel")
def cancel_order(
    order_id: int,
    username: str = Depends(require_staff),
    reason: str = Depends(_cancel_reason),
):
    """Can't make: PAID or PREPARING -> CANCELLED, saves cancelled_at and the reason. The order
    was paid, so the refund becomes PENDING, all in the same UPDATE."""
    return _change_status(
        order_id, "cancel", {"cancel_reason": reason, "refund_status": "PENDING"}
    )


@router.post("/orders/{order_id}/refund")
def refund_order(order_id: int, username: str = Depends(require_staff)):
    """Mark refunded: refund PENDING -> REFUNDED, saves refunded_at. The order stays CANCELLED.
    Any other refund status (NONE, or REFUNDED already) -> 409 and nothing changes."""
    changed, order = _run_update(
        order_id,
        "UPDATE orders SET refund_status = 'REFUNDED', refunded_at = ? "
        "WHERE id = ? AND refund_status = 'PENDING'",
        [auth.utc_now().isoformat(), order_id],
    )
    if changed == 0:
        raise HTTPException(
            status_code=409,
            detail=f"Can't refund an order whose refund status is {order['refund_status']}",
        )
    return order
