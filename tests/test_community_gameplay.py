import unittest

from museum.community_gameplay import (
    answer_astrix_gameplay_question,
    is_astrix_gameplay_question,
)


class AstrixGameplayGuideTests(unittest.TestCase):
    def test_vietnamese_self_referential_question_with_diacritics(self):
        question = "Chơi game của bot này như thế nào?"
        self.assertTrue(is_astrix_gameplay_question(question, "vi"))
        answer = answer_astrix_gameplay_question(question, "vi")
        self.assertIn("a start", answer)
        self.assertIn("a guide", answer)
        self.assertIn("a dig", answer)
        self.assertIn("a claim", answer)
        self.assertIn("a cooldown", answer)
        self.assertIn("a pull", answer)

    def test_vietnamese_unaccented_shorthand(self):
        question = "choi game cua bot nay nhu the nao"
        answer = answer_astrix_gameplay_question(question, "vi")
        self.assertIsNotNone(answer)
        self.assertIn("Vòng lặp cơ bản", answer)

    def test_exact_user_reported_vietnamese_question(self):
        question = "Chơi game của bot này như thế nào?"
        answer = answer_astrix_gameplay_question(question, "vi")
        self.assertIsNotNone(answer)
        self.assertIn("a guide", answer)

    def test_english_bot_game_question(self):
        answer = answer_astrix_gameplay_question("How do I play this bot's game?", "en")
        self.assertIsNotNone(answer)
        self.assertIn("ASTRIX — Multiverse Museum", answer)
        self.assertIn("a start", answer)

    def test_character_gameplay_is_not_misrouted(self):
        self.assertIsNone(
            answer_astrix_gameplay_question("How does Acheron play in HSR?", "en")
        )

    def test_unrelated_gameplay_question_is_not_misrouted(self):
        self.assertIsNone(
            answer_astrix_gameplay_question("Explain gameplay design in general.", "en")
        )
        self.assertIsNone(answer_astrix_gameplay_question("How do I play?", "en"))
        self.assertIsNone(answer_astrix_gameplay_question("Cách chơi như thế nào?", "vi"))

    def test_all_nine_locales_have_native_quick_start(self):
        examples = {
            "en": "How do I play the game in this bot?",
            "vi": "Cách chơi game của bot này như thế nào?",
            "ja": "このbotのゲームの遊び方は？",
            "zh-CN": "这个机器人里的游戏怎么玩？",
            "ko": "이 봇의 게임은 어떻게 플레이하나요?",
            "hi": "इस बॉट का गेम कैसे खेलें?",
            "es": "¿Cómo jugar al juego de este bot?",
            "fr": "Comment jouer au jeu de ce bot ?",
            "de": "Wie spielt man das Spiel dieses Bots?",
        }
        for language, question in examples.items():
            with self.subTest(language=language):
                answer = answer_astrix_gameplay_question(question, language)
                self.assertIsNotNone(answer)
                self.assertGreater(len(answer), 100)


if __name__ == "__main__":
    unittest.main()
