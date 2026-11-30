"""Staff status change tests: Start, Done, Collected, Can't make (PLAN step 12;
EVIDENCE.md F2-N, F2-R, F2-B status parts, F2-A access).
Agreed with the team (EVIDENCE.md to be updated): Start saves no time; Can't make is allowed
from PAID and PREPARING, not READY; an unknown order id -> 404.
Each test uses its own temporary SQLite DB via GETA_DB and a fake auth.utc_now()."""
import threading
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

import seed as seed_module
from app.staff import auth
from app.core.db import connect
from app.main import app

ACTIONS = ["start", "done", "collect", "cancel"]


class FakeClock:
    def __init__(self):
        self.now = datetime(2026, 11, 21, 3, 0, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def set(self, hour, minute):
        self.now = datetime(2026, 11, 21, hour, minute, tzinfo=timezone.utc)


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


def _place(client, pay=None):
    """Natt's order (Latte Iced x1 + Milk Tea Iced L x2) through the existing customer
    endpoints, optionally paid ("success" / "failure"). Returns the order id."""
    body = {
        "customer_name": "Natt",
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
        return conn.execute("SELECT id FROM orders WHERE customer_token = ?", (token,)).fetchone()["id"]
    finally:
        conn.close()


# How to reach each status: (payment result, staff buttons pressed after it).
_ROUTE = {
    "PENDING_PAYMENT": (None, []),
    "PAYMENT_FAILED": ("failure", []),
    "PAID": ("success", []),
    "PREPARING": ("success", ["start"]),
    "READY": ("success", ["start", "done"]),
    "COLLECTED": ("success", ["start", "done", "collect"]),
    "CANCELLED": ("success", ["cancel"]),
}


def _order_in(client, staff, status):
    pay, actions = _ROUTE[status]
    order_id = _place(client, pay=pay)
    for action in actions:
        assert _press(client, staff, order_id, action).status_code == 200
    assert _row(order_id)["status"] == status
    return order_id


def _press(client, headers, order_id, action):
    # Can't make needs a reason since step 22 (RF-N); the reason doesn't matter for these checks.
    body = {"reason": "OTHER"} if action == "cancel" else None
    return client.post(f"/staff/orders/{order_id}/{action}", headers=headers, json=body)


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


# --- Normal (F2-N) ---------------------------------------------------------------------------

def test_start_done_collected(client, staff, clock):
    """F2-N: PAID -> PREPARING -> READY -> COLLECTED. Start saves no time; Done saves ready_at
    and Collected saves collected_at, both from utc_now()."""
    order_id = _order_in(client, staff, "PAID")
    paid_at = _row(order_id)["paid_at"]

    clock.set(3, 2)
    res = _press(client, staff, order_id, "start")
    assert res.status_code == 200
    assert res.json()["status"] == "PREPARING"
    row = _row(order_id)
    assert row["status"] == "PREPARING"
    assert (row["paid_at"], row["ready_at"], row["collected_at"], row["cancelled_at"]) == (
        paid_at, None, None, None)

    clock.set(3, 5)
    res = _press(client, staff, order_id, "done")
    assert res.status_code == 200
    assert res.json()["status"] == "READY"
    row = _row(order_id)
    assert row["status"] == "READY"
    assert row["ready_at"] == "2026-11-21T03:05:00+00:00"

    clock.set(3, 9)
    res = _press(client, staff, order_id, "collect")
    assert res.status_code == 200
    assert res.json()["status"] == "COLLECTED"
    row = _row(order_id)
    assert row["status"] == "COLLECTED"
    assert row["ready_at"] == "2026-11-21T03:05:00+00:00"
    assert row["collected_at"] == "2026-11-21T03:09:00+00:00"
    assert row["cancelled_at"] is None


# --- Rejected (F2-R) -------------------------------------------------------------------------

@pytest.mark.parametrize(
    "status, action",
    [
        ("PAID", "done"),          # skip a step: PAID -> READY
        ("PAID", "collect"),       # skip two steps: PAID -> COLLECTED
        ("PREPARING", "start"),    # repeat
        ("PREPARING", "collect"),  # skip: PREPARING -> COLLECTED
        ("READY", "start"),        # backwards: READY -> PREPARING
        ("READY", "done"),         # repeat
        ("READY", "cancel"),       # Can't make on a finished drink
    ],
)
def test_wrong_step_rejected_and_nothing_changes(client, staff, status, action):
    """F2-R: only one step forward; READY can't be cancelled. 409 and the DB is unchanged."""
    order_id = _order_in(client, staff, status)
    before = _snapshot()
    res = _press(client, staff, order_id, action)
    assert res.status_code == 409
    assert _snapshot() == before


@pytest.mark.parametrize("status", ["PENDING_PAYMENT", "PAYMENT_FAILED", "COLLECTED", "CANCELLED"])
@pytest.mark.parametrize("action", ACTIONS)
def test_no_button_works_on_unpaid_or_finished_orders(client, staff, status, action):
    """F2-R: any button on PENDING_PAYMENT, PAYMENT_FAILED, COLLECTED or CANCELLED -> 409
    (includes Collected a second time); nothing changes."""
    order_id = _order_in(client, staff, status)
    before = _snapshot()
    assert _press(client, staff, order_id, action).status_code == 409
    assert _snapshot() == before


@pytest.mark.parametrize("action", ACTIONS)
def test_unknown_order_returns_404_and_nothing_changes(client, staff, action):
    _order_in(client, staff, "PAID")
    before = _snapshot()
    res = _press(client, staff, 9999, action)
    assert res.status_code == 404
    assert _snapshot() == before


# --- Boundary / interaction (F2-B) -----------------------------------------------------------

@pytest.mark.parametrize("status", ["PAID", "PREPARING"])
def test_cant_make_on_paid_or_preparing(client, staff, clock, status):
    """F2-B: Can't make on PAID or PREPARING -> CANCELLED with cancelled_at."""
    order_id = _order_in(client, staff, status)
    clock.set(3, 4)
    res = _press(client, staff, order_id, "cancel")
    assert res.status_code == 200
    assert res.json()["status"] == "CANCELLED"
    row = _row(order_id)
    assert row["status"] == "CANCELLED"
    assert row["cancelled_at"] == "2026-11-21T03:04:00+00:00"
    assert row["ready_at"] is None and row["collected_at"] is None


def test_second_tab_pressing_start_is_rejected(client, staff):
    """F2-B: two shop tabs (two sessions) press Start one after the other; the second gets 409
    and nothing changes."""
    other_tab = _login(client)
    order_id = _order_in(client, staff, "PAID")
    assert _press(client, staff, order_id, "start").status_code == 200
    after_first = _snapshot()
    assert _press(client, other_tab, order_id, "start").status_code == 409
    assert _snapshot() == after_first
    assert _row(order_id)["status"] == "PREPARING"

# source .venv/bin/activate
# pytest -v "tests/staff/test_staff_orders.py::test_two_tabs_press_start_at_the_same_moment"
def test_two_tabs_press_start_at_the_same_moment(client, staff):
    """F2-B: two tabs press Start at the same moment (two threads released together):
    exactly one succeeds."""
    other_tab = _login(client)
    order_id = _order_in(client, staff, "PAID")
    barrier = threading.Barrier(2)
    codes = []

    def press(headers):
        tab = TestClient(app)
        barrier.wait()
        codes.append(_press(tab, headers, order_id, "start").status_code)

    threads = [threading.Thread(target=press, args=(h,)) for h in (staff, other_tab)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [200, 409]
    assert _row(order_id)["status"] == "PREPARING"


# --- Access (F2-A) ---------------------------------------------------------------------------

@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("who", ["no token", "made-up token", "logged out"])
def test_buttons_need_staff_login(client, staff, action, who):
    """F2-A: without a valid staff session -> 401 and nothing changes."""
    order_id = _order_in(client, staff, "PAID")
    if who == "no token":
        headers = {}
    elif who == "made-up token":
        headers = {"Authorization": "Bearer not-a-real-token"}
    else:
        headers = _login(client)
        assert client.post("/staff/logout", headers=headers).status_code == 200
    before = _snapshot()
    assert _press(client, headers, order_id, action).status_code == 401
    assert _snapshot() == before
