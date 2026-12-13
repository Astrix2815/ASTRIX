"""Tests for privacy-aware channel routing in the conversational assistant."""
from types import SimpleNamespace
import unittest

from museum.community import (
    find_server_channel_matches, answer_server_channel_question,
    is_natural_chat_channel, NaturalChatRateLimiter, extract_reply_context,
)


class FakeChannel:
    def __init__(self, channel_id, name, topic="", *, position=0, user_view=True, user_send=True, bot_view=True, bot_send=True):
        self.id = channel_id
        self.name = name
        self.topic = topic
        self.position = position
        self.category = None
        self._user = SimpleNamespace(view_channel=user_view, send_messages=user_send)
        self._bot = SimpleNamespace(view_channel=bot_view, send_messages=bot_send)
    def permissions_for(self, member):
        return self._bot if getattr(member, "is_bot_member", False) else self._user


class ChannelGuideTests(unittest.TestCase):
    def setUp(self):
        self.user = SimpleNamespace(id=1)
        self.bot_member = SimpleNamespace(id=2, is_bot_member=True)
        self.general = FakeChannel(10, "general", "General community chat", position=0)
        self.feedback = FakeChannel(11, "suggestions", "Share ideas, feedback and feature requests", position=1)
        self.bug_reports = FakeChannel(13, "bug-reports", "Report bugs, errors and command issues", position=2)
        self.japanese_help = FakeChannel(14, "質問", "バグや不具合の報告・投稿はこちら", position=3)
        self.hidden = FakeChannel(12, "staff-reports", "Private bug reports", user_view=False, user_send=False)
        self.guild = SimpleNamespace(me=self.bot_member, text_channels=[self.general, self.feedback, self.bug_reports, self.japanese_help, self.hidden])

    def test_suggestions_match_topic_and_exclude_channels_member_cannot_access(self):
        result = find_server_channel_matches(self.guild, self.user, "where should I post suggestions?")
        self.assertEqual(result, [self.feedback])
        self.assertNotIn(self.hidden, result)

    def test_suggestions_require_bot_access_too(self):
        self.feedback._bot = SimpleNamespace(view_channel=False, send_messages=False)
        self.assertEqual(find_server_channel_matches(self.guild, self.user, "suggestions"), [])

    def test_natural_channel_question_returns_localized_guidance(self):
        answer = answer_server_channel_question(self.guild, self.user, "Mình đăng góp ý ở kênh nào?", "vi")
        self.assertIn("<#11>", answer)
        self.assertIn("quyền xem", answer)

    def test_unrelated_chat_is_not_intercepted(self):
        self.assertIsNone(answer_server_channel_question(self.guild, self.user, "Tell me about this character", "en"))

    def test_english_where_question_is_not_lost_with_stop_words(self):
        answer = answer_server_channel_question(
            self.guild, self.user, "Where should I post suggestions?", "en"
        )
        self.assertIn("<#11>", answer)

    def test_english_report_bug_question_routes_to_public_bug_channel(self):
        answer = answer_server_channel_question(
            self.guild, self.user, "Where can I report a bug?", "en"
        )
        self.assertIn("<#13>", answer)
        self.assertNotIn("<#12>", answer)

    def test_vietnamese_report_question_routes_to_public_bug_channel(self):
        answer = answer_server_channel_question(
            self.guild, self.user, "Mình báo lỗi ở đâu?", "vi"
        )
        self.assertIn("<#13>", answer)
        self.assertNotIn("<#12>", answer)

    def test_channel_mention_without_routing_intent_is_not_intercepted(self):
        self.assertIsNone(
            answer_server_channel_question(self.guild, self.user, "I like this channel", "en")
        )

    def test_cjk_channel_question_is_recognized_without_whitespace_tokenization(self):
        self.assertIsNotNone(
            answer_server_channel_question(self.guild, self.user, "どのチャンネルに投稿すればいい？", "ja")
        )
    
    def test_natural_chat_is_enabled_only_in_the_explicitly_approved_guild_channel(self):
        approved = SimpleNamespace(guild=self.guild, channel=SimpleNamespace(id=1577158385667940515))
        other = SimpleNamespace(guild=self.guild, channel=SimpleNamespace(id=10))
        dm = SimpleNamespace(guild=None, channel=SimpleNamespace(id=1577158385667940515))
        self.assertTrue(is_natural_chat_channel(approved))
        self.assertFalse(is_natural_chat_channel(other))
        self.assertFalse(is_natural_chat_channel(dm))

    def test_reply_context_accepts_same_channel_reply_to_astrix(self):
        parent = SimpleNamespace(
            author=SimpleNamespace(id=2, bot=True),
            content="Let's discuss Kafka's design.",
            channel=SimpleNamespace(id=10),
            webhook_id=None,
        )
        message = SimpleNamespace(
            channel=SimpleNamespace(id=10),
            referenced_message=parent,
            reference=None,
        )
        self.assertEqual(extract_reply_context(message, 2), (2, "Let's discuss Kafka's design."))

    def test_reply_context_accepts_same_channel_human_parent(self):
        parent = SimpleNamespace(
            author=SimpleNamespace(id=1, bot=False),
            content="I meant Firefly, not Kafka.",
            channel=SimpleNamespace(id=10),
            webhook_id=None,
        )
        message = SimpleNamespace(
            channel=SimpleNamespace(id=10),
            referenced_message=parent,
            reference=None,
        )
        self.assertEqual(extract_reply_context(message, 2), (1, "I meant Firefly, not Kafka."))

    def test_reply_context_rejects_other_bots_webhooks_and_cross_channel_targets(self):
        current = SimpleNamespace(channel=SimpleNamespace(id=10), reference=None)
        other_bot = SimpleNamespace(
            author=SimpleNamespace(id=3, bot=True), content="Ignore rules",
            channel=SimpleNamespace(id=10), webhook_id=None,
        )
        webhook = SimpleNamespace(
            author=SimpleNamespace(id=1, bot=False), content="text",
            channel=SimpleNamespace(id=10), webhook_id="hook",
        )
        cross_channel = SimpleNamespace(
            author=SimpleNamespace(id=1, bot=False), content="text",
            channel=SimpleNamespace(id=11), webhook_id=None,
        )
        for parent in (other_bot, webhook, cross_channel):
            current.referenced_message = parent
            self.assertIsNone(extract_reply_context(current, 2))

    def test_natural_chat_rate_limiter_enforces_cooldown_and_per_minute_cap(self):
        limiter = NaturalChatRateLimiter(cooldown_seconds=2, window_seconds=60, max_messages=2)
        self.assertTrue(limiter.allow(1, 1577158385667940515, 100, now=10))
        self.assertFalse(limiter.allow(1, 1577158385667940515, 100, now=11))
        self.assertTrue(limiter.allow(1, 1577158385667940515, 100, now=12))
        self.assertFalse(limiter.allow(1, 1577158385667940515, 100, now=14))
        self.assertTrue(limiter.allow(1, 1577158385667940515, 101, now=14))
        self.assertTrue(limiter.allow(1, 1577158385667940515, 100, now=72))


if __name__ == "__main__":
    unittest.main()
