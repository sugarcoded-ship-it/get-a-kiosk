"""Create-order tests (PLAN step 8; EVIDENCE.md F1-N, F1-R, F1-B, F1-A create part).
Each test uses its own temporary SQLite DB via GETA_DB. Only order creation is covered here;
payment, queue numbers and viewing an order come in later steps."""
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

import seed as seed_module
from app.staff import auth
from app.core.db import connect
from app.main import app

# Find the Latte Iced id
#
# sqlite3 geta.db "SELECT id, price_baht FROM menu_variants WHERE menu_item_id='americano' AND temperature='ICED';"
#
# Example output: 12|40. Note the first number; that's the id.
# Send the order with a fake price. Replace 12 with your id:
#
# curl -s -X POST http://localhost:8000/orders -H "Content-Type: application/json" -d '{"customer_name":"Hacker","total_baht":1,"items":[{"variant_id":12,"quantity":1,"price_baht":1,"unit_price_baht":1}]}'
#
# Check the answer. It should end with:
# "total_baht":40}
# You sent 1 baht and the server saved 40.

@pytest.fixture
def client(tmp_path, monkeypatch):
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


def _counts():
    conn = connect()
    try:
        return (
            conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM order_items").fetchone()[0],
        )
    finally:
        conn.close()


def _natt_order():
    latte = _variant_id("latte", "ICED", "ONE")
    tea = _variant_id("milk-tea", "ICED", "L")
    return {
        "customer_name": "Natt",
        "items": [
            {"variant_id": latte, "quantity": 1, "sweetness_percent": 50},
            {"variant_id": tea, "quantity": 2, "sweetness_percent": 25},
        ],
    }


def test_create_order_without_login(client):
    """F1-N / F1-A: no login; PENDING_PAYMENT, total 40 + 2 x 30 = 100, no queue number."""
    res = client.post("/orders", json=_natt_order())
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "PENDING_PAYMENT"
    assert body["total_baht"] == 100
    assert body["customer_name"] == "Natt"
    assert len(body["customer_token"]) >= 16

    conn = connect()
    try:
        order = conn.execute("SELECT * FROM orders").fetchone()
        items = conn.execute("SELECT * FROM order_items ORDER BY id").fetchall()
    finally:
        conn.close()
    assert order["customer_token"] == body["customer_token"]
    assert order["queue_number"] is None and order["queue_date"] is None
    assert [(i["quantity"], i["sweetness_percent"], i["line_total_baht"]) for i in items] == [
        (1, 50, 40),
        (2, 25, 60),
    ]


def test_each_order_gets_a_different_token(client):
    first = client.post("/orders", json=_natt_order()).json()["customer_token"]
    second = client.post("/orders", json=_natt_order()).json()["customer_token"]
    assert first != second


def test_created_at_uses_utc_now(client, monkeypatch):
    monkeypatch.setattr(auth, "utc_now", lambda: datetime(2026, 11, 20, 1, 2, 3, tzinfo=timezone.utc))
    client.post("/orders", json=_natt_order())
    conn = connect()
    try:
        created = conn.execute("SELECT created_at FROM orders").fetchone()["created_at"]
    finally:
        conn.close()
    assert created == "2026-11-20T01:02:03+00:00"


def _bad_variants(client):
    latte = _variant_id("latte", "ICED", "ONE")
    conn = connect()
    try:
        conn.execute("UPDATE menu_variants SET available = 0 WHERE id = ?", (latte,))
        conn.commit()
    finally:
        conn.close()
    return latte


@pytest.mark.parametrize(
    "case",
    [
        "name-empty",
        "name-whitespace",
        "name-21-chars",
        "quantity-0",
        "quantity-11",
        "sweetness-30",
        "no-items",
        "unknown-variant",
        "unavailable-variant",
        "one-bad-item-among-good",
    ],
)
def test_invalid_order_rejected_and_nothing_stored(client, case):
    """F1-R: 4xx, and orders / order_items row counts are unchanged."""
    payload = _natt_order()
    good = payload["items"][0]
    if case == "name-empty":
        payload["customer_name"] = ""
    elif case == "name-whitespace":
        payload["customer_name"] = "   "
    elif case == "name-21-chars":
        payload["customer_name"] = "x" * 21
    elif case == "quantity-0":
        good["quantity"] = 0
    elif case == "quantity-11":
        good["quantity"] = 11
    elif case == "sweetness-30":
        good["sweetness_percent"] = 30
    elif case == "no-items":
        payload["items"] = []
    elif case == "unknown-variant":
        good["variant_id"] = 99999
    elif case == "unavailable-variant":
        good["variant_id"] = _bad_variants(client)
    elif case == "one-bad-item-among-good":
        payload["items"][1]["variant_id"] = 99999

    before = _counts()
    res = client.post("/orders", json=payload)
    assert 400 <= res.status_code < 500
    assert _counts() == before == (0, 0)


def test_client_sent_prices_are_ignored(client):
    """F1-B: a Latte sent as 1 baht, and a fake total, still total 100 from menu prices."""
    payload = _natt_order()
    payload["total_baht"] = 1
    payload["items"][0]["unit_price_baht"] = 1
    payload["items"][0]["price_baht"] = 1
    res = client.post("/orders", json=payload)
    assert res.status_code == 201
    assert res.json()["total_baht"] == 100
    conn = connect()
    try:
        row = conn.execute("SELECT total_baht FROM orders").fetchone()
        prices = [r[0] for r in conn.execute("SELECT unit_price_baht FROM order_items ORDER BY id")]
    finally:
        conn.close()
    assert row["total_baht"] == 100
    assert prices == [40, 30]


def test_boundary_values_accepted(client):
    """F1-B: 20-character name, quantity 10, name trimmed ("  Natt  " -> "Natt")."""
    latte = _variant_id("latte", "ICED", "ONE")
    res = client.post(
        "/orders",
        json={"customer_name": "x" * 20, "items": [{"variant_id": latte, "quantity": 10}]},
    )
    assert res.status_code == 201
    assert res.json()["total_baht"] == 400

    res = client.post(
        "/orders",
        json={"customer_name": "  Natt  ", "items": [{"variant_id": latte, "quantity": 1}]},
    )
    assert res.status_code == 201
    assert res.json()["customer_name"] == "Natt"
    conn = connect()
    try:
        names = [r[0] for r in conn.execute("SELECT customer_name FROM orders ORDER BY id")]
    finally:
        conn.close()
    assert names == ["x" * 20, "Natt"]


def test_default_sweetness_is_100(client):
    latte = _variant_id("latte", "ICED", "ONE")
    client.post("/orders", json={"customer_name": "A", "items": [{"variant_id": latte, "quantity": 1}]})
    conn = connect()
    try:
        assert conn.execute("SELECT sweetness_percent FROM order_items").fetchone()[0] == 100
    finally:
        conn.close()


def test_view_own_order_without_login(client):
    """F1-A: the token shows that order's details (name, items, total), no login needed."""
    token = client.post("/orders", json=_natt_order()).json()["customer_token"]
    res = client.get(f"/orders/{token}")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "PENDING_PAYMENT"
    assert body["customer_name"] == "Natt"
    assert body["total_baht"] == 100
    assert body["queue_number"] is None
    assert [(i["name"], i["quantity"], i["sweetness_percent"], i["line_total_baht"]) for i in body["items"]] == [
        ("Latte", 1, 50, 40),
        ("Milk Tea", 2, 25, 60),
    ]
    assert "customer_token" not in body


def test_token_shows_only_its_own_order(client):
    """F1-A: two customers each see only their own order."""
    latte = _variant_id("latte", "ICED", "ONE")
    token_a = client.post(
        "/orders", json={"customer_name": "Aom", "items": [{"variant_id": latte, "quantity": 1}]}
    ).json()["customer_token"]
    token_b = client.post(
        "/orders", json={"customer_name": "Bee", "items": [{"variant_id": latte, "quantity": 2}]}
    ).json()["customer_token"]
    assert client.get(f"/orders/{token_a}").json()["customer_name"] == "Aom"
    assert client.get(f"/orders/{token_b}").json()["customer_name"] == "Bee"
    assert client.get(f"/orders/{token_b}").json()["total_baht"] == 80


@pytest.mark.parametrize("token", ["not-a-real-token", "1", "x" * 200])
def test_unknown_token_returns_404_and_changes_nothing(client, token):
    client.post("/orders", json=_natt_order())
    before = _counts()
    assert client.get(f"/orders/{token}").status_code == 404
    assert _counts() == before == (1, 2)


# ---------- Simulated payment (PLAN step 9; EVIDENCE F1-N, F1-R, F1-B) ----------

def _place(client, name="Natt"):
    payload = _natt_order()
    payload["customer_name"] = name
    return client.post("/orders", json=payload).json()["customer_token"]


def _pay(client, token, result="success"):
    return client.post(f"/orders/{token}/pay", json={"result": result})


def _order_row(token):
    conn = connect()
    try:
        return dict(conn.execute("SELECT * FROM orders WHERE customer_token = ?", (token,)).fetchone())
    finally:
        conn.close()


def _at(year, month, day, hour, minute, monkeypatch):
    when = datetime(year, month, day, hour, minute, tzinfo=timezone.utc)
    monkeypatch.setattr(auth, "utc_now", lambda: when)


def test_payment_success_gives_queue_number(client, monkeypatch):
    """F1-N: PAID, next queue number, paid_at recorded, status page data shows #1."""
    _at(2026, 11, 20, 3, 0, monkeypatch)
    token = _place(client)
    res = _pay(client, token, "success")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "PAID"
    assert body["queue_number"] == 1
    assert body["queue_date"] == "2026-11-20"
    assert body["customer_name"] == "Natt"
    assert body["total_baht"] == 100
    row = _order_row(token)
    assert row["paid_at"] == "2026-11-20T03:00:00+00:00"
    assert client.get(f"/orders/{token}").json()["queue_number"] == 1


def test_payment_failure_gets_no_queue_number(client):
    """F1-R: PAYMENT_FAILED, no queue number or date stored."""
    token = _place(client)
    res = _pay(client, token, "failure")
    assert res.status_code == 200
    assert res.json()["status"] == "PAYMENT_FAILED"
    row = _order_row(token)
    assert row["status"] == "PAYMENT_FAILED"
    assert row["queue_number"] is None and row["queue_date"] is None and row["paid_at"] is None


def test_failed_payment_can_be_retried(client):
    token = _place(client)
    _pay(client, token, "failure")
    res = _pay(client, token, "success")
    assert res.json()["status"] == "PAID"
    assert res.json()["queue_number"] == 1


def test_paying_twice_keeps_queue_number(client):
    """F1-B: same order paid again -> same number, no second number used."""
    token = _place(client)
    first = _pay(client, token).json()
    again = _pay(client, token).json()
    assert first["queue_number"] == again["queue_number"] == 1
    other = _pay(client, _place(client, "Bee")).json()
    assert other["queue_number"] == 2
    before = _order_row(token)
    assert _pay(client, token, "failure").json()["status"] == "PAID"  # a late failure changes nothing
    assert _order_row(token) == before


def test_queue_numbers_follow_payment_order(client):
    """F1-B: A created first but B paid first -> B gets #1, A gets #2."""
    token_a = _place(client, "Aom")
    token_b = _place(client, "Bee")
    assert _pay(client, token_b).json()["queue_number"] == 1
    assert _pay(client, token_a).json()["queue_number"] == 2


def test_queue_number_restarts_at_bangkok_midnight(client, monkeypatch):
    """F1-B: 16:59Z (23:59 Bangkok) and 17:00Z (00:00 next day) are different queue days;
    00:00Z the next UTC day (07:00 Bangkok) is still the second Bangkok day."""
    tokens = [_place(client, n) for n in ("A", "B", "C", "D")]
    _at(2026, 11, 20, 16, 58, monkeypatch)
    assert _pay(client, tokens[0]).json()["queue_number"] == 1
    _at(2026, 11, 20, 16, 59, monkeypatch)
    late = _pay(client, tokens[1]).json()
    assert (late["queue_date"], late["queue_number"]) == ("2026-11-20", 2)
    _at(2026, 11, 20, 17, 0, monkeypatch)
    first = _pay(client, tokens[2]).json()
    assert (first["queue_date"], first["queue_number"]) == ("2026-11-21", 1)
    _at(2026, 11, 21, 0, 0, monkeypatch)
    second = _pay(client, tokens[3]).json()
    assert (second["queue_date"], second["queue_number"]) == ("2026-11-21", 2)


def test_orders_ahead_counts_earlier_paid_orders(client):
    tokens = [_place(client, n) for n in ("A", "B", "C")]
    for t in tokens:
        _pay(client, t)
    assert client.get(f"/orders/{tokens[0]}").json()["orders_ahead"] == 0
    assert client.get(f"/orders/{tokens[2]}").json()["orders_ahead"] == 2
    assert client.get(f"/orders/{_place(client, 'D')}").json()["orders_ahead"] is None  # not paid yet


@pytest.mark.parametrize("body", [{"result": "maybe"}, {}, {"result": 1}])
def test_invalid_payment_result_rejected_and_nothing_changes(client, body):
    token = _place(client)
    before = _order_row(token)
    assert client.post(f"/orders/{token}/pay", json=body).status_code == 400
    assert _order_row(token) == before


def test_payment_for_unknown_token_404_and_nothing_changes(client):
    token = _place(client)
    before = _order_row(token)
    assert _pay(client, "nope").status_code == 404
    assert _order_row(token) == before


def test_cancelled_order_cannot_be_paid(client):
    token = _place(client)
    conn = connect()
    try:
        conn.execute("UPDATE orders SET status = 'CANCELLED' WHERE customer_token = ?", (token,))
        conn.commit()
    finally:
        conn.close()
    before = _order_row(token)
    assert _pay(client, token).status_code == 409
    assert _order_row(token) == before
