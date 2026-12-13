"""Regression tests for confidence-scored offline language understanding."""
import unittest
from collections import deque

from museum.community import LocalContextAssistant
from museum.community_knowledge import answer_game_question
from museum.community_intelligence import (
    _compile_phrase_pattern,
    _has_phrase,
    find_previous_context,
    understand_message,
)


class CommunityIntelligenceTests(unittest.TestCase):
    def test_phrase_regex_is_reused_without_changing_word_boundaries(self):
        _compile_phrase_pattern.cache_clear()
        self.assertTrue(_has_phrase("build firefly now", "firefly"))
        first = _compile_phrase_pattern.cache_info()
        self.assertTrue(_has_phrase("firefly build", "firefly"))
        second = _compile_phrase_pattern.cache_info()
        self.assertEqual(first.misses, 1)
        self.assertEqual(second.hits, 1)
        self.assertFalse(_has_phrase("fireflyer", "firefly"))
        self.assertFalse(_has_phrase("myfirefly", "firefly"))

    def test_detects_multiple_topics_in_one_message(self):
        parsed = understand_message(
            "How much is the Astral Geode and what is pull pity?",
            "en",
        )
        self.assertIn("geode", parsed.intents)
        self.assertIn("pull", parsed.intents)
        self.assertGreaterEqual(parsed.confidence, 0.7)

    def test_resolves_game_and_character_from_repository_rosters(self):
        parsed = understand_message(
            "Can you help me build Firefly?",
            "en",
        )
        self.assertEqual(parsed.game, "hsr")
        self.assertEqual(parsed.character, "Firefly")
        self.assertIn("build", parsed.intents)

    def test_recovers_a_small_character_typo_without_external_model(self):
        parsed = understand_message("What does Firefli do?", "en")
        self.assertEqual(parsed.character, "Firefly")
        self.assertIn("Firefly", parsed.query_text)

    def test_carries_character_into_a_follow_up_question(self):
        parsed = understand_message(
            "and what about her passive?",
            "en",
            previous_text="Can you give me a build for Firefly?",
        )
        self.assertTrue(parsed.is_follow_up)
        self.assertEqual(parsed.character, "Firefly")
        self.assertIn("Firefly", parsed.query_text)
        self.assertIn("ability", parsed.intents)

    def test_carries_a_geode_item_into_a_short_price_follow_up(self):
        parsed = understand_message(
            "price?",
            "en",
            previous_text="What does the Astral Geode do?",
        )
        self.assertTrue(parsed.is_follow_up)
        self.assertEqual(parsed.item, "astral")
        self.assertIn("astral", parsed.query_text)
        self.assertIn("geode", parsed.intents)

    def test_vietnamese_shorthand_and_accentless_text_are_understood(self):
        parsed = understand_message("Firefly lam j, noi tai co gi?", "vi")
        self.assertEqual(parsed.character, "Firefly")
        self.assertEqual(parsed.game, "hsr")
        self.assertIn("ability", parsed.intents)

    def test_vietnamese_particle_gi_does_not_trigger_genshin_alias(self):
        parsed = understand_message("Firefly lam gi?", "vi")
        self.assertNotEqual(parsed.game, "genshin")
        self.assertEqual(parsed.character, "Firefly")

    def test_japanese_game_aliases_are_understood(self):
        parsed = understand_message("HSRのキャラクター一覧を見せて", "ja")
        self.assertEqual(parsed.game, "hsr")
        self.assertIn("roster", parsed.intents)

    def test_chinese_and_korean_game_terms_are_understood(self):
        chinese = understand_message("帮我看角色和抽卡", "zh-CN")
        korean = understand_message("캐릭터 빌드와 뽑기", "ko")
        self.assertIn("pull", chinese.intents)
        self.assertIn("build", korean.intents)
        self.assertIn("pull", korean.intents)

    def test_social_filler_does_not_replace_an_explicit_recent_game_topic(self):
        history = [
            (123, "What does the Astral Geode do?"),
            (123, "thanks!"),
            (123, "How much is the Astral Geode?"),
        ]
        self.assertEqual(find_previous_context(history, "en"), "How much is the Astral Geode?")

    def test_does_not_treat_substrings_as_follow_up_pronouns(self):
        parsed = understand_message("This feature is broken", "en")
        self.assertFalse(parsed.is_follow_up)
        current = understand_message(
            "This feature is broken",
            "en",
            previous_text="Hello there",
        )
        # "this" is a reference only when it follows a real prior topic.
        self.assertTrue(current.is_follow_up)

    def test_recent_topic_survives_social_filler_for_follow_up(self):
        history = [
            (123, "What does the Astral Geode do?"),
            (123, "thanks!"),
            (123, "haha"),
        ]
        previous = find_previous_context(history, "en")
        self.assertEqual(previous, "What does the Astral Geode do?")
        parsed = understand_message("price?", "en", previous_text=previous)
        self.assertEqual(parsed.item, "astral")
        self.assertIn("astral geode", parsed.query_text)

    def test_social_reply_is_not_overridden_by_previous_game_context(self):
        history = deque([(123, "What does the Astral Geode do?")])
        reply = LocalContextAssistant._conversation_reply("thanks", None, history, "en")
        self.assertIn("welcome", reply.casefold())
        self.assertNotIn("Astral Geode costs", reply)

    def test_shop_item_entity_is_namespaced_and_follow_up_resolves_it(self):
        first = "What is the AFK Expedition Radar?"
        parsed = understand_message(first, "en")
        self.assertEqual(parsed.item, "shop:afk_radar")
        follow_up = understand_message("what does it do?", "en", previous_text=first)
        self.assertEqual(follow_up.item, "shop:afk_radar")
        self.assertIn("afk_radar", follow_up.query_text)
        self.assertNotIn("geode", follow_up.query_text)
        answer = answer_game_question(follow_up.query_text, "en")
        self.assertIn("36h", answer)
        self.assertIn("35 Astral Shards", answer)

    def test_same_character_name_in_multiple_games_is_flagged_as_ambiguous(self):
        parsed = understand_message("Can you give me a build for Lucy?", "en")
        self.assertTrue(parsed.ambiguous_entity)
        self.assertIsNone(parsed.character)
        self.assertIsNone(parsed.game)

    def test_game_name_answer_resolves_a_pending_same_name_character(self):
        ambiguous_text = "Can you give me a build for Lucy?"
        ambiguous = understand_message(ambiguous_text, "en")
        self.assertTrue(ambiguous.ambiguous_entity)
        self.assertEqual(ambiguous.ambiguous_character, "Lucy")
        self.assertGreaterEqual(len(ambiguous.candidate_games), 2)

        selected_game = ambiguous.candidate_games[0]
        resolved = understand_message(
            selected_game,
            "en",
            previous_text=ambiguous_text,
        )
        self.assertEqual(resolved.character, "Lucy")
        self.assertEqual(resolved.game, selected_game)
        self.assertFalse(resolved.ambiguous_entity)
        self.assertTrue(resolved.explicit_game)
        self.assertIn("Lucy", resolved.query_text)

    def test_short_explicit_new_character_does_not_inherit_previous_item(self):
        parsed = understand_message(
            "Build Kafka",
            "en",
            previous_text="What does the Astral Geode do?",
        )
        self.assertEqual(parsed.character, "Kafka")
        self.assertIsNone(parsed.item)
        self.assertFalse(parsed.is_follow_up)

    def test_new_shop_item_does_not_inherit_previous_character(self):
        parsed = understand_message(
            "What is the AFK Expedition Radar?",
            "en",
            previous_text="Can you give me a build for Firefly?",
        )
        self.assertEqual(parsed.item, "shop:afk_radar")
        self.assertIsNone(parsed.character)

    def test_explicit_new_character_in_follow_up_does_not_mix_old_item(self):
        parsed = understand_message(
            "What about Kafka build?",
            "en",
            previous_text="What does the Astral Geode do?",
        )
        self.assertEqual(parsed.character, "Kafka")
        self.assertIsNone(parsed.item)

    def test_intent_and_entity_confidence_are_separate(self):
        exact = understand_message("Build Firefly", "en")
        ambiguous = understand_message("Build Lucy", "en")
        self.assertGreater(exact.entity_confidence, 0.9)
        self.assertTrue(ambiguous.requires_clarification)
        self.assertLess(ambiguous.entity_confidence, exact.entity_confidence)

    def test_vietnamese_short_follow_up_still_inherits_previous_entity(self):
        parsed = understand_message(
            "gia bao nhieu?",
            "vi",
            previous_text="Astral Geode la gi?",
        )
        self.assertTrue(parsed.is_follow_up)
        self.assertEqual(parsed.item, "astral")

    def test_vietnamese_profile_phone_and_achievement_intents_are_recognized(self):
        profile = understand_message("mở hồ sơ của tôi", "vi")
        phone = understand_message("chế độ điện thoại", "vi")
        achievement = understand_message("xem thành tựu", "vi")
        self.assertIn("profile", profile.intents)
        self.assertIn("phone", phone.intents)
        self.assertIn("achievement", achievement.intents)

    def test_explicit_game_prevents_cross_game_character_guess(self):
        parsed = understand_message("Build Kafka for Genshin", "en", channel_game="hsr")
        self.assertEqual(parsed.game, "genshin")
        self.assertIsNone(parsed.character)

    def test_channel_game_is_context_not_a_replacement_for_explicit_game(self):
        parsed = understand_message(
            "Build Kafka for Genshin",
            "en",
            channel_game="hsr",
        )
        self.assertEqual(parsed.game, "genshin")


if __name__ == "__main__":
    unittest.main()
