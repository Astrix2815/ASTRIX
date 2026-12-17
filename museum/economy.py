"""Small, deterministic helpers for economy timers and streaks."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def expedition_elapsed_hours(
    started_at: str,
    *,
    max_hours: float,
    minimum_seconds: int = 180,
    now: datetime | None = None,
) -> float | None:
  """Return capped expedition duration, or None until its minimum duration.

  Stored timestamps are currently local naive datetimes. Aware timestamps are
  normalized against an aware current time when supplied.
  """
  try:
    started = datetime.fromisoformat(str(started_at))
    current = now or datetime.now(started.tzinfo)
    if started.tzinfo is None and current.tzinfo is not None:
      started = started.replace(tzinfo=current.tzinfo)
    elif started.tzinfo is not None and current.tzinfo is None:
      current = current.replace(tzinfo=started.tzinfo)
    elapsed = (current - started).total_seconds()
  except (TypeError, ValueError, OverflowError):
    return None

  if elapsed < minimum_seconds:
    return None
  return min(max(0.0, float(max_hours)), elapsed / 3600.0)


def daily_streak_for_claim(
    last_claim: str | None,
    current_streak: int,
    *,
    today: date | None = None,
) -> int:
  """Increment only on consecutive calendar days; otherwise restart at one."""
  today = today or date.today()
  try:
    previous = date.fromisoformat(str(last_claim))
  except (TypeError, ValueError):
    return 1

  if previous == today:
    return max(1, int(current_streak))
  if previous == today - timedelta(days=1):
    return max(0, int(current_streak)) + 1
  return 1


def parse_pull_arguments(count: str | None, currency: str | None = "coins") -> tuple[int, str]:
  """Accept 'a pull 50 shards', 'a pull shards 50', and default to Coins."""
  count_token = str(count or "").strip().lower()
  currency_token = str(currency or "").strip().lower()
  shard_tokens = {"shard", "shards", "astral", "astral_shard", "astral_shards"}
  coin_tokens = {"coin", "coins", "c"}

  if count_token in shard_tokens | coin_tokens:
    selected_currency = "shards" if count_token in shard_tokens else "coins"
    amount_token = currency_token
    if amount_token in shard_tokens | coin_tokens or not amount_token:
      amount_token = "1"
  else:
    selected_currency = "shards" if currency_token in shard_tokens else "coins"
    amount_token = count_token or "1"
    if amount_token in shard_tokens | coin_tokens:
      selected_currency = "shards" if amount_token in shard_tokens else "coins"
      amount_token = "1"

  try:
    amount = int(amount_token)
  except (TypeError, ValueError):
    amount = 1
  return max(1, min(100, amount)), selected_currency


def player_local_date(timezone_name: str | None = None, *, now: datetime | None = None) -> date:
  """Return the calendar date in a player's IANA timezone.

  Invalid or unset preferences safely fall back to the host's local timezone,
  preserving legacy behaviour for players who have not selected a timezone.
  Naive test timestamps are treated as host-local time.
  """
  current = now or datetime.now().astimezone()
  if current.tzinfo is None:
    current = current.astimezone()
  name = str(timezone_name or "").strip()
  if name:
    try:
      return current.astimezone(ZoneInfo(name)).date()
    except (ZoneInfoNotFoundError, ValueError, TypeError):
      pass
  return current.astimezone().date()


def geode_drop_weights(event_active: bool) -> tuple[tuple[str, ...], tuple[int, ...]]:
  """Return eligible expedition Geode drops; Primordial is event-exclusive."""
  if event_active:
    return ("rough", "astral", "primordial"), (60, 30, 10)
  return ("rough", "astral"), (75, 25)
