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

  Invalid or unset preferences use UTC. This keeps global player streaks
  deterministic across Railway/container timezone changes; players can choose
  their own IANA timezone to align reset time with their local calendar.
  """
  current = now or datetime.now().astimezone()
  if current.tzinfo is None:
    current = current.astimezone()
  name = str(timezone_name or "UTC").strip() or "UTC"
  try:
    return current.astimezone(ZoneInfo(name)).date()
  except (ZoneInfoNotFoundError, ValueError, TypeError):
    return current.astimezone(ZoneInfo("UTC")).date()


def geode_drop_weights(event_active: bool) -> tuple[tuple[str, ...], tuple[int, ...]]:
  """Return eligible expedition Geode drops; Primordial is event-exclusive."""
  if event_active:
    return ("rough", "astral", "primordial"), (60, 30, 10)
  return ("rough", "astral"), (75, 25)


def geode_full_unlock_chance(
    stone_config: dict,
    entry_info: dict | None = None,
    *,
    has_luck_charm: bool = False,
) -> float:
  """Return the effective full-unlock chance for a Geode result.

  Character odds are configured independently from the unchanged odds for
  Armaments and other entries. The existing Luck Charm bonus applies to both.
  """
  stone = stone_config if isinstance(stone_config, dict) else {}
  info = entry_info if isinstance(entry_info, dict) else {}
  section = str(info.get("section") or "").strip().lower()
  is_character = section in {"character", "characters"}
  key = "full_character_chance" if is_character else "full_item_chance"
  try:
    chance = float(stone.get(key, stone.get("full_item_chance", 0.60)))
  except (TypeError, ValueError):
    chance = 0.60
  if has_luck_charm:
    chance += 0.10
  return min(0.95, max(0.0, chance))
