"""Regression tests for Astral Cipher puzzle generation and localization."""
import random
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from _loader import load

activities = load("activities")
config = load("config")
from museum.i18n import ui_text
from museum.help_i18n import help_text


class AstralCipherTests(unittest.TestCase):
    def test_cipher_reward_is_leaderboard_only_and_daily_cap_is_preserved(self):
        self.assertEqual(activities.REWARDS["cipher"], 30)
        self.assertEqual(activities.DAILY_CAP, 100)
        self.assertEqual(activities._activity_coin_reward("cipher", True), 0)
        self.assertEqual(activities._activity_coin_reward("cipher", False), 0)
        self.assertEqual(activities._activity_coin_reward("expedition", True), 0)
        self.assertEqual(activities._activity_coin_reward("raid", True), 0)
        self.assertEqual(activities._activity_coin_reward("memory", True), 0)
        self.assertEqual(activities._activity_coin_reward("memory", False), 0)

    def test_gameplay_gate_allows_only_the_two_configured_categories(self):
        allowed_ids = (1582431406850834674, 1576850144614289548)
        for category_id in allowed_ids:
            with self.subTest(category_id=category_id):
                self.assertTrue(config.is_allowed_gameplay_channel(
                    SimpleNamespace(category_id=category_id)
                ))
                self.assertTrue(config.is_allowed_gameplay_channel(
                    SimpleNamespace(category_id=None, parent=SimpleNamespace(category_id=category_id))
                ))

        for channel in (
            SimpleNamespace(category_id=123456789),
            SimpleNamespace(category_id=None, parent=None),
            SimpleNamespace(category_id=None, parent=SimpleNamespace(category_id=123456789)),
        ):
            with self.subTest(channel=channel):
                self.assertFalse(config.is_allowed_gameplay_channel(channel))

    def test_generated_challenges_have_five_unique_choices_and_a_valid_answer(self):
        for _ in range(500):
            prompt, answer, options, explanation = activities._make_cipher_challenge("en")
            self.assertTrue(prompt)
            self.assertTrue(explanation)
            self.assertEqual(len(options), 5)
            self.assertEqual(len(set(options)), 5)
            self.assertIn(answer, options)

    def test_all_four_cipher_mechanics_generate_five_valid_challenges(self):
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
                self.assertEqual(len(options), 5)
                self.assertEqual(len(set(options)), 5)
                self.assertIn(answer, options)

    def test_cipher_copy_is_localized_for_every_supported_locale(self):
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


    def test_hard_and_impossible_cipher_challenges_have_twelve_distinct_candidates(self):
        modes = ("equation", "sequence", "binary", "caesar")
        original_choice = random.choice
        for tier in ("hard", "impossible"):
            for mode in modes:
                def choose(options, selected=mode):
                    if tuple(options) == modes:
                        return selected
                    return original_choice(options)
                with patch.object(activities.random, "choice", side_effect=choose):
                    prompt, answer, options, explanation = activities._make_cipher_challenge("en", tier)
                with self.subTest(tier=tier, mode=mode):
                    self.assertTrue(prompt)
                    self.assertTrue(explanation)
                    self.assertEqual(len(options), 12)
                    self.assertEqual(len(set(options)), 12)
                    self.assertIn(answer, options)
                    if tier == "impossible":
                        self.assertEqual(activities._difficulty_options(answer, options, tier), [])

    def test_impossible_cipher_uses_longer_binary_and_caesar_payloads(self):
        modes = ("equation", "sequence", "binary", "caesar")
        original_choice = random.choice
        def choose_binary(options):
            return "binary" if tuple(options) == modes else original_choice(options)
        with patch.object(activities.random, "choice", side_effect=choose_binary):
            prompt, answer, options, _ = activities._make_cipher_challenge("en", "impossible")
        import re
        binary_match = re.search(r"rune ([01]+)", prompt)
        self.assertIsNotNone(binary_match, prompt)
        self.assertGreaterEqual(len(binary_match.group(1)), 31)
        def choose_caesar(options):
            return "caesar" if tuple(options) == modes else original_choice(options)
        with patch.object(activities.random, "choice", side_effect=choose_caesar):
            prompt, answer, options, _ = activities._make_cipher_challenge("en", "impossible")
        encoded = prompt.rsplit(" ", 1)[-1]
        self.assertGreaterEqual(len(encoded), 10)


if __name__ == "__main__":
    unittest.main()
