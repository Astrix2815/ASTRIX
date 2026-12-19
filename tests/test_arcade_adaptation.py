import unittest

from museum.arcade_adaptation import adaptive_guidance_line, reasoning_profile_signature
from museum.arcade_session import build_session


class ArcadeAdaptiveDifficultyTests(unittest.TestCase):
    def test_retries_activate_support_for_the_next_encounter(self):
        session = build_session("cipher", "adept", "adaptive-support")
        first_answer = session.current.answer
        self.assertEqual(session.adaptive_mode, "steady")
        self.assertFalse(session.submit("not the answer")["correct"])
        self.assertFalse(session.submit("still not the answer")["correct"])
        self.assertEqual(session.submit(first_answer)["correct"], True)
        self.assertEqual(session.adaptive_mode, "support")
        self.assertEqual(session.current_index, 1)

    def test_clean_first_try_streak_activates_optional_stretch(self):
        session = build_session("cipher", "adept", "adaptive-stretch")
        self.assertTrue(session.submit(session.current.answer)["correct"])
        self.assertEqual(session.adaptive_mode, "steady")
        self.assertTrue(session.submit(session.current.answer)["correct"])
        self.assertEqual(session.adaptive_mode, "stretch")
        # Stretch is an optional verification lens, never a new answer contract.
        self.assertIn("stretch", session.adaptive_mode)
        self.assertEqual(session.summary()["wrong_answers"], 0)

    def test_adaptive_state_and_per_encounter_attempts_survive_checkpoint(self):
        session = build_session("fracture", "expert", "adaptive-checkpoint")
        session.submit("wrong")
        session.submit("wrong again")
        session.submit(session.current.answer)
        checkpoint = session.to_checkpoint()
        restored = session.from_checkpoint(checkpoint)
        self.assertEqual(restored.adaptive_mode, "support")
        self.assertEqual(restored.encounter_attempts[0], 3)
        self.assertEqual(restored.adaptive_first_try_streak, 0)

    def test_support_and_stretch_copy_is_localized_for_all_non_english_locales(self):
        locales = ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de")
        for locale in locales:
            support = adaptive_guidance_line(locale, "support", "Follow the verified links.")
            stretch = adaptive_guidance_line(locale, "stretch")
            self.assertTrue(support, locale)
            self.assertTrue(stretch, locale)
            self.assertIn("Follow the verified links.", support)
            self.assertNotEqual(stretch, adaptive_guidance_line("en", "stretch"))

    def test_advanced_seed_sweeps_avoid_adjacent_cognitive_template_repeats(self):
        for game in ("paradox", "fracture", "cipher", "raid"):
            for seed_index in range(24):
                seed = f"anti-pattern-{game}-{seed_index:03d}"
                session = build_session(game, "expert", seed)
                signatures = [reasoning_profile_signature(item) for item in session.encounters]
                self.assertGreaterEqual(len(set(signatures)), 2, (game, seed, signatures))
                self.assertTrue(
                    all(left != right for left, right in zip(signatures, signatures[1:])),
                    (game, seed, signatures),
                )
                replay = build_session(game, "expert", seed)
                self.assertEqual(
                    signatures,
                    [reasoning_profile_signature(item) for item in replay.encounters],
                )


if __name__ == "__main__":
    unittest.main()
