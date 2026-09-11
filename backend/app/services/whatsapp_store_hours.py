"""Store hours check utility."""

from datetime import datetime
from zoneinfo import ZoneInfo

# Default store timezone. Overridable per-store later if needed; the current
# production store (Greenland, Kerala) is in India.
DEFAULT_STORE_TIMEZONE = "Asia/Kolkata"


def is_store_open(
    open_hour: int,
    close_hour: int,
    now: datetime | None = None,
    tz: str = DEFAULT_STORE_TIMEZONE,
) -> bool:
    """Check if the current time falls within store hours.

    Hours are interpreted in the store's local timezone (`tz`). A `close_hour`
    of ``0`` means midnight (i.e. the store stays open through the end of the
    day), which is treated as an overnight close.
    """
    if now is None:
        now = datetime.now(ZoneInfo(tz))
    elif now.tzinfo is None:
        # Naive datetimes (e.g. from tests) are assumed to already be in the
        # store's local timezone.
        now = now.replace(tzinfo=ZoneInfo(tz))
    else:
        now = now.astimezone(ZoneInfo(tz))

    hour = now.hour

    if open_hour == close_hour:
        return True  # open 24 hours
    if open_hour < close_hour:
        # Normal range, e.g. 07:00–23:00.
        return open_hour <= hour < close_hour
    # Overnight range, e.g. 22:00–02:00, or close_hour == 0 (open until midnight).
    return hour >= open_hour or hour < close_hour
