import unittest

from museum.community_context import ContextFrame, build_context_frame
from museum.community_intelligence import understand_message
from museum.community_memory import ConversationMemory


class ContextFrameTests(unittest.TestCase):
    def test_short_aspect_followup_keeps_character_and_game(self):
        frame = ContextFrame()
        frame.update("I want to talk about Firefly", language="en", now=1)
        frame.update("design?", language="en", now=2)
        self.assertEqual(frame.character, "Firefly")
        self.assertEqual(frame.aspect, "design")
        self.assertEqual(frame.topic, "design")

        frame.update("what about gameplay?", language="en", now=3)
        self.assertEqual(frame.character, "Firefly")
        self.assertEqual(frame.aspect, "gameplay")

    def test_explicit_topic_switch_does_not_leak_previous_character(self):
        frame = ContextFrame()
        frame.update("Tell me about Firefly", language="en", now=1)
        frame.update("new topic: Kafka", language="en", now=2)
        self.assertEqual(frame.character, "Kafka")
        self.assertGreaterEqual(frame.topic_epoch, 1)
        self.assertEqual(frame.last_user_text, "new topic: Kafka")

    def test_correction_replaces_previous_entity(self):
        frame = ContextFrame()
        frame.update("Tell me about Firefly", language="en", now=1)
        frame.update("actually, I mean Kafka", language="en", now=2)
        self.assertEqual(frame.character, "Kafka")

    def test_context_frame_resolves_game_answer_to_pending_character_clarification(self):
        ambiguous_text = "Can you give me a build for Lucy?"
        ambiguous = understand_message(ambiguous_text, "en")
        selected_game = ambiguous.candidate_games[0]
        frame = ContextFrame()
        frame.update(
            ambiguous_text,
            language="en",
            assistant_text="I found more than one possible character match. Which character and game did you mean?",
            now=1,
        )
        self.assertTrue(frame.pending_clarification)
        self.assertIsNone(frame.character)

        frame.update(selected_game.upper(), language="en", now=2)
        self.assertEqual(frame.character, "Lucy")
        self.assertEqual(frame.game, selected_game)
        self.assertEqual(frame.turn_kind, "answer_to_clarification")
        self.assertFalse(frame.pending_clarification)

    def test_turn_state_machine_distinguishes_followup_and_topic_switch(self):
        frame = ContextFrame()
        frame.update("Tell me about Firefly", language="en", now=1)
        frame.update("design?", language="en", now=2)
        self.assertEqual(frame.turn_kind, "follow_up")
        frame.update("new topic: show my currency balance", language="en", now=3)
        self.assertEqual(frame.turn_kind, "new_topic")

    def test_correction_is_classified_separately(self):
        frame = ContextFrame()
        frame.update("Tell me about Firefly", language="en", now=1)
        frame.update("actually, I mean Kafka", language="en", now=2)
        self.assertEqual(frame.turn_kind, "correction")

    def test_clarification_questions_are_recognized_in_all_nine_languages(self):
        from museum.community_context import is_clarification_question
        samples = (
            "Which character do you mean?",
            "Bạn muốn hỏi nhân vật nào?",
            "どちらのキャラクターですか？",
            "你指的是哪一个角色？",
            "어느 캐릭터를 말하나요?",
            "कौन सा पात्र?",
            "¿Cuál de los personajes?",
            "Quel personnage veux-tu dire ?",
            "Welche Figur meinst du?",
        )
        for question in samples:
            with self.subTest(question=question):
                self.assertTrue(is_clarification_question(question))

    def test_open_ended_question_does_not_create_a_pending_clarification(self):
        from museum.community_context import is_clarification_question
        self.assertFalse(is_clarification_question("Want to hear more about Firefly?"))
        self.assertFalse(is_clarification_question("Would you like another example?"))

    def test_context_prompt_is_bounded_and_contains_only_structured_fields(self):
        frame = ContextFrame(
            game="hsr",
            character="Firefly",
            topic="design",
            aspect="design",
        )
        rendered = frame.to_prompt_context()
        self.assertIn("active_character=Firefly", rendered)
        self.assertIn("game=hsr", rendered)
        self.assertIn("turn_kind=new_topic", rendered)
        self.assertNotIn("player_id", rendered)
        self.assertLessEqual(len(rendered), 1200)

    def test_prompt_context_carries_bounded_last_turns(self):
        frame = ContextFrame(
            last_user_text="what about gameplay?",
            last_assistant_text="We were discussing Firefly's design.",
            turn_count=4,
        )
        rendered = frame.to_prompt_context()
        self.assertIn("last_user_turn=what about gameplay?", rendered)
        self.assertIn("last_assistant_turn=We were discussing Firefly's design.", rendered)
        self.assertIn("turn_count=4", rendered)
        self.assertLessEqual(len(rendered), 1200)

    def test_builder_reconstructs_recent_private_dialogue(self):
        frame = build_context_frame(
            [("Tell me about Firefly", "Sure, what would you like to know?")],
            "design",
            language="en",
            now=5,
        )
        self.assertEqual(frame.character, "Firefly")
        self.assertEqual(frame.aspect, "design")

    def test_topic_switch_clears_stale_pending_clarification(self):
        frame = ContextFrame(character="Firefly", pending_clarification=True)
        frame.update("change topic: how do I earn Coins?", language="en", now=10)
        self.assertFalse(frame.pending_clarification)
        self.assertIsNone(frame.character)

    def test_context_frame_tracks_current_turn_signals_without_losing_topic(self):
        frame = ContextFrame(character="Firefly", game="hsr")
        frame.update(
            "I'm frustrated, please explain the design and also the story ASAP",
            language="en",
            now=11,
        )
        self.assertEqual(frame.emotion_hint, "frustration")
        self.assertEqual(frame.tone_hint, "formal")
        self.assertEqual(frame.urgency_hint, "high")
        self.assertEqual(frame.request_shape, "multi_part")
        rendered = frame.to_prompt_context()
        self.assertIn("emotion:frustration", rendered)
        self.assertIn("request:multi_part", rendered)
        self.assertLessEqual(len(rendered), 1200)

    def test_multi_slot_clarification_tracks_partial_answers(self):
        frame = ContextFrame()
        frame.update(
            "Can you give me a build for Lucy?",
            language="en",
            assistant_text="I found multiple matches. Which character and game did you mean?",
            now=1,
        )
        self.assertEqual(frame.pending_slots, ["game", "character"])
        self.assertTrue(frame.pending_clarification)

        frame.update(
            "ZZZ",
            language="en",
            channel_game=None,
            assistant_text="Which character would you like to discuss?",
            now=2,
        )
        self.assertEqual(frame.pending_slots, ["character"])
        self.assertTrue(frame.pending_clarification)

        frame.update("Lucy", language="en", channel_game="zzz", now=3)
        self.assertEqual(frame.turn_kind, "answer_to_clarification")
        self.assertEqual(frame.character, "Lucy")
        self.assertEqual(frame.pending_slots, [])
        self.assertFalse(frame.pending_clarification)

    def test_topic_switch_suspends_and_explicit_return_restores_subject(self):
        frame = ContextFrame()
        frame.update("Tell me about Firefly", language="en", now=1)
        self.assertEqual(frame.character, "Firefly")

        frame.update("new topic: show my currency balance", language="en", now=2)
        self.assertIsNone(frame.character)
        self.assertEqual(frame.topic, "currency")
        self.assertEqual(len(frame.suspended_topics), 1)

        frame.update("back to Firefly", language="en", channel_game="hsr", now=3)
        self.assertEqual(frame.turn_kind, "resumed_topic")
        self.assertEqual(frame.character, "Firefly")
        self.assertEqual(frame.game, "hsr")
        self.assertEqual(frame.suspended_topics, [])

    def test_unrelated_question_does_not_consume_pending_slot(self):
        frame = ContextFrame()
        frame.update(
            "Can you give me a build for Lucy?",
            language="en",
            assistant_text="Which character and game did you mean?",
            now=1,
        )
        frame.update("I like the soundtrack", language="en", now=2)
        self.assertTrue(frame.pending_clarification)
        self.assertIn("game", frame.pending_slots)
        self.assertIn("character", frame.pending_slots)

    def test_assistant_clarification_state_is_updated_after_reply(self):
        frame = ContextFrame()
        frame.update("Tell me about Firefly", language="en", now=1)
        frame.record_assistant_turn("Which aspect would you like to know about?")
        self.assertEqual(frame.pending_slots, ["aspect"])
        frame.record_assistant_turn("Firefly has a distinctive design.")
        self.assertEqual(frame.pending_slots, [])
        self.assertFalse(frame.pending_clarification)


class ContextFrameMemoryTests(unittest.TestCase):
    def test_context_frame_is_scoped_and_cleared_with_session(self):
        memory = ConversationMemory()
        key_a = (1, 10, 100)
        key_b = (1, 10, 200)
        memory.prepare(key_a, 1)
        memory.prepare(key_b, 1)
        frame = ContextFrame(character="Firefly")
        memory.set_context_frame(key_a, frame)
        self.assertIs(memory.context_frame_for(key_a), frame)
        self.assertIsNone(memory.context_frame_for(key_b))
        memory.clear(key_a)
        self.assertIsNone(memory.context_frame_for(key_a))
        self.assertIsNone(memory.context_frame_for(key_b))


if __name__ == "__main__":
    unittest.main()
