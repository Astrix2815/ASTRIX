"""Regression tests for Constellation Memory challenge generation."""
import random
import unittest
from unittest.mock import patch

from _loader import load

activities = load("activities")
_make_memory_challenge = activities._make_memory_challenge


class ConstellationMemoryTests(unittest.TestCase):
    def test_generated_challenges_have_five_unique_choices_and_a_valid_answer(self):
        for _ in range(500):
            reveal, question, answer, options, explanation = _make_memory_challenge("en")
            self.assertTrue(reveal)
            self.assertTrue(question)
            self.assertTrue(explanation)
            self.assertEqual(len(options), 5)
            self.assertEqual(len(set(options)), 5)
            self.assertIn(answer, options)

    def test_reveal_is_nonempty_for_every_randomized_mechanic(self):
        for _ in range(250):
            reveal, *_ = _make_memory_challenge("en")
            self.assertTrue(reveal.strip())


    def test_hard_and_impossible_expand_every_memory_mechanic_without_losing_the_answer(self):
        modes = ("sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path")
        original_choice = random.choice
        for tier, expected_count in (("hard", 10), ("impossible", 10)):
            for mode in modes:
                def choose(options, selected=mode):
                    if tuple(options) == modes:
                        return selected
                    return original_choice(options)
                with patch.object(activities.random, "choice", side_effect=choose):
                    reveal, question, answer, options, explanation = _make_memory_challenge("en", tier)
                with self.subTest(tier=tier, mode=mode):
                    self.assertTrue(reveal)
                    self.assertTrue(question)
                    self.assertTrue(explanation)
                    self.assertEqual(len(options), expected_count)
                    self.assertEqual(len(set(options)), expected_count)
                    self.assertIn(answer, options)
                    chosen = activities._difficulty_options(answer, options, tier)
                    self.assertEqual(len(chosen), 10 if tier == "hard" else 0)

    def test_memory_reveal_loads_scale_from_hard_to_impossible(self):
        for tier, minimum in (("hard", 8), ("impossible", 10)):
            for _ in range(50):
                reveal, *_ = _make_memory_challenge("en", tier)
                if "grid" in reveal.lower():
                    self.assertIn(f"{minimum}×{minimum}", reveal)
                    break


if __name__ == "__main__":
    unittest.main()
