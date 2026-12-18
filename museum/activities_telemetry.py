"""Bounded, privacy-conscious telemetry for Astral Activities.

Only aggregate counters and a short rolling event window are stored in the
player save. No message contents, answers, channel names or guild identifiers
are recorded.
"""
from __future__ import annotations

import math
import time

EVENT_LIMIT = 100
SCORE_SAMPLE_LIMIT = 50
VALID_GAMES = {"memory", "cipher", "expedition", "raid"}
DIFFICULTY_TIERS = ("easy", "medium", "hard", "impossible", "initiate", "adept", "expert", "master", "nightmare")
_TIER_COUNTERS = (
    "starts", "resumes", "completed", "successes", "scored_completed",
    "practice_completed", "abandoned", "timeouts", "replays", "errors",
    "score_total", "reward_total", "duration_ms_total",
    "abandoned_duration_ms_total",
)


def _telemetry(player):
    value = player.get("astral_activity_telemetry")
    if not isinstance(value, dict) or value.get("version") != 1:
        value = {"version": 1, "games": {}, "events": []}
        player["astral_activity_telemetry"] = value
    if not isinstance(value.get("games"), dict):
        value["games"] = {}
    if not isinstance(value.get("events"), list):
        value["events"] = []
    return value


def _safe_nonnegative_int(value):
    """Read persisted counters defensively; malformed legacy data must not break reports."""
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError, OverflowError):
        return 0


def _new_tier_stats():
    return {key: 0 for key in _TIER_COUNTERS}


def _game_stats(telemetry, game):
    games = telemetry["games"]
    stats = games.get(game)
    if not isinstance(stats, dict):
        stats = {
            "starts": 0, "resumes": 0, "completed": 0, "scored_completed": 0, "practice_completed": 0,
            "abandoned": 0, "timeouts": 0, "replays": 0,
            "successes": 0, "errors": 0, "score_total": 0, "reward_total": 0,
            "duration_ms_total": 0, "abandoned_duration_ms_total": 0, "phone_starts": 0, "pc_starts": 0,
            "phone_completed": 0, "pc_completed": 0, "score_samples": [],
        }
        games[game] = stats
    samples = stats.get("score_samples")
    if not isinstance(samples, list):
        samples = []
    stats["score_samples"] = [
        _safe_nonnegative_int(value) for value in samples[-SCORE_SAMPLE_LIMIT:]
    ]
    for key in (
        "starts", "resumes", "completed", "scored_completed", "practice_completed",
        "abandoned", "timeouts", "replays", "successes", "errors",
        "score_total", "reward_total", "duration_ms_total",
        "abandoned_duration_ms_total", "phone_starts", "pc_starts",
        "phone_completed", "pc_completed",
    ):
        stats[key] = _safe_nonnegative_int(stats.get(key, 0))
    if not isinstance(stats.get("difficulty_counts"), dict):
        stats["difficulty_counts"] = {}
    for tier in DIFFICULTY_TIERS:
        stats["difficulty_counts"][tier] = _safe_nonnegative_int(
            stats["difficulty_counts"].get(tier, 0)
        )
    if not isinstance(stats.get("difficulty_stats"), dict):
        stats["difficulty_stats"] = {}
    for tier in DIFFICULTY_TIERS:
        existing = stats["difficulty_stats"].get(tier)
        if not isinstance(existing, dict):
            existing = _new_tier_stats()
            stats["difficulty_stats"][tier] = existing
        for counter in _TIER_COUNTERS:
            existing[counter] = _safe_nonnegative_int(existing.get(counter, 0))
    return stats


def _append_event(telemetry, event):
    telemetry["events"].append(event)
    del telemetry["events"][:-EVENT_LIMIT]


def record_activity_event(
    player, event, game, *, difficulty="medium", phone_mode=False,
    reward_eligible=False, success=False, score=0, reward=0, now=None,
):
    """Record one activity lifecycle event and return its measured duration."""
    if not isinstance(player, dict) or game not in VALID_GAMES:
        return 0
    if event not in {"started", "resumed", "replay", "completed", "abandoned", "timeout", "error"}:
        return 0

    telemetry = _telemetry(player)
    stats = _game_stats(telemetry, game)
    sessions = player.setdefault("astral_activity_sessions", {})
    if not isinstance(sessions, dict):
        sessions = {}
        player["astral_activity_sessions"] = sessions
    try:
        timestamp = float(time.time() if now is None else now)
        if not math.isfinite(timestamp):
            timestamp = time.time()
    except (TypeError, ValueError, OverflowError):
        timestamp = time.time()
    session = sessions.get(game) if isinstance(sessions.get(game), dict) else {}
    mode = bool(session.get("phone_mode", phone_mode))
    tier = str(session.get("difficulty") or difficulty or "medium").lower()
    if tier not in DIFFICULTY_TIERS:
        tier = "medium"
    try:
        started_at = float(session.get("started_at", timestamp))
        if not math.isfinite(started_at):
            started_at = timestamp
    except (TypeError, ValueError, OverflowError):
        started_at = timestamp
    # Bound corrupted or stale sessions so telemetry cannot overflow on conversion.
    elapsed_seconds = min(30 * 24 * 60 * 60, max(0.0, timestamp - started_at))
    duration_ms = int(elapsed_seconds * 1000)
    score_value = _safe_nonnegative_int(score)
    reward_value = _safe_nonnegative_int(reward)
    tier_stats = stats["difficulty_stats"][tier]

    if event == "started":
        mode = bool(phone_mode)
        tier = str(difficulty or "medium").lower()
        if tier not in DIFFICULTY_TIERS:
            tier = "medium"
        tier_stats = stats["difficulty_stats"][tier]
        sessions[game] = {
            "started_at": timestamp,
            "difficulty": tier,
            "phone_mode": mode,
            "reward_eligible": bool(reward_eligible),
        }
        stats["starts"] = int(stats.get("starts", 0)) + 1
        stats["difficulty_counts"][tier] = int(stats["difficulty_counts"].get(tier, 0)) + 1
        tier_stats["starts"] += 1
        stats["phone_starts" if phone_mode else "pc_starts"] = int(
            stats.get("phone_starts" if phone_mode else "pc_starts", 0)
        ) + 1
    elif event == "resumed":
        if not isinstance(sessions.get(game), dict):
            # A valid checkpoint can outlive older telemetry records. Start a
            # bounded session clock at the first observable resume in that case.
            sessions[game] = {
                "started_at": timestamp,
                "difficulty": tier,
                "phone_mode": bool(phone_mode),
                "reward_eligible": bool(reward_eligible),
            }
            session = sessions[game]
            mode = bool(session.get("phone_mode", phone_mode))
            tier = str(session.get("difficulty") or tier).lower()
            if tier not in DIFFICULTY_TIERS:
                tier = "medium"
            tier_stats = stats["difficulty_stats"][tier]
        stats["resumes"] = int(stats.get("resumes", 0)) + 1
        tier_stats["resumes"] += 1
    elif event == "replay":
        stats["replays"] = int(stats.get("replays", 0)) + 1
        tier_stats["replays"] += 1
    elif event == "completed":
        eligible = bool(reward_eligible or session.get("reward_eligible", False))
        sessions.pop(game, None)
        stats["completed"] = int(stats.get("completed", 0)) + 1
        stats["scored_completed" if eligible else "practice_completed"] = int(
            stats.get("scored_completed" if eligible else "practice_completed", 0)
        ) + 1
        stats["successes"] = int(stats.get("successes", 0)) + int(bool(success))
        tier_stats["completed"] += 1
        tier_stats["successes"] += int(bool(success))
        tier_stats["scored_completed" if eligible else "practice_completed"] += 1
        if eligible:
            awarded_score = score_value
            awarded_reward = reward_value
            stats["score_total"] = int(stats.get("score_total", 0)) + awarded_score
            stats["reward_total"] = int(stats.get("reward_total", 0)) + awarded_reward
            tier_stats["score_total"] += awarded_score
            tier_stats["reward_total"] += awarded_reward
        stats["duration_ms_total"] = int(stats.get("duration_ms_total", 0)) + duration_ms
        tier_stats["duration_ms_total"] += duration_ms
        stats["phone_completed" if mode else "pc_completed"] = int(
            stats.get("phone_completed" if mode else "pc_completed", 0)
        ) + 1
        if eligible:
            samples = list(stats.get("score_samples") or [])
            samples.append(score_value)
            stats["score_samples"] = samples[-SCORE_SAMPLE_LIMIT:]
    elif event in {"abandoned", "timeout"}:
        if game not in sessions:
            return 0
        sessions.pop(game, None)
        stats["abandoned"] = int(stats.get("abandoned", 0)) + 1
        tier_stats["abandoned"] += 1
        stats["abandoned_duration_ms_total"] = int(stats.get("abandoned_duration_ms_total", 0)) + duration_ms
        tier_stats["abandoned_duration_ms_total"] += duration_ms
        if event == "timeout":
            stats["timeouts"] = int(stats.get("timeouts", 0)) + 1
            tier_stats["timeouts"] += 1
    elif event == "error":
        stats["errors"] = int(stats.get("errors", 0)) + 1
        tier_stats["errors"] += 1
        if game in sessions:
            sessions.pop(game, None)
            stats["abandoned"] = int(stats.get("abandoned", 0)) + 1
            tier_stats["abandoned"] += 1
            stats["abandoned_duration_ms_total"] = int(
                stats.get("abandoned_duration_ms_total", 0)
            ) + duration_ms
            tier_stats["abandoned_duration_ms_total"] += duration_ms

    _append_event(telemetry, {
        "event": event,
        "game": game,
        "difficulty": tier,
        "phone_mode": mode,
        "reward_eligible": bool(reward_eligible or session.get("reward_eligible", False)),
        "success": bool(success) if event == "completed" else None,
        "score": score_value if event == "completed" else None,
        "reward": reward_value if event == "completed" else None,
        "duration_ms": duration_ms if event in {"completed", "abandoned", "timeout", "error"} else None,
        "at": int(timestamp),
    })
    return duration_ms


def telemetry_summary(players):
    """Aggregate per-player counters for an owner-only operations view."""
    summary = {
        game: {
            "starts": 0, "resumes": 0, "completed": 0, "scored_completed": 0, "practice_completed": 0,
            "abandoned": 0, "timeouts": 0, "replays": 0,
            "successes": 0, "errors": 0, "score_total": 0, "reward_total": 0,
            "duration_ms_total": 0, "abandoned_duration_ms_total": 0, "phone_starts": 0, "pc_starts": 0,
            "phone_completed": 0, "pc_completed": 0,
            "difficulty_counts": {tier: 0 for tier in DIFFICULTY_TIERS},
            "difficulty_stats": {tier: _new_tier_stats() for tier in DIFFICULTY_TIERS},
            "score_samples": [],
        }
        for game in VALID_GAMES
    }
    for player in players:
        if not isinstance(player, dict):
            continue
        telemetry = player.get("astral_activity_telemetry")
        games = telemetry.get("games") if isinstance(telemetry, dict) else None
        if not isinstance(games, dict):
            continue
        for game in VALID_GAMES:
            source = games.get(game)
            if not isinstance(source, dict):
                continue
            for key in summary[game]:
                if key == "difficulty_counts":
                    counts = source.get(key) if isinstance(source.get(key), dict) else {}
                    for tier in DIFFICULTY_TIERS:
                        summary[game][key][tier] += _safe_nonnegative_int(counts.get(tier, 0))
                elif key == "difficulty_stats":
                    tier_data = source.get(key) if isinstance(source.get(key), dict) else {}
                    for tier in DIFFICULTY_TIERS:
                        source_tier = tier_data.get(tier) if isinstance(tier_data.get(tier), dict) else {}
                        for counter in _TIER_COUNTERS:
                            summary[game][key][tier][counter] += _safe_nonnegative_int(
                                source_tier.get(counter, 0)
                            )
                elif key == "score_samples":
                    samples = source.get(key) if isinstance(source.get(key), list) else []
                    summary[game][key].extend(
                        _safe_nonnegative_int(value) for value in samples[-SCORE_SAMPLE_LIMIT:]
                    )
                else:
                    summary[game][key] += _safe_nonnegative_int(source.get(key, 0))
    return summary
