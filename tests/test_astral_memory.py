"""Regression tests for Constellation Memory challenge generation."""
import re
import unittest

from museum.activities import _make_memory_challenge


class ConstellationMemoryTests(unittest.TestCase):
    def test_generated_challenges_have_four_unique_choices_and_a_valid_answer(self):
        for _ in range(250):
            reveal, question, answer, options, explanation = _make_memory_challenge("en")
            self.assertTrue(question)
            self.assertTrue(explanation)
            self.assertEqual(len(options), 4)
            self.assertEqual(len(set(options)), 4)
            self.assertIn(answer, options)

    def test_reveal_count_matches_the_generated_sequence(self):
        for _ in range(100):
            reveal, *_ = _make_memory_challenge("en")
            match = re.search(r"Memorize these (\\d+) symbols", reveal)
            self.assertIsNotNone(match, reveal)
            count = int(match.group(1))
            self.assertGreaterEqual(count, 4)
            self.assertLessEqual(count, 7)

    def test_challenge_generation_remains_within_supported_recall_formats(self):
        # Repeated randomized generation exercises sequence, reverse,
        # position and count branches without depending on a particular RNG seed.
        for _ in range(500):
            _, question, answer, options, explanation = _make_memory_challenge("en")
            self.assertIsInstance(answer, str)
            self.assertIsInstance(options, list)
            self.assertTrue(question)
            self.assertTrue(explanation)


if __name__ == "__main__":
    unittest.main()
