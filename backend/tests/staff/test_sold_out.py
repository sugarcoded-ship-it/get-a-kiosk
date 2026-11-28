"""Sold-out switch tests (PLAN step 18; EVIDENCE.md SO-N, SO-R, SO-B, SO-A).

GET /staff/menu and PATCH /staff/menu/{drink_id} (staff only), the `available` fields in
GET /menu, and the 409 on POST /orders and POST /orders/{token}/pay for a sold-out drink.
Each test uses its own temporary SQLite DB via GETA_DB and a fake auth.utc_now()."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import seed as seed_module
from app.core.db import connect
from app.customer.validation import UNAVAILABLE_VARIANT
from app.main import app
from app.staff import auth

LATTE_SOLD_OUT = "items[0]: Latte is sold out"


class FakeClock:
    def __init__(self):
        # 10:00 Bangkok on 21 Nov 2026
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
    return _login(client)


def _login(client):
    res = client.post("/staff/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


# --- helpers -------------------------------------------------------------------------------


def _variant_id(item_id, temperature, size):
    conn = connect()
    try:
        return conn.execute(
            "SELECT id FROM menu_variants WHERE menu_item_id = ? AND temperature = ? AND size = ?",
            (item_id, temperature, size),
        ).fetchone()["id"]
    finally:
        conn.close()


def _latte_iced():
    return {"variant_id": _variant_id("latte", "ICED", "ONE"), "quantity": 1, "sweetness_percent": 50}


def _milk_tea_l():
    return {"variant_id": _variant_id("milk-tea", "ICED", "L"), "quantity": 2, "sweetness_percent": 25}


def _natt_order(latte_second=False):
    items = [_milk_tea_l(), _latte_iced()] if latte_second else [_latte_iced(), _milk_tea_l()]
    return {"customer_name": "Natt", "items": items}


def _place(client, pay=None, order=None):
    """Create an order (Natt's by default), optionally pay it. Returns its customer_token."""
    res = client.post("/orders", json=order or _natt_order())
    assert res.status_code == 201, res.text
    token = res.json()["customer_token"]
    if pay:
        assert client.post(f"/orders/{token}/pay", json={"result": pay}).status_code == 200
    return token


def _variants():
    """Every variant as {id: (menu_item_id, price_baht, available)}."""
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT id, menu_item_id, price_baht, available FROM menu_variants"
        ).fetchall()
        return {r["id"]: (r["menu_item_id"], r["price_baht"], r["available"]) for r in rows}
    finally:
        conn.close()


def _orders():
    """Every order and order item row, to check that nothing changed."""
    conn = connect()
    try:
        return (
            [tuple(r) for r in conn.execute("SELECT * FROM orders ORDER BY id").fetchall()],
            [tuple(r) for r in conn.execute("SELECT * FROM order_items ORDER BY id").fetchall()],
        )
    finally:
        conn.close()


def _order_row(token):
    conn = connect()
    try:
        return dict(
            conn.execute("SELECT * FROM orders WHERE customer_token = ?", (token,)).fetchone()
        )
    finally:
        conn.close()


def _order_id(token):
    return _order_row(token)["id"]


def _switch(client, staff, drink_id, available):
    return client.patch(f"/staff/menu/{drink_id}", json={"available": available}, headers=staff)


def _sold_out(client, staff, drink_id="latte"):
    res = _switch(client, staff, drink_id, False)
    assert res.status_code == 200, res.text
    return res.json()


def _menu_drink(menu, drink_id):
    return next(d for d in menu if d["id"] == drink_id)


# --- SO-N: normal case -----------------------------------------------------------------------


def test_switch_off_sets_every_variant_of_the_drink_and_nothing_else(client, staff):
    before = _variants()
    res = _switch(client, staff, "latte", False)
    assert res.status_code == 200
    assert res.json() == {
        "id": "latte", "name": "Latte", "available": False, "paid_orders_affected": 0,
    }
    after = _variants()
    for vid, (item, price, available) in before.items():
        if item == "latte":
            assert after[vid] == (item, price, 0)
        else:
            assert after[vid] == (item, price, available)
    assert sum(1 for item, _, _ in after.values() if item == "latte") == 2


def test_menus_still_list_a_sold_out_drink_with_available_false(client, staff):
    _sold_out(client, staff)

    public = client.get("/menu").json()
    assert len(public) == 45
    latte = _menu_drink(public, "latte")
    assert latte["available"] is False
    assert {(v["temperature"], v["price_baht"], v["available"]) for v in latte["variants"]} == {
        ("HOT", 35, False), ("ICED", 40, False),
    }
    milk_tea = _menu_drink(public, "milk-tea")
    assert milk_tea["available"] is True
    assert all(v["available"] is True for v in milk_tea["variants"])

    res = client.get("/staff/menu", headers=staff)
    assert res.status_code == 200
    drinks = res.json()["drinks"]
    assert len(drinks) == 45
    keys = [(d["category"], d["name"]) for d in drinks]
    assert keys == sorted(keys)
    staff_latte = _menu_drink(drinks, "latte")
    assert staff_latte["available"] is False
    assert {(v["temperature"], v["price_baht"], v["available"]) for v in staff_latte["variants"]} == {
        ("HOT", 35, False), ("ICED", 40, False),
    }


def test_switch_back_on_allows_ordering_and_paying_again(client, staff):
    _sold_out(client, staff)
    assert client.post("/orders", json=_natt_order()).status_code == 409

    res = _switch(client, staff, "latte", True)
    assert res.status_code == 200
    assert res.json()["available"] is True
    assert all(a == 1 for item, _, a in _variants().values() if item == "latte")

    res = client.post("/orders", json=_natt_order())
    assert res.status_code == 201
    assert res.json()["total_baht"] == 100
    token = res.json()["customer_token"]
    paid = client.post(f"/orders/{token}/pay", json={"result": "success"})
    assert paid.status_code == 200
    assert paid.json()["status"] == "PAID"
    assert paid.json()["queue_number"] == 1


# --- SO-R: rejected action -------------------------------------------------------------------


@pytest.mark.parametrize("latte_second, detail", [
    (False, "items[0]: Latte is sold out"),
    (True, "items[1]: Latte is sold out"),
])
def test_order_with_sold_out_drink_409_and_nothing_stored(client, staff, latte_second, detail):
    _sold_out(client, staff)
    before = _orders()
    res = client.post("/orders", json=_natt_order(latte_second=latte_second))
    assert res.status_code == 409
    assert res.json() == {"detail": detail}
    assert _orders() == before == ([], [])


@pytest.mark.parametrize("start", [None, "failure"])  # PENDING_PAYMENT, PAYMENT_FAILED
@pytest.mark.parametrize("result", ["success", "failure"])
def test_paying_after_drink_went_sold_out_409_and_order_unchanged(client, staff, start, result):
    token = _place(client, pay=start)
    other = _place(client, order={"customer_name": "Ann", "items": [_milk_tea_l()]})
    _sold_out(client, staff)
    before = _orders()

    res = client.post(f"/orders/{token}/pay", json={"result": result})
    assert res.status_code == 409
    assert res.json() == {"detail": LATTE_SOLD_OUT}
    assert _orders() == before
    row = _order_row(token)
    assert row["status"] == ("PENDING_PAYMENT" if start is None else "PAYMENT_FAILED")
    assert row["queue_number"] is None and row["queue_date"] is None and row["paid_at"] is None

    # An order without the sold-out drink can still be paid.
    assert client.post(f"/orders/{other}/pay", json={"result": "success"}).json()["status"] == "PAID"


def test_paying_names_the_position_of_the_sold_out_drink(client, staff):
    token = _place(client, order=_natt_order(latte_second=True))
    _sold_out(client, staff)
    res = client.post(f"/orders/{token}/pay", json={"result": "success"})
    assert res.status_code == 409
    assert res.json() == {"detail": "items[1]: Latte is sold out"}


def test_unknown_variant_still_400_and_checked_before_sold_out(client, staff):
    _sold_out(client, staff)
    unknown = {"variant_id": 99999, "quantity": 1}
    for items in ([unknown], [_latte_iced(), unknown]):
        res = client.post("/orders", json={"customer_name": "Natt", "items": items})
        assert res.status_code == 400
        assert res.json() == {"detail": UNAVAILABLE_VARIANT}
    assert _orders() == ([], [])


def test_unknown_drink_404_and_nothing_changes(client, staff):
    before = _variants()
    res = _switch(client, staff, "ghost-drink", False)
    assert res.status_code == 404
    assert res.json() == {"detail": "Drink not found"}
    assert _variants() == before


# --- SO-B: boundary / interaction ------------------------------------------------------------


def test_switching_off_twice_is_fine(client, staff):
    first = _sold_out(client, staff)
    after_first = _variants()
    second = _sold_out(client, staff)
    assert first == second
    assert _variants() == after_first


@pytest.mark.parametrize("request_kwargs, detail", [
    ({"json": {}}, "available: is required"),
    ({"json": {"availble": False}}, "available: is required"),
    ({"json": {"available": 1}}, "available: must be true or false"),
    ({"json": {"available": 0}}, "available: must be true or false"),
    ({"json": {"available": "true"}}, "available: must be true or false"),
    ({"json": {"available": "false"}}, "available: must be true or false"),
    ({"json": {"available": None}}, "available: must be true or false"),
    ({"json": []}, "request body must be a JSON object"),
    ({"json": False}, "request body must be a JSON object"),
    ({"content": "{not json", "headers": {"Content-Type": "application/json"}},
     "request body must be a JSON object"),
], ids=["empty", "misspelled", "1", "0", "str-true", "str-false", "null", "list", "bare-false",
        "broken-json"])
def test_invalid_body_400_and_nothing_changes(client, staff, request_kwargs, detail):
    before = _variants()
    headers = {**staff, **request_kwargs.pop("headers", {})}
    res = client.patch("/staff/menu/latte", headers=headers, **request_kwargs)
    assert res.status_code == 400
    assert res.json() == {"detail": detail}
    assert _variants() == before


def _staff_action(client, staff, token, action):
    res = client.post(f"/staff/orders/{_order_id(token)}/{action}", headers=staff)
    assert res.status_code == 200, res.text


def test_paid_orders_are_not_changed_and_can_still_move(client, staff):
    paid = _place(client, pay="success")
    preparing = _place(client, pay="success")
    _staff_action(client, staff, preparing, "start")
    ready = _place(client, pay="success")
    _staff_action(client, staff, ready, "start")
    _staff_action(client, staff, ready, "done")
    before = _orders()

    _sold_out(client, staff)
    assert _orders() == before
    queue_ids = [o["id"] for o in client.get("/staff/queue", headers=staff).json()["orders"]]
    assert queue_ids == [_order_id(paid), _order_id(preparing), _order_id(ready)]

    _staff_action(client, staff, paid, "start")
    _staff_action(client, staff, preparing, "done")
    _staff_action(client, staff, ready, "collect")
    assert [_order_row(t)["status"] for t in (paid, preparing, ready)] == [
        "PREPARING", "READY", "COLLECTED",
    ]


def test_paying_an_already_paid_order_again_still_200(client, staff):
    token = _place(client, pay="success")
    _sold_out(client, staff)
    before = _orders()
    res = client.post(f"/orders/{token}/pay", json={"result": "success"})
    assert res.status_code == 200
    assert res.json()["status"] == "PAID"
    assert res.json()["queue_number"] == 1
    assert _orders() == before


def test_paid_orders_affected_counts_todays_paid_and_preparing_with_the_drink(
    client, staff, clock
):
    # Yesterday (Bangkok): 20 Nov 23:00 Bangkok = 16:00Z
    clock.now = datetime(2026, 11, 20, 16, 0, tzinfo=timezone.utc)
    _place(client, pay="success")
    # Today, 21 Nov
    clock.now = datetime(2026, 11, 21, 3, 0, tzinfo=timezone.utc)
    _place(client, pay="success")                                    # PAID, Latte
    preparing = _place(client, pay="success")                        # PREPARING, Latte
    _staff_action(client, staff, preparing, "start")
    ready = _place(client, pay="success")                            # READY, Latte
    _staff_action(client, staff, ready, "start")
    _staff_action(client, staff, ready, "done")
    _place(client, pay="success", order={"customer_name": "Ann", "items": [_milk_tea_l()]})
    _place(client)                                                   # unpaid, Latte

    assert _sold_out(client, staff)["paid_orders_affected"] == 2


def test_one_variant_off_in_the_database(client, staff):
    iced = _variant_id("latte", "ICED", "ONE")
    conn = connect()
    try:
        conn.execute("UPDATE menu_variants SET available = 0 WHERE id = ?", (iced,))
        conn.commit()
    finally:
        conn.close()

    latte = _menu_drink(client.get("/menu").json(), "latte")
    assert latte["available"] is True
    assert {v["id"]: v["available"] for v in latte["variants"]}[iced] is False

    res = client.post("/orders", json=_natt_order())
    assert res.status_code == 409
    assert res.json() == {"detail": LATTE_SOLD_OUT}
    hot = {"variant_id": _variant_id("latte", "HOT", "ONE"), "quantity": 1}
    assert client.post("/orders", json={"customer_name": "Natt", "items": [hot]}).status_code == 201


# --- SO-A: access ----------------------------------------------------------------------------


def _bad_headers(client, clock, kind):
    if kind == "none":
        return {}
    if kind == "made-up":
        return {"Authorization": "Bearer not-a-real-token"}
    if kind == "customer-token":
        return {"Authorization": f"Bearer {_place(client)}"}
    if kind == "expired":
        headers = _login(client)
        clock.now = clock.now + timedelta(hours=8)
        return headers
    if kind == "logged-out":
        headers = _login(client)
        assert client.post("/staff/logout", headers=headers).status_code == 200
        return headers
    raise AssertionError(kind)


@pytest.mark.parametrize("kind", ["none", "made-up", "customer-token", "expired", "logged-out"])
def test_staff_menu_needs_login(client, clock, kind):
    headers = _bad_headers(client, clock, kind)
    before = _variants()
    assert client.get("/staff/menu", headers=headers).status_code == 401
    for body in ({"available": False}, {"available": 1}, {}):
        res = client.patch("/staff/menu/latte", json=body, headers=headers)
        assert res.status_code == 401
    assert _variants() == before


def test_expired_session_works_one_second_before_8_hours(client, clock):
    headers = _login(client)
    clock.now = clock.now + timedelta(hours=8) - timedelta(seconds=1)
    assert client.get("/staff/menu", headers=headers).status_code == 200


def test_public_menu_needs_no_login(client):
    res = client.get("/menu")
    assert res.status_code == 200
    latte = _menu_drink(res.json(), "latte")
    assert latte["available"] is True
    assert all(v["available"] is True for v in latte["variants"])
