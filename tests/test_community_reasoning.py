"""Regression tests for config-grounded reasoning helpers."""
import unittest
from unittest.mock import patch

from museum.community_reasoning import compare_geodes
from museum.community_knowledge import answer_game_question
from museum.config import GEODE_STONES


class GeodeReasoningTests(unittest.TestCase):
    def test_english_comparison_reports_configured_tradeoffs(self):
        answer = answer_game_question("Which Geode is better to crack, compare them", "en")
        self.assertIn("Rough Geode Stone", answer)
        self.assertIn("Astral Geode Stone", answer)
        self.assertIn("Primordial Relic Core", answer)
        self.assertIn(f"{GEODE_STONES['rough']['cost']:,} Coins", answer)
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
        self.assertIn(f"{GEODE_STONES['primordial']['cost']:,} Coins", answer)
        self.assertIn("60% full unlock", answer)
        self.assertIn("60% full unlock", answer)
        self.assertIn("60% full unlock", answer)
        self.assertIn("not expected value", answer)
        self.assertIn("museum.config.GEODE_STONES", answer)

    def test_vietnamese_comparison_is_localized_and_caveated(self):
        answer = answer_game_question("So sánh các loại Geode, đá nào đáng crack hơn?", "vi")
        self.assertIn("So sánh Geode", answer)
        self.assertIn("bảo đảm Rare+", answer)
        self.assertIn("bảo đảm Epic+", answer)
        self.assertIn("bảo đảm Legendary+", answer)
        self.assertIn("không phải giá trị kỳ vọng", answer)

    def test_comparison_reads_live_configuration_not_duplicated_constants(self):
        altered = {
            "rough": {
                "name": "Test Rough", "cost": 700, "min_tier": "Rare",
                "full_item_chance": 0.2, "bonus_fragments": 4, "event_only": False,
            },
            "astral": {
                "name": "Test Astral", "cost": 2100, "min_tier": "Epic",
                "full_item_chance": 0.4, "bonus_fragments": 5, "event_only": False,
            },
        }
        with patch("museum.community_reasoning.GEODE_STONES", altered):
            answer = compare_geodes("en")
        self.assertIn("Test Rough", answer)
        self.assertIn("700 Coins", answer)
        self.assertIn("20% full unlock", answer)
        self.assertNotIn("Rough Geode Stone", answer)

    def test_unknown_or_non_comparison_questions_keep_existing_router(self):
        answer = answer_game_question("What does the Astral Geode do?", "en")
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
        self.assertIn("60%", answer)
        self.assertNotIn("Geode comparison", answer)

    def test_comparison_does_not_claim_a_universal_best_choice(self):
        answer = compare_geodes("en").casefold()
        self.assertIn("not expected value", answer)
        self.assertIn("not expected value or proof", answer)
        self.assertNotIn("astral is the best", answer)


if __name__ == "__main__":
    unittest.main()
