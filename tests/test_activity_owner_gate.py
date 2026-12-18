import unittest
from types import SimpleNamespace
from unittest.mock import patch

from _loader import load

activities = load("activities")


class _FakeBot:
    async def is_owner(self, user):
        return getattr(user, "id", None) == 999

    async def application_info(self):
        return SimpleNamespace(owner=SimpleNamespace(id=999), team=None)

    def get_cog(self, name):
        return None


class _FakeContext:
    def __init__(self, command_name="progression_sync", user_id=123,
                 guild_owner_id=123, administrator=False, guild_id=456):
        self.command = SimpleNamespace(name=command_name, qualified_name=command_name)
        self.channel = object()
        self.author = SimpleNamespace(
            id=user_id,
            guild_permissions=SimpleNamespace(administrator=administrator),
        )
        self.guild = SimpleNamespace(owner_id=guild_owner_id, id=guild_id)
        self.bot = _FakeBot()
        self.sent = []

    async def send(self, message):
        self.sent.append(message)


class ProgressionOwnerGateTests(unittest.IsolatedAsyncioTestCase):
    async def test_server_owner_is_authorized(self):
        ctx = _FakeContext(user_id=123, guild_owner_id=123)
        self.assertTrue(await activities._is_progression_owner(ctx))

    async def test_server_administrator_is_authorized(self):
        ctx = _FakeContext(user_id=123, guild_owner_id=777, administrator=True)
        self.assertTrue(await activities._is_progression_owner(ctx))

    async def test_application_owner_is_authorized(self):
        ctx = _FakeContext(user_id=999, guild_owner_id=777)
        self.assertTrue(await activities._is_progression_owner(ctx))

    async def test_regular_member_is_not_authorized(self):
        ctx = _FakeContext(user_id=123, guild_owner_id=777)
        self.assertFalse(await activities._is_progression_owner(ctx))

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



class ArcadeCheckpointPolicyTests(unittest.TestCase):
    def test_checkpoint_is_live_within_its_24_hour_resume_window(self):
        now = 1_800_000_000
        checkpoint = {"version": 1, "updated_at": now - 60}
        self.assertTrue(activities._arcade_checkpoint_is_live(checkpoint, now=now))

    def test_checkpoint_expires_at_24_hours_and_future_timestamps_are_rejected(self):
        now = 1_800_000_000
        expired = {"version": 1, "updated_at": now - activities.ARCADE_CHECKPOINT_MAX_AGE_SECONDS}
        future = {"version": 1, "updated_at": now + 1}
        self.assertFalse(activities._arcade_checkpoint_is_live(expired, now=now))
        self.assertFalse(activities._arcade_checkpoint_is_live(future, now=now))

    def test_malformed_checkpoints_fail_closed_without_raising(self):
        for checkpoint in (
            None, [], {}, {"version": "broken", "updated_at": 1},
            {"version": 1, "updated_at": "not-a-time"},
        ):
            with self.subTest(checkpoint=checkpoint):
                self.assertFalse(activities._arcade_checkpoint_is_live(checkpoint, now=100))


class ActivityResponsiveLayoutTests(unittest.TestCase):
    def test_intro_actions_are_side_by_side_on_pc_and_stacked_on_phone(self):
        pc = activities.ActivityIntroView(None, 123, "en", "memory")
        phone = activities.ActivityIntroView(None, 123, "en", "memory", phone_mode=True)
        pc_rows = {item.label: item.row for item in pc.children}
        phone_rows = {item.label: item.row for item in phone.children}
        self.assertEqual(pc_rows["Choose Difficulty"], 0)
        self.assertEqual(pc_rows["Back to Hub"], 0)
        self.assertEqual(phone_rows["Choose Difficulty"], 0)
        self.assertEqual(phone_rows["Back to Hub"], 1)

    def test_result_actions_are_side_by_side_on_pc_and_stacked_on_phone(self):
        pc = activities.ActivityResultView(None, 123, "en", "memory", "easy")
        phone = activities.ActivityResultView(None, 123, "en", "memory", "easy", phone_mode=True)
        pc_rows = {item.label: item.row for item in pc.children}
        phone_rows = {item.label: item.row for item in phone.children}
        self.assertEqual(pc_rows["Practice Again"], 0)
        self.assertEqual(pc_rows["Back to Hub"], 0)
        self.assertEqual(phone_rows["Practice Again"], 0)
        self.assertEqual(phone_rows["Back to Hub"], 1)


if __name__ == "__main__":
    unittest.main()
