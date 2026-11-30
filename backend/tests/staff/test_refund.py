"""Cancel reason and refund status tests (PLAN step 22; EVIDENCE.md RF-N, RF-R, RF-B, RF-A).

Setup: each test uses its own temporary SQLite DB via GETA_DB, seeded with the menu and the test
account admin / admin, and a fake auth.utc_now(). Natt's order is Latte Iced x1 + Milk Tea Iced L
x2 = 100 baht, paid at 2026-11-30T03:00:00Z (10:00 Bangkok) as #1. PREPARING and READY are
reached with the real Start and Done buttons."""
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import seed as seed_module
from app.core.db import SCHEMA_PATH, connect, init_db
from app.main import app
from app.staff import auth

REASONS = ["SOLD_OUT", "SHOP_CLOSING", "OTHER"]
REASON_DETAIL = "reason: must be SOLD_OUT, SHOP_CLOSING or OTHER"
NEW_COLUMNS = ("cancel_reason", "refund_status", "refunded_at")


class FakeClock:
    def __init__(self):
        self.now = datetime(2026, 11, 30, 3, 0, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def set(self, hour, minute):
        self.now = datetime(2026, 11, 30, hour, minute, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def reset_login_limit():
    auth._failed_logins.clear()
    yield
    auth._failed_logins.clear()


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    monkeypatch.setattr(auth, "utc_now", fake)
    return fake


@pytest.fixture
def client(tmp_path, monkeypatch, clock):
    monkeypatch.setenv("GETA_DB", str(tmp_path / "test.db"))
    seed_module.seed()
    return TestClient(app)


@pytest.fixture
def staff(client):
    return _login(client)


# --- helpers -------------------------------------------------------------------------------

def _login(client):
    res = client.post("/staff/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def _variant_id(item_id, temperature, size):
    conn = connect()
    try:
        return conn.execute(
            "SELECT id FROM menu_variants WHERE menu_item_id = ? AND temperature = ? AND size = ?",
            (item_id, temperature, size),
        ).fetchone()["id"]
    finally:
        conn.close()


def _place(client, name="Natt", pay="success"):
    """Natt's 100 baht order through the customer endpoints. Returns (token, order id)."""
    body = {
        "customer_name": name,
        "items": [
            {"variant_id": _variant_id("latte", "ICED", "ONE"), "quantity": 1, "sweetness_percent": 50},
            {"variant_id": _variant_id("milk-tea", "ICED", "L"), "quantity": 2, "sweetness_percent": 25},
        ],
    }
    res = client.post("/orders", json=body)
    assert res.status_code == 201
    token = res.json()["customer_token"]
    if pay:
        assert client.post(f"/orders/{token}/pay", json={"result": pay}).status_code == 200
    conn = connect()
    try:
        order_id = conn.execute(
            "SELECT id FROM orders WHERE customer_token = ?", (token,)
        ).fetchone()["id"]
    finally:
        conn.close()
    return token, order_id


def _cancel(client, headers, order_id, reason="SOLD_OUT"):
    return client.post(
        f"/staff/orders/{order_id}/cancel", headers=headers, json={"reason": reason}
    )


def _refund(client, headers, order_id):
    return client.post(f"/staff/orders/{order_id}/refund", headers=headers)


def _press(client, headers, order_id, action):
    body = {"reason": "OTHER"} if action == "cancel" else None
    return client.post(f"/staff/orders/{order_id}/{action}", headers=headers, json=body)


# How to reach each state: (payment result, staff buttons pressed after it).
_ROUTE = {
    "PENDING_PAYMENT": (None, []),
    "PAYMENT_FAILED": ("failure", []),
    "PAID": ("success", []),
    "PREPARING": ("success", ["start"]),
    "READY": ("success", ["start", "done"]),
    "COLLECTED": ("success", ["start", "done", "collect"]),
    "CANCELLED": ("success", ["cancel"]),
    "REFUNDED": ("success", ["cancel", "refund"]),
}


def _order_in(client, staff, state):
    pay, actions = _ROUTE[state]
    token, order_id = _place(client, pay=pay)
    for action in actions:
        assert _press(client, staff, order_id, action).status_code == 200
    return token, order_id


def _row(order_id):
    conn = connect()
    try:
        return dict(conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
    finally:
        conn.close()


def _snapshot():
    """Every row of orders and order_items, to prove a request changed nothing."""
    conn = connect()
    try:
        return (
            [tuple(r) for r in conn.execute("SELECT * FROM orders ORDER BY id")],
            [tuple(r) for r in conn.execute("SELECT * FROM order_items ORDER BY id")],
        )
    finally:
        conn.close()


# --- RF-N: normal case ---------------------------------------------------------------------

@pytest.mark.parametrize("reason", REASONS)
def test_cant_make_records_reason_and_pending_refund(client, staff, clock, reason):
    _, order_id = _place(client)
    clock.set(3, 5)
    res = _cancel(client, staff, order_id, reason)
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "CANCELLED"
    assert body["cancelled_at"] == "2026-11-30T03:05:00+00:00"
    assert body["cancel_reason"] == reason
    assert body["refund_status"] == "PENDING"
    assert body["refunded_at"] is None
    row = _row(order_id)
    assert (row["status"], row["cancelled_at"], row["cancel_reason"], row["refund_status"],
            row["refunded_at"]) == ("CANCELLED", "2026-11-30T03:05:00+00:00", reason, "PENDING", None)


def test_cant_make_from_preparing_records_reason(client, staff, clock):
    _, order_id = _order_in(client, staff, "PREPARING")
    clock.set(3, 5)
    res = _cancel(client, staff, order_id, "SHOP_CLOSING")
    assert res.status_code == 200
    row = _row(order_id)
    assert (row["status"], row["cancel_reason"], row["refund_status"]) == (
        "CANCELLED", "SHOP_CLOSING", "PENDING")


def test_cancel_keeps_total_queue_number_and_paid_at(client, staff, clock):
    _, order_id = _place(client)
    before = _row(order_id)
    clock.set(3, 5)
    assert _cancel(client, staff, order_id).status_code == 200
    after = _row(order_id)
    assert after["total_baht"] == 100
    for column in ("total_baht", "queue_number", "queue_date", "paid_at", "customer_name",
                   "created_at", "ready_at", "collected_at"):
        assert after[column] == before[column], column


def test_customer_sees_reason_and_refund_status(client, staff, clock):
    token, order_id = _place(client)
    assert client.get(f"/orders/{token}").json()["refund_status"] == "NONE"
    assert client.get(f"/orders/{token}").json()["cancel_reason"] is None
    clock.set(3, 5)
    _cancel(client, staff, order_id, "SOLD_OUT")
    res = client.get(f"/orders/{token}")
    assert res.status_code == 200
    body = res.json()
    assert (body["status"], body["cancel_reason"], body["refund_status"], body["total_baht"]) == (
        "CANCELLED", "SOLD_OUT", "PENDING", 100)
    assert "refunded_at" not in body and "customer_token" not in body


def test_mark_refunded_sets_refunded_and_time(client, staff, clock):
    token, order_id = _place(client)
    clock.set(3, 5)
    _cancel(client, staff, order_id)
    clock.set(3, 20)
    res = _refund(client, staff, order_id)
    assert res.status_code == 200
    body = res.json()
    assert (body["status"], body["refund_status"], body["refunded_at"]) == (
        "CANCELLED", "REFUNDED", "2026-11-30T03:20:00+00:00")
    row = _row(order_id)
    assert (row["status"], row["cancel_reason"], row["refund_status"], row["refunded_at"],
            row["cancelled_at"], row["total_baht"]) == (
        "CANCELLED", "SOLD_OUT", "REFUNDED", "2026-11-30T03:20:00+00:00",
        "2026-11-30T03:05:00+00:00", 100)
    customer = client.get(f"/orders/{token}").json()
    assert (customer["status"], customer["refund_status"]) == ("CANCELLED", "REFUNDED")


def test_history_lists_reason_and_refund(client, staff, clock):
    _, order_id = _place(client)
    clock.set(3, 5)
    _cancel(client, staff, order_id)
    clock.set(3, 20)
    _refund(client, staff, order_id)
    orders = client.get("/staff/orders?date=2026-11-30", headers=staff).json()["orders"]
    (order,) = [o for o in orders if o["id"] == order_id]
    assert (order["status"], order["cancel_reason"], order["refund_status"], order["refunded_at"]) == (
        "CANCELLED", "SOLD_OUT", "REFUNDED", "2026-11-30T03:20:00+00:00")


# --- RF-R: rejected action -----------------------------------------------------------------

@pytest.mark.parametrize(
    "kwargs, detail",
    [
        ({}, "reason: is required"),                                   # no body
        ({"json": {}}, "reason: is required"),
        ({"json": {"reason": "sold_out"}}, REASON_DETAIL),
        ({"json": {"reason": "REFUNDED"}}, REASON_DETAIL),
        ({"json": {"reason": ""}}, REASON_DETAIL),
        ({"json": {"reason": None}}, REASON_DETAIL),
        ({"json": {"reason": 1}}, REASON_DETAIL),
        ({"json": []}, "request body must be a JSON object"),
        ({"json": "SOLD_OUT"}, "request body must be a JSON object"),
        ({"content": b"reason=SOLD_OUT"}, "request body must be a JSON object"),  # not JSON
    ],
    ids=["no-body", "empty-object", "lowercase", "refund-word", "empty-string", "null",
         "number", "list", "bare-string", "not-json"],
)
def test_cancel_without_valid_reason_400_and_nothing_changes(client, staff, kwargs, detail):
    _, order_id = _place(client)
    before = _snapshot()
    res = client.post(f"/staff/orders/{order_id}/cancel", headers=staff, **kwargs)
    assert res.status_code == 400
    assert res.json() == {"detail": detail}
    assert _snapshot() == before
    row = _row(order_id)
    assert (row["status"], row["cancelled_at"], row["cancel_reason"], row["refund_status"],
            row["refunded_at"]) == ("PAID", None, None, "NONE", None)


def test_cant_make_ready_with_reason_still_409(client, staff):
    _, order_id = _order_in(client, staff, "READY")
    before = _snapshot()
    res = _cancel(client, staff, order_id)
    assert res.status_code == 409
    assert _snapshot() == before
    assert _row(order_id)["refund_status"] == "NONE"


@pytest.mark.parametrize(
    "state", ["PENDING_PAYMENT", "PAYMENT_FAILED", "PAID", "PREPARING", "READY", "COLLECTED"]
)
def test_refund_when_not_pending_409(client, staff, state):
    _, order_id = _order_in(client, staff, state)
    before = _snapshot()
    res = _refund(client, staff, order_id)
    assert res.status_code == 409
    assert res.json() == {"detail": "Can't refund an order whose refund status is NONE"}
    assert _snapshot() == before


def test_refund_twice_409_keeps_first_refunded_at(client, staff, clock):
    _, order_id = _place(client)
    _cancel(client, staff, order_id)
    clock.set(3, 20)
    assert _refund(client, staff, order_id).status_code == 200
    before = _snapshot()
    clock.set(3, 30)
    res = _refund(client, staff, order_id)
    assert res.status_code == 409
    assert res.json() == {"detail": "Can't refund an order whose refund status is REFUNDED"}
    assert _snapshot() == before
    assert _row(order_id)["refunded_at"] == "2026-11-30T03:20:00+00:00"


@pytest.mark.parametrize("action", ["cancel", "refund"])
def test_unknown_order_404_and_nothing_changes(client, staff, action):
    _order_in(client, staff, "CANCELLED")
    before = _snapshot()
    res = _press(client, staff, 99999, action)
    assert res.status_code == 404
    assert res.json() == {"detail": "Order not found"}
    assert _snapshot() == before


# --- RF-B: boundary / interaction ----------------------------------------------------------

def _at_the_same_moment(requests):
    """Run each request function in its own thread, released together. Returns the responses."""
    barrier = threading.Barrier(len(requests))
    results = [None] * len(requests)

    def run(i, request):
        tab = TestClient(app)
        barrier.wait()
        results[i] = request(tab)

    threads = [threading.Thread(target=run, args=(i, r)) for i, r in enumerate(requests)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def test_two_tabs_mark_refunded_at_the_same_moment(client, staff):
    other_tab = _login(client)
    _, order_id = _order_in(client, staff, "CANCELLED")
    results = _at_the_same_moment(
        [lambda tab: _refund(tab, staff, order_id), lambda tab: _refund(tab, other_tab, order_id)]
    )
    assert sorted(r.status_code for r in results) == [200, 409]
    row = _row(order_id)
    assert row["refund_status"] == "REFUNDED"
    assert row["refunded_at"] == "2026-11-30T03:00:00+00:00"


def test_two_tabs_cant_make_at_the_same_moment_with_different_reasons(client, staff):
    other_tab = _login(client)
    _, order_id = _place(client)
    results = _at_the_same_moment([
        lambda tab: _cancel(tab, staff, order_id, "SOLD_OUT"),
        lambda tab: _cancel(tab, other_tab, order_id, "SHOP_CLOSING"),
    ])
    assert sorted(r.status_code for r in results) == [200, 409]
    winner = next(r for r in results if r.status_code == 200).json()
    row = _row(order_id)
    assert row["cancel_reason"] == winner["cancel_reason"]
    assert (row["status"], row["refund_status"]) == ("CANCELLED", "PENDING")


@pytest.mark.parametrize("state", ["CANCELLED", "REFUNDED"])
@pytest.mark.parametrize("action", ["start", "done", "collect", "cancel"])
def test_cancelled_order_not_in_queue_and_buttons_409(client, staff, state, action):
    _, order_id = _order_in(client, staff, state)
    queue = client.get("/staff/queue", headers=staff).json()["orders"]
    assert order_id not in [o["id"] for o in queue]
    before = _snapshot()
    assert _press(client, staff, order_id, action).status_code == 409
    assert _snapshot() == before


@pytest.mark.parametrize(
    "state, sets",
    [
        ("CANCELLED", "cancel_reason = 'BROKEN'"),
        ("CANCELLED", "refund_status = 'BOGUS'"),
        ("PAID", "refund_status = 'PENDING'"),          # a refund only on a cancelled order
        ("PAID", "cancel_reason = 'OTHER'"),            # a reason only on a cancelled order
        ("CANCELLED", "refund_status = 'REFUNDED'"),    # REFUNDED needs refunded_at
        ("CANCELLED", "refunded_at = '2026-11-30T03:20:00+00:00'"),  # time without REFUNDED
    ],
)
def test_db_rejects_bad_reason_and_refund_status(client, staff, state, sets):
    _, order_id = _order_in(client, staff, state)
    conn = connect()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(f"UPDATE orders SET {sets} WHERE id = ?", (order_id,))
    finally:
        conn.close()


# The orders table as it was before step 22 (frozen copy), to build an "old" database.
OLD_ORDERS_TABLE = """
CREATE TABLE orders (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    status         TEXT NOT NULL DEFAULT 'PENDING_PAYMENT'
                   CHECK (status IN ('PENDING_PAYMENT', 'PAYMENT_FAILED', 'PAID',
                                     'PREPARING', 'READY', 'COLLECTED', 'CANCELLED')),
    customer_name  TEXT NOT NULL
                   CHECK (length(trim(customer_name)) >= 1 AND length(customer_name) <= 20),
    customer_token TEXT NOT NULL UNIQUE,
    total_baht     INTEGER NOT NULL CHECK (total_baht >= 0),
    queue_date     TEXT,
    queue_number   INTEGER CHECK (queue_number > 0),
    created_at     TEXT NOT NULL,
    paid_at        TEXT,
    ready_at       TEXT,
    collected_at   TEXT,
    cancelled_at   TEXT,
    UNIQUE (queue_date, queue_number),
    CHECK ((queue_date IS NULL) = (queue_number IS NULL))
);
"""
OLD_COLUMNS = ("id, status, customer_name, customer_token, total_baht, queue_date, queue_number, "
               "created_at, paid_at, ready_at, collected_at, cancelled_at")
OLD_ROWS = [
    (1, "PAID", "Aom", "token-aom", 100, "2026-11-28", 1,
     "2026-11-28T02:59:00+00:00", "2026-11-28T03:00:00+00:00", None, None, None),
    (2, "CANCELLED", "Bee", "token-bee", 40, "2026-11-28", 2,
     "2026-11-28T03:09:00+00:00", "2026-11-28T03:10:00+00:00", None, None,
     "2026-11-28T03:15:00+00:00"),
]


@pytest.fixture
def old_db(tmp_path, monkeypatch, clock):
    """A database made before step 22: orders without the 3 new columns, one PAID and one
    CANCELLED order. The other tables come from the current schema (they did not change)."""
    path = tmp_path / "old.db"
    monkeypatch.setenv("GETA_DB", str(path))
    conn = sqlite3.connect(path)
    try:
        conn.execute(OLD_ORDERS_TABLE)
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))  # skips the existing orders
        conn.executemany(f"INSERT INTO orders ({OLD_COLUMNS}) VALUES ({','.join('?' * 12)})", OLD_ROWS)
        conn.commit()
        assert "refund_status" not in {r[1] for r in conn.execute("PRAGMA table_info(orders)")}
    finally:
        conn.close()
    return path


def _old_rows_with_new_columns():
    conn = connect()
    try:
        return [tuple(r) for r in conn.execute(
            f"SELECT {OLD_COLUMNS}, cancel_reason, refund_status, refunded_at FROM orders ORDER BY id"
        )]
    finally:
        conn.close()


EXPECTED_UPGRADED = [
    OLD_ROWS[0] + (None, "NONE", None),     # paid: nothing owed
    OLD_ROWS[1] + (None, "PENDING", None),  # cancelled before step 22: it was paid, refund owed
]


def test_old_database_gains_columns_when_the_app_starts(old_db):
    with TestClient(app) as tab:  # `with` runs the startup (lifespan)
        assert _old_rows_with_new_columns() == EXPECTED_UPGRADED
        # The customer sees the old cancelled order as "Refund pending" with no reason.
        body = tab.get("/orders/token-bee").json()
        assert (body["status"], body["cancel_reason"], body["refund_status"]) == (
            "CANCELLED", None, "PENDING")
        # Staff can mark it refunded (seed only adds the test account here; orders are kept).
        seed_module.seed()
        assert _old_rows_with_new_columns() == EXPECTED_UPGRADED
        headers = _login(tab)
        assert _refund(tab, headers, 2).status_code == 200
    assert _old_rows_with_new_columns()[1][-2:] == ("REFUNDED", "2026-11-30T03:00:00+00:00")


def test_old_database_gains_columns_when_seeded_and_seeding_again_keeps_them(old_db, clock):
    seed_module.seed()
    assert _old_rows_with_new_columns() == EXPECTED_UPGRADED
    tab = TestClient(app)
    headers = _login(tab)
    assert _refund(tab, headers, 2).status_code == 200
    after_refund = _old_rows_with_new_columns()
    seed_module.seed()
    conn = connect()
    try:
        init_db(conn)  # running the upgrade again changes nothing
    finally:
        conn.close()
    assert _old_rows_with_new_columns() == after_refund
    assert after_refund[1][-2:] == ("REFUNDED", "2026-11-30T03:00:00+00:00")


def test_reseeding_keeps_refund_fields(client, staff, clock):
    _, pending_id = _order_in(client, staff, "CANCELLED")
    _, refunded_id = _order_in(client, staff, "REFUNDED")
    before = _snapshot()
    seed_module.seed()
    assert _snapshot() == before
    assert _row(pending_id)["refund_status"] == "PENDING"
    assert _row(refunded_id)["refund_status"] == "REFUNDED"


def test_fresh_and_upgraded_databases_have_the_same_columns(client, old_db):
    # `client` seeded a fresh database first; read its columns before switching to the old one.
    def columns(path):
        conn = sqlite3.connect(path)
        try:
            return [tuple(r[1:]) for r in conn.execute("PRAGMA table_info(orders)")]
        finally:
            conn.close()

    fresh_path = old_db.parent / "test.db"
    seed_module.seed()  # upgrades old_db (GETA_DB now points at it)
    assert columns(old_db) == columns(fresh_path)
    names = [c[0] for c in columns(old_db)]
    assert names[-3:] == list(NEW_COLUMNS)


# --- RF-A: access --------------------------------------------------------------------------

@pytest.mark.parametrize("action", ["cancel", "refund"])
@pytest.mark.parametrize("who", ["no token", "made-up token", "customer token", "expired", "logged out"])
def test_cancel_and_refund_need_staff_login(client, staff, clock, action, who):
    start = "PAID" if action == "cancel" else "CANCELLED"
    token, order_id = _order_in(client, staff, start)
    if who == "no token":
        headers = {}
    elif who == "made-up token":
        headers = {"Authorization": "Bearer not-a-real-token"}
    elif who == "customer token":
        headers = {"Authorization": f"Bearer {token}"}
    elif who == "expired":
        headers = _login(client)
        clock.now = clock.now + auth.SESSION_LIFETIME  # exactly 8 h
    else:
        headers = _login(client)
        assert client.post("/staff/logout", headers=headers).status_code == 200
    before = _snapshot()
    assert _press(client, headers, order_id, action).status_code == 401
    assert _snapshot() == before


def test_no_token_401_before_the_body_is_checked(client):
    _, order_id = _place(client)
    before = _snapshot()
    res = client.post(f"/staff/orders/{order_id}/cancel", content=b"not json")
    assert res.status_code == 401
    assert _snapshot() == before


def test_customer_sees_only_own_order_refund_fields(client, staff):
    natt_token, natt_id = _place(client, name="Natt")
    other_token, _ = _place(client, name="Bee")
    _cancel(client, staff, natt_id)
    natt = client.get(f"/orders/{natt_token}").json()
    other = client.get(f"/orders/{other_token}").json()
    assert (natt["customer_name"], natt["refund_status"], natt["cancel_reason"]) == (
        "Natt", "PENDING", "SOLD_OUT")
    assert (other["customer_name"], other["status"], other["refund_status"], other["cancel_reason"]) == (
        "Bee", "PAID", "NONE", None)
    assert natt["order_number"] != other["order_number"]


def test_staff_responses_never_contain_customer_token(client, staff):
    token, order_id = _place(client)
    responses = [_cancel(client, staff, order_id), _refund(client, staff, order_id)]
    for res in responses:
        assert res.status_code == 200
        assert "customer_token" not in res.json()
        assert token not in res.text
