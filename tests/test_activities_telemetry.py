import unittest

from museum.activities_telemetry import (
    EVENT_LIMIT,
    record_activity_event,
    telemetry_summary,
)


class ActivitiesTelemetryTests(unittest.TestCase):
    def test_completed_run_records_duration_score_reward_and_phone_mode(self):
        player = {}
        record_activity_event(
            player, "started", "memory", difficulty="hard",
            phone_mode=True, reward_eligible=True, now=100.0,
        )
        duration = record_activity_event(
            player, "completed", "memory", success=True,
            score=27, reward=27, now=112.5,
        )
        stats = player["astral_activity_telemetry"]["games"]["memory"]
        self.assertEqual(duration, 12500)
        self.assertEqual(stats["starts"], 1)
        self.assertEqual(stats["completed"], 1)
        self.assertEqual(stats["successes"], 1)
        self.assertEqual(stats["score_total"], 27)
        self.assertEqual(stats["reward_total"], 27)
        self.assertEqual(stats["duration_ms_total"], 12500)
        self.assertEqual(stats["phone_starts"], 1)
        self.assertEqual(stats["phone_completed"], 1)
        self.assertEqual(stats["difficulty_counts"]["hard"], 1)
        self.assertNotIn("memory", player["astral_activity_sessions"])

    def test_abandonment_is_only_counted_for_an_active_session(self):
        player = {}
        self.assertEqual(record_activity_event(player, "abandoned", "cipher", now=10), 0)
        record_activity_event(
            player, "started", "cipher", difficulty="medium",
            phone_mode=False, reward_eligible=True, now=20,
        )
        duration = record_activity_event(player, "abandoned", "cipher", now=24)
        stats = player["astral_activity_telemetry"]["games"]["cipher"]
        self.assertEqual(duration, 4000)
        self.assertEqual(stats["abandoned"], 1)
        self.assertEqual(stats["pc_starts"], 1)
        self.assertEqual(stats["duration_ms_total"], 0)
        self.assertEqual(stats["abandoned_duration_ms_total"], 4000)
        self.assertNotIn("cipher", player["astral_activity_sessions"])

    def test_resume_events_are_counted_without_resetting_the_original_session_clock(self):
        player = {}
        record_activity_event(
            player, "started", "raid", difficulty="master",
            phone_mode=True, reward_eligible=True, now=100,
        )
        first_resume = record_activity_event(
            player, "resumed", "raid", difficulty="master",
            phone_mode=False, reward_eligible=True, now=140,
        )
        second_resume = record_activity_event(
            player, "resumed", "raid", difficulty="master",
            phone_mode=False, reward_eligible=True, now=160,
        )
        duration = record_activity_event(
            player, "completed", "raid", success=True,
            score=50, reward=50, now=200,
        )

        stats = player["astral_activity_telemetry"]["games"]["raid"]
        master = stats["difficulty_stats"]["master"]
        self.assertEqual(first_resume, 40_000)
        self.assertEqual(second_resume, 60_000)
        self.assertEqual(duration, 100_000)
        self.assertEqual(stats["starts"], 1)
        self.assertEqual(stats["resumes"], 2)
        self.assertEqual(master["starts"], 1)
        self.assertEqual(master["resumes"], 2)
        self.assertEqual(master["completed"], 1)
        self.assertEqual(stats["duration_ms_total"], 100_000)
        self.assertEqual(
            [event["event"] for event in player["astral_activity_telemetry"]["events"]],
            ["started", "resumed", "resumed", "completed"],
        )

    def test_resume_without_legacy_telemetry_initializes_a_safe_clock(self):
        player = {}
        duration = record_activity_event(
            player, "resumed", "memory", difficulty="expert",
            phone_mode=True, reward_eligible=True, now=500,
        )
        stats = player["astral_activity_telemetry"]["games"]["memory"]

        self.assertEqual(duration, 0)
        self.assertEqual(stats["starts"], 0)
        self.assertEqual(stats["resumes"], 1)
        self.assertEqual(stats["difficulty_stats"]["expert"]["resumes"], 1)
        self.assertEqual(
            player["astral_activity_sessions"]["memory"]["started_at"],
            500,
        )

    def test_telemetry_summary_includes_resume_totals(self):
        player = {}
        record_activity_event(
            player, "started", "cipher", difficulty="impossible", now=10,
        )
        record_activity_event(
            player, "resumed", "cipher", difficulty="impossible", now=12,
        )
        summary = telemetry_summary([player])["cipher"]

        self.assertEqual(summary["starts"], 1)
        self.assertEqual(summary["resumes"], 1)
        self.assertEqual(summary["difficulty_stats"]["impossible"]["resumes"], 1)

    def test_replay_and_practice_completion_do_not_create_rewards(self):
        player = {}
        record_activity_event(player, "replay", "raid", difficulty="easy", now=1)
        record_activity_event(
            player, "started", "raid", difficulty="easy",
            phone_mode=False, reward_eligible=False, now=2,
        )
        record_activity_event(
            player, "completed", "raid", success=False,
            score=0, reward=0, now=8,
        )
        stats = player["astral_activity_telemetry"]["games"]["raid"]
        self.assertEqual(stats["replays"], 1)
        self.assertEqual(stats["completed"], 1)
        self.assertEqual(stats["scored_completed"], 0)
        self.assertEqual(stats["practice_completed"], 1)
        self.assertEqual(stats["reward_total"], 0)
        self.assertEqual(stats["score_total"], 0)
        self.assertEqual(stats["score_samples"], [])

    def test_event_history_is_bounded_and_contains_no_answer_payload(self):
        player = {}
        for index in range(EVENT_LIMIT + 20):
            record_activity_event(
                player, "started", "expedition", difficulty="hard",
                phone_mode=bool(index % 2), now=float(index),
            )
        events = player["astral_activity_telemetry"]["events"]
        self.assertEqual(len(events), EVENT_LIMIT)
        self.assertTrue(all("answer" not in event for event in events))
        self.assertTrue(all("message" not in event for event in events))

    def test_timeout_is_counted_as_abandonment_and_separates_duration(self):
        player = {}
        record_activity_event(
            player, "started", "expedition", difficulty="impossible",
            phone_mode=True, reward_eligible=True, now=50,
        )
        duration = record_activity_event(player, "timeout", "expedition", now=62)
        stats = player["astral_activity_telemetry"]["games"]["expedition"]
        self.assertEqual(duration, 12000)
        self.assertEqual(stats["abandoned"], 1)
        self.assertEqual(stats["timeouts"], 1)
        self.assertEqual(stats["abandoned_duration_ms_total"], 12000)
        self.assertEqual(stats["duration_ms_total"], 0)

    def test_error_closes_active_session_and_tracks_failed_duration(self):
        player = {}
        record_activity_event(
            player, "started", "cipher", difficulty="hard",
            phone_mode=True, reward_eligible=True, now=100,
        )
        duration = record_activity_event(player, "error", "cipher", now=107)
        stats = player["astral_activity_telemetry"]["games"]["cipher"]
        self.assertEqual(duration, 7000)
        self.assertEqual(stats["errors"], 1)
        self.assertEqual(stats["abandoned"], 1)
        self.assertEqual(stats["abandoned_duration_ms_total"], 7000)
        self.assertNotIn("cipher", player["astral_activity_sessions"])

    def test_legacy_partial_difficulty_counts_are_migrated_safely(self):
        player = {
            "astral_activity_telemetry": {
                "version": 1,
                "games": {"memory": {"difficulty_counts": {"easy": 3}}},
                "events": [],
            }
        }
        record_activity_event(
            player, "started", "memory", difficulty="impossible",
            phone_mode=False, reward_eligible=False, now=1,
        )
        counts = player["astral_activity_telemetry"]["games"]["memory"]["difficulty_counts"]
        self.assertEqual(counts, {"easy": 3, "medium": 0, "hard": 0, "impossible": 1, "initiate": 0, "adept": 0, "expert": 0, "master": 0, "nightmare": 0})

    def test_summary_aggregates_across_players(self):
        players = []
        for phone_mode in (True, False):
            player = {}
            record_activity_event(
                player, "started", "memory", difficulty="medium",
                phone_mode=phone_mode, reward_eligible=True, now=100,
            )
            record_activity_event(
                player, "completed", "memory", success=True,
                score=15, reward=15, now=105,
            )
            players.append(player)
        summary = telemetry_summary(players)["memory"]
        self.assertEqual(summary["starts"], 2)
        self.assertEqual(summary["completed"], 2)
        self.assertEqual(summary["phone_starts"], 1)
        self.assertEqual(summary["pc_starts"], 1)
        self.assertEqual(summary["score_total"], 30)
        self.assertEqual(summary["difficulty_counts"]["medium"], 2)
        self.assertEqual(summary["score_samples"], [15, 15])


    def test_difficulty_metrics_follow_the_started_tier_and_track_win_rate_and_time(self):
        player = {}
        record_activity_event(
            player, "started", "cipher", difficulty="hard",
            phone_mode=True, reward_eligible=True, now=100,
        )
        record_activity_event(
            player, "completed", "cipher", difficulty="easy",
            success=True, score=30, reward=30, now=130,
        )

        stats = player["astral_activity_telemetry"]["games"]["cipher"]
        hard = stats["difficulty_stats"]["hard"]
        self.assertEqual(hard["starts"], 1)
        self.assertEqual(hard["completed"], 1)
        self.assertEqual(hard["successes"], 1)
        self.assertEqual(hard["scored_completed"], 1)
        self.assertEqual(hard["score_total"], 30)
        self.assertEqual(hard["reward_total"], 30)
        self.assertEqual(hard["duration_ms_total"], 30000)
        self.assertEqual(stats["difficulty_stats"]["easy"]["completed"], 0)

    def test_practice_completions_count_toward_win_rate_but_not_rewards(self):
        player = {}
        record_activity_event(
            player, "completed", "memory", difficulty="impossible",
            success=True, score=0, reward=0, now=200,
        )
        tier = player["astral_activity_telemetry"]["games"]["memory"]["difficulty_stats"]["impossible"]
        self.assertEqual(tier["completed"], 1)
        self.assertEqual(tier["successes"], 1)
        self.assertEqual(tier["practice_completed"], 1)
        self.assertEqual(tier["scored_completed"], 0)
        self.assertEqual(tier["score_total"], 0)
        self.assertEqual(tier["reward_total"], 0)

    def test_timeout_and_abandonment_metrics_are_attributed_to_each_tier(self):
        player = {}
        record_activity_event(player, "started", "raid", difficulty="medium", now=10)
        record_activity_event(player, "timeout", "raid", now=25)
        record_activity_event(player, "started", "raid", difficulty="impossible", now=30)
        record_activity_event(player, "abandoned", "raid", now=50)

        tiers = player["astral_activity_telemetry"]["games"]["raid"]["difficulty_stats"]
        self.assertEqual(tiers["medium"]["timeouts"], 1)
        self.assertEqual(tiers["medium"]["abandoned"], 1)
        self.assertEqual(tiers["medium"]["abandoned_duration_ms_total"], 15000)
        self.assertEqual(tiers["impossible"]["abandoned"], 1)
        self.assertEqual(tiers["impossible"]["abandoned_duration_ms_total"], 20000)

    def test_malformed_legacy_counters_do_not_break_recording_or_owner_summary(self):
        player = {
            "astral_activity_telemetry": {
                "version": 1,
                "games": {
                    "memory": {
                        "starts": "not-a-number",
                        "score_total": None,
                        "score_samples": "corrupt",
                        "difficulty_counts": {"hard": "bad"},
                        "difficulty_stats": {
                            "hard": {"starts": "bad", "completed": None},
                        },
                    },
                },
                "events": [],
            },
        }

        record_activity_event(
            player, "started", "memory", difficulty="hard",
            reward_eligible=True, now=10,
        )
        record_activity_event(
            player, "completed", "memory", success=True,
            score=12, reward=12, now=15,
        )
        summary = telemetry_summary([player])["memory"]

        self.assertEqual(summary["starts"], 1)
        self.assertEqual(summary["completed"], 1)
        self.assertEqual(summary["score_total"], 12)
        self.assertEqual(summary["difficulty_counts"]["hard"], 1)
        self.assertEqual(summary["difficulty_stats"]["hard"]["starts"], 1)
        self.assertEqual(summary["difficulty_stats"]["hard"]["completed"], 1)
        self.assertEqual(summary["score_samples"], [12])

    def test_owner_summary_ignores_malformed_legacy_values(self):
        player = {
            "astral_activity_telemetry": {
                "version": 1,
                "games": {
                    "cipher": {
                        "completed": "broken",
                        "difficulty_counts": {"easy": "broken"},
                        "difficulty_stats": {"easy": {"successes": object()}},
                        "score_samples": [10, "bad", None],
                    },
                },
                "events": [],
            },
        }
        summary = telemetry_summary([player])["cipher"]
        self.assertEqual(summary["completed"], 0)
        self.assertEqual(summary["difficulty_counts"]["easy"], 0)
        self.assertEqual(summary["difficulty_stats"]["easy"]["successes"], 0)
        self.assertEqual(summary["score_samples"], [10, 0, 0])

    def test_invalid_score_reward_and_nonfinite_timestamps_are_safe(self):
        player = {}
        record_activity_event(
            player, "started", "memory", difficulty="hard",
            reward_eligible=True, now=float("nan"),
        )
        duration = record_activity_event(
            player, "completed", "memory", success=True,
            score=object(), reward="not-a-number", now=float("inf"),
        )
        stats = player["astral_activity_telemetry"]["games"]["memory"]
        self.assertGreaterEqual(duration, 0)
        self.assertEqual(stats["score_total"], 0)
        self.assertEqual(stats["reward_total"], 0)
        self.assertEqual(stats["score_samples"], [0])
        self.assertEqual(player["astral_activity_telemetry"]["events"][-1]["score"], 0)
        self.assertEqual(player["astral_activity_telemetry"]["events"][-1]["reward"], 0)

    def test_stale_session_duration_is_bounded(self):
        player = {}
        record_activity_event(
            player, "started", "expedition", difficulty="impossible", now=1,
        )
        duration = record_activity_event(
            player, "completed", "expedition", success=False, now=10**12,
        )
        self.assertEqual(duration, 30 * 24 * 60 * 60 * 1000)

    def test_summary_merges_difficulty_metrics_and_migrates_legacy_stats(self):
        players = []
        for success, started_at, finished_at in ((False, 1, 6), (True, 10, 20)):
            player = {}
            record_activity_event(
                player, "started", "expedition", difficulty="easy", now=started_at,
            )
            record_activity_event(
                player, "completed", "expedition", success=success, now=finished_at,
            )
            players.append(player)
        players.append({
            "astral_activity_telemetry": {
                "version": 1,
                "games": {"expedition": {"starts": 3, "completed": 2}},
                "events": [],
            },
        })

        summary = telemetry_summary(players)["expedition"]
        easy = summary["difficulty_stats"]["easy"]
        self.assertEqual(easy["starts"], 2)
        self.assertEqual(easy["completed"], 2)
        self.assertEqual(easy["successes"], 1)
        self.assertEqual(easy["duration_ms_total"], 15000)
        self.assertEqual(summary["starts"], 5)
        self.assertEqual(summary["completed"], 4)
        self.assertEqual(summary["difficulty_stats"]["hard"]["completed"], 0)


    def test_new_six_tier_difficulty_metrics_are_recorded_without_collapsing(self):
        player = {}
        for index, tier in enumerate(("initiate", "adept", "expert", "master", "nightmare", "impossible")):
            start = 100 + index * 20
            record_activity_event(
                player, "started", "memory",
                difficulty=tier, reward_eligible=True, now=start,
            )
            record_activity_event(
                player, "completed", "memory", difficulty=tier,
                success=True, score=10 + index, reward=10 + index, now=start + 5,
            )
        stats = player["astral_activity_telemetry"]["games"]["memory"]
        for index, tier in enumerate(("initiate", "adept", "expert", "master", "nightmare", "impossible")):
            with self.subTest(tier=tier):
                self.assertEqual(stats["difficulty_stats"][tier]["starts"], 1)
                self.assertEqual(stats["difficulty_stats"][tier]["completed"], 1)
                self.assertEqual(stats["difficulty_stats"][tier]["successes"], 1)
                self.assertEqual(stats["difficulty_stats"][tier]["score_total"], 10 + index)


if __name__ == "__main__":
    unittest.main()
