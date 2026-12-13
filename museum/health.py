"""Small, dependency-light process readiness checks for hosting health probes."""


def bot_is_ready(bot) -> bool:
  """Return true only when Discord is connected and the core game cog is loaded."""
  try:
    return bool(bot.is_ready() and bot.get_cog("MuseumGame") is not None)
  except Exception:
    return False
