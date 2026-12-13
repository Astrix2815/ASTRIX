import unittest

from museum.community_ai import build_gemini_payload, build_system_instruction


class StructuredContextPromptTests(unittest.TestCase):
    def test_structured_context_is_explicitly_marked_as_provisional(self):
        frame = (
            "ACTIVE CONVERSATION FRAME (user-scoped): "
            "game=hsr; active_character=Firefly; topic=design; current_aspect=gameplay"
        )
        prompt = build_system_instruction("vi", context_frame=frame)
        self.assertIn("ACTIVE CONVERSATION FRAME", prompt)
        self.assertIn("active_character=Firefly", prompt)
        self.assertIn("latest explicit user message wins", prompt)

    def test_gemini_payload_includes_context_frame_in_system_instruction(self):
        frame = "ACTIVE CONVERSATION FRAME: active_character=Kafka; topic=story"
        payload = build_gemini_payload(
            "What about her story?",
            "en",
            context_frame=frame,
        )
        system_text = payload["systemInstruction"]["parts"][0]["text"]
        self.assertIn("active_character=Kafka", system_text)
        self.assertIn("topic=story", system_text)


if __name__ == "__main__":
    unittest.main()
