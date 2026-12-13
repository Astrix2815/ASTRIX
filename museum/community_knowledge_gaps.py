"""Privacy-conscious capture of unanswered ASTRIX knowledge questions.

Capture is disabled per guild until a manager explicitly enables it. The store
keeps only sanitized question text and aggregate counts (never author/channel IDs),
expires old entries, and never promotes AI output into trusted knowledge.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import threading
import time
from urllib.parse import urlsplit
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
    "comment", "pourquoi", "quand", "où", "wie ", "warum",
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
    RESEARCH_RETENTION_SECONDS = 30 * 24 * 60 * 60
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
                    CREATE TABLE IF NOT EXISTS community_knowledge_entries (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        guild_id INTEGER NOT NULL,
                        question_hash TEXT NOT NULL,
                        question TEXT NOT NULL,
                        answer TEXT NOT NULL,
                        language TEXT NOT NULL,
                        game TEXT,
                        approved_at REAL NOT NULL,
                        UNIQUE(guild_id, question_hash)
                    );
                    CREATE INDEX IF NOT EXISTS idx_community_knowledge_entries_guild
                        ON community_knowledge_entries(guild_id, approved_at DESC);
                    CREATE TABLE IF NOT EXISTS knowledge_source_domains (
                        guild_id INTEGER NOT NULL,
                        domain TEXT NOT NULL,
                        added_at REAL NOT NULL,
                        PRIMARY KEY(guild_id, domain)
                    );
                    CREATE TABLE IF NOT EXISTS knowledge_external_sources (
                        guild_id INTEGER NOT NULL,
                        url TEXT NOT NULL,
                        domain TEXT NOT NULL,
                        added_at REAL NOT NULL,
                        PRIMARY KEY(guild_id, url)
                    );
                    CREATE INDEX IF NOT EXISTS idx_knowledge_external_sources_guild
                        ON knowledge_external_sources(guild_id, added_at DESC);
                    CREATE TABLE IF NOT EXISTS knowledge_source_snapshots (
                        guild_id INTEGER NOT NULL,
                        url TEXT NOT NULL,
                        content_hash TEXT,
                        title TEXT,
                        updated_at TEXT,
                        freshness TEXT NOT NULL DEFAULT 'unknown',
                        last_checked REAL NOT NULL,
                        last_changed REAL,
                        last_status TEXT NOT NULL DEFAULT 'baseline',
                        last_error TEXT,
                        PRIMARY KEY(guild_id, url)
                    );
                    CREATE INDEX IF NOT EXISTS idx_knowledge_source_snapshots_guild
                        ON knowledge_source_snapshots(guild_id, last_checked DESC);
                    CREATE TABLE IF NOT EXISTS knowledge_entry_source_links (
                        guild_id INTEGER NOT NULL,
                        entry_id INTEGER NOT NULL,
                        url TEXT NOT NULL,
                        source_hash TEXT,
                        linked_at REAL NOT NULL,
                        needs_review INTEGER NOT NULL DEFAULT 0,
                        last_change_at REAL,
                        PRIMARY KEY(guild_id, entry_id, url)
                    );
                    CREATE INDEX IF NOT EXISTS idx_knowledge_entry_source_review
                        ON knowledge_entry_source_links(guild_id, needs_review, entry_id);
                    CREATE TABLE IF NOT EXISTS knowledge_research_proposals (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        guild_id INTEGER NOT NULL,
                        gap_id INTEGER NOT NULL,
                        question TEXT NOT NULL,
                        dossier_json TEXT NOT NULL,
                        created_at REAL NOT NULL,
                        status TEXT NOT NULL DEFAULT 'pending'
                    );
                    CREATE INDEX IF NOT EXISTS idx_knowledge_research_proposals_guild
                        ON knowledge_research_proposals(guild_id, created_at DESC);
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
                connection.execute(
                    "DELETE FROM knowledge_research_proposals WHERE guild_id=?",
                    (int(guild_id or 0),),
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
        # Keep identical wording separate when it belongs to a different language or game.
        # This prevents same phrases in HSR/ZZZ or translated variants from overwriting context.
        identity = "\0".join((str(language or "en").casefold(), str(game or "").casefold(), value.casefold()))
        digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()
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
                    (guild, self.MAX_PER_GUILD),
                ).fetchall()
                connection.commit()
                output = []
                for row in rows:
                    item = dict(row)
                    occurrences = max(1, int(item.get("occurrences", 1)))
                    age_days = max(0.0, (now - float(item.get("last_seen") or now)) / 86400.0)
                    frequency_score = min(1.0, math.log1p(occurrences) / math.log1p(10))
                    recency_score = math.exp(-age_days / 7.0)
                    score = round(0.65 * frequency_score + 0.35 * recency_score, 3)
                    item["priority_score"] = score
                    item["priority"] = "P1" if score >= 0.75 else ("P2" if score >= 0.45 else "P3")
                    reasons = []
                    if occurrences >= 3:
                        reasons.append(f"asked {occurrences} times")
                    if age_days <= 2:
                        reasons.append("recently asked")
                    elif age_days >= 14:
                        reasons.append("older unresolved question")
                    item["priority_reasons"] = reasons or ["single unresolved question"]
                    output.append(item)
                output.sort(key=lambda item: (item["priority_score"], item["last_seen"]), reverse=True)
                return output[:max(1, min(int(limit), self.MAX_PER_GUILD))]
            finally:
                connection.close()

    def research_recommendations(self, guild_id: int, command_catalog=(), *, limit: int = 5) -> list[dict]:
        """Rank recurring questions and classify their coverage in the local corpus."""
        candidates = self.list_pending(guild_id, limit=20)
        recommendations = []
        for gap in candidates:
            dossier = self.research(guild_id, int(gap["id"]), command_catalog)
            sources = dossier.get("sources", [])
            reliability = dossier.get("reliability", {})
            best_match = max((float(source.get("score") or 0) for source in sources), default=0.0)
            independent = int(reliability.get("independent_source_count", 0) or 0)
            freshness = str(reliability.get("freshness") or "unknown")
            if not sources:
                coverage = "missing"
                action = "Research this topic; no matching local evidence was found."
            elif best_match < 0.50 or independent < 2:
                coverage = "weak"
                action = "Find stronger or independently corroborated sources."
            elif freshness in {"stale", "aging", "unknown"}:
                coverage = "review"
                action = "Review source freshness and verify whether the facts remain current."
            else:
                coverage = "partial"
                action = "Check whether the current sources fully answer the question."
            item = dict(gap)
            item.update({
                "coverage": coverage,
                "recommended_action": action,
                "matched_sources": len(sources),
                "independent_sources": independent,
                "best_match": round(best_match, 3),
                "freshness": freshness,
            })
            recommendations.append(item)
        coverage_rank = {"missing": 0, "weak": 1, "review": 2, "partial": 3}
        recommendations.sort(
            key=lambda item: (coverage_rank.get(item["coverage"], 4), -item["priority_score"]),
        )
        return recommendations[:max(1, min(int(limit), 10))]

    @staticmethod
    def _topic_tokens(question: str) -> set[str]:
        """Create conservative multilingual topic tokens without retaining raw chat."""
        stop = {
            "en": {"what", "whats", "how", "does", "do", "is", "are", "the", "a", "an", "to", "for", "in", "of", "and", "can", "i", "you"},
            "vi": {"là", "gì", "như", "thế", "nào", "cách", "của", "có", "thể", "cho", "với", "trong", "và", "hay", "mình", "tôi"},
            "es": {"que", "qué", "como", "cómo", "para", "por", "con", "una", "uno", "los", "las", "del"},
            "fr": {"que", "quoi", "comment", "pour", "avec", "dans", "une", "des", "les", "est"},
            "de": {"was", "wie", "ist", "der", "die", "das", "und", "mit", "für", "ein"},
            "ja": {"です", "ます", "する", "ある", "これ", "それ"},
            "ko": {"이", "가", "은", "는", "을", "를", "어떻게", "무엇"},
            "zh": {"什么", "怎么", "如何", "为什么", "是", "的", "吗"},
        }
        text = str(question or "").casefold()
        tokens = re.findall(r"[a-z0-9]+|[\u00c0-\u024f]+|[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]+", text)
        blocked = set().union(*stop.values())
        return {token for token in tokens if len(token) > 1 and token not in blocked and not token.isdigit()}

    def topic_intelligence(self, guild_id: int, *, limit: int = 8) -> list[dict]:
        """Cluster only explicitly captured unanswered questions into privacy-safe topics."""
        gaps = self.list_pending(guild_id, limit=self.MAX_PER_GUILD)
        clusters: list[dict] = []
        for gap in gaps:
            tokens = self._topic_tokens(gap.get("question", ""))
            if not tokens:
                continue
            language = str(gap.get("language") or "en")
            game = str(gap.get("game") or "")
            best = None
            best_overlap = 0.0
            for cluster in clusters:
                if cluster["language"] != language or cluster["game"] != game:
                    continue
                shared = tokens & cluster["_tokens"]
                overlap = len(shared) / max(1, min(len(tokens), len(cluster["_tokens"])))
                if len(shared) >= 2 and overlap >= 0.50 and overlap > best_overlap:
                    best, best_overlap = cluster, overlap
            if best is None:
                best = {
                    "topic": str(gap.get("question") or "")[:110],
                    "language": language,
                    "game": game or None,
                    "question_count": 0,
                    "occurrences": 0,
                    "latest_seen": float(gap.get("last_seen") or 0),
                    "priority_score": 0.0,
                    "gap_ids": [],
                    "_tokens": set(),
                    "_first_seen": float(gap.get("first_seen") or 0),
                }
                clusters.append(best)
            best["question_count"] += 1
            best["occurrences"] += int(gap.get("occurrences") or 1)
            best["latest_seen"] = max(best["latest_seen"], float(gap.get("last_seen") or 0))
            best["_first_seen"] = min(best["_first_seen"], float(gap.get("first_seen") or best["_first_seen"]))
            best["gap_ids"].append(int(gap["id"]))
            best["_tokens"].update(tokens)
            if len(tokens) > len(self._topic_tokens(best["topic"])):
                best["topic"] = str(gap.get("question") or "")[:110]
        quality_rows = []
        if self.available and clusters:
            with self._lock:
                connection = self._connect()
                try:
                    try:
                        quality_rows = connection.execute(
                            "SELECT question,risk_score,risk_level,vote FROM ai_answer_quality "
                            "WHERE guild_id=? AND updated_at>=? LIMIT 2000",
                            (int(guild_id or 0), time.time() - 90 * 86400),
                        ).fetchall()
                    except sqlite3.OperationalError:
                        quality_rows = []
                finally:
                    connection.close()
        now = time.time()
        for cluster in clusters:
            age_days = max(0.0, (now - cluster["latest_seen"]) / 86400.0)
            frequency = min(1.0, math.log1p(cluster["occurrences"]) / math.log1p(20))
            recency = math.exp(-age_days / 7.0)
            breadth = min(1.0, cluster["question_count"] / 5.0)
            matched_quality = []
            for quality in quality_rows:
                quality_tokens = self._topic_tokens(quality["question"])
                shared = cluster["_tokens"] & quality_tokens
                overlap = len(shared) / max(1, min(len(cluster["_tokens"]), len(quality_tokens)))
                if len(shared) >= 2 and overlap >= 0.50:
                    matched_quality.append(quality)
            high_risk = sum(
                1 for item in matched_quality
                if int(item["risk_score"] or 0) >= 50
                or str(item["risk_level"] or "").casefold() in {"high", "critical"}
            )
            negative_feedback = sum(
                1 for item in matched_quality
                if str(item["vote"] or "").casefold() in {"incorrect", "incomplete"}
            )
            quality_rate = high_risk / len(matched_quality) if matched_quality else 0.0
            feedback_rate = negative_feedback / len(matched_quality) if matched_quality else 0.0
            cluster["answers_observed"] = len(matched_quality)
            cluster["high_risk_answers"] = high_risk
            cluster["negative_feedback"] = negative_feedback
            cluster["low_confidence_rate"] = round(quality_rate, 3) if matched_quality else None
            cluster["negative_feedback_rate"] = round(feedback_rate, 3) if matched_quality else None
            cluster["priority_score"] = round(
                0.45 * frequency + 0.25 * recency + 0.10 * breadth + 0.20 * quality_rate, 3
            )
            cluster["priority"] = "P1" if cluster["priority_score"] >= 0.75 else (
                "P2" if cluster["priority_score"] >= 0.45 else "P3"
            )
            cluster["age_days"] = round(age_days, 1)
            cluster["gap_ids"] = sorted(cluster["gap_ids"])
            del cluster["_tokens"]
            del cluster["_first_seen"]
        clusters.sort(key=lambda item: (item["priority_score"], item["occurrences"]), reverse=True)
        return clusters[:max(1, min(int(limit), 20))]

    def approve(self, guild_id: int, gap_id: int, answer: str) -> int | None:
        """Promote one pending question only after an explicit manager review."""
        if not self.available:
            return None
        value = " ".join(str(answer or "").split()).strip()
        value = re.sub(r"<@!?\d+>", "@user", value)
        value = re.sub(r"@everyone|@here", "@\u200b", value, flags=re.I)
        if not value or len(value) > 1600:
            raise ValueError("Approved answers must contain 1–1600 characters.")
        if any(pattern.search(value) for pattern in _SECRET_PATTERNS):
            raise ValueError("Do not publish passwords, API keys, tokens, or private credentials.")
        guild = int(guild_id or 0)
        with self._lock:
            connection = self._connect()
            try:
                row = connection.execute(
                    "SELECT question_hash,question,language,game FROM knowledge_gaps "
                    "WHERE guild_id=? AND id=?",
                    (guild, int(gap_id)),
                ).fetchone()
                if row is None:
                    return None
                now = time.time()
                proposal_row = connection.execute(
                    "SELECT dossier_json FROM knowledge_research_proposals "
                    "WHERE guild_id=? AND gap_id=? AND status='pending' "
                    "ORDER BY created_at DESC LIMIT 1",
                    (guild, int(gap_id)),
                ).fetchone()
                proposal_dossier = {}
                if proposal_row:
                    try:
                        proposal_dossier = json.loads(proposal_row["dossier_json"] or "{}")
                    except (TypeError, ValueError):
                        proposal_dossier = {}
                connection.execute(
                    "INSERT INTO community_knowledge_entries(guild_id,question_hash,question,"
                    "answer,language,game,approved_at) VALUES(?,?,?,?,?,?,?) "
                    "ON CONFLICT(guild_id,question_hash) DO UPDATE SET "
                    "question=excluded.question,answer=excluded.answer,language=excluded.language,"
                    "game=excluded.game,approved_at=excluded.approved_at",
                    (guild, row["question_hash"], row["question"], value,
                     row["language"], row["game"], now),
                )
                entry = connection.execute(
                    "SELECT id FROM community_knowledge_entries "
                    "WHERE guild_id=? AND question_hash=?",
                    (guild, row["question_hash"]),
                ).fetchone()
                external_pages = proposal_dossier.get("external_pages", [])
                if proposal_row:
                    # A newly reviewed dossier replaces the previous evidence set.
                    connection.execute(
                        "DELETE FROM knowledge_entry_source_links WHERE guild_id=? AND entry_id=?",
                        (guild, int(entry["id"])),
                    )
                else:
                    # A manual answer without a fresh dossier must not inherit old sources as if they support it.
                    connection.execute(
                        "UPDATE knowledge_entry_source_links SET needs_review=1,last_change_at=? "
                        "WHERE guild_id=? AND entry_id=?",
                        (now, guild, int(entry["id"])),
                    )
                from museum.community_external_sources import page_fingerprint
                for page in external_pages[:5] if isinstance(external_pages, list) else []:
                    source_url = str(page.get("url") or "").strip()
                    if not source_url:
                        continue
                    # Pin the hash of the exact page text that was reviewed in this proposal.
                    source_hash = page_fingerprint(page)
                    connection.execute(
                        "INSERT OR REPLACE INTO knowledge_entry_source_links "
                        "(guild_id,entry_id,url,source_hash,linked_at,needs_review,last_change_at) "
                        "VALUES(?,?,?,?,?,0,NULL)",
                        (guild, int(entry["id"]), source_url, source_hash, now),
                    )
                connection.execute(
                    "DELETE FROM knowledge_gaps WHERE guild_id=? AND id=?",
                    (guild, int(gap_id)),
                )
                connection.execute(
                    "UPDATE knowledge_research_proposals SET status='reviewed' "
                    "WHERE guild_id=? AND gap_id=? AND status='pending'",
                    (guild, int(gap_id)),
                )
                connection.commit()
                return int(entry["id"])
            finally:
                connection.close()

    def retrieve_approved_answer(self, guild_id: int, query: str,
                                 language: str = "en", game: str | None = None) -> str | None:
        """Return a reviewed answer only for a strong, same-language and game match."""
        if not self.available or not str(query or "").strip():
            return None
        guild = int(guild_id or 0)
        if guild <= 0:
            return None
        from museum.community_retrieval import _tokens
        query_tokens = set(_tokens(query, language))
        if len(query_tokens) < 2:
            return None
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT question,answer,language,game FROM community_knowledge_entries "
                    "WHERE guild_id=? ORDER BY approved_at DESC LIMIT 100",
                    (guild,),
                ).fetchall()
            finally:
                connection.close()
        ranked = []
        normalized_query = " ".join(str(query).casefold().split())
        for row in rows:
            if str(row["language"] or "en") != str(language or "en"):
                continue
            if row["game"] and str(row["game"]) != str(game or ""):
                continue
            question = str(row["question"])
            terms = set(_tokens(question, language))
            overlap = query_tokens & terms
            if len(overlap) < 2:
                continue
            coverage = len(overlap) / max(1, len(query_tokens))
            precision = len(overlap) / max(1, len(terms))
            score = (2 * coverage * precision) / max(0.001, coverage + precision)
            exact = normalized_query == " ".join(question.casefold().split())
            if exact or (coverage >= 0.45 and precision >= 0.45):
                ranked.append((2.0 if exact else score, str(row["answer"])))
        ranked.sort(key=lambda item: item[0], reverse=True)
        if not ranked:
            return None
        if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < 0.08:
            return None
        return ranked[0][1]

    def research(self, guild_id: int, gap_id: int, command_catalog=()) -> dict:
        """Build a source-labelled evidence dossier for one pending question.

        This reads only the maintained local ASTRIX knowledge corpus. It does
        not browse the web, generate facts, or approve/promote an answer.
        """
        if not self.available:
            return {"available": False, "sources": [], "reliability": {}}
        with self._lock:
            connection = self._connect()
            try:
                row = connection.execute(
                    "SELECT id,question,language,game,occurrences FROM knowledge_gaps "
                    "WHERE guild_id=? AND id=?",
                    (int(guild_id or 0), int(gap_id)),
                ).fetchone()
            finally:
                connection.close()
        if row is None:
            return {"available": True, "found": False, "sources": [], "reliability": {}}

        from museum.community_retrieval import retrieve_repository_documents
        from museum.community_source_reliability import assess_source, summarize_reliability

        matches = retrieve_repository_documents(
            str(row["question"]), str(row["language"] or "en"),
            str(row["game"]) if row["game"] else None,
            command_catalog, limit=6, min_score=0.35,
        )
        sources = []
        reliability_items = []
        for score, document in matches:
            provenance = assess_source(
                document.id, document.kind, document.source, document.updated_at
            )
            reliability_items.append(provenance)
            sources.append({
                "id": document.id,
                "title": document.title,
                "kind": document.kind,
                "score": round(float(score), 3),
                "source": document.source,
                "facts": document.content[:900],
                "authority_score": provenance.authority_score,
                "freshness": provenance.freshness,
                "updated_at": provenance.updated_at,
                "independence_group": provenance.independence_group,
            })
        reliability = summarize_reliability(reliability_items)
        if reliability_items:
            freshness_rank = {"fresh": 0, "unknown": 1, "aging": 2, "stale": 3}
            reliability["freshness"] = max(
                (item.freshness for item in reliability_items),
                key=lambda value: freshness_rank.get(value, 3),
            )
        return {
            "available": True,
            "found": True,
            "question": str(row["question"]),
            "language": str(row["language"] or "en"),
            "game": str(row["game"]) if row["game"] else None,
            "occurrences": int(row["occurrences"]),
            "sources": sources,
            "reliability": reliability,
            "human_review_required": True,
            "auto_approved": False,
        }

    def allow_source_domain(self, guild_id: int, domain: str) -> bool:
        if not self.available:
            return False
        from museum.community_external_sources import normalize_url
        _, host = normalize_url(f"https://{str(domain or '').strip()}/")
        with self._lock:
            connection = self._connect()
            try:
                connection.execute(
                    "INSERT OR IGNORE INTO knowledge_source_domains(guild_id,domain,added_at) VALUES(?,?,?)",
                    (int(guild_id), host, time.time()),
                )
                connection.commit()
                return True
            finally:
                connection.close()

    def disallow_source_domain(self, guild_id: int, domain: str) -> bool:
        if not self.available:
            return False
        host = str(domain or "").casefold().strip().rstrip(".")
        with self._lock:
            connection = self._connect()
            try:
                connection.execute("DELETE FROM knowledge_source_domains WHERE guild_id=? AND domain=?",
                                   (int(guild_id), host))
                urls = connection.execute(
                    "SELECT url FROM knowledge_external_sources WHERE guild_id=? AND domain=?",
                    (int(guild_id), host),
                ).fetchall()
                connection.execute("DELETE FROM knowledge_external_sources WHERE guild_id=? AND domain=?",
                                   (int(guild_id), host))
                connection.executemany(
                    "UPDATE knowledge_entry_source_links SET needs_review=1,last_change_at=? "
                    "WHERE guild_id=? AND url=?",
                    [(time.time(), int(guild_id), row["url"]) for row in urls],
                )
                connection.executemany(
                    "DELETE FROM knowledge_source_snapshots WHERE guild_id=? AND url=?",
                    [(int(guild_id), row["url"]) for row in urls],
                )
                connection.commit()
                return True
            finally:
                connection.close()

    def list_source_domains(self, guild_id: int) -> list[str]:
        if not self.available:
            return []
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT domain FROM knowledge_source_domains WHERE guild_id=? ORDER BY domain",
                    (int(guild_id),),
                ).fetchall()
                return [str(row["domain"]) for row in rows]
            finally:
                connection.close()

    def add_external_source(self, guild_id: int, url: str) -> str:
        if not self.available:
            raise RuntimeError("Knowledge storage is unavailable.")
        from museum.community_external_sources import normalize_url
        clean_url, host = normalize_url(url)
        with self._lock:
            connection = self._connect()
            try:
                allowed = connection.execute(
                    "SELECT 1 FROM knowledge_source_domains WHERE guild_id=? AND domain=?",
                    (int(guild_id), host),
                ).fetchone()
                if not allowed:
                    raise ValueError(f"Domain {host} is not allowlisted. Allow it first.")
                count = connection.execute(
                    "SELECT COUNT(*) AS n FROM knowledge_external_sources WHERE guild_id=?",
                    (int(guild_id),),
                ).fetchone()["n"]
                exists = connection.execute(
                    "SELECT 1 FROM knowledge_external_sources WHERE guild_id=? AND url=?",
                    (int(guild_id), clean_url),
                ).fetchone()
                if not exists and int(count) >= 5:
                    raise ValueError("A server can register at most 5 external source URLs.")
                connection.execute(
                    "INSERT OR IGNORE INTO knowledge_external_sources(guild_id,url,domain,added_at) VALUES(?,?,?,?)",
                    (int(guild_id), clean_url, host, time.time()),
                )
                connection.commit()
                return clean_url
            finally:
                connection.close()

    def remove_external_source(self, guild_id: int, url: str) -> bool:
        if not self.available:
            return False
        from museum.community_external_sources import normalize_url
        clean_url, _ = normalize_url(url)
        with self._lock:
            connection = self._connect()
            try:
                cursor = connection.execute(
                    "DELETE FROM knowledge_external_sources WHERE guild_id=? AND url=?",
                    (int(guild_id), clean_url),
                )
                connection.execute(
                    "UPDATE knowledge_entry_source_links SET needs_review=1,last_change_at=? "
                    "WHERE guild_id=? AND url=?",
                    (time.time(), int(guild_id), clean_url),
                )
                connection.execute(
                    "DELETE FROM knowledge_source_snapshots WHERE guild_id=? AND url=?",
                    (int(guild_id), clean_url),
                )
                connection.commit()
                return cursor.rowcount == 1
            finally:
                connection.close()

    def list_external_sources(self, guild_id: int) -> list[dict]:
        if not self.available:
            return []
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT url,domain,added_at FROM knowledge_external_sources "
                    "WHERE guild_id=? ORDER BY added_at DESC",
                    (int(guild_id),),
                ).fetchall()
                return [dict(row) for row in rows]
            finally:
                connection.close()

    def list_source_guild_ids(self, *, limit: int = 100) -> list[int]:
        if not self.available:
            return []
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT DISTINCT guild_id FROM knowledge_external_sources ORDER BY guild_id LIMIT ?",
                    (max(1, min(int(limit), 500)),),
                ).fetchall()
                return [int(row["guild_id"]) for row in rows]
            finally:
                connection.close()

    def record_external_source_check(self, guild_id: int, page: dict) -> dict:
        """Persist a source snapshot and report meaningful transitions."""
        if not self.available:
            return {"available": False, "changed": False, "first_seen": False}
        from museum.community_external_sources import page_fingerprint, page_freshness
        url = str(page["url"])
        digest = page_fingerprint(page)
        freshness = page_freshness(page.get("updated_at"))
        now = time.time()
        with self._lock:
            connection = self._connect()
            try:
                old = connection.execute(
                    "SELECT * FROM knowledge_source_snapshots WHERE guild_id=? AND url=?",
                    (int(guild_id), url),
                ).fetchone()
                first_seen = old is None or not old["content_hash"]
                changed = bool(old and old["content_hash"] and old["content_hash"] != digest)
                became_stale = bool(old and old["freshness"] != "stale" and freshness == "stale")
                became_unknown = bool(old and old["freshness"] == "fresh" and freshness == "unknown")
                last_changed = now if changed else (old["last_changed"] if old else None)
                affected_entries = []
                linked_mismatch = connection.execute(
                    "SELECT entry_id FROM knowledge_entry_source_links "
                    "WHERE guild_id=? AND url=? AND source_hash<>? AND needs_review=0",
                    (int(guild_id), url, digest),
                ).fetchall()
                if became_stale or became_unknown:
                    affected = connection.execute(
                        "SELECT entry_id FROM knowledge_entry_source_links "
                        "WHERE guild_id=? AND url=? AND needs_review=0",
                        (int(guild_id), url),
                    ).fetchall()
                    connection.execute(
                        "UPDATE knowledge_entry_source_links SET needs_review=1,last_change_at=? "
                        "WHERE guild_id=? AND url=? AND needs_review=0",
                        (now, int(guild_id), url),
                    )
                elif changed or linked_mismatch:
                    affected = connection.execute(
                        "SELECT entry_id FROM knowledge_entry_source_links "
                        "WHERE guild_id=? AND url=? AND source_hash<>? AND needs_review=0",
                        (int(guild_id), url, digest),
                    ).fetchall()
                    connection.execute(
                        "UPDATE knowledge_entry_source_links SET needs_review=1,last_change_at=? "
                        "WHERE guild_id=? AND url=? AND source_hash<>? AND needs_review=0",
                        (now, int(guild_id), url, digest),
                    )
                else:
                    affected = []
                affected_entries = [int(item["entry_id"]) for item in affected]
                connection.execute(
                    "INSERT INTO knowledge_source_snapshots "
                    "(guild_id,url,content_hash,title,updated_at,freshness,last_checked,last_changed,last_status,last_error) "
                    "VALUES(?,?,?,?,?,?,?,?,?,NULL) "
                    "ON CONFLICT(guild_id,url) DO UPDATE SET content_hash=excluded.content_hash, "
                    "title=excluded.title, updated_at=excluded.updated_at, freshness=excluded.freshness, "
                    "last_checked=excluded.last_checked, last_changed=excluded.last_changed, "
                    "last_status='ok', last_error=NULL",
                    (int(guild_id), url, digest, str(page.get("title", ""))[:180],
                     page.get("updated_at"), freshness, now, last_changed, "ok"),
                )
                connection.commit()
                return {
                    "available": True, "first_seen": first_seen, "changed": changed,
                    "affected_entry_ids": affected_entries,
                    "became_stale": became_stale, "became_unknown": became_unknown,
                    "previous_updated_at": old["updated_at"] if old else None,
                    "updated_at": page.get("updated_at"), "freshness": freshness,
                    "title": str(page.get("title", ""))[:180], "url": url,
                }
            finally:
                connection.close()

    def record_external_source_failure(self, guild_id: int, url: str, error: str) -> bool:
        """Record fetch failure; return True only for the first failure in a streak."""
        if not self.available:
            return False
        with self._lock:
            connection = self._connect()
            try:
                old = connection.execute(
                    "SELECT last_status FROM knowledge_source_snapshots WHERE guild_id=? AND url=?",
                    (int(guild_id), str(url)),
                ).fetchone()
                first_failure = old is None or old["last_status"] != "error"
                now = time.time()
                connection.execute(
                    "INSERT INTO knowledge_source_snapshots "
                    "(guild_id,url,last_checked,last_status,last_error,freshness) VALUES(?,?,?,'error',?,'unknown') "
                    "ON CONFLICT(guild_id,url) DO UPDATE SET last_checked=excluded.last_checked, "
                    "last_status='error', last_error=excluded.last_error",
                    (int(guild_id), str(url), now, str(error)[:240]),
                )
                connection.commit()
                return first_failure
            finally:
                connection.close()

    def list_source_snapshots(self, guild_id: int, *, limit: int = 5) -> list[dict]:
        if not self.available:
            return []
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT url,title,updated_at,freshness,last_checked,last_changed,last_status,last_error "
                    "FROM knowledge_source_snapshots WHERE guild_id=? ORDER BY last_checked DESC LIMIT ?",
                    (int(guild_id), max(1, min(int(limit), 10))),
                ).fetchall()
                return [dict(row) for row in rows]
            finally:
                connection.close()

    def save_research_proposal(self, guild_id: int, gap_id: int,
                               question: str, dossier: dict) -> int | None:
        if not self.available:
            return None
        with self._lock:
            connection = self._connect()
            try:
                cursor = connection.execute(
                    "INSERT INTO knowledge_research_proposals(guild_id,gap_id,question,dossier_json,created_at,status) "
                    "VALUES(?,?,?,?,?,'pending')",
                    (int(guild_id), int(gap_id), str(question)[:280],
                     json.dumps(dossier, ensure_ascii=False)[:100000], time.time()),
                )
                connection.commit()
                return int(cursor.lastrowid)
            finally:
                connection.close()

    def list_research_proposals(self, guild_id: int, *, limit: int = 5) -> list[dict]:
        if not self.available:
            return []
        with self._lock:
            connection = self._connect()
            try:
                connection.execute(
                    "DELETE FROM knowledge_research_proposals WHERE guild_id=? AND created_at<?",
                    (int(guild_id), time.time() - self.RESEARCH_RETENTION_SECONDS),
                )
                rows = connection.execute(
                    "SELECT id,gap_id,question,dossier_json,created_at,status "
                    "FROM knowledge_research_proposals WHERE guild_id=? AND status='pending' "
                    "ORDER BY created_at DESC LIMIT ?",
                    (int(guild_id), max(1, min(int(limit), 10))),
                ).fetchall()
                output = []
                for row in rows:
                    item = dict(row)
                    try:
                        item["dossier"] = json.loads(item.pop("dossier_json"))
                    except (TypeError, ValueError):
                        item["dossier"] = {}
                    output.append(item)
                return output
            finally:
                connection.close()

    def list_entries(self, guild_id: int, *, limit: int = 10) -> list[dict]:
        if not self.available:
            return []
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT id,question,answer,language,game,approved_at "
                    "FROM community_knowledge_entries WHERE guild_id=? "
                    "ORDER BY approved_at DESC LIMIT ?",
                    (int(guild_id or 0), max(1, min(int(limit), 20))),
                ).fetchall()
                return [dict(row) for row in rows]
            finally:
                connection.close()

    @staticmethod
    def _integrity_tokens(value: str) -> set[str]:
        stop = {"what", "how", "does", "do", "is", "are", "the", "a", "an", "to", "for",
                "in", "of", "and", "can", "with", "from", "this", "that", "it",
                "là", "gì", "như", "thế", "nào", "của", "có", "và", "cho", "với"}
        tokens = re.findall(
            r"[a-z0-9]+|[\u00c0-\u024f]+|[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]+",
            str(value or "").casefold(),
        )
        return {token for token in tokens if len(token) > 1 and token not in stop and not token.isdigit()}

    @staticmethod
    def _integrity_markers(value: str) -> tuple[set[str], set[str]]:
        text = str(value or "").casefold()
        numbers = set(re.findall(r"(?<![\w.])\d+(?:[.,]\d+)?%?", text))
        negative = bool(re.search(
            r"\b(?:not|never|no|cannot|can't|doesn't|isn't|without|false|"
            r"không|chẳng|chưa|khong|khong the|"
            r"nunca|no|ne|pas|nicht|kein|нет)\b", text
        ))
        return numbers, ({"negative"} if negative else {"positive"})

    def integrity_audit(self, guild_id: int, *, limit: int = 8,
                        aging_days: int = 180) -> dict:
        """Return conservative possible conflicts and stale-evidence review candidates."""
        if not self.available:
            return {"available": False, "conflicts": [], "review": [], "aging_days": aging_days}
        guild = int(guild_id or 0)
        now = time.time()
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT id,question,answer,language,game,approved_at "
                    "FROM community_knowledge_entries WHERE guild_id=? "
                    "ORDER BY approved_at DESC LIMIT 200", (guild,)
                ).fetchall()
                links = connection.execute(
                    "SELECT l.entry_id,l.url,l.needs_review,l.last_change_at,s.freshness,"
                    "EXISTS(SELECT 1 FROM knowledge_external_sources x "
                    "WHERE x.guild_id=l.guild_id AND x.url=l.url) AS monitored "
                    "FROM knowledge_entry_source_links l LEFT JOIN knowledge_source_snapshots s "
                    "ON s.guild_id=l.guild_id AND s.url=l.url WHERE l.guild_id=?",
                    (guild,),
                ).fetchall()
            finally:
                connection.close()

        source_by_entry: dict[int, list[dict]] = {}
        for link in links:
            source_by_entry.setdefault(int(link["entry_id"]), []).append(dict(link))
        entries = [dict(row) for row in rows]
        conflicts = []
        for index, left in enumerate(entries):
            left_tokens = self._integrity_tokens(left["question"] + " " + left["answer"])
            if len(left_tokens) < 2:
                continue
            left_numbers, left_polarity = self._integrity_markers(left["answer"])
            for right in entries[index + 1:]:
                if (str(left.get("language") or "") != str(right.get("language") or "")
                        or str(left.get("game") or "") != str(right.get("game") or "")):
                    continue
                right_tokens = self._integrity_tokens(right["question"] + " " + right["answer"])
                shared = left_tokens & right_tokens
                denominator = min(len(left_tokens), len(right_tokens))
                overlap = len(shared) / denominator if denominator else 0.0
                if len(shared) < 2 or overlap < 0.60:
                    continue
                right_numbers, right_polarity = self._integrity_markers(right["answer"])
                reasons = []
                if left_numbers and right_numbers and left_numbers.isdisjoint(right_numbers):
                    reasons.append("different numeric values")
                if left_polarity != right_polarity:
                    reasons.append("opposite explicit polarity")
                if reasons:
                    conflicts.append({
                        "entry_ids": [int(left["id"]), int(right["id"])],
                        "question": str(left["question"])[:180],
                        "other_question": str(right["question"])[:180],
                        "reason": ", ".join(reasons),
                        "confidence": "possible — lexical heuristic",
                    })
                    if len(conflicts) >= max(1, min(int(limit), 20)):
                        break
            if len(conflicts) >= max(1, min(int(limit), 20)):
                break

        review = []
        cutoff = now - max(1, int(aging_days)) * 86400
        for entry in entries:
            evidence = source_by_entry.get(int(entry["id"]), [])
            flagged = [item for item in evidence if item["needs_review"]]
            stale = [item for item in evidence if str(item.get("freshness") or "").casefold() == "stale"]
            aging = float(entry["approved_at"] or now) < cutoff
            if flagged or stale or aging:
                review.append({
                    "id": int(entry["id"]),
                    "question": str(entry["question"])[:180],
                    "reasons": (["source changed/removed or requires review"] if flagged else [])
                               + (["linked source marked stale"] if stale else [])
                               + ([f"approved over {int(aging_days)} days ago"] if aging else []),
                    "source_count": len(evidence),
                })
        return {
            "available": True,
            "conflicts": conflicts,
            "review": review[:max(1, min(int(limit), 20))],
            "aging_days": int(aging_days),
            "entries_checked": len(entries),
        }

    def evidence_assessments(self, guild_id: int, *, limit: int = 10) -> list[dict]:
        """Score evidence coverage transparently; this is not a truth probability."""
        if not self.available:
            return []
        now = time.time()
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT e.id,e.question,e.answer,e.language,e.game,e.approved_at,"
                    "l.url,l.needs_review,s.freshness,"
                    "EXISTS(SELECT 1 FROM knowledge_external_sources x "
                    "WHERE x.guild_id=l.guild_id AND x.url=l.url) AS monitored "
                    "FROM community_knowledge_entries e "
                    "LEFT JOIN knowledge_entry_source_links l "
                    "ON l.guild_id=e.guild_id AND l.entry_id=e.id "
                    "LEFT JOIN knowledge_source_snapshots s "
                    "ON s.guild_id=l.guild_id AND s.url=l.url "
                    "WHERE e.guild_id=? ORDER BY e.approved_at DESC LIMIT 400",
                    (int(guild_id or 0),),
                ).fetchall()
            finally:
                connection.close()

        grouped: dict[int, dict] = {}
        for row in rows:
            entry_id = int(row["id"])
            item = grouped.setdefault(entry_id, {
                "id": entry_id, "question": str(row["question"])[:180],
                "language": row["language"], "game": row["game"],
                "approved_at": float(row["approved_at"] or now),
                "domains": set(), "urls": set(), "freshness": [],
                "needs_review": False, "unmonitored": False,
            })
            if row["url"]:
                url = str(row["url"])
                item["urls"].add(url)
                try:
                    host = (urlsplit(url).hostname or "").casefold()
                except ValueError:
                    host = ""
                if host:
                    item["domains"].add(host.removeprefix("www."))
                item["freshness"].append(str(row["freshness"] or "unknown").casefold())
                item["needs_review"] = item["needs_review"] or bool(row["needs_review"])
                item["unmonitored"] = item["unmonitored"] or not bool(row["monitored"])

        output = []
        for item in grouped.values():
            domains = len(item["domains"])
            states = item["freshness"]
            score = 20  # manager-approved baseline, not independent verification
            reasons = ["manager-approved entry"]
            if domains:
                source_points = min(domains, 3) * 12
                score += source_points
                reasons.append(f"{domains} independent source domain(s) (+{source_points})")
            else:
                reasons.append("no linked external sources")
            if states:
                ranks = {"fresh": 20, "aging": 12, "unknown": 4, "stale": 0}
                freshness_points = round(sum(ranks.get(state, 4) for state in states) / len(states))
                score += freshness_points
                reasons.append(f"source freshness {freshness_points}/20")
            else:
                reasons.append("source freshness unavailable")
            if item["needs_review"] or "stale" in states:
                score -= 25
                reasons.append("source review required (-25)")
            if item["unmonitored"]:
                score -= 5
                reasons.append("one or more sources are no longer monitored (-5)")
            age_days = max(0, int((now - item["approved_at"]) / 86400))
            if age_days > 365:
                score -= 15
                reasons.append("approval older than 365 days (-15)")
            elif age_days > 180:
                score -= 8
                reasons.append("approval older than 180 days (-8)")
            score = max(0, min(100, score))
            label = ("strong coverage" if score >= 75 else
                     "moderate coverage" if score >= 50 else
                     "limited coverage" if score >= 30 else "unverified / review")
            output.append({
                "id": item["id"], "question": item["question"],
                "language": item["language"], "game": item["game"],
                "score": score, "label": label, "reasons": reasons,
                "source_count": len(item["urls"]), "domain_count": domains,
                "age_days": age_days, "needs_review": item["needs_review"],
            })
        output.sort(key=lambda item: (item["score"], item["age_days"]), reverse=True)
        return output[:max(1, min(int(limit), 20))]

    def list_entry_sources(self, guild_id: int, entry_id: int) -> list[dict]:
        if not self.available:
            return []
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT l.url,l.source_hash,l.linked_at,l.needs_review,l.last_change_at, "
                    "EXISTS(SELECT 1 FROM knowledge_external_sources s WHERE s.guild_id=l.guild_id AND s.url=l.url) AS monitored "
                    "FROM knowledge_entry_source_links l WHERE l.guild_id=? AND l.entry_id=? ORDER BY l.linked_at DESC",
                    (int(guild_id), int(entry_id)),
                ).fetchall()
                return [dict(row) for row in rows]
            finally:
                connection.close()

    def list_entries_needing_source_review(self, guild_id: int, *, limit: int = 10) -> list[dict]:
        if not self.available:
            return []
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "SELECT DISTINCT e.id,e.question,e.answer,e.language,e.game "
                    "FROM community_knowledge_entries e JOIN knowledge_entry_source_links l "
                    "ON l.guild_id=e.guild_id AND l.entry_id=e.id "
                    "WHERE e.guild_id=? AND l.needs_review=1 "
                    "ORDER BY e.approved_at DESC LIMIT ?",
                    (int(guild_id), max(1, min(int(limit), 20))),
                ).fetchall()
                output = []
                for row in rows:
                    item = dict(row)
                    item["sources"] = self.list_entry_sources(guild_id, item["id"])
                    output.append(item)
                return output
            finally:
                connection.close()

    def reapprove_entry(self, guild_id: int, entry_id: int, answer: str) -> bool:
        """Reapprove edited text and reset linked source baselines to current snapshots."""
        if not self.available:
            return False
        value = " ".join(str(answer or "").split()).strip()
        value = re.sub(r"<@!?\d+>", "@user", value)
        value = re.sub(r"@everyone|@here", "@\u200b", value, flags=re.I)
        if not value or len(value) > 1600 or any(p.search(value) for p in _SECRET_PATTERNS):
            raise ValueError("Approved answers must contain 1–1600 safe characters.")
        with self._lock:
            connection = self._connect()
            try:
                cursor = connection.execute(
                    "UPDATE community_knowledge_entries SET answer=?,approved_at=? WHERE guild_id=? AND id=?",
                    (value, time.time(), int(guild_id), int(entry_id)),
                )
                if cursor.rowcount != 1:
                    return False
                connection.execute(
                    "UPDATE knowledge_entry_source_links SET needs_review=0,last_change_at=NULL,"
                    "source_hash=COALESCE((SELECT s.content_hash FROM knowledge_source_snapshots s "
                    "WHERE s.guild_id=knowledge_entry_source_links.guild_id "
                    "AND s.url=knowledge_entry_source_links.url),source_hash) "
                    "WHERE guild_id=? AND entry_id=?",
                    (int(guild_id), int(entry_id)),
                )
                connection.commit()
                return True
            finally:
                connection.close()

    def remove_entry(self, guild_id: int, entry_id: int) -> bool:
        if not self.available:
            return False
        with self._lock:
            connection = self._connect()
            try:
                connection.execute(
                    "DELETE FROM knowledge_entry_source_links WHERE guild_id=? AND entry_id=?",
                    (int(guild_id or 0), int(entry_id)),
                )
                cursor = connection.execute(
                    "DELETE FROM community_knowledge_entries WHERE guild_id=? AND id=?",
                    (int(guild_id or 0), int(entry_id)),
                )
                connection.commit()
                return cursor.rowcount == 1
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
                connection.execute(
                    "DELETE FROM knowledge_research_proposals WHERE guild_id=?",
                    (int(guild_id or 0),),
                )
                connection.commit()
                return max(0, int(cursor.rowcount))
            finally:
                connection.close()
