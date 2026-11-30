"""Staff order history tests: GET /staff/orders (PLAN step 11 history part;
EVIDENCE.md F2-B history, F2-A access). Each test uses its own temporary SQLite DB via GETA_DB
and a fake auth.utc_now(), so no test waits on the real clock."""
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

    def set(self, year, month, day, hour, minute):
        self.now = datetime(year, month, day, hour, minute, tzinfo=timezone.utc)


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
        assert client.post(f"/orders/{token}/pay", json={"result": pay}).status_code == 200
    return token


def _set_status(token, status):
    """Staff status changes belong to another step, so tests set later states directly."""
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


def _one_day_in_every_status(client, clock):
    """Seven orders on Bangkok 21 Nov 2026, one per status, created a minute apart.
    Returns {status: customer_name}."""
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


def _history(client, headers, **params):
    return client.get("/staff/orders", params=params, headers=headers)


# --- Access (F2-A) -------------------------------------------------------------------------


def test_no_token_401_and_nothing_changes(client, clock):
    _one_day_in_every_status(client, clock)
    before = _snapshot()
    res = client.get("/staff/orders", params={"date": "2026-11-21"})
    assert res.status_code == 401
    assert _snapshot() == before


def test_customer_token_401_and_nothing_changes(client, clock):
    token = _place(client, "Natt", pay="success")
    before = _snapshot()
    res = _history(client, {"Authorization": f"Bearer {token}"}, date="2026-11-21")
    assert res.status_code == 401
    assert _snapshot() == before


def test_expired_session_401(client, clock):
    headers = _login(client)
    _place(client, "Natt")
    before = _snapshot()
    # Boundary: one second before the 8 h expiry still works, the exact moment does not.
    clock.now = clock.now + auth.SESSION_LIFETIME - timedelta(seconds=1)
    assert _history(client, headers, date="2026-11-21").status_code == 200
    clock.now += timedelta(seconds=1)
    assert _history(client, headers, date="2026-11-21").status_code == 401
    assert _snapshot() == before


def test_logged_out_token_401(client, clock):
    headers = _login(client)
    client.post("/staff/logout", headers=headers)
    assert _history(client, headers, date="2026-11-21").status_code == 401


# --- Normal case (F2-B history) ------------------------------------------------------------


def test_all_states_newest_first(client, clock):
    names = _one_day_in_every_status(client, clock)
    headers = _login(client)
    res = _history(client, headers, date="2026-11-21")
    assert res.status_code == 200
    body = res.json()
    assert body["date"] == "2026-11-21"
    orders = body["orders"]
    # Created one minute apart in ALL_STATUSES order, so newest first is the reverse.
    assert [o["status"] for o in orders] == list(reversed(ALL_STATUSES))
    assert [o["customer_name"] for o in orders] == [names[s] for s in reversed(ALL_STATUSES)]
    created = [o["created_at"] for o in orders]
    assert created == sorted(created, reverse=True)


def test_order_fields_and_items(client, clock):
    clock.set(2026, 11, 21, 3, 0)
    _place(client, "Natt", pay="success")
    _place(client, "Fail", pay="failure")
    headers = _login(client)
    orders = _history(client, headers, date="2026-11-21").json()["orders"]
    by_name = {o["customer_name"]: o for o in orders}

    paid = by_name["Natt"]
    assert set(paid) == {
        "id", "queue_date", "queue_number", "customer_name", "status", "total_baht", "created_at",
        "paid_at", "ready_at", "collected_at", "cancelled_at", "cancel_reason", "refund_status",
        "refunded_at", "items",
    }
    assert paid["status"] == "PAID"
    assert paid["queue_number"] == 1
    assert paid["queue_date"] == "2026-11-21"
    assert paid["total_baht"] == 100
    assert paid["paid_at"] is not None
    assert paid["ready_at"] is None and paid["collected_at"] is None and paid["cancelled_at"] is None
    assert paid["items"] == [
        {"name": "Latte", "temperature": "ICED", "size": "ONE", "sweetness_percent": 50,
         "quantity": 1, "line_total_baht": 40},
        {"name": "Milk Tea", "temperature": "ICED", "size": "L", "sweetness_percent": 25,
         "quantity": 2, "line_total_baht": 60},
    ]

    failed = by_name["Fail"]
    assert failed["status"] == "PAYMENT_FAILED"
    assert failed["queue_number"] is None and failed["paid_at"] is None
    assert failed["queue_date"] is None
    assert len(failed["items"]) == 2


def test_empty_day_returns_empty_list(client, clock):
    _one_day_in_every_status(client, clock)
    headers = _login(client)
    res = _history(client, headers, date="2026-11-25")
    assert res.status_code == 200
    assert res.json()["orders"] == []


def test_default_date_is_today_in_bangkok(client, clock):
    # 17:30Z on 20 Nov is already 00:30 on 21 Nov in Bangkok.
    clock.set(2026, 11, 20, 16, 59)
    _place(client, "Yesterday")
    clock.set(2026, 11, 20, 17, 30)
    _place(client, "Today")
    headers = _login(client)
    body = _history(client, headers).json()
    assert body["date"] == "2026-11-21"
    assert [o["customer_name"] for o in body["orders"]] == ["Today"]


# --- Status filter -------------------------------------------------------------------------


@pytest.mark.parametrize("status", ALL_STATUSES)
def test_status_filter(client, clock, status):
    names = _one_day_in_every_status(client, clock)
    headers = _login(client)
    res = _history(client, headers, date="2026-11-21", status=status)
    assert res.status_code == 200
    orders = res.json()["orders"]
    assert [(o["status"], o["customer_name"]) for o in orders] == [(status, names[status])]


# --- Rejected input ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "params",
    [
        {"date": "21-11-2026"},
        {"date": "2026/11/21"},
        {"date": "20261121"},
        {"date": "2026-11-31"},   # not a real day
        {"date": "2026-13-01"},
        {"date": "2026-1-5"},
        {"date": ""},
        {"date": "today"},
        {"status": "DONE"},
        {"status": "paid"},       # status names are exact
        {"status": ""},
        {"date": "2026-11-21", "status": "UNKNOWN"},
    ],
)
def test_invalid_date_or_status_400_and_nothing_changes(client, clock, params):
    _one_day_in_every_status(client, clock)
    headers = _login(client)
    before = _snapshot()
    res = _history(client, headers, **params)
    assert res.status_code == 400
    assert _snapshot() == before


def test_leap_day_accepted(client, clock):
    """Boundary: a real-but-unusual date is accepted (and simply has no orders)."""
    headers = _login(client)
    res = _history(client, headers, date="2028-02-29")
    assert res.status_code == 200
    assert res.json()["orders"] == []


# --- Bangkok midnight boundary -------------------------------------------------------------


def test_bangkok_midnight_boundary(client, clock):
    times = {
        "Before": (2026, 11, 19, 16, 59),  # 19 Nov 23:59 Bangkok -> 19 Nov
        "Start": (2026, 11, 19, 17, 0),    # 20 Nov 00:00 Bangkok -> 20 Nov (first moment)
        "Late": (2026, 11, 20, 16, 59),    # 20 Nov 23:59 Bangkok -> 20 Nov
        "Next": (2026, 11, 20, 17, 0),     # 21 Nov 00:00 Bangkok -> 21 Nov
        "After": (2026, 11, 20, 17, 30),   # 21 Nov 00:30 Bangkok -> 21 Nov
    }
    for name, when in times.items():
        clock.set(*when)
        _place(client, name)
    clock.set(2026, 11, 21, 3, 0)
    headers = _login(client)

    def names(day):
        return [o["customer_name"] for o in _history(client, headers, date=day).json()["orders"]]

    assert names("2026-11-19") == ["Before"]
    assert names("2026-11-20") == ["Late", "Start"]
    assert names("2026-11-21") == ["After", "Next"]


def test_microsecond_timestamps_still_match_the_day(client, clock):
    """created_at may include microseconds; the day match must still work."""
    clock.now = datetime(2026, 11, 20, 16, 59, 59, 999999, tzinfo=timezone.utc)
    _place(client, "Last")
    clock.now = datetime(2026, 11, 20, 17, 0, 0, 1, tzinfo=timezone.utc)
    _place(client, "First")
    clock.set(2026, 11, 21, 3, 0)
    headers = _login(client)
    assert [o["customer_name"] for o in _history(client, headers, date="2026-11-20").json()["orders"]] == ["Last"]
    assert [o["customer_name"] for o in _history(client, headers, date="2026-11-21").json()["orders"]] == ["First"]


# --- Business day: queue_date for paid orders, created_at otherwise -------------------------


def _set_time(clock, *args):
    clock.now = datetime(*args, tzinfo=timezone.utc)


def _names(client, headers, day, **params):
    res = _history(client, headers, date=day, **params)
    assert res.status_code == 200
    return [o["customer_name"] for o in res.json()["orders"]]


def test_paid_across_midnight_listed_on_new_day(client, clock):
    """Created 23:59:50 and paid 00:00:10 Bangkok -> queue #1 of the new day, listed on that day."""
    _set_time(clock, 2026, 11, 20, 16, 59, 50)  # 20 Nov 23:59:50 Bangkok
    token = _place(client, "Late")
    _set_time(clock, 2026, 11, 20, 17, 0, 10)   # 21 Nov 00:00:10 Bangkok
    assert client.post(f"/orders/{token}/pay", json={"result": "success"}).status_code == 200
    headers = _login(client)

    assert _names(client, headers, "2026-11-20") == []
    orders = _history(client, headers, date="2026-11-21").json()["orders"]
    assert [(o["customer_name"], o["queue_date"], o["queue_number"]) for o in orders] == [
        ("Late", "2026-11-21", 1),
    ]


def test_unpaid_order_stays_on_created_day(client, clock):
    _set_time(clock, 2026, 11, 20, 16, 59, 50)  # 20 Nov 23:59:50 Bangkok
    _place(client, "Unpaid")
    _set_time(clock, 2026, 11, 20, 17, 0, 10)   # now past midnight
    headers = _login(client)
    assert _names(client, headers, "2026-11-20") == ["Unpaid"]
    assert _names(client, headers, "2026-11-21") == []


def test_payment_failed_order_uses_created_day(client, clock):
    _set_time(clock, 2026, 11, 20, 16, 59, 50)  # created 20 Nov 23:59:50 Bangkok
    token = _place(client, "Failed")
    _set_time(clock, 2026, 11, 20, 17, 0, 10)   # payment fails at 21 Nov 00:00:10 Bangkok
    assert client.post(f"/orders/{token}/pay", json={"result": "failure"}).status_code == 200
    headers = _login(client)
    assert _names(client, headers, "2026-11-20") == ["Failed"]
    assert _names(client, headers, "2026-11-21") == []


def test_status_filter_uses_business_day(client, clock):
    _set_time(clock, 2026, 11, 20, 16, 59, 50)  # all created 20 Nov 23:59:50 Bangkok
    paid = _place(client, "Paid")
    _place(client, "Pending")
    failed = _place(client, "Failed")
    _set_time(clock, 2026, 11, 20, 17, 0, 10)   # 21 Nov 00:00:10 Bangkok
    assert client.post(f"/orders/{paid}/pay", json={"result": "success"}).status_code == 200
    assert client.post(f"/orders/{failed}/pay", json={"result": "failure"}).status_code == 200
    headers = _login(client)

    assert _names(client, headers, "2026-11-21", status="PAID") == ["Paid"]
    assert _names(client, headers, "2026-11-20", status="PAID") == []
    assert _names(client, headers, "2026-11-20", status="PENDING_PAYMENT") == ["Pending"]
    assert _names(client, headers, "2026-11-20", status="PAYMENT_FAILED") == ["Failed"]
    assert _names(client, headers, "2026-11-21", status="PENDING_PAYMENT") == []


# --- No customer_token, read-only ----------------------------------------------------------


def test_customer_token_never_in_response(client, clock):
    _one_day_in_every_status(client, clock)
    conn = connect()
    try:
        tokens = [r[0] for r in conn.execute("SELECT customer_token FROM orders")]
    finally:
        conn.close()
    headers = _login(client)
    for params in ({"date": "2026-11-21"}, {}, *({"date": "2026-11-21", "status": s} for s in ALL_STATUSES)):
        res = _history(client, headers, **params)
        assert res.status_code == 200
        assert "customer_token" not in res.text
        for token in tokens:
            assert token not in res.text


def test_history_changes_nothing(client, clock):
    _one_day_in_every_status(client, clock)
    headers = _login(client)
    before = _snapshot()
    for params in ({"date": "2026-11-21"}, {}, {"date": "2026-11-21", "status": "PAID"}):
        assert _history(client, headers, **params).status_code == 200
    assert _snapshot() == before
