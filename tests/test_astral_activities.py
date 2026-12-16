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


if __name__ == "__main__":
    unittest.main()
