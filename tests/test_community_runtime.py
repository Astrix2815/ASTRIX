"""Runtime safety tests for the offline community assistant."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from museum.community import LocalContextAssistant
from museum.config import GEODE_STONES


def make_message(text: str, *, guild_id=11, channel_id=22, user_id=33):
    return SimpleNamespace(
        content=text,
        guild=SimpleNamespace(id=guild_id),
        channel=SimpleNamespace(id=channel_id, name="general", parent_id=None),
        author=SimpleNamespace(id=user_id),
    )


class CommunityAssistantRuntimeTests(unittest.TestCase):

    def test_language_change_invalidates_all_cached_community_profile_locales(self):
        from museum.community import CommunityCog

        cog = CommunityCog(SimpleNamespace())
        cog._message_profile_cache = {
            (11, 33): (1.0, "vi", "Asia/Ho_Chi_Minh"),
            (12, 33): (2.0, "vi", "UTC"),
            (11, 44): (3.0, "en", "UTC"),
        }

        cog.invalidate_message_profile_context(33)

        self.assertNotIn((11, 33), cog._message_profile_cache)
        self.assertNotIn((12, 33), cog._message_profile_cache)
        self.assertIn((11, 44), cog._message_profile_cache)

    def test_runtime_assistant_has_optional_provider_disabled_without_configuration(self):
        import os
        from museum.community import CommunityCog
        with patch.dict(os.environ, {"ASTRIX_AI_PROVIDER": "off"}):
            cog = CommunityCog(SimpleNamespace())
        self.assertTrue(hasattr(cog.assistant, "chat_engine"))
        self.assertFalse(cog.assistant.chat_engine.enabled)
        self.assertIsNone(cog.assistant.chat_engine._session)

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
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins", follow_up_answer)

    def test_local_memory_preference_applies_without_provider_sharing(self):
        import os
        import tempfile
        assistant = LocalContextAssistant()
        with tempfile.TemporaryDirectory() as directory:
            from museum.community_long_term_memory import LongTermMemoryStore
            assistant.long_term_memory = LongTermMemoryStore(os.path.join(directory, "memory.sqlite3"))
            assistant.long_term_memory.enable(11, 33)
            assistant.long_term_memory.remember(11, 33, "preference", "Avoid emojis")
            result = assistant._apply_local_memory_preferences(
                make_message("hello"), "hello", "Hi there! ✦ 😊 How can I help?"
            )
            self.assertEqual(result, "Hi there! How can I help?")
            self.assertFalse(assistant.long_term_memory.status(11, 33)["provider_share"])

    def test_local_memory_does_not_apply_when_memory_is_disabled(self):
        import os
        import tempfile
        assistant = LocalContextAssistant()
        with tempfile.TemporaryDirectory() as directory:
            from museum.community_long_term_memory import LongTermMemoryStore
            assistant.long_term_memory = LongTermMemoryStore(os.path.join(directory, "memory.sqlite3"))
            assistant.long_term_memory.enable(11, 33)
            assistant.long_term_memory.remember(11, 33, "preference", "Avoid emojis")
            assistant.long_term_memory.disable(11, 33)
            original = "Hi there! ✦ 😊"
            self.assertEqual(
                assistant._apply_local_memory_preferences(make_message("hello"), "hello", original),
                original,
            )
    def test_stale_context_expires_instead_of_attaching_to_a_new_topic(self):
        assistant = LocalContextAssistant()
        with patch("museum.community.time.monotonic", return_value=0.5):
            assistant.respond(make_message("What does the Astral Geode do?"), "en")

        with patch("museum.community.time.monotonic", return_value=assistant.CONTEXT_TTL + 1.0):
            answer = assistant.respond(make_message("price?"), "en")

        self.assertNotIn(f"{GEODE_STONES['astral']['cost']:,} Coins", answer)
        self.assertEqual(len(assistant.history[(11, 22, 33)]), 1)

    def test_context_does_not_cross_user_channel_or_guild_boundaries(self):
        assistant = LocalContextAssistant()
        with patch("museum.community.time.monotonic", return_value=0.5):
            first = assistant.respond(make_message("What does the Astral Geode do?"), "en")
        self.assertIn("Astral Geode Stone", first)

        with patch("museum.community.time.monotonic", return_value=3.0):
            other_user = assistant.respond(make_message("price?", user_id=99), "en")
            other_channel = assistant.respond(make_message("price?", channel_id=23), "en")
            other_guild = assistant.respond(make_message("price?", guild_id=12), "en")

        self.assertNotIn(f"{GEODE_STONES['astral']['cost']:,} Coins", other_user)
        self.assertNotIn(f"{GEODE_STONES['astral']['cost']:,} Coins", other_channel)
        self.assertNotIn(f"{GEODE_STONES['astral']['cost']:,} Coins", other_guild)

    def test_forget_context_clears_only_the_current_session(self):
        assistant = LocalContextAssistant()
        current = make_message("What does the Astral Geode do?")
        other = make_message("What does the Astral Geode do?", user_id=44)
        with patch("museum.community.time.monotonic", return_value=0.5):
            assistant.respond(current, "en")
            assistant.respond(other, "en")
        assistant.remember_dialogue(current, "question", "answer")
        assistant.remember_dialogue(other, "question", "answer")

        assistant.forget_context(current)

        self.assertEqual(assistant.dialogue_for(current), [])
        self.assertEqual(assistant.history.get(assistant._session_key(current)), None)
        self.assertEqual(len(assistant.dialogue_for(other)), 1)
        self.assertIsNotNone(assistant.history.get(assistant._session_key(other)))

    def test_async_response_offloads_cpu_work_from_event_loop(self):
        import asyncio
        import time

        async def scenario():
            assistant = LocalContextAssistant()
            ticks = 0
            original = assistant._conversation_reply

            def slow_reply(*args, **kwargs):
                time.sleep(0.06)
                return original(*args, **kwargs)

            assistant._conversation_reply = slow_reply

            async def heartbeat():
                nonlocal ticks
                deadline = asyncio.get_running_loop().time() + 0.05
                while asyncio.get_running_loop().time() < deadline:
                    ticks += 1
                    await asyncio.sleep(0.005)

            task = asyncio.create_task(heartbeat())
            answer = await assistant.respond_async(make_message("hello"), "en")
            await task
            self.assertTrue(answer)
            self.assertGreaterEqual(ticks, 3)

        asyncio.run(scenario())

    def test_async_concurrent_requests_preserve_session_capacity_and_metrics(self):
        import asyncio

        async def scenario():
            assistant = LocalContextAssistant()
            messages = [make_message(f"hello {i}", user_id=1000 + i) for i in range(12)]
            answers = await asyncio.gather(*(assistant.respond_async(message, "en") for message in messages))
            self.assertTrue(all(answers))
            stats = assistant.operational_stats()
            self.assertEqual(stats["requests"], 12)
            self.assertEqual(stats["memory"]["sessions"], 12)

        asyncio.run(scenario())

    def test_different_sessions_can_compute_in_parallel(self):
        import asyncio
        import threading
        import time
        async def scenario():
            assistant = LocalContextAssistant()
            barrier = threading.Barrier(4, timeout=1.0)
            original = assistant._conversation_reply
            def wait(*args, **kwargs):
                barrier.wait()
                return original(*args, **kwargs)
            assistant._conversation_reply = wait
            messages = [make_message(f"hello {i}", user_id=2000+i) for i in range(4)]
            started = time.perf_counter()
            answers = await asyncio.gather(*(assistant.respond_async(msg, "en") for msg in messages))
            self.assertTrue(all(answers))
            self.assertLess(time.perf_counter()-started, 0.9)
            self.assertEqual(assistant.operational_stats()["requests"], 4)
        asyncio.run(scenario())

    def test_same_session_requests_remain_serialized(self):
        import asyncio
        import threading
        async def scenario():
            assistant = LocalContextAssistant()
            active = peak = 0
            guard = threading.Lock()
            original = assistant._conversation_reply
            def track(*args, **kwargs):
                nonlocal active, peak
                with guard:
                    active += 1
                    peak = max(peak, active)
                try: return original(*args, **kwargs)
                finally:
                    with guard: active -= 1
            assistant._conversation_reply = track
            messages = [make_message("hello", user_id=333) for _ in range(6)]
            await asyncio.gather(*(assistant.respond_async(msg, "en") for msg in messages))
            self.assertEqual(peak, 1)
        asyncio.run(scenario())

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


    def test_local_preference_formatting_uses_derived_cache(self):
        import os
        import tempfile
        from museum.community_long_term_memory import LongTermMemoryStore

        assistant = LocalContextAssistant()
        with tempfile.TemporaryDirectory() as directory:
            store = LongTermMemoryStore(os.path.join(directory, "memory.sqlite3"))
            assistant.long_term_memory = store
            store.enable(11, 33)
            store.remember(11, 33, "preference", "Avoid emojis")
            message = make_message("hello")
            original = "Hi there! ✦ 😊"
            self.assertEqual(
                assistant._apply_local_memory_preferences(message, "hello", original),
                "Hi there!",
            )
            self.assertIn("avoid_emoji", store.local_preference_concepts(11, 33))

    def test_context_frame_is_updated_incrementally_after_first_message(self):
        import time
        from unittest.mock import patch
        from museum.community_context import build_context_frame

        assistant = LocalContextAssistant()
        message = make_message("Tell me about Firefly")
        with patch("museum.community_context.build_context_frame", wraps=build_context_frame) as builder:
            first = assistant.respond(message, "en")
            self.assertTrue(first)
            assistant.remember_dialogue(message, message.content, first)
            key = assistant._session_key(message)
            assistant.last_reply[key] = time.monotonic() - assistant.COOLDOWN - 1
            followup = make_message("design?")
            second = assistant.respond(followup, "en")
            self.assertTrue(second)
            self.assertEqual(builder.call_count, 1)
            frame = assistant.memory.context_frame_for(key)
            self.assertEqual(frame.character, "Firefly")
            self.assertEqual(frame.aspect, "design")
            self.assertGreaterEqual(frame.turn_count, 2)

if __name__ == "__main__":
    unittest.main()
