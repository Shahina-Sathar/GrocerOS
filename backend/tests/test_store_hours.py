"""Unit tests for the WhatsApp store-hours check."""

from datetime import datetime
from zoneinfo import ZoneInfo

from app.services.whatsapp_store_hours import is_store_open

IST = "Asia/Kolkata"


def _ist(hour: int) -> datetime:
    return datetime(2026, 9, 11, hour, 0, 0)


def test_open_until_midnight_is_closed_before_open_hour():
    # Store open 07:00–00:00 (midnight). Closed from midnight to 06:59.
    assert is_store_open(7, 0, now=_ist(0)) is False
    assert is_store_open(7, 0, now=_ist(5)) is False
    assert is_store_open(7, 0, now=_ist(6)) is False
    assert is_store_open(7, 0, now=_ist(7)) is True
    assert is_store_open(7, 0, now=_ist(12)) is True
    assert is_store_open(7, 0, now=_ist(23)) is True


def test_normal_hours():
    # Store open 09:00–18:00.
    assert is_store_open(9, 18, now=_ist(8)) is False
    assert is_store_open(9, 18, now=_ist(9)) is True
    assert is_store_open(9, 18, now=_ist(17)) is True
    assert is_store_open(9, 18, now=_ist(18)) is False


def test_overnight_hours():
    # Store open 22:00–02:00.
    assert is_store_open(22, 2, now=_ist(21)) is False
    assert is_store_open(22, 2, now=_ist(22)) is True
    assert is_store_open(22, 2, now=_ist(0)) is True
    assert is_store_open(22, 2, now=_ist(1)) is True
    assert is_store_open(22, 2, now=_ist(2)) is False


def test_open_24_hours():
    assert is_store_open(0, 0, now=_ist(3)) is True
    assert is_store_open(0, 0, now=_ist(15)) is True


def test_timezone_conversion_from_utc():
    # 19:26 UTC == 00:56 IST (next day) — must be evaluated in IST, not UTC.
    now_utc = datetime(2026, 9, 11, 19, 26, tzinfo=ZoneInfo("UTC"))
    # Store open 07:00–00:00 IST: at 00:56 IST it is CLOSED (before 7am).
    assert is_store_open(7, 0, now=now_utc, tz=IST) is False
