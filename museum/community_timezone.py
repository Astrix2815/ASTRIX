"""IANA timezone handling and explicit local-date ranges for community recaps."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class HistoryRange:
    start_utc: datetime
    end_utc: datetime  # exclusive
    timezone_name: str
    local_start: datetime
    local_end: datetime  # exclusive

    @property
    def label(self) -> str:
        last_day = self.local_end.date() - timedelta(days=1)
        return (
            f"{self.local_start:%Y-%m-%d} – {last_day:%Y-%m-%d} "
            f"({self.timezone_name})"
        )


def get_timezone(name: str | None, fallback: str = "UTC") -> ZoneInfo:
    """Resolve an IANA zone safely; never interpret a guessed UTC offset."""
    candidate = str(name or "").strip() or fallback
    try:
        return ZoneInfo(candidate)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        if candidate != fallback:
            return ZoneInfo(fallback)
        raise


def validate_timezone(name: str) -> str:
    value = str(name or "").strip()
    if not value or len(value) > 80:
        raise ValueError("Please provide an IANA timezone, e.g. Asia/Ho_Chi_Minh.")
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError, TypeError) as exc:
        raise ValueError(
            "Unknown IANA timezone. Examples: Asia/Ho_Chi_Minh, Asia/Tokyo, "
            "Europe/Paris, America/New_York."
        ) from exc
    return value


_DATE_RE = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2}|\d{1,2}[/.]\d{1,2}[/.]\d{4})(?!\d)")


def _parse_date(value: str) -> date:
    value = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return date.fromisoformat(value)
    for fmt in ("%d/%m/%Y", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError("Invalid date. Use YYYY-MM-DD or DD/MM/YYYY.")


def parse_history_range(
    text: str,
    timezone_name: str,
    *,
    now: datetime | None = None,
    max_days: int = 31,
) -> HistoryRange | None:
    """Parse an explicitly named local calendar range; return None if absent.

    Relative ranges are interpreted in the requester's IANA timezone. Week means
    Monday through Sunday. The returned UTC end is exclusive, which handles DST
    days that are not exactly 24 hours long.
    """
    zone = get_timezone(timezone_name)
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    local_today = now.astimezone(zone).date()
    value = str(text or "").casefold()

    dates = _DATE_RE.findall(value)
    if len(dates) >= 2:
        first, last = _parse_date(dates[0]), _parse_date(dates[1])
        if last < first:
            raise ValueError("The end date must not be earlier than the start date.")
        start_day, end_day = first, last + timedelta(days=1)
    elif len(dates) == 1:
        start_day = _parse_date(dates[0])
        end_day = start_day + timedelta(days=1)
    elif re.search(r"\b(yesterday|hôm qua|hom qua|昨日|어제|ayer|hier|gestern)\b", value):
        start_day = local_today - timedelta(days=1)
        end_day = local_today
    elif re.search(r"\b(last week|tuần trước|tuan truoc|上周|지난주|semana pasada|la semaine dernière|letzte woche)\b", value):
        this_monday = local_today - timedelta(days=local_today.weekday())
        start_day = this_monday - timedelta(days=7)
        end_day = this_monday
    elif re.search(r"\b(today|hôm nay|hom nay|今日|오늘|hoy|aujourd'hui|heute)\b", value):
        start_day = local_today
        end_day = local_today + timedelta(days=1)
    else:
        return None

    if start_day > local_today:
        raise ValueError("Future dates cannot be summarized. Please choose a date up to today.")
    if end_day > local_today + timedelta(days=1):
        end_day = local_today + timedelta(days=1)
    day_count = (end_day - start_day).days
    if day_count < 1 or day_count > max_days:
        raise ValueError(f"Please request a range of {max_days} days or fewer.")
    local_start = datetime.combine(start_day, time.min, tzinfo=zone)
    local_end = datetime.combine(end_day, time.min, tzinfo=zone)
    return HistoryRange(
        start_utc=local_start.astimezone(timezone.utc),
        end_utc=local_end.astimezone(timezone.utc),
        timezone_name=zone.key,
        local_start=local_start,
        local_end=local_end,
    )


_DURATION_PATTERNS = (
    (re.compile(r"\\b(?:last|past|trong|qua)\\s*(\\d{1,2})\\s*(?:hours?|hrs?|h|giờ|gio|tiếng|tieng)\\b", re.I), "hours"),
    (re.compile(r"\\b(\\d{1,2})\\s*(?:h|hr|hrs|hours?|giờ|gio|tiếng|tieng)\\b", re.I), "hours"),
    (re.compile(r"\\b(?:last|past|trong|qua)\\s*(\\d{1,2})\\s*(?:days?|d|ngày|ngay)\\b", re.I), "days"),
    (re.compile(r"\\b(\\d{1,2})\\s*(?:d|days?|ngày|ngay)\\b", re.I), "days"),
)
_WEEK_PATTERNS = re.compile(r"\\b(?:last week|past week|tuần qua|tuan qua|tuần vừa rồi|tuan vua roi|semana pasada|la semaine dernière|letzte woche|先週|지난주)\\b", re.I)


def requested_history_window(text: str, *, max_days: int = 31) -> timedelta | None:
    """Parse explicit rolling windows such as 24h, last 7 days or past week."""
    value = str(text or "").casefold()
    if _WEEK_PATTERNS.search(value):
        return timedelta(days=7)
    for pattern, unit in _DURATION_PATTERNS:
        match = pattern.search(value)
        if not match:
            continue
        amount = max(1, int(match.group(1)))
        if unit == "hours":
            return timedelta(hours=min(amount, max_days * 24))
        return timedelta(days=min(amount, max_days))
    return None
