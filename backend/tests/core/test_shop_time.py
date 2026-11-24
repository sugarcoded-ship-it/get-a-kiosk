"""shop_time.py tests: Bangkok date, today in Bangkok, and the business-day SQL rule.
No real clock: `now` is passed in or auth.utc_now() is monkeypatched."""
import sqlite3
from datetime import date, datetime, timezone

import pytest

from app.core import shop_time
from app.staff import auth
from app.core.shop_time import BUSINESS_DAY_SQL, bangkok_date, today_in_bangkok

UTC = timezone.utc


# --- bangkok_date --------------------------------------------------------------------------


def test_last_second_before_bangkok_midnight_is_same_day():
    assert bangkok_date(datetime(2026, 11, 20, 16, 59, 59, tzinfo=UTC)) == date(2026, 11, 20)


def test_bangkok_midnight_is_next_day():
    assert bangkok_date(datetime(2026, 11, 20, 17, 0, 0, tzinfo=UTC)) == date(2026, 11, 21)


def test_microseconds_do_not_round_into_next_day():
    assert bangkok_date(datetime(2026, 11, 20, 16, 59, 59, 999999, tzinfo=UTC)) == date(2026, 11, 20)
    assert bangkok_date(datetime(2026, 11, 20, 17, 0, 0, 1, tzinfo=UTC)) == date(2026, 11, 21)


@pytest.mark.parametrize(
    "stored, expected",
    [
        ("2026-11-20T16:59:59+00:00", date(2026, 11, 20)),
        ("2026-11-20T16:59:59.999999+00:00", date(2026, 11, 20)),
        ("2026-11-20T17:00:00+00:00", date(2026, 11, 21)),
        ("2026-11-20T17:00:00.000001+00:00", date(2026, 11, 21)),
    ],
)
def test_db_stored_format(stored, expected):
    """The "+00:00" text the DB stores (datetime.isoformat()) parses back to the right day."""
    assert bangkok_date(datetime.fromisoformat(stored)) == expected


def test_already_bangkok_time_gives_same_answer():
    bkk = datetime(2026, 11, 21, 0, 0, 0, tzinfo=shop_time.BANGKOK)
    assert bangkok_date(bkk) == date(2026, 11, 21)


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        bangkok_date(datetime(2026, 11, 20, 17, 0, 0))


# --- today_in_bangkok ----------------------------------------------------------------------


def test_today_with_explicit_now():
    assert today_in_bangkok(datetime(2026, 11, 20, 16, 59, 59, tzinfo=UTC)) == date(2026, 11, 20)
    assert today_in_bangkok(datetime(2026, 11, 20, 17, 0, 0, tzinfo=UTC)) == date(2026, 11, 21)


def test_today_uses_auth_utc_now(monkeypatch):
    monkeypatch.setattr(auth, "utc_now", lambda: datetime(2026, 11, 20, 17, 0, 0, tzinfo=UTC))
    assert today_in_bangkok() == date(2026, 11, 21)
    monkeypatch.setattr(auth, "utc_now", lambda: datetime(2026, 11, 20, 16, 59, 59, tzinfo=UTC))
    assert today_in_bangkok() == date(2026, 11, 20)


# --- BUSINESS_DAY_SQL ----------------------------------------------------------------------


def _business_day(created_at, queue_date=None):
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE orders (created_at TEXT NOT NULL, queue_date TEXT)")
        conn.execute("INSERT INTO orders VALUES (?, ?)", (created_at, queue_date))
        return conn.execute(f"SELECT {BUSINESS_DAY_SQL} FROM orders").fetchone()[0]
    finally:
        conn.close()


@pytest.mark.parametrize(
    "created_at, expected",
    [
        ("2026-11-20T16:59:59+00:00", "2026-11-20"),
        ("2026-11-20T16:59:59.999999+00:00", "2026-11-20"),
        ("2026-11-20T17:00:00+00:00", "2026-11-21"),
        ("2026-11-20T17:00:00.000001+00:00", "2026-11-21"),
    ],
)
def test_sql_unpaid_uses_created_at_bangkok_date(created_at, expected):
    assert _business_day(created_at) == expected


def test_sql_paid_uses_queue_date_over_created_at():
    # Created 23:59:50 Bangkok on 20 Nov, paid after midnight -> queue_date 21 Nov.
    assert _business_day("2026-11-20T16:59:50+00:00", "2026-11-21") == "2026-11-21"


def test_sql_matches_python_rule():
    for stored in ("2026-11-20T16:59:59.999999+00:00", "2026-11-20T17:00:00+00:00"):
        assert _business_day(stored) == bangkok_date(datetime.fromisoformat(stored)).isoformat()
