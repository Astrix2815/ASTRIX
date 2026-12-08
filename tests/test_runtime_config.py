import unittest

from museum.runtime_config import resolve_discord_token


class DiscordTokenConfigTests(unittest.TestCase):
  def test_prefers_primary_variable(self):
    token, source = resolve_discord_token({
        "DISCORD_TOKEN": "primary-token",
        "BOT_TOKEN": "fallback-token",
    })
    self.assertEqual(token, "primary-token")
    self.assertEqual(source, "DISCORD_TOKEN")

  def test_ignores_blank_primary_and_uses_alias(self):
    token, source = resolve_discord_token({
        "DISCORD_TOKEN": "   ",
        "BOT_TOKEN": " alias-token ",
    })
    self.assertEqual(token, "alias-token")
    self.assertEqual(source, "BOT_TOKEN")

  def test_strips_accidental_quotes(self):
    token, source = resolve_discord_token({"TOKEN": '" quoted-token "'})
    self.assertEqual(token, "quoted-token")
    self.assertEqual(source, "TOKEN")

  def test_returns_none_without_token(self):
    self.assertEqual(resolve_discord_token({"DISCORD_TOKEN": ""}), (None, None))


if __name__ == "__main__":
  unittest.main()
