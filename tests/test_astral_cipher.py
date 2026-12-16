"""Regression tests for Astral Cipher puzzle generation and localization."""
import random
import unittest
from unittest.mock import patch

from _loader import load

activities = load("activities")
from museum.i18n import ui_text
from museum.help_i18n import help_text


class AstralCipherTests(unittest.TestCase):
    def test_generated_challenges_have_four_unique_choices_and_a_valid_answer(self):
        for _ in range(500):
            prompt, answer, options, explanation = activities._make_cipher_challenge("en")
            self.assertTrue(prompt)
            self.assertTrue(explanation)
            self.assertEqual(len(options), 4)
            self.assertEqual(len(set(options)), 4)
            self.assertIn(answer, options)

    def test_all_four_cipher_mechanics_generate_valid_challenges(self):
        modes = ("equation", "sequence", "binary", "caesar")
        original_choice = random.choice
        for mode in modes:
            def choose(options, selected=mode):
                if tuple(options) == modes:
                    return selected
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                prompt, answer, options, explanation = activities._make_cipher_challenge("en")
            with self.subTest(mode=mode):
                self.assertTrue(prompt)
                self.assertTrue(explanation)
                self.assertEqual(len(options), 4)
                self.assertEqual(len(set(options)), 4)
                self.assertIn(answer, options)

    def test_cipher_copy_is_localized_for_every_selectable_non_english_locale(self):
        templates = (
            "Complete the encrypted sequence: {sequence}, ?",
            "Each step increases by {step}.",
            "Each value doubles.",
            "The next value is {answer}. {rule}",
            "Convert the binary rune {binary} into a decimal number.",
            "Binary {binary} equals decimal {answer}.",
            "A signal was shifted forward by {shift} letters. Decode: {encoded}",
            "Shift each letter back by {shift}: {answer}.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            for template in templates:
                with self.subTest(locale=locale, template=template):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    for placeholder in ("{sequence}", "{step}", "{answer}", "{rule}", "{binary}", "{shift}", "{encoded}"):
                        if placeholder in template:
                            self.assertIn(placeholder, translated)


    def test_expanded_cipher_help_is_localized(self):
        source = (
            "Play eight Constellation Memory mechanics and four Astral Cipher formats: "
            "rune equations, number sequences, binary conversion and Caesar-shift decoding. "
            "One scored attempt per game each day."
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(help_text(locale, source, ui_text), source)


if __name__ == "__main__":
    unittest.main()
