"""Shared look & feel for every ASTRIX embed (pure Python, no discord import)."""

from __future__ import annotations

# Rarity colours (embed side bar / badges). Same on Index, Unlock, Profile, Pull.
RARITY_COLORS = {
    "Common": 0x9AA0B4,
    "Rare": 0x3B9CEB,
    "Epic": 0xA877E8,
    "Legendary": 0xF0A030,
    "Mythic": 0xE8506E,
}
BRAND_COLOR = 0x9B7BFF  # primary accent
GOLD_COLOR = 0xD4AF37  # museum / shop
TIER_ORDER = ["Common", "Rare", "Epic", "Legendary", "Mythic"]


def rarity_color(rarity: str | None) -> int:
  return RARITY_COLORS.get(str(rarity), BRAND_COLOR)


def best_rarity(rarities) -> str | None:
  """Highest rarity in an iterable (unknown names are ignored)."""
  best = -1
  for r in rarities:
    if r in TIER_ORDER:
      best = max(best, TIER_ORDER.index(r))
  return TIER_ORDER[best] if best >= 0 else None


def progress_bar(done: int, total: int, width: int = 10) -> str:
  """Text progress bar such as `█████░░░░░ 50.0%`."""
  total = max(1, int(total))
  frac = min(1.0, max(0.0, int(done) / total))
  filled = int(round(frac * width))
  return f"{'█' * filled}{'░' * (width - filled)} {frac * 100:.1f}%"
