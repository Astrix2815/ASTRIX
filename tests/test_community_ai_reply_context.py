"""Regression tests for reply-target context in ASTRIX's conversational AI."""
import unittest
from types import SimpleNamespace

from museum.community import LocalContextAssistant, extract_reply_context


def make_message(text: str):
    return SimpleNamespace(
        content=text,
        guild=SimpleNamespace(id=1),
        channel=SimpleNamespace(id=2, name="general", parent_id=None),
        author=SimpleNamespace(id=3),
    )


class FakeGenerativeEngine:
    enabled = True

    def __init__(self, result):
        self.result = result
        self.calls = []
        self.share_dialogue_history = False

    async def reply(self, **kwargs):
        self.calls.append(kwargs)
        return self.result

    async def start(self):
        return None

    async def close(self):
        return None

    def metrics_snapshot(self):
        return {"provider_calls": len(self.calls)}


class ReferencedMessageContextTests(unittest.TestCase):
    def test_reply_context_includes_embed_text_and_image_alt_metadata(self):
        channel = SimpleNamespace(id=2)
        target = SimpleNamespace(
            content="Can someone check this item?",
            channel=channel,
            author=SimpleNamespace(id=44, bot=False),
            webhook_id=None,
            embeds=[
                SimpleNamespace(
                    title="Acheron build note",
                    description="The Light Cone being discussed is Along the Passing Shore.",
                    author=SimpleNamespace(name="Build archive"),
                    fields=[SimpleNamespace(name="Game", value="Honkai: Star Rail")],
                    image=SimpleNamespace(url="https://cdn.example.test/preview.png"),
                )
            ],
            attachments=[
                SimpleNamespace(
                    filename="weapon-preview.png",
                    content_type="image/png",
                    size=4096,
                    description="A Light Cone preview",
                )
            ],
        )
        message = SimpleNamespace(
            channel=channel,
            referenced_message=target,
            reference=None,
        )
        context = extract_reply_context(message, bot_user_id=999)
        self.assertIsNotNone(context)
        self.assertEqual(context[0], 44)
        self.assertIn("Acheron build note", context[1])
        self.assertIn("Along the Passing Shore", context[1])
        self.assertIn("weapon-preview.png", context[1])
        self.assertIn("A Light Cone preview", context[1])
        self.assertIn("pixels are not available", context[1])


class ReferencedMessageRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_short_weapon_follow_up_uses_direct_reply_target_and_skips_provider(self):
        assistant = LocalContextAssistant()
        engine = FakeGenerativeEngine("This unsupported draft must not be used.")
        assistant.chat_engine = engine
        message = make_message("Vũ khí này có ngon không?")
        reply_context = (
            999,
            "I am considering Along the Passing Shore for Acheron in Honkai Star Rail.",
        )
        answer = await assistant.respond_async(
            message,
            language="vi",
            reply_context=reply_context,
        )
        self.assertIn("Along the Passing Shore", answer)
        self.assertIn("Acheron", answer)
        self.assertIn("Astral Resonance", answer)
        self.assertEqual(engine.calls, [])

    async def test_replied_image_question_does_not_reach_text_provider(self):
        assistant = LocalContextAssistant()
        engine = FakeGenerativeEngine("I can see a dragon in the image.")
        assistant.chat_engine = engine
        message = make_message("What is this?")
        reply_context = (
            44,
            "[Image attachment: screenshot.png (image/png, 300 KB); image pixels are not available to this text-only assistant]",
        )
        answer = await assistant.respond_async(
            message,
            language="en",
            reply_context=reply_context,
        )
        self.assertIn("cannot inspect the image pixels", answer)
        self.assertEqual(engine.calls, [])


if __name__ == "__main__":
    unittest.main()
