import random
import re
import time
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from types import SimpleNamespace

from _loader import load

activities = load("activities")
config = load("config")
from museum.i18n import ui_text
from museum.help_i18n import help_text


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

        self.assertEqual(len(hub.children), 2)
        self.assertTrue(all(type(item).__name__ == "Select" for item in hub.children))
        for view in (difficulty, game, raid):
            with self.subTest(view=type(view).__name__):
                self.assertEqual(sum(type(item).__name__ == "Select" for item in view.children), 1)
                self.assertLessEqual(len(view.children), 2)
                self.assertEqual(sum(type(item).__name__ == "Button" for item in view.children), 1)

    def test_activity_selector_labels_are_localized_in_all_phone_languages(self):
        phrases = (
            "Choose an activity", "More options", "Choose your answer",
            "Choose your target", "Display Profile",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)


class PracticeModeTests(unittest.IsolatedAsyncioTestCase):
    def test_daily_rewards_expire_without_disabling_practice(self):
        for game in activities.LABELS:
            with self.subTest(game=game):
                self.assertTrue(activities._reward_eligible({"played": [], "points": 0}, game))
                self.assertFalse(activities._reward_eligible({"played": [game], "points": 0}, game))
                self.assertFalse(activities._reward_eligible({"played": [], "points": 100}, game))
                self.assertFalse(activities._reward_eligible({"played": [], "points": 120}, game))

    async def test_cipher_answer_submission_rechecks_gameplay_category(self):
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
            "memory": 30, "cipher": 30, "expedition": 20, "raid": 20,
        })
        self.assertEqual(sum(activities.REWARDS.values()), activities.DAILY_CAP)
        self.assertEqual(activities.DAILY_CAP, 100)
        for game in activities.LABELS:
            self.assertEqual(activities._activity_coin_reward(game, True), 0)
            self.assertEqual(activities._activity_coin_reward(game, False), 0)

    def test_practice_and_score_copy_is_localized(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            with self.subTest(locale=locale):
                practice = ui_text(locale, "Practice run complete — no Astral Points, Coins or resources were awarded. Your daily reward eligibility is unchanged.")
                self.assertNotEqual(practice, "Practice run complete — no Astral Points, Coins or resources were awarded. Your daily reward eligibility is unchanged.")
                protocol = ui_text(locale, "One reward-eligible attempt per game each day. Daily cap: 100 Astral Points. No Coins, Fragments, Shards or Geode Stones are awarded. Dig remains the primary farming route. After rewards are claimed, every challenge remains playable in Practice Mode with zero rewards.")
                self.assertNotEqual(protocol, "One reward-eligible attempt per game each day. Daily cap: 100 Astral Points. No Coins, Fragments, Shards or Geode Stones are awarded. Dig remains the primary farming route. After rewards are claimed, every challenge remains playable in Practice Mode with zero rewards.")

    def test_help_explains_unlimited_reward_free_practice_in_all_core_locales(self):
        source = "Open the Astral Arcade: eight Memory mechanics, four Cipher puzzles, four Geode scanner encounters and four solo Raid encounters. One reward-eligible attempt per game daily; unlimited Practice Mode afterwards."
        expert_source = "Open the private Astral Arcade: choose Easy / Medium / Hard / Impossible. Hard uses multi-step expert deduction and longer recall sequences. Impossible removes multiple-choice hints and requires typed answers with two attempts. Memory previews auto-hide after a short timed window. One scored attempt per game daily; afterwards unlimited zero-reward Practice Mode. Use /activities for a private session."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(help_text(locale, source, ui_text), source)
                self.assertNotEqual(help_text(locale, expert_source, ui_text), expert_source)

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
                self.assertEqual(len(options), 10)
                self.assertEqual(len(set(options)), 10)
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

    def test_gameplay_channel_gate_keeps_both_configured_categories(self):
        self.assertTrue(config.is_allowed_gameplay_channel(
            SimpleNamespace(category_id=1582431406850834674)
        ))
        self.assertTrue(config.is_allowed_gameplay_channel(
            SimpleNamespace(category_id=1576850144614289548)
        ))
        self.assertFalse(config.is_allowed_gameplay_channel(
            SimpleNamespace(category_id=123456789)
        ))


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

    def test_hard_expedition_uses_a_multi_constraint_checksum_puzzle(self):
        for locale in ("en", "vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            prompt, answer, options, explanation = activities._make_expedition_challenge(locale, "hard")
            with self.subTest(locale=locale):
                self.assertIn(answer, options)
                self.assertEqual(len(options), 4)
                self.assertIn("F=", prompt)
                self.assertIn("P=", prompt)
                self.assertIn("R=", prompt)
                self.assertIn("D=", prompt)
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


    def test_raid_reward_keeps_total_daily_ceiling_at_one_hundred(self):
        self.assertEqual(activities.REWARDS["raid"], 20)
        self.assertEqual(sum(activities.REWARDS.values()), activities.DAILY_CAP)
        self.assertEqual(activities.DAILY_CAP, 100)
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
            [activities._difficulty_reward("memory", tier) for tier in ("easy", "medium", "hard")],
            [15, 23, 30],
        )
        self.assertEqual(
            [activities._difficulty_reward("expedition", tier) for tier in ("easy", "medium", "hard")],
            [10, 15, 20],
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
        self.assertEqual(hard_total, activities.DAILY_CAP)

    def test_selected_difficulty_keeps_all_four_games_answerable(self):
        for difficulty in ("easy", "medium", "hard"):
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
                        expected = (
                            10 if key == "memory" and difficulty == "hard"
                            else 12 if key == "cipher" and difficulty == "hard"
                            else 5 if key in {"memory", "cipher"}
                            else 4
                        )
                        self.assertEqual(len(options), expected)
                        self.assertEqual(len(set(options)), expected)

    def test_memory_grid_size_tracks_selected_difficulty(self):
        modes = ("sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path")
        original_choice = random.choice
        def choose(options):
            if tuple(options) == modes:
                return "grid"
            return original_choice(options)
        expected = {"easy": "3×3", "medium": "4×4", "hard": "8×8"}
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
        self.assertIn('player.get("phone_mode")', source)
        self.assertIn("render_activity_banner", source)

    def test_prefix_activities_posts_the_panel_in_the_invoking_channel(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "museum" / "activities.py").read_text(encoding="utf-8")
        self.assertIn('@commands.hybrid_group(', source)
        self.assertIn('name="activities", aliases=["activity", "mini"]', source)
        self.assertIn("await ctx.send(embed=embed, view=view", source)
        self.assertNotIn("await ctx.author.send(embed=embed, view=view", source)
        self.assertNotIn("Astral Arcade sent to your DMs.", source)
        self.assertIn('if getattr(ctx, "interaction", None) is not None:', source)
        self.assertIn("interaction.user.id != self.owner_id", source)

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
            expected = (720, 960) if phone_mode else (1200, 770)
            for screen in screens:
                with self.subTest(phone_mode=phone_mode, screen=screen):
                    image = render_activity_banner(
                        screen, difficulty="MEDIUM", mode="TEST",
                        title="Astral Arcade", subtitle="Private challenge",
                        prompt="Live challenge data", detail="Live explanation",
                        metrics=["30 AP MAX", "75%"], phone_mode=phone_mode,
                        _locale="en",
                    )
                    self.assertEqual(image.size, expected)

    def test_owner_arcade_operations_are_registered_and_reset_only_eligibility(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "museum" / "activities.py").read_text(encoding="utf-8")
        self.assertIn('@activities.group(name="admin"', source)
        self.assertIn('@activities_admin.command(name="player")', source)
        self.assertIn('@activities_admin.command(name="reset")', source)
        self.assertIn('@activities_admin.command(name="preview")', source)
        self.assertIn('qualified.startswith("activities admin")', source)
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
        self.assertEqual(cog.records[0][1:], ("raid", 13, False))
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
        self.assertEqual(player["astral_activity_spendable_ap"], 100)
        self.assertEqual(player["coins"], 2000)
        self.assertEqual(player["astral_activity_exchange_week"]["coins"], 2000)
        self.assertEqual(player["astral_activity_exchange_week"]["ap_spent"], 200)
        self.assertTrue(game.saved)
        await cog.activities_exchange.callback(cog, ctx, "coins", 1)
        self.assertEqual(player["astral_activity_spendable_ap"], 100)
        self.assertIn("Weekly resource AP budget reached", ctx.messages[-1])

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


class ActivitiesExpertTierTests(unittest.TestCase):
    def test_hard_and_impossible_use_the_existing_reward_ceiling(self):
        for key in activities.LABELS:
            self.assertEqual(
                activities._difficulty_reward(key, "impossible"),
                activities._difficulty_reward(key, "hard"),
            )
        self.assertEqual(activities.DIFFICULTY_MULTIPLIERS["impossible"], 1.0)

    def test_hard_gets_more_choices_and_impossible_gets_none(self):
        answer = "SIGIL"
        candidates = [answer, "NOVA", "ORBIT", "COMET", "ASTRA", "ECHO", "LUNA", "VOID", "STAR", "RIFT"]
        self.assertEqual(len(activities._difficulty_options(answer, candidates, "hard")), 10)
        self.assertEqual(activities._difficulty_options(answer, candidates, "impossible"), [])

    def test_typed_answers_accept_only_normalized_exact_values(self):
        self.assertTrue(activities._activity_answer_matches("en", "cipher", "SINGULARITY", "  singularity  "))
        self.assertTrue(activities._activity_answer_matches("en", "memory", "✦ → ◆ → ☾", "✦  ->  ◆  → ☾"))
        self.assertTrue(activities._activity_answer_matches("vi", "raid", "Bắc", "north"))
        self.assertFalse(activities._activity_answer_matches("en", "cipher", "SINGULARITY", "SINGULAR"))
        self.assertFalse(activities._activity_answer_matches("en", "expedition", "North", "East"))

    def _assert_single_checksum_solution(self, prompt, answer, difficulty):
        rows = re.findall(
            r"(North|East|South|West): F=(\d+), P=(\d+), R=(\d+)(?:, D=(\d+))?",
            prompt,
        )
        self.assertEqual(len(rows), 4, prompt)
        match = re.search(r"checksum(?: equals)? (\d+)", prompt)
        self.assertIsNotNone(match, prompt)
        target = int(match.group(1))
        solutions = []
        for sector, frequency, pressure, resonance, drift in rows:
            f, p, r = int(frequency), int(pressure), int(resonance)
            d = int(drift)
            common = (
                f * p + 11 * r ** 2
                + ((d * f) % 97)
                + ((p * r) % 89)
            )
            if difficulty == "hard":
                valid = f % 2 == 1 and (r + d) % 4 == 0
                checksum = common % 997
            else:
                valid = (f + p + r + d) % 3 == 0
                checksum = (common + 3 * d ** 2) % 9973
            if valid and checksum == target:
                solutions.append(sector)
        self.assertEqual(solutions, [answer], prompt)

    def test_hard_and_impossible_expedition_and_raid_have_unique_solutions(self):
        for difficulty in ("hard", "impossible"):
            for game_key, generator in (
                ("expedition", activities._make_expedition_challenge),
                ("raid", activities._make_raid_challenge),
            ):
                for _ in range(100):
                    prompt, answer, options, explanation = generator("en", difficulty)
                    with self.subTest(difficulty=difficulty, game=game_key):
                        self.assertTrue(explanation)
                        self._assert_single_checksum_solution(prompt, answer, difficulty)
                        self.assertIn(answer, options)
                        selected_options = activities._difficulty_options(answer, options, difficulty)
                        if difficulty == "impossible":
                            self.assertEqual(selected_options, [])
                        else:
                            self.assertEqual(set(selected_options), set(options))
                            self.assertEqual(len(selected_options), 4)

    def test_expert_sector_prompts_and_answers_support_every_core_locale(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for difficulty in ("hard", "impossible"):
                prompt, answer, options, explanation = activities._make_expedition_challenge(locale, difficulty)
                with self.subTest(locale=locale, difficulty=difficulty):
                    self.assertIn(answer, prompt)
                    self.assertIn("F=", prompt)
                    self.assertIn("D=", prompt)
                    self.assertTrue(activities._activity_answer_matches(locale, "expedition", answer, answer))
                    self.assertTrue(explanation)

    def test_impossible_views_have_typed_answer_control_only(self):
        cog = SimpleNamespace()
        game = activities.ActivityGameView(
            cog, 42, "en", "cipher", "SIGIL", [], 30, "Decoded.",
            difficulty="impossible",
        )
        raid = activities.RaidBattleView(
            cog, 42, "en",
            [("Decode", "North", [], "North is correct.")] * 3,
            difficulty="impossible",
        )
        for view in (game, raid):
            self.assertFalse(any(type(item).__name__ == "Select" for item in view.children))
            self.assertEqual(
                sum(type(item).__name__ == "Button" for item in view.children),
                2,
            )
            self.assertTrue(any("Enter Answer" in item.label for item in view.children))

    def test_memory_preview_time_is_tiered_and_cannot_be_skipped(self):
        class FakeCog:
            async def _interaction_allowed(self, interaction):
                return True

            async def open_hub(self, interaction):
                raise AssertionError("An early Ready press must not leave the reveal screen.")

        class FakeResponse:
            def __init__(self):
                self.sent = None

            async def send_message(self, *args, **kwargs):
                self.sent = (args, kwargs)

        expected = {"easy": 6.0, "medium": 4.0, "hard": 1.5, "impossible": 1.1}
        for tier, seconds in expected.items():
            view = activities.MemoryReadyView(
                FakeCog(), 42, "en", "Recall", "A", ["A"], "Answer A.",
                difficulty=tier,
            )
            self.assertEqual(view.reveal_seconds, seconds)
            view.reveal_started_at = 100.0
            interaction = SimpleNamespace(
                user=SimpleNamespace(id=42),
                response=FakeResponse(),
            )
            with patch.object(activities.time, "monotonic", return_value=100.1):
                import asyncio
                asyncio.run(view._ready(interaction))
            self.assertIsNotNone(interaction.response.sent)
            self.assertTrue(interaction.response.sent[1]["ephemeral"])

    def test_memory_reveal_timer_starts_from_display_not_view_construction(self):
        class FakeCog:
            async def _interaction_allowed(self, interaction):
                return True

            async def open_hub(self, interaction):
                raise AssertionError("Not expected.")

        view = activities.MemoryReadyView(
            FakeCog(), 42, "en", "Recall", "A", ["A"], "Answer A.",
            difficulty="hard",
        )
        self.assertIsNone(view.reveal_started_at)
        with patch.object(activities.time, "monotonic", return_value=123.0), \\
             patch.object(activities.asyncio, "create_task", return_value=SimpleNamespace(cancel=lambda: None)):
            view.start_reveal_timer()
        self.assertEqual(view.reveal_started_at, 123.0)

    def test_activities_impossible_labels_are_localized(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in ("Impossible", "Enter Answer", "Recall Phase", "Preview ended. The pattern is hidden."):
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
