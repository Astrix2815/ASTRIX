import glob
import os
import threading
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask

# ==================== 1. FLASK KEEP-ALIVE FOR RENDER ====================
app = Flask(__name__)


@app.route("/")
def home():
  return "ASTRIX Bot is online!"


def run_web():
  port = int(os.environ.get("PORT", 10000))
  app.run(host="0.0.0.0", port=port)


# ==================== 2. DISCORD BOT SETUP ====================
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(
    command_prefix=["a ", "A ", "a", "A"],
    intents=intents,
    case_insensitive=True,
    help_command=None,
)

GAMES = {
    "gi": {
        "title": "Genshin Impact",
        "emoji": "✨",
        "color": discord.Color.gold(),
        "example": "hutao",
    },
    "hsr": {
        "title": "Honkai: Star Rail",
        "emoji": "🚂",
        "color": discord.Color.blue(),
        "example": "sunday",
    },
    "wuwa": {
        "title": "Wuthering Waves",
        "emoji": "🌊",
        "color": discord.Color.teal(),
        "example": "changli",
    },
    "zzz": {
        "title": "Zenless Zone Zero",
        "emoji": "⚡",
        "color": discord.Color.orange(),
        "example": "miyabi",
    },
    "ae": {
        "title": "Arknights: Endfield",
        "emoji": "🛰️",
        "color": discord.Color.light_grey(),
        "example": "perlica",
    },
}


def get_available_characters(game_code: str) -> list:
  if not os.path.exists(game_code):
    return []
  slugs = []
  for img_path in sorted(
      glob.glob(os.path.join(game_code, "**", "*.png"), recursive=True)
  ):
    slugs.append(os.path.splitext(os.path.basename(img_path))[0].lower())
  return slugs


def find_character_image(game_code: str, query: str):
  if not os.path.exists(game_code):
    return None
  clean_q = query.strip().lower().replace(" ", "")
  for img_path in glob.glob(
      os.path.join(game_code, "**", "*.png"), recursive=True
  ):
    slug = os.path.splitext(os.path.basename(img_path))[0].lower()
    if slug == clean_q or slug.replace("-", "") == clean_q:
      return img_path
  return None


def chunk_character_tags(slugs: list, max_len: int = 950) -> list:
  chunks = []
  current_items = []
  current_len = 0

  for s in slugs:
    tag = f"`{s}`"
    add_len = len(tag) + (2 if current_items else 0)
    if current_len + add_len > max_len and current_items:
      chunks.append(", ".join(current_items))
      current_items = [tag]
      current_len = len(tag)
    else:
      current_items.append(tag)
      current_len += add_len

  if current_items:
    chunks.append(", ".join(current_items))
  return chunks


# ==================== 3. INTERACTIVE HELP MENU ====================
def build_main_help_embed() -> discord.Embed:
  embed = discord.Embed(
      title="📘 ASTRIX — Getting Started & Command Hub",
      description=(
          "Welcome to **ASTRIX** — your multi-game character build lookup"
          " hub & idle artifact museum.\nSelect a section below to see how to"
          " play or look up builds:"
      ),
      color=discord.Color.blurple(),
  )
  embed.add_field(
      name="🏛️ Museum Mini-Game, Index, Progress, Inventory & Balance",
      value=(
          "Excavate fragments (**Common → Mythic**), unlock **3/3** items,"
          " boost **Synergy**, browse & preview all obtainable items (`a"
          " index`), check progress (`a progress`), open your bag (`a inv` / `a"
          " inventory`), and check balance (`a bal` / `a balance`)."
      ),
      inline=False,
  )
  embed.add_field(
      name="📊 Character Build Guides",
      value=(
          "Look up character build sheets across **Genshin Impact**, **Honkai:"
          " Star Rail**, **Wuthering Waves**, **Zenless Zone Zero**, and"
          " **Arknights: Endfield**."
      ),
      inline=False,
  )
  embed.set_footer(text="Supports both Slash (/help) and Prefix (a help / ahelp)")
  return embed


class HelpMainView(discord.ui.View):

  def __init__(self, uid: str):
    super().__init__(timeout=120)
    self.uid = uid

  @discord.ui.button(
      label="Museum Mini-Game", style=discord.ButtonStyle.success, emoji="🏛️"
  )
  async def game_help(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ Please run `/help` or `a help` yourself to open your own menu!",
          ephemeral=True,
      )
    embed = discord.Embed(
        title="🏛️ Multiverse Museum — Goals & Commands Guide",
        description=(
            "*Collect signature weapons and gear sets from Common to Mythic,"
            " restore unlocked items, boost Synergy, and upgrade your museum.*"
        ),
        color=discord.Color.green(),
    )
    embed.add_field(
        name="🎯 Goals & How to Play",
        value=(
            "• **Goal:** Collect and restore all obtainable weapons & gear sets"
            " across the multiverse.\n"
            "• **Rarity Tiers:** **Common** ⚪ → **Uncommon** 🟢 → **Rare**"
            " 🔵 → **Epic** 🟣 → **Legendary** 🟡 → **Mythic** 🔴 (weighted by"
            " character popularity).\n"
            "• **Core Loop:** Start with `a start`, send expeditions (`a dig` ->"
            " `a claim`), claim `a daily` & `a vote`, reach **3/3 fragments** to"
            " unlock items automatically, and place them in `a museum`.\n"
            "• **3/3 Restoration & Synergy:** 3 fragments unlock an item;"
            " displaying 2+ items sharing a character owner boosts **Synergy"
            " (`x1.25+`)** for higher hourly Coins.\n"
            "• **Duplicate Bonus:** Extra fragments for already unlocked items"
            " convert directly into **+80 Coins**."
        ),
        inline=False,
    )
    embed.add_field(
        name="📜 Index, Progress, Inventory & Balance Commands",
        value=(
            "• `a index` (`/index`) — Browse **all obtainable items** (filter"
            " by Weapons/Sets/Game & click **View** to see image + lore)\n"
            "• `a progress` (`/progress`) — Check your **collection progress**"
            " (`x/3` fragments & unlock count)\n"
            "• `a inv` or `a inventory` (`/inventory`) — View **your bag**,"
            " unlocked items & displayed slots\n"
            "• `a bal` or `a balance` (`/balance`) — View **Coins**, facility"
            " levels, Synergy, income rate & cooldowns"
        ),
        inline=False,
    )
    embed.add_field(
        name="⛏️ Expedition, Rewards & Museum Commands",
        value=(
            "• `a start` (`/start`) — Claim Starter Gift (+1,000 Coins + 2"
            " fragments)\n"
            "• `a dig` (`/dig`) — Send your expedition team out (AFK up to 24"
            " hours)\n"
            "• `a claim` (`/claim`) — Collect earned Coins and excavated"
            " fragments\n"
            "• `a daily` (`/daily`) — Claim daily Coins (with streak bonus) +"
            " 1 fragment (24h)\n"
            "• `a vote` (`/vote`) — Vote for ASTRIX to claim Coins + 2"
            " fragments (12h)\n"
            "• `a museum` (`/museum`) — View displays, upgrade levels, and"
            " auto-optimize Synergy"
        ),
        inline=False,
    )
    await interaction.response.edit_message(
        embed=embed, view=HelpBackView(self.uid)
    )

  @discord.ui.button(
      label="Character Build Guides",
      style=discord.ButtonStyle.primary,
      emoji="📊",
  )
  async def builds_help(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ Please run `/help` or `a help` yourself to open your own menu!",
          ephemeral=True,
      )
    embed = discord.Embed(
        title="📊 Character Build Guides — Select a Game",
        description=(
            "Pick a game below to see command syntax and all available"
            " character keys:"
        ),
        color=discord.Color.blurple(),
    )
    await interaction.response.edit_message(
        embed=embed, view=HelpGameSelectView(self.uid)
    )


class HelpBackView(discord.ui.View):

  def __init__(self, uid: str):
    super().__init__(timeout=120)
    self.uid = uid

  @discord.ui.button(
      label="Back to Main Menu", style=discord.ButtonStyle.secondary, emoji="⬅️"
  )
  async def back_main(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ Please run `/help` or `a help` yourself to open your own menu!",
          ephemeral=True,
      )
    await interaction.response.edit_message(
        embed=build_main_help_embed(), view=HelpMainView(self.uid)
    )


class HelpGameSelectView(discord.ui.View):

  def __init__(self, uid: str):
    super().__init__(timeout=120)
    self.uid = uid

    for code, info in GAMES.items():
      btn = discord.ui.Button(
          label=info["title"],
          style=discord.ButtonStyle.primary,
          emoji=info["emoji"],
          custom_id=f"help_select_{code}",
      )
      btn.callback = self._make_game_callback(code)
      self.add_item(btn)

    back_btn = discord.ui.Button(
        label="Back", style=discord.ButtonStyle.secondary, emoji="⬅️"
    )
    back_btn.callback = self._back_callback
    self.add_item(back_btn)

  def _make_game_callback(self, game_code: str):
    async def callback(interaction: discord.Interaction):
      if str(interaction.user.id) != self.uid:
        return await interaction.response.send_message(
            "❌ Please run `/help` or `a help` yourself to open your own menu!",
            ephemeral=True,
        )

      info = GAMES[game_code]
      slugs = get_available_characters(game_code)

      embed = discord.Embed(
          title=f"{info['emoji']} {info['title']} — Build Lookup Guide",
          description="Use Slash or Prefix commands to view a character build:",
          color=info["color"],
      )
      embed.add_field(
          name="⌨️ Command Syntax",
          value=(
              f"• **Slash:** `/{game_code} character:<name>`\n"
              f"• **Prefix:** `a {game_code} <name>` or `a{game_code} <name>`\n"
              f"• **Example:** `/{game_code} {info['example']}` or"
              f" `a {game_code} {info['example']}`"
          ),
          inline=False,
      )

      if slugs:
        chunks = chunk_character_tags(slugs, max_len=950)
        for idx, chunk in enumerate(chunks, start=1):
          field_title = (
              f"📂 Available Characters ({len(slugs)})"
              if len(chunks) == 1
              else (
                  f"📂 Available Characters ({len(slugs)}) — Part"
                  f" {idx}/{len(chunks)}"
              )
          )
          embed.add_field(name=field_title, value=chunk, inline=False)
      else:
        embed.add_field(
            name="📂 Available Characters (0)",
            value=(
                f"_No build sheets uploaded yet for {info['title']}._\n"
                f"Example: `/{game_code} {info['example']}` or"
                f" `a {game_code} {info['example']}`"
            ),
            inline=False,
        )

      embed.set_footer(text="Select another game below or press Back")
      await interaction.response.edit_message(embed=embed, view=self)

    return callback

  async def _back_callback(self, interaction: discord.Interaction):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ Please run `/help` or `a help` yourself to open your own menu!",
          ephemeral=True,
      )
    await interaction.response.edit_message(
        embed=build_main_help_embed(), view=HelpMainView(self.uid)
    )


@bot.hybrid_command(
    name="help",
    description="Open the interactive ASTRIX guide (Museum & Character Builds)",
)
async def help_cmd(ctx: commands.Context):
  embed = build_main_help_embed()
  view = HelpMainView(str(ctx.author.id))
  await ctx.send(embed=embed, view=view)


# ==================== 4. CHARACTER BUILD COMMANDS (5 GAMES) ====================
async def send_build_card(
    ctx: commands.Context, game_code: str, character: str
):
  info = GAMES[game_code]
  img_path = find_character_image(game_code, character)
  if not img_path:
    return await ctx.send(
        f"❌ Character `{character}` not found in **{info['title']}**.\n"
        f"Use `/help` or `a help` -> **Character Build Guides** to see all"
        " available character keys."
    )

  # Tự động đồng bộ nhân vật mới vào Museum Index nếu vừa thêm ảnh mới
  museum_cog = bot.get_cog("MuseumGame")
  if museum_cog and hasattr(museum_cog, "_sync_character_registry"):
    museum_cog._sync_character_registry()

  file_name = os.path.basename(img_path)
  display_name = os.path.splitext(file_name)[0].replace("-", " ").title()
  file = discord.File(img_path, filename=file_name)
  embed = discord.Embed(
      title=f"{info['emoji']} {display_name} — {info['title']} Build",
      color=info["color"],
  )
  embed.set_image(url=f"attachment://{file_name}")
  await ctx.send(embed=embed, file=file)


@bot.hybrid_command(
    name="gi", description="Look up a Genshin Impact character build"
)
@app_commands.describe(character="Character name (e.g., hutao, furina)")
async def gi_cmd(ctx: commands.Context, *, character: str):
  await send_build_card(ctx, "gi", character)


@bot.hybrid_command(
    name="hsr", description="Look up a Honkai: Star Rail character build"
)
@app_commands.describe(character="Character name (e.g., sunday, robin, saber)")
async def hsr_cmd(ctx: commands.Context, *, character: str):
  await send_build_card(ctx, "hsr", character)


@bot.hybrid_command(
    name="wuwa", description="Look up a Wuthering Waves character build"
)
@app_commands.describe(character="Character name (e.g., changli, jinshi)")
async def wuwa_cmd(ctx: commands.Context, *, character: str):
  await send_build_card(ctx, "wuwa", character)


@bot.hybrid_command(
    name="zzz", description="Look up a Zenless Zone Zero character build"
)
@app_commands.describe(character="Character name (e.g., miyabi, ellen)")
async def zzz_cmd(ctx: commands.Context, *, character: str):
  await send_build_card(ctx, "zzz", character)


@bot.hybrid_command(
    name="ae", description="Look up an Arknights: Endfield character build"
)
@app_commands.describe(character="Character name (e.g., perlica, chenqianyu)")
async def ae_cmd(ctx: commands.Context, *, character: str):
  await send_build_card(ctx, "ae", character)


# ==================== 5. STARTUP & COG LOADING ====================
@bot.event
async def setup_hook():
  if os.path.exists("museum_cog.py"):
    await bot.load_extension("museum_cog")
    print("[ASTRIX] Loaded museum_cog successfully.")
  try:
    await bot.tree.sync()
    print("[ASTRIX] Slash commands synced globally.")
  except Exception as e:
    print(f"[ASTRIX] Slash command sync warning: {e}")


@bot.event
async def on_ready():
  museum_cog = bot.get_cog("MuseumGame")
  if museum_cog and hasattr(museum_cog, "_sync_character_registry"):
    museum_cog._sync_character_registry(force=True)
  print(f"[ASTRIX] Logged in as {bot.user} (ID: {bot.user.id})")


if __name__ == "__main__":
  threading.Thread(target=run_web, daemon=True).start()
  token = os.getenv("DISCORD_TOKEN")
  if not token:
    raise RuntimeError("DISCORD_TOKEN environment variable is missing!")
  bot.run(token)
