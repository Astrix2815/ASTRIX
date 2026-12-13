"""Regression tests for short answers to conversational clarification prompts."""

import unittest
from collections import deque

from museum.community import LocalContextAssistant
from museum.community_intelligence import find_previous_context, understand_message


class CharacterDiscussionFollowUpTests(unittest.TestCase):
    def test_character_topic_is_recognized_without_a_named_character(self):
        parsed = understand_message("I want to talk about this character", "en")
        self.assertIn("character", parsed.intents)

    def test_design_is_a_distinct_character_discussion_aspect(self):
        parsed = understand_message(
            "Design", "en",
            previous_text="I want to talk about this character",
        )
        self.assertIn("design", parsed.intents)
        self.assertTrue(parsed.is_follow_up)

    def test_generic_character_reference_does_not_hide_named_character(self):
        history = deque([
            (100, "Can we talk about Firefly?"),
            (100, "I want to talk about this character"),
        ])
        previous = find_previous_context(history, "en")
        self.assertEqual(previous, "Can we talk about Firefly?")

    def test_design_reply_resolves_character_from_earlier_turn(self):
        history = deque([
            (100, "Can we talk about Firefly?"),
            (100, "I want to talk about this character"),
        ])
        reply = LocalContextAssistant._conversation_reply(
            "Design", "hsr", history, "en"
        )
        self.assertIn("Firefly", reply)
        self.assertIn("design", reply.casefold())
        self.assertNotIn("Which game and character", reply)

    def test_design_reply_advances_generic_character_thread(self):
        history = deque([(100, "I want to talk about this character")])
        reply = LocalContextAssistant._conversation_reply(
            "Design", None, history, "en"
        )
        self.assertIn("character", reply.casefold())
        self.assertIn("design", reply.casefold())
        self.assertNotIn("story, design, personality, or gameplay", reply)

    def test_vietnamese_character_reference_and_english_aspect(self):
        history = deque([(100, "Tôi muốn nói về nhân vật này")])
        reply = LocalContextAssistant._conversation_reply(
            "Design", None, history, "vi"
        )
        self.assertIn("thiết kế", reply.casefold())
        self.assertNotIn("Muốn bàn về cốt truyện, thiết kế, tính cách hay gameplay?", reply)

    def test_other_short_character_aspects_are_recognized(self):
        for word, intent in (
            ("Personality", "personality"),
            ("Story", "story"),
            ("Gameplay", "gameplay"),
        ):
            with self.subTest(word=word):
                parsed = understand_message(
                    word, "en",
                    previous_text="I want to talk about this character",
                )
                self.assertIn(intent, parsed.intents)


    def test_character_aspect_intents_cover_all_supported_languages(self):
        samples = (
            ("デザイン", "ja", "design"),
            ("设计", "zh-CN", "design"),
            ("디자인", "ko", "design"),
            ("डिजाइन", "hi", "design"),
            ("性格", "ja", "personality"),
            ("剧情", "zh-CN", "story"),
            ("플레이 스타일", "ko", "gameplay"),
        )
        for word, language, intent in samples:
            with self.subTest(word=word, language=language):
                parsed = understand_message(
                    word, language,
                    previous_text="I want to talk about this character",
                )
                self.assertIn(intent, parsed.intents)

    def test_hindi_short_design_reply_keeps_hindi_response(self):
        history = deque([(100, "I want to talk about this character")])
        reply = LocalContextAssistant._conversation_reply(
            "डिजाइन", None, history, "hi"
        )
        self.assertIn("डिज़ाइन", reply)
        self.assertNotIn("Sure", reply)


    def test_game_answer_fills_only_the_game_slot_from_last_assistant_prompt(self):
        history = deque([(100, "I want to talk about this character")])
        dialogue = [(
            "I want to talk about this character",
            "Let's talk characters! Which game and character do you mean?",
        )]
        reply = LocalContextAssistant._conversation_reply(
            "HSR", None, history, "en", dialogue
        )
        self.assertIn("Honkai: Star Rail", reply)
        self.assertIn("Which character", reply)
        self.assertNotIn("Which game", reply)

    def test_vietnamese_game_answer_does_not_repeat_completed_question(self):
        history = deque([(100, "Tôi muốn nói về nhân vật này")])
        dialogue = [(
            "Tôi muốn nói về nhân vật này",
            "Tám chuyện nhân vật thôi! Bạn đang nói đến game và nhân vật nào?",
        )]
        reply = LocalContextAssistant._conversation_reply(
            "HSR", None, history, "vi", dialogue
        )
        self.assertIn("Honkai: Star Rail", reply)
        self.assertIn("nhân vật nào", reply)
        self.assertNotIn("game nào", reply)


if __name__ == "__main__":
    unittest.main()
