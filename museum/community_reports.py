"""Private, per-server issue intake and moderation report triage."""
from __future__ import annotations
import asyncio
import hashlib
import json
import logging
import uuid
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone
import discord
from museum.interaction_ui import AstrixView, AstrixLayoutView, AstrixModal
from museum.ui_policy import defer_interaction, single_flight_view_callback
from discord.ext import commands
from museum.i18n import normalize_language, ui_text, localize_embed, localize_view, localize_modal

REPORT_CATEGORIES = {
    "bug": "Bug / Broken feature",
    "exploit": "Exploit / Economy abuse",
    "player_safety": "Player safety / Harassment",
    "server": "Server issue",
    "suggestion": "Suggestion",
    "other": "Other",
}
REPORT_STATUSES = {"open", "investigating", "resolved", "wont_fix"}

class ReportUnavailable(RuntimeError):
    pass

class ReportRateLimited(RuntimeError):
    def __init__(self, retry_after: int):
        self.retry_after = max(1, int(retry_after))
        super().__init__(f"Please wait {self.retry_after} seconds before sending another report.")

class CommunityReportStore:
    """Guild-isolated SQLite inbox. It never reads or writes player save data."""
    def __init__(self, db_path: str | None = None, *, max_reports: int = 5000):
        configured = (db_path or os.getenv("ASTRIX_REPORTS_DB", "")).strip()
        if not configured:
            data_dir = os.getenv("ASTRIX_DATA_DIR", "").strip()
            if data_dir:
                configured = str(Path(data_dir) / "astrix_community_reports.sqlite3")
        self.db_path = configured
        self.available = bool(configured)
        self.max_reports = max(100, int(max_reports))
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
            raise ReportUnavailable("Configure ASTRIX_DATA_DIR on the Railway persistent volume to enable reports.")
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA secure_delete=ON")
        return conn

    @contextmanager
    def _connection(self):
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize(self):
        with self._lock, self._connection() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS community_reports (
                    id TEXT PRIMARY KEY, guild_id INTEGER NOT NULL,
                    reporter_id INTEGER NOT NULL, channel_id INTEGER NOT NULL,
                    category TEXT NOT NULL, title TEXT NOT NULL, details TEXT NOT NULL,
                    fingerprint TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
                    duplicate_count INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL, updated_at REAL NOT NULL,
                    last_reported_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_reports_guild_status
                    ON community_reports(guild_id,status,updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_reports_fingerprint
                    ON community_reports(guild_id,fingerprint,created_at DESC);
                CREATE TABLE IF NOT EXISTS community_report_rate (
                    guild_id INTEGER NOT NULL,user_id INTEGER NOT NULL,created_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_report_rate
                    ON community_report_rate(guild_id,user_id,created_at DESC);
                CREATE TABLE IF NOT EXISTS community_report_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,report_id TEXT NOT NULL,
                    guild_id INTEGER NOT NULL,actor_id INTEGER NOT NULL,
                    old_status TEXT NOT NULL,new_status TEXT NOT NULL,created_at REAL NOT NULL,
                    FOREIGN KEY(report_id) REFERENCES community_reports(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS community_report_config (
                    guild_id INTEGER PRIMARY KEY,channel_id INTEGER,updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS community_runtime_errors (
                    guild_id INTEGER NOT NULL,
                    command_name TEXT NOT NULL,
                    error_type TEXT NOT NULL,
                    day INTEGER NOT NULL,
                    count INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY(guild_id,command_name,error_type,day)
                );
                CREATE INDEX IF NOT EXISTS idx_runtime_errors_guild_day
                    ON community_runtime_errors(guild_id,day DESC);
                CREATE TABLE IF NOT EXISTS community_pulses (
                    id TEXT PRIMARY KEY, guild_id INTEGER NOT NULL, channel_id INTEGER NOT NULL,
                    creator_id INTEGER NOT NULL, question TEXT NOT NULL, options_json TEXT NOT NULL,
                    message_id INTEGER, created_at REAL NOT NULL, active INTEGER NOT NULL DEFAULT 1
                );
                CREATE INDEX IF NOT EXISTS idx_pulses_guild_active
                    ON community_pulses(guild_id,active,created_at DESC);
                CREATE TABLE IF NOT EXISTS community_pulse_votes (
                    pulse_id TEXT NOT NULL, guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
                    option_index INTEGER NOT NULL, updated_at REAL NOT NULL,
                    PRIMARY KEY(pulse_id,user_id),
                    FOREIGN KEY(pulse_id) REFERENCES community_pulses(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_pulse_votes_guild
                    ON community_pulse_votes(guild_id,pulse_id);
            """)

    @staticmethod
    def _clean(value: str, limit: int) -> str:
        return " ".join(str(value or "").replace("\x00", "").split()).strip()[:limit]

    @staticmethod
    def _fingerprint(category: str, title: str, details: str) -> str:
        normalized = " ".join((category + " " + title + " " + details).casefold().split())
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def submit(self, guild_id: int, reporter_id: int, channel_id: int,
               category: str, title: str, details: str, *, now: float | None = None) -> dict:
        guild, user, channel = int(guild_id), int(reporter_id), int(channel_id)
        if guild <= 0 or user <= 0 or channel <= 0:
            raise ValueError("Reports can only be submitted from a server channel.")
        kind = str(category or "").strip().casefold()
        if kind not in REPORT_CATEGORIES:
            raise ValueError("Choose a valid report category.")
        clean_title = self._clean(title, 90)
        clean_details = self._clean(details, 1500)
        if len(clean_title) < 4 or len(clean_details) < 12:
            raise ValueError("Add a title of at least 4 characters and details of at least 12 characters.")
        stamp = float(time.time() if now is None else now)
        fingerprint = self._fingerprint(kind, clean_title, clean_details)
        report_id = hashlib.sha256(
            f"{guild}:{user}:{channel}:{stamp}:{fingerprint}".encode()
        ).hexdigest()[:8].upper()
        with self._lock, self._connection() as conn:
            conn.execute("DELETE FROM community_report_rate WHERE created_at < ?", (stamp - 86400,))
            recent = conn.execute(
                "SELECT created_at FROM community_report_rate WHERE guild_id=? AND user_id=? "
                "AND created_at>? ORDER BY created_at DESC LIMIT 2",
                (guild, user, stamp - 600),
            ).fetchall()
            if len(recent) >= 2:
                retry = int(600 - (stamp - float(recent[-1]["created_at"])))
                raise ReportRateLimited(retry)
            conn.execute(
                "INSERT INTO community_report_rate(guild_id,user_id,created_at) VALUES(?,?,?)",
                (guild, user, stamp),
            )
            duplicate = conn.execute(
                "SELECT id FROM community_reports WHERE guild_id=? AND fingerprint=? "
                "AND status IN ('open','investigating') AND created_at>? "
                "ORDER BY created_at DESC LIMIT 1",
                (guild, fingerprint, stamp - 30 * 86400),
            ).fetchone()
            if duplicate:
                root_id = str(duplicate["id"])
                conn.execute(
                    "UPDATE community_reports SET duplicate_count=duplicate_count+1,"
                    "last_reported_at=?,updated_at=? WHERE id=? AND guild_id=?",
                    (stamp, stamp, root_id, guild),
                )
                count = conn.execute(
                    "SELECT duplicate_count FROM community_reports WHERE id=?", (root_id,)
                ).fetchone()[0]
                return {"id": root_id, "duplicate": True, "duplicate_count": int(count)}
            conn.execute(
                "INSERT INTO community_reports(id,guild_id,reporter_id,channel_id,category,"
                "title,details,fingerprint,status,duplicate_count,created_at,updated_at,last_reported_at) "
                "VALUES(?,?,?,?,?,?,?,?, 'open',0,?,?,?)",
                (report_id,guild,user,channel,kind,clean_title,clean_details,
                 fingerprint,stamp,stamp,stamp),
            )
            conn.execute(
                "DELETE FROM community_reports WHERE guild_id=? AND status IN ('resolved','wont_fix') "
                "AND id IN (SELECT id FROM community_reports WHERE guild_id=? "
                "AND status IN ('resolved','wont_fix') ORDER BY updated_at ASC "
                "LIMIT MAX(0,(SELECT COUNT(*) FROM community_reports WHERE guild_id=?)-?))",
                (guild,guild,guild,self.max_reports),
            )
        return {"id": report_id, "duplicate": False, "duplicate_count": 0}

    def list_reports(self, guild_id: int, *, status: str | None = "open", limit: int = 10) -> list[dict]:
        guild, safe_limit = int(guild_id), max(1, min(50, int(limit)))
        with self._lock, self._connection() as conn:
            if status is None:
                rows = conn.execute(
                    "SELECT * FROM community_reports WHERE guild_id=? ORDER BY updated_at DESC LIMIT ?",
                    (guild,safe_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM community_reports WHERE guild_id=? AND status=? "
                    "ORDER BY updated_at DESC LIMIT ?", (guild,status,safe_limit),
                ).fetchall()
        return [dict(row) for row in rows]

    def summary(self, guild_id: int) -> dict:
        with self._lock, self._connection() as conn:
            rows = conn.execute(
                "SELECT status,category,COUNT(*) AS amount FROM community_reports "
                "WHERE guild_id=? GROUP BY status,category", (int(guild_id),),
            ).fetchall()
        statuses = {key: 0 for key in REPORT_STATUSES}
        categories = {}
        for row in rows:
            statuses[str(row["status"])] = statuses.get(str(row["status"]),0)+int(row["amount"])
            categories[str(row["category"])] = categories.get(str(row["category"]),0)+int(row["amount"])
        return {"statuses":statuses,"categories":categories}

    def set_status(self, guild_id: int, report_id: str, status: str, actor_id: int,
                   *, now: float | None = None) -> bool:
        guild, actor = int(guild_id), int(actor_id)
        target, rid = str(status or "").strip().casefold(), str(report_id).upper()
        if target not in REPORT_STATUSES:
            raise ValueError("Status must be open, investigating, resolved, or wont_fix.")
        stamp = float(time.time() if now is None else now)
        with self._lock, self._connection() as conn:
            row = conn.execute(
                "SELECT status FROM community_reports WHERE guild_id=? AND id=?", (guild,rid)
            ).fetchone()
            if row is None:
                return False
            old = str(row["status"])
            if old == target:
                return True
            conn.execute(
                "UPDATE community_reports SET status=?,updated_at=? WHERE guild_id=? AND id=?",
                (target,stamp,guild,rid),
            )
            conn.execute(
                "INSERT INTO community_report_events(report_id,guild_id,actor_id,old_status,new_status,created_at) "
                "VALUES(?,?,?,?,?,?)", (rid,guild,actor,old,target,stamp),
            )
        return True

    def set_channel(self, guild_id: int, channel_id: int) -> None:
        guild = int(guild_id)
        if guild <= 0:
            raise ValueError("A server is required.")
        with self._lock, self._connection() as conn:
            conn.execute(
                "INSERT INTO community_report_config(guild_id,channel_id,updated_at) VALUES(?,?,?) "
                "ON CONFLICT(guild_id) DO UPDATE SET channel_id=excluded.channel_id,updated_at=excluded.updated_at",
                (guild,int(channel_id),time.time()),
            )

    def get_channel(self, guild_id: int) -> int | None:
        with self._lock, self._connection() as conn:
            row = conn.execute(
                "SELECT channel_id FROM community_report_config WHERE guild_id=?", (int(guild_id),)
            ).fetchone()
        return int(row["channel_id"]) if row and row["channel_id"] else None

    def create_pulse(self, guild_id: int, channel_id: int, creator_id: int,
                     question: str, options: list[str], *, now: float | None = None) -> dict:
        guild, channel, creator = int(guild_id), int(channel_id), int(creator_id)
        clean_question = self._clean(question, 180)
        clean_options = [self._clean(option, 80) for option in options]
        if guild <= 0 or channel <= 0 or creator <= 0:
            raise ValueError("A server, channel and creator are required.")
        if len(clean_question) < 8:
            raise ValueError("The survey question must contain at least 8 characters.")
        if not 2 <= len(clean_options) <= 5 or any(len(item) < 2 for item in clean_options):
            raise ValueError("Provide 2 to 5 options, each at least 2 characters long.")
        if len({item.casefold() for item in clean_options}) != len(clean_options):
            raise ValueError("Survey options must be unique.")
        stamp = float(time.time() if now is None else now)
        pulse_id = uuid.uuid4().hex[:10].upper()
        with self._lock, self._connection() as conn:
            conn.execute(
                "INSERT INTO community_pulses(id,guild_id,channel_id,creator_id,question,options_json,created_at,active) "
                "VALUES(?,?,?,?,?,?,?,1)",
                (pulse_id, guild, channel, creator, clean_question, json.dumps(clean_options, ensure_ascii=False), stamp),
            )
        return {"id": pulse_id, "guild_id": guild, "channel_id": channel, "creator_id": creator,
                "question": clean_question, "options": clean_options, "created_at": stamp, "active": True}

    def attach_pulse_message(self, guild_id: int, pulse_id: str, message_id: int) -> bool:
        with self._lock, self._connection() as conn:
            cur = conn.execute(
                "UPDATE community_pulses SET message_id=? WHERE guild_id=? AND id=? AND active=1",
                (int(message_id), int(guild_id), str(pulse_id).upper()),
            )
        return cur.rowcount > 0

    @staticmethod
    def _pulse_row(row) -> dict:
        item = dict(row)
        item["options"] = json.loads(item.pop("options_json"))
        item["active"] = bool(item["active"])
        return item

    def list_active_pulses(self) -> list[dict]:
        with self._lock, self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM community_pulses WHERE active=1 AND message_id IS NOT NULL ORDER BY created_at DESC"
            ).fetchall()
        return [self._pulse_row(row) for row in rows]

    def cast_pulse_vote(self, guild_id: int, pulse_id: str, user_id: int, option_index: int) -> bool:
        with self._lock, self._connection() as conn:
            pulse = conn.execute(
                "SELECT options_json,active FROM community_pulses WHERE guild_id=? AND id=?",
                (int(guild_id), str(pulse_id).upper()),
            ).fetchone()
            if not pulse or not pulse["active"]:
                raise ValueError("This survey is no longer active.")
            options = json.loads(pulse["options_json"])
            if int(option_index) < 0 or int(option_index) >= len(options):
                raise ValueError("That survey option is not valid.")
            conn.execute(
                "INSERT INTO community_pulse_votes(pulse_id,guild_id,user_id,option_index,updated_at) "
                "VALUES(?,?,?,?,?) ON CONFLICT(pulse_id,user_id) DO UPDATE SET "
                "option_index=excluded.option_index,updated_at=excluded.updated_at",
                (str(pulse_id).upper(), int(guild_id), int(user_id), int(option_index), time.time()),
            )
        return True

    def pulse_results(self, guild_id: int, pulse_id: str) -> dict | None:
        with self._lock, self._connection() as conn:
            pulse = conn.execute(
                "SELECT * FROM community_pulses WHERE guild_id=? AND id=?",
                (int(guild_id), str(pulse_id).upper()),
            ).fetchone()
            if not pulse:
                return None
            rows = conn.execute(
                "SELECT option_index,COUNT(*) AS votes FROM community_pulse_votes "
                "WHERE guild_id=? AND pulse_id=? GROUP BY option_index",
                (int(guild_id), str(pulse_id).upper()),
            ).fetchall()
        item = self._pulse_row(pulse)
        counts = [0] * len(item["options"])
        for row in rows:
            index = int(row["option_index"])
            if 0 <= index < len(counts):
                counts[index] = int(row["votes"])
        return {"id": item["id"], "question": item["question"], "options": item["options"],
                "counts": counts, "total": sum(counts), "active": item["active"]}

    def close_pulse(self, guild_id: int, pulse_id: str) -> bool:
        with self._lock, self._connection() as conn:
            cur = conn.execute(
                "UPDATE community_pulses SET active=0 WHERE guild_id=? AND id=? AND active=1",
                (int(guild_id), str(pulse_id).upper()),
            )
        return cur.rowcount > 0

    def record_runtime_error(self, guild_id: int, command_name: str, error_type: str,
                             *, now: float | None = None) -> None:
        """Store only daily aggregate counts; never persist exception messages or user IDs."""
        guild = int(guild_id or 0)
        if guild <= 0:
            return
        command = "".join(ch for ch in str(command_name or "unknown").casefold()
                          if ch.isalnum() or ch in " _-")[:60].strip() or "unknown"
        kind = "".join(ch for ch in str(error_type or "Exception")
                       if ch.isalnum() or ch in "._")[:80] or "Exception"
        day = int((time.time() if now is None else float(now)) // 86400)
        with self._lock, self._connection() as conn:
            conn.execute(
                "INSERT INTO community_runtime_errors(guild_id,command_name,error_type,day,count) "
                "VALUES(?,?,?,?,1) ON CONFLICT(guild_id,command_name,error_type,day) "
                "DO UPDATE SET count=count+1",
                (guild,command,kind,day),
            )

    def runtime_error_summary(self, guild_id: int, *, days: int = 7,
                              now: float | None = None, limit: int = 10) -> list[dict]:
        guild = int(guild_id)
        window = max(1, min(30, int(days)))
        today = int((time.time() if now is None else float(now)) // 86400)
        first_day = today - window + 1
        safe_limit = max(1, min(20, int(limit)))
        with self._lock, self._connection() as conn:
            rows = conn.execute(
                "SELECT command_name,error_type,SUM(count) AS occurrences,"
                "MAX(day) AS last_day FROM community_runtime_errors "
                "WHERE guild_id=? AND day>=? GROUP BY command_name,error_type "
                "ORDER BY occurrences DESC,last_day DESC LIMIT ?",
                (guild,first_day,safe_limit),
            ).fetchall()
        return [dict(row) for row in rows]


def inspect_server_snapshot(guild, bot_member, latency_ms: int | None = None) -> dict:
    """Return a privacy-safe snapshot using only cached text/forum channels.

    Permission checks use Discord's effective channel permissions, including
    role and member overwrites. Hidden channel names are never returned.
    """
    channels = list(getattr(guild, "text_channels", None) or [])
    channels.extend(list(getattr(guild, "forums", None) or []))
    unique = {}
    for channel in channels:
        unique[getattr(channel, "id", id(channel))] = channel

    counts = {
        "scanned": len(unique),
        "visible": 0,
        "hidden_cached": 0,
        "send": 0,
        "embed": 0,
        "history": 0,
    }
    if bot_member is None:
        return counts | {"bot_member_available": False, "latency_ms": latency_ms}
    for channel in unique.values():
        try:
            permissions = channel.permissions_for(bot_member)
        except Exception:
            continue
        if not getattr(permissions, "view_channel", False):
            counts["hidden_cached"] += 1
            continue
        counts["visible"] += 1
        counts["send"] += int(bool(getattr(permissions, "send_messages", False)))
        counts["embed"] += int(bool(getattr(permissions, "embed_links", False)))
        counts["history"] += int(bool(getattr(permissions, "read_message_history", False)))
    return counts | {"bot_member_available": True, "latency_ms": latency_ms}


class ReportModal(AstrixModal):
    def __init__(
        self,
        store: CommunityReportStore,
        language: str = "en",
        *,
        guild_id: int | None = None,
        channel_id: int | None = None,
        bot=None,
    ):
        self.language = normalize_language(language)
        self.store = store
        self.guild_id = int(guild_id or 0)
        self.channel_id = int(channel_id or 0)
        self.bot = bot
        super().__init__(title=ui_text(self.language, "ASTRIX • Private issue report"), timeout=300)
        self.category = discord.ui.TextInput(
            placeholder=ui_text(self.language, "bug / exploit / player_safety / server / suggestion / other"),
            max_length=24,
        )
        self.title_input = discord.ui.TextInput(
            placeholder=ui_text(self.language, "What went wrong?"), min_length=4, max_length=90,
        )
        self.details = discord.ui.TextInput(
            style=discord.TextStyle.paragraph,
            placeholder=ui_text(self.language, "Describe what happened. Do not include passwords, tokens or private information."),
            min_length=12, max_length=1500,
        )
        for label, component in (
            ("Category", self.category),
            ("Short title", self.title_input),
            ("What happened? Steps / expected / actual", self.details),
        ):
            self.add_item(discord.ui.Label(
                text=ui_text(self.language, label), component=component
            ))
        localize_modal(self, self.language)

    @single_flight_view_callback
    async def on_submit(self, interaction: discord.Interaction):
        guild_id = int(getattr(interaction, "guild_id", 0) or self.guild_id or 0)
        source_channel_id = int(self.channel_id or getattr(interaction, "channel_id", 0) or 0)
        if guild_id <= 0 or source_channel_id <= 0:
            return await interaction.response.send_message(
                ui_text(self.language, "Reports must be started from a server. Open the report form from that server first."),
                ephemeral=True,
            )
        guild = getattr(interaction, "guild", None)
        if guild is None and self.bot is not None:
            guild = self.bot.get_guild(guild_id)
        category = str(self.category.value or "").strip().casefold().replace(" ","_")
        category = {"bug_report":"bug","safety":"player_safety","harassment":"player_safety",
                    "server_issue":"server","idea":"suggestion"}.get(category,category)
        await defer_interaction(interaction, ephemeral=True, thinking=True)
        try:
            result = await asyncio.to_thread(
                self.store.submit,guild_id,interaction.user.id,source_channel_id,
                category,self.title_input.value,self.details.value,
            )
        except (ReportRateLimited,ReportUnavailable,ValueError) as exc:
            return await interaction.followup.send(ui_text(self.language, str(exc)),ephemeral=True)
        moderator_channel_id = await asyncio.to_thread(self.store.get_channel,guild_id)
        inbox_forwarded = False
        if moderator_channel_id and guild is not None:
            channel = guild.get_channel(moderator_channel_id)
            if channel is None:
                try:
                    channel = await guild.fetch_channel(moderator_channel_id)
                except (discord.NotFound,discord.Forbidden,discord.HTTPException):
                    channel = None
            default_role = getattr(guild, "default_role", None)
            everyone_permissions = (
                channel.permissions_for(default_role)
                if channel is not None and default_role is not None and hasattr(channel, "permissions_for")
                else None
            )
            bot_member = getattr(guild, "me", None)
            bot_permissions = (
                channel.permissions_for(bot_member)
                if channel is not None and bot_member is not None and hasattr(channel, "permissions_for")
                else None
            )
            # Never forward report bodies to a channel visible to @everyone.
            private_channel = bool(everyone_permissions and not everyone_permissions.view_channel)
            bot_can_post = bool(
                bot_permissions
                and bot_permissions.view_channel
                and bot_permissions.send_messages
                and bot_permissions.embed_links
            )
            if channel is not None and hasattr(channel,"send") and private_channel and bot_can_post:
                embed = discord.Embed(
                    title=ui_text(self.language, "New ASTRIX report · #{report_id}").format(report_id=result["id"]),
                    description=discord.utils.escape_markdown(discord.utils.escape_mentions(str(self.details.value)))[:3500],
                    color=discord.Color.orange(),
                )
                embed.add_field(name=ui_text(self.language, "Category"),value=ui_text(self.language, REPORT_CATEGORIES[category]),inline=True)
                embed.add_field(name=ui_text(self.language, "Status"),value=ui_text(self.language, "Open"),inline=True)
                embed.add_field(name=ui_text(self.language, "Reporter"),value=f"{interaction.user.mention} ({interaction.user.id})",inline=False)
                embed.add_field(name=ui_text(self.language, "Channel"),value=f"<#{source_channel_id}>",inline=True)
                embed.set_footer(text=ui_text(self.language, "A report is an allegation, not a finding. Review before taking action."))
                try:
                    await channel.send(embed=localize_embed(embed, self.language),allowed_mentions=discord.AllowedMentions.none())
                    inbox_forwarded = True
                except (discord.Forbidden,discord.HTTPException):
                    inbox_forwarded = False
        if result["duplicate"]:
            message = ui_text(self.language, "Report #{report_id} matches an existing open report. Occurrence count: {count}.").format(report_id=result["id"], count=result["duplicate_count"])
        else:
            message = ui_text(self.language, "Your report #{report_id} was saved in this server's private report store.").format(report_id=result["id"])
        if not inbox_forwarded:
            message += "\n" + ui_text(
                self.language,
                "The moderator inbox is not configured as a private channel or cannot be reached. Your report remains saved; ask a server administrator to set a private report channel.",
            )
        await interaction.followup.send(message,ephemeral=True)


class ReportLaunchView(AstrixView):
    def __init__(
        self,
        store: CommunityReportStore,
        requester_id: int,
        language: str = "en",
        *,
        guild_id: int = 0,
        channel_id: int = 0,
        bot=None,
    ):
        super().__init__(timeout=300)
        self.store, self.requester_id = store, int(requester_id)
        self.language = normalize_language(language)
        self.guild_id, self.channel_id, self.bot = int(guild_id or 0), int(channel_id or 0), bot
        localize_view(self, self.language)

    @discord.ui.button(label="Submit a private report",style=discord.ButtonStyle.primary,emoji="📝")
    @single_flight_view_callback
    async def submit_report(self,interaction:discord.Interaction,button:discord.ui.Button):
        if interaction.user.id!=self.requester_id:
            return await interaction.response.send_message(ui_text(self.language, "Run a report command yourself to open your own form."),ephemeral=True)
        if interaction.guild is None and (self.guild_id <= 0 or self.channel_id <= 0):
            return await interaction.response.send_message(
                ui_text(self.language, "Reports must be started from a server. Run the report command there first."),
                ephemeral=True,
            )
        await interaction.response.send_modal(
            ReportModal(
                self.store,
                self.language,
                guild_id=self.guild_id,
                channel_id=self.channel_id,
                bot=self.bot,
            )
        )


class PulseSelect(discord.ui.Select):
    def __init__(self, store: CommunityReportStore, pulse: dict, language: str = "en"):
        self.store = store
        self.language = normalize_language(language)
        self.pulse_id = str(pulse["id"])
        options = [discord.SelectOption(label=label[:100], value=str(index))
                   for index, label in enumerate(pulse["options"])]
        super().__init__(placeholder=ui_text(self.language, "Share your feedback…"), min_values=1, max_values=1,
                         options=options, custom_id=f"astrix:community-pulse:{self.pulse_id}")

    async def callback(self, interaction: discord.Interaction):
        if interaction.guild is None:
            return await interaction.response.send_message(ui_text(self.language, "Use this survey inside its server."), ephemeral=True)
        await defer_interaction(interaction, ephemeral=True, thinking=True)
        try:
            await asyncio.to_thread(self.store.cast_pulse_vote, interaction.guild.id,
                                    self.pulse_id, interaction.user.id, int(self.values[0]))
        except (ReportUnavailable, ValueError) as exc:
            return await interaction.followup.send(ui_text(self.language, str(exc)), ephemeral=True)
        await interaction.followup.send(
            ui_text(self.language, "Thanks — your response was recorded privately. You can change your choice while the survey is open."),
            ephemeral=True,
        )


class PulseView(AstrixView):
    def __init__(self, store: CommunityReportStore, pulse: dict, language: str = "en"):
        super().__init__(timeout=None)
        self.language = normalize_language(language)
        self.add_item(PulseSelect(store, pulse, self.language))
        localize_view(self, self.language)


class CommunityReportsCog(commands.Cog):
    def __init__(self,bot:commands.Bot):
        self.bot=bot
        self.store=CommunityReportStore()

    async def _language(self, user_id: int) -> str:
        museum = self.bot.get_cog("MuseumGame")
        if museum is None:
            return "en"
        try:
            snapshot_loader = getattr(museum, "_load_player_snapshot", None)
            if callable(snapshot_loader):
                player = await asyncio.to_thread(snapshot_loader, str(user_id))
            elif hasattr(museum, "_load_saves") and hasattr(museum, "_get_player"):
                data = await asyncio.to_thread(museum._load_saves)
                player = museum._get_player(str(user_id), data)
            else:
                return "en"
            return normalize_language((player or {}).get("language"))
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Community report locale lookup failed for user %s: %s",
                user_id, type(exc).__name__,
            )
            return "en"

    async def _send_localized(self, ctx, content=None, **kwargs):
        language = await self._language(ctx.author.id)
        if isinstance(content, str):
            content = ui_text(language, content)
        if kwargs.get("embed") is not None:
            kwargs["embed"] = localize_embed(kwargs["embed"], language)
        if kwargs.get("embeds") is not None:
            kwargs["embeds"] = [localize_embed(embed, language) for embed in kwargs["embeds"]]
        view = kwargs.get("view")
        if view is not None:
            view.language = language
            localize_view(view, language)
        sent = await ctx.send(content, **kwargs)
        if view is not None:
            view.message = sent
        return sent

    async def _send_private_localized(self, ctx, content=None, **kwargs):
        """Send moderator/report content ephemerally or by DM, never to a public channel."""
        language = await self._language(ctx.author.id)
        if isinstance(content, str):
            content = ui_text(language, content)
        if kwargs.get("embed") is not None:
            kwargs["embed"] = localize_embed(kwargs["embed"], language)
        if kwargs.get("embeds") is not None:
            kwargs["embeds"] = [localize_embed(item, language) for item in kwargs["embeds"]]
        view = kwargs.get("view")
        if view is not None:
            view.language = language
            localize_view(view, language)
        kwargs.pop("ephemeral", None)
        if ctx.interaction is not None:
            sent = await ctx.send(content, ephemeral=True, **kwargs)
            if view is not None:
                view.message = sent
            return sent
        try:
            sent = await ctx.author.send(content, **kwargs)
            if view is not None:
                view.message = sent
            return sent
        except (discord.Forbidden, discord.HTTPException):
            # No report body, reporter identity or error digest is ever posted publicly.
            return await ctx.send(
                ui_text(language, "I couldn't DM you. Enable server-member DMs and retry; private moderator data was not posted here."),
                delete_after=20,
                allowed_mentions=discord.AllowedMentions.none(),
            )

    async def cog_load(self):
        if not self.store.available:
            return
        try:
            active = await asyncio.to_thread(self.store.list_active_pulses)
            for pulse in active:
                language = await self._language(int(pulse.get("creator_id") or 0))
                self.bot.add_view(PulseView(self.store, pulse, language), message_id=int(pulse["message_id"]))
        except Exception as exc:
            print(f"[ASTRIX] Could not restore community pulse views: {type(exc).__name__}: {exc}")

    @staticmethod
    def _can_review(member)->bool:
        perms=getattr(member,"guild_permissions",None)
        return bool(perms and (perms.administrator or perms.manage_guild or perms.manage_messages))

    @commands.hybrid_command(name="pulse", description="Create a community feedback survey")
    @commands.guild_only()
    async def pulse(self, ctx: commands.Context, channel: discord.TextChannel, question: str, options: str):
        perms = getattr(ctx.author, "guild_permissions", None)
        if not perms or not (perms.administrator or perms.manage_guild):
            return await self._send_localized(ctx, "Only a member with Manage Server or Administrator can start a survey. Everyone can participate.", ephemeral=bool(ctx.interaction))
        if not self.store.available:
            return await self._send_localized(ctx, "Community surveys need the persistent data volume, which is not currently configured.", ephemeral=bool(ctx.interaction))
        bot_member = ctx.guild.me
        channel_perms = channel.permissions_for(bot_member) if bot_member else None
        if not channel_perms or not (channel_perms.view_channel and channel_perms.send_messages and channel_perms.embed_links):
            return await self._send_localized(ctx, "I need View Channel, Send Messages and Embed Links in the selected channel.", ephemeral=bool(ctx.interaction))
        choices = [part.strip() for part in str(options).split(",") if part.strip()]
        try:
            pulse = await asyncio.to_thread(self.store.create_pulse, ctx.guild.id, channel.id, ctx.author.id, question, choices)
        except (ReportUnavailable, ValueError) as exc:
            return await self._send_localized(ctx, str(exc), ephemeral=bool(ctx.interaction))
        language = await self._language(ctx.author.id)
        description = (
            f"**{discord.utils.escape_markdown(pulse['question'])}**\n\n"
            + "\n".join(f"**{index + 1}.** {discord.utils.escape_markdown(option)}" for index, option in enumerate(pulse["options"]))
            + "\n\n" + ui_text(language, "Select one answer below. Results are visible only to authorized moderators.")
        )
        embed = localize_embed(discord.Embed(title="ASTRIX Community Pulse", description=description, color=discord.Color.blurple()), language)
        embed.set_footer(text=ui_text(language, "Survey ID: {pulse_id} • One response per member • You may change your choice while open").format(pulse_id=pulse["id"]))
        try:
            message = await channel.send(embed=embed, view=PulseView(self.store, pulse, language), allowed_mentions=discord.AllowedMentions.none())
        except (discord.Forbidden, discord.HTTPException):
            await asyncio.to_thread(self.store.close_pulse, ctx.guild.id, pulse["id"])
            return await self._send_localized(ctx, "I couldn't publish the survey. Check my channel permissions and try again.", ephemeral=bool(ctx.interaction))
        await asyncio.to_thread(self.store.attach_pulse_message, ctx.guild.id, pulse["id"], message.id)
        await self._send_localized(ctx, f"Survey {pulse['id']} is now open in {channel.mention}. Members can participate without special permissions.", ephemeral=bool(ctx.interaction), allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(name="pulse_results", description="View aggregated community survey results")
    @commands.guild_only()
    async def pulse_results(self, ctx: commands.Context, pulse_id: str):
        if not self._can_review(ctx.author):
            return await self._send_private_localized(ctx, "You need Manage Messages, Manage Server, or Administrator to view survey results.", ephemeral=bool(ctx.interaction))
        if not self.store.available:
            return await self._send_private_localized(ctx, "Survey storage is unavailable.", ephemeral=bool(ctx.interaction))
        result = await asyncio.to_thread(self.store.pulse_results, ctx.guild.id, pulse_id)
        if not result:
            return await self._send_private_localized(ctx, "That survey was not found in this server.", ephemeral=bool(ctx.interaction))
        lines = [f"**{result['question']}**", f"Responses: **{result['total']}**", ""]
        for option, count in zip(result["options"], result["counts"]):
            percent = round(count * 100 / result["total"]) if result["total"] else 0
            lines.append(f"• {discord.utils.escape_markdown(option)}: **{count}** ({percent}%)")
        lines.append("\nStatus: " + ("Open" if result["active"] else "Closed"))
        embed = discord.Embed(title=f"Community Pulse · {result['id']}", description="\n".join(lines)[:4000], color=discord.Color.blurple())
        embed.set_footer(text="Only aggregate counts are displayed; individual choices are not shown.")
        await self._send_private_localized(ctx, embed=embed, ephemeral=bool(ctx.interaction), allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(name="pulse_end", description="Close an active community survey")
    @commands.guild_only()
    async def pulse_end(self, ctx: commands.Context, pulse_id: str):
        if not self._can_review(ctx.author):
            return await self._send_private_localized(ctx, "You need Manage Messages, Manage Server, or Administrator to close a survey.", ephemeral=bool(ctx.interaction))
        if not self.store.available:
            return await self._send_private_localized(ctx, "Survey storage is unavailable.", ephemeral=bool(ctx.interaction))
        changed = await asyncio.to_thread(self.store.close_pulse, ctx.guild.id, pulse_id)
        if not changed:
            return await self._send_private_localized(ctx, "That survey is not active in this server.", ephemeral=bool(ctx.interaction))
        await self._send_private_localized(ctx, f"Survey {pulse_id.upper()} is closed. Use a pulse_results {pulse_id.upper()} to review aggregate results.", ephemeral=bool(ctx.interaction), allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(name="servercheck", aliases=["server_status"], description="Check basic server and ASTRIX connectivity")
    @commands.guild_only()
    async def servercheck(self, ctx: commands.Context):
        """Public, read-only diagnostics; no administrator permission is required."""
        latency = self.bot.latency
        latency_ms = round(latency * 1000) if latency is not None else None
        snapshot = inspect_server_snapshot(ctx.guild, ctx.guild.me, latency_ms)
        if not snapshot["bot_member_available"]:
            return await self._send_localized(ctx, 
                "I can respond here, but Discord has not provided my server-member context yet. "
                "Please try again shortly.",
                allowed_mentions=discord.AllowedMentions.none(),
            )

        if latency_ms is None:
            latency_label = "unavailable"
        elif latency_ms < 250:
            latency_label = "healthy"
        elif latency_ms < 600:
            latency_label = "elevated"
        else:
            latency_label = "high"

        embed = discord.Embed(
            title=f"{ctx.guild.name} · Server snapshot",
            description=(
                "Read-only overview. Anyone can run this; no Administrator or Manage Server "
                "permission is required. This checks only text/forum channels currently cached "
                "and visible to ASTRIX."
            ),
            color=discord.Color.green() if latency_label == "healthy" else discord.Color.orange(),
        )
        embed.add_field(
            name="ASTRIX connection",
            value=f"Gateway latency: **{latency_ms if latency_ms is not None else 'N/A'} ms** · {latency_label}",
            inline=False,
        )
        member_count = getattr(ctx.guild, "member_count", None)
        embed.add_field(name="Community", value=f"Members: **{member_count if member_count is not None else 'N/A'}**", inline=True)
        embed.add_field(name="Structure", value=f"Roles: **{len(ctx.guild.roles)}**", inline=True)
        embed.add_field(
            name="Channels ASTRIX can inspect",
            value=(
                f"Visible: **{snapshot['visible']} / {snapshot['scanned']}** cached\n"
                f"Can send messages: **{snapshot['send']}**\n"
                f"Can send embeds: **{snapshot['embed']}**\n"
                f"Can read history: **{snapshot['history']}**"
            ),
            inline=False,
        )
        embed.add_field(
            name="What this means",
            value=(
                "I can chat and respond where Discord lets me view and send messages. "
                "Some advanced features may be limited in channels where the relevant permission is missing. "
                "I do not need Administrator access for normal conversation or this check."
            ),
            inline=False,
        )
        if snapshot["hidden_cached"]:
            embed.set_footer(text="Some cached channels are not visible to ASTRIX; their names and contents are not disclosed.")
        else:
            embed.set_footer(text="Snapshot only — this is not a full security audit or a review of member activity.")
        await self._send_localized(ctx, embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(name="report",aliases=["bugreport"],description="Privately report a bug or server issue")
    @commands.guild_only()
    async def report(self,ctx:commands.Context):
        if not self.store.available:
            return await self._send_private_localized(ctx, "The report inbox is not configured yet. Ask a server admin to contact the bot owner.")
        language = await self._language(ctx.author.id)
        view=ReportLaunchView(
            self.store, ctx.author.id, language,
            guild_id=ctx.guild.id, channel_id=ctx.channel.id, bot=self.bot,
        )
        await self._send_private_localized(
            ctx,
            "Use this private form to report a bug, exploit, player-safety concern, server issue or suggestion. "
            "Only this server's configured moderator inbox can receive the report.",
            view=view,
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @commands.hybrid_command(name="reports",aliases=["report_inbox"],description="Review this server's community reports")
    @commands.guild_only()
    async def reports(self,ctx:commands.Context):
        if not self._can_review(ctx.author):
            return await self._send_private_localized(ctx, "You need Manage Messages, Manage Server, or Administrator to review reports.",ephemeral=bool(ctx.interaction))
        if not self.store.available:
            return await self._send_private_localized(ctx, "The report inbox is unavailable because persistent storage is not configured.",ephemeral=bool(ctx.interaction))
        summary=await asyncio.to_thread(self.store.summary,ctx.guild.id)
        records=await asyncio.to_thread(self.store.list_reports,ctx.guild.id,status="open",limit=8)
        lines=[
            f"Open: {summary['statuses'].get('open',0)} · Investigating: {summary['statuses'].get('investigating',0)} · "
            f"Resolved: {summary['statuses'].get('resolved',0)} · Won't fix: {summary['statuses'].get('wont_fix',0)}",
            "", "Open reports",
        ]
        for item in records:
            title=discord.utils.escape_markdown(discord.utils.escape_mentions(item["title"]))
            details=discord.utils.escape_markdown(discord.utils.escape_mentions(item["details"]))
            lines.append(
                f"#{item['id']} · {REPORT_CATEGORIES.get(item['category'],'Other')} — {title}\n"
                f"{details[:220]}{'…' if len(details)>220 else ''}\n"
                f"Occurrences: {1+int(item['duplicate_count'])} · Reporter ID: {item['reporter_id']}"
            )
        if not records:
            lines.append("No open reports.")
        embed=discord.Embed(title=f"{ctx.guild.name} • Community Report Inbox",
                            description="\n".join(lines)[:4000],color=discord.Color.blurple())
        await self._send_private_localized(ctx, embed=embed,ephemeral=bool(ctx.interaction),allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(name="report_status",description="Update a report's triage status")
    @commands.guild_only()
    async def report_status(self,ctx:commands.Context,report_id:str,status:str):
        if not self._can_review(ctx.author):
            return await self._send_private_localized(ctx, "You need Manage Messages, Manage Server, or Administrator to update reports.",ephemeral=bool(ctx.interaction))
        if not self.store.available:
            return await self._send_private_localized(ctx, "The report inbox is unavailable because persistent storage is not configured.",ephemeral=bool(ctx.interaction))
        try:
            changed=await asyncio.to_thread(self.store.set_status,ctx.guild.id,report_id,status,ctx.author.id)
        except ValueError as exc:
            return await self._send_private_localized(ctx, str(exc),ephemeral=bool(ctx.interaction))
        if not changed:
            return await self._send_private_localized(ctx, f"Report #{report_id.upper()} was not found in this server.",ephemeral=bool(ctx.interaction))
        await self._send_private_localized(ctx, f"Report #{report_id.upper()} status updated to {status.casefold()}.",ephemeral=bool(ctx.interaction))

    @commands.hybrid_command(name="runtime_errors",aliases=["error_digest"],description="Review aggregated command errors for this server")
    @commands.guild_only()
    async def runtime_errors(self,ctx:commands.Context,days:int=7):
        if not self._can_review(ctx.author):
            return await self._send_private_localized(ctx, "You need Manage Messages, Manage Server, or Administrator to review runtime errors.",ephemeral=bool(ctx.interaction))
        if not self.store.available:
            return await self._send_private_localized(ctx, "Runtime error summaries are unavailable because persistent storage is not configured.",ephemeral=bool(ctx.interaction))
        if days < 1 or days > 30:
            return await self._send_private_localized(ctx, "Choose a time window from 1 to 30 days.",ephemeral=bool(ctx.interaction))
        rows=await asyncio.to_thread(self.store.runtime_error_summary,ctx.guild.id,days=days,limit=10)
        if not rows:
            return await self._send_private_localized(ctx, f"No unexpected command errors recorded in the last {days} day(s).",ephemeral=bool(ctx.interaction))
        lines=[f"Aggregated unexpected command errors · last {days} day(s)"]
        total=sum(int(row["occurrences"]) for row in rows)
        lines.append(f"Total occurrences across top patterns: **{total}**")
        for row in rows:
            day=datetime.fromtimestamp(int(row["last_day"])*86400,tz=timezone.utc).strftime("%Y-%m-%d")
            command=discord.utils.escape_markdown(str(row["command_name"]))
            error=discord.utils.escape_markdown(str(row["error_type"]))
            lines.append(f"• `a {command}` — **{error}**: **{int(row['occurrences'])}** · last seen {day} UTC")
        lines.append("\nOnly command name, exception class and daily counts are stored here; inspect restricted Railway logs for stack traces.")
        embed=discord.Embed(title=f"{ctx.guild.name} • Runtime Error Digest",description="\n".join(lines)[:4000],color=discord.Color.orange())
        await self._send_private_localized(ctx, embed=embed,ephemeral=bool(ctx.interaction),allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(name="report_channel",description="Set the private moderator channel for new reports")
    @commands.guild_only()
    async def report_channel(self,ctx:commands.Context,channel:discord.TextChannel):
        perms=getattr(ctx.author,"guild_permissions",None)
        if not perms or not (perms.administrator or perms.manage_guild):
            return await self._send_private_localized(ctx, "Only a server administrator or member with Manage Server can configure the report channel.",ephemeral=bool(ctx.interaction))
        bot_member=ctx.guild.me
        bot_perms=channel.permissions_for(bot_member) if bot_member else None
        everyone_role=getattr(ctx.guild, "default_role", None)
        everyone_perms=channel.permissions_for(everyone_role) if everyone_role is not None else None
        if everyone_perms is None or everyone_perms.view_channel:
            return await self._send_private_localized(
                ctx,
                "That channel is visible to @everyone. Deny View Channel for @everyone and choose a private moderator channel before setting it as the report inbox.",
                ephemeral=bool(ctx.interaction),
            )
        if not bot_perms or not (bot_perms.view_channel and bot_perms.send_messages and bot_perms.embed_links):
            return await self._send_private_localized(ctx, "I need View Channel, Send Messages and Embed Links in that private channel.",ephemeral=bool(ctx.interaction))
        if not self.store.available:
            return await self._send_private_localized(ctx, "The report inbox is unavailable because persistent storage is not configured.",ephemeral=bool(ctx.interaction))
        await asyncio.to_thread(self.store.set_channel,ctx.guild.id,channel.id)
        await self._send_private_localized(ctx, 
            f"New reports will be forwarded to {channel.mention}. Make sure this channel is private to your moderation team.",
            ephemeral=bool(ctx.interaction),allowed_mentions=discord.AllowedMentions.none(),
        )

async def setup(bot:commands.Bot):
    await bot.add_cog(CommunityReportsCog(bot))
