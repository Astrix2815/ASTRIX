import unittest

from museum.community_signals import analyze_turn, respond_to_emotional_turn


class ConversationSignalTests(unittest.TestCase):
    def test_emotional_disclosure_is_answered_in_saved_language(self):
        cases = (
            ("Hôm nay mình buồn quá", "vi", "sadness", "không dễ dàng"),
            ("I'm feeling overwhelmed today", "en", "stress", "a lot on your plate"),
            ("今日はとても楽しみです", "ja", "excitement", "楽しみ"),
            ("最近我觉得很孤单", "zh-CN", "loneliness", "孤单"),
            ("요즘 너무 답답하고 스트레스야", "ko", "frustration", "답답"),
            ("आज मैं बहुत उदास महसूस कर रहा हूँ", "hi", "sadness", "आसान"),
            ("Estoy muy emocionado", "es", "excitement", "ilusión"),
            ("Je me sens seul", "fr", "loneliness", "solitude"),
            ("Ich bin heute gestresst", "de", "stress", "vieles"),
        )
        for text, language, expected, response_hint in cases:
            with self.subTest(text=text):
                self.assertEqual(analyze_turn(text).emotion, expected)
                response = respond_to_emotional_turn(text, language)
                self.assertIsNotNone(response)
                self.assertIn(response_hint.casefold(), response.casefold())

    def test_mixed_emotional_request_is_not_swallowed(self):
        self.assertIsNone(
            respond_to_emotional_turn(
                "I'm stressed, can you help me plan the next steps?", "en"
            )
        )
        self.assertIsNone(
            respond_to_emotional_turn("Mình đang buồn, giải thích giúp mình bài này nhé", "vi")
        )

    def test_mentions_of_emotion_without_disclosure_are_not_assumed(self):
        self.assertIsNone(respond_to_emotional_turn("That was a sad story", "en"))
        self.assertIsNone(respond_to_emotional_turn("This character looks frustrated", "en"))

    def test_turn_shape_and_style_are_bounded(self):
        signals = analyze_turn("bro, this is urgent lol — explain A and also compare B?")
        self.assertEqual(signals.tone, "casual")
        self.assertEqual(signals.urgency, "high")
        self.assertEqual(signals.humor, "playful")
        self.assertEqual(signals.request_shape, "multi_part")

    def test_empty_or_unknown_text_uses_neutral_defaults(self):
        self.assertEqual(analyze_turn("").emotion, "neutral")
        self.assertEqual(analyze_turn("Astra").urgency, "normal")


if __name__ == "__main__":
    unittest.main()
