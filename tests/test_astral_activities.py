import random
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from _loader import load

activities = load("activities")
config = load("config")


class ConstellationMemoryTests(unittest.TestCase):
    def test_each_recall_format_has_four_unique_choices_and_the_answer(self):
        modes = ("sequence", "reverse", "position", "count")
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
