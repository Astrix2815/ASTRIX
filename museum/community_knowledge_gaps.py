"""Privacy-conscious capture of unanswered ASTRIX knowledge questions.

Capture is disabled per guild until a manager explicitly enables it. The store
keeps only sanitized question text and aggregate counts (never author/channel IDs),
expires old entries, and never promotes AI output into trusted knowledge.
"""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import threading
import time
from pathlib import Path


_SECRET_PATTERNS = (
    re.compile(r"\b(?:password|passwd|passphrase|api[_ -]?key|access[_ -]?token|"
               r"refresh[_ -]?token|client[_ -]?secret|authorization|bearer)\b", re.I),
    re.compile(r"\b(?:private key|seed phrase|recovery phrase|credit card|cvv|"
               r"bank account|social security number)\b", re.I),
    re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{20,})\b"),
)
_PERSONAL_MARKERS = re.compile(
    r"\b(?:i|me|my|mine|myself|i'm|i am|my account|my profile|"
    r"toi|tôi|mình|minh|cua toi|cua minh|của tôi|của mình|tài khoản của tôi|"
    r"mi|mío|je|moi|mon|ma|ich|mir|mein)\b",
    re.I,
)
_QUESTION_MARKERS = (
    "what ", "what's", "what is", "how ", "how do", "how does", "why ", "when ",
    "where ", "who ", "which ", "can ", "does ", "is ", "are ",
    "là gì", "bao nhiêu", "tại sao", "vì sao", "như thế nào", "cách nào",
    "cách dùng", "ở đâu", "khi nào", "ai là", "có thể",
    "何", "なぜ", "どう", "方法", "什么", "为什么", "怎么", "如何",
    "무엇", "왜", "어떻게", "क्या", "क्यों", "कैसे",
    "qué ", "cómo ", "por qué", "cuándo", "dónde", "qui ", "quoi",
    "comment", "pourquoi", "quand", "où", "was ", "wie ", "warum",
    "was ist", "was sind", "wann", "wo ",
)


def is_knowledge_question(text: str) -> bool:
    """Conservatively accept information-seeking questions, not casual chat."""
    value = " ".join(str(text or "").casefold().split())
    if not value or len(value) < 8 or len(value) > 500:
        return False
    if any(phrase in value for phrase in ("how are you", "how's your day", "how you doing", "how are things")):
        return False
    if "?" in value or "？" in value:
        return True
    return any(marker in value for marker in _QUESTION_MARKERS)


class KnowledgeGapStore:
    """SQLite queue for server-approved, anonymized knowledge-gap collection."""

    RETENTION_SECONDS = 30 * 24 * 60 * 60
    MAX_PER_GUILD = 100
    MAX_QUESTION_CHARS = 280

    def __init__(self, db_path: str | None = None):
        configured = (db_path or os.getenv("ASTRIX_AI_MEMORY_DB", "")).strip()
        if not configured:
            data_dir = os.getenv("ASTRIX_DATA_DIR", "").strip()
            if data_dir:
                configured = str(Path(data_dir) / "astrix_ai_memory.sqlite3")
        self.db_path = configured
        self.available = bool(configured)
        self._lock = threading.RLock()
        if self.available:
            path = Path(self.db_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            self._initialize()
            try:
                os.chmod(self.db_path, 0o600)
            except OSError:
                pass

    def _connect(self):
        if not self.available:
            return None
        connection = sqlite3.connect(self.db_path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=5000")
        connection.execute("PRAGMA secure_delete=ON")
        return connection

    def _initialize(self):
        with self._lock:
            connection = self._connect()
            try:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.executescript("""
                    CREATE TABLE IF NOT EXISTS knowledge_gap_settings (
                        guild_id INTEGER PRIMARY KEY,
                        enabled INTEGER NOT NULL DEFAULT 0,
                        updated_at REAL NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS knowledge_gaps (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        guild_id INTEGER NOT NULL,
                        question_hash TEXT NOT NULL,
                        question TEXT NOT NULL,
                        language TEXT NOT NULL,
                        game TEXT,
                        occurrences INTEGER NOT NULL DEFAULT 1,
                        first_seen REAL NOT NULL,
                        last_seen REAL NOT NULL,
                        UNIQUE(guild_id, question_hash)
                    );
                    CREATE INDEX IF NOT EXISTS idx_knowledge_gaps_recent
                        ON knowledge_gaps(guild_id, last_seen DESC);
                """)
                connection.commit()
            finally:
                connection.close()

    def status(self, guild_id: int) -> dict[str, bool]:
        if not self.available:
            return {"available": False, "enabled": False}
        with self._lock:
            connection = self._connect()
            try:
                row = connection.execute(
                    "SELECT enabled FROM knowledge_gap_settings WHERE guild_id=?",
                    (int(guild_id or 0),),
                ).fetchone()
                return {"available": True, "enabled": bool(row["enabled"]) if row else False}
            finally:
                connection.close()

    def enable(self, guild_id: int) -> bool:
        if not self.available:
            return False
        now = time.time()
        with self._lock:
            connection = self._connect()
            try:
                connection.execute(
                    "INSERT INTO knowledge_gap_settings(guild_id,enabled,updated_at) "
                    "VALUES(?,1,?) ON CONFLICT(guild_id) DO UPDATE SET "
                    "enabled=1,updated_at=excluded.updated_at",
                    (int(guild_id or 0), now),
                )
                connection.commit()
                return True
            finally:
                connection.close()

    def disable(self, guild_id: int) -> bool:
        """Disable capture and erase this server's collected questions."""
        if not self.available:
            return False
        with self._lock:
            connection = self._connect()
            try:
                connection.execute(
                    "INSERT INTO knowledge_gap_settings(guild_id,enabled,updated_at) "
                    "VALUES(?,0,?) ON CONFLICT(guild_id) DO UPDATE SET "
                    "enabled=0,updated_at=excluded.updated_at",
                    (int(guild_id or 0), time.time()),
                )
                connection.execute(
                    "DELETE FROM knowledge_gaps WHERE guild_id=?", (int(guild_id or 0),)
                )
                connection.commit()
                return True
            finally:
                connection.close()

    @staticmethod
    def _sanitize(question: str) -> str | None:
        value = re.sub(r"<@!?\d+>", " ", str(question or ""))
        value = re.sub(r"https?://\S+", "[link]", value, flags=re.I)
        value = re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[email]", value)
        value = re.sub(r"\b\d{15,22}\b", "[id]", value)
        value = " ".join(value.split()).strip()
        if not value or len(value) > KnowledgeGapStore.MAX_QUESTION_CHARS:
            return None
        if any(pattern.search(value) for pattern in _SECRET_PATTERNS):
            return None
        if _PERSONAL_MARKERS.search(value):
            return None
        return value

    def capture(self, guild_id: int, question: str, language: str = "en",
                game: str | None = None) -> bool:
        """Aggregate a sanitized question only after the guild opts in."""
        if not self.available or not is_knowledge_question(question):
            return False
        value = self._sanitize(question)
        if not value:
            return False
        guild = int(guild_id or 0)
        if guild <= 0:
            return False
        digest = hashlib.sha256(value.casefold().encode("utf-8")).hexdigest()
        now = time.time()
        with self._lock:
            connection = self._connect()
            try:
                setting = connection.execute(
                    "SELECT enabled FROM knowledge_gap_settings WHERE guild_id=?", (guild,)
                ).fetchone()
                if not setting or not setting["enabled"]:
                    return False
                connection.execute(
                    "DELETE FROM knowledge_gaps WHERE guild_id=? AND last_seen<?",
                    (guild, now - self.RETENTION_SECONDS),
                )
                connection.execute(
                    "INSERT INTO knowledge_gaps(guild_id,question_hash,question,language,game,"
                    "occurrences,first_seen,last_seen) VALUES(?,?,?,?,?,1,?,?) "
                    "ON CONFLICT(guild_id,question_hash) DO UPDATE SET "
                    "occurrences=knowledge_gaps.occurrences+1,last_seen=excluded.last_seen,"
                    "language=excluded.language,game=excluded.game",
                    (guild, digest, value, str(language or "en")[:12],
                     str(game or "")[:24] or None, now, now),
                )
                connection.execute(
                    "DELETE FROM knowledge_gaps WHERE guild_id=? AND id NOT IN "
                    "(SELECT id FROM knowledge_gaps WHERE guild_id=? "
                    "ORDER BY occurrences DESC,last_seen DESC LIMIT ?)",
                    (guild, guild, self.MAX_PER_GUILD),
                )
                connection.commit()
                return True
            finally:
                connection.close()

    def list_pending(self, guild_id: int, *, limit: int = 10) -> list[dict]:
        if not self.available:
            return []
        guild = int(guild_id or 0)
        now = time.time()
        with self._lock:
            connection = self._connect()
            try:
                connection.execute(
                    "DELETE FROM knowledge_gaps WHERE guild_id=? AND last_seen<?",
                    (guild, now - self.RETENTION_SECONDS),
                )
                rows = connection.execute(
                    "SELECT id,question,language,game,occurrences,first_seen,last_seen "
                    "FROM knowledge_gaps WHERE guild_id=? "
                    "ORDER BY occurrences DESC,last_seen DESC LIMIT ?",
                    (guild, max(1, min(int(limit), 20))),
                ).fetchall()
                connection.commit()
                return [dict(row) for row in rows]
            finally:
                connection.close()

    def clear(self, guild_id: int) -> int:
        if not self.available:
            return 0
        with self._lock:
            connection = self._connect()
            try:
                cursor = connection.execute(
                    "DELETE FROM knowledge_gaps WHERE guild_id=?", (int(guild_id or 0),)
                )
                connection.commit()
                return max(0, int(cursor.rowcount))
            finally:
                connection.close()
