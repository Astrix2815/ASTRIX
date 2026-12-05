import discord
from discord.ext import commands, tasks
from discord import app_commands
import json
import os
import re
import random
import time
import asyncio
import aiohttp
import base64
from datetime import datetime, timedelta

# ==========================================
# TIER / RARITY CONFIGURATION
# ==========================================
RARITY_CONFIG = {
    "Common": {
        "weight": 45.0,
        "emoji": "⚪",
        "color": discord.Color.light_grey(),
        "value_bonus": 1.0,
        "shards": 2,
        "base_value": 100,
        "lore": "Standard field-issue relic recovered from outer sectors."
    },
    "Rare": {
        "weight": 30.0,
        "emoji": "🔵",
        "color": discord.Color.blue(),
        "value_bonus": 1.35,
        "shards": 3,
        "base_value": 200,
        "lore": "Distinguished combat artifact with notable tactical synergy."
    },
    "Epic": {
        "weight": 14.0,
        "emoji": "🟣",
        "color": discord.Color.purple(),
        "value_bonus": 1.6,
        "shards": 4,
        "base_value": 400,
        "lore": "High-demand signature gear wielded by fan-favorite heroes."
    },
    "Legendary": {
        "weight": 7.5,
        "emoji": "🟡",
        "color": discord.Color.gold(),
        "value_bonus": 2.0,
        "shards": 5,
        "base_value": 850,
        "lore": "Iconic meta-defining armament revered across the multiverse."
    },
    "Mythic": {
        "weight": 3.5,
        "emoji": "🔴",
        "color": discord.Color.red(),
        "value_bonus": 3.0,
        "shards": 6,
        "base_value": 1800,
        "lore": "Transcendent sovereign relic humming with primordial authority."
    }
}

TIER_ORDER = ["ALL", "Common", "Rare", "Epic", "Legendary", "Mythic"]
GAME_ORDER = ["ALL", "GI", "HSR", "WUWA", "ZZZ", "AE"]

GEODE_STONES = {
    "rough_stone": {
        "name": "Rough Excavation Stone",
        "emoji": "🪨",
        "rarity_boost": 0.05,
        "gold_range": (80, 180),
        "shard_count": 2,
        "direct_chance": 0.10,
        "desc": "Dust-covered ancient stone with a modest chance for rare shards."
    },
    "astral_geode": {
        "name": "Astral Geode",
        "emoji": "💎",
        "rarity_boost": 0.25,
        "gold_range": (250, 500),
        "shard_count": 4,
        "direct_chance": 0.25,
        "desc": "Crystallized cosmic energy boosting Epic and Legendary drop rates."
    },
    "sovereign_core": {
        "name": "Sovereign Core",
        "emoji": "🔮",
        "rarity_boost": 0.60,
        "gold_range": (600, 1200),
        "shard_count": 6,
        "direct_chance": 0.50,
        "desc": "Ultra-rare event gemstone with a 50% chance to yield a full artifact!"
    }
}

TITLES = {
    "novice_digger": {
        "name": "Novice Excavator",
        "req_artifacts": 1,
        "luck_bonus": 0.02,
        "gold_bonus": 1.05,
        "desc": "+2% Rare Drop Luck | +5% Gold Gain"
    },
    "relic_curator": {
        "name": "Relic Curator",
        "req_artifacts": 5,
        "luck_bonus": 0.05,
        "gold_bonus": 1.15,
        "desc": "+5% Rare Drop Luck | +15% Gold Gain"
    },
    "dao_sovereign": {
        "name": "Sovereign Curator",
        "req_artifacts": 15,
        "luck_bonus": 0.10,
        "gold_bonus": 1.30,
        "desc": "+10% Rare Drop Luck | +30% Gold Gain"
    }
}

ACHIEVEMENTS = {
    "first_dig": {"name": "First Strike", "desc": "Excavate a dig site for the first time", "reward": 100},
    "dig_10": {"name": "Diligent Digger", "desc": "Complete 10 excavations", "reward": 250},
    "dig_50": {"name": "Master Geologist", "desc": "Complete 50 excavations", "reward": 800},
    "first_relic": {"name": "Curator's Debut", "desc": "Restore your first complete artifact", "reward": 200},
    "collector_5": {"name": "Rising Collector", "desc": "Display 5 artifacts in your museum", "reward": 500},
    "collector_20": {"name": "Grand Archivist", "desc": "Display 20 artifacts in your museum", "reward": 2500},
    "first_stone": {"name": "Geode Breaker", "desc": "Crack open your first excavation stone", "reward": 150},
    "stone_15": {"name": "Master Appraiser", "desc": "Crack open 15 excavation stones", "reward": 700},
    "event_hunter": {"name": "Fever Hunter", "desc": "Dig during an active Multiverse Fever event", "reward": 400},
    "gacha_addict": {"name": "Supply Enthusiast", "desc": "Open 5 Astral Supply Crates", "reward": 450},
    "rich_curator": {"name": "Gilded Tycoon", "desc": "Hold at least 5,000 Gold at once", "reward": 1000},
    "synergy_master": {"name": "Resonance Master", "desc": "Activate at least 1 Game Synergy bonus", "reward": 600}
}


def slugify_asset(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower()).strip("_")


def add_safe_fields(embed: discord.Embed, field_name: str, lines: list[str], inline: bool = False):
    if not lines:
        embed.add_field(name=field_name, value="*None*", inline=inline)
        return
    chunks, current = [], ""
    for line in lines:
        if len(current) + len(line) + 1 > 980:
            chunks.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        chunks.append(current)
    for idx, chunk in enumerate(chunks):
        embed.add_field(name=field_name if idx == 0 else f"{field_name} ({idx + 1})", value=chunk, inline=inline)


# ==========================================
# SEARCH MODAL & MASTER INDEX VIEW
# ==========================================
class IndexSearchModal(discord.ui.Modal, title="Search Artifact / Weapon Index"):
    query_input = discord.ui.TextInput(
        label="Name or Wielder",
        placeholder="e.g. Sunday, Why Does the Ocean Sing, Furina...",
        required=True,
        max_length=60
    )

    def __init__(self, view: "MasterIndexView"):
        super().__init__()
        self.index_view = view

    async def on_submit(self, interaction: discord.Interaction):
        q = self.query_input.value.strip().lower()
        filtered = self.index_view.get_filtered_items()
        found_idx = next(
            (i for i, it in enumerate(filtered) if q in it["name"].lower() or q in it.get("owners_str", "").lower()),
            None
        )
        if found_idx is None:
            return await interaction.response.send_message(
                f"🔍 No entry matching **`{self.query_input.value}`** in current filter.",
                ephemeral=True
            )
        self.index_view.page = found_idx // self.index_view.per_page
        self.index_view.cursor = found_idx % self.index_view.per_page
        self.index_view.detail_mode = False
        await interaction.response.edit_message(embed=self.index_view.build_embed(), view=self.index_view)


class MasterIndexView(discord.ui.View):
    def __init__(self, cog: "MuseumGame", user_id: int):
        super().__init__(timeout=180)
        self.cog = cog
        self.user_id = user_id
        self.sections = ["Weapons & Light Cones", "Relics & Sets", "Characters"]
        self.section_idx = 0
        self.game_idx = 0
        self.tier_idx = 0
        self.page = 0
        self.cursor = 0
        self.per_page = 12
        self.detail_mode = False
        self._sync_button_labels()

    def _sync_button_labels(self):
        self.game_btn.label = f"Game: {GAME_ORDER[self.game_idx]}"
        self.tier_btn.label = f"Tier: {TIER_ORDER[self.tier_idx]}"
        self.view_btn.label = "Back to List" if self.detail_mode else "View"

    def get_filtered_items(self) -> list[dict]:
        sec = self.sections[self.section_idx]
        g_filter = GAME_ORDER[self.game_idx]
        t_filter = TIER_ORDER[self.tier_idx]

        items = [it for it in self.cog.catalog.values() if it["section"] == sec]
        if g_filter != "ALL":
            items = [it for it in items if it["game"].upper() == g_filter]
        if t_filter != "ALL":
            items = [it for it in items if it["rarity"] == t_filter]
        items.sort(key=lambda x: x["name"], reverse=True)
        return items

    def build_embed(self) -> discord.Embed:
        items = self.get_filtered_items()
        sec_name = self.sections[self.section_idx]
        g_label = GAME_ORDER[self.game_idx]
        t_label = TIER_ORDER[self.tier_idx]
        total = len(items)
        total_pages = max(1, (total + self.per_page - 1) // self.per_page)
        self.page = min(self.page, total_pages - 1)

        if total == 0:
            embed = discord.Embed(
                title=f"⚔️ {sec_name} [{g_label} | {t_label}]",
                description="No entries match this filter.",
                color=discord.Color.dark_grey()
            )
            embed.set_footer(text="Supports .png & .webp in images/<game>/ • Tiers: ⚪ → 🔴")
            return embed

        start = self.page * self.per_page
        page_items = items[start:start + self.per_page]
        self.cursor = min(self.cursor, len(page_items) - 1)

        if self.detail_mode:
            selected = page_items[self.cursor]
            cfg = RARITY_CONFIG[selected["rarity"]]
            embed = discord.Embed(
                title=f"{cfg['emoji']} {selected['name']} [{selected['game'].upper()}]",
                description=(
                    f"*{selected.get('desc') or cfg['lore']}*\n\n"
                    f"**Section:** `{selected['section']}`\n"
                    f"**Wielders / Associated:** *{selected.get('owners_str', 'Universal')}*"
                ),
                color=cfg["color"]
            )
            embed.add_field(name="Tier / Rarity", value=f"**{selected['rarity']}**", inline=True)
            embed.add_field(name="Shards Needed", value=f"**{cfg['shards']}** shards", inline=True)
            embed.add_field(
                name="Museum Value",
                value=f"🪙 **{int(cfg['base_value'] * cfg['value_bonus'])}** pts",
                inline=True
            )
            embed.add_field(name="Artifact ID", value=f"`{selected['id']}`", inline=False)
            if selected.get("image"):
                embed.set_image(url=selected["image"])
            embed.set_footer(text=f"Use 'a restore {selected['id']}' • Supports .png & .webp in images/<game>/")
            return embed

        lines = []
        for idx, it in enumerate(page_items):
            cfg = RARITY_CONFIG[it["rarity"]]
            pointer = "👉" if idx == self.cursor else "•"
            owners = f" — *{it['owners_str']}*" if it.get("owners_str") else ""
            lines.append(f"{pointer} {cfg['emoji']} **{it['name']}** `[{it['game'].upper()}]`{owners}")

        embed = discord.Embed(
            title=f"⚔️ {sec_name} [{g_label} | {t_label}]",
            description=(
                f"Total: **{total}** • Game: `{g_label}` • Tier: `{t_label}` • Page **{self.page + 1}/{total_pages}**\n"
                f"*Pick a Tier or entry below and press **View**, or press 🔍 **Search** to jump by name.*"
            ),
            color=discord.Color.gold()
        )
        end_num = start + len(page_items)
        add_safe_fields(embed, f"📜 Entries ({start + 1}–{end_num} of {total})", lines)
        embed.set_footer(text="Supports .png & .webp in images/<game>/ • Tiers: ⚪ → 🔴")
        return embed

    async def _guard(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("You cannot control someone else's Index menu!", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Sections", emoji="📚", style=discord.ButtonStyle.secondary, row=0)
    async def sections_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        self.section_idx = (self.section_idx + 1) % len(self.sections)
        self.page = 0
        self.cursor = 0
        self.detail_mode = False
        self._sync_button_labels()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Search", emoji="🔍", style=discord.ButtonStyle.success, row=0)
    async def search_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        await interaction.response.send_modal(IndexSearchModal(self))

    @discord.ui.button(label="Game: ALL", emoji="🌐", style=discord.ButtonStyle.secondary, row=0)
    async def game_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        self.game_idx = (self.game_idx + 1) % len(GAME_ORDER)
        self.page = 0
        self.cursor = 0
        self.detail_mode = False
        self._sync_button_labels()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Tier: ALL", emoji="🎯", style=discord.ButtonStyle.secondary, row=0)
    async def tier_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        self.tier_idx = (self.tier_idx + 1) % len(TIER_ORDER)
        self.page = 0
        self.cursor = 0
        self.detail_mode = False
        self._sync_button_labels()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Prev", emoji="◀️", style=discord.ButtonStyle.secondary, row=1)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        total = len(self.get_filtered_items())
        total_pages = max(1, (total + self.per_page - 1) // self.per_page)
        self.page = (self.page - 1) % total_pages
        self.cursor = 0
        self.detail_mode = False
        self._sync_button_labels()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Next", emoji="▶️", style=discord.ButtonStyle.secondary, row=1)
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        total = len(self.get_filtered_items())
        total_pages = max(1, (total + self.per_page - 1) // self.per_page)
        self.page = (self.page + 1) % total_pages
        self.cursor = 0
        self.detail_mode = False
        self._sync_button_labels()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Next Entry", emoji="🔽", style=discord.ButtonStyle.secondary, row=1)
    async def cursor_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        items = self.get_filtered_items()
        start = self.page * self.per_page
        count_on_page = max(1, len(items[start:start + self.per_page]))
        self.cursor = (self.cursor + 1) % count_on_page
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="View", emoji="🖼️", style=discord.ButtonStyle.primary, row=1)
    async def view_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        self.detail_mode = not self.detail_mode
        self._sync_button_labels()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


# ==========================================
# ACHIEVEMENTS PAGINATOR (6 PER PAGE)
# ==========================================
class AchievementPaginator(discord.ui.View):
    def __init__(self, user_id: int, unlocked_ids: list):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.unlocked_ids = set(unlocked_ids)
        self.ach_items = list(ACHIEVEMENTS.items())
        self.per_page = 6
        self.current_page = 0
        self.total_pages = (len(self.ach_items) + self.per_page - 1) // self.per_page

    def create_embed(self) -> discord.Embed:
        start = self.current_page * self.per_page
        slice_items = self.ach_items[start:start + self.per_page]
        lines = []
        for aid, info in slice_items:
            icon = "✅" if aid in self.unlocked_ids else "🔒"
            lines.append(f"{icon} **{info['name']}** (`+{info['reward']}🪙`)\n┗ *{info['desc']}*")

        embed = discord.Embed(
            title=f"🏆 Museum Achievements ({len(self.unlocked_ids)}/{len(self.ach_items)})",
            color=discord.Color.gold()
        )
        add_safe_fields(embed, f"Page {self.current_page + 1}/{self.total_pages}", lines)
        return embed

    @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary)
    async def prev_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("You cannot control someone else's menu!", ephemeral=True)
        self.current_page = (self.current_page - 1) % self.total_pages
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("You cannot control someone else's menu!", ephemeral=True)
        self.current_page = (self.current_page + 1) % self.total_pages
        await interaction.response.edit_message(embed=self.create_embed(), view=self)


# ==========================================
# MAIN COG CLASS: MuseumGame (WITH GOD-MODE & _global_event)
# ==========================================
class MuseumGame(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.data_file = "museum_data.json"
        self.data = self._load_saves()
        self.catalog: dict[str, dict] = {}
        self.event_channel_id = int(os.getenv("EVENT_CHANNEL_ID", "0"))

        self.github_token = os.getenv("GITHUB_TOKEN")
        self.github_repo = os.getenv("GITHUB_REPO")
        self.github_path = os.getenv("GITHUB_DATA_PATH", "museum_data.json")
        self.github_raw_base = os.getenv(
            "GITHUB_RAW_BASE",
            "https://raw.githubusercontent.com/your-username/astrix-data/main"
        ).rstrip("/")

        self.random_event_loop.start()

    def cog_unload(self):
        self.random_event_loop.cancel()

    # ==========================================
    # INTERNAL EVENT HELPERS (MATCHING _global_event SCHEMA)
    # ==========================================
    def _get_active_event(self, data: dict) -> dict | None:
        """Return active global event dict if not expired, else None."""
        ev = data.get("_global_event")
        if not isinstance(ev, dict):
            return None
        ends_at_str = ev.get("ends_at")
        if not ends_at_str:
            return None
        try:
            ends_at = datetime.fromisoformat(ends_at_str)
        except ValueError:
            return None
        if datetime.now() >= ends_at:
            data["_global_event"] = None
            self._save_data()
            return None
        rem = ends_at - datetime.now()
        hrs, rem_sec = divmod(int(rem.total_seconds()), 3600)
        mins, _ = divmod(rem_sec, 60)
        return {
            "name": ev.get("name", "Multiverse Fever"),
            "multiplier": float(ev.get("multiplier", 2.0)),
            "ends_at": ends_at_str,
            "time_left": f"{hrs}h {mins}m"
        }

    async def _set_global_event(self, multiplier: float, hours: float, name: str = "Multiverse Fever") -> str:
        ends_at = datetime.now() + timedelta(hours=hours)
        self.data["_global_event"] = {
            "name": name,
            "multiplier": multiplier,
            "ends_at": ends_at.isoformat()
        }
        self._save_data()
        return f"**{name}** (`{multiplier}x` rewards) is active for **{hours}h**!"

    @tasks.loop(minutes=45)
    async def random_event_loop(self):
        if self._get_active_event(self.data):
            return
        if random.random() < 0.35:
            ev_name = random.choice(["Multiverse Fever", "Astral Vein Surge", "Sovereign Relic Rush"])
            msg = await self._set_global_event(multiplier=2.0, hours=0.5, name=ev_name)
            channel = self.bot.get_channel(self.event_channel_id) if self.event_channel_id else None
            if not channel:
                for guild in self.bot.guilds:
                    if guild.system_channel and guild.system_channel.permissions_for(guild.me).send_messages:
                        channel = guild.system_channel
                        break
            if channel:
                embed = discord.Embed(
                    title=f"🌋 RANDOM SERVER EVENT: {ev_name}!",
                    description=(
                        f"{msg}\n"
                        "• **2x Gold** & **50% faster** dig cooldown (`a dig`)\n"
                        "• **100% Excavation Stone drop rate** on every dig!\n"
                        "• Crack stones with `a stone` to gacha rare relics!"
                    ),
                    color=discord.Color.orange()
                )
                await channel.send(embed=embed)

    @random_event_loop.before_loop
    async def before_random_event(self):
        await self.bot.wait_until_ready()
        if not self.catalog:
            await self.build_catalog_from_games()

    # ==========================================
    # CATALOG BUILDER FROM ALL 5 GAMES
    # ==========================================
    async def build_catalog_from_games(self):
        self.catalog.clear()
        weapons_map: dict[str, dict] = {}
        sets_map: dict[str, dict] = {}

        for gkey in ("gi", "hsr", "wuwa", "zzz", "ae"):
            roster = await self.bot.load_game_data(gkey)
            for char in roster:
                cname = char.get("name", "Unknown")
                crarity = int(char.get("rarity", 5)) if str(char.get("rarity", "5")).isdigit() else 5
                c_tier = "Mythic" if crarity >= 5 else "Legendary"
                c_slug = slugify_asset(cname)
                c_img = char.get("image") or f"{self.github_raw_base}/images/{gkey}/{c_slug}.png"

                cid = f"{gkey}_char_{c_slug}"
                self.catalog[cid] = {
                    "id": cid,
                    "name": cname,
                    "game": gkey,
                    "section": "Characters",
                    "rarity": c_tier,
                    "owners_str": f"{char.get('element', '')} • {char.get('path') or char.get('weaponType') or ''}".strip(" •"),
                    "image": c_img,
                    "desc": char.get("title") or f"{crarity}★ playable character from {gkey.upper()}."
                }

                for idx, wname in enumerate(char.get("weapons", [])):
                    wslug = slugify_asset(wname)
                    wid = f"{gkey}_wpn_{wslug}"
                    if idx == 0 and crarity >= 5:
                        wtier = "Mythic"
                    elif idx == 1:
                        wtier = "Legendary"
                    elif idx == 2:
                        wtier = "Epic"
                    else:
                        wtier = "Rare"

                    if wid not in weapons_map:
                        weapons_map[wid] = {
                            "id": wid,
                            "name": wname,
                            "game": gkey,
                            "section": "Weapons & Light Cones",
                            "rarity": wtier,
                            "owners": [cname],
                            "image": f"{self.github_raw_base}/images/{gkey}/{wslug}.png",
                            "desc": f"Signature / recommended armament in {gkey.upper()}."
                        }
                    else:
                        if cname not in weapons_map[wid]["owners"]:
                            weapons_map[wid]["owners"].append(cname)
                        if TIER_ORDER.index(wtier) > TIER_ORDER.index(weapons_map[wid]["rarity"]):
                            weapons_map[wid]["rarity"] = wtier

                for s_obj in char.get("sets", []):
                    sname = s_obj.get("name", "") if isinstance(s_obj, dict) else str(s_obj)
                    if not sname:
                        continue
                    sslug = slugify_asset(sname)
                    sid = f"{gkey}_set_{sslug}"
                    if sid not in sets_map:
                        sets_map[sid] = {
                            "id": sid,
                            "name": sname,
                            "game": gkey,
                            "section": "Relics & Sets",
                            "rarity": "Epic",
                            "owners": [cname],
                            "image": f"{self.github_raw_base}/images/{gkey}/{sslug}.png",
                            "desc": f"Artifact / Relic set from {gkey.upper()}."
                        }
                    elif cname not in sets_map[sid]["owners"]:
                        sets_map[sid]["owners"].append(cname)

        for wid, wdata in weapons_map.items():
            wdata["owners_str"] = ", ".join(wdata["owners"][:3]) + ("..." if len(wdata["owners"]) > 3 else "")
            self.catalog[wid] = wdata

        for sid, sdata in sets_map.items():
            sdata["owners_str"] = ", ".join(sdata["owners"][:3]) + ("..." if len(sdata["owners"]) > 3 else "")
            self.catalog[sid] = sdata

    # ==========================================
    # DATA PERSISTENCE & GITHUB SYNC
    # ==========================================
    def _load_saves(self) -> dict:
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
            except Exception:
                pass
        return {"users": {}, "_global_event": None}

    def _save_data(self):
        with open(self.data_file, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        if self.github_token and self.github_repo:
            asyncio.create_task(self.sync_to_github())

    async def sync_to_github(self):
        url = f"https://api.github.com/repos/{self.github_repo}/contents/{self.github_path}"
        headers = {
            "Authorization": f"token {self.github_token}",
            "Accept": "application/vnd.github.v3+json"
        }
        try:
            async with aiohttp.ClientSession() as session:
                sha = None
                async with session.get(url, headers=headers) as resp:
                    if resp.status == 200:
                        res_json = await resp.json()
                        sha = res_json.get("sha")
                content_str = json.dumps(self.data, ensure_ascii=False, indent=2)
                encoded_content = base64.b64encode(content_str.encode("utf-8")).decode("utf-8")
                payload = {"message": "Auto-sync museum data", "content": encoded_content}
                if sha:
                    payload["sha"] = sha
                async with session.put(url, headers=headers, json=payload) as _:
                    pass
        except Exception as e:
            print(f"[GitHub Sync Error]: {e}")

    def get_user(self, user_id: int) -> dict:
        self.data.setdefault("users", {})
        uid = str(user_id)
        if uid not in self.data["users"]:
            self.data["users"][uid] = {
                "gold": 500,
                "shards": {},
                "stones": {"rough_stone": 1, "astral_geode": 0, "sovereign_core": 0},
                "artifacts": [],
                "equipped_title": None,
                "unlocked_titles": [],
                "achievements": [],
                "stats": {"digs": 0, "stones_opened": 0, "crates_opened": 0, "event_digs": 0},
                "last_dig": 0
            }
        u = self.data["users"][uid]
        u.setdefault("stones", {"rough_stone": 0, "astral_geode": 0, "sovereign_core": 0})
        u.setdefault("stats", {"digs": 0, "stones_opened": 0, "crates_opened": 0, "event_digs": 0})
        return u

    # ==========================================
    # SCORING, ACHIEVEMENTS & GACHA ROLLS
    # ==========================================
    def calculate_museum_score(self, user_data: dict) -> tuple[int, list[str]]:
        base_total = 0
        game_counts: dict[str, int] = {}

        for art_id in user_data["artifacts"]:
            item = self.catalog.get(art_id)
            if item:
                cfg = RARITY_CONFIG[item["rarity"]]
                base_total += int(cfg["base_value"] * cfg["value_bonus"])
                g = item["game"].upper()
                game_counts[g] = game_counts.get(g, 0) + 1

        active_synergies = []
        synergy_mult = 1.0
        for g, cnt in game_counts.items():
            if cnt >= 3:
                active_synergies.append(f"{g} Resonance ({cnt} relics) — +20% Score")
                synergy_mult += 0.20

        return int(base_total * synergy_mult), active_synergies

    def grant_achievement(self, user_data: dict, ach_id: str, notes: list[str]):
        if ach_id in ACHIEVEMENTS and ach_id not in user_data["achievements"]:
            user_data["achievements"].append(ach_id)
            reward = ACHIEVEMENTS[ach_id]["reward"]
            user_data["gold"] += reward
            notes.append(f"🏆 Achievement Unlocked: **{ACHIEVEMENTS[ach_id]['name']}** (+{reward}🪙)")

    def check_unlocks(self, user_data: dict) -> list[str]:
        notes = []
        art_count = len(user_data["artifacts"])
        stats = user_data["stats"]
        _, active_syn = self.calculate_museum_score(user_data)

        for tid, tinfo in TITLES.items():
            if art_count >= tinfo["req_artifacts"] and tid not in user_data["unlocked_titles"]:
                user_data["unlocked_titles"].append(tid)
                if not user_data["equipped_title"]:
                    user_data["equipped_title"] = tid
                notes.append(f"🏅 New Title Unlocked: **{tinfo['name']}**")

        if stats.get("digs", 0) >= 1:
            self.grant_achievement(user_data, "first_dig", notes)
        if stats.get("digs", 0) >= 10:
            self.grant_achievement(user_data, "dig_10", notes)
        if stats.get("digs", 0) >= 50:
            self.grant_achievement(user_data, "dig_50", notes)
        if art_count >= 1:
            self.grant_achievement(user_data, "first_relic", notes)
        if art_count >= 5:
            self.grant_achievement(user_data, "collector_5", notes)
        if art_count >= 20:
            self.grant_achievement(user_data, "collector_20", notes)
        if stats.get("stones_opened", 0) >= 1:
            self.grant_achievement(user_data, "first_stone", notes)
        if stats.get("stones_opened", 0) >= 15:
            self.grant_achievement(user_data, "stone_15", notes)
        if stats.get("event_digs", 0) >= 1:
            self.grant_achievement(user_data, "event_hunter", notes)
        if stats.get("crates_opened", 0) >= 5:
            self.grant_achievement(user_data, "gacha_addict", notes)
        if user_data.get("gold", 0) >= 5000:
            self.grant_achievement(user_data, "rich_curator", notes)
        if len(active_syn) >= 1:
            self.grant_achievement(user_data, "synergy_master", notes)

        return notes

    def roll_catalog_item(self, luck_bonus: float = 0.0) -> dict | None:
        if not self.catalog:
            return None
        rarities = list(RARITY_CONFIG.keys())
        weights = []
        for r in rarities:
            w = RARITY_CONFIG[r]["weight"]
            if r in ("Epic", "Legendary", "Mythic"):
                w *= (1.0 + luck_bonus * 5)
            weights.append(w)

        chosen_rarity = random.choices(rarities, weights=weights, k=1)[0]
        pool = [it for it in self.catalog.values() if it["rarity"] == chosen_rarity]
        if not pool:
            pool = list(self.catalog.values())
        return random.choice(pool)

    # ==========================================
    # PLAYER COMMANDS
    # ==========================================
    @commands.hybrid_command(name="index", description="Browse all Weapons, Light Cones, Relics & Characters")
    async def index(self, ctx: commands.Context):
        if not self.catalog:
            await self.build_catalog_from_games()
        view = MasterIndexView(self, ctx.author.id)
        await ctx.send(embed=view.build_embed(), view=view)

    @commands.hybrid_command(name="dig", description="Excavate dig sites for shards, Gold, and Excavation Stones")
    async def dig(self, ctx: commands.Context):
        if not self.catalog:
            await self.build_catalog_from_games()
        if not self.catalog:
            return await ctx.send("❌ Catalog is empty! Check your build JSON files first.", ephemeral=True)

        user = self.get_user(ctx.author.id)
        now = time.time()
        ev = self._get_active_event(self.data)
        cooldown = 15 if ev else 30

        if now - user["last_dig"] < cooldown:
            rem = int(cooldown - (now - user["last_dig"]))
            return await ctx.send(f"⏳ Excavation crew is resting! Try again in **{rem}s**.", ephemeral=True)

        user["last_dig"] = now
        user["stats"]["digs"] = user["stats"].get("digs", 0) + 1
        if ev:
            user["stats"]["event_digs"] = user["stats"].get("event_digs", 0) + 1

        luck_bonus = TITLES[user["equipped_title"]]["luck_bonus"] if user["equipped_title"] in TITLES else 0.0
        gold_bonus = TITLES[user["equipped_title"]]["gold_bonus"] if user["equipped_title"] in TITLES else 1.0
        if ev:
            luck_bonus += 0.08
            gold_bonus *= ev["multiplier"]

        item = self.roll_catalog_item(luck_bonus)
        art_id = item["id"]
        cfg = RARITY_CONFIG[item["rarity"]]

        shards_found = random.randint(2, 3) if ev else random.randint(1, 2)
        gold_found = int(random.randint(40, 100) * gold_bonus)

        user["gold"] += gold_found
        user["shards"][art_id] = user["shards"].get(art_id, 0) + shards_found

        stone_drop_text = ""
        if ev or random.random() < 0.35:
            stone_key = random.choices(
                ["rough_stone", "astral_geode", "sovereign_core"],
                weights=[60, 30, 10] if ev else [75, 22, 3],
                k=1
            )[0]
            user["stones"][stone_key] = user["stones"].get(stone_key, 0) + 1
            st = GEODE_STONES[stone_key]
            stone_drop_text = f"\n🎁 **Stone Drop:** 1x {st['emoji']} **{st['name']}** (crack with `a stone {stone_key}`)"

        notes = self.check_unlocks(user)
        self._save_data()

        prefix_tag = f"🌋 [{ev['name'].upper()} {ev['multiplier']}x] " if ev else "⛏️ "
        embed = discord.Embed(
            title=f"{prefix_tag}Excavation Results",
            description=(
                f"Found **{shards_found}x [{item['name']}] Shard** `[{item['game'].upper()}]` ({cfg['emoji']} {item['rarity']})\n"
                f"Collected **🪙 {gold_found} Gold**"
                f"{stone_drop_text}"
                + ("\n\n" + "\n".join(notes) if notes else "")
            ),
            color=cfg["color"]
        )
        embed.add_field(
            name="Shard Progress",
            value=f"`{user['shards'][art_id]} / {cfg['shards']}` shards • Restore ID: `{art_id}`",
            inline=True
        )
        if item.get("image"):
            embed.set_thumbnail(url=item["image"])
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="stone", aliases=["open_stone", "geode"], description="Crack open an Excavation Stone for gacha relics")
    @app_commands.describe(stone_type="rough_stone, astral_geode, or sovereign_core")
    async def open_stone(self, ctx: commands.Context, stone_type: str = ""):
        if not self.catalog:
            await self.build_catalog_from_games()

        user = self.get_user(ctx.author.id)
        skey = stone_type.strip().lower()
        alias_map = {
            "rough": "rough_stone", "rough_stone": "rough_stone",
            "astral": "astral_geode", "geode": "astral_geode", "astral_geode": "astral_geode",
            "sovereign": "sovereign_core", "core": "sovereign_core", "sovereign_core": "sovereign_core"
        }
        skey = alias_map.get(skey, skey)

        if not skey:
            for candidate in ("sovereign_core", "astral_geode", "rough_stone"):
                if user["stones"].get(candidate, 0) > 0:
                    skey = candidate
                    break

        if skey not in GEODE_STONES:
            return await ctx.send("❌ Invalid stone type! Available: `rough_stone`, `astral_geode`, `sovereign_core`.", ephemeral=True)
        if user["stones"].get(skey, 0) <= 0:
            return await ctx.send(f"❌ You don't have any **{GEODE_STONES[skey]['name']}** left!", ephemeral=True)

        user["stones"][skey] -= 1
        user["stats"]["stones_opened"] = user["stats"].get("stones_opened", 0) + 1

        st = GEODE_STONES[skey]
        luck_bonus = TITLES[user["equipped_title"]]["luck_bonus"] if user["equipped_title"] in TITLES else 0.0
        item = self.roll_catalog_item(luck_bonus + st["rarity_boost"])
        art_id = item["id"]
        cfg = RARITY_CONFIG[item["rarity"]]

        gold_gain = random.randint(*st["gold_range"])
        user["gold"] += gold_gain

        if random.random() < st["direct_chance"]:
            if art_id not in user["artifacts"]:
                user["artifacts"].append(art_id)
                drop_msg = f"✨ **JACKPOT!** Extracted complete relic: **{item['name']}** `[{item['game'].upper()}]`!"
            else:
                refund = cfg["base_value"]
                user["gold"] += refund
                drop_msg = f"✨ Duplicate relic **{item['name']}** -> Converted to **🪙 {refund} Gold**!"
        else:
            s_gain = st["shard_count"]
            user["shards"][art_id] = user["shards"].get(art_id, 0) + s_gain
            drop_msg = f"🧩 Extracted **{s_gain}x [{item['name']}] Shards** `[{item['game'].upper()}]`!"

        notes = self.check_unlocks(user)
        self._save_data()

        embed = discord.Embed(
            title=f"{st['emoji']} Appraised {st['name']}",
            description=(
                f"{drop_msg}\n"
                f"Recovered **🪙 {gold_gain} Gold** from the crystal core!"
                + ("\n\n" + "\n".join(notes) if notes else "")
            ),
            color=cfg["color"]
        )
        if item.get("image"):
            embed.set_thumbnail(url=item["image"])
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="restore", description="Restore a complete artifact once you have enough shards")
    @app_commands.describe(artifact_id="Artifact ID from 'a index' -> View")
    async def restore(self, ctx: commands.Context, artifact_id: str):
        if not self.catalog:
            await self.build_catalog_from_games()

        user = self.get_user(ctx.author.id)
        artifact_id = artifact_id.strip().lower()

        if artifact_id not in self.catalog:
            return await ctx.send("❌ Artifact ID not found! Check `a index` -> **View** for the exact ID.", ephemeral=True)

        item = self.catalog[artifact_id]
        cfg = RARITY_CONFIG[item["rarity"]]
        have = user["shards"].get(artifact_id, 0)
        need = cfg["shards"]

        if have < need:
            return await ctx.send(f"❌ You only have **{have}/{need}** shards for **{item['name']}**!", ephemeral=True)

        user["shards"][artifact_id] -= need
        if artifact_id not in user["artifacts"]:
            user["artifacts"].append(artifact_id)
            status_msg = f"✨ Successfully restored **{item['name']}** `[{item['game'].upper()}]` and placed it on display!"
        else:
            bonus_gold = cfg["base_value"]
            user["gold"] += bonus_gold
            status_msg = f"♻️ Already owned -> Converted duplicate into **🪙 {bonus_gold} Gold**."

        notes = self.check_unlocks(user)
        self._save_data()

        embed = discord.Embed(
            title="🏺 Artifact Restoration Complete",
            description=status_msg + ("\n\n" + "\n".join(notes) if notes else ""),
            color=cfg["color"]
        )
        if item.get("image"):
            embed.set_thumbnail(url=item["image"])
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="crate", description="Open an Astral Supply Crate (Cost: 300 Gold)")
    async def crate(self, ctx: commands.Context):
        if not self.catalog:
            await self.build_catalog_from_games()

        user = self.get_user(ctx.author.id)
        cost = 300

        if user["gold"] < cost:
            return await ctx.send(f"❌ You need **🪙 {cost} Gold** to open a crate (Current: **{user['gold']}**).", ephemeral=True)

        user["gold"] -= cost
        user["stats"]["crates_opened"] = user["stats"].get("crates_opened", 0) + 1
        luck_bonus = TITLES[user["equipped_title"]]["luck_bonus"] if user["equipped_title"] in TITLES else 0.0
        item = self.roll_catalog_item(luck_bonus + 0.05)
        art_id = item["id"]
        cfg = RARITY_CONFIG[item["rarity"]]

        if random.random() < 0.35:
            if art_id not in user["artifacts"]:
                user["artifacts"].append(art_id)
                reward_text = f"🎉 **JACKPOT!** Obtained complete artifact: **{item['name']}** `[{item['game'].upper()}]`!"
            else:
                refund = cfg["base_value"]
                user["gold"] += refund
                reward_text = f"🎉 Duplicate **{item['name']}** -> Refunded **🪙 {refund} Gold**!"
        else:
            user["shards"][art_id] = user["shards"].get(art_id, 0) + 3
            reward_text = f"📦 Obtained **3x [{item['name']}] Shards** `[{item['game'].upper()}]`!"

        notes = self.check_unlocks(user)
        self._save_data()

        embed = discord.Embed(
            title=f"{cfg['emoji']} Astral Supply Crate",
            description=reward_text + ("\n\n" + "\n".join(notes) if notes else ""),
            color=cfg["color"]
        )
        if item.get("image"):
            embed.set_thumbnail(url=item["image"])
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="museum", description="View your Museum, Excavation Stones, Synergies, and Title")
    async def museum(self, ctx: commands.Context):
        if not self.catalog:
            await self.build_catalog_from_games()

        user = self.get_user(ctx.author.id)
        score, active_synergies = self.calculate_museum_score(user)

        title_display = "None equipped"
        if user["equipped_title"] in TITLES:
            t = TITLES[user["equipped_title"]]
            title_display = f"**{t['name']}** ({t['desc']})"

        stones = user["stones"]
        stone_summary = (
            f"🪨 Rough: **{stones.get('rough_stone', 0)}** | "
            f"💎 Astral: **{stones.get('astral_geode', 0)}** | "
            f"🔮 Sovereign: **{stones.get('sovereign_core', 0)}**"
        )

        embed = discord.Embed(
            title=f"🏛️ {ctx.author.display_name}'s Museum",
            color=discord.Color.teal()
        )
        embed.add_field(name="🪙 Treasury", value=f"**{user['gold']}** Gold", inline=True)
        embed.add_field(name="⭐ Museum Score", value=f"**{score}** pts", inline=True)
        embed.add_field(name="📦 Collection", value=f"**{len(user['artifacts'])}/{len(self.catalog)}**", inline=True)
        embed.add_field(name="🎖️ Equipped Title", value=title_display, inline=False)
        embed.add_field(name="🎒 Excavation Stones (`a stone`)", value=stone_summary, inline=False)

        art_lines = [
            f"{RARITY_CONFIG[self.catalog[a]['rarity']]['emoji']} **{self.catalog[a]['name']}** `[{self.catalog[a]['game'].upper()}]`"
            for a in user["artifacts"] if a in self.catalog
        ]
        add_safe_fields(embed, "🏺 Displayed Artifacts", art_lines)

        if active_synergies:
            syn_lines = [f"🔗 **{s}**" for s in active_synergies]
            add_safe_fields(embed, "✨ Active Synergies", syn_lines)

        await ctx.send(embed=embed)

    @commands.hybrid_command(name="ach", aliases=["achievements"], description="View all 12 Museum achievements and rewards")
    async def achievements_cmd(self, ctx: commands.Context):
        user = self.get_user(ctx.author.id)
        self.check_unlocks(user)
        view = AchievementPaginator(ctx.author.id, user["achievements"])
        await ctx.send(embed=view.create_embed(), view=view)

    @commands.hybrid_command(name="title", description="Cycle through your unlocked titles for stat buffs")
    async def equip_title(self, ctx: commands.Context):
        user = self.get_user(ctx.author.id)
        if not user["unlocked_titles"]:
            return await ctx.send("❌ You haven't unlocked any titles yet!", ephemeral=True)

        unlocked = user["unlocked_titles"]
        idx = (unlocked.index(user["equipped_title"]) + 1) % len(unlocked) if user["equipped_title"] in unlocked else 0
        new_tid = unlocked[idx]
        user["equipped_title"] = new_tid
        self._save_data()

        t = TITLES[new_tid]
        await ctx.send(f"🎖️ Equipped title **{t['name']}** (`{t['desc']}`)")

    @commands.hybrid_command(name="lb", aliases=["leaderboard"], description="View the server-wide Museum Leaderboard")
    async def leaderboard(self, ctx: commands.Context):
        if not self.catalog:
            await self.build_catalog_from_games()

        users_dict = self.data.get("users", {})
        if not users_dict:
            return await ctx.send("No player data recorded yet!", ephemeral=True)

        rankings = []
        for uid, udata in users_dict.items():
            score, _ = self.calculate_museum_score(udata)
            rankings.append((int(uid), score, len(udata.get("artifacts", []))))

        rankings.sort(key=lambda x: x[1], reverse=True)
        lines = [
            f"{'🥇' if i == 1 else '🥈' if i == 2 else '🥉' if i == 3 else f'**#{i}**'} <@{uid}> — **{score}** pts ({cnt} relics)"
            for i, (uid, score, cnt) in enumerate(rankings[:10], start=1)
        ]

        embed = discord.Embed(title="🏆 Astral Museum Leaderboard", color=discord.Color.gold())
        add_safe_fields(embed, "Top 10 Curators", lines)
        await ctx.send(embed=embed)

    # ==========================================
    # ADMIN RESET, SERVER EVENT & GOD-MODE COMMANDS
    # ==========================================
    @commands.hybrid_command(name="admin_reset", description="[Admin] Reset a player's Museum save data")
    @app_commands.describe(member="Target user to reset")
    async def admin_reset(self, ctx: commands.Context, member: discord.Member):
        if not ctx.author.guild_permissions.administrator:
            return await ctx.send("❌ Administrator permission required!", ephemeral=True)
        uid = str(member.id)
        if uid in self.data.get("users", {}):
            del self.data["users"][uid]
            self._save_data()
            return await ctx.send(f"🗑️ Reset all Museum data for **{member.display_name}**.")
        await ctx.send(f"ℹ️ **{member.display_name}** has no saved Museum data.", ephemeral=True)

    @commands.hybrid_command(name="event", description="Check active Server Event or start/stop one (Admin)")
    @app_commands.describe(action="status, start, or stop", hours="Duration in hours (default 1.0)", multiplier="Reward multiplier (default 2.0)")
    async def event_cmd(self, ctx: commands.Context, action: str = "status", hours: float = 1.0, multiplier: float = 2.0):
        act = action.strip().lower()
        if act == "status":
            ev = self._get_active_event(self.data)
            if ev:
                return await ctx.send(
                    f"🌋 **ACTIVE SERVER EVENT:** `{ev['name']}` (`{ev['multiplier']}x` multiplier)\n"
                    f"⏳ Time remaining: **{ev['time_left']}**\n"
                    f"🔥 Perks: **{ev['multiplier']}x Gold**, **50% faster dig cooldown**, and **100% Excavation Stone drops**!"
                )
            return await ctx.send("💤 No active server event right now. Admins can trigger one with `a event start 1 2.0`.")

        if not ctx.author.guild_permissions.administrator:
            return await ctx.send("❌ Only Server Administrators can start or stop events!", ephemeral=True)

        if act == "start":
            hours = max(0.1, min(48.0, hours))
            multiplier = max(1.5, min(10.0, multiplier))
            msg = await self._set_global_event(multiplier=multiplier, hours=hours, name="Multiverse Fever")
            embed = discord.Embed(
                title="🌋 SERVER EVENT ACTIVATED!",
                description=(
                    f"{msg}\n"
                    f"• **{multiplier}x Gold** & **100% Excavation Stone drops** on `a dig`!\n"
                    "• Crack stones with `a stone` for high-rarity artifacts!"
                ),
                color=discord.Color.orange()
            )
            await ctx.send(embed=embed)
        elif act == "stop":
            self.data["_global_event"] = None
            self._save_data()
            await ctx.send("🛑 Ended the active server event.")

    @commands.hybrid_command(name="god", description="[Admin God-Mode] Grant Gold, Stones, Shards, or Artifacts to any user")
    @app_commands.describe(
        target="Target member",
        mode="gold | stone | shard | artifact | max",
        value="Amount or ID (e.g. 10000, sovereign_core, hsr_wpn_a_grounded_ascent)"
    )
    async def god_mode(self, ctx: commands.Context, target: discord.Member, mode: str, value: str = "1"):
        if not ctx.author.guild_permissions.administrator:
            return await ctx.send("❌ Administrator permission required for God-Mode!", ephemeral=True)

        if not self.catalog:
            await self.build_catalog_from_games()

        user = self.get_user(target.id)
        m = mode.strip().lower()

        if m == "gold":
            amt = int(value)
            user["gold"] += amt
            msg = f"⚡ **[GOD-MODE]** Added **🪙 {amt} Gold** to **{target.display_name}** (Total: **{user['gold']}**)."
        elif m == "stone":
            skey = value.strip().lower()
            if skey not in GEODE_STONES:
                return await ctx.send("❌ Valid stones: `rough_stone`, `astral_geode`, `sovereign_core`.", ephemeral=True)
            user["stones"][skey] = user["stones"].get(skey, 0) + 5
            msg = f"⚡ **[GOD-MODE]** Granted **5x {GEODE_STONES[skey]['name']}** to **{target.display_name}**."
        elif m == "shard":
            aid = value.strip().lower()
            if aid not in self.catalog:
                return await ctx.send("❌ Artifact ID not found in catalog!", ephemeral=True)
            user["shards"][aid] = user["shards"].get(aid, 0) + 10
            msg = f"⚡ **[GOD-MODE]** Granted **10x [{self.catalog[aid]['name']}] Shards** to **{target.display_name}**."
        elif m == "artifact":
            aid = value.strip().lower()
            if aid not in self.catalog:
                return await ctx.send("❌ Artifact ID not found in catalog!", ephemeral=True)
            if aid not in user["artifacts"]:
                user["artifacts"].append(aid)
            msg = f"⚡ **[GOD-MODE]** Unlocked artifact **{self.catalog[aid]['name']}** for **{target.display_name}**."
        elif m == "max":
            user["gold"] += 999999
            user["stones"] = {"rough_stone": 99, "astral_geode": 99, "sovereign_core": 99}
            user["unlocked_titles"] = list(TITLES.keys())
            user["equipped_title"] = "dao_sovereign"
            msg = f"⚡ **[GOD-MODE MAX]** Maxed out Gold, Stones, and Sovereign Title for **{target.display_name}**!"
        else:
            return await ctx.send("❌ Invalid mode! Use: `gold`, `stone`, `shard`, `artifact`, or `max`.", ephemeral=True)

        self.check_unlocks(user)
        self._save_data()
        await ctx.send(msg)


async def setup(bot: commands.Bot):
    await bot.add_cog(MuseumGame(bot))
