"""Setup smoke tests. Each test uses its own temporary SQLite DB via GETA_DB."""
import pytest
from fastapi.testclient import TestClient

import seed as seed_module
from app.db import connect
from app.main import app
from app.security import verify_password


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("GETA_DB", str(db_path))
    monkeypatch.delenv("GETA_STAFF_PASSWORD", raising=False)
    return db_path


def test_seed_loads_menu_and_hashed_staff_password(temp_db):
    seed_module.seed()
    conn = connect()
    try:
        count = conn.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0]
        row = conn.execute(
            "SELECT password_hash FROM staff_users WHERE username = 'barista'"
        ).fetchone()
    finally:
        conn.close()
    assert count == 5
    assert row is not None
    stored = row["password_hash"]
    assert stored != "barista-test-123"
    assert verify_password("barista-test-123", stored)
    assert not verify_password("wrong-password", stored)


def test_seeding_twice_does_not_duplicate_menu(temp_db):
    seed_module.seed()
    seed_module.seed()
    conn = connect()
    try:
        count = conn.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0]
    finally:
        conn.close()
    assert count == 5


def test_get_menu_returns_iced_latte_price(temp_db):
    seed_module.seed()
    client = TestClient(app)
    response = client.get("/menu")
    assert response.status_code == 200
    items = {item["id"]: item for item in response.json()}
    assert items["iced-latte"]["price_baht"] == 45
