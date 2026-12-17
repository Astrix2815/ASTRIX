"""Date-boundary helpers for recurring quest periods."""
from __future__ import annotations

from datetime import date, timedelta


def weekly_period_key(local_date: date) -> str:
    """Return the ISO date of Monday starting the player's local week."""
    if not isinstance(local_date, date):
        raise TypeError("local_date must be a date")
    return (local_date - timedelta(days=local_date.weekday())).isoformat()
