import unittest
from collections import deque

from museum.community import LocalContextAssistant
from museum.community_context import ContextFrame


class OfflineContextFrameRoutingTests(unittest.TestCase):
    def test_structured_frame_resolves_followup_when_raw_history_is_unavailable(self):
        frame = ContextFrame(
            game="hsr",
            character="Firefly",
            topic="design",
            aspect="design",
            turn_kind="follow_up",
            is_follow_up=True,
        )
        answer = LocalContextAssistant._conversation_reply(
            "what about her gameplay?",
            "hsr",
            deque(),
            "en",
            (),
            (),
            context_frame=frame,
        )
        self.assertIn("Firefly", answer)
        self.assertIn("gameplay", answer.casefold())


if __name__ == "__main__":
    unittest.main()
