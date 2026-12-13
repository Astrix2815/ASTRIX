"""Tests for the offline daily-conversation intent pack."""

import unittest

from museum.community_dialogue import respond_to_daily_turn
from museum.community import LocalContextAssistant
from collections import deque


class DailyConversationTests(unittest.TestCase):
    def test_shorter_returns_previous_answer_first_sentence(self):
        reply = respond_to_daily_turn(
            "ngắn gọn", "vi",
            previous_assistant="ASTRIX has a collection system. It also has quests.",
        )
        self.assertEqual(reply, "ASTRIX has a collection system.")

    def test_elaboration_follow_up_does_not_repeat_generic_question(self):
        reply = respond_to_daily_turn(
            "giải thích thêm", "vi",
            previous_assistant="ASTRIX has two collection systems.",
        )
        self.assertIn("ý nào", reply)
        self.assertNotIn("Bạn muốn nói về gì?", reply)

    def test_example_follow_up_uses_previous_turn(self):
        reply = respond_to_daily_turn(
            "ví dụ", "vi", previous_assistant="The feature has two modes."
        )
        self.assertIn("ví dụ", reply.casefold())
        self.assertIsNotNone(reply)

    def test_opinion_request_is_honest_about_no_personal_feelings(self):
        reply = respond_to_daily_turn("bạn nghĩ sao", "vi")
        self.assertIn("không có", reply)
        self.assertIn("phân tích", reply)

    def test_supportive_reply_for_low_mood(self):
        reply = respond_to_daily_turn("hôm nay mình thấy chán quá", "vi")
        self.assertIn("kể thêm", reply)

    def test_thanks_is_localized(self):
        reply = respond_to_daily_turn("cảm ơn nhé", "vi")
        self.assertIn("Không có gì", reply)

    def test_abbreviation_normalization(self):
        reply = respond_to_daily_turn("ko ổn lắm", "vi")
        self.assertIsNotNone(reply)
        self.assertIn("không", reply.casefold())

    def test_english_opinion(self):
        reply = respond_to_daily_turn("what do you think?", "en")
        self.assertIn("reasoned assessment", reply)

    def test_japanese_and_chinese_social_turns(self):
        self.assertIsNotNone(respond_to_daily_turn("ありがとう", "ja"))
        self.assertIsNotNone(respond_to_daily_turn("谢谢", "zh-CN"))

    def test_short_acknowledgement_needs_context(self):
        self.assertIsNone(respond_to_daily_turn("ok", "vi"))
        self.assertIsNotNone(respond_to_daily_turn(
            "ok", "vi", previous_assistant="Which topic?"
        ))

    def test_daily_resolver_is_integrated_in_conversation_router(self):
        history = deque()
        dialogue = [("Bạn nghĩ sao?", "Mình có thể phân tích.") ]
        reply = LocalContextAssistant._conversation_reply(
            "Bạn nghĩ sao?", None, history, "vi", dialogue
        )
        self.assertIn("không có sở thích", reply)


if __name__ == "__main__":
    unittest.main()
