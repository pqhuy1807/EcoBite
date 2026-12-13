"""Shared Vietnam timezone helpers (Asia/Ho_Chi_Minh, UTC+7).

All dish pickup windows (``pickup_start_time``, ``pickup_end_time``,
``rule_discount_start_time``) and VNPay ``vnp_CreateDate`` timestamps operate
in Vietnam local time (UTC+7), independent of the host OS or Docker container
timezone (which defaults to UTC).
"""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

VIETNAM_TZ: tzinfo
try:
    VIETNAM_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
except ZoneInfoNotFoundError:
    VIETNAM_TZ = timezone(timedelta(hours=7))


def now_vietnam() -> datetime:
    """Return the current timezone-aware datetime in Asia/Ho_Chi_Minh (UTC+7)."""
    return datetime.now(VIETNAM_TZ)


def to_vietnam_datetime(value: datetime) -> datetime:
    """Convert any datetime to timezone-aware Asia/Ho_Chi_Minh.

    Naive datetimes from SQLite or tests are treated as UTC when converting
    from DB timestamps; use :func:`ensure_vietnam_local` for naive local inputs.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC).astimezone(VIETNAM_TZ)
    return value.astimezone(VIETNAM_TZ)


def to_vietnam_time(value: datetime | time | None = None) -> time:
    """Resolve a datetime/time (or current clock) into Vietnam time-of-day."""
    if value is None:
        return now_vietnam().time()
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.time()
        return value.astimezone(VIETNAM_TZ).time()
    return value


__all__ = [
    "VIETNAM_TZ",
    "now_vietnam",
    "to_vietnam_datetime",
    "to_vietnam_time",
]
