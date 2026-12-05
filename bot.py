import discord
from discord.ext import commands
from discord import app_commands
import os
import re
import json
import asyncio
import aiohttp
from aiohttp import web

# ==========================================
# ENVIRONMENT & GITHUB REPO CONFIG
# ==========================================
TOKEN = os.getenv("DISCORD_TOKEN")
PORT = int(os.getenv("PORT", "8080"))

GITHUB_RAW_BASE = os.getenv(
    "GITHUB_RAW_BASE",
    "https://raw.githubusercontent.com/your-username/astrix-data/main"
).rstrip("/")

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


def slugify_asset(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower()).strip("_")


def add_safe_fields(embed: discord.Embed, name: str, lines: list[str], inline: bool = False):
    """Splits long field lists into <=980-char chunks so Discord Embeds never throw 50035 errors."""
    if not lines:
        embed.add_field(name=name, value="*No data available*", inline=inline)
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
# PAGINATED CHARACTER ROSTER VIEW
# ==========================================
class RosterPaginator(discord.ui.View):
    def __init__(self, user_id: int, game_key: str, names: list[str]):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.game_key = game_key
        self.game_cfg = GAME_CONFIG[game_key]
        self.names = sorted(names)
        self.per_page = 24
        self.page = 0
        self.total_pages = max(1, (len(self.names) + self.per_page - 1) // self.per_page)

    def build_embed(self) -> discord.Embed:
        start = self.page * self.per_page
        slice_names = self.names[start:start + self.per_page]
        embed = discord.Embed(
            title=f"{self.game_cfg['emoji']} Character Roster — {self.game_cfg['name']}",
            description=(
                f"Total **{len(self.names)}** characters.\n"
                f"Use `a {self.game_key} <name>` or `/{self.game_key} <name>` to view full builds!"
            ),
            color=self.game_cfg["color"]
        )
        formatted = [f"• `{n}`" for n in slice_names]
        add_safe_fields(embed, f"Page {self.page + 1}/{self.total_pages}", formatted)
        return embed

    @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("You cannot control someone else's menu!", ephemeral=True)
        self.page = (self.page - 1) % self.total_pages
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("You cannot control someone else's menu!", ephemeral=True)
        self.page = (self.page + 1) % self.total_pages
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


# ==========================================
# ASTRIX BOT INITIALIZATION
# ==========================================
class AstrixBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(
            command_prefix=commands.when_mentioned_or("a ", "A "),
            intents=intents,
            help_command=None
        )
        self.build_cache: dict[str, list[dict]] = {}

    async def load_game_data(self, game_key: str) -> list[dict]:
        """Loads character builds from local JSON or fetches from GitHub repository."""
        if game_key in self.build_cache and self.build_cache[game_key]:
            return self.build_cache[game_key]

        cfg = GAME_CONFIG[game_key]
        filename = cfg["data_file"]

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

        url = f"{GITHUB_RAW_BASE}/{filename}"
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
        # 1. Load MuseumGame cog from museum_cog.py
        if os.path.exists("museum_cog.py"):
            await self.load_extension("museum_cog")
            print("✅ Loaded museum_cog.py (MuseumGame)")

        # 2. Preload all 5 game build JSON files
        for gkey in GAME_CONFIG:
            data = await self.load_game_data(gkey)
            print(f"📦 [{gkey.upper()}] Loaded {len(data)} characters")

        # 3. Populate MuseumGame catalog (Weapons, Relics, Characters)
        museum_cog = self.get_cog("MuseumGame")
        if museum_cog:
            await museum_cog.build_catalog_from_games()
            print(f"🏛️ Synced {len(museum_cog.catalog)} items into MuseumGame Index")

        # 4. Sync Slash Commands globally
        await self.tree.sync()
        print("✅ Synced Slash Commands globally!")

    async def on_ready(self):
        print(f"🚀 {self.user} is online!")
        await self.change_presence(
            activity=discord.Game(name="a help | /hsr /gi /wuwa /zzz /ae | a index")
        )


bot = AstrixBot()


# ==========================================
# CHARACTER BUILD EMBED RENDERER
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
        desc += f"\n🎯 **Recommended Goal:** `{', '.join(char['goal'])}`"

    embed = discord.Embed(
        title=f"{cfg['emoji']} {name} — {cfg['name']}",
        description=desc,
        color=cfg["color"]
    )

    # Resolve image from JSON or fallback to images/<game>/<slug>.png on GitHub
    c_slug = slugify_asset(name)
    img_url = char.get("image") or char.get("preview") or f"{GITHUB_RAW_BASE}/images/{game_key}/{c_slug}.png"
    if img_url and str(img_url).startswith("http"):
        embed.set_image(url=img_url)
    elif char.get("icon") and str(char["icon"]).startswith("http"):
        embed.set_thumbnail(url=char["icon"])

    # 1. Weapons / Light Cones / W-Engines
    weapons = char.get("weapons", [])
    if weapons:
        w_lines = [f"**{i}.** {w}" for i, w in enumerate(weapons, start=1)]
        add_safe_fields(embed, "⚔️ Weapons / Light Cones", w_lines, inline=True)

    # 2. Relics / Artifacts / Echoes / Sets
    sets = char.get("sets", [])
    if sets:
        s_lines = []
        for s in sets:
            if isinstance(s, dict):
                s_lines.append(f"• **{s.get('pieces', 4)}pc** {s.get('name', '')}")
            else:
                s_lines.append(f"• {s}")
        add_safe_fields(embed, "🛡️ Relics & Planar Sets", s_lines, inline=True)

    # 3. Main Stats
    main_stats = char.get("mainStats", {})
    if isinstance(main_stats, dict) and main_stats:
        ms_lines = [f"• **{slot}:** {val}" for slot, val in main_stats.items()]
        add_safe_fields(embed, "📌 Main Stats", ms_lines, inline=False)

    # 4. Endgame Target Stats
    stats = char.get("stats", {})
    if isinstance(stats, dict) and stats:
        st_lines = [f"• **{k}:** `{v}`" for k, v in stats.items()]
        add_safe_fields(embed, "📊 Endgame Target Stats", st_lines, inline=False)

    # 5. Team Compositions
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
        add_safe_fields(embed, "👥 Team Compositions", t_lines, inline=False)

    embed.set_footer(text=f"Astrix Build Database • Use 'a {game_key} list' to browse all characters")
    return embed


async def handle_build_lookup(ctx: commands.Context, game_key: str, query: str):
    roster = await bot.load_game_data(game_key)
    if not roster:
        return await ctx.send(
            f"❌ Could not load data for **{GAME_CONFIG[game_key]['name']}**. Check `{GAME_CONFIG[game_key]['data_file']}` or `GITHUB_RAW_BASE`!",
            ephemeral=True
        )

    q = (query or "").strip().lower()
    if not q or q in ("list", "all", "roster"):
        names = [c.get("name", "Unknown") for c in roster if c.get("name")]
        view = RosterPaginator(ctx.author.id, game_key, names)
        return await ctx.send(embed=view.build_embed(), view=view)

    exact = next((c for c in roster if c.get("name", "").lower() == q), None)
    if not exact:
        matches = [c for c in roster if q in c.get("name", "").lower()]
        exact = matches[0] if matches else None

    if not exact:
        return await ctx.send(
            f"🔍 Character **`{query}`** not found in **{GAME_CONFIG[game_key]['name']}**.\n"
            f"Use `a {game_key} list` or `/{game_key} list` to see the available roster!",
            ephemeral=True
        )

    embed = format_character_embed(game_key, exact)
    await ctx.send(embed=embed)


# ==========================================
# HYBRID COMMANDS FOR ALL 5 GAMES
# ==========================================
@bot.hybrid_command(name="gi", description="Lookup Genshin Impact character builds (e.g. a gi Furina or /gi list)")
@app_commands.describe(name="Character name or 'list' to browse roster")
async def cmd_gi(ctx: commands.Context, *, name: str = "list"):
    await handle_build_lookup(ctx, "gi", name)


@bot.hybrid_command(name="hsr", description="Lookup Honkai: Star Rail character builds (e.g. a hsr Sunday or /hsr list)")
@app_commands.describe(name="Character name or 'list' to browse roster")
async def cmd_hsr(ctx: commands.Context, *, name: str = "list"):
    await handle_build_lookup(ctx, "hsr", name)


@bot.hybrid_command(name="wuwa", description="Lookup Wuthering Waves character builds (e.g. a wuwa Camellya or /wuwa list)")
@app_commands.describe(name="Character name or 'list' to browse roster")
async def cmd_wuwa(ctx: commands.Context, *, name: str = "list"):
    await handle_build_lookup(ctx, "wuwa", name)


@bot.hybrid_command(name="zzz", description="Lookup Zenless Zone Zero character builds (e.g. a zzz Miyabi or /zzz list)")
@app_commands.describe(name="Character name or 'list' to browse roster")
async def cmd_zzz(ctx: commands.Context, *, name: str = "list"):
    await handle_build_lookup(ctx, "zzz", name)


@bot.hybrid_command(name="ae", description="Lookup Arknights: Endfield character builds (e.g. a ae Perlica or /ae list)")
@app_commands.describe(name="Character name or 'list' to browse roster")
async def cmd_ae(ctx: commands.Context, *, name: str = "list"):
    await handle_build_lookup(ctx, "ae", name)


@bot.hybrid_command(name="reload", description="[Admin] Reload character build JSON files & Museum Index from GitHub")
async def cmd_reload(ctx: commands.Context):
    if not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ Administrator permission required!", ephemeral=True)
    bot.build_cache.clear()
    summary = []
    for gkey in GAME_CONFIG:
        items = await bot.load_game_data(gkey)
        summary.append(f"• **{gkey.upper()}**: `{len(items)}` characters")

    museum_cog = bot.get_cog("MuseumGame")
    if museum_cog:
        await museum_cog.build_catalog_from_games()
        summary.append(f"• **Museum Index**: `{len(museum_cog.catalog)}` total entries")

    await ctx.send("🔄 **Reloaded build databases & Museum Index:**\n" + "\n".join(summary))


@bot.hybrid_command(name="help", description="View all Astrix commands for Build Lookups and Museum Mini-Game")
async def cmd_help(ctx: commands.Context):
    embed = discord.Embed(
        title="✨ Astrix Bot Command Guide",
        description="Supports both **Slash Commands** (`/`) and **Prefix Commands** (`a `).",
        color=discord.Color.blue()
    )
    build_help = [
        "• `a gi <name>` or `/gi <name>` — Genshin Impact",
        "• `a hsr <name>` or `/hsr <name>` — Honkai: Star Rail",
        "• `a wuwa <name>` or `/wuwa <name>` — Wuthering Waves",
        "• `a zzz <name>` or `/zzz <name>` — Zenless Zone Zero",
        "• `a ae <name>` or `/ae <name>` — Arknights: Endfield",
        "• Append `list` (e.g. `a hsr list`) to browse the paginated roster."
    ]
    museum_help = [
        "• `a index` (`/index`) — Browse all Weapons, Light Cones, Relics & Characters",
        "• `a dig` (`/dig`) — Excavate shards, Gold & Excavation Stones",
        "• `a stone` (`/stone`) — Crack Rough / Astral / Sovereign stones for gacha relics",
        "• `a restore <id>` (`/restore`) — Restore a complete artifact from shards",
        "• `a crate` (`/crate`) — Open an Astral Supply Crate (300 Gold)",
        "• `a museum` (`/museum`) • `a ach` (`/ach`) • `a title` (`/title`) • `a lb` (`/lb`)",
        "• `a event` (`/event`) • `a god` (`/god`) • `a admin_reset` (`/admin_reset`)"
    ]
    add_safe_fields(embed, "⚔️ Character Build Lookups", build_help)
    add_safe_fields(embed, "🏛️ Museum & Excavation Mini-Game", museum_help)
    await ctx.send(embed=embed)


# ==========================================
# KEEP-ALIVE WEB SERVER FOR RENDER + UPTIMEROBOT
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
    print(f"🌐 Keep-alive web server running on port {PORT}")


async def main():
    if not TOKEN:
        raise ValueError("❌ Missing DISCORD_TOKEN environment variable!")
    await start_web_server()
    async with bot:
        await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
