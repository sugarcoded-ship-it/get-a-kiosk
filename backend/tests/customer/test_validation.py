"""Customer order input rules (validation.py): POST /orders and POST /orders/{token}/pay.

For every rule: accepted, rejected and boundary cases. Each rejection checks the exact status
(VALIDATION_STATUS), the reason in {"detail": ...}, and that nothing was stored.
Each test uses its own temporary SQLite DB via GETA_DB."""
import pytest
from fastapi.testclient import TestClient

import seed as seed_module
from app.staff import auth
from app.core.db import connect
from app.main import app
from app.customer.validation import (
    BODY_REASON, ITEMS_REASON, NAME_REASON, OBJECT_REASON, QUANTITY_REASON, REQUIRED_REASON,
    RESULT_REASON, SWEETNESS_REASON, UNAVAILABLE_VARIANT, VALIDATION_STATUS, VARIANT_REASON,
)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("GETA_DB", str(tmp_path / "test.db"))
    seed_module.seed()
    auth._failed_logins.clear()
    yield TestClient(app)
    auth._failed_logins.clear()


def _variant_id(item_id="latte", temperature="ICED", size="ONE"):
    conn = connect()
    try:
        return conn.execute(
            "SELECT id FROM menu_variants WHERE menu_item_id = ? AND temperature = ? AND size = ?",
            (item_id, temperature, size),
        ).fetchone()["id"]
    finally:
        conn.close()


def _counts():
    conn = connect()
    try:
        return (
            conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM order_items").fetchone()[0],
        )
    finally:
        conn.close()


def _order(**item_fields):
    """A valid one-drink order; item_fields override (or, with value ..., remove) item fields."""
    item = {"variant_id": _variant_id(), "quantity": 1, "sweetness_percent": 50}
    for key, value in item_fields.items():
        if value is ...:
            item.pop(key)
        else:
            item[key] = value
    return {"customer_name": "Natt", "items": [item]}


def _accepted(client, payload):
    before = _counts()
    res = client.post("/orders", json=payload)
    assert res.status_code == 201, res.text
    assert _counts() == (before[0] + 1, before[1] + len(payload["items"]))
    return res.json()


def _rejected(client, detail, **request):
    """POST /orders with json= or content=; must be refused with exactly `detail`, nothing stored."""
    before = _counts()
    res = client.post("/orders", **request)
    assert res.status_code == VALIDATION_STATUS
    assert res.json() == {"detail": detail}
    assert _counts() == before


def test_validation_status_is_400():
    assert VALIDATION_STATUS == 400


# --- customer_name -------------------------------------------------------------------------


@pytest.mark.parametrize("name, stored", [("N", "N"), ("x" * 20, "x" * 20), ("  Natt  ", "Natt"),
                                          (" " * 5 + "x" * 20 + " " * 5, "x" * 20)])
def test_name_accepted_and_trimmed(client, name, stored):
    payload = _order()
    payload["customer_name"] = name
    assert _accepted(client, payload)["customer_name"] == stored


@pytest.mark.parametrize("name", ["x" * 21, "", "   ", 123, None, ["Natt"]])
def test_name_rejected(client, name):
    payload = _order()
    payload["customer_name"] = name
    _rejected(client, f"customer_name: {NAME_REASON}", json=payload)


def test_name_missing(client):
    payload = _order()
    del payload["customer_name"]
    _rejected(client, f"customer_name: {REQUIRED_REASON}", json=payload)


# --- items ---------------------------------------------------------------------------------


def test_one_item_accepted_and_several_accepted(client):
    _accepted(client, _order())
    payload = _order()
    payload["items"].append({"variant_id": _variant_id("milk-tea", "ICED", "L"), "quantity": 2})
    _accepted(client, payload)


@pytest.mark.parametrize("items", [[], {"variant_id": 1, "quantity": 1}, "latte", None])
def test_items_rejected(client, items):
    payload = _order()
    payload["items"] = items
    _rejected(client, f"items: {ITEMS_REASON}", json=payload)


def test_items_missing(client):
    _rejected(client, f"items: {REQUIRED_REASON}", json={"customer_name": "Natt"})


def test_item_not_an_object(client):
    payload = _order()
    payload["items"].append(5)
    _rejected(client, f"items[1]: {OBJECT_REASON}", json=payload)


# --- quantity ------------------------------------------------------------------------------


@pytest.mark.parametrize("quantity", [1, 10])
def test_quantity_boundaries_accepted(client, quantity):
    body = _accepted(client, _order(quantity=quantity))
    assert body["total_baht"] == 40 * quantity


@pytest.mark.parametrize("quantity", [0, 11, -1, "2", 1.0, 2.5, True, False, None, [1]])
def test_quantity_rejected(client, quantity):
    _rejected(client, f"items[0].quantity: {QUANTITY_REASON}", json=_order(quantity=quantity))


def test_quantity_missing(client):
    _rejected(client, f"items[0].quantity: {REQUIRED_REASON}", json=_order(quantity=...))


def test_bad_quantity_in_second_item_names_that_item(client):
    payload = _order()
    payload["items"].append({"variant_id": _variant_id(), "quantity": "2"})
    _rejected(client, f"items[1].quantity: {QUANTITY_REASON}", json=payload)


# --- sweetness_percent ---------------------------------------------------------------------


@pytest.mark.parametrize("sweetness", [0, 25, 50, 100])
def test_sweetness_levels_accepted(client, sweetness):
    _accepted(client, _order(sweetness_percent=sweetness))
    conn = connect()
    try:
        assert conn.execute("SELECT sweetness_percent FROM order_items").fetchone()[0] == sweetness
    finally:
        conn.close()


def test_sweetness_missing_defaults_to_100(client):
    _accepted(client, _order(sweetness_percent=...))
    conn = connect()
    try:
        assert conn.execute("SELECT sweetness_percent FROM order_items").fetchone()[0] == 100
    finally:
        conn.close()


@pytest.mark.parametrize("sweetness", [30, -25, 101, "50", 50.0, True, None])
def test_sweetness_rejected(client, sweetness):
    _rejected(client, f"items[0].sweetness_percent: {SWEETNESS_REASON}",
              json=_order(sweetness_percent=sweetness))


# --- variant_id ----------------------------------------------------------------------------


def test_available_variant_accepted(client):
    _accepted(client, _order())


@pytest.mark.parametrize("variant", ["7", 7.0, True, None])
def test_variant_not_a_strict_integer_rejected(client, variant):
    _rejected(client, f"items[0].variant_id: {VARIANT_REASON}", json=_order(variant_id=variant))


def test_variant_missing(client):
    _rejected(client, f"items[0].variant_id: {REQUIRED_REASON}", json=_order(variant_id=...))


def test_unknown_variant_rejected(client):
    _rejected(client, UNAVAILABLE_VARIANT, json=_order(variant_id=99999))


def test_unavailable_variant_rejected(client):
    """A known variant that is switched off is sold out: 409 (step 18, SO-R), not 400."""
    latte = _variant_id()
    conn = connect()
    try:
        conn.execute("UPDATE menu_variants SET available = 0 WHERE id = ?", (latte,))
        conn.commit()
    finally:
        conn.close()
    before = _counts()
    res = client.post("/orders", json=_order(variant_id=latte))
    assert res.status_code == 409
    assert res.json() == {"detail": "items[0]: Latte is sold out"}
    assert _counts() == before


def test_one_unknown_variant_among_good_stores_nothing(client):
    payload = _order()
    payload["items"].append({"variant_id": 99999, "quantity": 1})
    _rejected(client, UNAVAILABLE_VARIANT, json=payload)


# --- request body --------------------------------------------------------------------------


@pytest.mark.parametrize("content", ["{not json", "[]", '"Natt"', ""])
def test_body_not_a_json_object_rejected(client, content):
    _rejected(client, BODY_REASON, content=content, headers={"Content-Type": "application/json"})


def test_client_prices_still_ignored(client):
    payload = _order(unit_price_baht=1)
    payload["total_baht"] = 1
    assert _accepted(client, payload)["total_baht"] == 40


# --- payment result ------------------------------------------------------------------------


def _place(client):
    res = client.post("/orders", json=_order())
    assert res.status_code == 201
    return res.json()["customer_token"]


def _order_row(token):
    conn = connect()
    try:
        return dict(conn.execute("SELECT * FROM orders WHERE customer_token = ?", (token,)).fetchone())
    finally:
        conn.close()


@pytest.mark.parametrize("result, status", [("success", "PAID"), ("failure", "PAYMENT_FAILED")])
def test_payment_result_accepted(client, result, status):
    token = _place(client)
    res = client.post(f"/orders/{token}/pay", json={"result": result})
    assert res.status_code == 200
    assert res.json()["status"] == status


@pytest.mark.parametrize("result", ["maybe", "SUCCESS", " success", "", 1, True, None, ["success"]])
def test_payment_result_rejected_and_order_unchanged(client, result):
    token = _place(client)
    before = _order_row(token), _counts()
    res = client.post(f"/orders/{token}/pay", json={"result": result})
    assert res.status_code == VALIDATION_STATUS
    assert res.json() == {"detail": f"result: {RESULT_REASON}"}
    assert (_order_row(token), _counts()) == before


def test_payment_result_missing(client):
    token = _place(client)
    before = _order_row(token)
    res = client.post(f"/orders/{token}/pay", json={})
    assert res.status_code == VALIDATION_STATUS
    assert res.json() == {"detail": f"result: {REQUIRED_REASON}"}
    assert _order_row(token) == before


def test_payment_body_not_json_rejected(client):
    token = _place(client)
    before = _order_row(token)
    res = client.post(f"/orders/{token}/pay", content="{",
                      headers={"Content-Type": "application/json"})
    assert res.status_code == VALIDATION_STATUS
    assert res.json() == {"detail": BODY_REASON}
    assert _order_row(token) == before


# --- scope: other routers keep FastAPI's default ------------------------------------------


def test_staff_login_bad_body_still_422(client):
    """The route class is only on the orders router; staff/auth behaviour is unchanged."""
    res = client.post("/staff/login", json={"username": "admin"})
    assert res.status_code == 422
    assert isinstance(res.json()["detail"], list)
