"""Staff status changes (PLAN step 12): Start, Done, Collected, Can't make. Staff only.

    PAID --start--> PREPARING --done--> READY --collect--> COLLECTED
    PAID or PREPARING --cancel ("Can't make")--> CANCELLED

Each change is one conditional UPDATE (`WHERE id = ? AND status IN (...)`), so the check and
the write happen together in the database. If two shop tabs press the same button at the same
time, only the first UPDATE matches the row; the second finds the new status and gets 409.
"""
from fastapi import APIRouter, Depends, HTTPException

from app.staff import auth
from app.staff.auth import require_staff
from app.core.db import connect

router = APIRouter(prefix="/staff", tags=["staff"])

# action -> (statuses it may start from, new status, time column to set or None)
# Start saves no time: the orders table has no started_at column.
TRANSITIONS = {
    "start": (("PAID",), "PREPARING", None),
    "done": (("PREPARING",), "READY", "ready_at"),
    "collect": (("READY",), "COLLECTED", "collected_at"),
    "cancel": (("PAID", "PREPARING"), "CANCELLED", "cancelled_at"),
}

_ORDER_COLUMNS = (
    "id, queue_number, customer_name, status, total_baht, "
    "paid_at, ready_at, collected_at, cancelled_at"
)  # listed by name so customer_token never leaves


def _change_status(order_id: int, action: str) -> dict:
    from_statuses, new_status, time_column = TRANSITIONS[action]

    sets = "status = ?"
    params: list = [new_status]
    if time_column is not None:
        sets += f", {time_column} = ?"
        params.append(auth.utc_now().isoformat())
    marks = ",".join("?" * len(from_statuses))
    params += [order_id, *from_statuses]

    conn = connect()
    try:
        cur = conn.execute(
            f"UPDATE orders SET {sets} WHERE id = ? AND status IN ({marks})", params
        )
        conn.commit()
        row = conn.execute(
            f"SELECT {_ORDER_COLUMNS} FROM orders WHERE id = ?", (order_id,)
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if cur.rowcount == 0:
        raise HTTPException(
            status_code=409, detail=f"Can't {action} an order that is {row['status']}"
        )
    return dict(row)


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
def cancel_order(order_id: int, username: str = Depends(require_staff)):
    """Can't make: PAID or PREPARING -> CANCELLED, saves cancelled_at."""
    return _change_status(order_id, "cancel")
