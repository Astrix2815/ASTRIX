"""Pity (guarantee) counters for the Supply Crate pulls.

Pure Python on purpose: no discord imports, so it can be unit-tested anywhere.

Rules (hard pity, one counter per tier):
  * every pull adds 1 to each counter;
  * when a counter reaches its cap, that pull is guaranteed to be at least that
    tier (the highest tier whose cap is reached wins);
  * pulling a tier resets the counters of that tier and of every lower
    guaranteed tier (a Mythic resets Epic, Legendary and Mythic).
"""

from __future__ import annotations

TIER_ORDER = ["Common", "Rare", "Epic", "Legendary", "Mythic"]
DEFAULT_PITY_CAPS = {"Epic": 10, "Legendary": 50, "Mythic": 100}


def _to_int(value, default: int = 0) -> int:
  try:
    return max(0, int(value))
  except (TypeError, ValueError):
    return default


def clean_caps(caps: dict | None) -> dict[str, int]:
  """Return a usable {tier: cap} dict, falling back to the defaults."""
  out: dict[str, int] = {}
  if isinstance(caps, dict):
    for tier in DEFAULT_PITY_CAPS:
      cap = _to_int(caps.get(tier), 0)
      if cap > 0:
        out[tier] = cap
  return out or dict(DEFAULT_PITY_CAPS)


def read_counters(player: dict, caps: dict[str, int]) -> dict[str, int]:
  """Read the player's counters, migrating the legacy single `pity` field."""
  raw = player.get("pity_tiers")
  counters = {tier: 0 for tier in caps}
  if isinstance(raw, dict):
    for tier in caps:
      counters[tier] = _to_int(raw.get(tier))
  elif "Epic" in counters:
    counters["Epic"] = _to_int(player.get("pity"))
  return counters


def write_counters(player: dict, counters: dict[str, int]) -> None:
  """Store the counters (and keep the legacy `pity` field = Epic counter)."""
  player["pity_tiers"] = {tier: int(val) for tier, val in counters.items()}
  player["pity"] = int(counters.get("Epic", 0))


def step(counters: dict[str, int], caps: dict[str, int]) -> str:
  """Advance every counter by one pull; return the minimum tier guaranteed."""
  floor = "Common"
  for tier in TIER_ORDER:
    if tier not in caps:
      continue
    counters[tier] = counters.get(tier, 0) + 1
    if counters[tier] >= caps[tier]:
      floor = tier  # TIER_ORDER is ascending, so the highest tier wins
  return floor


def resolve(counters: dict[str, int], caps: dict[str, int], rarity: str) -> None:
  """Reset the counters that the pulled rarity satisfies."""
  if rarity not in TIER_ORDER:
    return
  got = TIER_ORDER.index(rarity)
  for tier in caps:
    if got >= TIER_ORDER.index(tier):
      counters[tier] = 0


DEFAULT_SOFT_PITY = {"tier": "Mythic", "start": 80, "step": 3.0}


def clean_soft(cfg: dict | None, caps: dict[str, int]) -> dict | None:
  """Validate a soft-pity config; None disables it."""
  if not isinstance(cfg, dict):
    return None
  tier = cfg.get("tier", "Mythic")
  if tier not in caps:
    return None
  try:
    start = int(cfg.get("start", 0))
    step = float(cfg.get("step", 0))
  except (TypeError, ValueError):
    return None
  if start < 1 or start >= caps[tier] or step <= 0:
    return None
  return {"tier": tier, "start": start, "step": step}


def soft_force_chance(
    counters: dict[str, int], soft: dict | None, base_chance: float
) -> float:
  """Probability (0..1) to force the soft-pity tier on this pull.

  Call after `step()`. The counter is then the 1-based pull number since the
  last reset. From `start` on, the target chance is
  max(base, (pull - start + 1) * step) percentage points, so with start 80,
  step 3: pull 80 = 3%, pull 99 = 60%. Because the natural roll still
  happens, the forcing chance is solved so the *total* equals the target.
  """
  if not soft:
    return 0.0
  n = counters.get(soft["tier"], 0)
  if n < soft["start"]:
    return 0.0
  base = min(max(float(base_chance), 0.0), 0.99)
  target = min(1.0, max(base, (n - soft["start"] + 1) * soft["step"] / 100.0))
  return max(0.0, (target - base) / (1.0 - base))


def adjusted_tier_probabilities(
    tier_weights: dict[str, float],
    luck_mult: float = 1.0,
    *,
    min_tier: str = "Common",
    max_tier: str | None = None,
) -> dict[str, float]:
  """Return the exact normalized tier odds used by the Supply Crate roll.

  Luck multiplies Rare+ weights, not percentage points. Pity is deliberately
  excluded; callers should label this as the current base chance before pity.
  """
  low = TIER_ORDER.index(min_tier) if min_tier in TIER_ORDER else 0
  high = TIER_ORDER.index(max_tier) if max_tier in TIER_ORDER else len(TIER_ORDER) - 1
  high = max(low, high)
  allowed = TIER_ORDER[low:high + 1]
  safe_luck = max(0.1, float(luck_mult))
  weights = {
      tier: max(0.0, float(tier_weights.get(tier, 0.0)))
      * (safe_luck if tier in TIER_ORDER[1:] else 1.0)
      for tier in allowed
  }
  total = sum(weights.values())
  if total <= 0:
    weights = {tier: 1.0 for tier in allowed}
    total = float(len(allowed))
  return {tier: value / total for tier, value in weights.items()}


def format_probability_line(probabilities: dict[str, float], language: str | None = None) -> str:
  """Format a compact probability line with localized rarity labels."""
  from museum.i18n import ui_text

  return " • ".join(
      f"{ui_text(language, tier)}: {probabilities[tier] * 100:.2f}%"
      for tier in TIER_ORDER if tier in probabilities
  )


def format_line(counters: dict[str, int], caps: dict[str, int], language: str | None = None) -> str:
  from museum.i18n import ui_text

  parts = [
      f"{ui_text(language, tier)} **{counters.get(tier, 0)}/{caps[tier]}**"
      for tier in TIER_ORDER
      if tier in caps
  ]
  return " • ".join(parts)


def roll_bounds(min_tier: str, currency: str) -> tuple[str, str | None]:
  """Coins Epic pity is exact; higher pity tiers retain priority."""
  if currency == "coins" and min_tier == "Epic":
    return "Epic", "Epic"
  return min_tier, None


# Independent Shards-only full-character pity system.
FULL_CHARACTER_PITY_START = 900
FULL_CHARACTER_PITY_CAP = 1000
# Coins are far easier to replenish, so their full-character guarantee uses
# a separate 5x longer track and never advances the Shards counter.
FULL_CHARACTER_COIN_PITY_START = 4501
FULL_CHARACTER_COIN_PITY_CAP = 5000
FULL_CHARACTER_PITY_TIER_WEIGHTS = {"Common": 55.0, "Rare": 28.0, "Epic": 12.0, "Legendary": 4.0, "Mythic": 1.0}


def clean_full_character_counter(value, cap: int = FULL_CHARACTER_PITY_CAP) -> int:
  """Normalize a persisted full-character pity counter safely."""
  return min(max(0, _to_int(value)), max(1, int(cap)))


def should_reset_full_character_pity(currency: str) -> bool:
  """Only Shards rewards can reset the Shards-only full-character pity."""
  selected = str(currency or "coins").strip().lower()
  return selected in {"shard", "shards", "astral", "astral_shards"}


def advance_full_character_pity(counter: int, currency: str) -> tuple[int, float]:
  """Advance the full-Character guarantee only for Astral Shard pulls.

  Coin pulls keep their own natural full-drop odds but do not progress or
  consume the Shards-only full-character guarantee.
  """
  current = clean_full_character_counter(counter)
  selected = str(currency or "coins").strip().lower()
  if selected not in {"shard", "shards", "astral", "astral_shards"}:
    return current, 0.0
  updated = min(FULL_CHARACTER_PITY_CAP, current + 1)
  return updated, full_character_soft_pity_chance(updated)


def full_character_soft_pity_chance(counter: int) -> float:
  """Pity trigger chance: 1% at pull 900, +1pp per pull, 100% at 1000."""
  current = clean_full_character_counter(counter)
  if current < FULL_CHARACTER_PITY_START:
    return 0.0
  return min(1.0, (current - FULL_CHARACTER_PITY_START + 1) / 100.0)


def clean_coin_full_character_counter(value) -> int:
  """Normalize the separate Coin-only full-character counter."""
  return clean_full_character_counter(value, FULL_CHARACTER_COIN_PITY_CAP)


def advance_coin_full_character_pity(counter: int, currency: str) -> tuple[int, float]:
  """Advance the Coin full-character guarantee on Coins pulls only."""
  current = clean_coin_full_character_counter(counter)
  if str(currency or "").strip().lower() not in {"coin", "coins", "c"}:
    return current, 0.0
  updated = min(FULL_CHARACTER_COIN_PITY_CAP, current + 1)
  return updated, coin_full_character_soft_pity_chance(updated)


def coin_full_character_soft_pity_chance(counter: int) -> float:
  """0.2% at pull 4,501, increasing to a guaranteed full Character at 5,000."""
  current = clean_coin_full_character_counter(counter)
  if current < FULL_CHARACTER_COIN_PITY_START:
    return 0.0
  return min(1.0, (current - FULL_CHARACTER_COIN_PITY_START + 1) / 500.0)


def full_character_natural_rate(currency: str, rarity: str) -> float:
  """Natural full-character chance for a rolled Character entry."""
  rates = {
      "coins": {"Common": 0.018, "Rare": 0.010, "Epic": 0.004, "Legendary": 0.0018, "Mythic": 0.0008},
      "shards": {"Common": 0.0225, "Rare": 0.0125, "Epic": 0.005, "Legendary": 0.00225, "Mythic": 0.001},
  }
  cur = "shards" if str(currency).lower() in ("shards", "shard", "astral_shards", "astral") else "coins"
  return rates[cur].get(str(rarity), rates[cur]["Common"])


def full_character_tier_weights(available_tiers=None) -> dict[str, float]:
  """Return pity reward weights, descending from Common to Mythic."""
  available = set(available_tiers) if available_tiers is not None else set(FULL_CHARACTER_PITY_TIER_WEIGHTS)
  weights = {tier: weight for tier, weight in FULL_CHARACTER_PITY_TIER_WEIGHTS.items() if tier in available}
  return weights or {"Common": 1.0}


def coin_full_character_progress_line(counter: int, language: str | None = None) -> str:
  """Localized progress bar for the longer Coin-only complete-Character guarantee."""
  from museum.i18n import ui_text

  current = clean_coin_full_character_counter(counter)
  filled = min(10, current // 500)
  bar = "▰" * filled + "▱" * (10 - filled)
  if current >= FULL_CHARACTER_COIN_PITY_CAP:
    status = ui_text(language, "GUARANTEED")
  elif current >= FULL_CHARACTER_COIN_PITY_START:
    status = ui_text(
        language, "Soft pity active · {chance}% trigger chance"
    ).format(chance=f"{coin_full_character_soft_pity_chance(current) * 100:.1f}")
  else:
    status = ui_text(language, "Soft pity at {start}").format(
        start=f"{FULL_CHARACTER_COIN_PITY_START:,}"
    )
  heading = ui_text(
      language, "Coin Full Character: **{current}/{cap}**"
  ).format(
      current=f"{current:,}", cap=f"{FULL_CHARACTER_COIN_PITY_CAP:,}"
  )
  return f"{heading}\n{bar}  **{current / FULL_CHARACTER_COIN_PITY_CAP * 100:.1f}%** · {status}"


def full_character_progress_line(counter: int, language: str | None = None) -> str:
  """Readable, localized progress bar for the independent Shards-only guarantee."""
  from museum.i18n import ui_text

  current = clean_full_character_counter(counter)
  filled = min(10, current // 100)
  bar = "▰" * filled + "▱" * (10 - filled)
  if current >= FULL_CHARACTER_PITY_CAP:
    status = ui_text(language, "GUARANTEED")
  elif current >= FULL_CHARACTER_PITY_START:
    status = ui_text(
        language, "Soft pity active · {chance}% trigger chance"
    ).format(chance=f"{full_character_soft_pity_chance(current) * 100:.0f}")
  else:
    status = ui_text(language, "Soft pity at {start}").format(
        start=f"{FULL_CHARACTER_PITY_START:,}"
    )
  heading = ui_text(
      language, "Full Character: **{current}/{cap}**"
  ).format(
      current=f"{current:,}", cap=f"{FULL_CHARACTER_PITY_CAP:,}"
  )
  return f"{heading}\n{bar}  **{current / FULL_CHARACTER_PITY_CAP * 100:.1f}%** · {status}"
