"""Regression tests for ASTRIX AI domain routing."""
import unittest

from museum.community_ai_domain import (
    answer_unlock_location,
    answer_weapon_question,
    is_unlock_location_question,
)


class UnlockRoutingTests(unittest.TestCase):
    def test_vietnamese_question_about_where_to_see_unlocked_characters(self):
        answer = answer_unlock_location(
            "xem nhân vật đã mở khóa ở đâu?",
            "vi",
            ({"name": "unlock", "signature": "", "aliases": ""},),
        )
        self.assertIsNotNone(answer)
        self.assertIn("a unlock", answer)
        self.assertIn("a index", answer)
        self.assertIn("bộ sưu tập cá nhân", answer)

    def test_english_question_distinguishes_unlock_from_full_index(self):
        answer = answer_unlock_location(
            "Where can I see which characters I have unlocked?",
            "en",
            ({"name": "unlock", "signature": "", "aliases": ""},),
        )
        self.assertIn("a unlock", answer)
        self.assertIn("a index", answer)
        self.assertIn("saved collection", answer)

    def test_how_to_unlock_question_is_not_misrouted_to_collection_view(self):
        self.assertFalse(is_unlock_location_question("How do I unlock new characters?"))
        self.assertIsNone(answer_unlock_location("How do I unlock new characters?", "en"))

    def test_short_where_follow_up_uses_previous_unlock_topic(self):
        answer = answer_unlock_location(
            "Where can I see them? The previous message was about already unlocked characters.",
            "en",
        )
        self.assertIn("a unlock", answer)
        self.assertIn("a index", answer)

    def test_japanese_unlock_location_question_is_recognized(self):
        answer = answer_unlock_location("解放したキャラクターはどこで見られる？", "ja")
        self.assertIsNotNone(answer)
        self.assertIn("a unlock", answer)


class WeaponRoutingTests(unittest.TestCase):
    def test_known_signature_is_evaluated_for_the_named_character(self):
        answer = answer_weapon_question(
            "Is Along the Passing Shore good for Acheron in Honkai Star Rail?",
            "en",
            "hsr",
        )
        self.assertIsNotNone(answer)
        self.assertIn("Along the Passing Shore", answer)
        self.assertIn("Acheron", answer)
        self.assertIn("Curated Signature", answer)
        self.assertIn("CRIT DMG", answer)
        self.assertIn("not the source game's live meta", answer)

    def test_best_weapon_question_returns_character_specific_recommendation(self):
        answer = answer_weapon_question(
            "What weapon should I use for Acheron in Honkai Star Rail?",
            "en",
            "hsr",
        )
        self.assertIsNotNone(answer)
        self.assertIn("Acheron", answer)
        self.assertIn("Along the Passing Shore", answer)
        self.assertIn("ASTRIX fit recommendation", answer)
        self.assertIn("not a source-game DPS simulation", answer)

    def test_vietnamese_best_weapon_question_returns_character_specific_recommendation(self):
        answer = answer_weapon_question(
            "Acheron nên dùng vũ khí nào trong HSR?",
            "vi",
            "hsr",
        )
        self.assertIsNotNone(answer)
        self.assertIn("Acheron", answer)
        self.assertIn("Along the Passing Shore", answer)
        self.assertIn("không phải mô phỏng DPS", answer)

    def test_incompatible_light_cone_is_not_called_good_for_acheron(self):
        answer = answer_weapon_question(
            "Is Before Dawn good for Acheron in Honkai Star Rail?",
            "en",
            "hsr",
        )
        self.assertIsNotNone(answer)
        self.assertIn("not a compatible fit", answer)
        self.assertIn("Nihility", answer)
        self.assertIn("Erudition", answer)
        self.assertIn("CRIT DMG", answer)

    def test_reply_reference_supplies_weapon_and_character_for_short_follow_up(self):
        from museum.community_intelligence import understand_message
        parsed = understand_message(
            "Vũ khí này có ngon không?",
            "vi",
            previous_text=(
                "I am considering Along the Passing Shore for Acheron "
                "in Honkai Star Rail."
            ),
        )
        self.assertTrue(parsed.is_follow_up)
        self.assertEqual(parsed.character, "Acheron")
        self.assertEqual(parsed.game, "hsr")
        answer = answer_weapon_question(
            "Vũ khí này có ngon không?",
            "vi",
            "hsr",
            previous_text=(
                "I am considering Along the Passing Shore for Acheron "
                "in Honkai Star Rail."
            ),
        )
        self.assertIsNotNone(answer)
        self.assertIn("Along the Passing Shore", answer)
        self.assertIn("Acheron", answer)
        self.assertIn("Astral Resonance", answer)
        self.assertIn("không phải xếp hạng meta/DPS", answer)


if __name__ == "__main__":
    unittest.main()
