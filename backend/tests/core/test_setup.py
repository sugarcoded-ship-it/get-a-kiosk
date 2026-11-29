"""Schema, seed and menu tests. Each test uses its own temporary SQLite DB via GETA_DB."""
import sqlite3

import pytest
from fastapi.testclient import TestClient

import seed as seed_module
from app.core.db import connect
from app.main import app
from app.core.security import verify_password

EXPECTED_TABLES = {
    "menu_items",
    "menu_variants",
    "staff_users",
    "staff_sessions",
    "orders",
    "order_items",
}


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("GETA_DB", str(db_path))
    return db_path


@pytest.fixture
def seeded_conn(temp_db):
    seed_module.seed()
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def _counts(conn):
    items = conn.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0]
    variants = conn.execute("SELECT COUNT(*) FROM menu_variants").fetchone()[0]
    return items, variants


def _variant_id(conn, item_id="latte", temperature="HOT", size="ONE"):
    return conn.execute(
        "SELECT id FROM menu_variants WHERE menu_item_id = ? AND temperature = ? AND size = ?",
        (item_id, temperature, size),
    ).fetchone()[0]


_token_counter = 0


def _insert_order(conn, **overrides):
    """Insert a valid order (overridable) and return its id."""
    global _token_counter
    _token_counter += 1
    values = {
        "status": "PENDING_PAYMENT",
        "customer_name": "Earth",
        "customer_token": f"token-{_token_counter}",
        "total_baht": 35,
        "queue_date": None,
        "queue_number": None,
        "created_at": "2026-11-18T03:00:00Z",
    }
    values.update(overrides)
    cols = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    cur = conn.execute(f"INSERT INTO orders ({cols}) VALUES ({marks})", tuple(values.values()))
    return cur.lastrowid


def _insert_order_item(conn, order_id, variant_id, **overrides):
    values = {
        "order_id": order_id,
        "variant_id": variant_id,
        "quantity": 1,
        "sweetness_percent": 100,
        "unit_price_baht": 35,
        "line_total_baht": 35,
    }
    values.update(overrides)
    cols = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    conn.execute(f"INSERT INTO order_items ({cols}) VALUES ({marks})", tuple(values.values()))


# --- Seeding -----------------------------------------------------------------


def test_seed_creates_all_tables(seeded_conn):
    names = {
        row[0]
        for row in seeded_conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name != 'sqlite_sequence'"
        )
    }
    assert names == EXPECTED_TABLES


def test_seed_loads_menu_items_and_variants(seeded_conn):
    assert _counts(seeded_conn) == (45, 80)


def test_seeding_twice_does_not_duplicate_menu(temp_db):
    seed_module.seed()
    seed_module.seed()
    conn = connect()
    try:
        assert _counts(conn) == (45, 80)
    finally:
        conn.close()


def test_seeding_does_not_overwrite_availability(temp_db):
    seed_module.seed()
    conn = connect()
    try:
        variant_id = _variant_id(conn)
        conn.execute("UPDATE menu_variants SET available = 0 WHERE id = ?", (variant_id,))
        conn.commit()
    finally:
        conn.close()

    seed_module.seed()

    conn = connect()
    try:
        available = conn.execute(
            "SELECT available FROM menu_variants WHERE id = ?", (variant_id,)
        ).fetchone()[0]
    finally:
        conn.close()
    assert available == 0


def test_seed_loads_hashed_admin_staff_password(temp_db):
    seed_module.seed()
    seed_module.seed()  # rerun is safe
    conn = connect()
    try:
        rows = conn.execute("SELECT username, password_hash FROM staff_users").fetchall()
    finally:
        conn.close()
    assert [r["username"] for r in rows] == ["admin"]
    stored = rows[0]["password_hash"]
    assert stored != "admin"
    assert verify_password("admin", stored)
    assert not verify_password("wrong-password", stored)


# --- Menu variant constraints --------------------------------------------------


@pytest.mark.parametrize(
    "temperature, size",
    [
        ("WARM", "ONE"),  # bad temperature
        ("HOT", "XL"),  # bad size
        ("HOT", "ONE"),  # duplicate of latte HOT/ONE
    ],
)
def test_invalid_variant_rejected(seeded_conn, temperature, size):
    with pytest.raises(sqlite3.IntegrityError):
        seeded_conn.execute(
            "INSERT INTO menu_variants (menu_item_id, temperature, size, price_baht) "
            "VALUES ('latte', ?, ?, 35)",
            (temperature, size),
        )


# --- Order constraints ---------------------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "BOGUS"},
        {"customer_name": ""},
        {"customer_name": "   "},
        {"customer_name": "A" * 21},
        {"queue_date": None, "queue_number": 1},
    ],
    ids=["status-bogus", "name-empty", "name-whitespace", "name-21-chars", "queue-number-without-date"],
)
def test_invalid_order_rejected(seeded_conn, overrides):
    with pytest.raises(sqlite3.IntegrityError):
        _insert_order(seeded_conn, **overrides)


def test_customer_name_of_20_chars_allowed(seeded_conn):
    _insert_order(seeded_conn, customer_name="A" * 20)


def test_same_queue_number_on_same_date_rejected(seeded_conn):
    _insert_order(seeded_conn, status="PAID", queue_date="2026-11-18", queue_number=1)
    with pytest.raises(sqlite3.IntegrityError):
        _insert_order(seeded_conn, status="PAID", queue_date="2026-11-18", queue_number=1)


def test_same_queue_number_on_different_dates_allowed(seeded_conn):
    _insert_order(seeded_conn, status="PAID", queue_date="2026-11-18", queue_number=1)
    _insert_order(seeded_conn, status="PAID", queue_date="2026-11-19", queue_number=1)
    count = seeded_conn.execute("SELECT COUNT(*) FROM orders WHERE queue_number = 1").fetchone()[0]
    assert count == 2


# --- Order item constraints ----------------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [
        {"sweetness_percent": 30},
        {"quantity": 0},
        {"quantity": 11},
    ],
    ids=["sweetness-30", "quantity-0", "quantity-11"],
)
def test_invalid_order_item_rejected(seeded_conn, overrides):
    order_id = _insert_order(seeded_conn)
    with pytest.raises(sqlite3.IntegrityError):
        _insert_order_item(seeded_conn, order_id, _variant_id(seeded_conn), **overrides)


def test_valid_order_item_allowed(seeded_conn):
    order_id = _insert_order(seeded_conn)
    _insert_order_item(seeded_conn, order_id, _variant_id(seeded_conn), sweetness_percent=25, quantity=10)


def test_order_item_with_unknown_variant_rejected(seeded_conn):
    """Proves PRAGMA foreign_keys is on."""
    order_id = _insert_order(seeded_conn)
    with pytest.raises(sqlite3.IntegrityError):
        _insert_order_item(seeded_conn, order_id, 999_999)


# --- GET /menu -----------------------------------------------------------------


def _menu_by_id(temp_db):
    seed_module.seed()
    response = TestClient(app).get("/menu")
    assert response.status_code == 200
    return response.json()


def _variant_set(drink):
    return {(v["temperature"], v["size"], v["price_baht"]) for v in drink["variants"]}


def test_get_menu_variant_prices(temp_db):
    menu = {d["id"]: d for d in _menu_by_id(temp_db)}
    assert len(menu) == 45
    assert _variant_set(menu["latte"]) == {("HOT", "ONE", 35), ("ICED", "ONE", 40)}
    assert _variant_set(menu["milk-tea"]) == {("ICED", "M", 25), ("ICED", "L", 30)}
    assert _variant_set(menu["lemon-soda"]) == {("ICED", "L", 30)}
    latte = menu["latte"]
    assert set(latte) == {"id", "name", "name_th", "category", "available", "variants"}
    assert set(latte["variants"][0]) == {"id", "temperature", "size", "price_baht", "available"}


def test_get_menu_ordered_by_category_then_name(temp_db):
    menu = _menu_by_id(temp_db)
    keys = [(d["category"], d["name"]) for d in menu]
    assert keys == sorted(keys)
