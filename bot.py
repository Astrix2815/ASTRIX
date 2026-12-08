import importlib
import os
import platform
import re
import secrets
import sys
import time
import traceback
from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands

_raw_owner = (os.getenv("OWNER_ID") or os.getenv("BOT_OWNER_ID") or "0").strip()
OWNER_ID = int(_raw_owner) if _raw_owner.isdigit() else 0

MUSEUM_EXTENSIONS = ["museum.cog"]
EXTRA_MUSEUM_EXTENSIONS = ["museum.extra_cog"]


def _reload_museum_modules():
  """Reload museum modules before reloading the cog.

  Keep the dependency order explicit and never hide a failed reload: a stale
  views module can otherwise leave old Discord UI classes active while the
  extension appears to reload successfully.
  """
  try:
    if "museum" in sys.modules:
      importlib.reload(sys.modules["museum"])
    else:
      importlib.import_module("museum")
  except Exception as exc:
    print(f"[ASTRIX] Failed to reload museum package: {type(exc).__name__}: {exc}")
    traceback.print_exc()

  # Reload dependencies before the modules that capture their objects.
  # museum.__init__ is intentionally side-effect free; museum.cog is reloaded
  # by Discord's reload_extension() after these dependencies are refreshed.
  submodules = [
      "museum.config",
      "museum.storage",
      "museum.pity",
      "museum.economy",
      "museum.abilities",
      "museum.catalog",
      "museum.stitch_ui",
      "museum.ui_assets",
      # Renderers must reload before views rebind their module reference.
      "museum.stitch_renderers",
      "museum.views",
  ]
  for mod_name in submodules:
    mod = sys.modules.get(mod_name)
    if mod is None:
      continue
    try:
      if mod_name == "museum.views":
        # importlib.reload() reuses the module dictionary. Remove compatibility
        # fallbacks first so guarded definitions cannot survive from old code.
        for stale_name in (
            "format_character_display_name",
            "get_character_ability",
            "evaluate_slot_loadout",
            "compute_team_loadout_buffs",
            "_find_image_file_by_stems",
            "find_local_character_art",
            "find_character_art",
            "resolve_character_art_url",
            "render_team_banner",
        ):
          mod.__dict__.pop(stale_name, None)
      importlib.reload(mod)
      print(f"[ASTRIX] Reloaded module: {mod_name}")
    except Exception as exc:
      print(f"[ASTRIX] Failed to reload {mod_name}: {type(exc).__name__}: {exc}")
      traceback.print_exc()

  for mod_name, mod in list(sys.modules.items()):
    if (mod_name == "museum" or mod_name.startswith("museum.")) and mod is not None:
      if not hasattr(mod, "discord"):
        setattr(mod, "discord", discord)


async def _start_web_server():
  try:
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
  except Exception as e:
    print(f"[ASTRIX] Keep-alive server warning: {e}")


INSTANCE_ID = secrets.token_hex(3)
STARTED_AT = time.time()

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
        owner_id=OWNER_ID if OWNER_ID else None,
    )
    self.loaded_museum_ext: str | None = None

  async def is_owner(self, user: discord.abc.User) -> bool:
    if OWNER_ID and user.id == OWNER_ID:
      return True
    return await super().is_owner(user)

  async def load_museum_extension(self) -> tuple[bool, str]:
    _reload_museum_modules()
    errors = []
    for ext in MUSEUM_EXTENSIONS:
      try:
        if ext in self.extensions:
          await self.reload_extension(ext)
        else:
          await self.load_extension(ext)
        self.loaded_museum_ext = ext
        print(f"[ASTRIX] Loaded extension: {ext}")

        for extra_ext in EXTRA_MUSEUM_EXTENSIONS:
          try:
            if extra_ext in self.extensions:
              await self.reload_extension(extra_ext)
            else:
              await self.load_extension(extra_ext)
            print(f"[ASTRIX] Loaded extra extension: {extra_ext}")
          except Exception as extra_err:
            print(
                f"[ASTRIX] Optional extra extension skip ({extra_ext}):"
                f" {extra_err}"
            )

        return True, ext
      except Exception as e:
        errors.append(f"{ext}: {e}")
    err_msg = " | ".join(errors) if errors else "No museum extension found"
    print(f"[ASTRIX] Failed to load museum extension -> {err_msg}")
    return False, err_msg

  async def setup_hook(self):
    await _start_web_server()
    await self.load_museum_extension()
    try:
      synced = await self.tree.sync()
      print(f"[ASTRIX] Synced {len(synced)} slash commands.")
    except Exception as e:
      print(f"[ASTRIX] Slash sync warning: {e}")


bot = AstrixBot()


@bot.before_invoke
async def _defer_slash_commands(ctx: commands.Context):
  """Acknowledge slash commands immediately.

  Discord drops a slash interaction that is not answered within 3 seconds
  ("The application did not respond"). Rendering panels, reading the save file
  or a cold start can exceed that, so defer first; replies become follow-ups.
  """
  interaction = ctx.interaction
  if interaction is not None and not interaction.response.is_done():
    try:
      await ctx.defer()
    except discord.HTTPException as exc:
      print(f"[ASTRIX] defer skipped: {exc}")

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


async def _is_bot_owner(user: discord.abc.User) -> bool:
  return await bot.is_owner(user)


def _normalize_key(text: str) -> str:
  return re.sub(r"[^a-z0-9]", "", text.strip().lower())


def _format_character_name(stem: str) -> str:
  key = _normalize_key(stem)
  if key in DISPLAY_NAME_OVERRIDES:
    return DISPLAY_NAME_OVERRIDES[key]
  return stem.replace("-", " ").replace("_", " ").title()


_GAME_FILES_CACHE: dict[str, tuple[float, str, list[tuple[str, str]]]] = {}
_GAME_FILES_TTL = 60.0


def _scan_image_dir(base_dir: str) -> list[tuple[str, str]]:
  entries = []
  for dirpath, _, filenames in os.walk(base_dir):
    for fname in sorted(filenames, key=lambda s: s.lower()):
      if fname.startswith("."):
        continue
      full_path = os.path.join(dirpath, fname)
      if fname.lower().endswith(SUPPORTED_EXTS) and os.path.isfile(full_path):
        stem = os.path.splitext(fname)[0]
        entries.append((stem, full_path))
  return entries


def _get_game_files(game_code: str) -> list[tuple[str, str]]:
  """List build-card images for a game (cached for a minute).

  The first folder that actually contains images wins; an empty top-level
  ``gi/`` or ``zzz/`` (only a .gitkeep) falls back to ``images/<game>/character``
  instead of making the lookup look empty.
  """
  now = time.monotonic()
  cached = _GAME_FILES_CACHE.get(game_code)
  if cached and now - cached[0] < _GAME_FILES_TTL:
    return cached[2]

  root_dir = os.path.dirname(os.path.abspath(__file__))
  candidates = [
      os.path.join(root_dir, game_code),
      os.path.join(root_dir, "images", game_code, "character"),
      os.path.join(root_dir, "images", game_code),
      game_code,
      os.path.join("images", game_code),
  ]
  entries: list[tuple[str, str]] = []
  used = ""
  for path in candidates:
    if not os.path.isdir(path):
      continue
    entries = _scan_image_dir(path)
    if entries:
      used = path
      break
  _GAME_FILES_CACHE[game_code] = (now, used, entries)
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
    if len(body) > 1024:
      body = body[:1021].rsplit(", ", 1)[0] + " …"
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

  if ctx.interaction is not None and not ctx.interaction.response.is_done():
    await ctx.defer()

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


@bot.hybrid_command(
    name="hsr", description="Look up a Honkai: Star Rail character build"
)
@app_commands.describe(name="Character name (e.g. yunli, sw999, firefly)")
async def hsr_cmd(ctx: commands.Context, *, name: str = ""):
  await _send_character_lookup(ctx, "hsr", name)


@bot.hybrid_command(
    name="gi", description="Look up a Genshin Impact character build"
)
@app_commands.describe(name="Character name (e.g. furina, hutao, arlecchino)")
async def gi_cmd(ctx: commands.Context, *, name: str = ""):
  await _send_character_lookup(ctx, "gi", name)


@bot.hybrid_command(
    name="wuwa", description="Look up a Wuthering Waves character build"
)
@app_commands.describe(name="Character name (e.g. jinhsi, camellya, shorekeeper)")
async def wuwa_cmd(ctx: commands.Context, *, name: str = ""):
  await _send_character_lookup(ctx, "wuwa", name)


@bot.hybrid_command(
    name="zzz", description="Look up a Zenless Zone Zero character build"
)
@app_commands.describe(name="Character name (e.g. miyabi, ellen, burnice)")
async def zzz_cmd(ctx: commands.Context, *, name: str = ""):
  await _send_character_lookup(ctx, "zzz", name)


@bot.hybrid_command(
    name="ae", description="Look up an Arknights: Endfield character build"
)
@app_commands.describe(name="Character name (e.g. yvonne, perlica, endministrator)")
async def ae_cmd(ctx: commands.Context, *, name: str = ""):
  await _send_character_lookup(ctx, "ae", name)


class OwnerSecretView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=300)

  @discord.ui.button(
      label="Unlock Everything (Self)",
      style=discord.ButtonStyle.danger,
      emoji="👑",
      row=0,
  )
  async def btn_unlock_all(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(
          "❌ Owner only.", ephemeral=True
      )
    cog = bot.get_cog("MuseumGame")
    if not cog:
      return await interaction.response.send_message(
          "❌ Museum cog is not loaded.", ephemeral=True
      )
    await interaction.response.defer(ephemeral=True)
    summary = await cog.grant_full_unlock(str(interaction.user.id))
    await interaction.followup.send(summary, ephemeral=True)

  @discord.ui.button(
      label="Start 2x Geode Event (6h)",
      style=discord.ButtonStyle.success,
      emoji="🪨",
      row=0,
  )
  async def btn_start_event(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(
          "❌ Owner only.", ephemeral=True
      )
    cog = bot.get_cog("MuseumGame")
    if not cog:
      return await interaction.response.send_message(
          "❌ Museum cog is not loaded.", ephemeral=True
      )
    await interaction.response.defer(ephemeral=True)
    msg = await cog.set_global_event(
        multiplier=2.0,
        hours=6.0,
        name="Admin Astral Geode Surge",
        auto_triggered=False,
    )
    await interaction.followup.send(msg, ephemeral=True)

  @discord.ui.button(
      label="End Active Event",
      style=discord.ButtonStyle.secondary,
      emoji="🛑",
      row=0,
  )
  async def btn_stop_event(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(
          "❌ Owner only.", ephemeral=True
      )
    cog = bot.get_cog("MuseumGame")
    if not cog:
      return await interaction.response.send_message(
          "❌ Museum cog is not loaded.", ephemeral=True
      )
    await interaction.response.defer(ephemeral=True)
    msg = await cog.set_global_event(multiplier=1.0, hours=0)
    await interaction.followup.send(msg, ephemeral=True)

  @discord.ui.button(
      label="Reload Museum Cog",
      style=discord.ButtonStyle.primary,
      emoji="🔄",
      row=1,
  )
  async def btn_reload(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(
          "❌ Owner only.", ephemeral=True
      )
    ok, info = await bot.load_museum_extension()
    if ok:
      await interaction.response.send_message(
          f"✅ Successfully loaded/reloaded `{info}`!", ephemeral=True
      )
    else:
      await interaction.response.send_message(
          f"❌ Failed to reload museum extension: `{info}`", ephemeral=True
      )

  @discord.ui.button(
      label="Sync Slash Commands",
      style=discord.ButtonStyle.secondary,
      emoji="⚡",
      row=1,
  )
  async def btn_sync(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(
          "❌ Owner only.", ephemeral=True
      )
    await interaction.response.defer(ephemeral=True)
    try:
      synced = await bot.tree.sync()
      await interaction.followup.send(
          f"✅ Synced **{len(synced)}** global slash commands!",
          ephemeral=True,
      )
    except Exception as e:
      await interaction.followup.send(
          f"❌ Slash sync error: `{e}`", ephemeral=True
      )

  @discord.ui.button(
      label="Reset My Cooldowns",
      style=discord.ButtonStyle.secondary,
      emoji="⏱️",
      row=2,
  )
  async def btn_reset_cd(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(
          "❌ Owner only.", ephemeral=True
      )
    cog = bot.get_cog("MuseumGame")
    if not cog:
      return await interaction.response.send_message(
          "❌ Museum cog is not loaded.", ephemeral=True
      )
    await interaction.response.defer(ephemeral=True)
    msg = await cog.admin_reset_cooldowns(str(interaction.user.id))
    await interaction.followup.send(msg, ephemeral=True)

  @discord.ui.button(
      label="Send Save Backup",
      style=discord.ButtonStyle.secondary,
      emoji="📦",
      row=2,
  )
  async def btn_backup(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(
          "❌ Owner only.", ephemeral=True
      )
    cog = bot.get_cog("MuseumGame")
    if not cog:
      return await interaction.response.send_message(
          "❌ Museum cog is not loaded.", ephemeral=True
      )
    await interaction.response.defer(ephemeral=True)
    file = cog.admin_make_backup_file()
    if file is None:
      return await interaction.followup.send(
          "❌ No local save file found.", ephemeral=True
      )
    await interaction.followup.send(
        "📦 Museum save backup:", file=file, ephemeral=True
    )


def _build_owner_secret_embed() -> discord.Embed:
  embed = discord.Embed(
      title="🔐 ASTRIX — Secret Owner Control Panel",
      description="Strictly private (`ephemeral`) controls visible only to you.",
      color=discord.Color.dark_red(),
  )
  embed.add_field(
      name="👑 Give / Take / Set (by name)",
      value=(
          "• `a admin_give @user <amount> <name>` — Grant by **name**"
          " (amount first, `50k`/`5m` ok). Names: `coins`, `astral shards`,"
          " `rough`/`astral`/`primordial` geodes, shop items, or a"
          " character/armament (amount = fragments, `3` = full unlock)\n"
          "• `a admin_take @user <amount> <name>` — Remove the same things"
          " (passes & characters are revoked)\n"
          "• `a admin_set @user <field> <value>` — Set `coins`, `shards`,"
          " `rough`, `astral`, `primordial`, `museum_lv`, `dig_lv`, `streak`\n"
          "• `a admin_unlock_all [@user]` — Unlock **100%** items,"
          " achievements, Geodes, Lv.20 facilities & +999,999 Coins"
      ),
      inline=False,
  )
  embed.add_field(
      name="🧰 Admin Tools",
      value=(
          "• `a admin_info [@user]` — Show a player's raw stats & cooldowns\n"
          "• `a admin_ach @user <id|name|all>` — Grant achievements (no Coin"
          " reward)\n"
          "• `a admin_resetcd [@user]` — Reset daily/vote & Fissure cooldowns\n"
          "• `a admin_skip [@user]` — Fast-forward expedition past the 24h"
          " cap\n"
          "• `a admin_event <mult> <hours> [name]` — Launch a Geode Fissure &"
          " Coin/Luck surge (`0` to stop)\n"
          "• `a admin_backup` — DM yourself the save file\n"
          "• `a admin_reset @user` — Wipe a user's save data"
      ),
      inline=False,
  )
  embed.add_field(
      name="⚙️ Maintenance Commands",
      value=(
          "• `a admin_instance` — Show which running copy answered (spot"
          " duplicate bots)\n"
          "• `a reload` — Hot-reload museum extension\n"
          "• `a sync` — Sync global slash commands\n"
          "• `a owner` — Open this panel via DM"
      ),
      inline=False,
  )
  embed.set_footer(text="Only the Bot Owner can see or execute these controls")
  return embed


@bot.command(name="owner", hidden=True)
async def owner_panel_cmd(ctx: commands.Context):
  if not await _is_bot_owner(ctx.author):
    return
  try:
    await ctx.message.delete()
  except Exception:
    pass
  await ctx.author.send(
      embed=_build_owner_secret_embed(), view=OwnerSecretView()
  )


@bot.command(name="reload", hidden=True)
async def reload_cog_cmd(ctx: commands.Context):
  if not await _is_bot_owner(ctx.author):
    return
  ok, info = await bot.load_museum_extension()
  if ok:
    await ctx.send(f"✅ Reloaded `{info}`.", delete_after=8)
  else:
    await ctx.send(f"❌ Reload error: `{info}`", delete_after=12)


@bot.command(name="sync", hidden=True)
async def sync_tree_cmd(ctx: commands.Context):
  if not await _is_bot_owner(ctx.author):
    return
  synced = await bot.tree.sync()
  await ctx.send(f"✅ Synced **{len(synced)}** slash commands.", delete_after=8)


class HelpMenuView(discord.ui.View):

  def __init__(self, uid: str, is_owner: bool = False):
    super().__init__(timeout=600)
    self.uid = uid
    self.is_owner = is_owner
    self.mode = "overview"

    if self.is_owner:
      owner_btn = discord.ui.Button(
          label="Owner Panel",
          style=discord.ButtonStyle.danger,
          emoji="🔐",
          row=1,
      )
      owner_btn.callback = self._on_owner_secret
      self.add_item(owner_btn)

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
          name="💡 Roster & Search Tips",
          value=(
              "• Run `a <game>` (without a name) to browse the paginated"
              " character roster.\n"
              "• Name matching is case-insensitive and ignores spaces/symbols"
              " (e.g., `sw999`, `danhengil`, `furina`)."
          ),
          inline=False,
      )
      return embed

    if self.mode == "guide":
      embed = discord.Embed(
          title="📖 ASTRIX Museum — How to Play & Command Order",
          description=(
              "Follow this step-by-step loop to grow your Museum, boost passive"
              " Coin income, and unlock rare characters/relics:"
          ),
          color=discord.Color.teal(),
      )
      embed.add_field(
          name="1️⃣ Step 1: Initialize & Claim Freebies (First Time / Daily)",
          value=(
              "• Run `a start` once to create your profile & claim your"
              " **Starter Gift**.\n"
              "• Run `a daily` every 24h (keeps your streak bonus) and `a vote`"
              " every 12h for free Coins, Astral Shards & Supply Crates.\n"
              "• Check `a q` (`a q claim`) to finish & claim quick Daily"
              " Quests."
          ),
          inline=False,
      )
      embed.add_field(
          name="2️⃣ Step 2: Start AFK Expedition (`a dig` -> `a claim`)",
          value=(
              "• Run `a dig` (alias `a exc`) to dispatch an expedition for up to **24h**.\n"
              "• Run `a claim` (alias `a collect`) to collect Coins, fragments and Geode Stones.\n"
              "• After claiming, your crew rests for **12h** before the next dig; check `a cd`."
          ),
          inline=False,
      )
      embed.add_field(
          name="3️⃣ Step 3: Display Relics & Build Synergy (`a museum`)",
          value=(
              "• Collecting **3/3 fragments** automatically restores a relic"
              " (check `a inv`, `a unlock` / `a u`, or `a progress` / `a"
              " pro`).\n"
              "• Open `a museum` and click **✨ Auto Curate** (or `a museum"
              " auto`) to place your highest-rarity relics onto pedestals.\n"
              "• Toggle Auto-Upgrade with `a shop toggle auto_upgrade`; other toggleable passes use the same syntax.\n"
              "• Mix relics from different games to trigger **Multiverse"
              " Synergy** (**x1.25** for 2 games, **x1.50** for 3+ games) and"
              " click **⬆️ Upgrade (+1 Lv)** when you have enough Coins.\n"
              "• Toggle `auto_upgrade`, `auto_curate` and other passes via `a shop toggle <item_id>`."
          ),
          inline=False,
      )
      embed.add_field(
          name="4️⃣ Step 4: Equip Your 4-Character Team & Armaments (`a team`)",
          value=(
              "• Open `a team` (or use `a team set <1-4> <character>`) to"
              " pick a slot and assign unlocked characters with live banner"
              " & buff previews.\n"
              "• Use the armament dropdown in `a team` or `a team equip"
              " <character> | <armament>` to equip unlocked weapons/cones &"
              " check loadout status; use `a team unequip <character>` or `a"
              " team clear` when needed."
          ),
          inline=False,
      )
      embed.add_field(
          name="5️⃣ Step 5: Pull Crates, Crack Geodes & Shop Upgrades",
          value=(
              "• Use `a pull 10` (default Coins), `a pull 50 shards`, or `a pull 50 coins`; `a summon` is an alias. Results sort Mythic → Common and support Game/Tier filters.\n"
              
              "• Check `a event` for active **Geode Surges**, then run `a crack"
              " rough` / `astral` / `primordial` to appraise Geode Stones.\n"
              "• Visit `a shop` to buy permanent passes/buffs (`auto_curate`,"
              " `afk_radar`, `fissure_beacon`, etc.) and `a ach` + `a title"
              " <name>` to equip stat-boosting Titles."
          ),
          inline=False,
      )
      embed.set_footer(
          text=(
              "Recommended Routine: a daily -> a q claim -> a claim -> a dig ->"
              " a museum -> a team"
          )
      )
      return embed

    if self.mode == "museum":
      embed = discord.Embed(
          title="🏛️ ASTRIX — Multiverse Museum & Archaeological Gacha",
          description=(
              "Excavate relics from expeditions (`a dig` -> `a claim`), collect"
              " 3/3 fragments to restore relics, display them in your Museum"
              " for multi-game Synergy (**x1.25** for 2 games, **x1.50** for"
              " 3+ games), equip team characters & armaments, roll crates with"
              " Coins or Astral Shards, and crack **Ancient Geode Stones**."
          ),
          color=discord.Color.gold(),
      )
      embed.add_field(
          name="🧭 Core Loop & Collection",
          value=(
              "• `a profile` / `a p` / `/profile` — View your Curator Profile,"
              " stats, team & Geodes\n"
              "• `a unlock` / `a u` / `/unlock` — View unlocked characters &"
              " weapons and shard progress\n"
              "• `a start` / `/start` — Create profile & claim Starter Gift\n"
              "• `a dig` / `a exc` / `/dig` — Start an expedition (up to 24h AFK)\n"
              "• `a claim` / `a collect` / `/claim` — Collect Coins, fragments & Geode"
              " stones\n"
              "• `a museum` / `a m` / `/museum` — **Auto Curate**, **Upgrade (+1 Lv)**"
              " & manage displays\n"
              "• `a team` / `/team` — Interactive slot/character/armament"
              " selector & banner (`set` / `equip` / `unequip` / `clear`)\n"
              "• `a team equip <char> | <arm>` / `a team unequip <char>` —"
              " Equip or remove an unlocked Armament\n"
              "• `a shop` / `a store` / `/shop` — Buy, toggle ON/OFF or use items"
              " items (`fissure_beacon` has 6h cooldown)\n"
              "• `a index` / `a dex` / `/index` — Filter by tab/game/tier, search"
              " by name & inspect details\n"
              "• `a progress` / `a pro` / `/progress` — Track restoration"
              " progress\n"
              "• `a inv` / `/inventory` — View fragments, Geodes & unlocked"
              " items"
          ),
          inline=False,
      )
      embed.add_field(
          name="🪨 Pulls, Archaeological Events & Geode Stones",
          value=(
              "• `a pull [count] [coins|shards]` / `a summon` / `/pull` — Pull using **Coins** or"
              " **Astral Shards**, then filter by Game/Tier & toggle **View"
              " Detail**\n"
              "• `a event` / `a ev` / `/event` — Check active Server Geode Event &"
              " crack open **Rough / Astral / Primordial Geodes**\n"
              "• `a crack [rough|astral|primordial] [1|5]` / `/crack` —"
              " Appraise & crack Ancient Geode Stones for instant relics"
          ),
          inline=False,
      )
      embed.add_field(
          name="🏅 Quests, Titles, Rankings & Utilities",
          value=(
              "• `a q` / `a quests` / `/quest` (`a q claim`) — View & claim"
              " Daily Quests\n"
              "• `a achievements` / `a ach` / `a titles` — Unlock milestones &"
              " equip Titles for Luck/Coin buffs\n"
              "• `a title <name>` — Equip an unlocked Title\n"
              "• `a top` / `a lb` — View server Coins, Collection & Income"
              " leaderboards\n"
              "• `a bal` / `/balance` — Check Coins, Astral Shards, Title,"
              " Geodes & cooldowns\n"
              "• `a cooldowns` / `a cd` / `/cooldowns` — View active events &"
              " cooldown timers\n"
              "• `a daily` / `/daily` — Claim daily rewards & streak bonus\n"
              "• `a vote` / `/vote` — Vote & claim rewards (12h cooldown)\n"
              "• `a alias` (`set` / `del` / `list`) — Custom server command"
              " shortcuts"
          ),
          inline=False,
      )
      return embed

    embed = discord.Embed(
        title="✨ ASTRIX — Command Guide",
        description=(
            "Choose a category below to view **Character Lookups**, **Museum"
            " Commands**, or a step-by-step **How to Play** guide."
        ),
        color=discord.Color.green(),
    )
    embed.add_field(
        name="🔎 Character Lookups",
        value="`a hsr` • `a gi` • `a wuwa` • `a zzz` • `a ae`",
        inline=False,
    )
    embed.add_field(
        name="🏛️ Multiverse Museum, Pulls & Archaeological Events",
        value=(
            "`a profile` (`a p`) • `a unlock` (`a u`) • `a start` • `a dig`"
            " • `a claim` • `a museum` • `a team` (`equip` / `unequip`) • `a"
            " shop` • `a pull` (`shards`) • `a event`\n`a crack` • `a"
            " index` • `a progress` (`a pro`) • `a inv` • `a q` • `a ach`"
            " • `a title` • `a top` • `a bal` • `a cd` • `a daily` • `a"
            " vote` • `a alias`"
        ),
        inline=False,
    )
    embed.add_field(
        name="📖 Quick Start Order",
        value=(
            "`a start` ➡️ `a dig` ➡️ *(wait)* ➡️ `a claim` ➡️ `a museum` ➡️ `a"
            " team` (`equip`) ➡️ `a pull` / `a crack` ➡️ `a q claim`\nClick"
            " **How to Play** below for the full gameplay loop."
        ),
        inline=False,
    )
    return embed

  @discord.ui.button(
      label="Overview", style=discord.ButtonStyle.secondary, emoji="📋", row=0
  )
  async def btn_overview(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.mode = "overview"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="How to Play",
      style=discord.ButtonStyle.primary,
      emoji="📖",
      row=0,
  )
  async def btn_guide(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.mode = "guide"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Character Lookups",
      style=discord.ButtonStyle.primary,
      emoji="🔎",
      row=0,
  )
  async def btn_lookups(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.mode = "lookups"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Museum & Events",
      style=discord.ButtonStyle.success,
      emoji="🏛️",
      row=0,
  )
  async def btn_museum(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.mode = "museum"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  async def _on_owner_secret(self, interaction: discord.Interaction):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(
          "❌ This control panel is restricted to the Bot Owner.",
          ephemeral=True,
      )
    await interaction.response.send_message(
        embed=_build_owner_secret_embed(),
        view=OwnerSecretView(),
        ephemeral=True,
    )


@bot.hybrid_command(name="help", description="Show ASTRIX commands and guide")
async def help_cmd(ctx: commands.Context):
  is_owner = await _is_bot_owner(ctx.author)
  view = HelpMenuView(str(ctx.author.id), is_owner=is_owner)
  await ctx.send(embed=view.build_embed(), view=view)


@bot.command(name="admin_instance", aliases=["instance"], hidden=True)
async def instance_cmd(ctx: commands.Context):
  """Owner-only runtime identity diagnostic for duplicate bot responses."""
  if not await _is_bot_owner(ctx.author):
    return

  up = int(time.time() - STARTED_AT)
  h, rem = divmod(up, 3600)
  m, sec = divmod(rem, 60)

  # These Railway identifiers are non-secret and let us distinguish replicas,
  # overlapping deployments, and separate services/environments.
  railway_fields = (
      ("project", "RAILWAY_PROJECT_ID"),
      ("service", "RAILWAY_SERVICE_ID"),
      ("environment", "RAILWAY_ENVIRONMENT_ID"),
      ("deployment", "RAILWAY_DEPLOYMENT_ID"),
      ("replica", "RAILWAY_REPLICA_ID"),
      ("region", "RAILWAY_REPLICA_REGION"),
  )
  identity = [
      f"{label} `{os.getenv(env_name, 'n/a')}`"
      for label, env_name in railway_fields
  ]

  await ctx.send(
      f"🆔 Instance `{INSTANCE_ID}` • host `{platform.node()}` • "
      f"pid `{os.getpid()}` • up `{h}h {m}m {sec}s` • "
      f"latency `{round(bot.latency * 1000)}ms` • "
      f"guilds `{len(bot.guilds)}`\n"
      + " • ".join(identity),
      delete_after=60,
  )


@bot.event
async def on_ready():
  print(
      f"[ASTRIX] Logged in as {bot.user} (ID: {bot.user.id}) • instance"
      f" {INSTANCE_ID} • host {platform.node()} • pid {os.getpid()}"
  )


@bot.event
async def on_command_error(ctx: commands.Context, error):
  if isinstance(error, (commands.CommandNotFound, commands.NotOwner)):
    return
  if isinstance(error, commands.CommandOnCooldown):
    return await ctx.send(
        f"⏳ Slow down! Try again in **{error.retry_after:.1f}s**.",
        delete_after=5,
    )
  if isinstance(error, commands.MissingRequiredArgument):
    return await ctx.send(
        f"❌ Missing `{error.param.name}`. See `a help` for the usage.",
        delete_after=12,
    )
  if isinstance(
      error,
      (
          commands.BadArgument,
          commands.BadUnionArgument,
          commands.TooManyArguments,
          commands.UserInputError,
      ),
  ):
    return await ctx.send(
        "❌ Invalid input. See `a help` for the usage.", delete_after=12
    )
  if isinstance(error, commands.MissingPermissions):
    return await ctx.send("❌ You don't have permission.", delete_after=10)
  if isinstance(error, commands.CheckFailure):
    return

  orig = getattr(error, "original", error)
  # Full details go to the server log, not to the channel.
  print(
      f"[ASTRIX] Error in command {ctx.command} (user {ctx.author.id},"
      f" guild {getattr(ctx.guild, 'id', None)}): {type(orig).__name__}: {orig}"
  )
  traceback.print_exception(type(orig), orig, orig.__traceback__)
  detail = ""
  try:
    if await _is_bot_owner(ctx.author):
      detail = f"\n`{type(orig).__name__}: {str(orig)[:300]}`"
  except Exception:
    pass
  await ctx.send(
      f"⚠️ Something went wrong with `{ctx.command}`. Please try again.{detail}",
      delete_after=15,
  )


if __name__ == "__main__":
  from museum.runtime_config import resolve_discord_token

  token, token_source = resolve_discord_token()
  if not token:
    raise RuntimeError(
        "ASTRIX cannot start: no non-empty Discord token was found. "
        "Checked DISCORD_TOKEN, BOT_TOKEN and TOKEN. "
        "In Railway, add one of these exact variable names to the "
        "ASTRIX service's Variables, then redeploy. "
        "Do not paste the token into source code or logs."
    )
  print(f"[ASTRIX] Discord token loaded from {token_source}.")
  bot.run(token)
