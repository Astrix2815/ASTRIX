import unittest
from types import SimpleNamespace
from unittest.mock import patch

from _loader import load

activities = load("activities")


class _FakeBot:
    def get_cog(self, name):
        return None


class _FakeContext:
    def __init__(self, command_name):
        self.command = SimpleNamespace(name=command_name)
        self.channel = object()
        self.author = SimpleNamespace(id=123)
        self.sent = []

    async def send(self, message):
        self.sent.append(message)


class ProgressionOwnerGateTests(unittest.IsolatedAsyncioTestCase):
    async def test_owner_progression_sync_bypasses_gameplay_category_gate(self):
        cog = activities.AstralActivities(_FakeBot())
        ctx = _FakeContext("progression_sync")
        with patch.object(activities, "is_allowed_gameplay_channel", return_value=False):
            allowed = await cog.cog_check(ctx)
        self.assertTrue(allowed)
        self.assertEqual(ctx.sent, [])

    async def test_regular_game_command_remains_restricted_to_gameplay_categories(self):
        cog = activities.AstralActivities(_FakeBot())
        ctx = _FakeContext("activities")
        async def fake_language(_user_id):
            return "en"
        cog._language = fake_language
        with patch.object(activities, "is_allowed_gameplay_channel", return_value=False):
            allowed = await cog.cog_check(ctx)
        self.assertFalse(allowed)
        self.assertEqual(len(ctx.sent), 1)
        self.assertIn("designated ASTRIX game categories", ctx.sent[0])


if __name__ == "__main__":
    unittest.main()
