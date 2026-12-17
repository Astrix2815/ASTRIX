"""Bounded, privacy-conscious telemetry for Astral Activities.

Only aggregate counters and a short rolling event window are stored in the
player save. No message contents, answers, channel names or guild identifiers
are recorded.
"""
from __future__ import annotations

import time

EVENT_LIMIT = 100
SCORE_SAMPLE_LIMIT = 50
VALID_GAMES = {"memory", "cipher", "expedition", "raid"}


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


def _game_stats(telemetry, game):
    games = telemetry["games"]
    stats = games.get(game)
    if not isinstance(stats, dict):
        stats = {
            "starts": 0, "completed": 0, "scored_completed": 0, "practice_completed": 0,
            "abandoned": 0, "timeouts": 0, "replays": 0,
            "successes": 0, "errors": 0, "score_total": 0, "reward_total": 0,
            "duration_ms_total": 0, "abandoned_duration_ms_total": 0, "phone_starts": 0, "pc_starts": 0,
            "phone_completed": 0, "pc_completed": 0, "score_samples": [],
        }
        games[game] = stats
    stats.setdefault("score_samples", [])
    if not isinstance(stats.get("difficulty_counts"), dict):
        stats["difficulty_counts"] = {}
    for tier in ("easy", "medium", "hard", "impossible"):
        stats["difficulty_counts"].setdefault(tier, 0)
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
    if event not in {"started", "replay", "completed", "abandoned", "timeout", "error"}:
        return 0

    telemetry = _telemetry(player)
    stats = _game_stats(telemetry, game)
    sessions = player.setdefault("astral_activity_sessions", {})
    if not isinstance(sessions, dict):
        sessions = {}
        player["astral_activity_sessions"] = sessions
    try:
        timestamp = float(time.time() if now is None else now)
    except (TypeError, ValueError, OverflowError):
        timestamp = time.time()
    session = sessions.get(game) if isinstance(sessions.get(game), dict) else {}
    mode = bool(session.get("phone_mode", phone_mode))
    tier = str(session.get("difficulty") or difficulty or "medium").lower()
    if tier not in {"easy", "medium", "hard", "impossible"}:
        tier = "medium"
    try:
        started_at = float(session.get("started_at", timestamp))
    except (TypeError, ValueError, OverflowError):
        started_at = timestamp
    duration_ms = max(0, int((timestamp - started_at) * 1000))

    if event == "started":
        mode = bool(phone_mode)
        tier = str(difficulty or "medium").lower()
        if tier not in {"easy", "medium", "hard", "impossible"}:
            tier = "medium"
        sessions[game] = {
            "started_at": timestamp,
            "difficulty": tier,
            "phone_mode": mode,
            "reward_eligible": bool(reward_eligible),
        }
        stats["starts"] = int(stats.get("starts", 0)) + 1
        stats["difficulty_counts"][tier] = int(stats["difficulty_counts"].get(tier, 0)) + 1
        session = sessions[game]
        stats["phone_starts" if phone_mode else "pc_starts"] = int(
            stats.get("phone_starts" if phone_mode else "pc_starts", 0)
        ) + 1
    elif event == "replay":
        stats["replays"] = int(stats.get("replays", 0)) + 1
    elif event == "completed":
        eligible = bool(reward_eligible or session.get("reward_eligible", False))
        sessions.pop(game, None)
        stats["completed"] = int(stats.get("completed", 0)) + 1
        stats["scored_completed" if eligible else "practice_completed"] = int(
            stats.get("scored_completed" if eligible else "practice_completed", 0)
        ) + 1
        stats["successes"] = int(stats.get("successes", 0)) + int(bool(success))
        if eligible:
            stats["score_total"] = int(stats.get("score_total", 0)) + max(0, int(score or 0))
            stats["reward_total"] = int(stats.get("reward_total", 0)) + max(0, int(reward or 0))
        stats["duration_ms_total"] = int(stats.get("duration_ms_total", 0)) + duration_ms
        stats["phone_completed" if mode else "pc_completed"] = int(
            stats.get("phone_completed" if mode else "pc_completed", 0)
        ) + 1
        if eligible:
            samples = list(stats.get("score_samples") or [])
            samples.append(max(0, int(score or 0)))
            stats["score_samples"] = samples[-SCORE_SAMPLE_LIMIT:]
    elif event in {"abandoned", "timeout"}:
        if game not in sessions:
            return 0
        sessions.pop(game, None)
        stats["abandoned"] = int(stats.get("abandoned", 0)) + 1
        if event == "timeout":
            stats["timeouts"] = int(stats.get("timeouts", 0)) + 1
        stats["abandoned_duration_ms_total"] = int(stats.get("abandoned_duration_ms_total", 0)) + duration_ms
    elif event == "error":
        stats["errors"] = int(stats.get("errors", 0)) + 1
        if game in sessions:
            sessions.pop(game, None)
            stats["abandoned"] = int(stats.get("abandoned", 0)) + 1
            stats["abandoned_duration_ms_total"] = int(
                stats.get("abandoned_duration_ms_total", 0)
            ) + duration_ms

    _append_event(telemetry, {
        "event": event,
        "game": game,
        "difficulty": tier,
        "phone_mode": mode,
        "reward_eligible": bool(reward_eligible or session.get("reward_eligible", False)),
        "success": bool(success) if event == "completed" else None,
        "score": max(0, int(score or 0)) if event == "completed" else None,
        "reward": max(0, int(reward or 0)) if event == "completed" else None,
        "duration_ms": duration_ms if event in {"completed", "abandoned", "timeout", "error"} else None,
        "at": int(timestamp),
    })
    return duration_ms


def telemetry_summary(players):
    """Aggregate per-player counters for an owner-only operations view."""
    summary = {
        game: {
            "starts": 0, "completed": 0, "scored_completed": 0, "practice_completed": 0,
            "abandoned": 0, "timeouts": 0, "replays": 0,
            "successes": 0, "errors": 0, "score_total": 0, "reward_total": 0,
            "duration_ms_total": 0, "abandoned_duration_ms_total": 0, "phone_starts": 0, "pc_starts": 0,
            "phone_completed": 0, "pc_completed": 0,
            "difficulty_counts": {"easy": 0, "medium": 0, "hard": 0, "impossible": 0},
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
                    for tier in summary[game][key]:
                        summary[game][key][tier] += max(0, int(counts.get(tier, 0) or 0))
                elif key == "score_samples":
                    samples = source.get(key) if isinstance(source.get(key), list) else []
                    summary[game][key].extend(
                        max(0, int(value or 0)) for value in samples[-SCORE_SAMPLE_LIMIT:]
                    )
                else:
                    summary[game][key] += max(0, int(source.get(key, 0) or 0))
    return summary
