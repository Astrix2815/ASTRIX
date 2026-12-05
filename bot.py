import os
import re
from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands

TOKEN = os.getenv("DISCORD_TOKEN") or os.getenv("BOT_TOKEN")
PREFIX = os.getenv("BOT_PREFIX", "a ")
PORT = int(os.getenv("PORT", "10000"))
OWNER_ID_RAW = os.getenv("BOT_OWNER_ID", "").strip()
OWNER_ID = int(OWNER_ID_RAW) if OWNER_ID_RAW.isdigit() else None


class AstrixBot(commands.Bot):

  def __init__(self):
    intents = discord.Intents.default()
    intents.message_content = True
    intents.members = True
    super().__init__(
        command_prefix=commands.when_mentioned_or(PREFIX),
        intents=intents,
        help_command=None,
        owner_id=OWNER_ID,
    )

  async def setup_hook(self):
    await self.load_extension("museum.cog")
    try:
      await self.tree.sync()
    except Exception as e:
      print(f"[Slash Sync Warning]: {e}")

  async def on_ready(self):
    print(f"[ASTRIX] Logged in as {self.user} (ID: {self.user.id})")
    try:
      await self.change_presence(
          activity=discord.Game(name="a help | Multiverse Museum & Shop")
      )
    except Exception:
      pass


bot = AstrixBot()


class HelpMenuView(discord.ui.View):

  def __init__(self, author_id: int):
    super().__init__(timeout=180)
    self.author_id = author_id
    self.page = "overview"

  def build_embed(self) -> discord.Embed:
    if self.page == "museum":
      embed = discord.Embed(
          title="🏛️ ASTRIX — Multiverse Museum & Shop Guide",
          description=(
              "🧩 **How the Game Works:**\n"
              "┗ Dispatch AFK expeditions with `a dig`, claim Coins, Geode"
              " stones & `1/3` fragments via `a claim`, restore `3/3` relics,"
              " display them in your Museum (`a museum`), and unlock passive"
              " buffs via Titles (`a ach` / `a title`).\n\n"
              "🛒 **Shop, Passes & Time-Savers:**\n"
              "┗ Buy **Auto Passes** (`auto_upgrade`, `auto_curate`), **AFK"
              " Radar** (`afk_radar` up to 36h), **Buffs** (`luck_charm`,"
              " `vault_ledger`), and **Event/Cosmetic Items**"
              " (`fissure_beacon`, `celestial_frame`) to cut grind time and"
              " boost drops."
          ),
          color=discord.Color.gold(),
      )
      embed.add_field(
          name="⛏️ Core & Museum Commands",
          value=(
              "• `a start` — Create your Museum profile & claim starter gift\n"
              "• `a dig` — Start an AFK expedition (24h default, 36h with"
              " Radar Pass)\n"
              "• `a claim` — Claim Coins, fragments, Geodes & trigger"
              " Auto-Pass actions\n"
              "• `a museum` — View Museum level, passive income & displayed"
              " relics\n"
              "• `a museum upgrade` / `a museum max` — Upgrade 1 Lv or"
              " bulk-upgrade max affordable levels\n"
              "• `a museum auto` — Auto-equip highest-tier relics onto"
              " display slots"
          ),
          inline=False,
      )
      embed.add_field(
          name="🛒 Shop & Pass Commands",
          value=(
              "• `a shop` — Open interactive Shop menu (`Passes` • `Buffs` •"
              " `Items`)\n"
              "• `a shop buy <id>` (or `a shop <id>`) — Buy a Pass, Buff, or"
              " Item by ID\n"
              "• `a shop toggle <id>` — Toggle `auto_upgrade` / `auto_curate`"
              " / `celestial_frame` `ON`/`OFF`\n"
              "• `a shop use fissure_beacon` — Trigger a **2h x2.0 Geode"
              " Fissure Event**"
          ),
          inline=False,
      )
      embed.add_field(
          name="💎 Gacha, Index & Progression",
          value=(
              "• `a pull [1|5]` — Open Supply Crates (Epic+ pity at 15)\n"
              "• `a geode [rough|astral|primordial]` & `a crack <type> [1|5]`"
              " — Buy & crack Geode Stones\n"
              "• `a index [query]` — Browse Characters, Light Cones & Relics"
              " via 3 quick tabs\n"
              "• `a progress` • `a inv` • `a ach` • `a title [name]` — Track"
              " collection, inventory & Titles\n"
              "• `a event` • `a top` • `a bal` • `a daily` • `a vote` —"
              " Events, leaderboard, balance & rewards"
          ),
          inline=False,
      )
      return embed

    embed = discord.Embed(
        title="✨ ASTRIX Command Center",
        description=(
            "📌 **Prefix:** `a ` (also supports `/` slash commands where"
            " enabled)\n"
            "┗ Select a tab below or run `a help museum` for the full Museum"
            " & Shop guide."
        ),
        color=discord.Color.blurple(),
    )
    embed.add_field(
        name="🏛️ Multiverse Museum, Shop & Events",
        value=(
            "• **Core:** `a start` • `a dig` • `a claim` • `a museum`"
            " `[upgrade|max|auto]`\n"
            "• **Shop:** `a shop` • `a shop buy <id>` • `a shop toggle <id>`"
            " • `a shop use <id>`\n"
            "• **Gacha & Info:** `a pull` • `a geode` • `a crack` • `a index`"
            " • `a progress` • `a inv` • `a ach` • `a title`\n"
            "• **Rewards & Rank:** `a event` • `a top` • `a bal` • `a daily`"
            " • `a vote`"
        ),
        inline=False,
    )
    embed.add_field(
        name="🛠️ Bot Utilities",
        value=(
            "• `a ping` — Check bot latency\n"
            "• `a reload` — Reload `museum.cog` (Bot Owner)"
        ),
        inline=False,
    )
    return embed

  @discord.ui.button(
      label="Overview", emoji="📌", style=discord.ButtonStyle.primary
  )
  async def overview_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if interaction.user.id != self.author_id:
      return await interaction.response.send_message(
          "This help menu belongs to someone else.", ephemeral=True
      )
    self.page = "overview"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Museum & Shop", emoji="🏛️", style=discord.ButtonStyle.secondary
  )
  async def museum_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if interaction.user.id != self.author_id:
      return await interaction.response.send_message(
          "This help menu belongs to someone else.", ephemeral=True
      )
    self.page = "museum"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)


@bot.hybrid_command(
    name="help",
    aliases=["h"],
    description="Show ASTRIX commands and Museum & Shop guide",
)
async def help_cmd(ctx: commands.Context, section: str = ""):
  view = HelpMenuView(ctx.author.id)
  if section.strip().lower() in (
      "museum",
      "shop",
      "game",
      "pass",
      "passes",
  ):
    view.page = "museum"
  await ctx.send(embed=view.build_embed(), view=view)


@bot.hybrid_command(name="ping", description="Check ASTRIX response latency")
async def ping_cmd(ctx: commands.Context):
  latency_ms = round(bot.latency * 1000)
  await ctx.send(f"🏓 Pong! Latency: **`{latency_ms}ms`**")


@bot.command(name="reload", hidden=True)
@commands.is_owner()
async def reload_cmd(ctx: commands.Context, ext: str = "museum.cog"):
  try:
    await bot.reload_extension(ext)
    await ctx.send(f"♻️ Reloaded **`{ext}`** successfully.")
  except Exception as e:
    await ctx.send(f"❌ Failed to reload **`{ext}`**: `{e}`")


@bot.event
async def on_command_error(ctx: commands.Context, error: commands.CommandError):
  if isinstance(error, commands.CommandNotFound):
    return
  if isinstance(error, commands.NotOwner):
    return await ctx.send(
        "❌ Only the bot owner can use this command.", ephemeral=True
    )
  if isinstance(error, commands.MissingRequiredArgument):
    return await ctx.send(
        f"❌ Missing argument `{error.param.name}`. Check `a help museum`."
    )
  if isinstance(error, commands.BadArgument):
    return await ctx.send(
        "❌ Invalid argument type. Please check your input and try again."
    )
  print(f"[Command Error in {ctx.command}]: {error}")


async def _health_handler(request: web.Request) -> web.Response:
  return web.Response(text="OK")


async def start_web_server():
  app = web.Application()
  app.router.add_get("/", _health_handler)
  app.router.add_get("/health", _health_handler)
  runner = web.AppRunner(app)
  await runner.setup()
  site = web.TCPSite(runner, "0.0.0.0", PORT)
  await site.start()
  print(f"[Web Server] Listening on port {PORT}")


async def main():
  if not TOKEN:
    raise RuntimeError(
        "Missing DISCORD_TOKEN or BOT_TOKEN in environment variables."
    )
  await start_web_server()
  async with bot:
    await bot.start(TOKEN)


if __name__ == "__main__":
  import asyncio

  asyncio.run(main())
