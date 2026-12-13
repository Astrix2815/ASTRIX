"""Regression tests for on-demand Discord history summaries."""
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest

from museum.community_summary import (
    build_history_summary,
    is_summary_request,
    requested_message_limit,
)


def message(text, user_id=1, name="Member", *, bot=False, minute=0, attachments=()):
    return SimpleNamespace(
        content=text,
        author=SimpleNamespace(id=user_id, display_name=name, name=name, bot=bot),
        created_at=datetime(2026, 12, 13, 12, minute, tzinfo=timezone.utc),
        attachments=list(attachments),
        webhook_id=None,
    )


class SummaryIntentTests(unittest.TestCase):
    def test_explicit_summary_requests_are_detected_across_locales(self):
        for text in (
            "ASTRIX tóm tắt lịch sử chat",
            "summarize this chat",
            "give me a recap",
            "聊天总结一下",
            "채팅 요약해 줘",
            "会話を要約して",
            "resumen del chat",
            "résume la conversation",
            "Chat-Zusammenfassung",
        ):
            with self.subTest(text=text):
                self.assertTrue(is_summary_request(text))

    def test_ordinary_conversation_is_not_misrouted_to_summary(self):
        for text in ("hi", "what did you mean?", "summarize this character design"):
            with self.subTest(text=text):
                self.assertFalse(is_summary_request(text))

    def test_requested_message_count_is_bounded(self):
        self.assertEqual(requested_message_limit("summarize last 25 messages"), 25)
        self.assertEqual(requested_message_limit("tóm tắt 200 tin nhắn"), 80)
        self.assertEqual(requested_message_limit("summarize last 2 messages"), 10)
        self.assertEqual(requested_message_limit("recap this chat"), 60)


class SummaryContentTests(unittest.TestCase):
    def test_summary_reports_counts_participants_topics_and_highlights(self):
        items = [
            message("We should discuss Kafka's build and relic stats.", 1, "A"),
            message("Kafka needs speed boots; what about the rope?", 2, "B", minute=1),
            message("Attack rope is not ideal for this setup.", 1, "A", minute=2),
            message("Can someone share the team rotation?", 3, "C", minute=3),
        ]
        result = build_history_summary(items, "en")
        self.assertIn("Chat recap", result)
        self.assertIn("Messages reviewed: **4**", result)
        self.assertIn("Participants: **3**", result)
        self.assertIn("Kafka", result)
        self.assertIn("team rotation", result)

    def test_summary_uses_native_locale_labels(self):
        result = build_history_summary([message("Chúng ta nói về Kafka")], "vi")
        self.assertIn("Tóm tắt trò chuyện", result)
        self.assertIn("Tin nhắn đã xem", result)

    def test_other_bots_and_command_messages_are_excluded_but_astrix_can_remain(self):
        items = [
            message("a profile", 1, "Member"),
            message("automated unrelated content", 9, "OtherBot", bot=True),
            message("ASTRIX says Kafka needs speed boots.", 99, "ASTRIX", bot=True),
            message("I agree about speed boots.", 1, "Member"),
        ]
        result = build_history_summary(items, "en", bot_user_id=99)
        self.assertNotIn("automated unrelated", result)
        self.assertNotIn("a profile", result)
        self.assertIn("ASTRIX", result)

    def test_summary_is_bounded_under_long_chat_history(self):
        items = [message(("A very long message about Kafka build and team rotation " * 20), i % 4, f"U{i % 4}", minute=i % 60) for i in range(80)]
        result = build_history_summary(items, "en", limit=80)
        self.assertLessEqual(len(result), 1850)

    def test_empty_history_returns_clear_message(self):
        self.assertIn("No readable messages", build_history_summary([], "en"))


if __name__ == "__main__":
    unittest.main()
