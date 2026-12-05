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

# ==========================================
# CẤU HÌNH ĐỘ HIẾM & PHẦN THƯỞNG
# ==========================================
RARITY_CONFIG = {
    "Common": {
        "weight": 45.0,
        "emoji": "⚪",
        "color": discord.Color.light_grey(),
        "value_bonus": 1.0,
        "lore": "Di vật phổ thông thu thập từ các khu vực ngoại vi."
    },
    "Rare": {
        "weight": 30.0,
        "emoji": "🔵",
        "color": discord.Color.blue(),
        "value_bonus": 1.35,
        "lore": "Cổ vật chiến đấu tinh xảo mang cộng hưởng chiến thuật."
    },
    "Epic": {
        "weight": 14.0,
        "emoji": "🟣",
        "color": discord.Color.purple(),
        "value_bonus": 1.6,
        "lore": "Trang bị trấn phái quý hiếm được giới sưu tầm săn đón."
    },
    "Legendary": {
        "weight": 7.5,
        "emoji": "🟡",
        "color": discord.Color.gold(),
        "value_bonus": 2.0,
        "lore": "Thánh vật định hình thời đại vang danh khắp đa vũ trụ."
    },
    "Mythic": {
        "weight": 3.5,
        "emoji": "🔴",
        "color": discord.Color.red(),
        "value_bonus": 3.0,
        "lore": "Di vật Chí Tôn tối thượng mang quyền năng nguyên thủy."
    }
}

# ==========================================
# CẤU HÌNH TÚI ĐÁ KHẢO CỔ (EVENT GACHA STONES)
# ==========================================
GEODE_STONES = {
    "rough_stone": {
        "name": "Đá Thô Sơ Khai",
        "emoji": "🪨",
        "rarity_boost": 0.05,
        "gold_range": (80, 180),
        "shard_count": 2,
        "desc": "Viên đá phủ bụi cổ đại, có tỷ lệ nhỏ chứa mảnh hiếm."
    },
    "astral_geode": {
        "name": "Tinh Thạch Tinh Tú",
        "emoji": "💎",
        "rarity_boost": 0.25,
        "gold_range": (250, 500),
        "shard_count": 4,
        "desc": "Kết tinh năng lượng vũ trụ, tăng mạnh tỷ lệ ra Epic/Legendary."
    },
    "sovereign_core": {
        "name": "Hạch Tâm Chí Tôn",
        "emoji": "🔮",
        "rarity_boost": 0.60,
        "gold_range": (600, 1200),
        "shard_count": 6,
        "desc": "Bảo thạch cực hiếm chỉ rơi trong Event lớn, cơ hội cao ra thẳng cổ vật Mythic!"
    }
}

# ==========================================
# DANH SÁCH CỔ VẬT & SYNERGY
# ==========================================
ARTIFACTS = {
    "jade_abacus": {
        "name": "Jade Abacus of Altruism",
        "rarity": "Rare",
        "set": "Xianzhou Fleet",
        "shards_needed": 3,
        "base_value": 150,
        "image": "https://static.wikia.nocookie.net/houkai-star-rail/images/7/7c/Curio_Jade_Abacus_of_Altruism.png",
        "desc": "Bàn tính ngọc tính toán quỹ đạo của liên minh Xianzhou."
    },
    "gold_coin_discord": {
        "name": "Gold Coin of Discord",
        "rarity": "Epic",
        "set": "Simulated Universe",
        "shards_needed": 4,
        "base_value": 350,
        "image": "https://static.wikia.nocookie.net/houkai-star-rail/images/4/4e/Curio_Gold_Coin_of_Discord.png",
        "desc": "Đồng xu vàng mang lại may mắn lẫn hỗn loạn trong Vũ Trụ Mô Phỏng."
    },
    "crown_of_the_mundane": {
        "name": "Laurel Crown of Planar Shifts",
        "rarity": "Epic",
        "set": "Simulated Universe",
        "shards_needed": 4,
        "base_value": 400,
        "image": "https://static.wikia.nocookie.net/houkai-star-rail/images/2/25/Curio_Laurel_Crown_of_Planar_Shifts.png",
        "desc": "Vòng nguyệt quế giúp người sở hữu lật ngược thế cờ trong gang tấc."
    },
    "rutilant_scepter": {
        "name": "Scepter of the Sovereign",
        "rarity": "Legendary",
        "set": "Astral Vault",
        "shards_needed": 5,
        "base_value": 900,
        "image": "https://static.wikia.nocookie.net/houkai-star-rail/images/a/a2/Curio_Robe_of_The_Beauty.png",
        "desc": "Quyền trượng tỏa ánh hào quang của bậc đế vương cổ đại."
    },
    "tsaritsa_signet": {
        "name": "Cryo Sovereign's Signet",
        "rarity": "Mythic",
        "set": "Astral Vault",
        "shards_needed": 6,
        "base_value": 2000,
        "image": "https://static.wikia.nocookie.net/gensin-impact/images/d/d0/Item_Shivada_Jade_Gemstone.png",
        "desc": "Ấn ký băng giá tối thượng mang quyền năng ngưng đọng thời gian."
    }
}

SYNERGIES = {
    "Simulated Universe": {
        "required": ["gold_coin_discord", "crown_of_the_mundane"],
        "bonus_multiplier": 1.25,
        "desc": "+25% Giá trị bảo tàng khi trưng bày đủ bộ Simulated Universe."
    },
    "Astral Vault": {
        "required": ["rutilant_scepter", "tsaritsa_signet"],
        "bonus_multiplier": 1.50,
        "desc": "+50% Giá trị bảo tàng khi sở hữu song bảo Astral Vault."
    }
}

TITLES = {
    "novice_digger": {
        "name": "Nhà Khảo Cổ Tập Sự",
        "req_artifacts": 1,
        "luck_bonus": 0.02,
        "gold_bonus": 1.05,
        "desc": "+2% Tỷ lệ rơi đồ hiếm | +5% Vàng"
    },
    "relic_curator": {
        "name": "Người Giữ Đền Cổ Vật",
        "req_artifacts": 3,
        "luck_bonus": 0.05,
        "gold_bonus": 1.15,
        "desc": "+5% Tỷ lệ rơi đồ hiếm | +15% Vàng"
    },
    "dao_sovereign": {
        "name": "Chí Tôn Bảo Tàng",
        "req_artifacts": 5,
        "luck_bonus": 0.10,
        "gold_bonus": 1.30,
        "desc": "+10% Tỷ lệ rơi đồ hiếm | +30% Vàng"
    }
}

# ==========================================
# 12 THÀNH TỰU (ĐÃ TỐI ƯU CHIA TRANG CHỐNG LỖI 1024 KÝ TỰ)
# ==========================================
ACHIEVEMENTS = {
    "first_dig": {"name": "Nhát Cuốc Đầu Tiên", "desc": "Khai quật di tích lần đầu tiên", "reward": 100},
    "dig_10": {"name": "Thợ Mỏ Chăm Chỉ", "desc": "Đạt 10 lần khai quật di tích", "reward": 250},
    "dig_50": {"name": "Chuyên Gia Địa Chất", "desc": "Đạt 50 lần khai quật di tích", "reward": 800},
    "first_relic": {"name": "Khởi Đầu Khảo Cổ", "desc": "Phục chế thành công cổ vật đầu tiên", "reward": 200},
    "collector_3": {"name": "Nhà Sưu Tầm Trẻ", "desc": "Sở hữu 3 cổ vật trong bảo tàng", "reward": 500},
    "full_museum": {"name": "Bậc Thầy Sưu Tầm", "desc": "Hoàn thiện 100% danh mục cổ vật", "reward": 2500},
    "first_stone": {"name": "Thợ Đập Đá", "desc": "Mở túi đá khảo cổ lần đầu tiên", "reward": 150},
    "stone_15": {"name": "Bậc Thầy Giám Định", "desc": "Mở tổng cộng 15 viên đá khảo cổ", "reward": 700},
    "event_hunter": {"name": "Thợ Săn Sự Kiện", "desc": "Tham gia khai quật trong Event Khảo Cổ", "reward": 400},
    "gacha_addict": {"name": "Tín Đồ Nhân Phẩm", "desc": "Mở 5 Hòm Tiếp Tế Astral", "reward": 450},
    "rich_curator": {"name": "Tài Phiệt Cổ Vật", "desc": "Tích lũy trên 5,000 Vàng", "reward": 1000},
    "synergy_master": {"name": "Bậc Thầy Cộng Hưởng", "desc": "Kích hoạt ít nhất 1 bộ Synergy", "reward": 600}
}


# ==========================================
# HÀM TIỆN ÍCH CHIA FIELD AN TOÀN (FIX LỖI 50035 / 1024 CHARS)
# ==========================================
def add_safe_fields(embed: discord.Embed, field_name: str, lines: list[str], inline: bool = False):
    """Tự động chia nhỏ danh sách thành nhiều field <= 1000 ký tự để không bao giờ dính lỗi 400 Bad Request."""
    if not lines:
        embed.add_field(name=field_name, value="*Trống*", inline=inline)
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
        name = field_name if idx == 0 else f"{field_name} (tiếp {idx + 1})"
        embed.add_field(name=name, value=chunk, inline=inline)


# ==========================================
# VIEW PHÂN TRANG CHO /MUSEUM INDEX & /MUSEUM ACH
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
        embed.add_field(name="Độ hiếm", value=f"**{rarity}**", inline=True)
        embed.add_field(name="Bộ Synergy", value=f"`{item['set']}`", inline=True)
        embed.add_field(name="Mảnh cần ghép", value=f"**{item['shards_needed']}** mảnh", inline=True)
        embed.add_field(
            name="Giá trị cơ bản",
            value=f"🪙 **{int(item['base_value'] * cfg['value_bonus'])}** điểm",
            inline=True
        )
        if item.get("image"):
            embed.set_thumbnail(url=item["image"])
        embed.set_footer(text=f"Trang {self.current_page + 1}/{len(self.artifact_keys)} • Mã: {key} | Có thể rơi từ /dig & Đá Khảo Cổ")
        return embed

    @discord.ui.button(label="◀ Trước", style=discord.ButtonStyle.secondary)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bạn không thể bấm nút của người khác!", ephemeral=True)
        self.current_page = (self.current_page - 1) % len(self.artifact_keys)
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    @discord.ui.button(label="Sau ▶", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bạn không thể bấm nút của người khác!", ephemeral=True)
        self.current_page = (self.current_page + 1) % len(self.artifact_keys)
        await interaction.response.edit_message(embed=self.create_embed(), view=self)


class AchievementPaginator(discord.ui.View):
    def __init__(self, user_id: int, unlocked_ids: list):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.unlocked_ids = set(unlocked_ids)
        self.ach_items = list(ACHIEVEMENTS.items())
        self.per_page = 6  # Mỗi trang 6 thành tựu -> luôn dưới 600 ký tự, không bao giờ lỗi 1024!
        self.current_page = 0
        self.total_pages = (len(self.ach_items) + self.per_page - 1) // self.per_page

    def create_embed(self) -> discord.Embed:
        start = self.current_page * self.per_page
        end = start + self.per_page
        slice_items = self.ach_items[start:end]

        lines = []
        for aid, info in slice_items:
            done = aid in self.unlocked_ids
            icon = "✅" if done else "🔒"
            lines.append(f"{icon} **{info['name']}** (`+{info['reward']}🪙`)\n┗ *{info['desc']}*")

        embed = discord.Embed(
            title=f"🏆 Danh Sách Thành Tựu ({len(self.unlocked_ids)}/{len(self.ach_items)})",
            color=discord.Color.gold()
        )
        add_safe_fields(embed, f"Trang {self.current_page + 1}/{self.total_pages}", lines)
        return embed

    @discord.ui.button(label="◀ Trang trước", style=discord.ButtonStyle.secondary)
    async def prev_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bạn không thể bấm nút của người khác!", ephemeral=True)
        self.current_page = (self.current_page - 1) % self.total_pages
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    @discord.ui.button(label="Trang sau ▶", style=discord.ButtonStyle.secondary)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bạn không thể bấm nút của người khác!", ephemeral=True)
        self.current_page = (self.current_page + 1) % self.total_pages
        await interaction.response.edit_message(embed=self.create_embed(), view=self)


# ==========================================
# COG CHÍNH: MUSEUM MINI-GAME + EVENT KHẢO CỔ
# ==========================================
class MuseumCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.data_file = "museum_data.json"
        self.data = self.load_data()

        # Trạng thái Event Khảo Cổ toàn server
        self.event_active = False
        self.event_end_time = 0.0
        self.event_name = "Cơn Bão Di Tích Cổ Đại"
        self.event_channel_id = int(os.getenv("EVENT_CHANNEL_ID", "0"))

        # Biến môi trường đồng bộ GitHub
        self.github_token = os.getenv("GITHUB_TOKEN")
        self.github_repo = os.getenv("GITHUB_REPO")
        self.github_path = os.getenv("GITHUB_DATA_PATH", "museum_data.json")

        self.random_event_loop.start()

    def cog_unload(self):
        self.random_event_loop.cancel()

    def load_data(self) -> dict:
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def save_data(self):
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
        uid = str(user_id)
        if uid not in self.data:
            self.data[uid] = {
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
        # Đảm bảo tương thích dữ liệu cũ
        u = self.data[uid]
        u.setdefault("stones", {"rough_stone": 0, "astral_geode": 0, "sovereign_core": 0})
        u.setdefault("stats", {"digs": 0, "stones_opened": 0, "crates_opened": 0, "event_digs": 0})
        return u

    def is_event_running(self) -> bool:
        if self.event_active and time.time() >= self.event_end_time:
            self.event_active = False
        return self.event_active

    # ==========================================
    # VÒNG LẶP TỰ ĐỘNG MỞ EVENT RANDOM CỦA SERVER
    # ==========================================
    @tasks.loop(minutes=45)
    async def random_event_loop(self):
        if self.is_event_running():
            return
        # 35% cơ hội mỗi 45 phút server tự kích hoạt Event Khảo Cổ trong 20 phút
        if random.random() < 0.35:
            duration_mins = 20
            self.event_active = True
            self.event_end_time = time.time() + duration_mins * 60
            self.event_name = random.choice([
                "Cơn Bão Di Tích Cổ Đại",
                "Mạch Khoáng Tinh Tú Thức Tỉnh",
                "Khai Quật Mộ Cổ Chí Tôn"
            ])

            channel = self.bot.get_channel(self.event_channel_id) if self.event_channel_id else None
            if not channel:
                for guild in self.bot.guilds:
                    if guild.system_channel and guild.system_channel.permissions_for(guild.me).send_messages:
                        channel = guild.system_channel
                        break
            if channel:
                embed = discord.Embed(
                    title=f"🌋 SỰ KIỆN KHẢO CỔ NGẪU NHIÊN: {self.event_name}!",
                    description=(
                        f"Mạch địa chất vừa rung chuyển trong **{duration_mins} phút**!\n"
                        "• **x2 Vàng** & **+50% Mảnh cổ vật** khi dùng `/museum dig`\n"
                        "• **100% rơi thêm Đá Khảo Cổ** (Rough Stone / Astral Geode / Sovereign Core)\n"
                        "• Dùng `/museum open_stone` để đập đá gacha cổ vật hiếm!"
                    ),
                    color=discord.Color.orange()
                )
                await channel.send(embed=embed)

    @random_event_loop.before_loop
    async def before_random_event(self):
        await self.bot.wait_until_ready()

    # ==========================================
    # TÍNH ĐIỂM, THÀNH TỰU & GACHA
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
            notes.append(f"🏆 Thành tựu: **{ACHIEVEMENTS[ach_id]['name']}** (+{reward}🪙)")

    def check_unlocks(self, user_data: dict) -> list[str]:
        notes = []
        art_count = len(user_data["artifacts"])
        stats = user_data["stats"]
        _, active_syn = self.calculate_museum_score(user_data)

        # Danh hiệu
        for tid, tinfo in TITLES.items():
            if art_count >= tinfo["req_artifacts"] and tid not in user_data["unlocked_titles"]:
                user_data["unlocked_titles"].append(tid)
                if not user_data["equipped_title"]:
                    user_data["equipped_title"] = tid
                notes.append(f"🏅 Mở khóa danh hiệu: **{tinfo['name']}**")

        # Kiểm tra 12 thành tựu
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
    # SLASH COMMANDS: /MUSEUM ...
    # ==========================================
    museum_group = app_commands.Group(name="museum", description="Hệ thống mini-game Bảo Tàng & Khảo Cổ Gacha")

    @museum_group.command(name="dig", description="Khai quật di tích tìm mảnh cổ vật, vàng và túi đá khảo cổ")
    async def dig(self, interaction: discord.Interaction):
        user = self.get_user(interaction.user.id)
        now = time.time()
        event_on = self.is_event_running()
        cooldown = 15 if event_on else 30  # Giảm một nửa hồi chiêu khi có Event!

        if now - user["last_dig"] < cooldown:
            rem = int(cooldown - (now - user["last_dig"]))
            return await interaction.response.send_message(
                f"⏳ Đội khảo cổ đang nghỉ ngơi! Thử lại sau **{rem} giây**.",
                ephemeral=True
            )

        user["last_dig"] = now
        user["stats"]["digs"] = user["stats"].get("digs", 0) + 1
        if event_on:
            user["stats"]["event_digs"] = user["stats"].get("event_digs", 0) + 1

        luck_bonus = TITLES[user["equipped_title"]]["luck_bonus"] if user["equipped_title"] in TITLES else 0.0
        gold_bonus = TITLES[user["equipped_title"]]["gold_bonus"] if user["equipped_title"] in TITLES else 1.0
        if event_on:
            luck_bonus += 0.08
            gold_bonus *= 2.0

        art_id = self.roll_artifact(luck_bonus)
        item = ARTIFACTS[art_id]
        cfg = RARITY_CONFIG[item["rarity"]]

        shards_found = random.randint(2, 3) if event_on else random.randint(1, 2)
        gold_found = int(random.randint(40, 100) * gold_bonus)

        user["gold"] += gold_found
        user["shards"][art_id] = user["shards"].get(art_id, 0) + shards_found

        # Rơi Đá Khảo Cổ (100% khi có Event, 35% ngày thường)
        stone_drop_text = ""
        if event_on or random.random() < 0.35:
            stone_key = random.choices(
                ["rough_stone", "astral_geode", "sovereign_core"],
                weights=[60, 30, 10] if event_on else [75, 22, 3],
                k=1
            )[0]
            user["stones"][stone_key] = user["stones"].get(stone_key, 0) + 1
            st = GEODE_STONES[stone_key]
            stone_drop_text = f"\n🎁 **Rơi Túi Đá:** 1x {st['emoji']} **{st['name']}** (dùng `/museum open_stone` để đập!)"

        notes = self.check_unlocks(user)
        self.save_data()

        title_prefix = "🌋 [EVENT X2] " if event_on else "⛏️ "
        embed = discord.Embed(
            title=f"{title_prefix}Kết Quả Khai Quật Di Tích",
            description=(
                f"Tìm thấy **{shards_found}x Mảnh [{item['name']}]** ({cfg['emoji']} {item['rarity']})\n"
                f"Nhận được **🪙 {gold_found} Vàng**"
                f"{stone_drop_text}"
                + ("\n\n" + "\n".join(notes) if notes else "")
            ),
            color=cfg["color"]
        )
        embed.add_field(
            name="Tiến độ mảnh ghép",
            value=f"`{user['shards'][art_id]} / {item['shards_needed']}` mảnh",
            inline=True
        )
        if item.get("image"):
            embed.set_thumbnail(url=item["image"])
        await interaction.response.send_message(embed=embed)

    @museum_group.command(name="open_stone", description="Đập mở các viên Đá Khảo Cổ thu thập được để gacha cổ vật")
    @app_commands.describe(stone_type="Loại đá muốn mở")
    @app_commands.choices(stone_type=[
        app_commands.Choice(name="🪨 Đá Thô Sơ Khai (Rough Stone)", value="rough_stone"),
        app_commands.Choice(name="💎 Tinh Thạch Tinh Tú (Astral Geode)", value="astral_geode"),
        app_commands.Choice(name="🔮 Hạch Tâm Chí Tôn (Sovereign Core)", value="sovereign_core"),
    ])
    async def open_stone(self, interaction: discord.Interaction, stone_type: app_commands.Choice[str]):
        user = self.get_user(interaction.user.id)
        skey = stone_type.value
        count = user["stones"].get(skey, 0)

        if count <= 0:
            return await interaction.response.send_message(
                f"❌ Bạn không còn viên **{stone_type.name}** nào trong túi!",
                ephemeral=True
            )

        user["stones"][skey] -= 1
        user["stats"]["stones_opened"] = user["stats"].get("stones_opened", 0) + 1

        st = GEODE_STONES[skey]
        luck_bonus = TITLES[user["equipped_title"]]["luck_bonus"] if user["equipped_title"] in TITLES else 0.0
        art_id = self.roll_artifact(luck_bonus + st["rarity_boost"])
        item = ARTIFACTS[art_id]
        cfg = RARITY_CONFIG[item["rarity"]]

        gold_gain = random.randint(*st["gold_range"])
        user["gold"] += gold_gain

        # Hạch Tâm Chí Tôn có 50% ra thẳng cổ vật hoàn chỉnh, Tinh Thạch 25%, Đá Thô 10%
        direct_chance = {"rough_stone": 0.10, "astral_geode": 0.25, "sovereign_core": 0.50}[skey]
        if random.random() < direct_chance:
            if art_id not in user["artifacts"]:
                user["artifacts"].append(art_id)
                drop_msg = f"✨ **BÙNG NỔ!** Nở ra cổ vật hoàn chỉnh: **{item['name']}**!"
            else:
                refund = item["base_value"]
                user["gold"] += refund
                drop_msg = f"✨ Nở ra cổ vật trùng **{item['name']}** -> Quy đổi **🪙 {refund} Vàng**!"
        else:
            s_gain = st["shard_count"]
            user["shards"][art_id] = user["shards"].get(art_id, 0) + s_gain
            drop_msg = f"🧩 Nhận được **{s_gain}x Mảnh [{item['name']}]**!"

        notes = self.check_unlocks(user)
        self.save_data()

        embed = discord.Embed(
            title=f"{st['emoji']} Giám Định {st['name']}",
            description=(
                f"{drop_msg}\n"
                f"Kèm theo **🪙 {gold_gain} Vàng** từ tinh thể đá!"
                + ("\n\n" + "\n".join(notes) if notes else "")
            ),
            color=cfg["color"]
        )
        if item.get("image"):
            embed.set_thumbnail(url=item["image"])
        await interaction.response.send_message(embed=embed)

    @museum_group.command(name="event", description="Xem trạng thái Event Khảo Cổ hoặc kích hoạt Event (Admin)")
    @app_commands.describe(
        action="Chọn xem trạng thái hoặc bật/tắt sự kiện (chỉ Admin)",
        minutes="Thời lượng sự kiện tính bằng phút (mặc định 20 phút)"
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="Xem trạng thái Event hiện tại", value="status"),
        app_commands.Choice(name="[Admin] Kích hoạt Event Khảo Cổ ngay", value="start"),
        app_commands.Choice(name="[Admin] Kết thúc Event ngay", value="stop"),
    ])
    async def event_cmd(self, interaction: discord.Interaction, action: app_commands.Choice[str], minutes: int = 20):
        act = action.value
        if act == "status":
            if self.is_event_running():
                rem_mins = max(1, int((self.event_end_time - time.time()) // 60))
                return await interaction.response.send_message(
                    f"🌋 **EVENT ĐANG DIỄN RA:** `{self.event_name}`\n"
                    f"⏳ Thời gian còn lại: **~{rem_mins} phút**\n"
                    f"🔥 Hiệu ứng: **x2 Vàng**, giảm 50% cooldown `/museum dig`, **100% rơi Đá Khảo Cổ**!"
                )
            return await interaction.response.send_message(
                "💤 Hiện chưa có Event Khảo Cổ nào diễn ra. Server sẽ tự động mở ngẫu nhiên theo chu kỳ hoặc Admin có thể kích hoạt bằng `/museum event start`."
            )

        # Kiểm tra quyền Admin
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("❌ Chỉ Quản trị viên (Admin) mới có quyền bật/tắt Event!", ephemeral=True)

        if act == "start":
            minutes = max(1, min(180, minutes))
            self.event_active = True
            self.event_end_time = time.time() + minutes * 60
            self.event_name = "Đại Hội Khảo Cổ Hoàng Gia (Admin Event)"
            embed = discord.Embed(
                title=f"🌋 ADMIN ĐÃ MỞ SỰ KIỆN: {self.event_name}!",
                description=(
                    f"Thời gian diễn ra: **{minutes} phút**!\n"
                    "• **x2 Vàng** & **100% rơi Đá Khảo Cổ** khi `/museum dig`\n"
                    "• Dùng `/museum open_stone` để đập đá gacha cổ vật hiếm!"
                ),
                color=discord.Color.orange()
            )
            await interaction.response.send_message(embed=embed)
        elif act == "stop":
            self.event_active = False
            await interaction.response.send_message("🛑 Đã kết thúc Event Khảo Cổ hiện tại.")

    @museum_group.command(name="restore", description="Phục chế cổ vật khi đã thu thập đủ mảnh")
    @app_commands.describe(artifact_id="Mã cổ vật muốn phục chế (xem trong /museum index)")
    async def restore(self, interaction: discord.Interaction, artifact_id: str):
        user = self.get_user(interaction.user.id)
        artifact_id = artifact_id.strip().lower()

        if artifact_id not in ARTIFACTS:
            return await interaction.response.send_message("❌ Không tìm thấy mã cổ vật này!", ephemeral=True)

        item = ARTIFACTS[artifact_id]
        have = user["shards"].get(artifact_id, 0)
        need = item["shards_needed"]

        if have < need:
            return await interaction.response.send_message(
                f"❌ Bạn mới có **{have}/{need}** mảnh của **{item['name']}**!",
                ephemeral=True
            )

        user["shards"][artifact_id] -= need
        if artifact_id not in user["artifacts"]:
            user["artifacts"].append(artifact_id)
            status_msg = f"✨ Phục chế thành công **{item['name']}** và đưa vào trưng bày!"
        else:
            bonus_gold = item["base_value"]
            user["gold"] += bonus_gold
            status_msg = f"♻️ Cổ vật đã có sẵn -> Quy đổi bản sao thành **🪙 {bonus_gold} Vàng**."

        notes = self.check_unlocks(user)
        self.save_data()

        cfg = RARITY_CONFIG[item["rarity"]]
        embed = discord.Embed(
            title="🏺 Phục Chế Cổ Vật Hoàn Tất",
            description=status_msg + ("\n\n" + "\n".join(notes) if notes else ""),
            color=cfg["color"]
        )
        if item.get("image"):
            embed.set_thumbnail(url=item["image"])
        await interaction.response.send_message(embed=embed)

    @museum_group.command(name="crate", description="Mở Hòm Tiếp Tế Gacha (Giá: 300 Vàng)")
    async def crate(self, interaction: discord.Interaction):
        user = self.get_user(interaction.user.id)
        cost = 300

        if user["gold"] < cost:
            return await interaction.response.send_message(
                f"❌ Bạn cần **🪙 {cost} Vàng** để mở hòm (Hiện có: **{user['gold']}**).",
                ephemeral=True
            )

        user["gold"] -= cost
        user["stats"]["crates_opened"] = user["stats"].get("crates_opened", 0) + 1
        luck_bonus = TITLES[user["equipped_title"]]["luck_bonus"] if user["equipped_title"] in TITLES else 0.0
        art_id = self.roll_artifact(luck_bonus + 0.05)
        item = ARTIFACTS[art_id]
        cfg = RARITY_CONFIG[item["rarity"]]

        if random.random() < 0.35:
            if art_id not in user["artifacts"]:
                user["artifacts"].append(art_id)
                reward_text = f"🎉 **TRÚNG LỚN!** Nhận cổ vật hoàn chỉnh: **{item['name']}**!"
            else:
                refund = item["base_value"]
                user["gold"] += refund
                reward_text = f"🎉 Trúng cổ vật trùng **{item['name']}** -> Quy đổi **🪙 {refund} Vàng**!"
        else:
            user["shards"][art_id] = user["shards"].get(art_id, 0) + 3
            reward_text = f"📦 Nhận được **3x Mảnh [{item['name']}]**!"

        notes = self.check_unlocks(user)
        self.save_data()

        embed = discord.Embed(
            title=f"{cfg['emoji']} Hòm Tiếp Tế Astral",
            description=reward_text + ("\n\n" + "\n".join(notes) if notes else ""),
            color=cfg["color"]
        )
        if item.get("image"):
            embed.set_thumbnail(url=item["image"])
        await interaction.response.send_message(embed=embed)

    @museum_group.command(name="view", description="Xem bảo tàng, túi đá khảo cổ, Synergy và danh hiệu")
    async def view(self, interaction: discord.Interaction):
        user = self.get_user(interaction.user.id)
        score, active_synergies = self.calculate_museum_score(user)

        title_display = "Chưa trang bị"
        if user["equipped_title"] in TITLES:
            t = TITLES[user["equipped_title"]]
            title_display = f"**{t['name']}** ({t['desc']})"

        stones = user["stones"]
        stone_summary = (
            f"🪨 Đá Thô: **{stones.get('rough_stone', 0)}** | "
            f"💎 Tinh Thạch: **{stones.get('astral_geode', 0)}** | "
            f"🔮 Hạch Tâm: **{stones.get('sovereign_core', 0)}**"
        )

        embed = discord.Embed(
            title=f"🏛️ Bảo Tàng Của {interaction.user.display_name}",
            color=discord.Color.teal()
        )
        embed.add_field(name="🪙 Ngân quỹ", value=f"**{user['gold']}** Vàng", inline=True)
        embed.add_field(name="⭐ Điểm Bảo Tàng", value=f"**{score}** điểm", inline=True)
        embed.add_field(name="📦 Bộ sưu tập", value=f"**{len(user['artifacts'])}/{len(ARTIFACTS)}**", inline=True)
        embed.add_field(name="🎖️ Danh hiệu", value=title_display, inline=False)
        embed.add_field(name="🎒 Túi Đá Khảo Cổ (`/museum open_stone`)", value=stone_summary, inline=False)

        art_lines = [
            f"{RARITY_CONFIG[ARTIFACTS[a]['rarity']]['emoji']} **{ARTIFACTS[a]['name']}**"
            for a in user["artifacts"] if a in ARTIFACTS
        ]
        add_safe_fields(embed, "🏺 Cổ vật trưng bày", art_lines)

        if active_synergies:
            syn_lines = [f"🔗 **{s}**: {SYNERGIES[s]['desc']}" for s in active_synergies]
            add_safe_fields(embed, "✨ Synergy Kích Hoạt", syn_lines)

        await interaction.response.send_message(embed=embed)

    @museum_group.command(name="ach", description="Xem danh sách 12 thành tựu và tiến độ mở khóa")
    async def achievements_cmd(self, interaction: discord.Interaction):
        user = self.get_user(interaction.user.id)
        self.check_unlocks(user)
        view = AchievementPaginator(interaction.user.id, user["achievements"])
        await interaction.response.send_message(embed=view.create_embed(), view=view)

    @museum_group.command(name="title", description="Đổi danh hiệu đã mở khóa để nhận buff")
    async def equip_title(self, interaction: discord.Interaction):
        user = self.get_user(interaction.user.id)
        if not user["unlocked_titles"]:
            return await interaction.response.send_message("❌ Bạn chưa mở khóa danh hiệu nào!", ephemeral=True)

        unlocked = user["unlocked_titles"]
        idx = (unlocked.index(user["equipped_title"]) + 1) % len(unlocked) if user["equipped_title"] in unlocked else 0
        new_tid = unlocked[idx]
        user["equipped_title"] = new_tid
        self.save_data()

        t = TITLES[new_tid]
        await interaction.response.send_message(f"🎖️ Đã trang bị danh hiệu **{t['name']}** (`{t['desc']}`)")

    @museum_group.command(name="index", description="Tra cứu danh mục cổ vật, đá khảo cổ và cách chơi")
    async def index(self, interaction: discord.Interaction):
        keys = list(ARTIFACTS.keys())
        view = IndexPaginator(interaction.user.id, keys)
        await interaction.response.send_message(embed=view.create_embed(), view=view)

    @museum_group.command(name="help", description="Hướng dẫn toàn bộ lệnh Bảo Tàng & Event Khảo Cổ")
    async def help_museum(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="📖 Hướng Dẫn Hệ Thống Bảo Tàng & Khảo Cổ Gacha",
            description="Thu thập mảnh cổ vật, đập đá khảo cổ và kích hoạt Synergy để leo top server!",
            color=discord.Color.blurple()
        )
        commands_list = [
            "`/museum dig` — Khai quật di tích nhận Vàng, mảnh cổ vật & Đá Khảo Cổ.",
            "`/museum open_stone` — Đập mở Đá Thô / Tinh Thạch / Hạch Tâm để gacha cổ vật.",
            "`/museum event` — Kiểm tra sự kiện Khảo Cổ ngẫu nhiên (hoặc Admin bật/tắt).",
            "`/museum restore` — Ghép đủ mảnh để phục chế cổ vật hoàn chỉnh.",
            "`/museum crate` — Mở Hòm Tiếp Tế Astral (300 Vàng).",
            "`/museum view` — Xem bảo tàng, túi đá, danh hiệu và Synergy.",
            "`/museum ach` — Xem 12 thành tựu và nhận thưởng Vàng.",
            "`/museum index` — Lật trang tra cứu chi tiết từng cổ vật.",
            "`/museum title` — Đổi danh hiệu đang trang bị để nhận buff.",
            "`/museum leaderboard` — Xem bảng xếp hạng điểm bảo tàng."
        ]
        add_safe_fields(embed, "Danh sách lệnh", commands_list)
        await interaction.response.send_message(embed=embed)

    @museum_group.command(name="leaderboard", description="Bảng xếp hạng giá trị bảo tàng toàn server")
    async def leaderboard(self, interaction: discord.Interaction):
        if not self.data:
            return await interaction.response.send_message("Chưa có dữ liệu người chơi nào!", ephemeral=True)

        rankings = []
        for uid, udata in self.data.items():
            score, _ = self.calculate_museum_score(udata)
            rankings.append((int(uid), score, len(udata.get("artifacts", []))))

        rankings.sort(key=lambda x: x[1], reverse=True)
        lines = [
            f"{'🥇' if i == 1 else '🥈' if i == 2 else '🥉' if i == 3 else f'**#{i}**'} <@{uid}> — **{score}** điểm ({cnt} cổ vật)"
            for i, (uid, score, cnt) in enumerate(rankings[:10], start=1)
        ]

        embed = discord.Embed(title="🏆 Bảng Xếp Hạng Bảo Tàng Astral", color=discord.Color.gold())
        add_safe_fields(embed, "Top 10 Nhà Sưu Tầm", lines)
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(MuseumCog(bot))
