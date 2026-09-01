"""Store hours check utility."""

from datetime import datetime


def is_store_open(open_hour: int, close_hour: int, now: datetime | None = None) -> bool:
    """Check if the current time falls within store hours."""
    if now is None:
        now = datetime.now()
    hour = now.hour
    if close_hour == 0:  # midnight (closing at midnight, opens at open_hour)
        return hour >= open_hour or hour < 6
    return open_hour <= hour < close_hour
