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


def format_probability_line(probabilities: dict[str, float]) -> str:
  """Format a compact, explicit probability line for player-facing embeds."""
  return " • ".join(
      f"{tier}: {probabilities[tier] * 100:.2f}%"
      for tier in TIER_ORDER if tier in probabilities
  )


def format_line(counters: dict[str, int], caps: dict[str, int]) -> str:
  parts = [
      f"{tier} **{counters.get(tier, 0)}/{caps[tier]}**"
      for tier in TIER_ORDER
      if tier in caps
  ]
  return " • ".join(parts)


def roll_bounds(min_tier: str, currency: str) -> tuple[str, str | None]:
  """Coins Epic pity is exact; higher pity tiers retain priority."""
  if currency == "coins" and min_tier == "Epic":
    return "Epic", "Epic"
  return min_tier, None
