"""Runtime safety tests for the offline community assistant."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from museum.community import LocalContextAssistant


def make_message(text: str):
    return SimpleNamespace(
        content=text,
        guild=SimpleNamespace(id=11),
        channel=SimpleNamespace(id=22, name="general", parent_id=None),
        author=SimpleNamespace(id=33),
    )


class CommunityAssistantRuntimeTests(unittest.TestCase):
    def test_runtime_assistant_has_no_external_provider_client(self):
        from museum.community import CommunityCog
        cog = CommunityCog(SimpleNamespace())
        self.assertFalse(hasattr(cog, "chat_engine"))

    def test_first_mention_is_not_suppressed_and_fast_follow_up_is_allowed(self):
        assistant = LocalContextAssistant()
        first = make_message("What does the Astral Geode do?")
        follow_up = make_message("price?")

        with patch("museum.community.time.monotonic", return_value=0.5):
            first_answer = assistant.respond(first, "en")
        self.assertIn("Astral Geode Stone", first_answer)

        with patch("museum.community.time.monotonic", return_value=1.0):
            self.assertIsNone(assistant.respond(follow_up, "en"))

        # A normal conversational pause should be enough to ask a follow-up.
        with patch("museum.community.time.monotonic", return_value=2.6):
            follow_up_answer = assistant.respond(follow_up, "en")
        self.assertIn("1,800 Coins", follow_up_answer)

    def test_stale_context_expires_instead_of_attaching_to_a_new_topic(self):
        assistant = LocalContextAssistant()
        with patch("museum.community.time.monotonic", return_value=0.5):
            assistant.respond(make_message("What does the Astral Geode do?"), "en")

        with patch("museum.community.time.monotonic", return_value=assistant.CONTEXT_TTL + 1.0):
            answer = assistant.respond(make_message("price?"), "en")

        self.assertNotIn("1,800 Coins", answer)
        self.assertEqual(len(assistant.history[(11, 22, 33)]), 1)

    def test_session_index_is_capped_and_oldest_context_is_removed(self):
        assistant = LocalContextAssistant()
        for index in range(assistant.MAX_SESSIONS + 1):
            key = (1, index, index)
            assistant.last_activity[key] = 3500.0 + index / 10000
            assistant.last_reply[key] = 3500.0 + index / 10000
            assistant.history[key].append((index, "hello"))

        oldest_key = (1, 0, 0)
        with patch("museum.community.time.monotonic", return_value=3600.0):
            assistant._prune_sessions(3600.0)

        self.assertLessEqual(len(assistant.last_activity), assistant.MAX_SESSIONS)
        self.assertNotIn(oldest_key, assistant.history)
        self.assertNotIn(oldest_key, assistant.last_reply)


if __name__ == "__main__":
    unittest.main()
