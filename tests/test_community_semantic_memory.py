import unittest

from museum.community_semantic_memory import semantic_memory_concepts


class SemanticMemoryConceptTests(unittest.TestCase):
    def test_concise_preference_crosses_english_vietnamese(self):
        saved = semantic_memory_concepts("Prefer concise answers")
        asked = semantic_memory_concepts("hãy trả lời ngắn gọn")
        self.assertIn("answer_concise", saved)
        self.assertIn("answer_concise", asked)
        self.assertTrue(saved & asked)

    def test_concise_preference_crosses_spanish_english(self):
        self.assertIn("answer_concise", semantic_memory_concepts("respuestas breves"))
        self.assertIn("answer_concise", semantic_memory_concepts("Please keep it short"))

    def test_language_preference_crosses_korean_english(self):
        self.assertIn("reply_vietnamese", semantic_memory_concepts("Reply in Vietnamese"))
        self.assertIn("reply_vietnamese", semantic_memory_concepts("베트남어로 답변해 줘"))

    def test_detailed_preference_crosses_french_english(self):
        self.assertIn("answer_detailed", semantic_memory_concepts("explications détaillées"))
        self.assertIn("answer_detailed", semantic_memory_concepts("Give detailed explanations"))

    def test_examples_and_step_by_step_are_distinct_concepts(self):
        examples = semantic_memory_concepts("include examples")
        steps = semantic_memory_concepts("explain step by step")
        self.assertIn("include_examples", examples)
        self.assertIn("step_by_step", steps)
        self.assertFalse(examples & steps)

    def test_concise_preference_is_recognized_across_all_nine_locales(self):
        samples = {
            "vi": "trả lời ngắn gọn",
            "es": "respuestas breves",
            "fr": "réponses courtes",
            "de": "kurze antworten",
            "ja": "短く答えて",
            "zh-CN": "简短回答",
            "ko": "짧게 답변",
            "hi": "संक्षिप्त उत्तर",
        }
        saved = semantic_memory_concepts("Prefer concise answers")
        self.assertIn("answer_concise", saved)
        for language, query in samples.items():
            with self.subTest(language=language):
                self.assertIn("answer_concise", semantic_memory_concepts(query))

    def test_unrelated_weather_question_has_no_personal_preference_concept(self):
        self.assertEqual(semantic_memory_concepts("What is the weather today?"), frozenset())

    def test_no_emoji_crosses_japanese_english(self):
        self.assertIn("avoid_emoji", semantic_memory_concepts("avoid emojis"))
        self.assertIn("avoid_emoji", semantic_memory_concepts("絵文字を使わないで"))


if __name__ == "__main__":
    unittest.main()
