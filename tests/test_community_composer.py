"""Regression tests for deterministic, fact-preserving response composition."""
import unittest

from museum.community_composer import compose_response


class CommunityComposerTests(unittest.TestCase):
    def test_verified_answer_preserves_numbers_commands_and_proper_names(self):
        answer = "**Astral Geode** costs **1,800 Coins** and has a **45%** full-unlock chance. Use `a crack`."
        self.assertEqual(compose_response(answer, "en"), answer)

    def test_normalizes_control_characters_and_excessive_blank_lines(self):
        answer = "First\x00 line.\r\n\r\n\r\nSecond line."
        self.assertEqual(compose_response(answer), "First line.\n\nSecond line.")

    def test_unsupported_status_uses_localized_clarification(self):
        for language in ("en", "vi", "ja", "zh-CN", "ko", "hi"):
            with self.subTest(language=language):
                result = compose_response("untrusted guess", language, status="unsupported")
                self.assertTrue(result)
                self.assertNotIn("untrusted guess", result)

    def test_response_is_bounded_without_exceeding_discord_limit(self):
        answer = "Verified fact. " * 300
        result = compose_response(answer, "en", max_chars=1800)
        self.assertLessEqual(len(result), 1800)
        self.assertTrue(result.endswith("…"))
        self.assertTrue(result.startswith("Verified fact."))

    def test_empty_and_unknown_status_fail_closed(self):
        self.assertIn("verified answer", compose_response(None, "en").lower())
        self.assertIn("verified answer", compose_response("guess", "en", status="unknown").lower())

    def test_unknown_language_uses_safe_english_fallback(self):
        result = compose_response(None, "xx", status="unsupported")
        self.assertIn("verified answer", result.lower())


if __name__ == "__main__":
    unittest.main()
