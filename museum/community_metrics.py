"""Bounded, privacy-safe operational metrics for the offline assistant.

Only aggregate counters and coarse latency buckets are retained. Message text,
user IDs, guild IDs, channel IDs and response contents are never recorded.
"""
from __future__ import annotations

from collections import Counter
from threading import Lock


class AssistantMetrics:
    """Thread-safe counters with a fixed-size latency histogram."""

    _LATENCY_BUCKETS = (0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)

    def __init__(self) -> None:
        self._lock = Lock()
        self._requests = 0
        self._outcomes: Counter[str] = Counter()
        self._latency_buckets: Counter[str] = Counter()
        self._total_latency = 0.0
        self._max_latency = 0.0
        self._max_response_chars = 0

    def record(self, outcome: str, *, elapsed_seconds: float, response_chars: int = 0) -> None:
        """Record one completed attempt using a finite outcome vocabulary."""
        if outcome not in {"answered", "cooldown", "empty", "error"}:
            outcome = "other"
        elapsed = max(0.0, float(elapsed_seconds))
        chars = max(0, int(response_chars))
        bucket = next(
            (f"le_{limit:g}s" for limit in self._LATENCY_BUCKETS if elapsed <= limit),
            "gt_5s",
        )
        with self._lock:
            self._requests += 1
            self._outcomes[outcome] += 1
            self._latency_buckets[bucket] += 1
            self._total_latency += elapsed
            self._max_latency = max(self._max_latency, elapsed)
            self._max_response_chars = max(self._max_response_chars, chars)

    def snapshot(
        self, *, memory: dict | None = None,
        character_cache: dict | None = None,
        generative_ai: dict | None = None,
        long_term_memory: dict | None = None,
    ) -> dict:
        """Return a detached aggregate snapshot with no personal content."""
        with self._lock:
            requests = self._requests
            result = {
                "requests": requests,
                "outcomes": dict(self._outcomes),
                "latency_buckets": dict(self._latency_buckets),
                "average_latency_ms": round(self._total_latency * 1000 / requests, 2) if requests else 0.0,
                "max_latency_ms": round(self._max_latency * 1000, 2),
                "max_response_chars": self._max_response_chars,
            }
        if memory is not None:
            result["memory"] = dict(memory)
        if character_cache is not None:
            result["character_cache"] = dict(character_cache)
        if generative_ai is not None:
            result["generative_ai"] = dict(generative_ai)
        if long_term_memory is not None:
            result["long_term_memory"] = dict(long_term_memory)
        return result
