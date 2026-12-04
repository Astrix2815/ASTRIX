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
          "Welcome to **ASTRIX** — your multi-game character build database"
          " & idle artifact museum.\nSelect a category below:"
      ),
      color=discord.Color.blurple(),
  )
  embed.add_field(
      name="🏛️ Museum Mini-Game",
      value=(
          "Excavate signature weapons & gear sets across 5 game worlds and"
          " earn passive Coins."
      ),
      inline=False,
  )
  embed.add_field(
      name="📊 Character Build Guides (5 Games)",
      value=(
          "Look up character build sheets for **Genshin Impact**, **Honkai:"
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
          "❌ Run `/help` or `a help` yourself to use this menu!",
          ephemeral=True,
      )
    embed = discord.Embed(
        title="🏛️ Multiverse Museum — Getting Started",
        description=(
            "*Collect signature weapons and relic sets across 5 game worlds"
            " and build your exhibition.*"
        ),
        color=discord.Color.green(),
    )
    embed.add_field(
        name="🚀 First Steps (Slash or Prefix `a ...`)",
        value=(
            "1. `a start` — Create profile & claim Starter Gift (+1,000 Coins)\n"
            "2. `a dig` — Send your expedition team out (AFK up to 24h)\n"
            "3. `a claim` — Collect artifact fragments and ticket revenue\n"
            "4. `a museum` — View displays, upgrade slots, and auto-optimize\n"
            "5. `a daily` — Free Coins & 1 fragment every 24h (with streak bonus)\n"
            "6. `a vote` — Vote every 12h for 500 Coins + 2 fragments"
        ),
        inline=False,
    )
    embed.add_field(
        name="📖 Key Terms",
        value=(
            "**Fragments (3/3)** — Collect 3 fragments of an item to auto-restore"
            " and unlock it.\n"
            "**Character Synergy** — Displaying 2+ items belonging to the same"
            " character grants **x1.25+** revenue multiplier.\n"
            "**Duplicate Conversion** — Extra fragments of unlocked items"
            " automatically convert into **+80 Coins**."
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
          "❌ Run `/help` or `a help` yourself to use this menu!",
          ephemeral=True,
      )
    embed = discord.Embed(
        title="📊 Character Build Guides — Select a Game",
        description=(
            "Choose one of the **5 games** below to view lookup commands and"
            " the full list of available characters:"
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
          "❌ Run `/help` or `a help` yourself to use this menu!",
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
            "❌ Run `/help` or `a help` yourself to use this menu!",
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
              f"📂 All Available Characters ({len(slugs)})"
              if len(chunks) == 1
              else (
                  f"📂 All Available Characters ({len(slugs)}) — Part"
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

      embed.set_footer(text="Click another game below or press Back")
      await interaction.response.edit_message(embed=embed, view=self)

    return callback

  async def _back_callback(self, interaction: discord.Interaction):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ Run `/help` or `a help` yourself to use this menu!",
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
  print(f"[ASTRIX] Logged in as {bot.user} (ID: {bot.user.id})")


if __name__ == "__main__":
  threading.Thread(target=run_web, daemon=True).start()
  token = os.getenv("DISCORD_TOKEN")
  if not token:
    raise RuntimeError("DISCORD_TOKEN environment variable is missing!")
  bot.run(token)
