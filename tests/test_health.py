import unittest

from museum.health import bot_is_ready


class FakeBot:
  def __init__(self, ready=False, cog=True, raises=False):
    self.ready = ready
    self.cog = cog
    self.raises = raises

  def is_ready(self):
    if self.raises:
      raise RuntimeError("not initialized")
    return self.ready

  def get_cog(self, name):
    return object() if self.cog and name == "MuseumGame" else None


class BotReadinessTests(unittest.TestCase):
  def test_ready_only_after_gateway_and_core_cog_are_available(self):
    self.assertTrue(bot_is_ready(FakeBot(ready=True, cog=True)))

  def test_gateway_not_ready_is_not_healthy(self):
    self.assertFalse(bot_is_ready(FakeBot(ready=False, cog=True)))

  def test_missing_core_cog_is_not_healthy(self):
    self.assertFalse(bot_is_ready(FakeBot(ready=True, cog=False)))

  def test_readiness_probe_is_fail_closed(self):
    self.assertFalse(bot_is_ready(FakeBot(raises=True)))


if __name__ == "__main__":
  unittest.main()
