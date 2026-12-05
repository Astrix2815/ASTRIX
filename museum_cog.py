import discord
from discord.ext import commands, tasks
from discord import app_commands
import json
import os
import random
import time
import asyncio
import aiohttp
import base64
from datetime import datetime

# ==========================================
# RARITY CONFIGURATION
# ==========================================
RARITY_CONFIG = {
    "Common": {
        "weight": 45.0,
        "emoji": "⚪",
        "color": discord.Color.light_grey(),
        "value_bonus": 1.0,
        "lore": "Standard field-issue relic recovered from outer sectors."
    },
    "Rare": {
        "weight": 30.0,
        "emoji": "🔵",
        "color": discord.Color.blue(),
        "value_bonus": 1.35,
        "lore": "Distinguished combat artifact with notable tactical synergy."
    },
    "Epic": {
        "weight": 14.0,
        "emoji": "🟣",
        "color": discord.Color.purple(),
        "value_bonus": 1.6,
        "lore": "High-demand signature gear wielded by fan-favorite heroes."
    },
    "Legendary": {
        "weight": 7.5,
        "emoji": "🟡",
        "color": discord.Color.gold(),
        "value_bonus": 2.0,
        "lore": "Iconic meta-defining armament revered across the multiverse."
    },
    "Mythic": {
        "weight": 3.5,
        "emoji": "🔴",
        "color": discord.Color.red(),
        "value_bonus": 3.0,
        "lore": "Transcendent sovereign relic humming with primordial authority."
    }
}

# ==========================================
# EXCAVATION GEODE STONES (GACHA STONES)
# ==========================================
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

# ==========================================
# ARTIFACTS & SYNERGY SETS
# ==========================================
ARTIFACTS = {
    "jade_abacus": {
        "name": "Jade Abacus of Altruism",
        "rarity": "Rare",
        "set": "Xianzhou Fleet",
        "shards_needed": 3,
        "base_value": 150,
        "image": "https://static.wikia.nocookie.net/houkai-star-rail/images/7/7c/Curio_Jade_Abacus_of_Altruism.png",
        "desc": "An intricate jade calculator charting the trajectory of the Xianzhou Alliance."
    },
    "gold_coin_discord": {
        "name": "Gold Coin of Discord",
        "rarity": "Epic",
        "set": "Simulated Universe",
        "shards_needed": 4,
        "base_value": 350,
        "image": "https://static.wikia.nocookie.net/houkai-star-rail/images/4/4e/Curio_Gold_Coin_of_Discord.png",
        "desc": "A gilded coin bringing unpredictable fortune inside the Simulated Universe."
    },
    "crown_of_the_mundane": {
        "name": "Laurel Crown of Planar Shifts",
        "rarity": "Epic",
        "set": "Simulated Universe",
        "shards_needed": 4,
        "base_value": 400,
        "image": "https://static.wikia.nocookie.net/houkai-star-rail/images/2/25/Curio_Laurel_Crown_of_Planar_Shifts.png",
        "desc": "A ceremonial wreath that turns narrow defeats into miraculous victories."
    },
    "rutilant_scepter": {
        "name": "Scepter of the Sovereign",
        "rarity": "Legendary",
        "set": "Astral Vault",
        "shards_needed": 5,
        "base_value": 900,
        "image": "https://static.wikia.nocookie.net/houkai-star-rail/images/a/a2/Curio_Robe_of_The_Beauty.png",
        "desc": "A radiant scepter resonating with the authority of ancient rulers."
    },
    "tsaritsa_signet": {
        "name": "Cryo Sovereign's Signet",
        "rarity": "Mythic",
        "set": "Astral Vault",
        "shards_needed": 6,
        "base_value": 2000,
        "image": "https://static.wikia.nocookie.net/gensin-impact/images/d/d0/Item_Shivada_Jade_Gemstone.png",
        "desc": "A supreme frost signet capable of freezing time itself."
    }
}

SYNERGIES = {
    "Simulated Universe": {
        "required": ["gold_coin_discord", "crown_of_the_mundane"],
        "bonus_multiplier": 1.25,
        "desc": "+25% Museum Score when displaying the complete Simulated Universe set."
    },
    "Astral Vault": {
        "required": ["rutilant_scepter", "tsaritsa_signet"],
        "bonus_multiplier": 1.50,
        "desc": "+50% Museum Score when displaying both Astral Vault relics."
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
        "req_artifacts": 3,
        "luck_bonus": 0.05,
        "gold_bonus": 1.15,
        "desc": "+5% Rare Drop Luck | +15% Gold Gain"
    },
    "dao_sovereign": {
        "name": "Sovereign Curator",
        "req_artifacts": 5,
        "luck_bonus": 0.10,
        "gold_bonus": 1.30,
        "desc": "+10% Rare Drop Luck | +30% Gold Gain"
    }
}

# ==========================================
# 12 ACHIEVEMENTS (PAGINATED TO PREVENT 1024 CHAR ERROR)
# ==========================================
ACHIEVEMENTS = {
    "first_dig": {"name": "First Strike", "desc": "Excavate a dig site for the first time", "reward": 100},
    "dig_10": {"name": "Diligent Digger", "desc": "Complete 10 excavations", "reward": 250},
    "dig_50": {"name": "Master Geologist", "desc": "Complete 50 excavations", "reward": 800},
    "first_relic": {"name": "Curator's Debut", "desc": "Restore your first complete artifact", "reward": 200},
    "collector_3": {"name": "Rising Collector", "desc": "Display 3 artifacts in your museum", "reward": 500},
    "full_museum": {"name": "Grand Archivist", "desc": "Complete 100% of the artifact index", "reward": 2500},
    "first_stone": {"name": "Geode Breaker", "desc": "Crack open your first excavation stone", "reward": 150},
    "stone_15": {"name": "Master Appraiser", "desc": "Crack open 15 excavation stones", "reward": 700},
    "event_hunter": {"name": "Fever Hunter", "desc": "Dig during an active Multiverse Fever event", "reward": 400},
    "gacha_addict": {"name": "Supply Enthusiast", "desc": "Open 5 Astral Supply Crates", "reward": 450},
    "rich_curator": {"name": "Gilded Tycoon", "desc": "Hold at least 5,000 Gold at once", "reward": 1000},
    "synergy_master": {"name": "Resonance Master", "desc": "Activate at least 1 Synergy set bonus", "reward": 600}
}


# ==========================================
# SAFE FIELD HELPER (PREVENTS 50035 / >1024 CHARS)
# ==========================================
def add_safe_fields(embed: discord.Embed, field_name: str, lines: list[str], inline: bool = False):
    if not lines:
        embed.add_field(name=field_name, value="*None*", inline=inline)
        return

    chunks = []
    current_chunk = ""
    for line in lines:
        if len(current_chunk) + len(line) + 1 > 980:
            chunks.append(current_chunk)
            current_chunk = line
        else:
            current_chunk = f"{current_chunk}\n{line}" if current_chunk else line

    if current_chunk:
        chunks.append(current_chunk)

    for idx, chunk in enumerate(chunks):
        name = field_name if idx == 0 else f"{field_name} ({idx + 1})"
        embed.add_field(name=name, value=chunk, inline=inline)


# ==========================================
# PAGINATORS FOR INDEX & ACHIEVEMENTS
# ==========================================
class IndexPaginator(discord.ui.View):
    def __init__(self, user_id: int, artifact_keys: list):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.artifact_keys = artifact_keys
        self.current_page = 0

    def create_embed(self) -> discord.Embed:
        key = self.artifact_keys[self.current_page]
        item = ARTIFACTS[key]
        rarity = item["rarity"]
        cfg = RARITY_CONFIG[rarity]

        embed = discord.Embed(
            title=f"{cfg['emoji']} {item['name']}",
            description=f"*{item['desc']}*\n\n> {cfg['lore']}",
            color=cfg["color"]
        )
        embed.add_field(name="Rarity", value=f"**{rarity}**", inline=True)
        embed.add_field(name="Synergy Set", value=f"`{item['set']}`", inline=True)
        embed.add_field(name="Shards Needed", value=f"**{item['shards_needed']}** shards", inline=True)
        embed.add_field(
            name="Museum Value",
            value=f"🪙 **{int(item['base_value'] * cfg['value_bonus'])}** pts",
            inline=True
        )
        if item.get("image"):
            embed.set_thumbnail(url=item["image"])
        embed.set_footer(text=f"Page {self.current_page + 1}/{len(self.artifact_keys)} • ID: {key} | Use 'a restore {key}'")
        return embed

    @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("You cannot control someone else's menu!", ephemeral=True)
        self.current_page = (self.current_page - 1) % len(self.artifact_keys)
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("You cannot control someone else's menu!", ephemeral=True)
        self.current_page = (self.current_page + 1) % len(self.artifact_keys)
        await interaction.response.edit_message(embed=self.create_embed(), view=self)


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
# MAIN COG: MUSEUM & MULTIVERSE FEVER EVENTS
# ==========================================
class MuseumCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.data_file = "museum_data.json"
        self.data = self._load_saves()
        self.event_channel_id = int(os.getenv("EVENT_CHANNEL_ID", "0"))

        self.github_token = os.getenv("GITHUB_TOKEN")
        self.github_repo = os.getenv("GITHUB_REPO")
        self.github_path = os.getenv("GITHUB_DATA_PATH", "museum_data.json")

        self.random_event_loop.start()

    def cog_unload(self):
        self.random_event_loop.cancel()

    def _load_saves(self) -> dict:
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
            except Exception:
                pass
        return {"users": {}, "global_event": None}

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
    # GLOBAL EVENT HELPERS
    # ==========================================
    def get_active_event(self) -> dict | None:
        ev = self.data.get("global_event")
        if not ev:
            return None
        ends_at_str = ev.get("ends_at")
        if not ends_at_str:
            return None
        ends_at = datetime.fromisoformat(ends_at_str)
        if datetime.now() >= ends_at:
            self.data["global_event"] = None
            self._save_data()
            return None
        rem = ends_at - datetime.now()
        hrs, rem_sec = divmod(int(rem.total_seconds()), 3600)
        mins, _ = divmod(rem_sec, 60)
        return {
            "name": ev.get("name", "Multiverse Fever"),
            "multiplier": float(ev.get("multiplier", 2.0)),
            "time_left": f"{hrs}h {mins}m"
        }

    async def set_global_event(self, multiplier: float, hours: float, name: str = "Multiverse Fever") -> str:
        from datetime import timedelta
        ends_at = datetime.now() + timedelta(hours=hours)
        self.data["global_event"] = {
            "name": name,
            "multiplier": multiplier,
            "ends_at": ends_at.isoformat()
        }
        self._save_data()
        return f"**{name}** (`{multiplier}x` rewards) is now live for **{hours}h**!"

    @tasks.loop(minutes=45)
    async def random_event_loop(self):
        if self.get_active_event():
            return
        if random.random() < 0.35:
            ev_name = random.choice(["Multiverse Fever", "Astral Vein Surge", "Sovereign Relic Rush"])
            msg = await self.set_global_event(multiplier=2.0, hours=0.5, name=ev_name)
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
                        "• Crack stones with `a stone` (`/stone`) to gacha rare relics!"
                    ),
                    color=discord.Color.orange()
                )
                await channel.send(embed=embed)

    @random_event_loop.before_loop
    async def before_random_event(self):
        await self.bot.wait_until_ready()

    # ==========================================
    # SCORING, ACHIEVEMENTS & GACHA ROLLS
    # ==========================================
    def calculate_museum_score(self, user_data: dict) -> tuple[int, list]:
        base_total = 0
        for art_id in user_data["artifacts"]:
            if art_id in ARTIFACTS:
                item = ARTIFACTS[art_id]
                mult = RARITY_CONFIG[item["rarity"]]["value_bonus"]
                base_total += int(item["base_value"] * mult)

        active_synergies = []
        synergy_mult = 1.0
        for syn_name, syn_info in SYNERGIES.items():
            if all(req in user_data["artifacts"] for req in syn_info["required"]):
                active_synergies.append(syn_name)
                synergy_mult *= syn_info["bonus_multiplier"]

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
        if art_count >= 3:
            self.grant_achievement(user_data, "collector_3", notes)
        if art_count >= len(ARTIFACTS):
            self.grant_achievement(user_data, "full_museum", notes)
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

    def roll_artifact(self, luck_bonus: float = 0.0) -> str:
        rarities = list(RARITY_CONFIG.keys())
        weights = []
        for r in rarities:
            w = RARITY_CONFIG[r]["weight"]
            if r in ("Epic", "Legendary", "Mythic"):
                w *= (1.0 + luck_bonus * 5)
            weights.append(w)

        chosen_rarity = random.choices(rarities, weights=weights, k=1)[0]
        pool = [k for k, v in ARTIFACTS.items() if v["rarity"] == chosen_rarity]
        return random.choice(pool if pool else list(ARTIFACTS.keys()))

    # ==========================================
    # HYBRID COMMANDS (WORKS WITH BOTH "a <cmd>" AND "/<cmd>")
    # ==========================================
    @commands.hybrid_command(name="dig", description="Excavate dig sites for artifact shards, Gold, and Excavation Stones")
    async def dig(self, ctx: commands.Context):
        user = self.get_user(ctx.author.id)
        now = time.time()
        ev = self.get_active_event()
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

        art_id = self.roll_artifact(luck_bonus)
        item = ARTIFACTS[art_id]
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
                f"Found **{shards_found}x [{item['name']}] Shard** ({cfg['emoji']} {item['rarity']})\n"
                f"Collected **🪙 {gold_found} Gold**"
                f"{stone_drop_text}"
                + ("\n\n" + "\n".join(notes) if notes else "")
            ),
            color=cfg["color"]
        )
        embed.add_field(
            name="Shard Progress",
            value=f"`{user['shards'][art_id]} / {item['shards_needed']}` shards (ID: `{art_id}`)",
            inline=True
        )
        if item.get("image"):
            embed.set_thumbnail(url=item["image"])
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="stone", aliases=["open_stone", "geode"], description="Crack open an Excavation Stone to gacha rare relics")
    @app_commands.describe(stone_type="rough_stone, astral_geode, or sovereign_core (leave blank to auto-pick)")
    async def open_stone(self, ctx: commands.Context, stone_type: str = ""):
        user = self.get_user(ctx.author.id)
        skey = stone_type.strip().lower()

        # Cho phép gõ tên ngắn gọn
        alias_map = {
            "rough": "rough_stone", "rough_stone": "rough_stone",
            "astral": "astral_geode", "geode": "astral_geode", "astral_geode": "astral_geode",
            "sovereign": "sovereign_core", "core": "sovereign_core", "sovereign_core": "sovereign_core"
        }
        skey = alias_map.get(skey, skey)

        if not skey:
            # Tự chọn viên đá hiếm nhất đang có
            for candidate in ("sovereign_core", "astral_geode", "rough_stone"):
                if user["stones"].get(candidate, 0) > 0:
                    skey = candidate
                    break

        if skey not in GEODE_STONES:
            return await ctx.send(
                "❌ Invalid stone type! Available: `rough_stone`, `astral_geode`, `sovereign_core`.",
                ephemeral=True
            )

        if user["stones"].get(skey, 0) <= 0:
            return await ctx.send(f"❌ You don't have any **{GEODE_STONES[skey]['name']}** left!", ephemeral=True)

        user["stones"][skey] -= 1
        user["stats"]["stones_opened"] = user["stats"].get("stones_opened", 0) + 1

        st = GEODE_STONES[skey]
        luck_bonus = TITLES[user["equipped_title"]]["luck_bonus"] if user["equipped_title"] in TITLES else 0.0
        art_id = self.roll_artifact(luck_bonus + st["rarity_boost"])
        item = ARTIFACTS[art_id]
        cfg = RARITY_CONFIG[item["rarity"]]

        gold_gain = random.randint(*st["gold_range"])
        user["gold"] += gold_gain

        if random.random() < st["direct_chance"]:
            if art_id not in user["artifacts"]:
                user["artifacts"].append(art_id)
                drop_msg = f"✨ **JACKPOT!** Extracted a complete relic: **{item['name']}**!"
            else:
                refund = item["base_value"]
                user["gold"] += refund
                drop_msg = f"✨ Duplicate relic **{item['name']}** -> Converted to **🪙 {refund} Gold**!"
        else:
            s_gain = st["shard_count"]
            user["shards"][art_id] = user["shards"].get(art_id, 0) + s_gain
            drop_msg = f"🧩 Extracted **{s_gain}x [{item['name']}] Shards**!"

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

    @commands.hybrid_command(name="event", description="Check active Multiverse Fever event or start/stop one (Admin)")
    @app_commands.describe(action="status, start, or stop", hours="Duration in hours (default 1.0)")
    async def event_cmd(self, ctx: commands.Context, action: str = "status", hours: float = 1.0):
        act = action.strip().lower()
        if act == "status":
            ev = self.get_active_event()
            if ev:
                return await ctx.send(
                    f"🌋 **ACTIVE EVENT:** `{ev['name']}` (`{ev['multiplier']}x` multiplier)\n"
                    f"⏳ Time remaining: **{ev['time_left']}**\n"
                    f"🔥 Perks: **2x Gold**, **50% faster dig cooldown**, and **100% Excavation Stone drops**!"
                )
            return await ctx.send("💤 No active event right now. Admins can trigger one with `a event start 1`.")

        if not ctx.author.guild_permissions.administrator:
            return await ctx.send("❌ Only Server Administrators can start or stop events!", ephemeral=True)

        if act == "start":
            hours = max(0.1, min(24.0, hours))
            msg = await self.set_global_event(multiplier=2.0, hours=hours, name="Multiverse Fever")
            embed = discord.Embed(
                title="🌋 ADMIN STARTED GLOBAL EVENT!",
                description=(
                    f"{msg}\n"
                    "• **2x Gold** & **100% Excavation Stone drops** on `a dig`!\n"
                    "• Crack stones with `a stone` for high-rarity artifacts!"
                ),
                color=discord.Color.orange()
            )
            await ctx.send(embed=embed)
        elif act == "stop":
            self.data["global_event"] = None
            self._save_data()
            await ctx.send("🛑 Ended the active global event.")

    @commands.hybrid_command(name="restore", description="Restore a complete artifact once you have enough shards")
    @app_commands.describe(artifact_id="Artifact ID from 'a index'")
    async def restore(self, ctx: commands.Context, artifact_id: str):
        user = self.get_user(ctx.author.id)
        artifact_id = artifact_id.strip().lower()

        if artifact_id not in ARTIFACTS:
            return await ctx.send("❌ Artifact ID not found! Check `a index` for valid IDs.", ephemeral=True)

        item = ARTIFACTS[artifact_id]
        have = user["shards"].get(artifact_id, 0)
        need = item["shards_needed"]

        if have < need:
            return await ctx.send(f"❌ You only have **{have}/{need}** shards for **{item['name']}**!", ephemeral=True)

        user["shards"][artifact_id] -= need
        if artifact_id not in user["artifacts"]:
            user["artifacts"].append(artifact_id)
            status_msg = f"✨ Successfully restored **{item['name']}** and placed it on display!"
        else:
            bonus_gold = item["base_value"]
            user["gold"] += bonus_gold
            status_msg = f"♻️ Already owned -> Converted duplicate into **🪙 {bonus_gold} Gold**."

        notes = self.check_unlocks(user)
        self._save_data()

        cfg = RARITY_CONFIG[item["rarity"]]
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
        user = self.get_user(ctx.author.id)
        cost = 300

        if user["gold"] < cost:
            return await ctx.send(f"❌ You need **🪙 {cost} Gold** to open a crate (Current: **{user['gold']}**).", ephemeral=True)

        user["gold"] -= cost
        user["stats"]["crates_opened"] = user["stats"].get("crates_opened", 0) + 1
        luck_bonus = TITLES[user["equipped_title"]]["luck_bonus"] if user["equipped_title"] in TITLES else 0.0
        art_id = self.roll_artifact(luck_bonus + 0.05)
        item = ARTIFACTS[art_id]
        cfg = RARITY_CONFIG[item["rarity"]]

        if random.random() < 0.35:
            if art_id not in user["artifacts"]:
                user["artifacts"].append(art_id)
                reward_text = f"🎉 **JACKPOT!** Obtained complete artifact: **{item['name']}**!"
            else:
                refund = item["base_value"]
                user["gold"] += refund
                reward_text = f"🎉 Duplicate **{item['name']}** -> Refunded **🪙 {refund} Gold**!"
        else:
            user["shards"][art_id] = user["shards"].get(art_id, 0) + 3
            reward_text = f"📦 Obtained **3x [{item['name']}] Shards**!"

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
        embed.add_field(name="📦 Collection", value=f"**{len(user['artifacts'])}/{len(ARTIFACTS)}**", inline=True)
        embed.add_field(name="🎖️ Equipped Title", value=title_display, inline=False)
        embed.add_field(name="🎒 Excavation Stones (`a stone`)", value=stone_summary, inline=False)

        art_lines = [
            f"{RARITY_CONFIG[ARTIFACTS[a]['rarity']]['emoji']} **{ARTIFACTS[a]['name']}**"
            for a in user["artifacts"] if a in ARTIFACTS
        ]
        add_safe_fields(embed, "🏺 Displayed Artifacts", art_lines)

        if active_synergies:
            syn_lines = [f"🔗 **{s}**: {SYNERGIES[s]['desc']}" for s in active_synergies]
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

    @commands.hybrid_command(name="index", description="Browse the complete Artifact Index with images")
    async def index(self, ctx: commands.Context):
        keys = list(ARTIFACTS.keys())
        view = IndexPaginator(ctx.author.id, keys)
        await ctx.send(embed=view.create_embed(), view=view)

    @commands.hybrid_command(name="lb", aliases=["leaderboard"], description="View the server-wide Museum Leaderboard")
    async def leaderboard(self, ctx: commands.Context):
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


async def setup(bot: commands.Bot):
    await bot.add_cog(MuseumCog(bot))
