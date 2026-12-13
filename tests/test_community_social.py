"""Regression tests for ASTRIX's expanded everyday conversation layer."""
import unittest

from museum.community_social import respond_to_social_turn
from museum.community import LocalContextAssistant


class CommunitySocialTests(unittest.TestCase):
    def test_everyday_intents_have_natural_native_replies_in_all_locales(self):
        cases = {
            "vi": ("ê", "bạn đang làm gì", "ngủ ngon", "chán quá", "chúc mừng"),
            "en": ("yo", "wyd", "good night", "i'm bored", "congrats"),
            "ja": ("やあ", "何してる", "おやすみ", "暇だ", "おめでとう"),
            "zh-CN": ("嗨", "在做什么", "晚安", "好无聊", "恭喜"),
            "ko": ("안녕", "뭐 해", "잘 자", "심심해", "축하해"),
            "hi": ("नमस्ते", "क्या कर रहे हो", "शुभ रात्रि", "बोर", "बधाई"),
            "es": ("hola", "qué haces", "buenas noches", "aburrido", "felicidades"),
            "fr": ("salut", "tu fais quoi", "bonne nuit", "je m'ennuie", "félicitations"),
            "de": ("hallo", "was machst du", "gute nacht", "mir ist langweilig", "glückwunsch"),
        }
        for locale, messages in cases.items():
            for message in messages:
                with self.subTest(locale=locale, message=message):
                    self.assertTrue(respond_to_social_turn(message, locale))

    def test_social_responses_are_stable_and_do_not_need_provider(self):
        message = "hey"
        self.assertEqual(
            respond_to_social_turn(message, "en"),
            respond_to_social_turn(message, "en"),
        )

    def test_substantive_questions_are_not_consumed_by_social_router(self):
        for message in (
            "thanks, but what is Firefly's story?",
            "hey, can you explain the pity system?",
            "good night, one last question about Geodes",
            "congrats, how does the feature work?",
        ):
            with self.subTest(message=message):
                self.assertIsNone(respond_to_social_turn(message, "en"))

    def test_acknowledgements_need_context(self):
        self.assertIsNone(respond_to_social_turn("ok", "en"))
        self.assertIsNotNone(respond_to_social_turn("ok", "en", "Which option?"))

    def test_router_uses_social_layer_before_generic_daily_fallback(self):
        reply = LocalContextAssistant._conversation_reply(
            "yo", None, __import__("collections").deque(), "en", []
        )
        self.assertTrue(reply)
        self.assertNotIn("verified answer", reply.lower())


if __name__ == "__main__":
    unittest.main()
