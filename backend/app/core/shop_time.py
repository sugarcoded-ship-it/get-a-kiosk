"""Shop time: the one place for Bangkok time.

The shop runs on Bangkok time (UTC+7, no daylight saving). Timestamps are stored as UTC ISO text
(e.g. "2026-11-20T16:59:59.999999+00:00"); this module turns them into Bangkok dates.

Business day of an order:
- Paid orders (queue_date is set): the business day is queue_date, the Bangkok date of paid_at.
  This is the same day the queue number belongs to, so an order created at 23:59:50 and paid at
  00:00:10 (Bangkok) is on the NEW day, together with its queue number.
- Orders with no queue_date (PENDING_PAYMENT, PAYMENT_FAILED, any other state without one): the
  Bangkok date of created_at.

All "now" reads go through auth.utc_now(), so tests can control time.
"""
from datetime import date, datetime, timedelta, timezone

from app.staff import auth

BANGKOK_OFFSET_HOURS = 7
BANGKOK = timezone(timedelta(hours=BANGKOK_OFFSET_HOURS))


def bangkok_date(utc_datetime: datetime) -> date:
    """The Bangkok calendar date of a timezone-aware datetime.

    A naive datetime (no tzinfo) is refused with ValueError: guessing its timezone could put an
    order on the wrong day without anyone noticing.
    """
    if utc_datetime.tzinfo is None or utc_datetime.utcoffset() is None:
        raise ValueError("bangkok_date needs a timezone-aware datetime")
    return utc_datetime.astimezone(BANGKOK).date()


def today_in_bangkok(now: datetime | None = None) -> date:
    """Today's Bangkok date. Uses `now` if given, otherwise auth.utc_now() (the single clock read)."""
    return bangkok_date(auth.utc_now() if now is None else now)


# SQL expression (orders table) for the business day of an order, as YYYY-MM-DD text; see the
# module docstring for the rule. For created_at only the first 19 characters
# (YYYY-MM-DDTHH:MM:SS) are used, so fractional seconds and the "+00:00" suffix are dropped, not
# rounded: some SQLite versions would round 16:59:59.9999 up into the next day.
BUSINESS_DAY_SQL = (
    "COALESCE(queue_date, "
    f"date(substr(created_at, 1, 19), '+{BANGKOK_OFFSET_HOURS} hours'))"
)
