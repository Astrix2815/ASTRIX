"""Regression tests for repository-grounded game answers and social dialogue."""
import unittest
from museum.config import GEODE_STONES

from museum.community_knowledge import answer_game_question, retrieve_game_knowledge, social_reply
from museum.community_nlu import normalize_message


class CommunityKnowledgeTests(unittest.TestCase):
    def test_geode_cost_and_probability_are_read_from_config(self):
        answer = answer_game_question("How much does the Astral Geode cost and what is the chance?", "en")
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
        self.assertIn("60%", answer)
        self.assertIn("+2 fragments", answer)

    def test_all_geodes_are_listed(self):
        answer = answer_game_question("What types of Geodes are there?", "en")
        self.assertIn("Rough Geode Stone", answer)
        self.assertIn("Astral Geode Stone", answer)
        self.assertIn("Primordial Relic Core", answer)

    def test_pull_answer_contains_currency_costs_and_pity(self):
        answer = answer_game_question("How much are pulls and what is pity?", "en")
        self.assertIn("4,500", answer)
        self.assertIn("54", answer)
        self.assertIn("Mythic", answer)
        self.assertIn("80", answer)

    def test_character_passive_comes_from_astrix_database(self):
        answer = answer_game_question("What does Firefly do in ASTRIX?", "en")
        self.assertIn("Complete Combustion", answer)
        self.assertIn("25% Coin income", answer)
        self.assertIn("not the original game", answer)

    def test_build_lookup_returns_multiple_curated_sources(self):
        answer = answer_game_question("Can you give me a build for Kafka?", "en")
        self.assertIn("Kafka", answer)
        self.assertIn("Prydwen", answer)

    def test_roster_lookup_uses_selected_game(self):
        answer = answer_game_question("How many characters are in the HSR roster?", "en")
        self.assertIn("Honkai: Star Rail", answer)
        self.assertIn("character names", answer)

    def test_social_chat_varies_and_respects_language(self):
        first = social_reply(normalize_message("chào", "vi"), "vi", ())
        second = social_reply(normalize_message("chào", "vi"), "vi", [("user", "hi")])
        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertNotEqual(first, second)

    def test_smalltalk_is_recognized_in_supported_languages(self):
        examples = {
            "en": "How are you?",
            "vi": "Bạn khỏe không?",
            "ja": "元気ですか？",
            "zh-CN": "你好吗？",
            "ko": "잘 지내?",
            "hi": "आप कैसे हैं?",
        }
        for language, phrase in examples.items():
            with self.subTest(language=language):
                normalized = normalize_message(phrase, language)
                self.assertIsNotNone(social_reply(normalized, language, ()))

    def test_social_smalltalk_does_not_hijack_a_game_question(self):
        mixed = normalize_message("How are you? Also, explain the Astral Geode.", "en")
        self.assertIsNone(social_reply(mixed, "en", ()))
        self.assertIsNone(social_reply("thanks, what about pity?", "en", ()))
        self.assertIsNone(social_reply("thanks, can you explain this?", "en", ()))
        self.assertIsNone(social_reply("the steam feature is useful", "en", ()))

    def test_social_greeting_survives_vietnamese_accent_folding(self):
        query = normalize_message("chào", "vi")
        self.assertIsNotNone(social_reply(query, "vi", ()))

    def test_social_classifier_does_not_hijack_game_questions(self):
        answer = social_reply("thanks, how do I crack a Geode?", "en", ())
        self.assertIsNone(answer)

    def test_social_classifier_does_not_match_short_words_inside_other_words(self):
        self.assertIsNone(social_reply("this feature is broken", "en", ()))
        self.assertIsNone(social_reply("they changed the menu", "en", ()))

    def test_vietnamese_game_question_is_supported(self):
        query = normalize_message("Astral Geode gia bao nhieu", "vi")
        answer = answer_game_question(query, "vi")
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
        self.assertIn("60%", answer)

    def test_social_greeting_is_localized_in_all_supported_languages(self):
        examples = {
            "en": "hello", "vi": "chào", "ja": "こんにちは",
            "zh-CN": "你好", "ko": "안녕", "hi": "नमस्ते",
        }
        for language, phrase in examples.items():
            with self.subTest(language=language):
                self.assertIsNotNone(social_reply(phrase, language, ()))

    def test_social_smalltalk_is_localized_in_all_nine_languages(self):
        examples = {
            "en": "How are you?",
            "vi": "Bạn khỏe không?",
            "ja": "元気ですか？",
            "zh-CN": "你好吗？",
            "ko": "잘 지내?",
            "hi": "आप कैसे हैं?",
            "es": "¿Cómo estás?",
            "fr": "Comment ça va ?",
            "de": "Wie geht's?",
        }
        for language, phrase in examples.items():
            with self.subTest(language=language):
                answer = social_reply(normalize_message(phrase, language), language, ())
                self.assertIsNotNone(answer)

    def test_greetings_and_thanks_are_localized_in_new_locales(self):
        examples = {
            "es": ("hola", "gracias"),
            "fr": ("bonjour", "merci"),
            "de": ("hallo", "danke"),
        }
        for language, (greeting, thanks) in examples.items():
            with self.subTest(language=language):
                self.assertIsNotNone(social_reply(greeting, language, ()))
                self.assertIsNotNone(social_reply(thanks, language, ()))

    def test_new_locale_knowledge_templates_use_live_config_values(self):
        for language in ("es", "fr", "de"):
            with self.subTest(language=language):
                geode = answer_game_question("Astral Geode price and chance", language)
                self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", geode)
                self.assertIn("60%", geode)
                pulls = answer_game_question("What is pull pity?", language)
                self.assertIn("4,500", pulls)
                self.assertIn("Mythic", pulls)

    def test_native_geode_price_questions_are_answered_in_all_nine_languages(self):
        samples = {
            "en": "How much is the Astral Geode?",
            "vi": "Astral Geode giá bao nhiêu?",
            "ja": "Astral Geode の値段はいくら？",
            "zh-CN": "Astral Geode 多少钱？",
            "ko": "Astral Geode 가격이 얼마야?",
            "hi": "Astral Geode की कीमत कितनी है?",
            "es": "¿Cuánto cuesta Astral Geode?",
            "fr": "Combien coûte Astral Geode ?",
            "de": "Was kostet Astral Geode?",
        }
        for language, question in samples.items():
            with self.subTest(language=language):
                normalized = normalize_message(question, language)
                answer = answer_game_question(normalized, language)
                self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
                self.assertIn("60%", answer)

    def test_new_locale_character_aspect_answers_are_native_and_scoped(self):
        examples = {
            "es": ("Kafka design", "diseño"),
            "fr": ("Kafka personality", "personnalité"),
            "de": ("Kafka story", "Geschichte"),
        }
        for language, (question, expected) in examples.items():
            with self.subTest(language=language):
                answer = answer_game_question(question, language)
                self.assertIn("Kafka", answer)
                self.assertIn(expected.casefold(), answer.casefold())

    def test_vietnamese_character_ability_question_uses_astrix_passive(self):
        query = normalize_message("Firefly lam gi", "vi")
        answer = answer_game_question(query, "vi")
        self.assertIn("Complete Combustion", answer)
        self.assertIn("nội tại", answer)

    def test_native_tell_me_about_geode_questions_work_in_all_nine_languages(self):
        samples = {
            "en": "Tell me about the Astral Geode",
            "vi": "Nói về đá Astral",
            "ja": "アストラルジオードについて教えて",
            "zh-CN": "请介绍星界晶石",
            "ko": "아스트랄 지오드 소개해줘",
            "hi": "एस्ट्रल जियोड के बारे में बताएं",
            "es": "Háblame de la geoda astral",
            "fr": "Parle-moi de la géode astrale",
            "de": "Erzähl mir etwas über die Astral-Geode",
        }
        for language, query in samples.items():
            with self.subTest(language=language):
                answer = answer_game_question(query, language)
                self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
                self.assertIn("60%", answer)
                self.assertIn("Astral Geode Stone", answer)

    def test_specific_geode_explanation_works_without_price_wording(self):
        answer = answer_game_question("What does the Rough Geode do?", "en")
        self.assertIn(f"{GEODE_STONES['rough']['cost']:,} Coins", answer)
        self.assertIn("60%", answer)

    def test_common_english_greeting_typo_is_normalized(self):
        self.assertIn("hello", normalize_message("helo", "en"))

    def test_primordial_core_is_recognized_as_event_geode(self):
        answer = answer_game_question("Primordial Relic Core price?", "en")
        self.assertIn(f"{GEODE_STONES['primordial']['cost']:,} Coins", answer)
        self.assertIn("60%", answer)
        self.assertIn("Event-exclusive", answer)

    def test_geode_price_understands_natural_how_much_wording(self):
        answer = answer_game_question("How much is the Astral Geode?", "en")
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
        self.assertIn("60%", answer)

    def test_one_message_can_ask_two_grounded_questions(self):
        answer = answer_game_question(
            "How much is the Astral Geode and what is pull pity?", "en"
        )
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
        self.assertIn("Hard pity", answer)
        self.assertIn("soft pity", answer)

    def test_vietnamese_compound_question_is_answered_as_two_parts(self):
        query = normalize_message(
            "Astral Geode giá bao nhiêu và pity hoạt động thế nào?", "vi"
        )
        answer = answer_game_question(query, "vi")
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
        self.assertIn("Pity cứng", answer)

    def test_shop_item_lookup_uses_live_repository_configuration(self):
        answer = answer_game_question("What does the AFK Expedition Radar do?", "en")
        self.assertIn("afk_radar", answer)
        self.assertIn("36h", answer)
        self.assertIn("35 Astral Shards", answer)

    def test_shop_list_contains_configured_items(self):
        answer = answer_game_question("List all shop items", "en")
        self.assertIn("AFK Expedition Radar", answer)
        self.assertIn("Fissure Beacon", answer)

    def test_astrix_armament_recommendations_use_resonance_directory(self):
        answer = answer_game_question(
            "What Armament should I equip for Firefly in ASTRIX?", "en"
        )
        self.assertIn("Astral Resonance", answer)
        self.assertIn("Firefly", answer)
        self.assertIn("ASTRIX fit score", answer)
        localized = answer_game_question(
            "What weapon should I equip for Firefly in ASTRIX?", "vi"
        )
        self.assertIn("Điểm này đo độ phù hợp", localized)

    def test_astrix_synergy_explanation_distinguishes_museum_and_combat_effects(self):
        answer = answer_game_question("How do cross-game bonds and team synergies work?", "en")
        self.assertIn("Pair Synergies", answer)
        self.assertIn("Cross-Game Bonds", answer)
        self.assertIn("do not grant combat stats", answer)
        localized = answer_game_question("Synergy là gì?", "vi")
        self.assertIn("Pair Synergy", localized)
        self.assertIn("không tăng chỉ số chiến đấu", localized)

    def test_knowledge_result_exposes_verified_repository_provenance(self):
        result = retrieve_game_knowledge("How much is the Astral Geode?", "en")
        self.assertEqual(result.status, "verified")
        self.assertTrue(result.verified)
        self.assertIn("repository-managed configuration", result.source)
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", result.text)

    def test_knowledge_result_distinguishes_live_unavailable_from_unknown(self):
        live = retrieve_game_knowledge("What is the current banner?", "en")
        unknown = retrieve_game_knowledge("Tell me an unsupported obscure fact", "en")
        self.assertEqual(live.status, "live_unavailable")
        self.assertFalse(live.verified)
        self.assertIsNone(live.source)
        self.assertEqual(unknown.status, "unsupported")
        self.assertIsNone(unknown.text)

    def test_live_data_variants_are_classified_as_unavailable(self):
        examples = (
            "What banner is running now?",
            "What is the latest version?",
            "Show me the current patch",
            "Lịch sự kiện hiện tại thế nào?",
        )
        for query in examples:
            with self.subTest(query=query):
                result = retrieve_game_knowledge(query, "en" if query.startswith("What") or query.startswith("Show") else "vi")
                self.assertEqual(result.status, "live_unavailable")
                self.assertFalse(result.verified)
                self.assertIsNone(result.source)
                self.assertTrue(result.text)

    def test_unknown_current_game_facts_are_not_fabricated(self):
        answer = answer_game_question("What is the current banner?", "en")
        self.assertIn("can't verify", answer)

if __name__ == "__main__":
    unittest.main()
