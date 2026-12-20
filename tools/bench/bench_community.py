"""Offline load benchmark for ASTRIX's synchronous community assistant.

Run from the repository root:
    PYTHONPATH=. python tools/bench/bench_community.py
    PYTHONPATH=. python tools/bench/bench_community.py --users 1,10,50,100,200 --rounds 5

In-process event-loop burst simulation using synthetic Discord-like messages.
No Discord, Railway, external APIs, player storage, or persistent writes.
Results exclude gateway/network latency and are not production capacity guarantees.
"""
from __future__ import annotations
import argparse
import asyncio
import json
import os
import platform
import resource
import sys
import time
import tempfile
import tracemalloc

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

class _Identity:
    def __init__(self, value: int):
        self.id = value

class _Channel:
    id = 70001
    name = "general"
    parent_id = None

class _Message:
    def __init__(self, user_id: int, content: str):
        self.author = _Identity(user_id)
        self.guild = _Identity(70000)
        self.channel = _Channel()
        self.content = content

QUERIES = (
    "Chào bạn, ASTRIX có những lệnh nào?",
    "how does geode crack work?",
    "a unlock là gì vậy",
    "what can you tell me about pull pity?",
    "mình muốn xem index",
    "thanks!",
    "phone mode trên điện thoại hoạt động sao?",
    "Can you explain the team feature?",
)

def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round((p / 100) * (len(ordered) - 1)))))
    return ordered[index]

def rss_peak_mb() -> float:
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value / (1024 if sys.platform.startswith("linux") else 1024 * 1024)

async def _lag_monitor(stop: asyncio.Event, samples: list[float]) -> None:
    interval = 0.01
    while not stop.is_set():
        started = time.perf_counter()
        await asyncio.sleep(interval)
        samples.append(max(0.0, (time.perf_counter() - started - interval) * 1000))

async def run_batch(assistant, users: int, rounds: int, *, start_id: int = 100000, profile_memory: bool = False) -> dict:
    if users < 1 or rounds < 1:
        raise ValueError("users and rounds must be positive")
    latencies: list[float] = []
    lag_samples: list[float] = []
    errors = 0
    stop = asyncio.Event()
    monitor = asyncio.create_task(_lag_monitor(stop, lag_samples))
    if profile_memory:
        tracemalloc.start()
    wall_started = time.perf_counter()

    async def one_request(user_id: int, query: str) -> None:
        nonlocal errors
        await asyncio.sleep(0)
        message = _Message(user_id, query)
        started = time.perf_counter()
        try:
            answer = await assistant.respond_async(message, language="vi")
            if not isinstance(answer, str) or not answer:
                errors += 1
        except Exception:
            errors += 1
        finally:
            latencies.append((time.perf_counter() - started) * 1000)

    try:
        for round_index in range(rounds):
            base = start_id + round_index * users
            await asyncio.gather(*(
                one_request(base + index, QUERIES[index % len(QUERIES)])
                for index in range(users)
            ))
    finally:
        wall_seconds = time.perf_counter() - wall_started
        stop.set()
        await monitor
        py_peak = None
        if profile_memory:
            _, py_peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

    request_count = users * rounds
    stats = assistant.operational_stats()
    return {
        "users_per_burst": users, "rounds": rounds, "requests": request_count,
        "errors": errors, "wall_seconds": round(wall_seconds, 6),
        "throughput_rps": round(request_count / wall_seconds, 2) if wall_seconds else 0.0,
        "latency_ms": {
            "p50": round(percentile(latencies, 50), 3),
            "p95": round(percentile(latencies, 95), 3),
            "p99": round(percentile(latencies, 99), 3),
            "max": round(max(latencies, default=0.0), 3),
        },
        "event_loop_lag_ms": {
            "p95": round(percentile(lag_samples, 95), 3),
            "max": round(max(lag_samples, default=0.0), 3),
        },
        "memory": {
            "python_peak_mb": round(py_peak / (1024 * 1024), 3) if py_peak is not None else None,
            "process_rss_peak_mb": round(rss_peak_mb(), 2),
            "active_sessions": stats.get("memory", {}).get("sessions", 0),
        },
    }

async def run_suite(
    users: list[int], rounds: int, *,
    profile_memory: bool = False,
    sqlite_memory: bool = False,
) -> dict:
    from museum.community import LocalContextAssistant
    assistant = LocalContextAssistant()
    memory_directory = None
    if sqlite_memory:
        from museum.community_long_term_memory import LongTermMemoryStore
        memory_directory = tempfile.TemporaryDirectory(prefix="astrix-ai-bench-")
        assistant.long_term_memory = LongTermMemoryStore(
            os.path.join(memory_directory.name, "memory.sqlite3")
        )
    results = []
    await run_batch(
        assistant, 1, 1, start_id=90000, profile_memory=profile_memory
    )
    for index, count in enumerate(users):
        results.append(await run_batch(
            assistant, count, rounds, start_id=100000 + index * 100000,
            profile_memory=profile_memory,
        ))
    # Exercise session churn separately from latency bursts. All data remains
    # in memory and is discarded with this benchmark process.
    memory = assistant.memory
    session_cap = memory.max_sessions
    churn_started = time.monotonic()
    for index in range(session_cap * 3):
        key = (index % 8, index % 32, 1_000_000 + index)
        # Advance simulated activity by only 1ms per session so the TTL does not
        # expire entries during a capacity/eviction test.
        memory.remember_user_message(key, index, "synthetic churn", churn_started + index * 0.001)
        memory.remember_dialogue(key, "synthetic churn", "synthetic answer")
    memory_stats = memory.stats()
    memory_churn = {
        "created_sessions": session_cap * 3,
        "configured_session_cap": session_cap,
        "active_sessions_after_churn": memory_stats["sessions"],
        "user_messages_after_churn": memory_stats["user_messages"],
        "dialogue_turns_after_churn": memory_stats["dialogue_turns"],
        "session_cap_respected": memory_stats["sessions"] <= session_cap,
        "message_cap_respected": memory_stats["user_messages"] <= session_cap * memory.max_user_messages,
        "dialogue_cap_respected": memory_stats["dialogue_turns"] <= session_cap * memory.max_dialogue_turns,
    }
    report = {
        "benchmark": "ASTRIX offline community assistant (in-process)",
        "sqlite_memory_enabled": bool(sqlite_memory),
        "memory_tracing_enabled": bool(profile_memory),
        "memory_churn": memory_churn,
        "python": platform.python_version(), "platform": platform.platform(),
        "cpu_count": os.cpu_count(), "network_calls": 0, "persistent_writes": 0,
        "discord_gateway_included": False, "results": results,
        "assistant_metrics": assistant.operational_stats(),
        "limitations": [
            "Single-process synthetic burst; not a distributed load test.",
            "Discord gateway, message send latency, Railway CPU throttling and network latency are excluded.",
            "Throughput is a local code-path measurement, not a production requests-per-second guarantee.",
        ],
    }
    if memory_directory is not None:
        memory_directory.cleanup()
    return report

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--users", default="1,10,50,100,200",
                        help="comma-separated simultaneous synthetic users per burst")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--json", dest="json_path")
    parser.add_argument("--profile-memory", action="store_true", help="enable tracemalloc; use a separate run because it adds CPU overhead")
    parser.add_argument("--sqlite-memory", action="store_true", help="use a temporary SQLite memory DB to model configured production storage")
    args = parser.parse_args()
    users = [int(item.strip()) for item in args.users.split(",") if item.strip()]
    if not users or any(value < 1 for value in users) or args.rounds < 1:
        parser.error("users and rounds must be positive integers")
    report = asyncio.run(run_suite(users, args.rounds, profile_memory=args.profile_memory, sqlite_memory=args.sqlite_memory))
    print(f"{'burst users':>12} {'reqs':>7} {'RPS':>9} {'p50 ms':>9} {'p95 ms':>9} "
          f"{'p99 ms':>9} {'loop p95':>9} {'py peak MB':>10} {'max ms':>9} "
          f"{'errors':>8} {'RSS MB':>9}")
    for row in report["results"]:
        lat = row["latency_ms"]
        py_peak = row["memory"]["python_peak_mb"]
        py_peak_display = "-" if py_peak is None else f"{py_peak:.3f}"
        print(f"{row['users_per_burst']:>12} {row['requests']:>7} "
              f"{row['throughput_rps']:>9.2f} {lat['p50']:>9.3f} {lat['p95']:>9.3f} "
              f"{lat['p99']:>9.3f} {row['event_loop_lag_ms']['p95']:>9.3f} "
              f"{py_peak_display:>10} {lat['max']:>9.3f} "
              f"{row['errors']:>8} {row['memory']['process_rss_peak_mb']:>9.2f}")
    churn = report["memory_churn"]
    print(
        "memory churn: created={created_sessions}, active={active_sessions_after_churn}/"
        "{configured_session_cap}, messages={user_messages_after_churn}, "
        "dialogue_turns={dialogue_turns_after_churn}, all_caps_respected={caps}".format(
            **churn,
            caps=all(churn[key] for key in (
                "session_cap_respected", "message_cap_respected", "dialogue_cap_respected"
            )),
        )
    )
    if args.json_path:
        with open(args.json_path, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
    churn_ok = all(report["memory_churn"][key] for key in ("session_cap_respected", "message_cap_respected", "dialogue_cap_respected"))
    return 0 if churn_ok and all(row["errors"] == 0 for row in report["results"]) else 1

if __name__ == "__main__":
    raise SystemExit(main())
