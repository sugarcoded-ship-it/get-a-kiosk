"""Staff login sessions.

A successful login creates a row in staff_sessions holding a random token that
expires SESSION_LIFETIME after login. The frontend sends that token back as
`Authorization: Bearer <token>`.
"""
import secrets
import threading
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from app.core.db import connect
from app.core.security import hash_password, verify_password

SESSION_LIFETIME = timedelta(hours=8)
INVALID_LOGIN = "Invalid username or password"

# Login attempt limit: after MAX_FAILED_LOGINS wrong logins in a row for one username,
# that username can't log in for LOGIN_BLOCK. Kept in memory, so a server restart resets it.
MAX_FAILED_LOGINS = 5
LOGIN_BLOCK = timedelta(minutes=3)
TOO_MANY_ATTEMPTS = "Too many attempts. Try again in a few minutes."
_MAX_TRACKED_USERNAMES = 10_000  # stops the dict growing forever if someone tries endless usernames

# username -> {"failures": wrong logins in a row, "blocked_until": datetime or None}
_failed_logins: dict[str, dict] = {}
# Requests can run at the same time, so only one at a time may change _failed_logins.
_failed_logins_lock = threading.Lock()

router = APIRouter(prefix="/staff", tags=["staff"])


def utc_now() -> datetime:
    """The current time in UTC. The only place auth reads the clock, so tests can replace it."""
    return datetime.now(timezone.utc)


def to_iso(moment: datetime) -> str:
    """Format as ISO 8601 UTC text, e.g. 2026-11-18T03:00:00Z (always the same length)."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    """A hash of a random password, checked when the username does not exist.

    Checking a password is deliberately slow. Doing the check for unknown usernames
    too means the response time doesn't reveal which usernames exist.
    """
    return hash_password(secrets.token_urlsafe(16))


def _blocked_until(username: str, now: datetime) -> datetime | None:
    """When this username's block ends, or None if it isn't blocked. Forgets finished blocks."""
    with _failed_logins_lock:
        entry = _failed_logins.get(username)
        if entry is None or entry["blocked_until"] is None:
            return None
        if now >= entry["blocked_until"]:
            del _failed_logins[username]  # block is over: start counting from zero again
            return None
        return entry["blocked_until"]


def _record_failed_login(username: str, now: datetime) -> None:
    with _failed_logins_lock:
        if username not in _failed_logins and len(_failed_logins) >= _MAX_TRACKED_USERNAMES:
            # Too many usernames tracked: forget the ones that aren't blocked right now.
            for name in [n for n, e in _failed_logins.items() if e["blocked_until"] is None]:
                del _failed_logins[name]
        entry = _failed_logins.setdefault(username, {"failures": 0, "blocked_until": None})
        entry["failures"] += 1
        if entry["failures"] >= MAX_FAILED_LOGINS:
            entry["blocked_until"] = now + LOGIN_BLOCK


def _clear_failed_logins(username: str) -> None:
    with _failed_logins_lock:
        _failed_logins.pop(username, None)


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(body: LoginRequest):
    now = utc_now()
    blocked_until = _blocked_until(body.username, now)
    if blocked_until is not None:
        # Checked before the password, so even the right password is refused while blocked.
        # Attempts during the block are not counted, so they don't make it longer.
        retry_after = max(1, int((blocked_until - now).total_seconds()))
        raise HTTPException(
            status_code=429,
            detail=TOO_MANY_ATTEMPTS,
            headers={"Retry-After": str(retry_after)},
        )

    conn = connect()
    try:
        row = conn.execute(
            "SELECT password_hash FROM staff_users WHERE username = ?", (body.username,)
        ).fetchone()
        # Always run the password check, even for an unknown user (see _dummy_hash).
        password_ok = verify_password(body.password, row["password_hash"] if row else _dummy_hash())
        if row is None or not password_ok:
            # Same message for both cases, and nothing is written to the database.
            # Unknown usernames are counted too, so the limit doesn't reveal which ones exist.
            _record_failed_login(body.username, now)
            raise HTTPException(
                status_code=401,
                detail=INVALID_LOGIN,
                headers={"WWW-Authenticate": "Bearer"},
            )

        _clear_failed_logins(body.username)  # a correct login resets the count
        expires_at = now + SESSION_LIFETIME
        token = secrets.token_urlsafe(32)
        # Clean up every expired session while we are here. Comparing these strings
        # is safe because to_iso() always writes the same fixed-length UTC format.
        conn.execute("DELETE FROM staff_sessions WHERE expires_at <= ?", (to_iso(now),))
        conn.execute(
            "INSERT INTO staff_sessions (token, username, created_at, expires_at) "
            "VALUES (?, ?, ?, ?)",
            (token, body.username, to_iso(now), to_iso(expires_at)),
        )
        conn.commit()
    finally:
        conn.close()
    return {"token": token, "username": body.username, "expires_at": to_iso(expires_at)}


def _bearer_token(authorization: str | None) -> str | None:
    """Return <token> from an "Authorization: Bearer <token>" header, or None."""
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token:
        return None
    return token


def _not_logged_in() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Not logged in",
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_staff(authorization: str | None = Header(default=None)) -> str:
    """FastAPI dependency: return the logged-in staff username, or answer 401.

    Use it to protect a staff-only endpoint:
        @app.get("/staff/queue")
        def queue(username: str = Depends(require_staff)): ...
    """
    token = _bearer_token(authorization)
    if token is None:
        raise _not_logged_in()

    conn = connect()
    try:
        row = conn.execute(
            "SELECT username, expires_at FROM staff_sessions WHERE token = ?", (token,)
        ).fetchone()
        if row is None:
            raise _not_logged_in()
        # Compare real datetimes, not text. Expired from the exact moment expires_at is reached.
        if utc_now() >= datetime.fromisoformat(row["expires_at"]):
            conn.execute("DELETE FROM staff_sessions WHERE token = ?", (token,))
            conn.commit()
            raise _not_logged_in()
        return row["username"]
    finally:
        conn.close()


@router.get("/me")
def me(username: str = Depends(require_staff)):
    return {"username": username}


@router.post("/logout")
def logout(authorization: str | None = Header(default=None)):
    """Delete this token's session. Always succeeds, so the UI can always clear itself."""
    token = _bearer_token(authorization)
    if token is not None:
        conn = connect()
        try:
            conn.execute("DELETE FROM staff_sessions WHERE token = ?", (token,))
            conn.commit()
        finally:
            conn.close()
    return {"ok": True}
