import discord
from discord.ext import commands
from discord import app_commands
import os
import json
import asyncio
import aiohttp
from aiohttp import web

# ==========================================
# CẤU HÌNH MÔI TRƯỜNG & GITHUB REPO
# ==========================================
TOKEN = os.getenv("DISCORD_TOKEN")
PORT = int(os.getenv("PORT", "8080"))

# Link raw GitHub chứa file JSON dữ liệu nhân vật & hình ảnh
# Ví dụ: https://raw.githubusercontent.com/<user>/<repo>/main
GITHUB_RAW_BASE = os.getenv(
    "GITHUB_RAW_BASE",
    "https://raw.githubusercontent.com/your-username/astrix-data/main"
)

GAME_CONFIG = {
    "gi": {
        "name": "Genshin Impact",
        "emoji": "✨",
        "color": discord.Color.gold(),
        "data_file": "gi_builds.json"
    },
    "hsr": {
        "name": "Honkai: Star Rail",
        "emoji": "🚂",
        "color": discord.Color.purple(),
        "data_file": "hsr_builds.json"
    },
    "wuwa": {
        "name": "Wuthering Waves",
        "emoji": "🌊",
        "color": discord.Color.teal(),
        "data_file": "wuwa_builds.json"
    },
    "zzz": {
        "name": "Zenless Zone Zero",
        "emoji": "📺",
        "color": discord.Color.orange(),
        "data_file": "zzz_builds.json"
    },
    "ae": {
        "name": "Arknights: Endfield",
        "emoji": "⚙️",
        "color": discord.Color.dark_grey(),
        "data_file": "ae_builds.json"
    }
}


# ==========================================
# HÀM TIỆN ÍCH CHIA FIELD AN TOÀN (CHỐNG LỖI 1024 KÝ TỰ)
# ==========================================
def add_safe_fields(embed: discord.Embed, name: str, lines: list[str], inline: bool = False):
    if not lines:
        embed.add_field(name=name, value="*Chưa có dữ liệu*", inline=inline)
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
    for i, chunk in enumerate(chunks):
        embed.add_field(name=name if i == 0 else f"{name} ({i + 1})", value=chunk, inline=inline)


# ==========================================
# VIEW PHÂN TRANG DANH SÁCH NHÂN VẬT
# ==========================================
class RosterPaginator(discord.ui.View):
    def __init__(self, user_id: int, game_key: str, names: list[str]):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.game_cfg = GAME_CONFIG[game_key]
        self.names = sorted(names)
        self.per_page = 24
        self.page = 0
        self.total_pages = max(1, (len(self.names) + self.per_page - 1) // self.per_page)

    def build_embed(self) -> discord.Embed:
        start = self.page * self.per_page
        slice_names = self.names[start:start + self.per_page]
        embed = discord.Embed(
            title=f"{self.game_cfg['emoji']} Danh Sách Nhân Vật — {self.game_cfg['name']}",
            description=f"Tổng cộng **{len(self.names)}** nhân vật. Gõ tên nhân vật sau lệnh để xem build chi tiết!",
            color=self.game_cfg["color"]
        )
        formatted = [f"• `{n}`" for n in slice_names]
        add_safe_fields(embed, f"Trang {self.page + 1}/{self.total_pages}", formatted)
        return embed

    @discord.ui.button(label="◀ Trước", style=discord.ButtonStyle.secondary)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bạn không thể bấm nút của người khác!", ephemeral=True)
        self.page = (self.page - 1) % self.total_pages
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Sau ▶", style=discord.ButtonStyle.secondary)
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bạn không thể bấm nút của người khác!", ephemeral=True)
        self.page = (self.page + 1) % self.total_pages
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


# ==========================================
# KHỞI TẠO BOT ASTRIX (PREFIX "a " + SLASH COMMANDS)
# ==========================================
class AstrixBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        # Hỗ trợ prefix "a " và "A " (ví dụ: a hsr sunday, a gi furina)
        super().__init__(
            command_prefix=commands.when_mentioned_or("a ", "A "),
            intents=intents,
            help_command=None
        )
        self.build_cache: dict[str, list[dict]] = {}

    async def load_game_data(self, game_key: str) -> list[dict]:
        """Tải dữ liệu build từ file local nếu có, nếu không sẽ fetch từ GitHub raw."""
        if game_key in self.build_cache and self.build_cache[game_key]:
            return self.build_cache[game_key]

        cfg = GAME_CONFIG[game_key]
        filename = cfg["data_file"]

        # 1. Ưu tiên đọc file JSON trong thư mục local/repo
        for path in (filename, os.path.join("data", filename)):
            if os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        raw = json.load(f)
                        items = raw if isinstance(raw, list) else list(raw.values())
                        self.build_cache[game_key] = items
                        return items
                except Exception as e:
                    print(f"[Local JSON Error] {path}: {e}")

        # 2. Fetch trực tiếp từ GitHub Raw
        url = f"{GITHUB_RAW_BASE.rstrip('/')}/{filename}"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=10) as resp:
                    if resp.status == 200:
                        text = await resp.text()
                        raw = json.loads(text)
                        items = raw if isinstance(raw, list) else list(raw.values())
                        self.build_cache[game_key] = items
                        return items
        except Exception as e:
            print(f"[GitHub Fetch Error] {url}: {e}")

        return []

    async def setup_hook(self):
        # Load Museum Cog
        if os.path.exists("museum_cog.py"):
            await self.load_extension("museum_cog")
            print("✅ Đã load museum_cog.py")

        # Tải trước cache dữ liệu 5 game
        for gkey in GAME_CONFIG:
            data = await self.load_game_data(gkey)
            print(f"📦 [{gkey.upper()}] Đã tải {len(data)} nhân vật")

        # Đồng bộ Slash Commands
        await self.tree.sync()
        print("✅ Đã đồng bộ Slash Commands!")

    async def on_ready(self):
        print(f"🚀 Bot {self.user} đã sẵn sàng hoạt động!")
        await self.change_presence(
            activity=discord.Game(name="a help | /hsr /gi /wuwa /zzz /ae | /museum")
        )


bot = AstrixBot()


# ==========================================
# HÀM RENDER EMBED BUILD NHÂN VẬT CHUẨN JSON
# ==========================================
def format_character_embed(game_key: str, char: dict) -> discord.Embed:
    cfg = GAME_CONFIG[game_key]
    name = char.get("name", "Unknown")
    title_txt = char.get("title", "")
    element = char.get("element", "")
    path_or_weapon = char.get("path") or char.get("weaponType") or char.get("class") or ""
    rarity = char.get("rarity", 5)
    stars = "⭐" * int(rarity) if isinstance(rarity, (int, float)) else str(rarity)

    header_parts = [p for p in [stars, element, path_or_weapon] if p]
    desc = f"**{' • '.join(header_parts)}**"
    if title_txt:
        desc += f"\n*{title_txt}*"
    if char.get("goal"):
        desc += f"\n🎯 **Mốc khuyến nghị:** `{', '.join(char['goal'])}`"

    embed = discord.Embed(
        title=f"{cfg['emoji']} {name} — {cfg['name']}",
        description=desc,
        color=cfg["color"]
    )

    # Ảnh đại diện / ảnh build preview từ GitHub
    img_url = char.get("image") or char.get("preview")
    if img_url and str(img_url).startswith("http"):
        embed.set_image(url=img_url)
    elif char.get("icon") and str(char["icon"]).startswith("http"):
        embed.set_thumbnail(url=char["icon"])

    # 1. Vũ khí / Light Cone / W-Engine
    weapons = char.get("weapons", [])
    if weapons:
        w_lines = [f"**{i}.** {w}" for i, w in enumerate(weapons, start=1)]
        add_safe_fields(embed, "⚔️ Vũ Khí / Light Cone", w_lines, inline=True)

    # 2. Bộ Di Vật / Echo / Drive Disc
    sets = char.get("sets", [])
    if sets:
        s_lines = []
        for s in sets:
            if isinstance(s, dict):
                s_lines.append(f"• **{s.get('pieces', 4)}pc** {s.get('name', '')}")
            else:
                s_lines.append(f"• {s}")
        add_safe_fields(embed, "🛡️ Bộ Trang Bị / Di Vật", s_lines, inline=True)

    # 3. Dòng chính (Main Stats)
    main_stats = char.get("mainStats", {})
    if isinstance(main_stats, dict) and main_stats:
        ms_lines = [f"• **{slot}:** {val}" for slot, val in main_stats.items()]
        add_safe_fields(embed, "📌 Dòng Chính (Main Stats)", ms_lines, inline=False)

    # 4. Chỉ số mục tiêu (Endgame Stats)
    stats = char.get("stats", {})
    if isinstance(stats, dict) and stats:
        st_lines = [f"• **{k}:** `{v}`" for k, v in stats.items()]
        add_safe_fields(embed, "📊 Chỉ Số Khuyến Nghị", st_lines, inline=False)

    # 5. Đội hình tiêu biểu (Teams)
    teams = char.get("teams", [])
    if teams:
        t_lines = []
        for t in teams[:3]:
            t_name = t.get("name", "Team")
            members = " / ".join(m.get("name", "") for m in t.get("members", []))
            note = t.get("buildForTeam", "")
            entry = f"**{t_name}:** `{members}`"
            if note:
                entry += f"\n┗ *{note}*"
            t_lines.append(entry)
        add_safe_fields(embed, "👥 Đội Hình & Cách Vận Hành", t_lines, inline=False)

    embed.set_footer(text=f"Astrix Build Database • Gõ 'a {game_key} list' để xem toàn bộ nhân vật")
    return embed


async def handle_build_lookup(ctx_or_inter, game_key: str, query: str):
    is_inter = isinstance(ctx_or_inter, discord.Interaction)
    user = ctx_or_inter.user if is_inter else ctx_or_inter.author

    async def reply(content=None, embed=None, view=None, ephemeral=False):
        if is_inter:
            if ctx_or_inter.response.is_done():
                await ctx_or_inter.followup.send(content=content, embed=embed, view=view, ephemeral=ephemeral)
            else:
                await ctx_or_inter.response.send_message(content=content, embed=embed, view=view, ephemeral=ephemeral)
        else:
            await ctx_or_inter.send(content=content, embed=embed, view=view)

    roster = await bot.load_game_data(game_key)
    if not roster:
        return await reply(
            f"❌ Chưa tải được dữ liệu cho **{GAME_CONFIG[game_key]['name']}**. Hãy kiểm tra file `{GAME_CONFIG[game_key]['data_file']}` hoặc biến `GITHUB_RAW_BASE`!",
            ephemeral=True
        )

    q = (query or "").strip().lower()
    if not q or q in ("list", "all", "danhsach"):
        names = [c.get("name", "Unknown") for c in roster if c.get("name")]
        view = RosterPaginator(user.id, game_key, names)
        return await reply(embed=view.build_embed(), view=view)

    # Tìm khớp chính xác trước, sau đó tìm gần đúng (substring)
    exact = next((c for c in roster if c.get("name", "").lower() == q), None)
    if not exact:
        matches = [c for c in roster if q in c.get("name", "").lower()]
        exact = matches[0] if matches else None

    if not exact:
        return await reply(
            f"🔍 Không tìm thấy nhân vật **`{query}`** trong **{GAME_CONFIG[game_key]['name']}**.\n"
            f"Dùng `/{game_key} list` hoặc `a {game_key} list` để xem danh sách nhân vật hiện có!",
            ephemeral=True
        )

    embed = format_character_embed(game_key, exact)
    await reply(embed=embed)


# ==========================================
# SLASH + PREFIX COMMANDS CHO 5 GAME
# ==========================================
@bot.hybrid_command(name="gi", description="Tra cứu build nhân vật Genshin Impact (vd: /gi Furina hoặc /gi list)")
@app_commands.describe(name="Tên nhân vật Genshin Impact hoặc gõ 'list' để xem danh sách")
async def cmd_gi(ctx: commands.Context, *, name: str = "list"):
    await handle_build_lookup(ctx.interaction or ctx, "gi", name)


@bot.hybrid_command(name="hsr", description="Tra cứu build nhân vật Honkai: Star Rail (vd: /hsr Sunday hoặc /hsr list)")
@app_commands.describe(name="Tên nhân vật Honkai: Star Rail hoặc gõ 'list' để xem danh sách")
async def cmd_hsr(ctx: commands.Context, *, name: str = "list"):
    await handle_build_lookup(ctx.interaction or ctx, "hsr", name)


@bot.hybrid_command(name="wuwa", description="Tra cứu build nhân vật Wuthering Waves (vd: /wuwa Camellya hoặc /wuwa list)")
@app_commands.describe(name="Tên nhân vật Wuthering Waves hoặc gõ 'list' để xem danh sách")
async def cmd_wuwa(ctx: commands.Context, *, name: str = "list"):
    await handle_build_lookup(ctx.interaction or ctx, "wuwa", name)


@bot.hybrid_command(name="zzz", description="Tra cứu build nhân vật Zenless Zone Zero (vd: /zzz Miyabi hoặc /zzz list)")
@app_commands.describe(name="Tên nhân vật Zenless Zone Zero hoặc gõ 'list' để xem danh sách")
async def cmd_zzz(ctx: commands.Context, *, name: str = "list"):
    await handle_build_lookup(ctx.interaction or ctx, "zzz", name)


@bot.hybrid_command(name="ae", description="Tra cứu build nhân vật Arknights: Endfield (vd: /ae Perlica hoặc /ae list)")
@app_commands.describe(name="Tên nhân vật Arknights: Endfield hoặc gõ 'list' để xem danh sách")
async def cmd_ae(ctx: commands.Context, *, name: str = "list"):
    await handle_build_lookup(ctx.interaction or ctx, "ae", name)


@bot.hybrid_command(name="reload_builds", description="[Admin] Tải lại dữ liệu build mới nhất từ GitHub")
async def cmd_reload_builds(ctx: commands.Context):
    if not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ Chỉ Admin mới dùng được lệnh này!")
    bot.build_cache.clear()
    summary = []
    for gkey in GAME_CONFIG:
        items = await bot.load_game_data(gkey)
        summary.append(f"• **{gkey.upper()}**: `{len(items)}` nhân vật")
    await ctx.send("🔄 **Đã làm mới dữ liệu build từ GitHub:**\n" + "\n".join(summary))


@bot.hybrid_command(name="help", description="Xem toàn bộ hướng dẫn tra cứu Build 5 game & Mini-game Bảo Tàng")
async def cmd_help(ctx: commands.Context):
    embed = discord.Embed(
        title="✨ Hệ Thống Trợ Giúp Bot Astrix",
        description="Hỗ trợ cả **Slash Command** (`/`) và **Prefix** (`a `).",
        color=discord.Color.blue()
    )
    build_help = [
        "• `/gi <tên>` hoặc `a gi <tên>` — Genshin Impact",
        "• `/hsr <tên>` hoặc `a hsr <tên>` — Honkai: Star Rail",
        "• `/wuwa <tên>` hoặc `a wuwa <tên>` — Wuthering Waves",
        "• `/zzz <tên>` hoặc `a zzz <tên>` — Zenless Zone Zero",
        "• `/ae <tên>` hoặc `a ae <tên>` — Arknights: Endfield",
        "• Gõ kèm `list` (vd: `/hsr list`) để mở bảng danh sách phân trang."
    ]
    museum_help = [
        "• `/museum dig` — Khai quật mảnh cổ vật, Vàng & Đá Khảo Cổ",
        "• `/museum open_stone` — Đập Đá Thô / Tinh Thạch / Hạch Tâm gacha cổ vật",
        "• `/museum event` — Xem sự kiện Khảo Cổ ngẫu nhiên (hoặc Admin bật/tắt)",
        "• `/museum restore` — Ghép đủ mảnh phục chế cổ vật",
        "• `/museum view` / `/museum ach` / `/museum index` / `/museum help`"
    ]
    add_safe_fields(embed, "⚔️ Tra Cứu Build Nhân Vật", build_help)
    add_safe_fields(embed, "🏛️ Mini-Game Bảo Tàng & Khảo Cổ Gacha", museum_help)
    await ctx.send(embed=embed)


# ==========================================
# WEB SERVER KEEP-ALIVE CHO RENDER + UPTIMEROBOT
# ==========================================
async def health_check(request):
    return web.Response(text="Astrix Bot is online!", status=200)


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    print(f"🌐 Web server ping đang chạy tại cổng {PORT}")


async def main():
    if not TOKEN:
        raise ValueError("❌ Thiếu biến môi trường DISCORD_TOKEN!")
    await start_web_server()
    async with bot:
        await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
