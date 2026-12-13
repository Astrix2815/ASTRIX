"""Tests for privacy-aware channel routing in the conversational assistant."""
from types import SimpleNamespace
import unittest

from museum.community import find_server_channel_matches, answer_server_channel_question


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
        self.hidden = FakeChannel(12, "staff-reports", "Private bug reports", user_view=False, user_send=False)
        self.guild = SimpleNamespace(me=self.bot_member, text_channels=[self.general, self.feedback, self.hidden])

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


if __name__ == "__main__":
    unittest.main()
