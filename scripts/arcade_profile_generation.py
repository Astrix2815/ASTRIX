"""Profile ASTRAL ARCADE generation hot-path stages without changing runtime behavior.

Stage timings are diagnostic and include small wrapper overhead. They are not
used for game logic, candidate ranking, scoring, or player-facing telemetry.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import defaultdict
from functools import wraps
from pathlib import Path

# Direct script execution puts scripts/ first on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from museum import arcade_session


def _summary(samples: list[float], calls_per_session: float = 0.0) -> dict:
    values = sorted(max(0.0, float(value)) for value in samples)
    if not values:
        return {
            "calls": 0, "total_ms": 0.0, "mean_ms": 0.0,
            "p50_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0,
            "calls_per_session": 0.0,
        }

    def percentile(fraction: float) -> float:
        index = max(0, min(len(values) - 1, math.ceil(fraction * len(values)) - 1))
        return values[index]

    return {
        "calls": len(values),
        "total_ms": round(sum(values), 3),
        "mean_ms": round(sum(values) / len(values), 4),
        "p50_ms": round(percentile(0.50), 4),
        "p95_ms": round(percentile(0.95), 4),
        "max_ms": round(values[-1], 4),
        "calls_per_session": round(calls_per_session, 3),
    }


def _install_timers():
    samples: dict[str, list[float]] = defaultdict(list)
    restorers = []

    def wrap(owner, attribute: str, metric_name: str) -> None:
        original = getattr(owner, attribute)

        @wraps(original)
        def measured(*args, **kwargs):
            started = time.perf_counter_ns()
            try:
                return original(*args, **kwargs)
            finally:
                samples[metric_name].append(
                    (time.perf_counter_ns() - started) / 1_000_000
                )

        setattr(owner, attribute, measured)
        restorers.append(lambda: setattr(owner, attribute, original))

    for game in ("paradox", "fracture", "cipher", "raid"):
        wrap(
            arcade_session, f"generate_{game}_encounter",
            f"candidate_generation.{game}",
        )

    for attribute, metric in (
        ("_apply_reasoning_archetype", "reasoning_archetype_overlay"),
        ("_weighted_causal_path", "paradox_pairwise_dijkstra"),
        ("_weighted_causal_reachable", "paradox_single_source_reachability"),
        ("_causal_path", "paradox_witness_bfs"),
        ("_minimum_cut", "fracture_minimum_cut"),
        ("question_fingerprint", "answer_question_fingerprint"),
        ("legacy_question_fingerprint", "legacy_question_fingerprint"),
        ("structural_fingerprint", "structural_fingerprint"),
        ("reasoning_profile_signature", "reasoning_profile_signature"),
        ("_select_structurally_novel_candidate", "quality_diversity_selection"),
        ("_cipher_phrase_pool", "cipher_phrase_pool_cache"),
        ("_cipher_key_pool", "cipher_key_pool_cache"),
        ("_cipher_route_recovery_crib", "cipher_route_recovery"),
        ("_cipher_pre_transposition", "cipher_pre_transposition"),
        ("_cipher_integrity_checksum", "cipher_integrity_checksum"),
    ):
        wrap(arcade_session, attribute, metric)

    wrap(arcade_session.Encounter, "validate", "encounter_validation")
    return samples, restorers


def run_profile(games: list[str], difficulties: list[str], seeds: range) -> dict:
    samples, restorers = _install_timers()
    session_latencies = []
    session_count = 0
    encounter_count = 0
    try:
        for game in games:
            for difficulty in difficulties:
                for seed in seeds:
                    started = time.perf_counter_ns()
                    session = arcade_session.build_session(
                        game, difficulty, f"arcade-profile:{game}:{difficulty}:{seed}"
                    )
                    session_latencies.append(
                        (time.perf_counter_ns() - started) / 1_000_000
                    )
                    session_count += 1
                    encounter_count += len(session.encounters)
    finally:
        for restore in reversed(restorers):
            restore()

    return {
        "games": games,
        "difficulties": difficulties,
        "seeds_per_cell": len(seeds),
        "sessions_profiled": session_count,
        "encounters_profiled": encounter_count,
        "session_build_latency_ms": _summary(session_latencies),
        "stage_timings_ms": {
            name: _summary(values, len(values) / max(1, session_count))
            for name, values in sorted(samples.items())
        },
        "notes": [
            "Stage timings overlap because generator, archetype, fingerprint, and validation calls can be nested.",
            "Wrapper overhead is included; use this report to locate hot stages, not as the end-user latency benchmark.",
            "Caching is warm within each process, matching a long-running bot worker after its first encounters.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", default="paradox,fracture,cipher,raid", help="comma-separated engine names")
    parser.add_argument(
        "--difficulties", default="nightmare,impossible",
        help="comma-separated difficulty tiers",
    )
    parser.add_argument("--seeds", type=int, default=64)
    parser.add_argument("--start-seed", type=int, default=0)
    parser.add_argument("--output", type=Path, default=Path("arcade-generation-profile.json"))
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds must be at least 1")

    games = [value.strip().lower() for value in args.games.split(",") if value.strip()]
    difficulties = [
        value.strip().lower() for value in args.difficulties.split(",") if value.strip()
    ]
    valid_games = {"paradox", "fracture", "cipher", "raid"}
    valid_difficulties = {
        "initiate", "adept", "expert", "master", "nightmare", "impossible",
    }
    if not games or set(games) - valid_games:
        parser.error("games must contain one or more supported Arcade engines")
    if not difficulties or set(difficulties) - valid_difficulties:
        parser.error("difficulties must contain one or more supported difficulty tiers")

    report = run_profile(
        games, difficulties, range(args.start_seed, args.start_seed + args.seeds)
    )
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
