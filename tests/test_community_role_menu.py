import unittest

from museum.community import _role_changes, LocalContextAssistant


class CommunityRoleMenuTests(unittest.TestCase):
    def test_all_community_role_families_have_distinct_notification_colors(self):
        from museum.community import GAME_ROLES, NOTIFICATION_ROLES, NOTIFICATION_ROLE_COLORS

        self.assertEqual(len(GAME_ROLES), 5)
        self.assertEqual(len(NOTIFICATION_ROLES), 8)
        self.assertEqual(set(NOTIFICATION_ROLES), set(NOTIFICATION_ROLE_COLORS))
        colors = [color.value for _, color in GAME_ROLES.values()]
        colors.extend(color.value for color in NOTIFICATION_ROLE_COLORS.values())
        self.assertEqual(len(colors), len(set(colors)))

    def test_community_roles_are_provisioned_on_ready_and_persistent_views_registered(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "community.py").read_text(encoding="utf-8")
        self.assertIn("async def _ensure_community_roles(self, guild):", source)
        self.assertIn("async def on_ready(self):", source)
        self.assertIn('bot.add_view(GameRoleView("en"))', source)
        self.assertIn('bot.add_view(NotificationRoleView("en"))', source)

    def test_adding_a_game_role_preserves_existing_other_game_roles(self):
        to_add, to_remove = _role_changes({"hsr"}, {"genshin", "wuwa"}, "add")
        self.assertEqual(to_add, {"hsr"})
        self.assertEqual(to_remove, set())

    def test_removing_a_game_role_only_removes_the_explicit_selection(self):
        to_add, to_remove = _role_changes({"hsr"}, {"hsr", "genshin", "wuwa"}, "remove")
        self.assertEqual(to_add, set())
        self.assertEqual(to_remove, {"hsr"})

    def test_unknown_role_values_are_ignored(self):
        to_add, to_remove = _role_changes({"hsr", "unknown"}, set(), "add")
        self.assertEqual(to_add, {"hsr"})
        self.assertEqual(to_remove, set())

    def test_mention_assistant_has_all_six_locales(self):
        samples = {
            "en": "Crack uses Geode Stones",
            "vi": "Crack dùng Geode Stones",
            "ja": "CrackではGeode Stones",
            "zh-CN": "Crack 使用 Geode Stones",
            "hi": "Crack में Geode Stones",
            "ko": "Crack은 Geode Stones",
        }
        for language, expected in samples.items():
            with self.subTest(language=language):
                answer = LocalContextAssistant._localized_answer(
                    "Crack dùng Geode Stones để nhận Curios và phần thưởng.",
                    language,
                )
                self.assertIn(expected, answer)

    def test_mention_assistant_localizes_unknown_topics_without_guessing(self):
        answer = LocalContextAssistant._localized_answer(
            "Mình đã nhận được câu hỏi, nhưng chưa có câu trả lời đã xác minh.",
            "ja",
        )
        self.assertIn("確認済み", answer)

    def test_conversation_reply_supports_all_six_player_languages(self):
        samples = {
            "en": "Hey!",
            "vi": "Chào bạn!",
            "ja": "こんにちは",
            "zh-CN": "你好",
            "hi": "नमस्ते",
            "ko": "안녕하세요",
        }
        for language, expected in samples.items():
            with self.subTest(language=language):
                answer = LocalContextAssistant._conversation_reply(
                    "hello", None, __import__("collections").deque(maxlen=8), language
                )
                self.assertIn(expected, answer)

    def test_character_chat_does_not_claim_unverified_lore(self):
        answer = LocalContextAssistant._conversation_reply(
            "What do you think about Acheron?",
            None,
            __import__("collections").deque(maxlen=8),
            "en",
        )
        self.assertIn("I won't invent lore", answer)

    def test_live_banner_question_is_not_answered_from_static_data(self):
        answer = LocalContextAssistant._conversation_reply(
            "What is the current banner?",
            "hsr",
            __import__("collections").deque(maxlen=8),
            "en",
        )
        self.assertIn("can't verify live banners", answer)

    def test_ordinary_word_containing_hi_is_not_treated_as_greeting(self):
        answer = LocalContextAssistant._conversation_reply(
            "This is interesting",
            None,
            __import__("collections").deque(maxlen=8),
            "en",
        )
        self.assertNotIn("Hey!", answer)
        self.assertIn("I'm listening", answer)

    def test_crack_instructions_match_actual_field_guide(self):
        answer = LocalContextAssistant._conversation_reply(
            "How do I crack a Geode?",
            None,
            __import__("collections").deque(maxlen=8),
            "en",
        )
        self.assertIn("`a geode`", answer)
        self.assertIn("`a crack`", answer)


if __name__ == "__main__":
    unittest.main()
