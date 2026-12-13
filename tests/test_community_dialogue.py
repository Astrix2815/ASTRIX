"""Tests for the offline daily-conversation intent pack."""

import unittest
from unittest.mock import patch

from museum.community_dialogue import respond_to_daily_turn, is_correction, is_topic_switch, strip_correction_prefix
from museum.community import LocalContextAssistant
from museum.community_nlu import detect_language, normalize_message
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


    def test_vietnamese_gen_z_spelling_aliases(self):
        self.assertIsNotNone(respond_to_daily_turn("khum ổn lắm", "vi"))
        self.assertIsNotNone(respond_to_daily_turn("ko ổn lắm", "vi"))

    def test_multilingual_reaction_turns(self):
        self.assertIn("following", respond_to_daily_turn("lmao", "en").lower())
        self.assertIn("草", respond_to_daily_turn("草", "ja"))
        self.assertIn("ㅋㅋㅋ", respond_to_daily_turn("ㅋㅋㅋㅋ", "ko"))
        self.assertIn("jajaja", respond_to_daily_turn("jajaja", "es"))
        self.assertIn("mdr", respond_to_daily_turn("mdr", "fr"))
        self.assertIn("haha", respond_to_daily_turn("lmao", "de").lower())


    def test_french_and_spanish_reassurance_aliases(self):
        self.assertIn("tranqui", respond_to_daily_turn("ntp", "es").lower())
        self.assertIn("t'inquiète", respond_to_daily_turn("tkt", "fr").lower())

    def test_new_locales_do_not_crash_legacy_dialogue_intents(self):
        for language in ("es", "fr", "de"):
            self.assertIsNotNone(respond_to_daily_turn(
                "elaborate", language, previous_assistant="Previous answer."
            ))
            self.assertIsNotNone(respond_to_daily_turn("how are you", language))
            self.assertIsNotNone(respond_to_daily_turn("thanks", language))
            self.assertIsNotNone(respond_to_daily_turn("sorry", language))
            self.assertIsNotNone(respond_to_daily_turn("ok", language, previous_assistant="Previous answer."))

    def test_new_locales_answer_legacy_daily_intents_in_their_own_language(self):
        cases = {
            "es": {
                "elaborate": ("más detalles", "punto concreto"),
                "example": ("ejemplo", "ejemplo"),
                "opinion": ("qué opinas", "No tengo sentimientos"),
                "mood": ("estoy triste", "cuesta arriba"),
                "sorry": ("lo siento", "No pasa nada"),
                "greeting": ("cómo estás", "Estoy aquí"),
                "ack": ("vale", "Vale"),
            },
            "fr": {
                "elaborate": ("plus de détails", "point précis"),
                "example": ("exemple", "exemple"),
                "opinion": ("tu en penses quoi", "Je n'ai pas"),
                "mood": ("je suis triste", "difficile"),
                "sorry": ("désolé", "Aucun souci"),
                "greeting": ("comment ça va", "Je suis là"),
                "ack": ("d'accord", "D'accord"),
            },
            "de": {
                "elaborate": ("mehr details", "konkreten Punkt"),
                "example": ("beispiel", "Beispiel"),
                "opinion": ("was meinst du", "Ich habe keine"),
                "mood": ("ich bin müde", "gerade einiges"),
                "sorry": ("entschuldigung", "Alles gut"),
                "greeting": ("wie geht's", "Ich bin hier"),
                "ack": ("klar", "Alles klar"),
            },
        }
        for language, intents in cases.items():
            for intent, (message, expected) in intents.items():
                with self.subTest(language=language, intent=intent):
                    prior = "Previous answer." if intent in {"elaborate", "example", "ack"} else ""
                    reply = respond_to_daily_turn(
                        message, language, previous_assistant=prior
                    )
                    self.assertIsNotNone(reply)
                    self.assertIn(expected.casefold(), reply.casefold())

    def test_character_aspect_aliases_across_new_locales(self):
        cases = (
            ("diseño", "es", "Háblame de este personaje"),
            ("personnalité", "fr", "Parle-moi de ce personnage"),
            ("hintergrundgeschichte", "de", "Erzähl mir von diesem Charakter"),
            ("डिज़ाइन", "hi", "इस किरदार के बारे में बताओ"),
        )
        for aspect, language, previous in cases:
            with self.subTest(language=language, aspect=aspect):
                self.assertIsNotNone(respond_to_daily_turn(
                    aspect, language, previous_user=previous
                ))

    def test_multiple_short_followups_keep_original_character_context(self):
        history = deque([
            ("Tell me about this character Firefly", "Sure, what aspect interests you?"),
            ("design", "Her visual design uses strong color contrasts."),
        ])
        reply = LocalContextAssistant._conversation_reply(
            "lore", None, deque(), "en", history
        )
        self.assertIn("Firefly", reply)
        self.assertIn("story", reply.lower())
        self.assertNotIn("Which character are you talking about?", reply)
        self.assertNotIn("Got it—you mean the character's", reply)

    def test_character_profile_uses_curated_catalog(self):
        from museum.community_knowledge import answer_game_question
        reply = answer_game_question("Tell me about Firefly", "en")
        self.assertIn("Firefly", reply)
        self.assertIn("SAM", reply)

    def test_character_story_answer_marks_its_scope(self):
        from museum.community_knowledge import answer_game_question
        reply = answer_game_question("Firefly lore", "en")
        self.assertIn("Firefly", reply)
        self.assertIn("not a complete lore timeline", reply)

    def test_character_design_answer_does_not_invent_visual_details(self):
        from museum.community_knowledge import answer_game_question
        reply = answer_game_question("Firefly design", "en")
        self.assertIn("Firefly", reply)
        self.assertIn("not a verified breakdown", reply)

    def test_social_reply_uses_saved_player_language_not_detected_turn_language(self):
        cases = (
            ("merci", "fr", "Avec plaisir"),
            ("gracias", "es", "¡De nada!"),
            ("danke", "de", "Gern geschehen"),
        )
        for message, language, expected in cases:
            with self.subTest(message=message):
                self.assertEqual(detect_language(message, "en"), language)
                reply = LocalContextAssistant._conversation_reply(
                    message, None, deque(), language, []
                )
                self.assertIn(expected, reply)

    def test_multilingual_social_aliases_and_mixed_questions(self):
        from museum.community_knowledge import social_reply
        self.assertIn("Salut", social_reply("bonjour", "fr", []))
        self.assertIn("¡Hola!", social_reply("hola", "es", []))
        self.assertIn("Hallo!", social_reply("hallo", "de", []))
        # A courtesy word must not consume a real character question.
        reply = LocalContextAssistant._conversation_reply(
            "merci, tell me about Firefly", None, deque(), "en", []
        )
        self.assertIn("Firefly", reply)

    def test_character_voice_followup_routes_to_grounded_catalog_scope(self):
        dialogue = [
            ("Tell me about this character Firefly", "What aspect interests you?"),
        ]
        reply = LocalContextAssistant._conversation_reply(
            "voice", None, deque(), "en", dialogue
        )
        self.assertIn("Firefly", reply)
        self.assertIn("Voice and voice acting", reply)
        self.assertIn("does not contain verified voice-actor credits", reply)

    def test_character_profile_localizes_vietnamese_and_french(self):
        from museum.community_knowledge import answer_game_question
        vi = answer_game_question("Nói về Firefly", "vi")
        fr = answer_game_question("Parle-moi de Firefly", "fr")
        ja = answer_game_question("Firefly", "ja")
        self.assertIn("Firefly", vi)
        self.assertIn("Firefly", fr)
        self.assertIn("Profil du personnage", fr)
        self.assertIn("原文プロフィール", ja)

    def test_gameplay_query_does_not_fabricate_source_game_kit(self):
        from museum.community_knowledge import answer_game_question
        reply = answer_game_question("Mortenax Blade gameplay", "en")
        self.assertIn("won't invent", reply)
        self.assertIn("ASTRIX-specific passive", reply)

    def test_aspect_followup_routes_to_repository_character_knowledge(self):
        dialogue = [
            ("Tell me about this character Firefly", "What aspect interests you?"),
        ]
        reply = LocalContextAssistant._conversation_reply(
            "lore", None, deque(), "en", dialogue
        )
        self.assertIn("Firefly", reply)
        self.assertIn("short curated introduction", reply)
        self.assertNotIn("Which detail stands out to you?", reply)

    def test_router_routes_design_followup_to_character_intent(self):
        dialogue = [
            ("Tell me about this character Firefly", "Sure, what aspect interests you?"),
        ]
        reply = LocalContextAssistant._conversation_reply(
            "design", None, deque(), "en", dialogue
        )
        self.assertIn("Firefly", reply)
        self.assertIn("design", reply.lower())
        self.assertNotIn("Got it—you mean the character's", reply)

    def test_router_routes_corrected_aspect_to_original_character(self):
        dialogue = [
            ("Tell me about this character Firefly", "Sure, what aspect interests you?"),
        ]
        reply = LocalContextAssistant._conversation_reply(
            "No, I mean design", None, deque(), "en", dialogue
        )
        self.assertIn("Firefly", reply)
        self.assertIn("design", reply.lower())
        self.assertNotIn("Kafka", reply)

    def test_router_routes_new_locale_aspects_to_the_same_character(self):
        cases = (
            ("diseño", "es", "Háblame de este personaje Firefly"),
            ("personnalité", "fr", "Parle-moi de ce personnage Firefly"),
            ("hintergrundgeschichte", "de", "Erzähl mir von diesem Charakter Firefly"),
        )
        for aspect, language, previous in cases:
            with self.subTest(language=language, aspect=aspect):
                reply = LocalContextAssistant._conversation_reply(
                    aspect, None, deque(), language,
                    [(previous, "Which aspect interests you?")],
                )
                self.assertIn("Firefly", reply)
                self.assertNotIn("What character", reply)

    def test_explicit_correction_resolves_the_intended_aspect(self):
        reply = respond_to_daily_turn(
            "No, I mean design", "en",
            previous_user="Tell me about this character Firefly",
        )
        self.assertIn("design", reply.lower())
        self.assertTrue(is_correction("No, I mean design"))
        self.assertEqual(strip_correction_prefix("Actually, tell me about Kafka"), "tell me about Kafka")

    def test_router_does_not_carry_old_topic_after_switch_or_correction(self):
        with patch("museum.community_intelligence.find_previous_context") as lookup:
            LocalContextAssistant._conversation_reply(
                "Anyway, what about Kafka?", None, deque(), "en",
                [("Tell me about Firefly", "Which aspect?")],
            )
            lookup.assert_not_called()
        with patch("museum.community_intelligence.find_previous_context") as lookup:
            LocalContextAssistant._conversation_reply(
                "Actually, tell me about Kafka", None, deque(), "en",
                [("Tell me about Firefly", "Which aspect?")],
            )
            lookup.assert_not_called()

    def test_explicit_topic_switch_is_detected(self):
        for message in ("Anyway, what about Kafka?", "Đổi chủ đề nhé", "Cambiando de tema"):
            with self.subTest(message=message):
                self.assertTrue(is_topic_switch(message))

    def test_sarcasm_is_not_misread_as_agreement(self):
        reply = respond_to_daily_turn("yeah right", "en")
        self.assertIn("sarcastic", reply.lower())
        self.assertIn("mỉa mai", respond_to_daily_turn("yeah right", "vi"))

    def test_mixed_language_gen_z_reactions(self):
        self.assertIn("compliment", respond_to_daily_turn("this is peak fr", "en").lower())
        self.assertIn("khen", respond_to_daily_turn("cái này peak fr", "vi").lower())
        self.assertIn("caught you off guard", respond_to_daily_turn("bro wtf", "en").lower())

    def test_thirty_turn_character_thread_keeps_subject(self):
        turns = [("Tell me about this character Firefly", "Sure, what aspect?")]
        aspects = ("design", "lore", "personality", "gameplay", "voice")
        for index in range(1, 30):
            aspect = aspects[index % len(aspects)]
            turns.append((aspect, "Let's discuss that aspect."))
        reply = LocalContextAssistant._conversation_reply(
            "lore", None, deque(), "en", deque(turns)
        )
        self.assertIn("Firefly", reply)
        self.assertIn("story", reply.lower())

    def test_long_thread_keeps_subject_after_social_filler_and_correction(self):
        turns = [("Tell me about this character Firefly", "Sure, what aspect?")]
        for index in range(1, 27):
            turns.append((("No, I mean " if index == 24 else "") +
                          ("design" if index % 2 else "lore"), "Let's discuss that aspect."))
        turns.append(("lmao", "Haha, yeah."))
        reply = LocalContextAssistant._conversation_reply(
            "personality", None, deque(), "en", deque(turns)
        )
        self.assertIn("Firefly", reply)
        self.assertIn("personality", reply.lower())

    def test_contextual_character_aspect_follow_up(self):
        reply = respond_to_daily_turn(
            "design", "vi", previous_user="Nói về nhân vật Firefly đi"
        )
        self.assertIn("thiết kế", reply)
        self.assertNotIn("Bạn muốn nói về gì", reply)

    def test_contextual_lore_follow_up_localizes(self):
        reply = respond_to_daily_turn(
            "lore", "ko", previous_user="Tell me about this character"
        )
        self.assertIn("서사", reply)

    def test_english_slang_normalization_does_not_break_response(self):
        self.assertEqual(
            respond_to_daily_turn("idk", "en"),
            respond_to_daily_turn("no idea", "en"),
        )

    def test_turn_language_detection_for_supported_chat_languages(self):
        self.assertEqual(detect_language("Háblame de este personaje", "en"), "es")
        self.assertEqual(detect_language("Parle-moi de ce personnage", "en"), "fr")
        self.assertEqual(detect_language("personnalité", "en"), "fr")
        self.assertEqual(detect_language("Erzähl mir von diesem Charakter", "en"), "de")
        self.assertEqual(detect_language("Persönlichkeit", "en"), "de")
        self.assertEqual(detect_language("design", "vi"), "vi")

    def test_short_surprise_reactions_are_not_topic_searches(self):
        self.assertIn("caught you off guard", respond_to_daily_turn("bro wtf", "en").lower())
        self.assertIn("caught you off guard", respond_to_daily_turn("bruh", "en").lower())

    def test_multilingual_slang_normalization(self):
        self.assertIn("for real", normalize_message("ngl this is peak fr", "en"))
        self.assertIn("mort de rire", normalize_message("mdr", "fr"))
        self.assertIn("no te preocupes", normalize_message("ntp", "es"))
        self.assertIn("kein plan", normalize_message("kp", "de"))

    def test_router_keeps_the_selected_language_for_daily_turns(self):
        reply = LocalContextAssistant._conversation_reply(
            "gracias", None, deque(), "en", []
        )
        self.assertIn("You're welcome", reply)

    def test_thanks_replies_match_saved_player_language(self):
        self.assertIn("¡De nada!", LocalContextAssistant._conversation_reply(
            "gracias", None, deque(), "es", []
        ))
        self.assertIn("Avec plaisir", LocalContextAssistant._conversation_reply(
            "merci", None, deque(), "fr", []
        ))
        self.assertIn("Gern geschehen", LocalContextAssistant._conversation_reply(
            "danke", None, deque(), "de", []
        ))

    def test_daily_resolver_is_integrated_in_conversation_router(self):
        history = deque()
        dialogue = [("Bạn nghĩ sao?", "Mình có thể phân tích.") ]
        reply = LocalContextAssistant._conversation_reply(
            "Bạn nghĩ sao?", None, history, "vi", dialogue
        )
        self.assertIn("không có sở thích", reply)


    def test_natural_aspect_followup_resolves_previous_character(self):
        dialogue = [
            ("Tell me about this character Firefly", "Which aspect interests you?"),
        ]
        reply = LocalContextAssistant._conversation_reply(
            "what about her design?", None, deque(), "en", dialogue
        )
        self.assertIn("Firefly", reply)
        self.assertIn("Design", reply)
        self.assertNotIn("Which game and character", reply)

    def test_aspect_question_after_conjunction_keeps_character_context(self):
        dialogue = [
            ("Tell me about this character Firefly", "Which aspect interests you?"),
        ]
        reply = LocalContextAssistant._conversation_reply(
            "I like her design, but what about her story?",
            None, deque(), "en", dialogue
        )
        self.assertIn("Firefly", reply)
        self.assertIn("Story", reply)
        self.assertNotIn("Which game and character", reply)

    def test_natural_aspect_followups_work_in_spanish_french_and_german(self):
        cases = (
            ("y su diseño", "es", "Háblame de este personaje Firefly", "Firefly", "Diseño"),
            ("et son histoire", "fr", "Parle-moi de ce personnage Firefly", "Firefly", "histoire"),
            ("und ihre Stimme", "de", "Erzähl mir von diesem Charakter Firefly", "Firefly", "Stimme"),
        )
        for message, language, previous, character, expected in cases:
            with self.subTest(language=language, message=message):
                reply = LocalContextAssistant._conversation_reply(
                    message, None, deque(), language,
                    [(previous, "Which aspect interests you?")],
                )
                self.assertIn(character, reply)
                self.assertIn(expected.casefold(), reply.casefold())

    def test_voice_actor_wording_is_recognized_as_character_aspect(self):
        from museum.community_intelligence import understand_message
        parsed = understand_message("Who is her voice actor?", "en")
        self.assertIn("voice", parsed.intents)

    def test_character_typo_recovery_is_conservative_and_grounded(self):
        from museum.community_intelligence import understand_message
        parsed = understand_message("Tell me about Fireflly", "en", channel_game="hsr")
        self.assertEqual(parsed.character, "Firefly")
        unrelated = understand_message("Tell me about fireworks", "en", channel_game="hsr")
        self.assertIsNone(unrelated.character)

    def test_compound_character_question_uses_last_requested_aspect(self):
        from museum.community_knowledge import answer_game_question
        reply = answer_game_question(
            "I like Firefly's design, but tell me about her story", "en"
        )
        self.assertIn("Story overview", reply)
        self.assertIn("not a complete lore timeline", reply)

    def test_ambiguous_previous_character_reference_requests_clarification(self):
        from museum.community_intelligence import understand_message
        previous = "Tell me about Lucy"
        for message in ("and her?", "what about that?"):
            with self.subTest(message=message):
                parsed = understand_message(message, "en", previous_text=previous)
                self.assertTrue(parsed.is_follow_up)
                self.assertTrue(parsed.ambiguous_entity)
                self.assertTrue(parsed.requires_clarification)
                self.assertIsNone(parsed.character)

    def test_explicit_new_character_overrides_previous_character_context(self):
        from museum.community_intelligence import understand_message
        parsed = understand_message(
            "Anyway, what about Kafka?", "en",
            previous_text="Tell me about Firefly",
        )
        self.assertEqual(parsed.character, "Kafka")
        self.assertNotEqual(parsed.character, "Firefly")

    def test_ambiguous_reference_prompt_does_not_claim_wrong_game_ambiguity(self):
        reply = LocalContextAssistant._conversation_reply(
            "what about her design?", None, deque(), "en",
            [("Tell me about Lucy", "Which one?")],
        )
        self.assertIn("more than one possible character", reply)
        self.assertIn("which character and game", reply.lower())
        self.assertNotIn("name in more than one game", reply)

if __name__ == "__main__":
    unittest.main()
