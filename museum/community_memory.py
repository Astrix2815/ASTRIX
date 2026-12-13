"""Bounded, process-local conversation memory for ASTRIX.

Memory is scoped to (guild, channel, user), expires after inactivity, and is
never serialized to player saves or written to disk.
"""
from __future__ import annotations

import threading
from collections import defaultdict, deque
from typing import Hashable


class ConversationMemory:
    """Own the lifecycle and limits of short-lived conversational context."""

    def __init__(
        self,
        *,
        max_user_messages: int = 8,
        max_dialogue_turns: int = 6,
        ttl_seconds: float = 15 * 60.0,
        max_sessions: int = 2000,
        max_user_chars: int = 1000,
        max_assistant_chars: int = 1800,
    ):
        if min(max_user_messages, max_dialogue_turns, max_sessions) < 1:
            raise ValueError("memory capacities must be positive")
        if ttl_seconds <= 0 or max_user_chars < 1 or max_assistant_chars < 1:
            raise ValueError("memory limits must be positive")
        self._lock = threading.RLock()
        self.max_user_messages = max_user_messages
        self.max_dialogue_turns = max_dialogue_turns
        self.ttl_seconds = float(ttl_seconds)
        self.max_sessions = max_sessions
        self.max_user_chars = max_user_chars
        self.max_assistant_chars = max_assistant_chars
        self.history = defaultdict(lambda: deque(maxlen=self.max_user_messages))
        self.dialogue_history = defaultdict(lambda: deque(maxlen=self.max_dialogue_turns))
        self.context_frames: dict[Hashable, object] = {}
        self.last_reply: dict[Hashable, float] = {}
        self.last_activity: dict[Hashable, float] = {}
        self.prune_interval_seconds = 30.0
        self._last_prune_at: float | None = None

    def clear(self, key: Hashable) -> None:
        """Forget every piece of conversational state for one isolated session."""
        with self._lock:
            self.history.pop(key, None)
            self.dialogue_history.pop(key, None)
            self.context_frames.pop(key, None)
            self.last_reply.pop(key, None)
            self.last_activity.pop(key, None)

    def prune(self, now: float) -> None:
        """Expire idle sessions and enforce the hard session cap."""
        with self._lock:
            self._last_prune_at = now
            expired = [
                key for key, last_seen in self.last_activity.items()
                if now - last_seen > self.ttl_seconds
            ]
            for key in expired:
                self.clear(key)
            excess = len(self.last_activity) - self.max_sessions
            if excess > 0:
                oldest = sorted(self.last_activity.items(), key=lambda item: item[1])[:excess]
                for key, _ in oldest:
                    self.clear(key)

    def prepare(self, key: Hashable, now: float) -> float | None:
        """Expire one stale session and reserve capacity before creating it."""
        with self._lock:
            last_seen = self.last_activity.get(key)
            if last_seen is not None and now - last_seen > self.ttl_seconds:
                self.clear(key)
                last_seen = None
            if last_seen is None and key not in self.last_activity:
                if (
                    self._last_prune_at is None
                    or now - self._last_prune_at >= self.prune_interval_seconds
                ):
                    self.prune(now)
                if len(self.last_activity) >= self.max_sessions:
                    oldest_key = min(self.last_activity, key=self.last_activity.__getitem__)
                    self.clear(oldest_key)
            self.last_activity[key] = now
            return last_seen

    def history_for(self, key: Hashable, now: float):
        """Get the bounded user-message deque, reserving a session slot first."""
        with self._lock:
            self.prepare(key, now)
            return self.history[key]

    def remember_user_message(self, key: Hashable, user_id: int, text: str, now: float) -> None:
        with self._lock:
            if not text:
                return
            history = self.history_for(key, now)
            history.append((user_id, str(text)[:self.max_user_chars]))
            self.last_activity[key] = now

    def remember_dialogue(self, key: Hashable, user_text: str, assistant_text: str) -> None:
        with self._lock:
            if not user_text or not assistant_text or key not in self.last_activity:
                return
            self.dialogue_history[key].append((
                str(user_text)[:self.max_user_chars],
                str(assistant_text)[:self.max_assistant_chars],
            ))

    def context_frame_for(self, key: Hashable):
        """Return this isolated session's structured context frame, if any."""
        with self._lock:
            return self.context_frames.get(key)

    def set_context_frame(self, key: Hashable, frame) -> None:
        """Replace one session's frame; never persists it to player saves."""
        with self._lock:
            if key in self.last_activity and frame is not None:
                self.context_frames[key] = frame

    def mark_replied(self, key: Hashable, now: float) -> None:
        with self._lock:
            self.last_reply[key] = now
            self.last_activity[key] = now

    def dialogue_for(self, key: Hashable) -> list[tuple[str, str]]:
        with self._lock:
            return list(self.dialogue_history.get(key, ()))

    def user_history_for(self, key: Hashable) -> list:
        with self._lock:
            return list(self.history.get(key, ()))

    def context_snapshot(self, key: Hashable) -> dict[str, list]:
        """Return detached, bounded context for reasoning without exposing live deques."""
        with self._lock:
            return {
                "user_messages": list(self.history.get(key, ())),
                "dialogue_turns": list(self.dialogue_history.get(key, ())),
            }

    def stats(self) -> dict[str, int]:
        """Return safe aggregate counters; never expose message contents."""
        with self._lock:
            return {
                "sessions": len(self.last_activity),
                "user_messages": sum(len(items) for items in self.history.values()),
                "dialogue_turns": sum(len(items) for items in self.dialogue_history.values()),
                "context_frames": len(self.context_frames),
            }
