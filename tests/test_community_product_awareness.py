import unittest

from museum.community_gameplay import (
    answer_astrix_gameplay_question,
    classify_astrix_gameplay_intent,
)


class AstrixProductAwarenessTests(unittest.TestCase):
    def test_nine_locale_capability_questions(self):
        cases = {
            "en": "What can I do in this bot?",
            "vi": "Bot này có những game nào?",
            "ja": "このbotで何ができる？",
            "zh-CN": "这个机器人有什么功能？",
            "ko": "이 봇에서 무엇을 할 수 있나요?",
            "hi": "इस बॉट में क्या कर सकते हैं?",
            "es": "¿Qué puedo hacer en este bot?",
            "fr": "Que puis-je faire avec ce bot ?",
            "de": "Was kann ich mit diesem Bot machen?",
        }
        for locale, question in cases.items():
            with self.subTest(locale=locale):
                self.assertEqual(classify_astrix_gameplay_intent(question, locale), "features")
                answer = answer_astrix_gameplay_question(question, locale)
                self.assertIn("a dig", answer)
                self.assertIn("a guide", answer)
                if locale == "en":
                    self.assertIn("one connected", answer)
                if locale == "vi":
                    self.assertIn("không phải nhiều mini-game riêng biệt", answer)

    def test_nine_locale_overview_questions(self):
        cases = {
            "en": "What is ASTRIX?",
            "vi": "ASTRIX là gì?",
            "ja": "ASTRIXとは？",
            "zh-CN": "ASTRIX是什么？",
            "ko": "ASTRIX가 뭐예요?",
            "hi": "यह ASTRIX क्या है?",
            "es": "¿Qué es ASTRIX?",
            "fr": "C'est quoi ASTRIX ?",
            "de": "Was ist ASTRIX?",
        }
        for locale, question in cases.items():
            with self.subTest(locale=locale):
                self.assertEqual(classify_astrix_gameplay_intent(question, locale), "overview")
                answer = answer_astrix_gameplay_question(question, locale)
                self.assertIn("Multiverse Museum", answer)

    def test_quick_start_has_priority_over_capability_intent(self):
        question = "What can I do and how do I play this bot?"
        self.assertEqual(classify_astrix_gameplay_intent(question, "en"), "quick_start")

    def test_input_language_is_independent_from_saved_response_locale(self):
        vietnamese_input = "Chơi game của bot này như thế nào?"
        english_input = "How do I play the game in this bot?"
        self.assertEqual(classify_astrix_gameplay_intent(vietnamese_input, "en"), "quick_start")
        self.assertEqual(classify_astrix_gameplay_intent(english_input, "vi"), "quick_start")
        self.assertIn("Welcome to ASTRIX", answer_astrix_gameplay_question(vietnamese_input, "en"))
        self.assertIn("Chào mừng", answer_astrix_gameplay_question(english_input, "vi"))

    def test_unrelated_generic_questions_are_not_captured(self):
        for question, locale in (
            ("What can I do?", "en"),
            ("What is this?", "en"),
            ("Cách chơi như thế nào?", "vi"),
            ("¿Qué puedo hacer?", "es"),
        ):
            with self.subTest(question=question):
                self.assertIsNone(classify_astrix_gameplay_intent(question, locale))

    def test_character_questions_are_not_captured(self):
        self.assertIsNone(
            classify_astrix_gameplay_intent("How do I play Acheron in HSR?", "en")
        )

    def test_feature_answer_does_not_claim_chat_can_read_private_save(self):
        answer = answer_astrix_gameplay_question("What can I do in this bot?", "en")
        self.assertIn("cannot directly read your private save", answer.lower())
        self.assertNotIn("your current Coins balance is", answer)


if __name__ == "__main__":
    unittest.main()
