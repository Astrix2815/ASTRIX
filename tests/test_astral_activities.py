import asyncio
import random
import time
import re
import unittest
from datetime import datetime, timezone
from unittest.mock import patch, AsyncMock
from types import SimpleNamespace

from _loader import load

activities = load("activities")
config = load("config")
from museum.i18n import ui_text
from museum.help_i18n import help_text
from museum.arcade_session import build_session
from museum.arcade_discord import ArcadeSessionView
from museum.activities_telemetry import record_activity_event


class ArcadeResumeIntegrationTests(unittest.IsolatedAsyncioTestCase):
    class _Game:
        def __init__(self, data):
            self.data = data
            self.lock = asyncio.Lock()
            self.saved = 0

        def _user_lock(self, _uid):
            return self.lock

        def _load_saves(self):
            return self.data

        def _get_player(self, uid, data):
            return data.setdefault(str(uid), {})

        async def _save_data(self, data):
            self.saved += 1

    class _Response:
        def __init__(self):
            self.done = False
            self.defer_kwargs = None

        def is_done(self):
            return self.done

        async def defer(self, **kwargs):
            self.done = True
            self.defer_kwargs = kwargs

    class _Interaction:
        def __init__(self, user_id=42):
            self.user = SimpleNamespace(id=user_id)
            self.guild = None
            self.guild_id = None
            self.channel = None
            self.message = SimpleNamespace(flags=SimpleNamespace(ephemeral=True))
            self.response = ArcadeResumeIntegrationTests._Response()
            self.edited = None

        async def edit_original_response(self, **kwargs):
            self.edited = kwargs

    async def test_concurrent_resume_requests_create_only_one_live_view(self):
        player = {"language": "en", "phone_mode": False}
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: None))
        game = self._Game({"42": player})
        cog._game = lambda: game

        original = ArcadeSessionView(
            cog, 42, "en", "raid",
            build_session("raid", "expert", "concurrent-resume"),
            reward=35, reward_eligible=True, phone_mode=False,
        )
        checkpoint = original.to_checkpoint()
        checkpoint["updated_at"] = time.time()
        player["astral_arcade_active_session"] = checkpoint

        started = []

        async def fake_start(view, interaction):
            started.append((view, interaction))
            await asyncio.sleep(0)

        interactions = (self._Interaction(), self._Interaction())
        with patch.object(ArcadeSessionView, "start", new=fake_start):
            await asyncio.gather(*(
                cog.resume_session(interaction) for interaction in interactions
            ))

        self.assertEqual(len(started), 1)
        self.assertEqual(
            player["astral_arcade_active_session"]["resume_process_id"],
            activities.ARCADE_RESUME_PROCESS_ID,
        )
        telemetry = player["astral_activity_telemetry"]["games"]["raid"]
        self.assertEqual(telemetry["resumes"], 1)
        rejected = [
            interaction for interaction in interactions
            if interaction.edited and "already open or another Resume action is in progress" in
            str(interaction.edited.get("content", ""))
        ]
        self.assertEqual(len(rejected), 1)

    async def test_resume_restores_checkpoint_and_records_original_tier_for_all_games(self):
        game_matrix = (
            ("memory", "paradox", "master"),
            ("expedition", "fracture", "impossible"),
            ("cipher", "cipher", "nightmare"),
            ("raid", "raid", "expert"),
        )

        for record_key, engine_game, tier in game_matrix:
            with self.subTest(game=record_key, tier=tier):
                player = {"language": "vi", "phone_mode": True}
                started_at = time.time() - 300
                record_activity_event(
                    player, "started", record_key,
                    difficulty=tier, phone_mode=False,
                    reward_eligible=True, now=started_at,
                )

                cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: None))
                game = self._Game({"42": player})
                cog._game = lambda: game

                original = ArcadeSessionView(
                    cog, 42, "en", record_key,
                    build_session(engine_game, tier, f"resume-integration-{record_key}"),
                    reward=35, reward_eligible=True, phone_mode=False,
                )
                original.session.current_index = 1
                original.session.attempts = 2
                original.session.wrong_answers = 1
                original.session.correct_answers = 1
                original.pinned_indices = [0]
                original.run_id = f"run-{record_key}"

                if record_key == "memory":
                    original.paradox_compared = True
                elif record_key == "expedition":
                    original.fracture_connected = {0, 1}
                    original.fracture_isolated_index = 2
                    original.fracture_angles = [120, 90, 120, 120, 120, 120, 120, 120, 120, 120, 120, 120, 120, 120]
                    original.fracture_history = [{
                        "connected": {0, 1},
                        "isolated": 2,
                        "angles": list(original.fracture_angles),
                        "passed": True,
                        "stabilized": False,
                    }]
                elif record_key == "cipher":
                    original.cipher_candidate_key = "ORION"
                    original.cipher_transform_ready = True
                    original.cipher_transformed_text = "ASTRAL ARCHIVE"
                elif record_key == "raid":
                    original.raid_turn = 1
                    original.raid_boss_hp -= 40
                    original.raid_player_hp -= 8
                    original.raid_energy = max(0, original.raid_energy - 1)
                    original.raid_action = "defend"
                    original.raid_log = ["Turn 1: DEFEND against CHARGE."]

                checkpoint = original.to_checkpoint()
                self.assertEqual(checkpoint["difficulty"], tier)
                # Existing production checkpoints stored difficulty in the
                # nested ArcadeSession payload. Resume must remain compatible.
                checkpoint.pop("difficulty")
                checkpoint["updated_at"] = time.time()
                player["astral_arcade_active_session"] = checkpoint

                restored_views = []

                async def fake_start(view, interaction):
                    restored_views.append(view)

                interaction = self._Interaction()
                with patch.object(ArcadeSessionView, "start", new=fake_start):
                    await cog.resume_session(interaction)

                self.assertEqual(len(restored_views), 1)
                restored = restored_views[0]
                self.assertEqual(restored.record_key, record_key)
                self.assertEqual(restored.run_id, f"run-{record_key}")
                self.assertEqual(restored.session.game, engine_game)
                self.assertEqual(restored.session.difficulty, tier)
                self.assertEqual(restored.session.current_index, 1)
                self.assertEqual(restored.session.attempts, 2)
                self.assertEqual(restored.session.current.prompt, original.session.current.prompt)
                self.assertTrue(restored.reward_eligible)
                self.assertEqual(restored.reward, 35)
                self.assertEqual(restored.phone_mode, True)
                self.assertEqual(
                    player["astral_arcade_active_session"]["resume_process_id"],
                    activities.ARCADE_RESUME_PROCESS_ID,
                )

                telemetry = player["astral_activity_telemetry"]["games"][record_key]
                self.assertEqual(telemetry["resumes"], 1)
                self.assertEqual(telemetry["difficulty_stats"][tier]["resumes"], 1)
                self.assertEqual(
                    player["astral_activity_sessions"][record_key]["started_at"],
                    started_at,
                )
                self.assertGreaterEqual(game.saved, 2)

                if record_key == "memory":
                    self.assertTrue(restored.paradox_compared)
                    self.assertEqual(restored.pinned_indices, [0])
                elif record_key == "expedition":
                    self.assertEqual(restored.fracture_connected, {0, 1})
                    self.assertEqual(restored.fracture_isolated_index, 2)
                    self.assertEqual(len(restored.fracture_history), 1)
                elif record_key == "cipher":
                    self.assertEqual(restored.cipher_candidate_key, "ORION")
                    self.assertTrue(restored.cipher_transform_ready)
                    self.assertEqual(restored.cipher_transformed_text, "ASTRAL ARCHIVE")
                elif record_key == "raid":
                    self.assertEqual(restored.raid_turn, 1)
                    self.assertEqual(restored.raid_action, "defend")
                    self.assertEqual(len(restored.raid_log), 1)

    async def test_concurrent_resume_clicks_claim_only_one_view_for_a_run(self):
        player = {"language": "en", "phone_mode": False}
        started_at = time.time() - 90
        record_activity_event(
            player, "started", "raid", difficulty="expert",
            reward_eligible=True, now=started_at,
        )
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: None))
        game = self._Game({"42": player})
        cog._game = lambda: game

        original = ArcadeSessionView(
            cog, 42, "en", "raid",
            build_session("raid", "expert", "concurrent-resume-raid"),
            reward=35, reward_eligible=True,
        )
        original.run_id = "concurrent-run-raid"
        checkpoint = original.to_checkpoint()
        checkpoint["updated_at"] = time.time()
        player["astral_arcade_active_session"] = checkpoint

        restored_views = []

        async def fake_start(view, _interaction):
            await asyncio.sleep(0)
            restored_views.append(view)

        interactions = (self._Interaction(), self._Interaction())
        with patch.object(ArcadeSessionView, "start", new=fake_start):
            await asyncio.gather(*(cog.resume_session(item) for item in interactions))

        self.assertEqual(len(restored_views), 1)
        self.assertEqual(restored_views[0].run_id, "concurrent-run-raid")
        rejected = [
            item for item in interactions
            if item.edited and "already open or another Resume action is in progress" in item.edited.get("content", "")
        ]
        self.assertEqual(len(rejected), 1)
        self.assertEqual(
            player["astral_arcade_active_session"]["resume_process_id"],
            activities.ARCADE_RESUME_PROCESS_ID,
        )
        telemetry = player["astral_activity_telemetry"]["games"]["raid"]
        self.assertEqual(telemetry["resumes"], 1)



    async def test_resume_claim_is_released_on_view_timeout_and_can_be_reclaimed(self):
        player = {"language": "en", "phone_mode": False}
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: None))
        game = self._Game({"42": player})
        cog._game = lambda: game

        original = ArcadeSessionView(
            cog, 42, "en", "raid",
            build_session("raid", "expert", "timeout-release-raid"),
            reward=35, reward_eligible=True,
        )
        original.run_id = "timeout-release-run"
        checkpoint = original.to_checkpoint()
        checkpoint["updated_at"] = time.time()
        checkpoint["resume_process_id"] = activities.ARCADE_RESUME_PROCESS_ID
        player["astral_arcade_active_session"] = checkpoint

        timed_out_view = ArcadeSessionView.from_checkpoint(cog, checkpoint)
        await timed_out_view.on_timeout()

        released = player["astral_arcade_active_session"]
        self.assertNotIn("resume_process_id", released)
        self.assertEqual(released["run_id"], "timeout-release-run")
        self.assertTrue(released["reward_eligible"])

        restored_views = []

        async def fake_start(view, _interaction):
            restored_views.append(view)

        interaction = self._Interaction()
        with patch.object(ArcadeSessionView, "start", new=fake_start):
            await cog.resume_session(interaction)

        self.assertEqual(len(restored_views), 1)
        self.assertEqual(restored_views[0].run_id, "timeout-release-run")
        self.assertEqual(
            player["astral_arcade_active_session"]["resume_process_id"],
            activities.ARCADE_RESUME_PROCESS_ID,
        )
        self.assertTrue(player["astral_arcade_active_session"]["reward_eligible"])
        telemetry = player["astral_activity_telemetry"]["games"]["raid"]
        self.assertEqual(telemetry["resumes"], 1)


    async def test_resume_transfers_existing_in_process_view_from_hub(self):
        player = {"language": "en", "phone_mode": False}
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: None))
        game = self._Game({"42": player})
        cog._game = lambda: game

        original = ArcadeSessionView(
            cog, 42, "en", "raid",
            build_session("raid", "expert", "resume-live-view"),
            reward=35, reward_eligible=True, phone_mode=False,
        )
        original.run_id = "live-process-transfer"
        checkpoint = original.to_checkpoint()
        checkpoint["updated_at"] = time.time()
        checkpoint["resume_process_id"] = activities.ARCADE_RESUME_PROCESS_ID
        player["astral_arcade_active_session"] = checkpoint
        original.message = SimpleNamespace(edit=AsyncMock())
        cog.register_arcade_view(original)

        restored = []

        async def fake_start(view, _interaction):
            restored.append(view)
            cog.register_arcade_view(view)

        interaction = self._Interaction()
        with patch.object(ArcadeSessionView, "start", new=fake_start):
            await cog.resume_session(interaction)

        self.assertEqual(len(restored), 1)
        self.assertEqual(restored[0].run_id, original.run_id)
        self.assertIs(cog._active_arcade_view(42, original.run_id), restored[0])
        self.assertTrue(original.finished)
        original.message.edit.assert_awaited_once_with(view=None)
        self.assertEqual(
            player["astral_activity_telemetry"]["games"]["raid"]["resumes"], 1,
        )

    def test_hub_offers_resume_for_a_live_view_saved_by_this_process(self):
        player = {"language": "en", "phone_mode": False}
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: None))
        view = ArcadeSessionView(
            cog, 42, "en", "raid",
            build_session("raid", "expert", "hub-resume-live-view"),
            reward=35, reward_eligible=True,
        )
        checkpoint = view.to_checkpoint()
        checkpoint["updated_at"] = time.time()
        checkpoint["resume_process_id"] = activities.ARCADE_RESUME_PROCESS_ID
        cog.register_arcade_view(view)
        self.assertTrue(cog._arcade_resume_available(42, checkpoint))
        self.assertFalse(cog._arcade_resume_available(42, None))

class ActivityNavigationLayoutTests(unittest.TestCase):
    def test_activity_views_use_selectors_instead_of_button_grids(self):
        cog = SimpleNamespace()
        hub = activities.ActivitiesHub(cog, 42, "en")
        difficulty = activities.ActivityDifficultyView(cog, 42, "en", "memory")
        game = activities.ActivityGameView(
            cog, 42, "en", "memory", "✦", ["✦", "◇", "⌘", "⚔"],
            30, "The constellation is aligned.",
        )
        encounters = [
            ("Read the scan", "North", ["North", "East", "South", "West"], "North is clear."),
            ("Read the scan", "East", ["North", "East", "South", "West"], "East is clear."),
            ("Read the scan", "West", ["North", "East", "South", "West"], "West is clear."),
        ]
        raid = activities.RaidBattleView(cog, 42, "en", encounters)

        self.assertEqual(len(hub.children), 5)
        self.assertEqual(sum(type(item).__name__ == "Select" for item in hub.children), 1)
        self.assertEqual(sum(type(item).__name__ == "Button" for item in hub.children), 4)
        self.assertEqual([item.row for item in hub.children if type(item).__name__ == "Button"], [0, 0, 0, 0])
        # Every hub button must use a real Unicode emoji accepted by Discord, not decorative glyphs.
        # Discord may normalize emoji presentation by dropping VS16; compare
        # the semantic glyph rather than requiring one Unicode presentation.
        self.assertEqual(
            [str(item.emoji).replace("\\ufe0f", "") for item in hub.children
             if type(item).__name__ == "Button"],
            ["✨", "🧭", "🔐", "⚔"],
        )
        for view in (difficulty, game, raid):
            with self.subTest(view=type(view).__name__):
                self.assertEqual(sum(type(item).__name__ == "Select" for item in view.children), 1)
                self.assertLessEqual(len(view.children), 2)
                self.assertEqual(sum(type(item).__name__ == "Button" for item in view.children), 1)

    def test_activity_views_keep_phone_and_pc_actions_on_separate_rows(self):
        cog = SimpleNamespace()
        for phone_mode in (False, True):
            hub = activities.ActivitiesHub(cog, 42, "en", phone_mode=phone_mode)
            intro = activities.ActivityIntroView(cog, 42, "en", "memory", phone_mode=phone_mode)
            difficulty = activities.ActivityDifficultyView(
                cog, 42, "en", "memory", phone_mode=phone_mode,
            )
            result = activities.ActivityResultView(
                cog, 42, "en", "memory", "medium", phone_mode=phone_mode,
            )
            views = (hub, intro, difficulty, result)
            with self.subTest(phone_mode=phone_mode):
                for view in views:
                    rows = [item.row for item in view.children if item.row is not None]
                    self.assertTrue(all(0 <= row <= 4 for row in rows))
                    self.assertLessEqual(len(view.children), 5)
                self.assertEqual(intro.children[0].row, 0)
                self.assertEqual(intro.children[1].row, 1 if phone_mode else 0)
                self.assertEqual(difficulty.children[-1].row, 1)
                self.assertEqual(result.children[-1].row, 1 if phone_mode else 0)
                self.assertEqual(hub.children[-1].row, 2 if phone_mode else 1)
                button_rows = [item.row for item in hub.children if type(item).__name__ == "Button"]
                self.assertEqual(button_rows, [0, 0, 1, 1] if phone_mode else [0, 0, 0, 0])

    def test_activity_recovery_and_private_dm_copy_is_localized(self):
        phrases = (
            "This action is already being processed.",
            "This activity hit an error. Your reward eligibility is unchanged; return to the hub and try again.",
            "This Arcade screen hit an error. Please return to the hub and try again.",
            "The answer form is already open.",
            "I've sent your private Astral Arcade panel in direct messages.",
            "I couldn't send your private Arcade panel. Enable direct messages from this server, then try again.",
            "This challenge has already ended.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)

    def test_all_arcade_game_titles_are_localized_in_all_supported_languages(self):
        titles = (
            "Astral Paradox", "Astral Cipher",
            "Geode: Fracture Protocol", "Astral Raid",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for title in titles:
                with self.subTest(locale=locale, title=title):
                    self.assertNotEqual(activities._activity_text(locale, title), title)

    def test_arcade_mission_briefings_are_localized_in_all_supported_languages(self):
        briefings = (
            "Reconstruct the event order from verified temporal constraints, then identify the single contradictory record.",
            "Recover the repeating key, reverse the Vigenere layer, undo the Caesar shift, and verify the checksum.",
            "Audit crystal loads, isolate the overloaded link, connect every stable link, and align the misdirected node.",
            "Read each Warden telegraph: defend against CHARGE, interrupt CHANNEL, and strike during GUARD.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in briefings:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)

    def test_activity_selector_labels_are_localized_in_all_phone_languages(self):
        phrases = (
            "Choose an activity", "More options", "Choose your answer",
            "Choose your target", "Display Profile",
            "Choose a tactical action first.",
            "Choose one of four games, then select one of six difficulty tiers.",
            "Compare two pinned facts before submitting.",
            "CAUSAL COMPARISON VERIFIED",
            "Neither pinned record resolves the contradiction. Unpin one and inspect another record.",
            "Target the Warden only during GUARD.",
            "Performance Score", "Hint Penalty",
            "Hints reduce performance score; AP rewards are unchanged.",
            "Encounter", "Encounters", "Correct answers", "Hints used",
            "Selected record", "Pinned facts", "Selected node", "Isolated",
            "Checksum", "Accepted", "Warden", "Intent", "Order", "Unselected",
            "Passed", "EVIDENCE SELECTED", "CRYSTAL NODE SELECTED",
            "SIGNAL TRANSFORMED", "CHECKSUM VERIFIED", "WARDEN CORE TARGETED",
            "STRUCTURAL EDITING", "LINK CONNECTED", "LINK ISOLATED",
            "LAST ACTION UNDONE", "KEY ACCEPTED", "KEY REJECTED",
            "RESONANCE STABILIZED", "SIMULATION PASSED", "STABILIZATION FAILED",
            "FAILURE RECOVERY", "TACTICAL VICTORY", "TACTICAL FAILURE",
            "FACT UNPINNED", "FACT PINNED", "CORRECT · NEXT ENCOUNTER",
            "INCORRECT · RETRY AVAILABLE", "Tactical Order", "Warden Phase",
            "SESSION RESULTS",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)


class ArcadeDifficultySelectorTests(unittest.TestCase):
    def test_arcade_difficulty_selector_has_only_six_canonical_tiers(self):
        view = activities.ActivityDifficultyView(
            None, 42, "en", "cipher", reward_eligible=True, phone_mode=True,
        )
        selector = next(item for item in view.children if type(item).__name__ == "Select")
        self.assertEqual(
            [option.value for option in selector.options],
            ["initiate", "adept", "expert", "master", "nightmare", "impossible"],
        )


class AnswerModalLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_activity_modal_can_be_opened_repeatedly_after_dismissal(self):
        class FakeCog:
            async def _interaction_allowed(self, interaction):
                return True

        class FakeResponse:
            def __init__(self):
                self.modals = []

            async def send_modal(self, modal):
                self.modals.append(modal)

            async def send_message(self, *args, **kwargs):
                raise AssertionError("The answer modal should be allowed to open")

        interaction = SimpleNamespace(user=SimpleNamespace(id=42), response=FakeResponse())
        view = activities.ActivityGameView(
            FakeCog(), 42, "en", "cipher", "19", ["19", "20", "21"],
            30, "Solution: 19", difficulty="impossible",
        )
        await view._enter_answer(interaction)
        await view._enter_answer(interaction)

        self.assertEqual(len(interaction.response.modals), 2)
        self.assertNotIn("modal_open", vars(view))
        self.assertEqual(
            interaction.response.modals[0].custom_id,
            interaction.response.modals[1].custom_id,
        )

    async def test_failed_modal_launch_can_be_retried_without_stale_lock(self):
        class FakeCog:
            async def _interaction_allowed(self, interaction):
                return True

        class FakeResponse:
            def __init__(self):
                self.calls = 0
                self.modals = []

            async def send_modal(self, modal):
                self.calls += 1
                if self.calls == 1:
                    raise RuntimeError("Discord rejected the modal response")
                self.modals.append(modal)

        interaction = SimpleNamespace(
            user=SimpleNamespace(id=42),
            response=FakeResponse(),
        )
        view = activities.ActivityGameView(
            FakeCog(), 42, "en", "cipher", "SIGIL",
            ["SIGIL", "ORBIT"], 30, "The signal is decoded.",
            difficulty="impossible",
        )

        with self.assertRaisesRegex(RuntimeError, "rejected the modal"):
            await view._enter_answer(interaction)
        await view._enter_answer(interaction)

        self.assertEqual(interaction.response.calls, 2)
        self.assertEqual(len(interaction.response.modals), 1)
        self.assertNotIn("modal_open", vars(view))

    async def test_raid_modal_can_be_reopened_and_old_turn_modal_is_rejected(self):
        class FakeCog:
            async def _interaction_allowed(self, interaction):
                return True

        class FakeResponse:
            def __init__(self):
                self.modals = []
                self.messages = []

            async def send_modal(self, modal):
                self.modals.append(modal)

            async def send_message(self, *args, **kwargs):
                self.messages.append((args, kwargs))

        encounters = [
            ("Turn one prompt", "North", ["North", "East", "South", "West"], "Turn one solution"),
            ("Turn two prompt", "East", ["North", "East", "South", "West"], "Turn two solution"),
            ("Turn three prompt", "West", ["North", "East", "South", "West"], "Turn three solution"),
        ]
        interaction = SimpleNamespace(user=SimpleNamespace(id=42), response=FakeResponse())
        view = activities.RaidBattleView(
            FakeCog(), 42, "en", encounters, difficulty="impossible",
        )
        await view._enter_target(interaction)
        await view._enter_target(interaction)
        self.assertEqual(len(interaction.response.modals), 2)

        stale_modal = interaction.response.modals[0]
        view.turn_index = 1
        await stale_modal.on_submit(interaction)
        self.assertEqual(len(interaction.response.messages), 1)
        self.assertIn("already ended", interaction.response.messages[0][0][0])
        self.assertEqual(view.correct_count, 0)

    def test_raid_active_banner_never_receives_the_solution(self):
        class FakeCog:
            def __init__(self):
                self.render_args = None

            def _activity_file(self, *args):
                self.render_args = args
                return None

        secret = "SECRET SOLUTION MUST NOT BE RENDERED"
        cog = FakeCog()
        encounters = [
            ("Visible tactical prompt", "North", ["North", "East", "South", "West"], secret),
            ("Second prompt", "East", ["North", "East", "South", "West"], "Second secret"),
            ("Third prompt", "West", ["North", "East", "South", "West"], "Third secret"),
        ]
        view = activities.RaidBattleView(cog, 42, "en", encounters)
        view._screen()

        self.assertIn("Visible tactical prompt", cog.render_args[5])
        self.assertNotIn(secret, cog.render_args[6])


    async def test_activity_modal_from_an_old_run_is_rejected(self):
        class FakeResponse:
            def __init__(self):
                self.messages = []

            async def send_message(self, *args, **kwargs):
                self.messages.append((args, kwargs))

        class FakeCog:
            async def _interaction_allowed(self, interaction):
                return True

        view = activities.ActivityGameView(
            FakeCog(), 42, "en", "cipher", "NOVA", ["NOVA", "LUNA"],
            30, "NOVA is the decoded signal.", difficulty="impossible",
        )
        modal = activities.ActivityAnswerModal(view)
        view.run_id = "a-new-run"
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=42),
            response=FakeResponse(),
        )

        await modal.on_submit(interaction)

        self.assertEqual(len(interaction.response.messages), 1)
        self.assertIn("already ended", interaction.response.messages[0][0][0])
        self.assertFalse(view.finished)

    async def test_duplicate_activity_submission_cannot_enter_scoring_twice(self):
        class FakeCog:
            def __init__(self):
                self.score_calls = 0

            async def _interaction_allowed(self, interaction):
                return True

            async def record_result(self, *args, **kwargs):
                self.score_calls += 1
                raise AssertionError("A duplicate submission must not reach scoring")

        class FakeFollowup:
            def __init__(self):
                self.messages = []

            async def send(self, *args, **kwargs):
                self.messages.append((args, kwargs))

        cog = FakeCog()
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=42),
            followup=FakeFollowup(),
        )
        view = activities.ActivityGameView(
            cog, 42, "en", "cipher", "NOVA", ["NOVA", "LUNA"],
            30, "NOVA is the decoded signal.", difficulty="impossible",
        )
        view._resolving = True

        await view._resolve_answer(
            interaction, "NOVA", modal_submit=True, run_id=view.run_id,
        )

        self.assertEqual(cog.score_calls, 0)
        self.assertEqual(len(interaction.followup.messages), 1)
        self.assertIn("already being processed", interaction.followup.messages[0][0][0])


class PuzzleValidationAndBalanceTests(unittest.IsolatedAsyncioTestCase):
    def test_all_games_validate_large_batches_across_core_languages_and_tiers(self):
        locales = ("en", "vi", "ja", "zh-CN", "hi", "ko")
        tiers = ("easy", "medium", "hard", "impossible")
        generators = (
            ("memory", activities._make_memory_challenge, 2, 3),
            ("cipher", activities._make_cipher_challenge, 1, 2),
            ("expedition", activities._make_expedition_challenge, 1, 2),
            ("raid", activities._make_raid_challenge, 1, 2),
        )
        for locale in locales:
            for tier in tiers:
                for game, generator, answer_index, options_index in generators:
                    for _ in range(40):
                        payload = generator(locale, tier)
                        answer = activities._normalize_activity_answer(payload[answer_index])
                        options = [activities._normalize_activity_answer(v) for v in payload[options_index]]
                        with self.subTest(locale=locale, tier=tier, game=game):
                            self.assertTrue(all(str(part).strip() for part in payload if part is not None))
                            self.assertGreaterEqual(len(options), 2)
                            self.assertEqual(len(options), len(set(options)))
                            self.assertEqual(options.count(answer), 1)

    def test_advanced_cipher_families_are_unique_and_mathematically_correct(self):
        import re
        state = activities.random.getstate()
        try:
            activities.random.seed(20261217)
            affine_seen = False
            modular_seen = False
            for tier in ("hard", "impossible"):
                for _ in range(500):
                    prompt, answer, options, _ = activities._make_cipher_challenge("en", tier)
                    normalized = [activities._normalize_activity_answer(value) for value in options]
                    self.assertEqual(len(normalized), len(set(normalized)))
                    self.assertEqual(normalized.count(activities._normalize_activity_answer(answer)), 1)
                    if "E(x)=" in prompt:
                        match = re.search(r"a=(\d+), b=(\d+), decode: ([A-Z]+)", prompt)
                        self.assertIsNotNone(match)
                        a, b, encoded = int(match.group(1)), int(match.group(2)), match.group(3)
                        inverse = pow(a, -1, 26)
                        decoded = "".join(
                            "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[
                                (inverse * ("ABCDEFGHIJKLMNOPQRSTUVWXYZ".index(char) - b)) % 26
                            ] for char in encoded
                        )
                        self.assertEqual(decoded, answer)
                        affine_seen = True
                    if "two locked gates" in prompt:
                        numbers = [int(value) for value in re.findall(r"\d+", prompt)]
                        self.assertGreaterEqual(len(numbers), 7, prompt)
                        a, b, modulus, c, d = numbers[:5]
                        final_signal = numbers[-1]
                        intermediate = ((final_signal - d) * pow(c, -1, modulus)) % modulus
                        recovered = ((intermediate - b) * pow(a, -1, modulus)) % modulus
                        self.assertEqual(str(recovered), answer)
                        modular_seen = True
                    if affine_seen and modular_seen:
                        break
            self.assertTrue(affine_seen)
            self.assertTrue(modular_seen)
        finally:
            activities.random.setstate(state)

    def test_expedition_route_planning_has_exactly_one_valid_multi_constraint_route(self):
        import re
        state = activities.random.getstate()
        try:
            activities.random.seed(20261218)
            for tier in ("hard", "impossible"):
                found = False
                for _ in range(500):
                    prompt, answer, options, _ = activities._make_expedition_challenge("en", tier)
                    if "Choose the only route" not in prompt:
                        continue
                    limits = re.search(r"at or below (\d+)%, and combined fuel use is at or below (\d+)", prompt)
                    self.assertIsNotNone(limits)
                    pressure_limit, fuel_limit = map(int, limits.groups())
                    valid_routes = []
                    for line in prompt.splitlines():
                        match = re.match(
                            r"(Route [A-D]) \([^)]*\): (stable|unstable), (\d+)% / (\d+) fuel; "
                            r"(stable|unstable), (\d+)% / (\d+) fuel; total (\d+)",
                            line,
                        )
                        if not match:
                            continue
                        name, state1, pressure1, fuel1, state2, pressure2, fuel2, total = match.groups()
                        safe = (
                            state1 == "stable" and state2 == "stable"
                            and int(pressure1) <= pressure_limit
                            and int(pressure2) <= pressure_limit
                            and int(total) <= fuel_limit
                            and int(total) == int(fuel1) + int(fuel2)
                        )
                        if safe:
                            valid_routes.append(name)
                    self.assertEqual(valid_routes, [answer])
                    self.assertIn(answer, options)
                    found = True
                    break
                self.assertTrue(found, f"route-plan mode was not generated for {tier}")
        finally:
            activities.random.setstate(state)

    def test_raid_phase_shift_applies_each_state_change_in_order(self):
        import re
        state = activities.random.getstate()
        try:
            activities.random.seed(20261219)
            for tier in ("hard", "impossible"):
                found = False
                for _ in range(500):
                    prompt, answer, options, _ = activities._make_raid_challenge("en", tier)
                    if "initial shield order" not in prompt:
                        continue
                    initial_match = re.search(
                        r"initial shield order is (.+?)\. Apply these changes IN ORDER: (.+?)\. After all changes, which sector is unshielded at phase (\d+)",
                        prompt,
                    )
                    self.assertIsNotNone(initial_match)
                    cycle = initial_match.group(1).split(" → ")
                    operations = initial_match.group(2).split("; ")
                    phase = int(initial_match.group(3))
                    for operation in operations:
                        rotate = re.fullmatch(r"rotate left (\d+) position\(s\)", operation)
                        swap = re.fullmatch(r"swap positions (\d+) and (\d+)", operation)
                        if rotate:
                            amount = int(rotate.group(1))
                            cycle = cycle[amount:] + cycle[:amount]
                        elif swap:
                            first, second = int(swap.group(1)) - 1, int(swap.group(2)) - 1
                            cycle[first], cycle[second] = cycle[second], cycle[first]
                        else:
                            self.fail(f"unrecognized shield operation: {operation}")
                    self.assertEqual(answer, cycle[(phase - 1) % 4])
                    self.assertIn(answer, options)
                    found = True
                    break
                self.assertTrue(found, f"phase-shift mode was not generated for {tier}")
        finally:
            activities.random.setstate(state)

    def test_chrono_echo_is_a_real_n_back_stream_with_exact_match_count(self):
        original_choice = activities.random.choice
        state = activities.random.getstate()
        try:
            activities.random.seed(20261220)
            def force_nback(values):
                if isinstance(values, tuple) and "sequence" in values and "nback" in values:
                    return "nback"
                return original_choice(values)

            expected = {
                "easy": (2, 8, 1),
                "medium": (2, 12, 2),
                "hard": (3, 16, 3),
                "impossible": (4, 20, 4),
            }
            for tier, (n_value, length, matches) in expected.items():
                with patch.object(activities.random, "choice", side_effect=force_nback):
                    reveal, question, answer, options, explanation = activities._make_memory_challenge("en", tier)
                stream = reveal.split(": ", 1)[1].split()
                observed = sum(
                    stream[index] == stream[index - n_value]
                    for index in range(n_value, len(stream))
                )
                with self.subTest(tier=tier):
                    self.assertEqual(len(stream), length)
                    self.assertEqual(observed, matches)
                    self.assertEqual(int(answer), matches)
                    self.assertIn(answer, options)
                    self.assertEqual(len(options), 5)
                    self.assertIn(f"{n_value}-back", reveal)
                    self.assertIn(f"{n_value} positions earlier", question)
        finally:
            activities.random.setstate(state)

    def test_vigenere_cipher_reverses_repeating_key_across_all_locales(self):
        original_choice = activities.random.choice
        state = activities.random.getstate()
        try:
            for locale in ("en", "vi", "ja", "zh-CN", "hi", "ko"):
                def force_vigenere(values):
                    if isinstance(values, tuple) and "vigenere" in values:
                        return "vigenere"
                    return original_choice(values)

                with patch.object(activities.random, "choice", side_effect=force_vigenere):
                    prompt, answer, options, explanation = activities._generate_cipher_challenge_raw(
                        locale, "impossible",
                    )
                with self.subTest(locale=locale):
                    self.assertIn(answer, options)
                    self.assertEqual(options.count(answer), 1)
                    self.assertEqual(len(options), 5)
                    self.assertNotRegex(prompt, r"\{(?:ciphertext|key|answer)\}")
                    self.assertNotRegex(explanation, r"\{(?:ciphertext|key|answer)\}")
                    if locale == "en":
                        match = re.search(
                            r"Decrypt ([A-Z]+) using the repeating key ([A-Z]+)",
                            prompt,
                        )
                        self.assertIsNotNone(match)
                        ciphertext, key = match.groups()
                        decoded = "".join(
                            chr((ord(char) - 65 - (ord(key[index % len(key)]) - 65)) % 26 + 65)
                            for index, char in enumerate(ciphertext)
                        )
                        self.assertEqual(decoded, answer)
                        self.assertGreaterEqual(len(key), 3)
        finally:
            activities.random.setstate(state)

    def test_vigenere_impossible_tier_increases_key_and_plaintext_load(self):
        original_choice = activities.random.choice
        state = activities.random.getstate()
        try:
            observations = {}
            for tier in ("hard", "impossible"):
                def force_vigenere(values):
                    if isinstance(values, tuple) and "vigenere" in values:
                        return "vigenere"
                    return original_choice(values)

                with patch.object(activities.random, "choice", side_effect=force_vigenere):
                    prompt, answer, options, _ = activities._generate_cipher_challenge_raw("en", tier)
                match = re.search(
                    r"Decrypt ([A-Z]+) using the repeating key ([A-Z]+)",
                    prompt,
                )
                self.assertIsNotNone(match)
                ciphertext, key = match.groups()
                observations[tier] = (len(ciphertext), len(key))
                self.assertIn(answer, options)
            self.assertGreaterEqual(observations["impossible"][0], 9)
            self.assertGreaterEqual(observations["impossible"][1], 4)
            self.assertLessEqual(observations["hard"][1], 4)
        finally:
            activities.random.setstate(state)

    def test_memory_grid_uses_numeric_cell_distractors(self):
        original_choice = activities.random.choice

        def force_grid(values):
            if isinstance(values, tuple) and "sequence" in values and "grid" in values:
                return "grid"
            return original_choice(values)

        with patch.object(activities.random, "choice", side_effect=force_grid):
            _, _, answer, options, _ = activities._make_memory_challenge("en", "hard")
        self.assertTrue(answer.isdigit())
        self.assertTrue(all(str(option).isdigit() for option in options))
        self.assertEqual(options.count(answer), 1)

    def test_fingerprint_is_stable_and_does_not_store_raw_answers(self):
        first = activities._activity_fingerprint(
            "cipher", "hard", "Decode signal 101", "NOVA", ["NOVA", "LUNA"],
        )
        second = activities._activity_fingerprint(
            "cipher", "hard", "Decode signal 101", "NOVA", ["LUNA", "NOVA"],
        )
        changed = activities._activity_fingerprint(
            "cipher", "hard", "Decode signal 101", "ASTRA", ["ASTRA", "LUNA"],
        )
        self.assertEqual(first, second)
        self.assertNotEqual(first, changed)
        self.assertEqual(len(first), 64)
        self.assertNotIn("NOVA", first)

    def test_raid_shield_cycle_exposes_the_entire_requested_phase(self):
        cycle = ["North", "East", "South", "West"]
        for phase in (1, 4, 5, 8, 9, 16, 28):
            shown = activities._repeat_cycle_to_phase(cycle, phase)
            with self.subTest(phase=phase):
                self.assertEqual(len(shown), phase)
                self.assertEqual(shown, (cycle * ((phase + 3) // 4))[:phase])
                self.assertEqual(shown[-1], cycle[(phase - 1) % 4])

    async def test_memory_answer_phase_banner_does_not_receive_solution(self):
        class FakeCog:
            def _activity_file(self, *args):
                # Presence of the synchronous renderer enables the async
                # renderer path used by MemoryReadyView._ready.
                return None

            async def _interaction_allowed(self, interaction):
                return True

            async def _activity_file_async(self, *args):
                self.render_args = args
                return None

        cog = FakeCog()
        secret = "MEMORY ANSWER SECRET"
        view = activities.MemoryReadyView(
            cog, 42, "en", "Which symbol did you see?", secret,
            [secret, "LUNA", "ORBIT", "ECHO", "STAR"],
            "The correct symbol was MEMORY ANSWER SECRET.",
        )
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=42),
            edit_original_response=AsyncMock(),
            original_response=AsyncMock(return_value=SimpleNamespace()),
        )
        with patch.object(activities, "defer_interaction", new=AsyncMock()):
            await view._ready(interaction)

        self.assertIn("Which symbol did you see?", cog.render_args[5])
        self.assertNotIn(secret, cog.render_args[6])
        self.assertNotIn(secret, cog.render_args[5])


class PracticeModeTests(unittest.IsolatedAsyncioTestCase):
    def test_daily_rewards_expire_without_disabling_practice(self):
        for game in activities.LABELS:
            with self.subTest(game=game):
                self.assertTrue(activities._reward_eligible({"played": [], "points": 0}, game))
                self.assertFalse(activities._reward_eligible({"played": [game], "points": 0}, game))
                self.assertTrue(activities._reward_eligible({"played": [], "points": 100}, game))
                self.assertTrue(activities._reward_eligible({"played": [], "points": 120}, game))
                self.assertFalse(activities._reward_eligible({"played": [], "points": 400}, game))

    async def test_cipher_answer_submission_stops_when_shared_authorization_guard_rejects(self):
        class FakeCog:
            def __init__(self):
                self.checked = False

            async def _interaction_allowed(self, interaction):
                self.checked = True
                return False

            async def record_result(self, *args, **kwargs):
                raise AssertionError("Blocked Cipher submissions must never award AP")

        class FakeResponse:
            def __init__(self):
                self.message = None

            async def send_message(self, *args, **kwargs):
                self.message = (args, kwargs)

        cog = FakeCog()
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=42),
            response=FakeResponse(),
            channel=SimpleNamespace(),
        )
        view = activities.ActivityGameView(
            cog, 42, "en", "cipher", "SIGIL",
            ["SIGIL", "ORBIT", "NOVA", "ECLIPSE"],
            30, "The signal is decoded.", reward_eligible=True,
        )

        await view._choose("SIGIL")(interaction)

        self.assertTrue(cog.checked)
        self.assertIsNone(interaction.response.message)
        self.assertFalse(view.finished)

    async def test_practice_completion_never_calls_score_or_save_path(self):
        class FakeCog:
            async def _interaction_allowed(self, interaction):
                return True

            async def record_result(self, *args, **kwargs):
                raise AssertionError("Practice Mode must never persist or award score")

        class FakeResponse:
            def __init__(self):
                self.kwargs = None
                self.done = False

            def is_done(self):
                return self.done

            async def defer(self, **kwargs):
                self.done = True

        interaction = SimpleNamespace(
            user=SimpleNamespace(id=42),
            response=FakeResponse(),
        )

        async def edit_original_response(**kwargs):
            interaction.kwargs = kwargs
        interaction.edit_original_response = edit_original_response
        view = activities.ActivityGameView(
            FakeCog(), 42, "en", "memory", "✦", ["✦", "◇", "⌘", "⚔"],
            30, "The constellation is aligned.", reward_eligible=False,
        )
        await view._choose("✦")(interaction)
        self.assertIsNotNone(interaction.kwargs)
        embed = interaction.kwargs["embed"]
        self.assertIn("no Astral Points", embed.description)
        self.assertIn("PRACTICE MODE", embed.footer.text)
        self.assertTrue(all(item.disabled for item in view.children))


class ConstellationMemoryTests(unittest.TestCase):
    def test_all_activities_are_score_only_and_daily_rewards_stay_dig_safe(self):
        self.assertEqual(activities.REWARDS, {
            "memory": 50, "cipher": 50, "expedition": 50, "raid": 50,
        })
        self.assertEqual(sum(activities.REWARDS.values()), activities.DAILY_CAP // 2)
        self.assertEqual(activities.DAILY_CAP, 400)
        for game in activities.LABELS:
            self.assertEqual(activities._activity_coin_reward(game, True), 0)
            self.assertEqual(activities._activity_coin_reward(game, False), 0)

    def test_practice_and_score_copy_is_localized(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                practice = ui_text(locale, "Practice run complete — no Astral Points, Coins or resources were awarded. Your daily reward eligibility is unchanged.")
                self.assertNotEqual(practice, "Practice run complete — no Astral Points, Coins or resources were awarded. Your daily reward eligibility is unchanged.")
                protocol = ui_text(locale, "One reward-eligible attempt per game each day. Daily cap: 400 Astral Points. No Coins, Fragments, Shards or Geode Stones are awarded. Dig remains the primary farming route. After rewards are claimed, every challenge remains playable in Practice Mode with zero rewards.")
                self.assertNotEqual(protocol, "One reward-eligible attempt per game each day. Daily cap: 400 Astral Points. No Coins, Fragments, Shards or Geode Stones are awarded. Dig remains the primary farming route. After rewards are claimed, every challenge remains playable in Practice Mode with zero rewards.")

    def test_help_explains_unlimited_reward_free_practice_in_all_core_locales(self):
        source = "Open the Astral Arcade: eight Memory mechanics, four Cipher puzzles, four Geode scanner encounters and four solo Raid encounters. One reward-eligible attempt per game daily; unlimited Practice Mode afterwards."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(help_text(locale, source, ui_text), source)

    def test_arcade_visual_identity_is_distinct_per_game(self):
        self.assertEqual(set(activities._ACTIVITY_GLYPHS), set(activities.LABELS))
        self.assertEqual(set(activities._ACTIVITY_COLORS), set(activities.LABELS))
        self.assertIn("PRACTICE MODE", activities._activity_footer("en", True))
        self.assertIn("SCORE RUN", activities._activity_footer("en", False))

    def test_each_game_has_distinct_text_art_for_score_and_practice_modes(self):
        banners = {
            key: activities._activity_banner("en", key, False)
            for key in activities.LABELS
        }
        self.assertEqual(len(set(banners.values())), len(activities.LABELS))
        for key in activities.LABELS:
            with self.subTest(game=key):
                self.assertIn("SCORE RUN", banners[key])
                practice = activities._activity_banner("en", key, True)
                self.assertIn("PRACTICE MODE", practice)
                self.assertNotEqual(practice, banners[key])

    def test_arcade_static_visual_labels_are_localized(self):
        labels = (
            "SCORE RUN", "DIG-SAFE REWARDS", "NO REWARDS",
            "HALL OF CHALLENGES", "FAIR-PLAY PROTOCOL", "ARCADE ACCESS",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            for label in labels:
                with self.subTest(locale=locale, label=label):
                    self.assertNotEqual(ui_text(locale, label), label)

    def test_each_recall_format_has_five_unique_choices_and_the_answer(self):
        modes = ("sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path")
        original_choice = random.choice
        for mode in modes:
            def choose(options, selected=mode):
                if tuple(options) == modes:
                    return selected
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                reveal, question, answer, options, explanation = (
                    activities._make_memory_challenge("en", "hard")
                )

            with self.subTest(mode=mode):
                self.assertTrue(reveal)
                self.assertTrue(question)
                self.assertTrue(explanation)
                self.assertEqual(len(options), 5)
                self.assertEqual(len(set(options)), 5)
                self.assertIn(answer, options)

    def test_symbol_sets_produce_five_unique_answers(self):
        symbols = ["✦", "◆", "☾", "✧", "●"]
        sequence = "✦ → ◆ → ☾ → ✧ → ●"
        for mode, answer in (
            ("sequence", sequence),
            ("reverse", "● → ✧ → ☾ → ◆ → ✦"),
            ("position", "☾"),
            ("count", "2"),
        ):
            options = activities._memory_options(answer, mode, symbols, count=5)
            with self.subTest(mode=mode):
                self.assertEqual(len(options), 5)
                self.assertEqual(len(set(options)), 5)
                self.assertIn(answer, options)

    def test_memory_prompts_and_help_are_localized_for_all_supported_locales(self):
        locales = ("vi", "ja", "zh-CN", "hi", "ko")
        help_source = (
            "Play eight Constellation Memory mechanics: Stellar Sequence, Astral Grid, "
            "Relic Match, Reality Shift, Echo Recall, Chrono Echo, Pattern Forge and Nebula Path. "
            "One scored attempt per game each day."
        )
        for locale in locales:
            with self.subTest(locale=locale):
                self.assertNotEqual(
                    ui_text(locale, "Constellation Memory"),
                    "Constellation Memory",
                )
                question = ui_text(
                    locale, "Which symbol appeared at position {position}?"
                )
                self.assertNotEqual(
                    question, "Which symbol appeared at position {position}?"
                )
                self.assertIn("{position}", question)
                self.assertNotEqual(
                    help_text(locale, help_source, ui_text),
                    help_source,
                )

    def test_new_mechanics_prompts_are_localized(self):
        locales = ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de")
        templates = (
            "Memorize the stellar sequence ({count} symbols): {sequence}",
            "Which numbered square was highlighted?",
            "Which symbol formed a matching pair?",
            "Which symbol disappeared in the reality shift?",
            "Watch this six-beat signal: {sequence}. Remember the symbol two beats before the final beat.",
            "Which symbol appeared two beats before the final beat?",
            "Which symbol completes the repeating pattern?",
            "Which route did the scout travel in order?",
        )
        for locale in locales:
            for template in templates:
                with self.subTest(locale=locale, template=template):
                    self.assertNotEqual(ui_text(locale, template), template)

    def test_help_locales_match_the_selectable_language_policy(self):
        from museum.help_i18n import HELP_PHRASES
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        self.assertEqual(
            set(HELP_PHRASES),
            set(SELECTABLE_LANGUAGE_CODES) - {"en"},
        )

    def test_public_gameplay_commands_are_allowed_in_any_channel(self):
        channels = (
            SimpleNamespace(category_id=1582431406850834674),
            SimpleNamespace(category_id=1576850144614289548),
            SimpleNamespace(category_id=123456789),
            SimpleNamespace(category_id=None),
            SimpleNamespace(category_id=None, parent=SimpleNamespace(category_id=123456789)),
        )
        for channel in channels:
            with self.subTest(channel=channel):
                self.assertTrue(config.is_allowed_gameplay_channel(channel))


    def test_expedition_generates_four_unique_choices_with_one_valid_answer(self):
        for _ in range(500):
            prompt, answer, options, explanation = activities._make_expedition_challenge("en")
            self.assertTrue(prompt)
            self.assertTrue(explanation)
            self.assertIn(answer, options)
            self.assertEqual(len(options), 4)
            self.assertEqual(len(set(options)), 4)
            self.assertEqual(sum(option == answer for option in options), 1)

    def test_all_four_expedition_encounters_are_reachable(self):
        modes = ("hazard_scan", "resonance", "echo_map", "relic_trace")
        original_choice = random.choice
        for mode in modes:
            def choose(options, selected=mode):
                if tuple(options) == modes:
                    return selected
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                prompt, answer, options, explanation = activities._make_expedition_challenge("en")
            with self.subTest(mode=mode):
                self.assertTrue(prompt)
                self.assertTrue(explanation)
                self.assertIn(answer, options)
                self.assertEqual(len(options), 4)
                self.assertEqual(len(set(options)), 4)

    def test_hard_hazard_scan_uses_one_unambiguous_localized_pressure_rule(self):
        modes = ("hazard_scan", "resonance", "echo_map", "relic_trace")
        original_choice = random.choice
        for locale in ("en", "vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            def choose(options):
                if "hazard_scan" in options and set(options).issubset(set(modes) | {"route_plan"}):
                    return "hazard_scan"
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                prompt, answer, options, explanation = activities._make_expedition_challenge(locale, "hard")
            with self.subTest(locale=locale):
                self.assertIn(answer, options)
                self.assertEqual(len(options), 4)
                self.assertEqual(prompt.count("%"), 5)
                self.assertTrue(explanation)
                self.assertTrue(prompt.strip())

    def test_expedition_scanner_copy_is_localized_for_supported_locales(self):
        locales = ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de")
        templates = (
            "Your geode scanner reports four sectors: {scan}. Which sector is safe to enter?",
            "The {sector} sector has a stable reading and is the safe route.",
            "The geode core resonates at frequency {target}. Scanner readings — {scan}. Which sector matches the core?",
            "The {sector} sector matches the core frequency of {target}.",
            "A scout beacon sends the code '{signal}'. The field journal says the correct trail is marked by {clue}. Which sector should you follow?",
            "The {sector} beacon carries the matching trail marker: {clue}.",
            "The relic's signature is a repeated symbol. Trace readings — {scan}. Which sector contains the matching signature?",
            "The {sector} trace contains the repeated relic signature ({symbol}).",
        )
        for locale in locales:
            for template in templates:
                with self.subTest(locale=locale, template=template):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    for placeholder in ("{scan}", "{sector}", "{target}", "{signal}", "{clue}", "{symbol}"):
                        if placeholder in template:
                            self.assertIn(placeholder, translated)

    def test_expedition_help_is_localized_for_every_selectable_locale(self):
        source = "Play eight Constellation Memory mechanics, four Astral Cipher formats and four Geode Expedition scanner encounters. One scored attempt per game each day."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(help_text(locale, source, ui_text), source)


    def test_raid_reward_keeps_total_daily_ceiling_at_four_hundred(self):
        self.assertEqual(activities.REWARDS["raid"], 50)
        self.assertEqual(sum(activities.REWARDS.values()), activities.DAILY_CAP // 2)
        self.assertEqual(activities._difficulty_reward("raid", "impossible"), 100)
        self.assertEqual(activities.DAILY_CAP, 400)
        self.assertEqual(activities._activity_coin_reward("raid", True), 0)
        self.assertEqual(activities._activity_coin_reward("raid", False), 0)

    def test_raid_name_is_localized_in_the_activities_hub(self):
        expected = {"vi": "Đột Kích Tinh Tú", "ja": "星界レイド", "zh-CN": "星界突袭", "hi": "एस्ट्रल रेड", "ko": "성계 레이드"}
        for locale, label in expected.items():
            with self.subTest(locale=locale):
                self.assertEqual(activities._activity_label(locale, "raid"), label)

    def test_raid_generates_four_unique_choices_and_one_answer(self):
        for locale in ("en", "vi", "ja", "zh-CN", "hi", "ko"):
            for _ in range(100):
                prompt, answer, options, explanation = activities._make_raid_challenge(locale)
                with self.subTest(locale=locale):
                    self.assertTrue(prompt)
                    self.assertTrue(explanation)
                    self.assertIn(answer, options)
                    self.assertEqual(len(options), 4)
                    self.assertEqual(len(set(options)), 4)
                    self.assertEqual(sum(option == answer for option in options), 1)

    def test_all_four_raid_encounters_are_reachable(self):
        original_choice = random.choice
        modes = activities._RAID_COPY["en"]["modes"]
        for selected in modes:
            def choose(options, target=selected):
                if options is modes:
                    return target
                return original_choice(options)
            with patch.object(activities.random, "choice", side_effect=choose):
                prompt, answer, options, explanation = activities._make_raid_challenge("en")
            with self.subTest(mode=selected[0]):
                self.assertTrue(prompt)
                self.assertTrue(explanation)
                self.assertIn(answer, options)
                self.assertEqual(len(options), 4)
                self.assertEqual(len(set(options)), 4)

    def test_raid_help_is_localized_for_every_selectable_locale(self):
        source = "Play eight Constellation Memory mechanics, four Astral Cipher formats, four Geode Expedition scanner encounters and four Astral Raid tactical encounters. One scored attempt per game each day."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(help_text(locale, source, ui_text), source)



    def test_memory_grid_has_exactly_one_valid_target(self):
        modes = ("sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path")
        original_choice = random.choice
        def choose(options):
            if tuple(options) == modes:
                return "grid"
            return original_choice(options)
        with patch.object(activities.random, "choice", side_effect=choose):
            reveal, question, answer, options, explanation = activities._make_memory_challenge("en", "easy")
        self.assertEqual(reveal.count("✦"), 1)
        self.assertEqual(reveal.count("□"), 8)
        self.assertTrue(all(f"{cell:02d}" in reveal for cell in range(1, 10)))
        self.assertIn(answer, options)
        self.assertEqual(len(set(options)), 5)

    def test_echo_map_exposes_all_sector_clues_so_it_is_solvable(self):
        original_choice = random.choice
        modes = ("hazard_scan", "resonance", "echo_map", "relic_trace")
        def choose(options):
            if tuple(options) == modes:
                return "echo_map"
            return original_choice(options)
        with patch.object(activities.random, "choice", side_effect=choose):
            prompt, answer, options, explanation = activities._make_expedition_challenge("en")
        self.assertIn("North:", prompt)
        self.assertIn("East:", prompt)
        self.assertIn("South:", prompt)
        self.assertIn("West:", prompt)
        self.assertIn(answer, options)

    def test_cipher_difficulty_variants_keep_valid_answers(self):
        for _ in range(300):
            prompt, answer, options, explanation = activities._make_cipher_challenge("en")
            self.assertTrue(prompt and explanation)
            self.assertIn(answer, options)
            self.assertEqual(len(options), 5)
            self.assertEqual(len(set(options)), 5)

    def test_difficulty_rewards_and_choice_pressure_stay_within_daily_cap(self):
        self.assertEqual(
            [activities._difficulty_reward("memory", tier) for tier in ("easy", "medium", "hard", "impossible")],
            [25, 38, 50, 100],
        )
        self.assertEqual(
            [activities._difficulty_reward("expedition", tier) for tier in ("easy", "medium", "hard", "impossible")],
            [25, 38, 50, 100],
        )
        for tier, count in (("easy", 3), ("medium", 4), ("hard", 5)):
            candidates = ["correct", "wrong-1", "wrong-2", "wrong-3", "wrong-4"]
            options = activities._difficulty_options("correct", candidates, tier)
            self.assertEqual(len(options), count)
            self.assertEqual(len(set(options)), count)
            self.assertIn("correct", options)
        four_sector_hard = activities._difficulty_options(
            "North", ["North", "East", "South", "West"], "hard"
        )
        self.assertEqual(len(four_sector_hard), 4)
        self.assertNotIn("No matching signal", four_sector_hard)
        hard_total = sum(activities._difficulty_reward(key, "hard") for key in activities.LABELS)
        self.assertEqual(hard_total, sum(activities.REWARDS.values()))
        impossible_total = sum(
            activities._difficulty_reward(key, "impossible") for key in activities.LABELS
        )
        self.assertEqual(impossible_total, activities.DAILY_CAP)

    def test_selected_difficulty_keeps_all_four_games_answerable(self):
        for difficulty in ("easy", "medium", "hard", "impossible"):
            for _ in range(40):
                with self.subTest(difficulty=difficulty):
                    memory = activities._make_memory_challenge("en", difficulty)
                    cipher = activities._make_cipher_challenge("en", difficulty)
                    expedition = activities._make_expedition_challenge("en", difficulty)
                    raid = activities._make_raid_challenge("en", difficulty)
                    for key, result in (
                        ("memory", memory[1:5]), ("cipher", cipher),
                        ("expedition", expedition), ("raid", raid),
                    ):
                        answer, options = result[1], result[2]
                        self.assertIn(answer, options)
                        expected = 5 if key in {"memory", "cipher"} else 4
                        self.assertEqual(len(options), expected)
                        self.assertEqual(len(set(options)), expected)

    def test_medium_memory_sequence_is_a_clear_step_above_easy(self):
        modes = ("sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path")
        original_choice = random.choice

        def choose(options):
            if tuple(options) == modes:
                return "sequence"
            return original_choice(options)

        lengths = {}
        for difficulty in ("easy", "medium", "hard"):
            with patch.object(activities.random, "choice", side_effect=choose):
                with patch.object(activities.random, "randint", side_effect=lambda low, high: high):
                    reveal, question, answer, options, explanation = activities._make_memory_challenge("en", difficulty)
            lengths[difficulty] = int(reveal.split("(", 1)[1].split(" ", 1)[0])
        self.assertEqual(lengths, {"easy": 5, "medium": 12, "hard": 17})

    def test_medium_cipher_binary_requires_more_bits_than_easy(self):
        modes = ("equation", "sequence", "binary", "caesar")
        original_choice = random.choice

        def choose(options):
            if "binary" in options and set(options).issubset(set(modes) | {"affine", "modular", "vigenere"}):
                return "binary"
            return original_choice(options)

        bit_lengths = {}
        for difficulty in ("easy", "medium", "hard"):
            with patch.object(activities.random, "choice", side_effect=choose):
                with patch.object(activities.random, "randint", side_effect=lambda low, high: high):
                    prompt, answer, options, explanation = activities._make_cipher_challenge("en", difficulty)
            bit_lengths[difficulty] = len(prompt.split("rune ", 1)[1].split(" ", 1)[0])
        self.assertEqual(bit_lengths, {"easy": 6, "medium": 10, "hard": 13})

    def test_medium_expedition_hazard_requires_pressure_check(self):
        modes = ("hazard_scan", "resonance", "echo_map", "relic_trace")
        original_choice = random.choice

        def choose(options):
            if tuple(options) == modes:
                return "hazard_scan"
            return original_choice(options)

        with patch.object(activities.random, "choice", side_effect=choose):
            with patch.object(activities.random, "randint", side_effect=lambda low, high: high):
                prompt, answer, options, explanation = activities._make_expedition_challenge("en", "medium")
        self.assertEqual(prompt.count("%"), 5)
        self.assertIn("at or below 55%", prompt)
        self.assertIn(answer, options)

    def test_medium_raid_power_uses_close_decoys(self):
        modes = activities._RAID_COPY["en"]["modes"]
        original_choice = random.choice

        def choose(options):
            if tuple(options) == modes:
                return next(item for item in modes if item[0] == "power")
            return original_choice(options)

        with patch.object(activities.random, "choice", side_effect=choose):
            with patch.object(activities.random, "randint", side_effect=lambda low, high: high):
                prompt, answer, options, explanation = activities._make_raid_challenge("en", "medium")
        self.assertIn("exactly 90 units", prompt)
        scan = prompt.split("Sector capacities: ", 1)[1].split(". Which sector", 1)[0]
        readings = [int(part.split(": ", 1)[1]) for part in scan.split(" | ")]
        self.assertEqual(len(readings), 4)
        self.assertIn(90, readings)
        self.assertTrue(all(76 <= value <= 104 for value in readings))
        self.assertIn(answer, options)

    def test_memory_grid_size_tracks_selected_difficulty(self):
        modes = ("sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path")
        original_choice = random.choice
        def choose(options):
            if tuple(options) == modes:
                return "grid"
            return original_choice(options)
        expected = {"easy": "3×3", "medium": "5×5", "hard": "7×7", "impossible": "9×9"}
        for difficulty, size in expected.items():
            with patch.object(activities.random, "choice", side_effect=choose):
                reveal, question, answer, options, explanation = activities._make_memory_challenge("en", difficulty)
            self.assertIn(size, reveal)
            self.assertIn(answer, options)

    def test_activity_hub_routes_through_private_difficulty_and_saved_layout(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "museum" / "activities.py").read_text(encoding="utf-8")
        self.assertIn("class ActivityIntroView", source)
        self.assertIn("await self.cog.open_intro(interaction, key)", source)
        self.assertIn("await self.cog.open_difficulty(interaction, self.key)", source)
        self.assertIn("class ActivityDifficultyView", source)
        self.assertIn("is_phone_mode(player)", source)
        self.assertIn("render_activity_banner", source)
        self.assertIn("self._arcade_resume_available(", source)

    def test_prefix_activities_posts_owner_locked_panel_in_invoking_channel(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "museum" / "activities.py").read_text(encoding="utf-8")
        self.assertIn('@commands.hybrid_group(', source)
        self.assertIn('name="arcade", aliases=["ar"]', source)
        self.assertNotIn('name="activities"', source)
        self.assertNotIn('"activity", "mini"', source)
        self.assertIn("view.message = await ctx.send(embed=embed, view=view", source)
        self.assertNotIn("ctx.author.send(embed=embed, view=view", source)
        self.assertNotIn("private Astral Arcade panel in direct messages", source)
        self.assertIn('if getattr(ctx, "interaction", None) is not None:', source)
        self.assertIn("interaction.user.id != self.owner_id", source)

    def test_activity_views_and_answer_modals_have_one_hour_idle_timeouts(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "museum" / "activities.py").read_text(encoding="utf-8")
        # All interactive Arcade Views remain usable for one hour. Exact-answer
        # modals keep their separate 15-minute interaction window.
        self.assertEqual(source.count("super().__init__(timeout=3600)"), 8)
        self.assertNotIn("timeout=7200", source)
        self.assertNotIn("timeout=1800", source)
        self.assertNotIn("super().__init__(timeout=900)", source)
        shop_view = source.split("class CosmeticShopView", 1)[1].split("class ActivitiesHub", 1)[0]
        self.assertIn("super().__init__(timeout=3600)", shop_view)
        self.assertEqual(source.count("timeout=900"), 2)

    def test_activities_acknowledge_before_slow_player_storage_lookups(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "museum" / "activities.py").read_text(encoding="utf-8")
        interaction_allowed = source.split("async def _interaction_allowed", 1)[1].split("async def cog_check", 1)[0]
        self.assertIn("return True", interaction_allowed)
        self.assertNotIn("designated ASTRIX game categories", interaction_allowed)
        cog_interaction_check = source.split("async def interaction_check", 1)[1].split("def _game", 1)[0]
        self.assertIn("return True", cog_interaction_check)
        self.assertNotIn("designated ASTRIX game categories", cog_interaction_check)
        # The public Arcade command still acknowledges slash interactions
        # before any player-preference or save-storage lookup.
        command = source.split("async def activities(self, ctx):", 1)[1].split("@activities.group", 1)[0]
        self.assertLess(command.index("await defer_interaction"), command.index("await self._language"))

    def test_activity_renderer_accepts_locale_metadata_from_the_cog(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "museum" / "stitch_renderers.py").read_text(encoding="utf-8")
        start = source.index("def render_activity_banner(")
        signature = source[start:source.index("):", start) + 2]
        self.assertIn("_locale", signature)
        self.assertIn("@_localized_banner", source)
        self.assertIn("CONSTELLATION SEQUENCE", source)
        self.assertIn("GEODE SCANNER READOUT", source)
        self.assertIn("TACTICAL ENCOUNTER", source)
        self.assertIn('raw_key.removeprefix("intro_")', source)

    def test_all_arcade_stitch_screens_render_for_pc_and_phone(self):
        from museum.stitch_renderers import render_activity_banner
        screens = (
            "hub", "difficulty", "intro_memory", "memory", "cipher",
            "expedition", "raid", "results", "statistics",
        )
        for phone_mode in (False, True):
            expected = (1200, 770)
            for screen in screens:
                with self.subTest(phone_mode=phone_mode, screen=screen):
                    image = render_activity_banner(
                        screen, difficulty="MEDIUM", mode="TEST",
                        title="Astral Arcade", subtitle="Private challenge",
                        prompt="Live challenge data", detail="Live explanation",
                        metrics=["30 AP MAX", "75%"], phone_mode=phone_mode,
                        _locale="en",
                    )
                    if phone_mode:
                        self.assertEqual(image.width, 460)
                        self.assertGreaterEqual(image.height, 960)
                    else:
                        self.assertEqual(image.size, expected)

    def test_owner_arcade_operations_are_registered_and_reset_only_eligibility(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "museum" / "activities.py").read_text(encoding="utf-8")
        self.assertIn('@activities.group(name="admin"', source)
        self.assertIn('@activities_admin.command(name="player")', source)
        self.assertIn('@activities_admin.command(name="reset")', source)
        self.assertIn('@activities_admin.command(name="preview")', source)
        preview_start = source.index('@activities_admin.command(name="preview")')
        preview_end = source.index('@activities.command(name="exchange"', preview_start)
        preview_source = source[preview_start:preview_end]
        self.assertIn("from museum.arcade_session import QUESTION_TYPE_CATALOG, build_session", preview_source)
        self.assertIn("build_session(", preview_source)
        for legacy_generator in (
            "_make_memory_challenge", "_make_cipher_challenge",
            "_make_expedition_challenge", "_make_raid_challenge",
        ):
            self.assertNotIn(legacy_generator, preview_source)
        self.assertIn("required_first_line", preview_source)
        self.assertIn("QUESTION_TYPE_CATALOG", preview_source)
        self.assertIn("answer_contract_version", preview_source)
        # Cog-level category checks are intentionally open for a public bot;
        # privileged Arcade administration is enforced by each command itself.
        admin_group = source.split('async def activities_admin(self, ctx):', 1)[1].split(
            '@activities_admin.command', 1
        )[0]
        self.assertIn("if not await _is_progression_owner(ctx):", admin_group)
        for method_name in (
            "activities_admin_telemetry",
            "activities_admin_player",
            "activities_admin_reset",
            "activities_admin_preview",
        ):
            block = source.split(f"async def {method_name}(", 1)[1].split(
                "@activities_admin.command", 1
            )[0]
            with self.subTest(command=method_name):
                self.assertIn("if not await _is_progression_owner(ctx):", block)
        self.assertIn('daily["played"] = []', source)
        self.assertIn("Lifetime AP, spendable AP and weekly leaderboard scores were not changed.", source)

if __name__ == "__main__":
    unittest.main()




class RaidBattleFlowTests(unittest.IsolatedAsyncioTestCase):
    class FakeResponse:
        def __init__(self):
            self.last_edit = None

        async def edit_message(self, **kwargs):
            self.last_edit = kwargs

        async def send_message(self, **kwargs):
            self.last_edit = kwargs

        async def defer(self, **kwargs):
            self.deferred = True

    class FakeCog:
        def __init__(self):
            self.records = []

        async def _interaction_allowed(self, interaction):
            return True

        async def record_result(self, *args, **kwargs):
            self.records.append(args)
            self.record_kwargs = kwargs
            return "Raid score recorded."

    def _interaction(self):
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=42),
            response=self.FakeResponse(),
        )

        async def edit_original_response(**kwargs):
            interaction.response.last_edit = kwargs

        interaction.edit_original_response = edit_original_response
        return interaction

    def _encounters(self):
        return [
            ("Choose North.", "North", ["North", "East", "South", "West"], "North is exposed."),
            ("Choose East.", "East", ["North", "East", "South", "West"], "East is unshielded."),
            ("Choose West.", "West", ["North", "East", "South", "West"], "West carries the signal."),
        ]

    async def test_solo_raid_records_one_result_after_three_turns(self):
        cog = self.FakeCog()
        view = activities.RaidBattleView(
            cog, 42, "en", self._encounters(), reward_eligible=True,
            difficulty="hard", phone_mode=False,
        )
        interaction = self._interaction()
        await view._choose("North")(interaction)
        self.assertEqual(cog.records, [])
        await view._choose("North")(interaction)
        self.assertEqual(cog.records, [])
        await view._choose("West")(interaction)
        self.assertTrue(view.finished)
        self.assertEqual(len(cog.records), 1)
        self.assertEqual(cog.records[0][1:], ("raid", 0, False))
        self.assertEqual(cog.record_kwargs, {})
        self.assertIn("2/3", interaction.response.last_edit["embed"].description)

    async def test_solo_raid_practice_never_records_rewards(self):
        cog = self.FakeCog()
        view = activities.RaidBattleView(
            cog, 42, "en", self._encounters(), reward_eligible=False,
        )
        interaction = self._interaction()
        for choice in ("North", "East", "West"):
            await view._choose(choice)(interaction)
        self.assertTrue(view.finished)
        self.assertEqual(cog.records, [])
        self.assertIn("no Astral Points", interaction.response.last_edit["embed"].description)


class CosmeticShopViewTests(unittest.IsolatedAsyncioTestCase):
    class _Game:
        def __init__(self, player):
            self.data = {"42": player}
            self.lock = asyncio.Lock()
            self.saved = False

        def _user_lock(self, _uid):
            return self.lock

        def _load_saves(self):
            return self.data

        def _get_player(self, uid, data):
            return data.setdefault(str(uid), {})

        async def _save_data(self, data):
            self.saved = True

    class _Cog:
        def __init__(self, game):
            self.game = game
            self.hub_opened = False

        def _game(self):
            return self.game

        async def _interaction_allowed(self, _interaction):
            return True

        async def open_hub(self, _interaction, edit=False):
            self.hub_opened = bool(edit)

    class _Response:
        def __init__(self):
            self.done = False
            self.edited = None
            self.sent = []

        def is_done(self):
            return self.done

        async def defer(self, **kwargs):
            self.done = True
            self.defer_kwargs = kwargs

        async def edit_message(self, **kwargs):
            self.done = True
            self.edited = kwargs

        async def send_message(self, *args, **kwargs):
            self.done = True
            self.sent.append((args, kwargs))

    class _Interaction:
        def __init__(self, user_id=42, values=None):
            self.user = SimpleNamespace(id=user_id)
            self.response = CosmeticShopViewTests._Response()
            self.data = {"values": list(values or [])}
            self.followup = SimpleNamespace(sent=[])
            self.followup.send = self._followup_send
            self.message = SimpleNamespace(flags=SimpleNamespace(ephemeral=True))
            self.edited = None

        async def _followup_send(self, *args, **kwargs):
            self.followup.sent.append((args, kwargs))

        async def edit_original_response(self, **kwargs):
            self.edited = kwargs

    def _view(self, player=None):
        player = {"astral_activity_spendable_ap": 200} if player is None else player
        game = self._Game(player)
        cog = self._Cog(game)
        view = activities.CosmeticShopView(cog, 42, "en", player=player)
        view.selected_item_id = "celestial_frame"
        view._build_controls()
        return view, game, cog

    def test_every_cosmetic_select_option_uses_a_valid_unicode_emoji(self):
        view, _game, _cog = self._view()
        item_select = next(
            child for child in view.children
            if isinstance(child, __import__("discord").ui.Select)
            and child.custom_id == "arcade:shop:item"
        )
        options = {option.value: option for option in item_select.options}
        self.assertEqual(len(options), len(activities.COSMETIC_CATALOG))
        # Black four-point stars are text symbols, not valid Discord emoji names.
        self.assertEqual(str(options["starlit_title"].emoji), "✨")
        self.assertEqual(str(options["seasonal_vanguard_title"].emoji), "✨")
        for option in options.values():
            self.assertNotEqual(str(option.emoji), "✦")

    async def test_purchase_requires_explicit_confirmation_and_updates_balance(self):
        view, game, _cog = self._view({
            "astral_activity_spendable_ap": 200,
            "astral_activity_exchange_week": {
                "week": activities._week(),
                "ap_spent": 300,
                "coins": 0, "fragments": 0, "shards": 0,
                "rough": 0, "astral": 0, "mythic_fragments": 0,
            },
        })
        request = self._Interaction()

        await view._request_purchase(request)

        self.assertTrue(view.confirming)
        self.assertEqual(game.data["42"]["astral_activity_spendable_ap"], 200)
        self.assertNotIn("Celestial Display Frame", game.data["42"].get("astral_arcade_frames", []))
        self.assertIn("Confirm this purchase?", request.response.edited["embed"].description)

        confirm = self._Interaction()
        await view._confirm_purchase(confirm)

        player = game.data["42"]
        self.assertFalse(view.confirming)
        self.assertEqual(player["astral_activity_spendable_ap"], 80)
        self.assertIn("Celestial Display Frame", player["astral_arcade_frames"])
        self.assertEqual(len(player["astral_activity_transactions"]), 1)
        self.assertEqual(
            player["astral_activity_exchange_week"]["ap_spent"],
            300,
            "Cosmetic purchases must not consume the weekly resource-exchange AP cap.",
        )
        self.assertTrue(game.saved)
        self.assertIn("Purchased", confirm.edited["embed"].description)

    async def test_purchase_rechecks_live_balance_after_confirmation_screen(self):
        view, game, _cog = self._view()
        await view._request_purchase(self._Interaction())
        game.data["42"]["astral_activity_spendable_ap"] = 0

        confirm = self._Interaction()
        await view._confirm_purchase(confirm)

        player = game.data["42"]
        self.assertEqual(player["astral_activity_spendable_ap"], 0)
        self.assertNotIn("Celestial Display Frame", player.get("astral_arcade_frames", []))
        self.assertNotIn("astral_activity_transactions", player)
        self.assertIn("Not enough spendable AP", confirm.edited["embed"].description)

    def _expired_seasonal_frame_player(self):
        return {
            "astral_activity_spendable_ap": 500,
            "astral_arcade_frames": ["Nebula Halo Frame"],
            "astral_arcade_equipped_frame": "seasonal_nebula_frame",
            "astral_arcade_seasonal_equipped_frame": "seasonal_nebula_frame",
            "astral_arcade_seasonal_equipped_season_frame": "expired-season",
            "astral_arcade_seasonal_previous_frame": "nebula_frame",
            "astral_arcade_seasonal_cosmetics": {
                "expired-season": ["seasonal_nebula_frame"],
            },
        }

    async def test_failed_expired_seasonal_equip_still_saves_permanent_restore(self):
        view, game, _cog = self._view(self._expired_seasonal_frame_player())
        view.selected_item_id = "seasonal_nebula_frame"
        view._build_controls()

        interaction = self._Interaction()
        await view._equip_selected(interaction)

        saved = game.data["42"]
        self.assertTrue(game.saved)
        self.assertEqual(saved["astral_arcade_equipped_frame"], "nebula_frame")
        self.assertNotIn("astral_arcade_seasonal_equipped_frame", saved)
        self.assertNotIn("astral_arcade_seasonal_equipped_season_frame", saved)
        self.assertNotIn("astral_arcade_seasonal_previous_frame", saved)
        self.assertIn("Nebula Halo Frame", saved["astral_arcade_frames"])
        self.assertIn("You do not own that cosmetic yet", interaction.edited["embed"].description)

    async def test_failed_expired_seasonal_purchase_still_saves_permanent_restore(self):
        view, game, _cog = self._view(self._expired_seasonal_frame_player())
        view.selected_item_id = "seasonal_nebula_frame"
        view.confirming = True
        view._build_controls()

        interaction = self._Interaction()
        await view._confirm_purchase(interaction)

        saved = game.data["42"]
        self.assertTrue(game.saved)
        self.assertEqual(saved["astral_activity_spendable_ap"], 500)
        self.assertEqual(saved["astral_arcade_equipped_frame"], "nebula_frame")
        self.assertNotIn("astral_arcade_seasonal_equipped_frame", saved)
        self.assertNotIn("astral_arcade_seasonal_equipped_season_frame", saved)
        self.assertNotIn("astral_arcade_seasonal_previous_frame", saved)
        self.assertIn("Nebula Halo Frame", saved["astral_arcade_frames"])
        self.assertEqual(saved.get("astral_activity_transactions", []), [])

    async def test_seasonal_purchase_rechecks_season_score_at_confirmation(self):
        season = activities.season_for_week(activities._week())
        player = {
            "astral_activity_spendable_ap": 250,
            "astral_activity_season": {"season": season, "points": 40_000},
        }
        view, game, _cog = self._view(player)
        view.category = "Seasonal Cosmetics"
        view.selected_item_id = "seasonal_nebula_frame"
        view._build_controls()
        await view._request_purchase(self._Interaction())

        game.data["42"].pop("astral_activity_season", None)
        confirm = self._Interaction()
        await view._confirm_purchase(confirm)

        saved = game.data["42"]
        self.assertEqual(saved["astral_activity_spendable_ap"], 250)
        self.assertEqual(saved.get("astral_arcade_seasonal_cosmetics", {}).get(season, []), [])
        self.assertNotIn("astral_activity_transactions", saved)
        self.assertIn("requires 40000 Season Score", confirm.edited["embed"].description)
        self.assertEqual(confirm.edited["embed"].description.count("requires 40000 Season Score"), 1)

    def test_phone_shop_stacks_actions_while_pc_keeps_them_side_by_side(self):
        pc, _game, _cog = self._view()
        pc_rows = {
            item.label: item.row
            for item in pc.children
            if getattr(item, "label", None)
        }
        self.assertEqual(pc_rows["Purchase"], 2)
        self.assertEqual(pc_rows["Equip"], 2)
        self.assertEqual(pc_rows["Back to Arcade"], 2)

        phone, _game, _cog = self._view({"astral_activity_spendable_ap": 200, "phone_mode": True})
        phone.phone_mode = True
        phone._build_controls()
        phone_rows = {
            item.label: item.row
            for item in phone.children
            if getattr(item, "label", None)
        }
        self.assertEqual(phone_rows["Purchase"], 2)
        self.assertEqual(phone_rows["Equip"], 3)
        self.assertEqual(phone_rows["Back to Arcade"], 4)
        self.assertLessEqual(max(phone_rows.values()), 4)

        phone.confirming = True
        phone._build_controls()
        confirm_rows = {
            item.label: item.row
            for item in phone.children
            if getattr(item, "label", None)
        }
        self.assertEqual(confirm_rows["Confirm Purchase"], 2)
        self.assertEqual(confirm_rows["Cancel"], 3)
        self.assertEqual(confirm_rows["Back to Arcade"], 4)

    async def test_shop_category_selection_filters_the_cosmetic_selector(self):
        view, _game, _cog = self._view()
        interaction = self._Interaction(values=["Badges"])

        await view._select_category(interaction)

        self.assertEqual(view.category, "Badges")
        self.assertIsNone(view.selected_item_id)
        item_select = view.children[1]
        self.assertEqual(
            {option.value for option in item_select.options},
            {"astral_badge", "cipher_badge", "memory_badge", "arcade_champion_badge"},
        )
        self.assertIn("Choose a category", interaction.response.edited["embed"].description)

    async def test_equip_action_rechecks_live_ownership_and_saves_equipped_state(self):
        player = {
            "astral_activity_spendable_ap": 200,
            "astral_arcade_frames": ["Celestial Display Frame"],
        }
        view, game, _cog = self._view(player)
        equip = self._Interaction()

        await view._equip_selected(equip)

        self.assertEqual(
            game.data["42"]["astral_arcade_equipped_frame"],
            "celestial_frame",
        )
        self.assertTrue(game.saved)
        self.assertIn("Equipped Celestial Display Frame", equip.edited["embed"].description)

    async def test_separate_shop_views_cannot_purchase_the_same_item_twice(self):
        player = {"astral_activity_spendable_ap": 200}
        game = self._Game(player)
        cog = self._Cog(game)
        views = [
            activities.CosmeticShopView(cog, 42, "en", player=player),
            activities.CosmeticShopView(cog, 42, "en", player=player),
        ]
        for view in views:
            view.selected_item_id = "celestial_frame"
            view.confirming = True
            view._build_controls()

        interactions = (self._Interaction(), self._Interaction())
        await asyncio.gather(*(
            view._confirm_purchase(interaction)
            for view, interaction in zip(views, interactions)
        ))

        saved = game.data["42"]
        self.assertEqual(saved["astral_activity_spendable_ap"], 80)
        self.assertEqual(len(saved["astral_activity_transactions"]), 1)
        self.assertEqual(saved["astral_arcade_frames"].count("Celestial Display Frame"), 1)
        descriptions = [item.edited["embed"].description for item in interactions]
        self.assertEqual(sum("Purchased" in value for value in descriptions), 1)
        self.assertEqual(sum("already own" in value for value in descriptions), 1)

    async def test_concurrent_confirm_clicks_cannot_charge_cosmetic_twice(self):
        view, game, _cog = self._view()
        await view._request_purchase(self._Interaction())

        first = self._Interaction()
        second = self._Interaction()
        await asyncio.gather(
            view._confirm_purchase(first),
            view._confirm_purchase(second),
        )

        player = game.data["42"]
        self.assertEqual(player["astral_activity_spendable_ap"], 80)
        self.assertEqual(len(player["astral_activity_transactions"]), 1)
        self.assertIn("Celestial Display Frame", player["astral_arcade_frames"])
        self.assertEqual(len(second.response.sent), 1)

    def test_cosmetic_shop_copy_is_translated_for_all_core_locales(self):
        phrases = (
            "All Items",
            "Select a category",
            "Select a cosmetic",
            "Choose a category and an item to inspect its details.",
            "Confirm Purchase",
            "Confirm this purchase?",
            "This will spend {cost} AP. Your balance will be checked again before payment.",
            "Seasonal Cosmetics",
            "Season Score",
            "Active season only",
            "Seasonal Nebula Frame",
            "Seasonal Champion Insignia",
            "Seasonal Vanguard",
            "You already own this cosmetic.",
            "Not enough spendable AP: need {cost}, have {balance}. Lifetime AP is leaderboard-only.",
            "You do not own that cosmetic yet.",
            "Equipped {item}. Open a profile to preview your cosmetic identity.",
            "Unknown cosmetic item. Check a arcade cosmetics.",
            "Recent transactions",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(activities.ui_text(locale, phrase), phrase)

    def test_shop_overview_shows_current_balance_and_recent_transactions(self):
        player = {
            "astral_activity_spendable_ap": 345,
            "astral_activity_transactions": [{
                "item": "celestial_frame",
                "amount": 1,
                "ap_spent": 120,
                "at": "2026-12-18T09:00:00+00:00",
            }],
        }
        view = activities.CosmeticShopView(
            self._Cog(self._Game(player)), 42, "en", player=player,
        )
        description = view.build_embed().description
        self.assertIn("Spendable AP", description)
        self.assertIn("345", description)
        self.assertIn("Resource Exchange AP Remaining", description)
        self.assertIn("weekly resource AP cap", description)
        self.assertIn("Recent transactions", description)
        self.assertIn("Celestial Display Frame", description)
        self.assertIn("120 AP", description)

    async def test_shop_rejects_non_owner_and_exposes_category_filters(self):
        view, game, _cog = self._view()
        self.assertEqual(
            [item.value for item in view.children[0].options],
            ["all", "Profile Frames", "Badges", "Player Titles", "Seasonal Cosmetics"],
        )

        denied = self._Interaction(user_id=99)
        await view._request_purchase(denied)

        self.assertFalse(view.confirming)
        self.assertEqual(game.data["42"]["astral_activity_spendable_ap"], 200)
        self.assertTrue(denied.response.sent[0][1]["ephemeral"])

class ProgressionAndExchangeTests(unittest.IsolatedAsyncioTestCase):
    class _Lock:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    class _Game:
        def __init__(self, player=None):
            self.data = {"42": player or {}}
            self.saved = False

        def _user_lock(self, _uid):
            return ProgressionAndExchangeTests._Lock()

        def _load_saves(self):
            return self.data

        def _get_player(self, uid, data):
            return data.setdefault(str(uid), {})

        async def _save_data(self, data):
            self.saved = True

    def test_daily_reward_date_uses_personal_then_server_timezone(self):
        instant = datetime(2026, 12, 16, 18, 30, tzinfo=timezone.utc)
        self.assertEqual(
            activities._today({"timezone": "Asia/Ho_Chi_Minh"}, {}, 42, instant),
            "2026-12-17",
        )
        self.assertEqual(
            activities._today({}, {"_guild_timezones": {"42": "Asia/Bangkok"}}, 42, instant),
            "2026-12-17",
        )
        self.assertEqual(
            activities._today(
                {"timezone": "America/Los_Angeles"},
                {"_guild_timezones": {"42": "Asia/Bangkok"}},
                42, instant,
            ),
            "2026-12-16",
        )
        self.assertEqual(activities._today({}, {}, None, instant), "2026-12-16")

    async def test_failed_single_round_answer_does_not_award_lifetime_or_spendable_ap(self):
        class FakeCog:
            def __init__(self):
                self.recorded = None

            async def _interaction_allowed(self, interaction):
                return True

            async def record_result(self, *args, **kwargs):
                self.recorded = (args, kwargs)
                return "Challenge completed: +0 Astral Points."

        class FakeResponse:
            def __init__(self):
                self.done = False

            def is_done(self):
                return self.done

            async def defer(self, **kwargs):
                self.done = True

        cog = FakeCog()
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=42), response=FakeResponse(), guild_id=7,
        )

        async def edit_original_response(**kwargs):
            interaction.kwargs = kwargs
        interaction.edit_original_response = edit_original_response
        view = activities.ActivityGameView(
            cog, 42, "en", "cipher", "RIGHT",
            ["RIGHT", "WRONG A", "WRONG B", "WRONG C", "WRONG D"],
            30, "Correct answer: RIGHT.", reward_eligible=True, difficulty="hard",
        )
        await view._choose("WRONG A")(interaction)
        args, kwargs = cog.recorded
        self.assertEqual(args[1:], ("cipher", 0, False))
        self.assertEqual(kwargs, {"guild_id": 7})
        self.assertIn("+0", interaction.kwargs["embed"].description)

    async def test_concurrent_duplicate_arcade_results_award_daily_ap_only_once(self):
        game = self._Game()
        lock = asyncio.Lock()
        game._user_lock = lambda _uid: lock
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: game))

        results = await asyncio.gather(
            cog.record_result(42, "memory", 30, True),
            cog.record_result(42, "memory", 30, True),
        )

        player = game.data["42"]
        self.assertEqual(player["astral_activity_points"], 30)
        self.assertEqual(player["astral_activity_spendable_ap"], 30)
        self.assertEqual(player["astral_activities"]["points"], 30)
        self.assertEqual(player["astral_activities"]["played"], ["memory"])
        self.assertEqual(player["arcade_game_stats"]["memory"]["wins"], 1)
        self.assertEqual(sum("+30 Astral Points" in result for result in results), 1)
        self.assertEqual(
            sum("already been claimed" in result for result in results),
            1,
        )

    async def test_arcade_result_tracks_lifetime_and_spendable_ap_separately(self):
        game = self._Game()
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: game))
        result = await cog.record_result(42, "memory", 30, True)
        player = game.data["42"]
        self.assertIn("+30 Astral Points", result)
        self.assertEqual(player["astral_activity_points"], 30)
        self.assertEqual(player["astral_activity_spendable_ap"], 30)
        self.assertEqual(player["arcade_game_stats"]["memory"]["wins"], 1)
        self.assertIn("arcade_memory_first", player["achievements"])
        self.assertTrue(game.saved)

    async def test_ap_exchange_uses_spendable_wallet_and_weekly_resource_cap(self):
        player = {"astral_activity_points": 900, "astral_activity_spendable_ap": 300}
        game = self._Game(player)
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: game))

        class FakeContext:
            author = SimpleNamespace(id=42)

            def __init__(self):
                self.messages = []

            async def send(self, message):
                self.messages.append(message)

        ctx = FakeContext()
        await cog.activities_exchange.callback(cog, ctx, "coins", 30)
        self.assertEqual(player["astral_activity_points"], 900)
        self.assertEqual(player["astral_activity_spendable_ap"], 0)
        self.assertEqual(player["coins"], 3000)
        self.assertEqual(player["astral_activity_exchange_week"]["coins"], 3000)
        self.assertEqual(player["astral_activity_exchange_week"]["ap_spent"], 300)
        self.assertTrue(game.saved)
        await cog.activities_exchange.callback(cog, ctx, "coins", 1)
        self.assertEqual(player["astral_activity_spendable_ap"], 0)
        self.assertIn("Not enough spendable AP", ctx.messages[-1])

    def test_progression_roles_have_distinct_colors_and_ascending_thresholds(self):
        tiers = activities.AstralActivities._PROGRESSION_ROLE_TIERS
        self.assertEqual([tier[0] for tier in tiers], sorted(tier[0] for tier in tiers))
        self.assertEqual(len({tier[1] for tier in tiers}), len(tiers))
        self.assertEqual(len({tier[2] for tier in tiers}), len(tiers))

    def test_all_managed_role_families_have_individual_colors(self):
        cog = activities.AstralActivities(SimpleNamespace())
        specs = cog._managed_role_specs()
        colors = [color for _, _, color in specs]
        self.assertEqual(len(colors), len(set(colors)))




    async def test_role_sync_replaces_only_lower_progression_roles(self):
        class FakeRole:
            def __init__(self, role_id, name, position, colour=0):
                self.id, self.name, self.position = role_id, name, position
                self.colour = SimpleNamespace(value=colour)

            def __ge__(self, other):
                return self.position >= other.position

            async def edit(self, colour=None, reason=None):
                if colour is not None:
                    self.colour = colour

        class FakeGuild:
            def __init__(self, roles, bot_member):
                self.roles = roles
                self.me = bot_member
                self._next_role_id = 100

            async def create_role(self, name, colour, reason=None):
                role = FakeRole(self._next_role_id, name, 0, colour.value)
                self._next_role_id += 1
                self.roles.append(role)
                return role

            async def edit_role_positions(self, positions, reason=None):
                for role, position in positions.items():
                    role.position = position

        class FakeMember:
            def __init__(self, guild, roles):
                self.guild, self.roles, self.id = guild, roles, 42

            async def add_roles(self, *roles, reason=None):
                for role in roles:
                    if role not in self.roles:
                        self.roles.append(role)

            async def remove_roles(self, *roles, reason=None):
                self.roles = [role for role in self.roles if role not in roles]

        bot_top = FakeRole(99, "ASTRIX Bot", 50)
        legacy_low = FakeRole(1, "ASTRIX • Lv.05 — Wayfinder", 1)
        legacy_mid = FakeRole(activities.LEGACY_EXPLORER_ROLE_ID, "ASTRIX • Lv.10 — Explorer", 2)
        legacy_high = FakeRole(3, "ASTRIX • Lv.20 — Pathfinder", 3)
        unrelated_arcade = FakeRole(4, "ASTRIX • Arcade Champion", 4)
        event = FakeRole(5, "Event Participant", 5)
        stale_restorer = FakeRole(6, "ASTRIX • Restorer", 6)
        stale_collector = FakeRole(7, "ASTRIX • Astral Collector", 7)
        stale_mythic = FakeRole(8, "ASTRIX • Astral Sovereign", 8)
        guild = FakeGuild(
            [legacy_low, legacy_mid, legacy_high, unrelated_arcade, event,
             stale_restorer, stale_collector, stale_mythic],
            SimpleNamespace(guild_permissions=SimpleNamespace(manage_roles=True), top_role=bot_top),
        )
        member = FakeMember(guild, [legacy_low, legacy_mid, legacy_high, unrelated_arcade, event,
                                    stale_restorer, stale_collector, stale_mythic])
        lower_member = FakeMember(guild, [])
        fake_game = SimpleNamespace()
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: fake_game))
        player = {
            "museum_lv": 20, "dig_lv": 20,
            "completed": [f"entry-{i}" for i in range(100)],
            "achievements": ["mythic_owner"],
        }

        with patch.object(activities.discord, "Member", FakeMember):
            await cog._sync_progression_role(member, player=player)
            await cog._sync_progression_role(lower_member, player={"museum_lv": 5, "dig_lv": 1})

        main_roles = {tier[1] for tier in cog._PROGRESSION_ROLE_TIERS}
        self.assertEqual(len([r for r in guild.roles if r.name in main_roles]), 7)
        self.assertEqual(
            [next(r for r in guild.roles if r.name == name).colour.value for _, name, _ in cog._PROGRESSION_ROLE_TIERS],
            [colour for _, _, colour in cog._PROGRESSION_ROLE_TIERS],
        )
        earned_main = activities.evaluate_player_roles(player)["main"]
        target = next(r for r in guild.roles if r.name == earned_main)
        newcomer = next(r for r in guild.roles if r.name == "ASTRIX • Newcomer")
        self.assertIn(target, member.roles)
        self.assertNotIn(legacy_low, member.roles)
        self.assertIn(legacy_mid, member.roles, "required Explorer baseline must never be removed")
        self.assertNotIn(legacy_high, member.roles)
        self.assertIn(unrelated_arcade, member.roles)
        self.assertIn(event, member.roles)
        self.assertNotIn(stale_restorer, member.roles)
        self.assertNotIn(stale_collector, member.roles)
        self.assertNotIn(stale_mythic, member.roles)
        self.assertIn(next(r for r in guild.roles if r.name == "ASTRIX • Golden Seeker"), member.roles)
        self.assertIn(next(r for r in guild.roles if r.name == "ASTRIX • Mythic Chosen"), member.roles)
        self.assertIn(newcomer, member.roles, "Explorer holders receive their Newcomer companion role")
        self.assertNotIn(newcomer, lower_member.roles, "non-Explorer members must not receive Newcomer automatically")
        self.assertNotIn(legacy_mid, lower_member.roles, "Explorer is opt-in and must never be auto-granted")
        explorer = next(r for r in guild.roles if r.name == "ASTRIX • Explorer")
        adventurer = next(r for r in guild.roles if r.name == "ASTRIX • Adventurer")
        self.assertLess(newcomer.position, explorer.position)
        self.assertLess(explorer.position, adventurer.position)

    def test_existing_member_reconciliation_and_owner_recovery_are_registered(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "museum" / "activities.py").read_text(encoding="utf-8")
        self.assertIn("async def on_ready(self):", source)
        self.assertNotIn("async def on_member_join(self, member):", source)
        self.assertIn('name="progression_sync"', source)
        self.assertIn("guild.chunk(cache=True)", source)
        self.assertIn("_sync_progression_role(\n                member, player=player, roles_ready=True,", source)
        self.assertEqual(
            source.count("progression_sync_target_ids(member_role_ids, explorer_role_ids)"),
            2,
        )
        self.assertIn("EXPLORER_ROLE_NAMES", source)
        self.assertNotIn("remove_roles(legacy_explorer", source)
        self.assertIn("Synchronizing progression roles…", source)
        progression_source = (Path(__file__).resolve().parents[1] / "museum" / "player_progression.py").read_text(encoding="utf-8")
        self.assertIn("LEGACY_EXPLORER_ROLE_ID = 1582443916698063035", progression_source)
        self.assertIn("for uid, role_ids in member_role_ids.items()", progression_source)
        self.assertIn("explorer_ids.add(LEGACY_EXPLORER_ROLE_ID)", progression_source)


    def test_ap_wallet_and_exchange_copy_is_localized_for_all_selectable_locales(self):
        templates = (
            "SPENDABLE AP",
            "LIFETIME AP",
            "Astral Arcade lifetime AP",
            "Spendable Astral Points",
            "Choose coins, fragments, shards, rough or astral.",
            "Weekly resource AP budget reached ({used}/{cap}).",
            "Exchanged {cost} AP for {reward} {resource}. Spendable AP: {balance}. Weekly resource AP: {spent}/{cap}.{completion}",
            "Purchased {item} for {cost} AP. Spendable AP: {balance}.",
            "Weekly {resource} exchange cap reached ({cap}).",
            "Not enough spendable AP: need {cost}, have {balance}. Lifetime AP is leaderboard-only.",
            "Exchanged {cost} AP for {reward} {resource}. Spendable AP: {balance}. Weekly cap used: {used}/{cap}.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            for template in templates:
                with self.subTest(locale=locale, template=template):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    for placeholder in ("{resource}", "{cap}", "{cost}", "{balance}", "{reward}", "{used}"):
                        if placeholder in template:
                            self.assertIn(placeholder, translated)

class ProgressionOwnerAuthorizationTests(unittest.IsolatedAsyncioTestCase):
    async def _context(self, author_id, owner_id=101, administrator=False):
        async def is_owner(_user):
            return False

        async def application_info():
            return SimpleNamespace(owner=None, team=None)

        bot = SimpleNamespace(
            is_owner=is_owner,
            application_info=application_info,
        )
        author = SimpleNamespace(
            id=author_id,
            guild_permissions=SimpleNamespace(administrator=administrator),
        )
        guild = SimpleNamespace(owner_id=owner_id)
        return SimpleNamespace(bot=bot, author=author, guild=guild)

    async def test_guild_owner_can_run_progression_sync(self):
        ctx = await self._context(author_id=101)
        self.assertTrue(await activities._is_progression_owner(ctx))

    async def test_guild_administrator_can_run_progression_sync(self):
        ctx = await self._context(author_id=202, administrator=True)
        self.assertTrue(await activities._is_progression_owner(ctx))

    async def test_regular_member_cannot_run_progression_sync(self):
        ctx = await self._context(author_id=303)
        self.assertFalse(await activities._is_progression_owner(ctx))
