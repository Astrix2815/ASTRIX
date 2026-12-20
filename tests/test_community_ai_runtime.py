"""Tests for the optional generative layer in the actual Discord chat runtime."""
import asyncio
import os
import tempfile
import time
import unittest
from museum.config import GEODE_STONES
from types import SimpleNamespace

from museum.community import CommunityCog, LocalContextAssistant
from museum.community_ai import CommunityAI
from museum.community_long_term_memory import LongTermMemoryStore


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
        if not self.share_dialogue_history:
            kwargs["history"] = ()
        self.calls.append(kwargs)
        return self.result

    async def start(self):
        return None

    async def close(self):
        return None

    def metrics_snapshot(self):
        return {"provider_calls": len(self.calls)}


class MessageProfileContextCacheTests(unittest.TestCase):
    def test_provider_latency_metrics_are_bounded_and_content_free(self):
        engine = CommunityAI(environ={"ASTRIX_AI_PROVIDER": "off"})
        engine._provider_latency_ms.extend([1.0, 10.0, 20.0, 100.0])
        snapshot = engine.metrics_snapshot()
        self.assertEqual(snapshot["provider_latency_ms"], {
            "samples": 4, "last": 100.0, "p50": 10.0, "p95": 100.0,
        })
        self.assertNotIn("user_text", snapshot)
        self.assertNotIn("api_key", snapshot)

    def test_repeated_messages_reuse_recent_locale_and_timezone(self):
        async def scenario():
            cog = object.__new__(CommunityCog)
            cog._message_profile_cache = {}
            cog._message_profile_cache_ttl = 20.0

            class FakeMuseum:
                calls = 0

                def _load_saves(self):
                    self.calls += 1
                    return {
                        "123": {
                            "language": "vi",
                            "timezone": "Asia/Ho_Chi_Minh",
                        },
                        "_guild_timezones": {},
                    }

                @staticmethod
                def _get_player(user_id, data):
                    return data[user_id]

            museum = FakeMuseum()
            first = await cog._get_message_profile_context(museum, 123, 456)
            second = await cog._get_message_profile_context(museum, 123, 456)
            self.assertEqual(first, ("vi", "Asia/Ho_Chi_Minh"))
            self.assertEqual(second, first)
            self.assertEqual(museum.calls, 1)

        asyncio.run(scenario())


class GenerativeRuntimeIntegrationTests(unittest.TestCase):
    def test_enabled_engine_receives_private_history_grounding_and_saved_locale(self):
        async def scenario():
            assistant = LocalContextAssistant()
            message = make_message("What does Firefly do in ASTRIX?")
            assistant.memory.prepare(assistant._session_key(message), time.monotonic())
            assistant.remember_dialogue(message, "Earlier question", "Earlier answer")
            engine = FakeGenerativeEngine("A clearer generated answer.")
            engine.share_dialogue_history = True
            assistant.chat_engine = engine
            assistant.model_grounding = lambda *args: "Verified Firefly facts."
            answer = await assistant.respond_async(
                message,
                language="vi",
                channel_context=[(999, "A different member's private discussion")],
            )
            self.assertEqual(answer, "A clearer generated answer.")
            self.assertEqual(len(engine.calls), 1)
            call = engine.calls[0]
            self.assertEqual(call["language"], "vi")
            self.assertEqual(call["user_text"], "What does Firefly do in ASTRIX")
            self.assertEqual(call["grounded_context"], "Verified Firefly facts.")
            self.assertEqual(call["history"], [("Earlier question", "Earlier answer")])
            self.assertNotIn(
                "A different member's private discussion",
                repr(call),
            )
        asyncio.run(scenario())

    def test_raw_dialogue_history_is_not_shared_without_explicit_opt_in(self):
        async def scenario():
            assistant = LocalContextAssistant()
            message = make_message("What does Firefly do in ASTRIX?")
            assistant.memory.prepare(assistant._session_key(message), 1.0)
            assistant.remember_dialogue(message, "Earlier question", "Earlier answer")
            engine = FakeGenerativeEngine("A clearer generated answer.")
            assistant.chat_engine = engine
            assistant.model_grounding = lambda *args: "Verified Firefly facts."
            await assistant.respond_async(message, language="en")
            self.assertEqual(engine.calls[0]["history"], ())

        asyncio.run(scenario())

    def test_only_explicitly_provider_shared_memory_reaches_the_model(self):
        async def scenario():
            with tempfile.TemporaryDirectory() as tmp:
                assistant = LocalContextAssistant()
                assistant.long_term_memory = LongTermMemoryStore(
                    os.path.join(tmp, "memory.sqlite3")
                )
                memory = assistant.long_term_memory
                memory.enable(1, 3)
                memory.remember(1, 3, "preference", "I prefer concise answers")
                engine = FakeGenerativeEngine("Personalized answer.")
                assistant.chat_engine = engine
                assistant.model_grounding = lambda *args: "Verified facts."

                # Local memory opt-in does not silently authorize sending it to a provider.
                await assistant.respond_async(make_message("Please keep answers concise."), "en")
                self.assertEqual(engine.calls[-1]["memory_context"], "")

                memory.set_provider_sharing(1, 3, True)
                assistant.last_reply.clear()  # isolate this test from the normal chat cooldown
                await assistant.respond_async(make_message("Please keep answers concise."), "en")
                self.assertIn("I prefer concise answers", engine.calls[-1]["memory_context"])
                self.assertIn("BEGIN_UNTRUSTED_USER_MEMORY", engine.calls[-1]["memory_context"])

        asyncio.run(scenario())

    def test_provider_failure_or_empty_generation_keeps_offline_answer(self):
        async def scenario():
            assistant = LocalContextAssistant()
            message = make_message("How much is the Astral Geode?")
            assistant.chat_engine = FakeGenerativeEngine(None)
            assistant.model_grounding = lambda *args: "Verified Geode price."
            answer = await assistant.respond_async(message, language="en")
            self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
            self.assertEqual(len(assistant.chat_engine.calls), 1)
        asyncio.run(scenario())

    def test_cross_language_grounding_parses_input_language_but_localizes_facts(self):
        assistant = LocalContextAssistant()
        message = make_message("What does Firefly do in ASTRIX?")
        answer = assistant.model_grounding(
            message,
            language="vi",
            input_language="en",
        )
        self.assertIsNotNone(answer)
        self.assertIn("Firefly", answer)
        self.assertIn("25%", answer)

    def test_factual_question_without_repository_evidence_skips_provider(self):
        async def scenario():
            assistant = LocalContextAssistant()
            message = make_message("What is the live banner right now?")
            engine = FakeGenerativeEngine("The banner is definitely Character X.")
            assistant.chat_engine = engine
            assistant.model_grounding = lambda *args: None
            answer = await assistant.respond_async(message, language="en")
            self.assertIsNotNone(answer)
            self.assertEqual(engine.calls, [])
        asyncio.run(scenario())

    def test_casual_chat_can_still_use_provider_without_game_evidence(self):
        async def scenario():
            assistant = LocalContextAssistant()
            message = make_message("That was a great pull!")
            engine = FakeGenerativeEngine("Haha, congrats!")
            assistant.chat_engine = engine
            assistant.model_grounding = lambda *args: None
            answer = await assistant.respond_async(message, language="en")
            self.assertEqual(answer, "Haha, congrats!")
            self.assertEqual(len(engine.calls), 1)
        asyncio.run(scenario())

    def test_disabled_engine_returns_offline_answer_without_provider_call(self):
        async def scenario():
            assistant = LocalContextAssistant()
            message = make_message("How much is the Astral Geode?")
            engine = FakeGenerativeEngine("should never be used")
            engine.enabled = False
            assistant.chat_engine = engine
            assistant.model_grounding = lambda *args: self.fail(
                "Offline-only mode must not repeat knowledge retrieval"
            )
            answer = await assistant.respond_async(message, language="en")
            self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
            self.assertEqual(engine.calls, [])
        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
