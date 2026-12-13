"""Unit tests for bounded, isolated conversation memory."""
import unittest

from museum.community_memory import ConversationMemory


class ConversationMemoryTests(unittest.TestCase):
    def make_memory(self, **kwargs):
        return ConversationMemory(**kwargs)

    def test_memory_is_scoped_to_exact_session_key(self):
        memory = self.make_memory()
        alice = (1, 10, 100)
        bob = (1, 10, 200)
        other_channel = (1, 11, 100)
        memory.remember_user_message(alice, 100, "Astral Geode", 1.0)
        memory.remember_user_message(bob, 200, "Kafka build", 1.1)
        memory.remember_user_message(other_channel, 100, "Pull system", 1.2)

        self.assertEqual(memory.user_history_for(alice)[0][1], "Astral Geode")
        self.assertEqual(memory.user_history_for(bob)[0][1], "Kafka build")
        self.assertEqual(memory.user_history_for(other_channel)[0][1], "Pull system")
        self.assertEqual(memory.user_history_for((2, 10, 100)), [])

    def test_idle_session_expires_and_all_related_state_is_removed(self):
        memory = self.make_memory(ttl_seconds=10)
        key = (1, 2, 3)
        memory.remember_user_message(key, 3, "topic", 1.0)
        memory.remember_dialogue(key, "topic", "answer")
        memory.mark_replied(key, 1.0)

        memory.prune(11.01)

        self.assertNotIn(key, memory.last_activity)
        self.assertNotIn(key, memory.last_reply)
        self.assertEqual(memory.user_history_for(key), [])
        self.assertEqual(memory.dialogue_for(key), [])

    def test_capacity_evicts_oldest_before_a_new_session_is_created(self):
        memory = self.make_memory(max_sessions=2)
        first, second, third = (1, 1, 1), (1, 2, 2), (1, 3, 3)
        memory.remember_user_message(first, 1, "old", 1.0)
        memory.remember_user_message(second, 2, "newer", 2.0)

        memory.history_for(third, 3.0)
        memory.remember_user_message(third, 3, "new", 3.0)

        self.assertNotIn(first, memory.last_activity)
        self.assertIn(second, memory.last_activity)
        self.assertIn(third, memory.last_activity)
        self.assertLessEqual(len(memory.last_activity), 2)

    def test_global_expiry_scan_is_amortized_but_capacity_is_always_enforced(self):
        memory = self.make_memory(max_sessions=5, ttl_seconds=10)
        stale, active = (1, 1, 1), (1, 2, 2)
        memory.remember_user_message(stale, 1, "stale", 1.0)
        memory.remember_user_message(active, 2, "active", 2.0)
        # The global prune clock was set at t=1; t=12 is still inside 30s.
        memory.history_for((1, 3, 3), 12.0)
        self.assertIn(stale, memory.last_activity)
        # A new session after the interval triggers the global TTL sweep.
        memory.history_for((1, 4, 4), 31.0)
        self.assertNotIn(stale, memory.last_activity)
        self.assertLessEqual(len(memory.last_activity), memory.max_sessions)

    def test_current_session_ttl_is_checked_even_between_global_prunes(self):
        memory = self.make_memory(ttl_seconds=10)
        key = (1, 2, 3)
        memory.remember_user_message(key, 3, "old topic", 1.0)
        memory.history_for((1, 4, 5), 2.0)
        memory.history_for(key, 12.0)
        self.assertEqual(memory.user_history_for(key), [])

    def test_message_and_dialogue_lengths_and_turn_counts_are_bounded(self):
        memory = self.make_memory(
            max_user_messages=2,
            max_dialogue_turns=2,
            max_user_chars=5,
            max_assistant_chars=7,
        )
        key = (1, 2, 3)
        for index in range(4):
            memory.remember_user_message(key, 3, "123456789", float(index + 1))
            memory.remember_dialogue(key, "123456789", "abcdefghijk")

        self.assertEqual([item[1] for item in memory.user_history_for(key)], ["12345", "12345"])
        turns = memory.dialogue_for(key)
        self.assertEqual(len(turns), 2)
        self.assertTrue(all(user == "12345" and len(answer) == 7 for user, answer in turns))

    def test_clear_forgets_only_the_requested_session(self):
        memory = self.make_memory()
        first, second = (1, 2, 3), (1, 2, 4)
        for key, user in ((first, 3), (second, 4)):
            memory.remember_user_message(key, user, "topic", 1.0)
            memory.remember_dialogue(key, "topic", "answer")
            memory.mark_replied(key, 1.0)

        memory.clear(first)

        self.assertEqual(memory.user_history_for(first), [])
        self.assertEqual(memory.dialogue_for(first), [])
        self.assertNotIn(first, memory.last_reply)
        self.assertIn(second, memory.last_activity)
        self.assertEqual(memory.stats()["sessions"], 1)

    def test_context_snapshot_is_detached_bounded_and_session_scoped(self):
        memory = self.make_memory(max_user_messages=1, max_dialogue_turns=1)
        first, second = (1, 2, 3), (1, 2, 4)
        memory.remember_user_message(first, 3, "first topic", 1.0)
        memory.remember_dialogue(first, "first topic", "verified answer")
        memory.remember_user_message(second, 4, "other topic", 1.1)

        snapshot = memory.context_snapshot(first)
        self.assertEqual(snapshot["user_messages"][0][1], "first topic")
        self.assertEqual(snapshot["dialogue_turns"], [("first topic", "verified answer")])
        snapshot["user_messages"].clear()
        self.assertEqual(memory.user_history_for(first)[0][1], "first topic")
        self.assertEqual(memory.context_snapshot(second)["dialogue_turns"], [])

    def test_high_churn_never_exceeds_session_or_history_caps(self):
        memory = self.make_memory(max_sessions=128, max_user_messages=4, max_dialogue_turns=3)
        for index in range(5000):
            key = (index % 4, index % 16, index)
            memory.remember_user_message(key, index, "topic " + str(index), float(index + 1))
            memory.remember_dialogue(key, "topic " + str(index), "answer " + str(index))
        stats = memory.stats()
        self.assertLessEqual(stats["sessions"], 128)
        self.assertLessEqual(stats["user_messages"], 128 * 4)
        self.assertLessEqual(stats["dialogue_turns"], 128 * 3)
        self.assertEqual(len(memory.last_activity), stats["sessions"])
        self.assertEqual(len(memory.history), stats["sessions"])

    def test_memory_stats_never_include_message_contents(self):
        memory = self.make_memory()
        memory.remember_user_message((1, 2, 3), 3, "private phrase", 1.0)
        stats = memory.stats()
        self.assertEqual(stats["sessions"], 1)
        self.assertNotIn("private phrase", repr(stats))


if __name__ == "__main__":
    unittest.main()
