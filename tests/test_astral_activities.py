import random
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from _loader import load

activities = load("activities")
config = load("config")
from museum.i18n import ui_text
from museum.help_i18n import help_text


class ConstellationMemoryTests(unittest.TestCase):
    def test_expedition_reward_remains_below_memory_and_cipher_without_currency(self):
        self.assertEqual(activities.REWARDS["expedition"], 20)
        self.assertEqual(activities.REWARDS["memory"], 30)
        self.assertEqual(activities.REWARDS["cipher"], 30)
        self.assertEqual(activities.DAILY_CAP, 100)
        self.assertEqual(activities._activity_coin_reward("expedition", True), 0)
        self.assertEqual(activities._activity_coin_reward("expedition", False), 0)
        for game in activities.LABELS:
            self.assertEqual(activities._activity_coin_reward(game, True), 0)
            self.assertEqual(activities._activity_coin_reward(game, False), 0)

    def test_each_recall_format_has_four_unique_choices_and_the_answer(self):
        modes = ("sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path")
        original_choice = random.choice
        for mode in modes:
            def choose(options, selected=mode):
                if tuple(options) == modes:
                    return selected
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                reveal, question, answer, options, explanation = (
                    activities._make_memory_challenge("en")
                )

            with self.subTest(mode=mode):
                self.assertTrue(reveal)
                self.assertTrue(question)
                self.assertTrue(explanation)
                self.assertEqual(len(options), 4)
                self.assertEqual(len(set(options)), 4)
                self.assertIn(answer, options)

    def test_symbol_sets_produce_four_unique_answers(self):
        symbols = ["✦", "◆", "☾", "✧", "●"]
        sequence = "✦ → ◆ → ☾ → ✧ → ●"
        for mode, answer in (
            ("sequence", sequence),
            ("reverse", "● → ✧ → ☾ → ◆ → ✦"),
            ("position", "☾"),
            ("count", "2"),
        ):
            options = activities._memory_options(answer, mode, symbols)
            with self.subTest(mode=mode):
                self.assertEqual(len(options), 4)
                self.assertEqual(len(set(options)), 4)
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

    def test_echo_map_includes_the_complete_sector_to_clue_mapping(self):
        modes = ("hazard_scan", "resonance", "echo_map", "relic_trace")
        original_choice = random.choice
        def choose(options):
            if tuple(options) == modes:
                return "echo_map"
            return original_choice(options)
        with patch.object(activities.random, "choice", side_effect=choose):
            prompt, answer, options, explanation = activities._make_expedition_challenge("en")
        self.assertIn("Beacon code", prompt)
        for sector in ("North", "East", "South", "West"):
            self.assertIn(sector, prompt)
        self.assertIn(answer, options)
        self.assertEqual(len(set(options)), 4)

    def test_expedition_scanner_copy_is_localized_for_supported_locales(self):
        locales = ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de")
        templates = (
            "Your geode scanner reports four sectors: {scan}. Which sector is safe to enter?",
            "The {sector} sector has a stable reading and is the safe route.",
            "The geode core resonates at frequency {target}. Scanner readings — {scan}. Which sector matches the core?",
            "The {sector} sector matches the core frequency of {target}.",
            "Beacon code {signal} decodes to trail marker {clue}. Sector scanner readings: {scan}. Which sector matches?",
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


    def test_raid_solo_copy_does_not_require_a_squad(self):
        for locale, phrase in (("en", "Which sector should you strike?"), ("vi", "Bạn nên tấn công khu vực nào?")):
            with self.subTest(locale=locale):
                copy = activities._RAID_COPY[locale]["modes"][0][1]
                self.assertIn(phrase, copy)
                self.assertNotIn("squad", copy.lower())
                self.assertNotIn("đội", copy.lower())

    def test_owner_operations_are_registered(self):
        from pathlib import Path
        source = Path(activities.__file__).read_text(encoding="utf-8")
        for command in ("activities_admin", "activities_admin_player", "activities_admin_reset", "activities_admin_preview"):
            self.assertIn(command, source)
        self.assertIn("score_eligible", source)
        self.assertIn("Practice completed. No Astral Points or currency were awarded.", source)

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

    def test_practice_replay_help_is_localized_for_every_selectable_locale(self):
        source = "Play eight Constellation Memory mechanics, four Astral Cipher formats, four Geode Expedition scanner encounters and four Astral Raid tactical encounters. Each game has one score-eligible attempt per day; additional replays are practice-only and award no AP."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                translated = help_text(locale, source, ui_text)
                self.assertNotEqual(translated, source)
                self.assertIn("AP", translated)

    def test_raid_help_is_localized_for_every_selectable_locale(self):
        source = "Play eight Constellation Memory mechanics, four Astral Cipher formats, four Geode Expedition scanner encounters and four Astral Raid tactical encounters. Each game has one score-eligible attempt per day; additional replays are practice-only and award no AP."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(help_text(locale, source, ui_text), source)



if __name__ == "__main__":
    unittest.main()


class ActivityDifficultyTests(unittest.TestCase):
    def test_easy_medium_hard_change_choice_pressure_without_changing_answer(self):
        answer = "North"
        choices = ["North", "East", "South", "West"]
        easy = activities._difficulty_options(answer, choices, "easy")
        medium = activities._difficulty_options(answer, choices, "medium")
        hard = activities._difficulty_options(answer, choices, "hard")
        self.assertEqual(len(easy), 3)
        self.assertEqual(len(medium), 4)
        self.assertEqual(len(hard), 5)
        for options in (easy, medium, hard):
            self.assertIn(answer, options)
            self.assertEqual(len(options), len(set(options)))

    def test_difficulty_options_recover_answer_if_generator_omits_it(self):
        options = activities._difficulty_options("North", ["East", "South", "West"], "easy")
        self.assertEqual(options[0], "North")
        self.assertEqual(len(options), 3)

    def test_difficulty_picker_has_three_choices(self):
        class FakeCog:
            pass
        view = activities.ActivityDifficultyView(FakeCog(), 42, "en", "cipher")
        self.assertEqual(len(view.children), 3)
        self.assertEqual(
            [child.label for child in view.children],
            ["Easy", "Medium", "Hard"],
        )

