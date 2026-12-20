"""Tests for bounded, privacy-safe community assistant metrics."""
import threading
import unittest

from museum.community_metrics import AssistantMetrics


class AssistantMetricsTests(unittest.TestCase):
    def test_snapshot_contains_only_aggregate_diagnostics(self):
        metrics = AssistantMetrics()
        metrics.record("answered", elapsed_seconds=0.123, response_chars=420)
        metrics.record("cooldown", elapsed_seconds=0.001)
        snapshot = metrics.snapshot(
            memory={"sessions": 2, "user_messages": 3, "dialogue_turns": 2},
            character_cache={"hits": 8, "misses": 1, "size": 1, "max_size": 1},
        )
        self.assertEqual(snapshot["requests"], 2)
        self.assertEqual(snapshot["outcomes"], {"answered": 1, "cooldown": 1})
        self.assertEqual(snapshot["max_response_chars"], 420)
        self.assertNotIn("private phrase", repr(snapshot))
        self.assertNotIn("user_id", repr(snapshot))
        self.assertNotIn("guild_id", repr(snapshot))

    def test_unknown_outcomes_are_collapsed_and_latency_is_bounded(self):
        metrics = AssistantMetrics()
        metrics.record("private text must not become a label", elapsed_seconds=99)
        snapshot = metrics.snapshot()
        self.assertEqual(snapshot["outcomes"], {"other": 1})
        self.assertEqual(snapshot["latency_buckets"], {"gt_5s": 1})

    def test_concurrent_records_are_not_lost(self):
        metrics = AssistantMetrics()
        workers = [
            threading.Thread(
                target=lambda: [metrics.record("answered", elapsed_seconds=0.02) for _ in range(250)]
            )
            for _ in range(8)
        ]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()
        snapshot = metrics.snapshot()
        self.assertEqual(snapshot["requests"], 2000)
        self.assertEqual(snapshot["outcomes"]["answered"], 2000)
        self.assertEqual(sum(snapshot["latency_buckets"].values()), 2000)


    def test_stage_latency_metrics_are_bounded_and_content_free(self):
        metrics = AssistantMetrics()
        metrics.record_stage("context_build", elapsed_seconds=0.012)
        metrics.record_stage("context_build", elapsed_seconds=0.024)
        metrics.record_stage("user_text_secret", elapsed_seconds=99)
        snapshot = metrics.snapshot()
        self.assertEqual(snapshot["stage_latency_ms"]["context_build"]["samples"], 2)
        self.assertEqual(snapshot["stage_latency_ms"]["context_build"]["p50"], 12.0)
        self.assertNotIn("user_text_secret", repr(snapshot))
        self.assertNotIn("private phrase", repr(snapshot))

if __name__ == "__main__":
    unittest.main()
