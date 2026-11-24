"""Staff login tests (EVIDENCE.md checks SL-N, SL-R, SL-B, SL-A). Each test uses its own temporary SQLite DB via GETA_DB."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import seed as seed_module
from app.staff import auth
from app.core.db import connect
from app.main import app

INVALID_LOGIN = "Invalid username or password"
TOO_MANY_ATTEMPTS = "Too many attempts. Try again in a few minutes."


class FakeClock:
    """Stands in for auth.utc_now() so a test can move time forward instead of waiting."""

    def __init__(self):
        self.now = datetime(2026, 11, 18, 3, 0, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def advance(self, delta: timedelta):
        self.now += delta


@pytest.fixture(autouse=True)
def reset_login_limit():
    """The failed-login count lives in memory, so clear it so tests can't affect each other."""
    auth._failed_logins.clear()
    yield
    auth._failed_logins.clear()


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("GETA_DB", str(db_path))
    return db_path


@pytest.fixture
def client(temp_db):
    seed_module.seed()
    return TestClient(app)


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    monkeypatch.setattr(auth, "utc_now", fake)
    return fake


def _sessions():
    conn = connect()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM staff_sessions ORDER BY created_at")]
    finally:
        conn.close()


def _login(client, username="admin", password="admin"):
    return client.post("/staff/login", json={"username": username, "password": password})


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


# --- SL-N: normal ---------------------------------------------------------------


def test_correct_login_creates_8_hour_session(client):
    response = _login(client)

    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "admin"
    assert body["token"]

    rows = _sessions()
    assert len(rows) == 1
    assert rows[0]["token"] == body["token"]
    assert rows[0]["username"] == "admin"
    created = datetime.fromisoformat(rows[0]["created_at"])
    expires = datetime.fromisoformat(rows[0]["expires_at"])
    assert expires - created == timedelta(hours=8)

    me = client.get("/staff/me", headers=_bearer(body["token"]))
    assert me.status_code == 200
    assert me.json() == {"username": "admin"}


# --- SL-R: rejected -------------------------------------------------------------


def test_wrong_password_rejected(client):
    response = _login(client, password="wrong-password")

    assert response.status_code == 401
    assert response.json() == {"detail": INVALID_LOGIN}
    assert "token" not in response.json()
    assert _sessions() == []


def test_unknown_username_rejected_with_same_message(client):
    unknown = _login(client, username="ghost", password="admin")
    wrong_password = _login(client, password="wrong-password")

    assert unknown.status_code == 401
    assert unknown.json() == {"detail": INVALID_LOGIN}
    assert unknown.json() == wrong_password.json()
    assert _sessions() == []


# --- SL-A: access ---------------------------------------------------------------


@pytest.mark.parametrize(
    "headers",
    [{}, _bearer("made-up-token")],
    ids=["no-header", "made-up-token"],
)
def test_staff_endpoint_without_valid_token_rejected(client, headers):
    response = client.get("/staff/me", headers=headers)

    assert response.status_code == 401
    assert _sessions() == []


# --- SL-A: access (logout) ------------------------------------------------------


def test_token_rejected_after_logout(client):
    token = _login(client).json()["token"]
    assert len(_sessions()) == 1

    logout = client.post("/staff/logout", headers=_bearer(token))
    assert logout.status_code == 200
    assert _sessions() == []

    assert client.get("/staff/me", headers=_bearer(token)).status_code == 401

    again = client.post("/staff/logout", headers=_bearer(token))
    assert again.status_code == 200
    assert _sessions() == []


# --- SL-B: boundary (expiry) ----------------------------------------------------


def test_expired_token_rejected_and_removed(client, clock):
    old_token = _login(client).json()["token"]

    # A second session, started 7 hours later, must not be touched when the first expires.
    clock.advance(timedelta(hours=7))
    newer_token = _login(client).json()["token"]
    newer_row = next(r for r in _sessions() if r["token"] == newer_token)

    # 7 h 59 min after the first login: still valid.
    clock.advance(timedelta(minutes=59))
    assert client.get("/staff/me", headers=_bearer(old_token)).status_code == 200
    assert {r["token"] for r in _sessions()} == {old_token, newer_token}

    # Exactly 8 h after the first login: expired, and its row is deleted.
    clock.advance(timedelta(minutes=1))
    assert client.get("/staff/me", headers=_bearer(old_token)).status_code == 401
    assert _sessions() == [newer_row]


# --- SL-R + SL-B: login attempt limit -------------------------------------------


def _fail_logins(client, times, username="admin"):
    for _ in range(times):
        response = _login(client, username=username, password="wrong-password")
        assert response.status_code == 401
        assert response.json() == {"detail": INVALID_LOGIN}


def test_repeated_wrong_logins_block_username_for_3_minutes(client, clock):
    _fail_logins(client, 5)

    # 6th attempt, with the CORRECT password: blocked.
    blocked = _login(client)
    assert blocked.status_code == 429
    assert blocked.json() == {"detail": TOO_MANY_ATTEMPTS}

    # Trying again during the block doesn't make it longer: the block still ends
    # 3 minutes after the 5th wrong attempt, not 3 minutes after this one.
    clock.advance(timedelta(minutes=2, seconds=59))
    assert _login(client).status_code == 429
    assert _sessions() == []

    clock.advance(timedelta(seconds=1))
    unblocked = _login(client)
    assert unblocked.status_code == 200
    assert unblocked.json()["token"]
    assert len(_sessions()) == 1


def test_unknown_username_is_blocked_the_same_way(client, clock):
    _fail_logins(client, 5, username="ghost")

    blocked = _login(client, username="ghost", password="admin")
    assert blocked.status_code == 429
    assert blocked.json() == {"detail": TOO_MANY_ATTEMPTS}
    assert _sessions() == []


# --- SL-B: what the limit must not affect ---------------------------------------


def test_correct_login_resets_failed_count(client):
    _fail_logins(client, 4)
    assert _login(client).status_code == 200

    _fail_logins(client, 4)  # would be 8 in total, but only 4 in a row
    assert _login(client).status_code == 200


def test_block_does_not_affect_other_usernames_or_existing_sessions(client):
    token = _login(client).json()["token"]
    rows_before = _sessions()

    _fail_logins(client, 5)
    assert _login(client).status_code == 429

    other = _login(client, username="ghost", password="wrong-password")
    assert other.status_code == 401

    me = client.get("/staff/me", headers=_bearer(token))
    assert me.status_code == 200
    assert me.json() == {"username": "admin"}
    assert _sessions() == rows_before
