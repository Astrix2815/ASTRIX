"""Regression tests for Constellation Memory challenge generation."""
import unittest

from _loader import load

_make_memory_challenge = load("activities")._make_memory_challenge


class ConstellationMemoryTests(unittest.TestCase):
    def test_generated_challenges_have_four_unique_choices_and_a_valid_answer(self):
        for _ in range(500):
            reveal, question, answer, options, explanation = _make_memory_challenge("en")
            self.assertTrue(reveal)
            self.assertTrue(question)
            self.assertTrue(explanation)
            self.assertEqual(len(options), 4)
            self.assertEqual(len(set(options)), 4)
            self.assertIn(answer, options)

    def test_nebula_path_keeps_right_arrow_as_a_direction_token(self):
        activities = load("activities")
        answer = "↑ · → · ↓ · ←"
        options = activities._memory_options(answer, "path", ["↑", "→", "↓", "←"])
        self.assertEqual(len(options), 4)
        self.assertEqual(len(set(options)), 4)
        self.assertIn(answer, options)
        self.assertTrue(all(" · " in option and "" not in option.split(" · ") for option in options))

    def test_reveal_is_nonempty_for_every_randomized_mechanic(self):
        for _ in range(250):
            reveal, *_ = _make_memory_challenge("en")
            self.assertTrue(reveal.strip())


if __name__ == "__main__":
    unittest.main()
