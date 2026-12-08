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


def format_line(counters: dict[str, int], caps: dict[str, int]) -> str:
  parts = [
      f"{tier} **{counters.get(tier, 0)}/{caps[tier]}**"
      for tier in TIER_ORDER
      if tier in caps
  ]
  return " • ".join(parts)
