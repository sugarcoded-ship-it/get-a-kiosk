"""Staff login sessions.

A successful login creates a row in staff_sessions holding a random token that
expires SESSION_LIFETIME after login. The frontend sends that token back as
`Authorization: Bearer <token>`.
"""
import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from app.db import connect
from app.security import hash_password, verify_password

SESSION_LIFETIME = timedelta(hours=8)
INVALID_LOGIN = "Invalid username or password"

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


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(body: LoginRequest):
    conn = connect()
    try:
        row = conn.execute(
            "SELECT password_hash FROM staff_users WHERE username = ?", (body.username,)
        ).fetchone()
        # Always run the password check, even for an unknown user (see _dummy_hash).
        password_ok = verify_password(body.password, row["password_hash"] if row else _dummy_hash())
        if row is None or not password_ok:
            # Same message for both cases, and nothing is written to the database.
            raise HTTPException(
                status_code=401,
                detail=INVALID_LOGIN,
                headers={"WWW-Authenticate": "Bearer"},
            )

        now = utc_now()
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
