"""Customer order token tests: the token is the only key to an order (EVIDENCE.md F1-A).

The customer page (frontend OrderStatus.jsx) forgets its saved token when the server answers 404
or the order is COLLECTED / CANCELLED. So the server must keep answering, with no login:
  - the right status for the token as the shop moves the order, also after it has finished;
  - 404 for a token it doesn't know (e.g. after the database was recreated), also for near misses.
Each test uses its own temporary SQLite DB via GETA_DB and a fake auth.utc_now()."""
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

import seed as seed_module
from app.staff import auth
from app.core.db import connect
from app.main import app


class FakeClock:
    def __init__(self):
        self.now = datetime(2026, 11, 21, 3, 0, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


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
    res = client.post("/staff/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def _place(client, name="Natt", pay="success"):
    """One Latte Iced order through the customer endpoints. Returns (token, order id)."""
    conn = connect()
    try:
        variant_id = conn.execute(
            "SELECT id FROM menu_variants WHERE menu_item_id = 'latte' "
            "AND temperature = 'ICED' AND size = 'ONE'"
        ).fetchone()["id"]
    finally:
        conn.close()
    res = client.post(
        "/orders",
        json={"customer_name": name, "items": [{"variant_id": variant_id, "quantity": 1}]},
    )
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


def _press(client, staff, order_id, action):
    # Can't make needs a reason since step 22 (RF-N).
    body = {"reason": "OTHER"} if action == "cancel" else None
    res = client.post(f"/staff/orders/{order_id}/{action}", headers=staff, json=body)
    assert res.status_code == 200
    return res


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


# --- Normal ----------------------------------------------------------------------------------

def test_token_shows_each_status_as_the_shop_moves_the_order(client, staff):
    """The same token, with no login, follows the order to the end. COLLECTED is returned (200),
    not 404: that is how the customer page learns the order is finished."""
    token, order_id = _place(client)
    seen = []
    for action in [None, "start", "done", "collect"]:
        if action:
            _press(client, staff, order_id, action)
        res = client.get(f"/orders/{token}")
        assert res.status_code == 200
        assert "customer_token" not in res.json()
        seen.append(res.json()["status"])
    assert seen == ["PAID", "PREPARING", "READY", "COLLECTED"]


def test_token_of_a_cancelled_order_shows_cancelled(client, staff):
    """"Can't make" keeps the order readable: 200 with CANCELLED, so the page can show it."""
    token, order_id = _place(client)
    _press(client, staff, order_id, "cancel")
    res = client.get(f"/orders/{token}")
    assert res.status_code == 200
    assert res.json()["status"] == "CANCELLED"


# --- Rejected --------------------------------------------------------------------------------

def test_token_is_unknown_after_the_database_is_recreated(client, tmp_path, monkeypatch):
    """A token from before the database was deleted and re-seeded -> 404, and nothing is created."""
    token, _ = _place(client)
    assert client.get(f"/orders/{token}").status_code == 200

    monkeypatch.setenv("GETA_DB", str(tmp_path / "recreated.db"))
    seed_module.seed()
    before = _snapshot()
    res = client.get(f"/orders/{token}")
    assert res.status_code == 404
    assert res.json() == {"detail": "Order not found"}
    assert _snapshot() == before == ([], [])


@pytest.mark.parametrize(
    "make_wrong",
    [
        lambda t: t[:-1],         # one character short
        lambda t: t + "x",        # one character too long
        lambda t: t.swapcase(),   # same letters, other case
    ],
    ids=["one-char-short", "one-char-long", "other-case"],
)
def test_near_miss_token_returns_404_and_changes_nothing(client, make_wrong):
    token, _ = _place(client)
    wrong = make_wrong(token)
    assert wrong != token
    before = _snapshot()
    assert client.get(f"/orders/{wrong}").status_code == 404
    assert client.post(f"/orders/{wrong}/pay", json={"result": "success"}).status_code == 404
    assert _snapshot() == before


# --- Boundary / interaction ------------------------------------------------------------------

def test_each_token_shows_only_its_own_order_status(client, staff):
    """Finishing one order doesn't change what another customer's token shows."""
    token_a, id_a = _place(client, name="Aom")
    token_b, _ = _place(client, name="Bee")
    for action in ["start", "done", "collect"]:
        _press(client, staff, id_a, action)

    a = client.get(f"/orders/{token_a}").json()
    b = client.get(f"/orders/{token_b}").json()
    assert (a["customer_name"], a["status"]) == ("Aom", "COLLECTED")
    assert (b["customer_name"], b["status"]) == ("Bee", "PAID")


def test_token_of_a_finished_order_does_not_expire(client, staff, clock):
    """No expiry: 30 days after COLLECTED the token still answers 200 with COLLECTED."""
    token, order_id = _place(client)
    for action in ["start", "done", "collect"]:
        _press(client, staff, order_id, action)

    clock.now = datetime(2026, 12, 21, 3, 0, 0, tzinfo=timezone.utc)
    res = client.get(f"/orders/{token}")
    assert res.status_code == 200
    assert res.json()["status"] == "COLLECTED"
