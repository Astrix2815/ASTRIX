"""Cross-locale regression tests for the upgraded offline answer engine."""
import unittest
from museum.community_composer import compose_response
from museum.community_reasoning import compare_geodes, split_compound_question
from museum.community_knowledge import answer_game_question

LANGUAGES=("en","vi","ja","zh-CN","ko","hi","es","fr","de")

class MultilingualAnswerEngineV2Tests(unittest.TestCase):
    def test_unsupported_answers_are_localized_in_every_supported_language(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                answer=compose_response("unverified guess",language,status="unsupported")
                self.assertTrue(answer)
                self.assertNotIn("unverified guess",answer)
                self.assertGreater(len(answer),25)

    def test_geode_reasoning_is_localized_in_every_supported_language(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                answer=compare_geodes(language)
                for value in ("Rough Geode Stone","600","1,800","4,500","museum.config.GEODE_STONES"):
                    self.assertIn(value,answer)
                self.assertLess(len(answer),1900)

    def test_compound_question_planner_recognizes_all_locale_connectors(self):
        samples={
          "en":"Astral Geode price? and pull pity?","vi":"Astral Geode price? và pull pity?",
          "es":"Astral Geode price? y pull pity?","fr":"Astral Geode price? et pull pity?",
          "de":"Astral Geode price? und pull pity?","ja":"Astral Geode price? そして pull pity?",
          "zh-CN":"Astral Geode price? 以及 pull pity?","ko":"Astral Geode price? 그리고 pull pity?",
          "hi":"Astral Geode price? और pull pity?",
        }
        for language,question in samples.items():
            with self.subTest(language=language):
                parts=split_compound_question(question)
                self.assertEqual(len(parts),2)
                self.assertIn("Astral Geode",parts[0])
                self.assertIn("pull pity",parts[1])

    def test_compound_retrieval_returns_both_grounded_answers_for_new_locales(self):
        samples={"es":"Astral Geode price? y pull pity?","fr":"Astral Geode price? et pull pity?","de":"Astral Geode price? und pull pity?"}
        for language,question in samples.items():
            with self.subTest(language=language):
                answer=answer_game_question(question,language)
                self.assertIn("1,800 Coins",answer)
                self.assertIn("4,500",answer)
                self.assertLess(len(answer),1900)

    def test_composer_removes_only_adjacent_duplicate_lines(self):
        self.assertEqual(compose_response("First fact.\nFirst fact.\n\nFirst fact.","en"),"First fact.\n\nFirst fact.")

    def test_composer_preserves_commands_numbers_and_non_adjacent_repetition(self):
        answer="**Astral Geode** costs **1,800 Coins**.\nUse `a crack`.\n\n**Astral Geode** costs **1,800 Coins**."
        self.assertEqual(compose_response(answer,"en"),answer)

if __name__=="__main__":
    unittest.main()
