"""Privacy-conscious feedback and review queue for AI-generated ASTRIX answers."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path


class AnswerQualityStore:
    """Persist answer-level feedback without storing voter identities."""

    RETENTION_SECONDS = 90 * 24 * 60 * 60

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
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
            with self._session() as db:
                db.execute("""
                    CREATE TABLE IF NOT EXISTS ai_answer_quality (
                        guild_id INTEGER NOT NULL,
                        response_id INTEGER NOT NULL,
                        question TEXT NOT NULL,
                        answer TEXT NOT NULL,
                        vote TEXT NOT NULL DEFAULT 'pending',
                        created_at REAL NOT NULL,
                        updated_at REAL NOT NULL,
                        risk_score INTEGER NOT NULL DEFAULT 0,
                        risk_level TEXT NOT NULL DEFAULT 'low',
                        verification_status TEXT NOT NULL DEFAULT 'not_checked',
                        risk_reasons TEXT NOT NULL DEFAULT '[]',
                        PRIMARY KEY(guild_id, response_id)
                    )
                """)
                columns = {row["name"] for row in db.execute("PRAGMA table_info(ai_answer_quality)").fetchall()}
                migrations = {
                    "risk_score": "INTEGER NOT NULL DEFAULT 0",
                    "risk_level": "TEXT NOT NULL DEFAULT 'low'",
                    "verification_status": "TEXT NOT NULL DEFAULT 'not_checked'",
                    "risk_reasons": "TEXT NOT NULL DEFAULT '[]'",
                }
                for column, declaration in migrations.items():
                    if column not in columns:
                        db.execute(f"ALTER TABLE ai_answer_quality ADD COLUMN {column} {declaration}")
                db.execute("CREATE INDEX IF NOT EXISTS idx_ai_answer_quality_review ON ai_answer_quality(guild_id, vote, risk_level, updated_at DESC)")
            try:
                os.chmod(self.db_path, 0o600)
            except OSError:
                pass

    def _connect(self):
        if not self.available:
            raise RuntimeError("Persistent AI quality storage is not configured.")
        db = sqlite3.connect(self.db_path, timeout=5.0)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=5000")
        db.execute("PRAGMA secure_delete=ON")
        return db

    @contextmanager
    def _session(self):
        db = self._connect()
        try:
            with db:
                yield db
        finally:
            db.close()

    def record_answer(self, guild_id: int, response_id: int, question: str, answer: str, audit: dict | None = None) -> bool:
        if not self.available or int(guild_id or 0) <= 0:
            return False
        now = time.time()
        with self._lock, self._session() as db:
            db.execute("DELETE FROM ai_answer_quality WHERE updated_at < ?", (now - self.RETENTION_SECONDS,))
            db.execute(
                "INSERT OR IGNORE INTO ai_answer_quality(guild_id,response_id,question,answer,vote,created_at,updated_at,risk_score,risk_level,verification_status,risk_reasons) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    int(guild_id), int(response_id), str(question or "")[:500], str(answer or "")[:1800],
                    "pending", now, now,
                    max(0, min(100, int((audit or {}).get("risk_score", 0)))),
                    str((audit or {}).get("risk_level", "low"))[:12],
                    str((audit or {}).get("verification_status", "not_checked"))[:32],
                    json.dumps(list((audit or {}).get("risk_reasons", []))[:5], ensure_ascii=False)[:1200],
                ),
            )
        return True

    def vote(self, guild_id: int, response_id: int, vote: str) -> bool:
        if vote not in {"helpful", "incorrect", "incomplete"} or not self.available:
            return False
        with self._lock, self._connect() as db:
            cursor = db.execute(
                "UPDATE ai_answer_quality SET vote=?,updated_at=? WHERE guild_id=? AND response_id=?",
                (vote, time.time(), int(guild_id), int(response_id)),
            )
            return cursor.rowcount == 1

    def summary(self, guild_id: int | None = None) -> dict:
        if not self.available:
            return {"available": False, "total": 0, "helpful": 0, "incorrect": 0, "incomplete": 0, "pending": 0}
        where, args = ("", ()) if guild_id is None else (" WHERE guild_id=?", (int(guild_id),))
        with self._lock, self._connect() as db:
            rows = db.execute(
                "SELECT vote,COUNT(*) AS amount FROM ai_answer_quality" + where + " GROUP BY vote", args
            ).fetchall()
        counts = {str(row["vote"]): int(row["amount"]) for row in rows}
        return {
            "available": True,
            "total": sum(counts.values()),
            "helpful": counts.get("helpful", 0),
            "incorrect": counts.get("incorrect", 0),
            "incomplete": counts.get("incomplete", 0),
            "pending": counts.get("pending", 0),
        }

    def list_flagged(self, *, limit: int = 10, guild_id: int | None = None) -> list[dict]:
        if not self.available:
            return []
        where = "WHERE (vote IN ('incorrect','incomplete') OR risk_level='high')"
        args: list = []
        if guild_id is not None:
            where += " AND guild_id=?"
            args.append(int(guild_id))
        args.append(max(1, min(int(limit), 20)))
        with self._lock, self._connect() as db:
            rows = db.execute(
                "SELECT guild_id,response_id,question,answer,vote,updated_at,risk_score,risk_level,verification_status,risk_reasons FROM ai_answer_quality "
                + where + " ORDER BY updated_at DESC LIMIT ?", args
            ).fetchall()
            return [dict(row) for row in rows]

    def resolve(self, guild_id: int, response_id: int) -> bool:
        if not self.available:
            return False
        with self._lock, self._connect() as db:
            cursor = db.execute(
                "DELETE FROM ai_answer_quality WHERE guild_id=? AND response_id=? AND (vote IN ('incorrect','incomplete') OR risk_level='high')",
                (int(guild_id), int(response_id)),
            )
            return cursor.rowcount == 1
