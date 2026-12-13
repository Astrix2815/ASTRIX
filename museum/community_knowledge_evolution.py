"""Owner-reviewed evolution proposals and append-only version history for community knowledge."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import time
from pathlib import Path


_SECRET_PATTERNS = (
    re.compile(r"\b(?:password|passwd|passphrase|api[_ -]?key|access[_ -]?token|refresh[_ -]?token|client[_ -]?secret|authorization|bearer)\b", re.I),
    re.compile(r"\b(?:private key|seed phrase|recovery phrase|credit card|cvv|bank account|social security number)\b", re.I),
    re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{20,})\b"),
)


class KnowledgeEvolutionStore:
    """Guild-scoped proposal queue with compare-and-swap approval and append-only history."""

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
            self._initialize()

    def _connect(self):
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
                    CREATE TABLE IF NOT EXISTS knowledge_entry_versions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        guild_id INTEGER NOT NULL,
                        entry_id INTEGER NOT NULL,
                        version INTEGER NOT NULL,
                        answer TEXT NOT NULL,
                        change_reason TEXT NOT NULL,
                        changed_by INTEGER,
                        created_at REAL NOT NULL,
                        UNIQUE(guild_id, entry_id, version)
                    );
                    CREATE INDEX IF NOT EXISTS idx_knowledge_versions_entry
                        ON knowledge_entry_versions(guild_id, entry_id, version DESC);
                    CREATE TABLE IF NOT EXISTS knowledge_evolution_proposals (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        guild_id INTEGER NOT NULL,
                        entry_id INTEGER NOT NULL,
                        base_answer TEXT NOT NULL,
                        proposed_answer TEXT NOT NULL,
                        rationale TEXT NOT NULL,
                        source_urls_json TEXT NOT NULL DEFAULT '[]',
                        status TEXT NOT NULL DEFAULT 'pending',
                        created_by INTEGER,
                        created_at REAL NOT NULL,
                        reviewed_by INTEGER,
                        reviewed_at REAL,
                        review_note TEXT
                    );
                    CREATE INDEX IF NOT EXISTS idx_knowledge_evolution_pending
                        ON knowledge_evolution_proposals(guild_id, status, created_at DESC);
                    CREATE TABLE IF NOT EXISTS knowledge_evolution_source_snapshots (
                        guild_id INTEGER NOT NULL,
                        url TEXT NOT NULL,
                        content_hash TEXT NOT NULL,
                        content_text TEXT NOT NULL,
                        previous_hash TEXT,
                        previous_text TEXT,
                        title TEXT,
                        updated_at TEXT,
                        checked_at REAL NOT NULL,
                        PRIMARY KEY(guild_id, url)
                    );
                """)
                proposal_columns = {
                    row["name"] for row in connection.execute(
                        "PRAGMA table_info(knowledge_evolution_proposals)"
                    ).fetchall()
                }
                if "evidence_diff_json" not in proposal_columns:
                    connection.execute(
                        "ALTER TABLE knowledge_evolution_proposals "
                        "ADD COLUMN evidence_diff_json TEXT NOT NULL DEFAULT '[]'"
                    )
                connection.commit()
            finally:
                connection.close()

    @staticmethod
    def _safe_text(value: str, *, maximum: int = 1600) -> str:
        text = " ".join(str(value or "").split()).strip()
        text = re.sub(r"<@!?\d+>", "@user", text)
        text = re.sub(r"@everyone|@here", "@\u200b", text, flags=re.I)
        if not text or len(text) > maximum or any(pattern.search(text) for pattern in _SECRET_PATTERNS):
            raise ValueError(f"Text must contain 1–{maximum} safe characters and no credentials.")
        return text

    def _ensure_baseline(self, connection, guild_id: int, entry_id: int, answer: str, approved_at: float):
        row = connection.execute(
            "SELECT version FROM knowledge_entry_versions WHERE guild_id=? AND entry_id=? "
            "ORDER BY version DESC LIMIT 1", (guild_id, entry_id),
        ).fetchone()
        if row:
            return int(row["version"])
        connection.execute(
            "INSERT INTO knowledge_entry_versions(guild_id,entry_id,version,answer,change_reason,changed_by,created_at) "
            "VALUES(?,?,1,?,'Baseline snapshot (captured when Knowledge Learning 11.0 was enabled)',NULL,?)",
            (guild_id, entry_id, answer, approved_at or time.time()),
        )
        return 1

    def validation_candidates(self, guild_id: int, *, limit: int = 10) -> list[dict]:
        """Prioritize review flags; never infer that an entry is false."""
        if not self.available:
            return []
        guild = int(guild_id)
        now = time.time()
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT e.id,e.question,e.answer,e.approved_at,"
                    "COUNT(l.url) AS source_count,"
                    "SUM(CASE WHEN l.needs_review=1 THEN 1 ELSE 0 END) AS changed_sources,"
                    "SUM(CASE WHEN s.freshness IN ('stale','aging','unknown') THEN 1 ELSE 0 END) AS aging_sources "
                    "FROM community_knowledge_entries e "
                    "LEFT JOIN knowledge_entry_source_links l ON l.guild_id=e.guild_id AND l.entry_id=e.id "
                    "LEFT JOIN knowledge_source_snapshots s ON s.guild_id=l.guild_id AND s.url=l.url "
                    "WHERE e.guild_id=? GROUP BY e.id ORDER BY e.approved_at ASC LIMIT 400",
                    (guild,),
                ).fetchall()
            finally:
                connection.close()
        output = []
        for row in rows:
            age_days = max(0, int((now - float(row["approved_at"] or now)) / 86400))
            reasons = []
            if int(row["changed_sources"] or 0):
                reasons.append(f"{int(row['changed_sources'])} linked source(s) changed or require review")
            if int(row["aging_sources"] or 0):
                reasons.append(f"{int(row['aging_sources'])} linked source(s) are aging, stale, or undated")
            if age_days >= 180:
                reasons.append(f"approved {age_days} days ago")
            if not int(row["source_count"] or 0):
                reasons.append("no linked external evidence")
            if reasons:
                output.append({
                    "id": int(row["id"]), "question": str(row["question"])[:180],
                    "answer": str(row["answer"])[:700], "age_days": age_days,
                    "source_count": int(row["source_count"] or 0),
                    "priority": "high" if int(row["changed_sources"] or 0) or int(row["aging_sources"] or 0) else "normal",
                    "reasons": reasons,
                })
        output.sort(key=lambda item: (item["priority"] != "high", -len(item["reasons"]), -item["age_days"]))
        return output[:max(1, min(int(limit), 20))]

    def record_source_snapshot(self, guild_id: int, page: dict) -> dict:
        """Keep bounded current/previous text for explicitly registered source URLs only."""
        if not self.available:
            return {"available": False, "changed": False}
        url = str(page.get("url") or "").strip()
        text = " ".join(str(page.get("text") or "").split())[:12000]
        if not url or len(text) < 80:
            return {"available": True, "changed": False}
        import hashlib
        digest = hashlib.sha256(text.casefold().encode("utf-8")).hexdigest()
        guild = int(guild_id)
        with self._lock:
            connection = self._connect()
            try:
                row = connection.execute(
                    "SELECT content_hash,content_text,previous_hash,previous_text "
                    "FROM knowledge_evolution_source_snapshots WHERE guild_id=? AND url=?",
                    (guild, url),
                ).fetchone()
                changed = bool(row and row["content_hash"] != digest)
                previous_hash = row["content_hash"] if changed else (row["previous_hash"] if row else None)
                previous_text = row["content_text"] if changed else (row["previous_text"] if row else None)
                connection.execute(
                    "INSERT INTO knowledge_evolution_source_snapshots "
                    "(guild_id,url,content_hash,content_text,previous_hash,previous_text,title,updated_at,checked_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(guild_id,url) DO UPDATE SET "
                    "content_hash=excluded.content_hash,content_text=excluded.content_text,"
                    "previous_hash=excluded.previous_hash,previous_text=excluded.previous_text,"
                    "title=excluded.title,updated_at=excluded.updated_at,checked_at=excluded.checked_at",
                    (guild, url, digest, text, previous_hash, previous_text,
                     str(page.get("title") or "")[:180], page.get("updated_at"), time.time()),
                )
                connection.commit()
                return {
                    "available": True, "changed": changed, "url": url,
                    "previous_excerpt": str(previous_text or "")[:900],
                    "current_excerpt": text[:900],
                }
            finally:
                connection.close()

    def _entry_evidence_diffs(self, connection, guild_id: int, entry_id: int) -> list[dict]:
        rows = connection.execute(
            "SELECT s.url,s.title,s.updated_at,s.previous_text,s.content_text "
            "FROM knowledge_entry_source_links l JOIN knowledge_evolution_source_snapshots s "
            "ON s.guild_id=l.guild_id AND s.url=l.url "
            "WHERE l.guild_id=? AND l.entry_id=? AND s.previous_hash IS NOT NULL "
            "ORDER BY s.checked_at DESC LIMIT 5",
            (int(guild_id), int(entry_id)),
        ).fetchall()
        return [{
            "url": str(row["url"]),
            "title": str(row["title"] or "Registered source")[:180],
            "updated_at": row["updated_at"],
            "previous_excerpt": str(row["previous_text"] or "")[:900],
            "current_excerpt": str(row["content_text"] or "")[:900],
        } for row in rows]

    def create_proposal(self, guild_id: int, entry_id: int, proposed_answer: str,
                        *, created_by: int | None = None, rationale: str = "") -> int | None:
        if not self.available:
            return None
        proposed = self._safe_text(proposed_answer)
        reason = self._safe_text(rationale or "Manual candidate submitted for evidence review.", maximum=500)
        guild, entry = int(guild_id), int(entry_id)
        with self._lock:
            connection = self._connect()
            try:
                row = connection.execute(
                    "SELECT answer,approved_at FROM community_knowledge_entries WHERE guild_id=? AND id=?",
                    (guild, entry),
                ).fetchone()
                if row is None:
                    return None
                if proposed == str(row["answer"]):
                    raise ValueError("The proposed answer is identical to the currently approved answer.")
                self._ensure_baseline(connection, guild, entry, str(row["answer"]), float(row["approved_at"] or time.time()))
                sources = connection.execute(
                    "SELECT url FROM knowledge_entry_source_links WHERE guild_id=? AND entry_id=? ORDER BY url LIMIT 5",
                    (guild, entry),
                ).fetchall()
                evidence_diffs = self._entry_evidence_diffs(connection, guild, entry)
                cursor = connection.execute(
                    "INSERT INTO knowledge_evolution_proposals(guild_id,entry_id,base_answer,proposed_answer,"
                    "rationale,source_urls_json,status,created_by,created_at,evidence_diff_json) "
                    "VALUES(?,?,?,?,?,?,'pending',?,?,?)",
                    (guild, entry, str(row["answer"]), proposed, reason,
                     json.dumps([str(item["url"]) for item in sources]), created_by, time.time(),
                     json.dumps(evidence_diffs, ensure_ascii=False)),
                )
                connection.commit()
                return int(cursor.lastrowid)
            finally:
                connection.close()

    def get_proposal(self, guild_id: int, proposal_id: int) -> dict | None:
        if not self.available:
            return None
        with self._lock:
            connection = self._connect()
            try:
                row = connection.execute(
                    "SELECT * FROM knowledge_evolution_proposals WHERE guild_id=? AND id=?",
                    (int(guild_id), int(proposal_id)),
                ).fetchone()
                if row is None:
                    return None
                item = dict(row)
                try:
                    item["source_urls"] = json.loads(item.pop("source_urls_json") or "[]")
                except (TypeError, ValueError):
                    item["source_urls"] = []
                try:
                    item["evidence_diffs"] = json.loads(item.pop("evidence_diff_json") or "[]")
                except (TypeError, ValueError):
                    item["evidence_diffs"] = []
                return item
            finally:
                connection.close()

    def list_proposals(self, guild_id: int, *, limit: int = 10) -> list[dict]:
        if not self.available:
            return []
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT id,entry_id,proposed_answer,rationale,status,created_at "
                    "FROM knowledge_evolution_proposals WHERE guild_id=? "
                    "ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END,created_at DESC LIMIT ?",
                    (int(guild_id), max(1, min(int(limit), 20))),
                ).fetchall()
                return [dict(row) for row in rows]
            finally:
                connection.close()

    def review_proposal(self, guild_id: int, proposal_id: int, *, reviewer_id: int,
                        approve: bool, note: str = "") -> dict:
        if not self.available:
            return {"ok": False, "reason": "storage_unavailable"}
        guild, proposal = int(guild_id), int(proposal_id)
        review_note = " ".join(str(note or "").split())[:500]
        with self._lock:
            connection = self._connect()
            try:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute(
                    "SELECT * FROM knowledge_evolution_proposals WHERE guild_id=? AND id=?",
                    (guild, proposal),
                ).fetchone()
                if row is None:
                    connection.rollback()
                    return {"ok": False, "reason": "not_found"}
                if row["status"] != "pending":
                    connection.rollback()
                    return {"ok": False, "reason": "already_reviewed", "status": row["status"]}
                if approve:
                    entry = connection.execute(
                        "SELECT answer,approved_at FROM community_knowledge_entries WHERE guild_id=? AND id=?",
                        (guild, int(row["entry_id"])),
                    ).fetchone()
                    if entry is None or str(entry["answer"]) != str(row["base_answer"]):
                        connection.execute(
                            "UPDATE knowledge_evolution_proposals SET status='conflict',reviewed_by=?,reviewed_at=?,"
                            "review_note='Base answer changed since this proposal was created; create a fresh proposal.' "
                            "WHERE guild_id=? AND id=? AND status='pending'",
                            (int(reviewer_id), time.time(), guild, proposal),
                        )
                        connection.commit()
                        return {"ok": False, "reason": "base_changed"}
                    current_version = self._ensure_baseline(
                        connection, guild, int(row["entry_id"]), str(entry["answer"]),
                        float(entry["approved_at"] or time.time()),
                    )
                    next_version = current_version + 1
                    cursor = connection.execute(
                        "UPDATE community_knowledge_entries SET answer=?,approved_at=? "
                        "WHERE guild_id=? AND id=? AND answer=?",
                        (str(row["proposed_answer"]), time.time(), guild, int(row["entry_id"]), str(row["base_answer"])),
                    )
                    if cursor.rowcount != 1:
                        connection.rollback()
                        return {"ok": False, "reason": "base_changed"}
                    connection.execute(
                        "INSERT INTO knowledge_entry_versions(guild_id,entry_id,version,answer,change_reason,changed_by,created_at) "
                        "VALUES(?,?,?,?,?,?,?)",
                        (guild, int(row["entry_id"]), next_version, str(row["proposed_answer"]),
                         str(row["rationale"]), int(reviewer_id), time.time()),
                    )
                    # Evidence was reviewed against the previous answer; do not silently clear source flags.
                    connection.execute(
                        "UPDATE knowledge_entry_source_links SET needs_review=1,last_change_at=? "
                        "WHERE guild_id=? AND entry_id=?",
                        (time.time(), guild, int(row["entry_id"])),
                    )
                    status = "approved"
                else:
                    status = "rejected"
                connection.execute(
                    "UPDATE knowledge_evolution_proposals SET status=?,reviewed_by=?,reviewed_at=?,review_note=? "
                    "WHERE guild_id=? AND id=? AND status='pending'",
                    (status, int(reviewer_id), time.time(), review_note, guild, proposal),
                )
                connection.commit()
                return {"ok": True, "status": status, "entry_id": int(row["entry_id"])}
            except Exception:
                connection.rollback()
                raise
            finally:
                connection.close()

    def history(self, guild_id: int, entry_id: int, *, limit: int = 10) -> list[dict]:
        if not self.available:
            return []
        guild, entry = int(guild_id), int(entry_id)
        with self._lock:
            connection = self._connect()
            try:
                current = connection.execute(
                    "SELECT answer,approved_at FROM community_knowledge_entries WHERE guild_id=? AND id=?",
                    (guild, entry),
                ).fetchone()
                if current is None:
                    return []
                self._ensure_baseline(connection, guild, entry, str(current["answer"]), float(current["approved_at"] or time.time()))
                rows = connection.execute(
                    "SELECT version,answer,change_reason,changed_by,created_at "
                    "FROM knowledge_entry_versions WHERE guild_id=? AND entry_id=? ORDER BY version DESC LIMIT ?",
                    (guild, entry, max(1, min(int(limit), 20))),
                ).fetchall()
                connection.commit()
                return [dict(row) for row in rows]
            finally:
                connection.close()

    def rollback(self, guild_id: int, entry_id: int, version: int, *, reviewer_id: int) -> dict:
        if not self.available:
            return {"ok": False, "reason": "storage_unavailable"}
        guild, entry, target = int(guild_id), int(entry_id), int(version)
        with self._lock:
            connection = self._connect()
            try:
                connection.execute("BEGIN IMMEDIATE")
                current = connection.execute(
                    "SELECT answer,approved_at FROM community_knowledge_entries WHERE guild_id=? AND id=?",
                    (guild, entry),
                ).fetchone()
                target_row = connection.execute(
                    "SELECT answer FROM knowledge_entry_versions WHERE guild_id=? AND entry_id=? AND version=?",
                    (guild, entry, target),
                ).fetchone()
                if current is None or target_row is None:
                    connection.rollback()
                    return {"ok": False, "reason": "not_found"}
                current_version = self._ensure_baseline(
                    connection, guild, entry, str(current["answer"]), float(current["approved_at"] or time.time())
                )
                restored = str(target_row["answer"])
                if restored == str(current["answer"]):
                    connection.rollback()
                    return {"ok": False, "reason": "already_current"}
                now = time.time()
                cursor = connection.execute(
                    "UPDATE community_knowledge_entries SET answer=?,approved_at=? WHERE guild_id=? AND id=? AND answer=?",
                    (restored, now, guild, entry, str(current["answer"])),
                )
                if cursor.rowcount != 1:
                    connection.rollback()
                    return {"ok": False, "reason": "base_changed"}
                connection.execute(
                    "INSERT INTO knowledge_entry_versions(guild_id,entry_id,version,answer,change_reason,changed_by,created_at) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (guild, entry, current_version + 1, restored,
                     f"Rollback to version {target} (recorded as a new version)", int(reviewer_id), now),
                )
                connection.execute(
                    "UPDATE knowledge_entry_source_links SET needs_review=1,last_change_at=? WHERE guild_id=? AND entry_id=?",
                    (now, guild, entry),
                )
                connection.commit()
                return {"ok": True, "new_version": current_version + 1, "restored_version": target}
            except Exception:
                connection.rollback()
                raise
            finally:
                connection.close()
