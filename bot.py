import os
import re
import threading
from flask import Flask
import discord
from discord import app_commands
from discord.ext import commands

# ==================== KEEP-ALIVE SERVER FOR RENDER / UPTIMEROBOT ====================
app = Flask(__name__)


@app.route("/")
def home():
  return "ASTRIX Bot is online!"


@app.route("/health")
def health():
  return "OK", 200


def _run_flask():
  port = int(os.getenv("PORT", "10000"))
  app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)


# ==================== BOT SETUP & INTENTS ====================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True


class AstrixBot(commands.Bot):

  def __init__(self):
    super().__init__(
        command_prefix=commands.when_mentioned_or("a ", "A "),
        intents=intents,
        help_command=None,
        case_insensitive=True,
    )
    self.initial_extensions = ["museum_cog"]

  async def setup_hook(self):
    for ext in self.initial_extensions:
      try:
        await self.load_extension(ext)
        print(f"[ASTRIX] Loaded extension: {ext}")
      except Exception as e:
        print(f"[ASTRIX] Failed to load extension {ext}: {e}")

    try:
      synced = await self.tree.sync()
      print(f"[ASTRIX] Synced {len(synced)} slash commands.")
    except Exception as e:
      print(f"[ASTRIX] Slash sync warning: {e}")


bot = AstrixBot()

GAME_FOLDERS = {
    "hsr": "Honkai: Star Rail",
    "gi": "Genshin Impact",
    "wuwa": "Wuthering Waves",
    "zzz": "Zenless Zone Zero",
    "ae": "Arknights: Endfield",
}

SUPPORTED_EXTS = (".png", ".webp", ".jpg", ".jpeg")
ROSTER_PER_PAGE = 35


def _normalize_key(text: str) -> str:
  return re.sub(r"[^a-z0-9]", "", text.strip().lower())


def _find_character_asset(game_code: str, query: str) -> tuple[str | None, str]:
  """Locate matching character image file across game folder and images/<game>/."""
  q_clean = query.strip()
  q_norm = _normalize_key(q_clean)
  if not q_norm:
    return None, q_clean.title()

  search_roots = [
      game_code,
      os.path.join("images", game_code, "characters"),
      os.path.join("images", game_code, "character"),
      os.path.join("images", game_code),
  ]

  candidates = []
  seen = set()
  for root in search_roots:
    if not os.path.exists(root):
      continue
    for dirpath, _, filenames in os.walk(root):
      for fname in sorted(filenames):
        if not fname.lower().endswith(SUPPORTED_EXTS):
          continue
        full_path = os.path.normpath(os.path.join(dirpath, fname))
        if full_path in seen:
          continue
        seen.add(full_path)
        stem = os.path.splitext(fname)[0]
        candidates.append((full_path, stem))

  # 1. Exact slug match
  for full_path, stem in candidates:
    if _normalize_key(stem) == q_norm:
      return full_path, stem.replace("-", " ").replace("_", " ").title()

  # 2. Prefix slug match
  for full_path, stem in candidates:
    if _normalize_key(stem).startswith(q_norm):
      return full_path, stem.replace("-", " ").replace("_", " ").title()

  # 3. Substring slug match
  for full_path, stem in candidates:
    if q_norm in _normalize_key(stem):
      return full_path, stem.replace("-", " ").replace("_", " ").title()

  return None, q_clean.title()


def _list_game_characters(game_code: str) -> list[str]:
  """Return sorted full character names for a game without truncation."""
  names = []
  seen = set()
  roots = [
      game_code,
      os.path.join("images", game_code, "characters"),
      os.path.join("images", game_code),
  ]
  for root in roots:
    if not os.path.exists(root):
      continue
    for dirpath, _, filenames in os.walk(root):
      if "lightcone" in dirpath.lower() or "weapon" in dirpath.lower():
        continue
      for fname in sorted(filenames):
        if fname.lower().endswith(SUPPORTED_EXTS):
          stem = os.path.splitext(fname)[0]
          pretty = stem.replace("-", " ").replace("_", " ").title()
          key = _normalize_key(pretty)
          if key and key not in seen:
            seen.add(key)
            names.append(pretty)
  return sorted(names, key=lambda s: s.lower())


class RosterPaginatorView(discord.ui.View):
  """Paginated character list view showing every character across pages."""

  def __init__(self, uid: str, game_code: str, roster: list[str]):
    super().__init__(timeout=600)
    self.uid = uid
    self.game_code = game_code
    self.game_title = GAME_FOLDERS[game_code]
    self.roster = roster
    self.per_page = ROSTER_PER_PAGE
    self.total_pages = max(1, (len(roster) + self.per_page - 1) // self.per_page)
    self.page = 0
    self._sync_buttons()

  def _sync_buttons(self):
    for child in self.children:
      if isinstance(child, discord.ui.Button):
        if child.custom_id == "roster_prev":
          child.disabled = self.page <= 0
        elif child.custom_id == "roster_next":
          child.disabled = self.page >= self.total_pages - 1

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run the lookup command yourself to browse your own page.",
          ephemeral=True,
      )
      return False
    return True

  def build_embed(self) -> discord.Embed:
    start = self.page * self.per_page
    end = start + self.per_page
    chunk = self.roster[start:end]
    body = ", ".join(chunk) if chunk else "No character files found yet."

    embed = discord.Embed(
        title=(
            f"🔎 {self.game_title} (`{self.game_code.upper()}`) Character"
            " Roster"
        ),
        description=(
            f"Use `a {self.game_code} <character>` or `/{self.game_code}"
            " <character>` to view a character card.\n"
            f"Showing **{start + 1}–{min(end, len(self.roster))}** of"
            f" **{len(self.roster)}** • Page **`{self.page + 1}/{self.total_pages}`**"
        ),
        color=discord.Color.blurple(),
    )
    embed.add_field(
        name=f"📜 Characters (Page {self.page + 1}/{self.total_pages})",
        value=body,
        inline=False,
    )
    embed.set_footer(
        text="Use Prev / Next to view all characters without omissions"
    )
    return embed

  @discord.ui.button(
      label="Prev",
      style=discord.ButtonStyle.secondary,
      emoji="◀️",
      custom_id="roster_prev",
  )
  async def on_prev(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.page = max(0, self.page - 1)
    self._sync_buttons()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Next",
      style=discord.ButtonStyle.secondary,
      emoji="▶️",
      custom_id="roster_next",
  )
  async def on_next(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.page = min(self.total_pages - 1, self.page + 1)
    self._sync_buttons()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)


async def _send_character_lookup(
    ctx: commands.Context, game_code: str, query: str
):
  game_title = GAME_FOLDERS[game_code]
  clean_query = (query or "").strip()

  if not clean_query:
    roster = _list_game_characters(game_code)
    view = RosterPaginatorView(str(ctx.author.id), game_code, roster)
    return await ctx.send(embed=view.build_embed(), view=view)

  img_path, display_name = _find_character_asset(game_code, clean_query)
  if not img_path or not os.path.exists(img_path):
    roster = _list_game_characters(game_code)
    suggestions = [
        n for n in roster if _normalize_key(clean_query) in _normalize_key(n)
    ][:8]
    hint = (
        f"\nDid you mean: **{', '.join(suggestions)}**?"
        if suggestions
        else f"\nRun `a {game_code}` to see all available characters."
    )
    return await ctx.send(
        f"❌ Could not find **{clean_query}** in **{game_title}**"
        f" (`{game_code.upper()}`).{hint}"
    )

  fname = os.path.basename(img_path)
  file_obj = discord.File(img_path, filename=fname)
  embed = discord.Embed(
      title=f"✨ {display_name} • {game_title}",
      description=f"Character Archive • `{game_code.upper()}`",
      color=discord.Color.gold(),
  )
  embed.set_image(url=f"attachment://{fname}")
  embed.set_footer(text=f"ASTRIX • {game_title} Lookup")
  await ctx.send(embed=embed, file=file_obj)


# ==================== PER-GAME LOOKUP COMMANDS (PREFIX + SLASH) ====================
@bot.hybrid_command(
    name="hsr", description="Look up a Honkai: Star Rail character card"
)
@app_commands.describe(name="Character name (e.g. yunli, firefly, sw999)")
async def hsr_cmd(ctx: commands.Context, name: str = ""):
  await _send_character_lookup(ctx, "hsr", name)


@bot.hybrid_command(
    name="gi", description="Look up a Genshin Impact character card"
)
@app_commands.describe(name="Character name (e.g. furina, hutao, arlecchino)")
async def gi_cmd(ctx: commands.Context, name: str = ""):
  await _send_character_lookup(ctx, "gi", name)


@bot.hybrid_command(
    name="wuwa", description="Look up a Wuthering Waves character card"
)
@app_commands.describe(name="Character name (e.g. jinhsi, camellya, shorekeeper)")
async def wuwa_cmd(ctx: commands.Context, name: str = ""):
  await _send_character_lookup(ctx, "wuwa", name)


@bot.hybrid_command(
    name="zzz", description="Look up a Zenless Zone Zero character card"
)
@app_commands.describe(name="Character name (e.g. miyabi, ellen, burnice)")
async def zzz_cmd(ctx: commands.Context, name: str = ""):
  await _send_character_lookup(ctx, "zzz", name)


@bot.hybrid_command(
    name="ae", description="Look up an Arknights: Endfield character card"
)
@app_commands.describe(name="Character name (e.g. endministrator, perlica, yvonne)")
async def ae_cmd(ctx: commands.Context, name: str = ""):
  await _send_character_lookup(ctx, "ae", name)


# ==================== INTERACTIVE HELP MENU ====================
class HelpMenuView(discord.ui.View):

  def __init__(self, uid: str):
    super().__init__(timeout=600)
    self.uid = uid
    self.mode = "overview"

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a help` or `/help` to open your own help menu.",
          ephemeral=True,
      )
      return False
    return True

  def build_embed(self) -> discord.Embed:
    if self.mode == "lookups":
      embed = discord.Embed(
          title="🔎 ASTRIX — Character Lookup Commands",
          description=(
              "Use prefix **`a <cmd> <name>`** or slash **`/<cmd> <name>`**."
          ),
          color=discord.Color.blurple(),
      )
      embed.add_field(
          name="🎮 Supported Games",
          value=(
              "• `a hsr <name>` / `/hsr` — Honkai: Star Rail\n"
              "• `a gi <name>` / `/gi` — Genshin Impact\n"
              "• `a wuwa <name>` / `/wuwa` — Wuthering Waves\n"
              "• `a zzz <name>` / `/zzz` — Zenless Zone Zero\n"
              "• `a ae <name>` / `/ae` — Arknights: Endfield"
          ),
          inline=False,
      )
      embed.add_field(
          name="💡 Tip",
          value=(
              "Run `a hsr` (without a character name) to browse all available"
              " characters page by page."
          ),
          inline=False,
      )
      return embed

    if self.mode == "museum":
      embed = discord.Embed(
          title="🏛️ ASTRIX — Multiverse Museum Gameplay",
          description=(
              "Excavate fragments, restore 3/3 pieces to unlock items, and"
              " display them for Coins and Synergy bonuses."
          ),
          color=discord.Color.gold(),
      )
      embed.add_field(
          name="🧭 Core Loop & Commands",
          value=(
              "• `a start` / `/start` — Create profile & claim Starter Gift\n"
              "• `a dig` / `/dig` — Start an expedition (up to 24h AFK)\n"
              "• `a claim` / `/claim` — Collect Coins & artifact fragments\n"
              "• `a museum` / `/museum` — Manage displays & upgrade facilities\n"
              "• `a index` / `/index [query]` — Browse or search all items\n"
              "• `a progress` / `/progress` — Track restoration progress\n"
              "• `a inv` / `/inventory` — View fragments, unlocked & displayed"
              " items\n"
              "• `a bal` / `/balance` — Check Coins, levels, Synergy & cooldowns\n"
              "• `a daily` / `/daily` — Claim daily Coins & streak bonus\n"
              "• `a vote` / `/vote` — Vote & claim Supply Crate (12h cooldown)"
          ),
          inline=False,
      )
      return embed

    embed = discord.Embed(
        title="✨ ASTRIX — Command Guide",
        description=(
            "Choose a category below to view **Character Lookups** or **Museum"
            " Gameplay** commands."
        ),
        color=discord.Color.green(),
    )
    embed.add_field(
        name="🔎 Character Lookups",
        value="`a hsr` • `a gi` • `a wuwa` • `a zzz` • `a ae`",
        inline=False,
    )
    embed.add_field(
        name="🏛️ Multiverse Museum",
        value=(
            "`a start` • `a dig` • `a claim` • `a museum` • `a index` •"
            " `a progress` • `a inv` • `a bal` • `a daily` • `a vote`"
        ),
        inline=False,
    )
    return embed

  @discord.ui.button(
      label="Overview", style=discord.ButtonStyle.secondary, emoji="📋"
  )
  async def btn_overview(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.mode = "overview"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Character Lookups", style=discord.ButtonStyle.primary, emoji="🔎"
  )
  async def btn_lookups(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.mode = "lookups"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Museum Gameplay", style=discord.ButtonStyle.success, emoji="🏛️"
  )
  async def btn_museum(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.mode = "museum"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)


@bot.hybrid_command(name="help", description="Show ASTRIX commands and guide")
async def help_cmd(ctx: commands.Context):
  view = HelpMenuView(str(ctx.author.id))
  await ctx.send(embed=view.build_embed(), view=view)


# ==================== BOT EVENTS & ERROR HANDLING ====================
@bot.event
async def on_ready():
  print(f"[ASTRIX] Logged in as {bot.user} (ID: {bot.user.id})")


@bot.event
async def on_command_error(ctx: commands.Context, error):
  if isinstance(error, commands.CommandNotFound):
    return
  if isinstance(error, commands.MissingPermissions):
    return await ctx.send(
        "❌ You do not have permission to use this command.",
        delete_after=10,
    )
  if isinstance(error, commands.BadArgument):
    return await ctx.send(
        "⚠️ Invalid argument format. Please check your command input.",
        delete_after=10,
    )
  orig = getattr(error, "original", error)
  print(f"[ASTRIX] Command error in '{ctx.command}': {orig}")


# ==================== ENTRYPOINT ====================
if __name__ == "__main__":
  token = (
      os.getenv("DISCORD_TOKEN")
      or os.getenv("BOT_TOKEN")
      or os.getenv("TOKEN")
  )
  if not token:
    raise RuntimeError(
        "Missing DISCORD_TOKEN (or BOT_TOKEN / TOKEN) environment variable."
    )

  threading.Thread(target=_run_flask, daemon=True).start()
  bot.run(token)
