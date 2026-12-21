import unittest
from types import SimpleNamespace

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

    async def test_public_gameplay_commands_work_in_any_channel(self):
        cog = activities.AstralActivities(_FakeBot())
        for command_name in ("activities", "progression_sync", "progression_role"):
            with self.subTest(command=command_name):
                ctx = _FakeContext(command_name)
                self.assertTrue(await cog.cog_check(ctx))
                self.assertEqual(ctx.sent, [])

    def test_progression_mutations_keep_explicit_owner_authorization(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "activities.py").read_text(
            encoding="utf-8"
        )
        sync = source.split("async def progression_sync_cmd", 1)[1].split(
            "@progression_sync_cmd.error", 1
        )[0]
        role = source.split("async def progression_role_cmd", 1)[1].split(
            "@progression_role_cmd.error", 1
        )[0]
        admin_group = source.split("async def activities_admin(self, ctx):", 1)[1].split(
            "@activities_admin.command", 1
        )[0]
        self.assertIn("if not await _is_progression_owner(ctx):", sync)
        self.assertIn("@commands.check(_is_progression_owner)", source)
        self.assertIn("if not await _is_progression_owner(ctx):", admin_group)
        self.assertIn("role management command is restricted", role or source)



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


class ArcadeResumeClaimTests(unittest.TestCase):
    def _checkpoint(self, now):
        return {
            "version": 1,
            "updated_at": now - 10,
            "run_id": "run-123",
            "owner_id": 456,
        }

    def test_duplicate_resume_claims_in_one_process_are_rejected(self):
        now = 1_800_000_000
        checkpoint = self._checkpoint(now)

        self.assertTrue(activities._arcade_checkpoint_can_resume(checkpoint, "process-a", now=now))
        self.assertTrue(activities._claim_arcade_resume(checkpoint, "process-a", now=now))
        self.assertFalse(activities._arcade_checkpoint_can_resume(checkpoint, "process-a", now=now))
        self.assertFalse(activities._claim_arcade_resume(checkpoint, "process-a", now=now))
        self.assertEqual(checkpoint["resume_process_id"], "process-a")

    def test_new_process_can_reclaim_after_bot_restart(self):
        now = 1_800_000_000
        checkpoint = self._checkpoint(now)

        self.assertTrue(activities._claim_arcade_resume(checkpoint, "old-process", now=now))
        self.assertTrue(activities._claim_arcade_resume(checkpoint, "new-process", now=now))
        self.assertFalse(activities._claim_arcade_resume(checkpoint, "new-process", now=now))
        self.assertEqual(checkpoint["resume_process_id"], "new-process")

    def test_view_timeout_releases_only_its_matching_run_claim(self):
        now = 1_800_000_000
        checkpoint = self._checkpoint(now)

        self.assertTrue(activities._claim_arcade_resume(checkpoint, "process-a", now=now))
        self.assertFalse(
            activities._release_arcade_resume(checkpoint, "process-b", "run-123")
        )
        self.assertFalse(
            activities._release_arcade_resume(checkpoint, "process-a", "different-run")
        )
        self.assertTrue(
            activities._release_arcade_resume(checkpoint, "process-a", "run-123")
        )
        self.assertNotIn("resume_process_id", checkpoint)
        self.assertTrue(activities._claim_arcade_resume(checkpoint, "process-a", now=now))

    def test_expired_checkpoint_cannot_be_claimed(self):
        now = 1_800_000_000
        checkpoint = self._checkpoint(now)
        checkpoint["updated_at"] = now - activities.ARCADE_CHECKPOINT_MAX_AGE_SECONDS

        self.assertFalse(activities._claim_arcade_resume(checkpoint, "process-a", now=now))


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
