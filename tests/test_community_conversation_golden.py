"""End-to-end golden cases through the real offline conversation runtime."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from museum.community import LocalContextAssistant
from museum.config import GEODE_STONES


def message(text, *, guild=501, channel=502, user=503):
    return SimpleNamespace(
        content=text,
        guild=SimpleNamespace(id=guild),
        channel=SimpleNamespace(id=channel, name="general", parent_id=None),
        author=SimpleNamespace(id=user),
    )


class ConversationRuntimeGoldenTests(unittest.TestCase):
    def test_followup_uses_the_active_entity_through_runtime(self):
        assistant = LocalContextAssistant()
        first = message("Tell me about the Astral Geode")
        followup = message("how much?")
        with patch("museum.community.time.monotonic", return_value=0.5):
            first_answer = assistant.respond(first, "en")
        assistant.remember_dialogue(first, first.content, first_answer)
        with patch("museum.community.time.monotonic", return_value=2.6):
            followup_answer = assistant.respond(followup, "en")
        self.assertIn("Astral Geode Stone", first_answer)
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", followup_answer)

    def test_input_language_and_saved_reply_language_are_independent(self):
        assistant = LocalContextAssistant()
        with patch("museum.community.time.monotonic", return_value=0.5):
            answer = assistant.respond(message("đá astral giá bao nhiêu?"), "en")
        self.assertIn("Astral Geode Stone", answer)
        self.assertIn("Coins", answer)
        self.assertNotIn("có giá", answer)

    def test_explicit_topic_switch_does_not_reuse_old_geode_entity(self):
        assistant = LocalContextAssistant()
        first = message("Tell me about the Astral Geode")
        second = message("new topic: how do I get Astral Shards?")
        with patch("museum.community.time.monotonic", return_value=0.5):
            first_answer = assistant.respond(first, "en")
        assistant.remember_dialogue(first, first.content, first_answer)
        with patch("museum.community.time.monotonic", return_value=2.6):
            second_answer = assistant.respond(second, "en")
        self.assertIn("Astral Shards", second_answer)
        self.assertNotIn("Astral Geode Stone costs", second_answer)

    def test_unrelated_user_cannot_recall_another_users_context(self):
        assistant = LocalContextAssistant()
        first = message("Tell me about the Astral Geode")
        stranger = message("how much?", user=999)
        with patch("museum.community.time.monotonic", return_value=0.5):
            first_answer = assistant.respond(first, "en")
        assistant.remember_dialogue(first, first.content, first_answer)
        with patch("museum.community.time.monotonic", return_value=2.6):
            stranger_answer = assistant.respond(stranger, "en")
        self.assertNotIn(f"{GEODE_STONES['astral']['cost']:,} Coins", stranger_answer)


if __name__ == "__main__":
    unittest.main()
