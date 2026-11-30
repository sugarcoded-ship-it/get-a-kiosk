"""Staff order queue tests: GET /staff/queue (PLAN step 11 queue part; EVIDENCE.md F2-N queue
contents and order, F2-B what the queue shows, F2-A access). Each test uses its own temporary
SQLite DB via GETA_DB and a fake auth.utc_now(), so no test waits on the real clock."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import seed as seed_module
from app.staff import auth
from app.core.db import connect
from app.main import app

ALL_STATUSES = [
    "PENDING_PAYMENT", "PAYMENT_FAILED", "PAID", "PREPARING", "READY", "COLLECTED", "CANCELLED",
]


class FakeClock:
    def __init__(self):
        self.now = datetime(2026, 11, 21, 3, 0, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def set(self, year, month, day, hour, minute, second=0, microsecond=0):
        self.now = datetime(year, month, day, hour, minute, second, microsecond, tzinfo=timezone.utc)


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


def _variant_id(item_id, temperature, size):
    conn = connect()
    try:
        return conn.execute(
            "SELECT id FROM menu_variants WHERE menu_item_id = ? AND temperature = ? AND size = ?",
            (item_id, temperature, size),
        ).fetchone()["id"]
    finally:
        conn.close()


def _place(client, name, pay=None):
    """Create an order at the clock's current time; optionally pay it ("success"/"failure")."""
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
        _pay(client, token, pay)
    return token


def _pay(client, token, result="success"):
    assert client.post(f"/orders/{token}/pay", json={"result": result}).status_code == 200


def _set_status(token, status):
    """Staff status changes are PLAN step 12, so tests set later states directly."""
    conn = connect()
    try:
        conn.execute("UPDATE orders SET status = ? WHERE customer_token = ?", (status, token))
        conn.commit()
    finally:
        conn.close()


def _login(client):
    res = client.post("/staff/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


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


def _one_order_in_every_status(client, clock):
    """Seven orders, one per status, created and paid a minute apart. Returns {status: name}."""
    names = {}
    for minute, status in enumerate(ALL_STATUSES):
        clock.set(2026, 11, 21, 2, minute)  # 09:00+ Bangkok
        name = f"C{minute}"
        if status == "PENDING_PAYMENT":
            _place(client, name)
        elif status == "PAYMENT_FAILED":
            _place(client, name, pay="failure")
        else:
            token = _place(client, name, pay="success")
            if status != "PAID":
                _set_status(token, status)
        names[status] = name
    return names


def _queue(client, headers):
    return client.get("/staff/queue", headers=headers)


def _names(res):
    return [o["customer_name"] for o in res.json()["orders"]]


# --- Access (F2-A) -------------------------------------------------------------------------


def test_no_token_401_and_nothing_changes(client, clock):
    _one_order_in_every_status(client, clock)
    before = _snapshot()
    assert client.get("/staff/queue").status_code == 401
    assert _snapshot() == before


def test_customer_token_401_and_nothing_changes(client, clock):
    token = _place(client, "Natt", pay="success")
    before = _snapshot()
    assert _queue(client, {"Authorization": f"Bearer {token}"}).status_code == 401
    assert _snapshot() == before


def test_expired_session_401(client, clock):
    headers = _login(client)
    _place(client, "Natt", pay="success")
    before = _snapshot()
    # Boundary: one second before the 8 h expiry still works, the exact moment does not.
    clock.now = clock.now + auth.SESSION_LIFETIME - timedelta(seconds=1)
    assert _queue(client, headers).status_code == 200
    clock.now += timedelta(seconds=1)
    assert _queue(client, headers).status_code == 401
    assert _snapshot() == before


def test_logged_out_token_401(client, clock):
    headers = _login(client)
    client.post("/staff/logout", headers=headers)
    assert _queue(client, headers).status_code == 401


# --- Normal case (F2-N) --------------------------------------------------------------------


def test_only_paid_preparing_ready_in_the_queue(client, clock):
    names = _one_order_in_every_status(client, clock)
    res = _queue(client, _login(client))
    assert res.status_code == 200
    # Unpaid, failed, collected and cancelled orders are never in the queue (F2-N, F2-B).
    assert _names(res) == [names["PAID"], names["PREPARING"], names["READY"]]
    assert [o["status"] for o in res.json()["orders"]] == ["PAID", "PREPARING", "READY"]


def test_order_fields_and_items(client, clock):
    token = _place(client, "Natt", pay="success")
    res = _queue(client, _login(client))
    assert res.status_code == 200
    order = res.json()["orders"][0]
    assert set(order) == {
        "id", "queue_date", "queue_number", "customer_name", "status", "total_baht", "paid_at",
        "items",
    }
    assert order["queue_date"] == "2026-11-21"
    assert order["queue_number"] == 1
    assert order["customer_name"] == "Natt"
    assert order["status"] == "PAID"
    assert order["total_baht"] == 100  # 40 + 2 x 30, from the server's menu prices
    assert order["paid_at"] == "2026-11-21T03:00:00+00:00"
    assert order["items"] == [
        {"name": "Latte", "temperature": "ICED", "size": "ONE", "sweetness_percent": 50, "quantity": 1},
        {"name": "Milk Tea", "temperature": "ICED", "size": "L", "sweetness_percent": 25, "quantity": 2},
    ]
    # The customer's secret order link must never reach the staff page.
    assert token not in res.text
    assert "customer_token" not in res.text


def test_oldest_payment_first_not_creation_order(client, clock):
    clock.set(2026, 11, 21, 3, 0)
    first_created = _place(client, "Early")  # created first, paid last
    clock.set(2026, 11, 21, 3, 1)
    _place(client, "Middle", pay="success")
    clock.set(2026, 11, 21, 3, 2)
    _pay(client, first_created)
    res = _queue(client, _login(client))
    assert _names(res) == ["Middle", "Early"]
    assert [o["queue_number"] for o in res.json()["orders"]] == [1, 2]


# --- Boundary / interaction (F2-B) ---------------------------------------------------------


def test_empty_queue(client, clock):
    res = _queue(client, _login(client))
    assert res.status_code == 200
    assert res.json() == {"orders": []}


def test_unpaid_order_joins_queue_only_after_payment(client, clock):
    headers = _login(client)
    token = _place(client, "Natt", pay="failure")
    assert _names(_queue(client, headers)) == []
    _pay(client, token)  # a failed order can be paid again
    assert _names(_queue(client, headers)) == ["Natt"]


def test_collected_and_cancelled_leave_the_queue(client, clock):
    headers = _login(client)
    collected = _place(client, "A", pay="success")
    cancelled = _place(client, "B", pay="success")
    _place(client, "C", pay="success")
    assert _names(_queue(client, headers)) == ["A", "B", "C"]
    _set_status(collected, "COLLECTED")
    _set_status(cancelled, "CANCELLED")
    assert _names(_queue(client, headers)) == ["C"]


def test_uncollected_order_from_yesterday_stays_first(client, clock):
    # Paid 23:59 Bangkok on 20 Nov, made but never picked up.
    clock.set(2026, 11, 20, 16, 59)
    yesterday = _place(client, "Late", pay="success")
    _set_status(yesterday, "READY")
    # Paid 00:00 Bangkok on 21 Nov: the queue number restarts at 1.
    clock.set(2026, 11, 20, 17, 0)
    _place(client, "Early", pay="success")
    res = _queue(client, _login(client))
    orders = res.json()["orders"]
    assert [(o["customer_name"], o["queue_date"], o["queue_number"]) for o in orders] == [
        ("Late", "2026-11-20", 1),
        ("Early", "2026-11-21", 1),
    ]


def test_same_second_payments_keep_their_order(client, clock):
    # isoformat() leaves out microseconds when they are 0, so the two paid_at texts have
    # different lengths; the earlier payment must still come first.
    clock.set(2026, 11, 21, 3, 0, 0, 0)
    _place(client, "First", pay="success")
    clock.set(2026, 11, 21, 3, 0, 0, 500000)
    _place(client, "Second", pay="success")
    assert _names(_queue(client, _login(client))) == ["First", "Second"]


# --- With the real step 12 status changes (F2-N, F2-B) -------------------------------------


def _press(client, headers, order_id, action):
    """Press a step 12 button: start, done, collect or cancel."""
    # Can't make needs a reason since step 22 (RF-N).
    body = {"reason": "OTHER"} if action == "cancel" else None
    res = client.post(f"/staff/orders/{order_id}/{action}", headers=headers, json=body)
    assert res.status_code == 200
    return res


def _statuses(client, headers):
    return [(o["customer_name"], o["status"]) for o in _queue(client, headers).json()["orders"]]


def test_queue_follows_start_done_collect(client, clock):
    headers = _login(client)
    _place(client, "ghost1", pay="success")
    order_id = _queue(client, headers).json()["orders"][0]["id"]
    assert _statuses(client, headers) == [("ghost1", "PAID")]
    _press(client, headers, order_id, "start")
    assert _statuses(client, headers) == [("ghost1", "PREPARING")]
    _press(client, headers, order_id, "done")
    assert _statuses(client, headers) == [("ghost1", "READY")]
    _press(client, headers, order_id, "collect")
    assert _statuses(client, headers) == []


def test_queue_drops_order_after_cant_make(client, clock):
    headers = _login(client)
    clock.set(2026, 11, 21, 3, 0)
    _place(client, "A", pay="success")
    clock.set(2026, 11, 21, 3, 1)
    _place(client, "B", pay="success")
    a_id = _queue(client, headers).json()["orders"][0]["id"]
    _press(client, headers, a_id, "start")
    assert _statuses(client, headers) == [("A", "PREPARING"), ("B", "PAID")]
    _press(client, headers, a_id, "cancel")  # Can't make, while it was being made
    assert _statuses(client, headers) == [("B", "PAID")]


def test_queue_changes_nothing(client, clock):
    _one_order_in_every_status(client, clock)
    headers = _login(client)
    before = _snapshot()
    assert _queue(client, headers).status_code == 200
    assert _queue(client, headers).status_code == 200
    assert _snapshot() == before
