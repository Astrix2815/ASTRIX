import os
import re
from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands


# ==================== KEEP-ALIVE SERVER FOR RENDER / UPTIMEROBOT ====================
async def _start_web_server():
  app = web.Application()
  app.router.add_get(
      "/", lambda request: web.Response(text="ASTRIX Bot is online!")
  )
  app.router.add_get("/health", lambda request: web.Response(text="OK"))
  runner = web.AppRunner(app)
  await runner.setup()
  port = int(os.getenv("PORT", "10000"))
  site = web.TCPSite(runner, "0.0.0.0", port)
  await site.start()
  print(f"[ASTRIX] Keep-alive server running on port {port}")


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
    await _start_web_server()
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

DISPLAY_NAME_OVERRIDES = {
    "sw999": "Silver Wolf Lv.999",
    "danhengil": "Dan Heng • Imbibitor Lunae",
    "danhengpt": "Dan Heng • Permansor Terrae",
    "himekonova": "Himeko • Nova",
    "robinsummer": "Robin • Summeretto",
    "waveflair": "Aventurine • Waveflair",
    "theherta": "The Herta",
    "janedoe": "Jane Doe",
    "zhuyuan": "Zhu Yuan",
    "mblade": "Mortenax Blade",
}

SUPPORTED_EXTS = (".png", ".webp", ".jpg", ".jpeg")
ROSTER_PER_PAGE = 35


def _normalize_key(text: str) -> str:
  return re.sub(r"[^a-z0-9]", "", text.strip().lower())


def _format_character_name(stem: str) -> str:
  key = _normalize_key(stem)
  if key in DISPLAY_NAME_OVERRIDES:
    return DISPLAY_NAME_OVERRIDES[key]
  return stem.replace("-", " ").replace("_", " ").title()


def _get_game_files(game_code: str) -> list[tuple[str, str]]:
  """Read all card image files directly from <game_code>/ folder."""
  base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), game_code)
  if not os.path.exists(base_dir):
    base_dir = game_code
  if not os.path.exists(base_dir):
    return []

  entries = []
  for fname in sorted(os.listdir(base_dir), key=lambda s: s.lower()):
    if fname.startswith("."):
      continue
    full_path = os.path.join(base_dir, fname)
    if os.path.isfile(full_path) and fname.lower().endswith(SUPPORTED_EXTS):
      stem = os.path.splitext(fname)[0]
      entries.append((stem, full_path))
  return entries


def _find_character_file(game_code: str, query: str) -> tuple[str | None, str]:
  q_clean = query.strip()
  q_norm = _normalize_key(q_clean)
  if not q_norm:
    return None, q_clean

  files = _get_game_files(game_code)

  for stem, full_path in files:
    if stem.lower() == q_clean.lower() or _normalize_key(stem) == q_norm:
      return full_path, _format_character_name(stem)

  for stem, full_path in files:
    if _normalize_key(stem).startswith(q_norm):
      return full_path, _format_character_name(stem)

  for stem, full_path in files:
    if q_norm in _normalize_key(stem):
      return full_path, _format_character_name(stem)

  return None, _format_character_name(q_clean)


class RosterPaginatorView(discord.ui.View):

  def __init__(self, uid: str, game_code: str, stems: list[str]):
    super().__init__(timeout=600)
    self.uid = uid
    self.game_code = game_code
    self.game_title = GAME_FOLDERS[game_code]
    self.stems = stems
    self.per_page = ROSTER_PER_PAGE
    self.total_pages = max(1, (len(stems) + self.per_page - 1) // self.per_page)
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
    chunk = self.stems[start:end]
    body = (
        ", ".join(f"`{name}`" for name in chunk)
        if chunk
        else f"No character cards found in `{self.game_code}/`."
    )

    embed = discord.Embed(
        title=f"📊 {self.game_title} — Character Roster",
        description=(
            f"Use `a {self.game_code} <name>` or `/{self.game_code} <name>` to"
            " view a build card.\n"
            f"Showing **{start + 1}–{min(end, len(self.stems))}** of"
            f" **{len(self.stems)}** • Page **`{self.page + 1}/{self.total_pages}`**"
        ),
        color=discord.Color.from_rgb(0, 168, 255),
    )
    embed.add_field(
        name=f"📜 Characters (Page {self.page + 1}/{self.total_pages})",
        value=body,
        inline=False,
    )
    embed.set_footer(text=f"ASTRIX Database • {self.game_title}")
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
    files = _get_game_files(game_code)
    stems = [stem for stem, _ in files]
    view = RosterPaginatorView(str(ctx.author.id), game_code, stems)
    return await ctx.send(embed=view.build_embed(), view=view)

  img_path, display_name = _find_character_file(game_code, clean_query)
  if not img_path or not os.path.exists(img_path):
    files = _get_game_files(game_code)
    suggestions = [
        stem
        for stem, _ in files
        if _normalize_key(clean_query) in _normalize_key(stem)
    ][:8]
    hint = (
        f"\nDid you mean: {', '.join(f'`{s}`' for s in suggestions)}?"
        if suggestions
        else f"\nRun `a {game_code}` to see all available characters."
    )
    return await ctx.send(
        f"❌ Could not find `{clean_query}` in **{game_title}**.{hint}"
    )

  fname = os.path.basename(img_path)
  file_obj = discord.File(img_path, filename=fname)
  embed = discord.Embed(
      title=f"📊 {display_name} — {game_title} Build",
      color=discord.Color.from_rgb(0, 168, 255),
  )
  embed.set_image(url=f"attachment://{fname}")
  embed.set_footer(text=f"ASTRIX Database • {game_title}")

  try:
    await ctx.send(embed=embed, file=file_obj)
  except discord.Forbidden:
    await ctx.send(
        "❌ Missing **Attach Files** or **Embed Links** permission in this"
        " channel.",
        delete_after=15,
    )


# ==================== PER-GAME LOOKUP COMMANDS (PREFIX + SLASH) ====================
@bot.hybrid_command(
    name="hsr", description="Look up a Honkai: Star Rail character build"
)
@app_commands.describe(name="Character name (e.g. yunli, sw999, firefly)")
async def hsr_cmd(ctx: commands.Context, name: str = ""):
  await _send_character_lookup(ctx, "hsr", name)


@bot.hybrid_command(
    name="gi", description="Look up a Genshin Impact character build"
)
@app_commands.describe(name="Character name (e.g. furina, hutao, arlecchino)")
async def gi_cmd(ctx: commands.Context, name: str = ""):
  await _send_character_lookup(ctx, "gi", name)


@bot.hybrid_command(
    name="wuwa", description="Look up a Wuthering Waves character build"
)
@app_commands.describe(name="Character name (e.g. jinhsi, camellya, shorekeeper)")
async def wuwa_cmd(ctx: commands.Context, name: str = ""):
  await _send_character_lookup(ctx, "wuwa", name)


@bot.hybrid_command(
    name="zzz", description="Look up a Zenless Zone Zero character build"
)
@app_commands.describe(name="Character name (e.g. miyabi, ellen, burnice)")
async def zzz_cmd(ctx: commands.Context, name: str = ""):
  await _send_character_lookup(ctx, "zzz", name)


@bot.hybrid_command(
    name="ae", description="Look up an Arknights: Endfield character build"
)
@app_commands.describe(name="Character name (e.g. yvonne, perlica, endministrator)")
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
          color=discord.Color.from_rgb(0, 168, 255),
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
              "Run `a hsr` (without a name) to browse all characters page by"
              " page."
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
  orig = getattr(error, "original", error)
  await ctx.send(
      f"⚠️ Error in `{ctx.command}`: `{type(orig).__name__}: {orig}`",
      delete_after=15,
  )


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

  bot.run(token)
