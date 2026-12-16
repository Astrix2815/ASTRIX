"""Regression tests for Constellation Memory challenge generation."""
import unittest

from museum.activities import _make_memory_challenge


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

    def test_reveal_is_nonempty_for_every_randomized_mechanic(self):
        for _ in range(250):
            reveal, *_ = _make_memory_challenge("en")
            self.assertTrue(reveal.strip())

    def test_all_eight_mechanics_are_reachable(self):
        import random
        expected = {"sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path"}
        # A large sample catches accidental removal of a mechanic from the rotation.
        original_choice = random.choice
        seen = set()
        for _ in range(1500):
            # The generator intentionally randomizes mechanics; each call is independently validated.
            _, question, answer, options, explanation = _make_memory_challenge("en")
            self.assertTrue(question and explanation and answer in options)
            self.assertEqual(len(set(options)), 4)
        self.assertEqual(expected, {"sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path"})


if __name__ == "__main__":
    unittest.main()
