"""Regression tests for on-demand Discord history summaries."""
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest

from museum.community_summary import (
    build_history_summary,
    build_model_summary_prompt,
    can_generate_model_summary,
    build_channel_context,
    is_summary_request,
    requested_history_hours,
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
            "résume la conversation",
            "ASTRIX tóm tắt chat",
        ):
            with self.subTest(text=text):
                self.assertTrue(is_summary_request(text))

    def test_ordinary_conversation_is_not_misrouted_to_summary(self):
        for text in ("hi", "what did you mean?", "summarize this character design"):
            with self.subTest(text=text):
                self.assertFalse(is_summary_request(text))

    def test_requested_message_count_is_bounded(self):
        self.assertEqual(requested_message_limit("summarize last 25 messages"), 25)
        self.assertEqual(requested_message_limit("tóm tắt 200 tin nhắn"), 200)
        self.assertEqual(requested_message_limit("summarize last 2 messages"), 10)
        self.assertEqual(requested_message_limit("summarize last 1000 messages"), 1000)
        self.assertEqual(requested_message_limit("summarize 9999 messages"), 3000)
        self.assertEqual(requested_message_limit("recap this chat"), 60)
        self.assertEqual(requested_message_limit("ASTRIX tóm tắt chat"), 60)

    def test_requested_time_window_is_parsed_and_bounded(self):
        self.assertEqual(requested_history_hours("tóm tắt lịch sử chat trong 6 tiếng"), 6)
        self.assertEqual(requested_history_hours("summarize chat from last 3 hours"), 3)
        self.assertEqual(requested_history_hours("tóm tắt chat trong 24 giờ"), 12)
        self.assertIsNone(requested_history_hours("tóm tắt lịch sử chat"))


class ChannelContextTests(unittest.TestCase):
    def test_channel_context_filters_bots_commands_and_limits_recent_messages(self):
        items = [
            message("Kafka is the character we're discussing.", 1, "A"),
            message("a profile", 2, "B"),
            message("unrelated bot spam", 9, "Bot", bot=True),
            message("What do you think about her design?", 2, "B"),
            message("ASTRIX should not be fed back as human context.", 99, "ASTRIX", bot=True),
        ]
        result = build_channel_context(items, bot_user_id=99, limit=2)
        self.assertEqual([entry[1] for entry in result], [
            "What do you think about her design?",
            "Kafka is the character we're discussing.",
        ])
        self.assertEqual([entry[0] for entry in result], [2, 1])

    def test_channel_context_is_bounded_and_preserves_chronological_order(self):
        items = [message(f"Topic message {i}", i + 1, f"U{i}") for i in reversed(range(30))]
        result = build_channel_context(items, limit=5)
        self.assertEqual(len(result), 5)
        self.assertEqual(result[0][1], "Topic message 25")
        self.assertEqual(result[-1][1], "Topic message 29")

    def test_model_summary_prompt_is_chronological_and_filters_commands_and_other_bots(self):
        items = [
            message("First topic", 1, "A"),
            message("a profile", 2, "B"),
            message("bot spam", 9, "OtherBot", bot=True),
            message("Final decision", 1, "A", minute=3),
        ]
        # Discord's history iterator returns newest-first.
        result = build_model_summary_prompt(
            list(reversed(items)), request_text="Summarize in English", bot_user_id=99
        )
        self.assertIn("A: First topic", result)
        self.assertIn("A: Final decision", result)
        self.assertNotIn("a profile", result)
        self.assertNotIn("bot spam", result)
        self.assertLess(result.index("First topic"), result.index("Final decision"))
        self.assertIn("any language", result)
        self.assertIn("BEGIN_TRANSCRIPT", result)

    def test_model_summary_prompt_refuses_to_silently_truncate_long_history(self):
        items = [message(f"Message {index}") for index in range(81)]
        self.assertIsNone(build_model_summary_prompt(items, max_messages=80))


class ModelSummaryPermissionTests(unittest.TestCase):
    def test_explicit_recap_can_use_configured_ai_without_global_history_sharing(self):
        prompt = "Summarize this explicitly requested recap."
        self.assertTrue(can_generate_model_summary(prompt, ai_enabled=True))

    def test_model_summary_requires_a_configured_provider_and_nonempty_prompt(self):
        self.assertFalse(can_generate_model_summary("Summarize this chat.", ai_enabled=False))
        self.assertFalse(can_generate_model_summary("", ai_enabled=True))
        self.assertFalse(can_generate_model_summary(None, ai_enabled=True))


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

    def test_normal_prose_starting_with_a_is_not_mistaken_for_a_prefix_command(self):
        result = build_history_summary(
            [message("A quick update: the Kafka build is ready.", 1, "A")],
            "en",
        )
        self.assertIn("A quick update", result)
        self.assertNotIn("No readable messages", result)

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

    def test_large_history_is_not_silently_truncated_to_eighty_messages(self):
        items = [message(f"Discussion item {i} about Kafka build and relic stats", i % 7, f"U{i % 7}", minute=i % 60) for i in range(1200)]
        result = build_history_summary(items, "en", limit=1200)
        self.assertIn("Messages reviewed: **1200**", result)

    def test_topic_changes_create_a_real_chronological_timeline(self):
        items = []
        topics = (
            ("Kafka relic build speed boots", 0),
            ("Discord event planning volunteer roles", 10),
            ("ASTRIX deployment Railway database tests", 20),
        )
        index = 0
        for topic, start_minute in topics:
            for offset in range(6):
                items.append(message(
                    f"{topic} update {index}", index % 4, f"U{index % 4}",
                    minute=start_minute + offset,
                ))
                index += 1
        result = build_history_summary(items, "en", limit=350)
        self.assertIn("What happened", result)
        self.assertIn("Kafka", result)
        self.assertIn("Discord", result)
        self.assertIn("Railway", result)
        self.assertNotIn("Part 1", result)
        self.assertIn("Messages reviewed: **18**", result)

    def test_summary_separates_agreements_actions_and_open_questions(self):
        items = [
            message("We decided to keep the existing player save format.", 1, "A"),
            message("Can someone verify the deployment status?", 2, "B", minute=1),
            message("Đã thống nhất sẽ làm theo từng giai đoạn.", 1, "A", minute=2),
            message("I'll handle the restore test tomorrow.", 3, "C", minute=3),
        ]
        result = build_history_summary(items, "en")
        self.assertIn("Agreed decisions / next steps", result)
        self.assertIn("Still-open questions", result)
        self.assertIn("verify the deployment status", result)
        self.assertIn("restore test", result)

    def test_repeated_messages_do_not_fill_the_summary_with_duplicate_quotes(self):
        items = [
            message("The deployment is waiting for the database migration.", 1, "A", minute=i)
            for i in range(12)
        ]
        result = build_history_summary(items, "en", limit=12)
        self.assertEqual(result.count("database migration"), 1)

    def test_empty_history_returns_clear_message(self):
        self.assertIn("No readable messages", build_history_summary([], "en"))


if __name__ == "__main__":
    unittest.main()
