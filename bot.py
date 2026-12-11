import asyncio
import contextvars
import difflib
import importlib
import os
import platform
import re
import secrets
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands, tasks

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
      "museum.i18n",
      "museum.pity",
      "museum.economy",
      "museum.abilities",
      "museum.automation",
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


class AstrixContext(commands.Context):
  """Localize command responses using the invoking player's offline catalog."""

  async def send(self, content=None, **kwargs):
    language = "en"
    try:
      cog = self.cog or self.bot.get_cog("MuseumGame")
      if cog is not None and hasattr(cog, "_load_saves"):
        data = cog._load_saves()
        player = cog._get_player(str(self.author.id), data)
        from museum.i18n import normalize_language, ui_text, localize_embed, localize_view
        language = normalize_language(player.get("language"))
        if isinstance(content, str):
          content = ui_text(language, content)
        elif isinstance(kwargs.get("content"), str):
          kwargs["content"] = ui_text(language, kwargs["content"])
        if kwargs.get("embed") is not None:
          kwargs["embed"] = localize_embed(kwargs["embed"], language)
        if kwargs.get("embeds"):
          kwargs["embeds"] = [localize_embed(item, language) for item in kwargs["embeds"]]
        if kwargs.get("view") is not None:
          kwargs["view"] = localize_view(kwargs["view"], language)
    except Exception as exc:
      print(f"[ASTRIX] Response localization fallback: {type(exc).__name__}: {exc}")
    return await super().send(content=content, **kwargs)


_ASTRIX_ACTIVE_LOCALE = contextvars.ContextVar("astrix_active_locale", default=None)


def _astrix_locale_for(user_id):
  try:
    cog = bot.get_cog("MuseumGame")
    if cog is None:
      return "en"
    data = cog._load_saves()
    player = cog._get_player(str(user_id), data)
    from museum.i18n import normalize_language
    return normalize_language(player.get("language"))
  except Exception as exc:
    print(f"[ASTRIX] Could not resolve player locale: {type(exc).__name__}: {exc}")
    return "en"


def _astrix_localize_payload(language, args, kwargs):
  try:
    # Always pass through localization, including English, so a view or embed
    # previously rendered in another locale can be restored to its source copy.
    from museum.i18n import ui_text, localize_embed, localize_view, localize_modal
    args = list(args)
    if args and isinstance(args[0], str):
      args[0] = ui_text(language, args[0])
    if isinstance(kwargs.get("content"), str):
      kwargs["content"] = ui_text(language, kwargs["content"])
    if kwargs.get("embed") is not None:
      kwargs["embed"] = localize_embed(kwargs["embed"], language)
    if kwargs.get("embeds"):
      kwargs["embeds"] = [localize_embed(item, language) for item in kwargs["embeds"]]
    if kwargs.get("view") is not None:
      kwargs["view"] = localize_view(kwargs["view"], language)
    return tuple(args), kwargs
  except Exception as exc:
    print(f"[ASTRIX] Payload localization fallback: {type(exc).__name__}: {exc}")
    return args, kwargs


def _install_interaction_localization():
  """Apply saved player locale to all Discord component response/update paths."""
  response_cls = discord.InteractionResponse
  if getattr(response_cls, "_astrix_i18n_installed", False):
    return

  original_send_message = response_cls.send_message
  async def _send_message(self, *args, **kwargs):
    language = _astrix_locale_for(self._parent.user.id)
    args, kwargs = _astrix_localize_payload(language, args, kwargs)
    return await original_send_message(self, *args, **kwargs)
  response_cls.send_message = _send_message

  original_edit_message = response_cls.edit_message
  async def _edit_message(self, *args, **kwargs):
    language = _astrix_locale_for(self._parent.user.id)
    args, kwargs = _astrix_localize_payload(language, args, kwargs)
    return await original_edit_message(self, *args, **kwargs)
  response_cls.edit_message = _edit_message

  original_send_modal = response_cls.send_modal
  async def _send_modal(self, modal, *args, **kwargs):
    language = _astrix_locale_for(self._parent.user.id)
    try:
      from museum.i18n import localize_modal
      modal = localize_modal(modal, language)
    except Exception as exc:
      print(f"[ASTRIX] Modal localization fallback: {type(exc).__name__}: {exc}")
    return await original_send_modal(self, modal, *args, **kwargs)
  response_cls.send_modal = _send_modal

  interaction_cls = discord.Interaction
  original_edit_original = interaction_cls.edit_original_response
  async def _edit_original_response(self, *args, **kwargs):
    language = _astrix_locale_for(self.user.id)
    args, kwargs = _astrix_localize_payload(language, args, kwargs)
    return await original_edit_original(self, *args, **kwargs)
  interaction_cls.edit_original_response = _edit_original_response

  # View callbacks often edit their source Message directly or send via the
  # interaction follow-up Webhook after defer(). Carry the invoking user's
  # locale through the whole callback using a ContextVar, safe across tasks.
  view_cls = discord.ui.View
  original_scheduled_task = view_cls._scheduled_task
  async def _scheduled_task(self, item, interaction, *args, **kwargs):
    locale = _astrix_locale_for(interaction.user.id)
    token = _ASTRIX_ACTIVE_LOCALE.set(locale)
    try:
      return await original_scheduled_task(self, item, interaction, *args, **kwargs)
    finally:
      _ASTRIX_ACTIVE_LOCALE.reset(token)
  view_cls._scheduled_task = _scheduled_task

  # Modal submissions are a separate Discord callback path from View buttons.
  modal_cls = discord.ui.Modal
  original_modal_task = modal_cls._scheduled_task
  async def _modal_scheduled_task(self, interaction, *args, **kwargs):
    locale = _astrix_locale_for(interaction.user.id)
    token = _ASTRIX_ACTIVE_LOCALE.set(locale)
    try:
      return await original_modal_task(self, interaction, *args, **kwargs)
    finally:
      _ASTRIX_ACTIVE_LOCALE.reset(token)
  modal_cls._scheduled_task = _modal_scheduled_task

  message_cls = discord.Message
  original_message_edit = message_cls.edit
  async def _message_edit(self, *args, **kwargs):
    language = _ASTRIX_ACTIVE_LOCALE.get()
    args, kwargs = _astrix_localize_payload(language, args, kwargs)
    return await original_message_edit(self, *args, **kwargs)
  message_cls.edit = _message_edit

  webhook_cls = discord.Webhook
  original_webhook_send = webhook_cls.send
  async def _webhook_send(self, *args, **kwargs):
    language = _ASTRIX_ACTIVE_LOCALE.get()
    args, kwargs = _astrix_localize_payload(language, args, kwargs)
    return await original_webhook_send(self, *args, **kwargs)
  webhook_cls.send = _webhook_send

  response_cls._astrix_i18n_installed = True


class AstrixBot(commands.Bot):

  def __init__(self):
    super().__init__(
        command_prefix=commands.when_mentioned_or("a ", "A "),
        context=AstrixContext,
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
    _install_interaction_localization()
    await _start_web_server()
    await self.load_museum_extension()
    try:
      synced = await self.tree.sync()
      print(f"[ASTRIX] Synced {len(synced)} slash commands.")
    except Exception as e:
      print(f"[ASTRIX] Slash sync warning: {e}")


bot = AstrixBot()
_feedback_lock = asyncio.Lock()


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

async def _is_bot_owner(user: discord.abc.User) -> bool:
  return await bot.is_owner(user)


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
ROSTER_PER_PAGE = 20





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


class RosterSearchModal(discord.ui.Modal):
  """A low-friction, typo-tolerant search for long character rosters."""

  def __init__(self, roster_view):
    super().__init__(title="Find a character", timeout=180)
    self.roster_view = roster_view
    self.query = discord.ui.TextInput(
        label="Character name or part of a name",
        placeholder="e.g. silver wolf, ach, firefly…",
        min_length=1,
        max_length=64,
        required=True,
    )
    self.add_item(self.query)

  async def on_submit(self, interaction: discord.Interaction):
    view = self.roster_view
    if str(interaction.user.id) != view.uid:
      return await interaction.response.send_message(
          "Please run the roster command yourself to search your list.",
          ephemeral=True,
      )
    raw = str(self.query.value or "").strip()
    key = _normalize_key(raw)
    exact = [name for name in view.all_stems if _normalize_key(name) == key]
    partial = [
        name for name in view.all_stems
        if key and key in _normalize_key(name)
    ]
    matches = exact or partial
    if not matches and key:
      # Fuzzy suggestions help when a name is misspelled or hard to remember.
      ranked = difflib.get_close_matches(
          key,
          [_normalize_key(name) for name in view.all_stems],
          n=8,
          cutoff=0.42,
      )
      ranked_keys = set(ranked)
      matches = [
          name for name in view.all_stems
          if _normalize_key(name) in ranked_keys
      ]
    view.stems = matches
    view.search_query = raw
    view.page = 0
    view._sync_buttons()
    await interaction.response.edit_message(embed=view.build_embed(), view=view)


class RosterPaginatorView(discord.ui.View):

  def __init__(self, uid: str, game_code: str, stems: list[str]):
    super().__init__(timeout=600)
    self.uid = uid
    self.game_code = game_code
    self.game_title = GAME_FOLDERS[game_code]
    self.all_stems = list(stems)
    self.stems = list(stems)
    self.search_query = ""
    self.per_page = ROSTER_PER_PAGE
    self.page = 0
    self.total_pages = 1
    self._sync_buttons()

  def _sync_buttons(self):
    self.total_pages = max(1, (len(self.stems) + self.per_page - 1) // self.per_page)
    self.page = min(self.page, self.total_pages - 1)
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
        else (
            f"No close matches for **{self.search_query}**. Try a shorter name."
            if self.search_query
            else f"No character cards found in `{self.game_code}/`."
        )
    )
    embed = discord.Embed(
        title=f"📊 {self.game_title} — Character Roster",
        description=(
            f"Use `a {self.game_code} <name>` or press **Search** to find a character.\n"
            + (f"Search: **{self.search_query}** · " if self.search_query else "")
            + (f"Showing **{start + 1}–{min(end, len(self.stems))}** of **{len(self.stems)}**"
               if self.stems else "No close matches. Try a shorter name or spelling.")
            + f" • Page **`{self.page + 1}/{self.total_pages}`**"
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
      label="Search",
      style=discord.ButtonStyle.primary,
      custom_id="roster_search",
      row=1,
  )
  async def on_search(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await interaction.response.send_modal(RosterSearchModal(self))

  @discord.ui.button(
      label="Clear search",
      style=discord.ButtonStyle.secondary,
      custom_id="roster_clear_search",
      row=1,
  )
  async def on_clear_search(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.stems = list(self.all_stems)
    self.search_query = ""
    self.page = 0
    self._sync_buttons()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Previous",
      style=discord.ButtonStyle.secondary,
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
    if not suggestions:
      close_keys = set(difflib.get_close_matches(
          _normalize_key(clean_query),
          [_normalize_key(stem) for stem, _ in files],
          n=8,
          cutoff=0.42,
      ))
      suggestions = [
          stem for stem, _ in files
          if _normalize_key(stem) in close_keys
      ][:8]
    hint = (
        f"\nDid you mean: {', '.join(f'`{s}`' for s in suggestions)}?"
        if suggestions
        else f"\nRun `a {game_code}` and press Search to browse the roster."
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


@bot.command(name="owner", aliases=["ownerpanel"], hidden=True)
async def owner_panel_cmd(ctx: commands.Context):
  """Open the private owner panel from either a server channel or DM."""
  if not await _is_bot_owner(ctx.author):
    return await ctx.reply(
        "❌ Owner access denied. Check that Railway's OWNER_ID matches your Discord user ID.",
        mention_author=False,
        delete_after=15,
    )
  try:
    from museum.i18n import localize_embed, localize_view
    owner_locale = _astrix_locale_for(ctx.author.id)
    owner_view = localize_view(OwnerSecretView(), owner_locale)
    owner_embed = localize_embed(_build_owner_secret_embed(), owner_locale)
    await ctx.author.send(embed=owner_embed, view=owner_view)
  except discord.Forbidden:
    return await ctx.reply(
        "❌ I can't DM you. Enable direct messages from server members, then run `a owner` again.",
        mention_author=False,
        delete_after=15,
    )
  try:
    await ctx.message.delete()
  except (discord.Forbidden, discord.HTTPException):
    pass
  if ctx.guild is not None:
    try:
      await ctx.send("📬 Owner panel sent to your DMs.", delete_after=8)
    except discord.HTTPException:
      pass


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


def _feedback_category(raw: str) -> str | None:
  key = re.sub(r"[^a-z]", "", (raw or "").lower())
  aliases = {
      "featurerequest": "Feature Request", "feature": "Feature Request",
      "suggestion": "Feature Request", "balancechange": "Balance Change",
      "balance": "Balance Change", "bugreport": "Bug Report",
      "bug": "Bug Report", "uiux": "UI/UX", "ux": "UI/UX",
      "ui": "UI/UX", "other": "Other",
  }
  return aliases.get(key)


def _feedback_normalize(value: str) -> str:
  return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def _feedback_find_duplicate(records: list[dict], category: str, title: str, details: str) -> dict | None:
  title_key = _feedback_normalize(title)
  body_key = _feedback_normalize(title + " " + details)
  for record in reversed(records):
    if not isinstance(record, dict) or record.get("category") != category or record.get("duplicate_of"):
      continue
    old_title = _feedback_normalize(str(record.get("title") or ""))
    old_body = _feedback_normalize(str(record.get("title") or "") + " " + str(record.get("details") or ""))
    title_ratio = difflib.SequenceMatcher(None, title_key, old_title).ratio()
    body_ratio = difflib.SequenceMatcher(None, body_key, old_body).ratio()
    if (len(title_key) >= 12 and title_ratio >= 0.90) or body_ratio >= 0.94:
      return record
  return None


def _parse_feedback_time(value) -> datetime | None:
  if not value:
    return None
  try:
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
  except (TypeError, ValueError):
    return None


class SuggestionModal(discord.ui.Modal):
  def __init__(self, source_url: str | None = None):
    super().__init__(title="ASTRIX • Suggestions & Feedback", timeout=300)
    self.source_url = source_url
    self.category = discord.ui.TextInput(
        label="Category",
        placeholder="Feature Request / Balance Change / Bug Report / UI/UX / Other",
        max_length=32,
    )
    self.title_input = discord.ui.TextInput(
        label="Short title", placeholder="A clear one-line summary", max_length=90
    )
    self.details = discord.ui.TextInput(
        label="Describe your idea or issue",
        style=discord.TextStyle.paragraph,
        placeholder="What should change? Why would it improve ASTRIX?",
        max_length=1500,
    )
    self.game = discord.ui.TextInput(
        label="Related game or feature (optional)",
        placeholder="e.g. Museum, Team, HSR, Pull system",
        required=False,
        max_length=60,
    )
    for item in (self.category, self.title_input, self.details, self.game):
      self.add_item(item)

  async def on_submit(self, interaction: discord.Interaction):
    category = _feedback_category(self.category.value)
    if category is None:
      return await interaction.response.send_message(
          "Please use: Feature Request, Balance Change, Bug Report, UI/UX, or Other.",
          ephemeral=True,
      )
    title = " ".join(self.title_input.value.split())
    details = self.details.value.strip()
    if len(title) < 4 or len(details) < 12:
      return await interaction.response.send_message(
          "Please provide a title (at least 4 characters) and more detail (at least 12 characters).",
          ephemeral=True,
      )

    await interaction.response.defer(ephemeral=True, thinking=True)
    async with _feedback_lock:
      cog = bot.get_cog("MuseumGame")
      if cog is None:
        return await interaction.followup.send(
            "The feedback system is temporarily unavailable. Please try again later.",
            ephemeral=True,
        )
      data = cog._load_saves()
      records = data.get("_suggestions", [])
      if not isinstance(records, list):
        records = []
      now = datetime.now(timezone.utc)
      recent = []
      for item in records[-30:]:
        created = _parse_feedback_time(item.get("created_at")) if isinstance(item, dict) else None
        if (isinstance(item, dict) and str(item.get("user_id")) == str(interaction.user.id)
            and created is not None and (now - created).total_seconds() < 120):
          recent.append(item)
      if recent:
        return await interaction.followup.send(
            "Please wait two minutes before submitting another suggestion.",
            ephemeral=True,
        )

      duplicate = _feedback_find_duplicate(records, category, title, details)
      suggestion_id = secrets.token_hex(3).upper()
      record = {
          "id": suggestion_id,
          "category": category,
          "title": title,
          "details": details,
          "game": self.game.value.strip(),
          "user_id": str(interaction.user.id),
          "username": str(interaction.user),
          "guild_id": str(interaction.guild_id) if interaction.guild_id else None,
          "channel_id": str(interaction.channel_id) if interaction.channel_id else None,
          "source_url": self.source_url,
          "created_at": now.isoformat(),
          "status": "open",
          "duplicate_of": duplicate.get("id") if duplicate else None,
      }
      records.append(record)
      if duplicate:
        duplicate["duplicate_count"] = int(duplicate.get("duplicate_count", 0)) + 1
      data["_suggestions"] = records[-1500:]
      await cog._save_data(data)

    if duplicate:
      confirmation = (
          f"Thanks! Your feedback #{suggestion_id} was saved and linked to "
          f"similar suggestion #{duplicate['id']}. This helps us see how many "
          "players want the same change."
      )
    else:
      confirmation = (
          f"Thanks! Your feedback #{suggestion_id} has been saved for review. "
          "Your submission is private."
      )
    await interaction.followup.send(confirmation, ephemeral=True)


def _build_feedback_digest(records: list[dict], since: datetime | None) -> str:
  pending = []
  for item in records:
    if not isinstance(item, dict):
      continue
    created = _parse_feedback_time(item.get("created_at"))
    if created is not None and (since is None or created > since):
      pending.append(item)
  if not pending:
    return ""

  by_id = {str(item.get("id")): item for item in records
           if isinstance(item, dict) and item.get("id")}
  category_counts: dict[str, int] = {}
  duplicate_counts: dict[str, int] = {}
  for item in pending:
    category = str(item.get("category") or "Other")
    category_counts[category] = category_counts.get(category, 0) + 1
    if item.get("duplicate_of"):
      root_id = str(item["duplicate_of"])
      duplicate_counts[root_id] = duplicate_counts.get(root_id, 0) + 1

  lines = ["## ASTRIX • Feedback digest", f"New submissions: {len(pending)}", "", "**By category**"]
  for category, count in sorted(category_counts.items(), key=lambda pair: (-pair[1], pair[0])):
    lines.append(f"• {category}: {count}")

  roots: dict[str, dict] = {}
  for item in pending:
    root_id = str(item.get("duplicate_of") or item.get("id") or "")
    root = by_id.get(root_id, item)
    if root_id:
      roots[root_id] = root

  lines.extend(["", "**Suggestions to review**"])
  for root_id, item in list(roots.items())[:12]:
    similar = duplicate_counts.get(root_id, 0) + int(item.get("duplicate_count", 0))
    title = str(item.get("title") or "Untitled")[:100]
    category = str(item.get("category") or "Other")
    game = str(item.get("game") or "General")
    details = " ".join(str(item.get("details") or "").split())[:220]
    user_id = str(item.get("user_id") or "")
    lines.append(f"**#{root_id} · {category} · {game}** — {title}")
    if similar:
      lines.append(f"Similar submissions: {similar}")
    lines.append(details)
    if user_id:
      lines.append(f"Submitted by user ID: {user_id}")
    if item.get("source_url"):
      lines.append(str(item["source_url"]))
    lines.append("")

  content = "\n".join(lines).strip()
  if len(content) > 1850:
    content = content[:1800].rsplit("\n", 1)[0] + "\n\n…More feedback is stored in ASTRIX."
  return content


async def _deliver_feedback_digest(force: bool = False) -> bool:
  if not OWNER_ID:
    return False
  async with _feedback_lock:
    cog = bot.get_cog("MuseumGame")
    if cog is None:
      return False
    data = cog._load_saves()
    records = data.get("_suggestions", [])
    if not isinstance(records, list) or not records:
      return False
    now = datetime.now(timezone.utc)
    last_digest = _parse_feedback_time(data.get("_feedback_digest_at"))
    if not force:
      if last_digest is not None:
        if now - last_digest < timedelta(days=7):
          return False
      else:
        first_submission = min(
            (stamp for item in records if isinstance(item, dict)
             for stamp in [_parse_feedback_time(item.get("created_at"))] if stamp is not None),
            default=None,
        )
        if first_submission is None or now - first_submission < timedelta(days=7):
          return False

    report = _build_feedback_digest(records, last_digest)
    if not report:
      return False
    try:
      owner = bot.get_user(OWNER_ID) or await bot.fetch_user(OWNER_ID)
      await owner.send(report, allowed_mentions=discord.AllowedMentions.none())
    except (discord.Forbidden, discord.HTTPException, discord.NotFound) as exc:
      print(f"[ASTRIX] Feedback digest DM failed: {exc}")
      return False
    data["_feedback_digest_at"] = now.isoformat()
    await cog._save_data(data)
    return True


@tasks.loop(hours=24)
async def feedback_digest_scheduler():
  await _deliver_feedback_digest()


@feedback_digest_scheduler.before_loop
async def _before_feedback_digest():
  await bot.wait_until_ready()


class HelpMenuView(discord.ui.View):
  def __init__(self, uid: str):
    super().__init__(timeout=600)
    self.uid = uid
    self.mode = "home"
    self._sync_controls()

  def _sync_controls(self):
    category_ids = {
        "astrix_help_museum_start",
        "astrix_help_museum_collection",
        "astrix_help_museum_expedition",
        "astrix_help_museum_economy",
        "astrix_help_museum_team",
        "astrix_help_museum_events",
        "astrix_help_museum_controls",
    }
    # Keep the original decorated button objects/callbacks, but rebuild their
    # rows so Museum Guide categories are the first controls users see.
    if not hasattr(self, "_help_all_items"):
      self._help_all_items = tuple(self.children)
    show_categories = self.mode == "museum" or self.mode.startswith("museum_")
    self.clear_items()
    category_index = 0
    for item in self._help_all_items:
      is_category = (
          isinstance(item, discord.ui.Button)
          and item.custom_id in category_ids
      )
      if is_category and not show_categories:
        continue
      custom_id = getattr(item, "custom_id", "")
      if show_categories:
        if is_category:
          item.row = 0 if category_index < 5 else 1
          category_index += 1
        elif custom_id in {"astrix_help_build", "astrix_help_museum", "astrix_help_suggestions", "astrix_help_home"}:
          item.row = 2
        else:
          item.row = 3
      else:
        item.row = 0 if custom_id in {
            "astrix_help_build", "astrix_help_museum", "astrix_help_suggestions"
        } else 1
      self.add_item(item)

    for item in self.children:
      if not isinstance(item, discord.ui.Button):
        continue
      if item.custom_id == "astrix_help_home":
        item.disabled = self.mode == "home"
      elif item.custom_id == "astrix_help_build":
        item.disabled = self.mode == "build"
      elif item.custom_id == "astrix_help_museum":
        item.disabled = self.mode == "museum"
      elif item.custom_id == "astrix_help_suggestions":
        item.disabled = self.mode == "suggestions"
      elif item.custom_id in category_ids:
        item.disabled = self.mode == item.custom_id.removeprefix("astrix_help_")

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "Run a help command to open your own Help Center.", ephemeral=True
      )
      return False
    return True

  def build_embed(self) -> discord.Embed:
    if self.mode == "build":
      # Build Image Archive is intentionally left as the existing image lookup UI.
      embed = discord.Embed(
          title="✦ Build & Weapon Archive",
          description="Explore ASTRIX character build dossiers and compatible Armament recommendations. These research guides are separate from your owned Museum collection and do not change your saved loadout.",
          color=discord.Color.from_rgb(74, 144, 226),
      )
      embed.add_field(
          name="✦ Character Build Guide",
          value=(
              "`a build` — Open the searchable character directory; filter by game, search, and select a character.\n"
              "`a build <character>` — Open the four-part Build dossier (Overview, Equipment, Synergy, Advanced).\n"
              "Aliases: `a charbuild`, `a loadoutguide`."
          ),
          inline=False,
      )
      embed.add_field(
          name="⚔️ Weapon / Armament Guide",
          value=(
              "`a weapon <character>` — Open the Weapon Archive on the Equipment tab to compare the Signature Armament and compatible alternatives.\n"
              "Aliases: `a armament`, `a lightcone`, `a wengine`.\n"
              "Example: `a weapon Acheron`."
          ),
          inline=False,
      )
      embed.add_field(
          name="🎮 Character build image commands",
          value=(
              "`a hsr <name>` — Honkai: Star Rail\n"
              "`a gi <name>` — Genshin Impact\n"
              "`a wuwa <name>` — Wuthering Waves\n"
              "`a zzz <name>` — Zenless Zone Zero\n"
              "`a ae <name>` — Arknights: Endfield"
          ),
          inline=False,
      )
      embed.add_field(
          name="⌕ Browse & search",
          value="Run a game command without a name to browse its local image roster. Press Search to filter by a full or partial name; spelling suggestions are shown for close matches. Add a character name to open its saved build image.",
          inline=False,
      )
      embed.set_footer(text="ASTRIX • Character Build Image Archive")
      return embed

    if self.mode == "museum":
      embed = discord.Embed(
          title="🏛️ Multiverse Museum | How to Play",
          description="Choose a category below to view its commands. Each page keeps the command list short and easy to scan.",
          color=discord.Color.from_rgb(155, 123, 255),
      )
      embed.add_field(
          name="Quick Start",
          value="`a start` → `a daily` → `a dig` → `a claim` → `a unlock`\\n`a index` — Browse the collection database",
          inline=False,
      )
      embed.set_footer(text="ASTRIX • Select a category below")
      return embed

    museum_pages = {
        "museum_start": ("01 / Start & Daily", [
            "`a start` (`a begin`) — Create your Curator profile", "`a daily` (`a dy`) — Claim daily rewards",
            "`a q` (`a quest`) — View daily quests", "`a q claim` — Claim quest rewards",
            "`a profile` (`a p`) — View your profile and progress",
        ]),
        "museum_collection": ("02 / Collection", [
            "`a index [name]` (`a dex`) — Browse the collection database", "`a unlock` (`a u`) — Open your collection",
            "`a inv` — View owned items", "`a progress` (`a pro`) — View restoration progress",
            "`a ach` — View achievements", "`a title [name]` (`a ttl`) — Equip a title",
        ]),
        "museum_expedition": ("03 / Expeditions", [
            "`a dig` — Start an expedition", "`a claim` — Claim expedition results",
            "`a q` — Track expedition quests",
        ]),
        "museum_economy": ("04 / Museum & Economy", [
            "`a museum` (`a m`) — Manage your Museum", "`a shop` (`a store`) — Buy and toggle Passes",
            "`a bal` (`a balance`) — View your balance", "`a pull [1/10/50] [coins/shards]` (`a summon`) — Summon items",
            "`a geode` (`a stones`) — Open the Geode panel to view stock and buy any of the three stone types",
            "`a crack` — Open the interactive stone and quantity selector",
            "`a crack <rough|astral|primordial> [1/5]` (`a open`) — Crack directly by prefix",
        ]),
        "museum_team": ("05 / Team & Armaments", [
            "`a team` (`a squad` / `a party`) — View your team", "`a team set <slot> <character>` (`a team add`) — Set a character",
            "`a team equip <character> | <armament>` — Equip an Armament",
            "`a team unequip <character>` — Unequip an Armament", "`a team clear` — Clear your team",
            "`a equipweapon <character> | <armament>` (`a eqw ...`) — Equip an Armament",
            "`a unequipweapon <character>` (`a uqw ...`) — Unequip an Armament",
            "`a loadout` (`a lo`) — View equipped gear", "`a build [character]` (`a charbuild` / `a loadoutguide`) — Open the Build Archive",
            "`a weapon <character>` (`a armament` / `a lightcone` / `a wengine`) — Open the Weapon Archive",
            "`a synergy` (`a syn`) — Browse the Bond directory",
            "`a synergy <character>` — Search Bonds by character name",
            "`a recommend <character>` (`a rec`) — View character/team recommendations",
        ]),
        "museum_events": ("06 / Events & Community", [
            "`a event` (`a ev`) — View events", "`a top` (`a lb`) — View the leaderboard",
            "`a cooldown` (`a cooldowns` / `a cd` / `a events`) — View your event, expedition and reward timers", "`a vote` (`a vt`) — Open the voting page",
        ]),
        "museum_controls": ("07 / Interactive & Accessibility", [
            "`a menu` — Open the Interactive Hub", "`a accessibility` (`a a11y`) — View accessibility settings",
            "`a accessibility on` — Enable Text-first mode", "`a accessibility off` — Disable Text-first mode",
            "`a language` (`a lang`) — Choose your language",
        ]),
    }
    if self.mode in museum_pages:
      page_title, lines = museum_pages[self.mode]
      embed = discord.Embed(
          title=f"🏛️ Museum Guide • {page_title}",
          description="Core commands only. Select another category to switch pages.",
          color=discord.Color.from_rgb(155, 123, 255),
      )
      embed.add_field(name="Commands", value="\n".join(lines), inline=False)
      embed.set_footer(text="ASTRIX • Museum Command Guide")
      return embed

    if self.mode == "suggestions":
      embed = discord.Embed(
          title="💡 Suggestions & Feedback",
          description=(
              "Help shape the next version of ASTRIX. Send a clear idea, report a bug or "
              "suggest an improvement. Your submission is private and reviewed by the owner."
          ),
          color=discord.Color.from_rgb(85, 200, 232),
      )
      embed.add_field(
          name="What can you send?",
          value=(
              "✨ **Feature Request** — New Museum systems or quality-of-life ideas\n"
              "⚖️ **Balance Change** — Economy, rates, rewards or progression\n"
              "🐛 **Bug Report** — Something broken or behaving incorrectly\n"
              "🎨 **UI/UX** — Layout, readability and interaction improvements\n"
              "💬 **Other** — Anything else that could improve ASTRIX"
          ),
          inline=False,
      )
      embed.add_field(
          name="How it works",
          value="Press **Send Suggestion** and include a short title plus enough detail to reproduce or understand the idea. Similar submissions are grouped for review.",
          inline=False,
      )
      embed.set_footer(text="ASTRIX • Community feedback")
      return embed

    embed = discord.Embed(
        title="✦ ASTRIX | Help Center",
        description=(
            "Choose a section below. The Museum Guide is split into short, clickable command categories.\n\n"
            "**New Curator:** `a start` → `a daily` → `a dig` → `a claim`. "
            "Use **Open Interactive Hub** for the live game panels."
        ),
        color=discord.Color.from_rgb(155, 123, 255),
    )
    embed.add_field(name="⚔️ Build & Weapon Archive", value="Character dossiers, weapon comparisons and five game image archives.", inline=True)
    embed.add_field(name="🏛️ Museum Guide", value="Seven short command categories. Open it, then choose a button.", inline=True)
    embed.add_field(name="💡 Suggestions", value="Feature ideas, balance feedback and bug reports.", inline=True)
    embed.set_footer(text="ASTRIX • Choose a section with the buttons below")
    return embed

  @discord.ui.button(label="Build & Weapon", emoji="⚔️", style=discord.ButtonStyle.primary, row=0, custom_id="astrix_help_build")
  async def btn_build(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    self.mode = "build"
    self._sync_controls()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Museum Guide", emoji="🏛️", style=discord.ButtonStyle.primary, row=0, custom_id="astrix_help_museum")
  async def btn_museum(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    self.mode = "museum"
    self._sync_controls()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Start", emoji="🌱", style=discord.ButtonStyle.secondary, row=2, custom_id="astrix_help_museum_start")
  async def btn_museum_start(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    self.mode = "museum_start"
    self._sync_controls()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Collection", emoji="📚", style=discord.ButtonStyle.secondary, row=2, custom_id="astrix_help_museum_collection")
  async def btn_museum_collection(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    self.mode = "museum_collection"
    self._sync_controls()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Expeditions", emoji="⛏️", style=discord.ButtonStyle.secondary, row=2, custom_id="astrix_help_museum_expedition")
  async def btn_museum_expedition(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    self.mode = "museum_expedition"
    self._sync_controls()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Economy", emoji="💎", style=discord.ButtonStyle.secondary, row=2, custom_id="astrix_help_museum_economy")
  async def btn_museum_economy(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    self.mode = "museum_economy"
    self._sync_controls()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Team", emoji="⚔️", style=discord.ButtonStyle.secondary, row=2, custom_id="astrix_help_museum_team")
  async def btn_museum_team(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    self.mode = "museum_team"
    self._sync_controls()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Events", emoji="🎉", style=discord.ButtonStyle.secondary, row=3, custom_id="astrix_help_museum_events")
  async def btn_museum_events(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    self.mode = "museum_events"
    self._sync_controls()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Controls", emoji="🎛️", style=discord.ButtonStyle.secondary, row=3, custom_id="astrix_help_museum_controls")
  async def btn_museum_controls(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    self.mode = "museum_controls"
    self._sync_controls()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Suggestions", emoji="💡", style=discord.ButtonStyle.success, row=0, custom_id="astrix_help_suggestions")
  async def btn_suggestions(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    self.mode = "suggestions"
    self._sync_controls()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Language", emoji="🌐", style=discord.ButtonStyle.secondary, row=1, custom_id="astrix_help_language")
  async def btn_language(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    await interaction.response.defer(ephemeral=True, thinking=True)
    cog = bot.get_cog("MuseumGame")
    if cog is None:
      return await interaction.followup.send(
          "The Museum systems are still loading. Please try again in a moment.",
          ephemeral=True,
      )
    try:
      from museum.views import LanguageSettingsView
      data = await asyncio.to_thread(cog._load_saves)
      player = cog._get_player(self.uid, data)
      language_view = LanguageSettingsView(
          cog, self.uid, player.get("language", "en")
      )
      await interaction.followup.send(
          embed=language_view.build_embed(),
          view=language_view,
          ephemeral=True,
      )
    except Exception as exc:
      await interaction.followup.send(
          f"Could not open Language Settings ({type(exc).__name__}). Please use `a language` instead.",
          ephemeral=True,
      )

  @discord.ui.button(label="Open Interactive Hub", style=discord.ButtonStyle.primary, row=1, custom_id="astrix_help_hub")
  async def btn_hub(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    try:
      # Acknowledge the component immediately; loading saves or rendering the
      # hub must not consume Discord's three-second interaction window.
      await interaction.response.defer(ephemeral=True, thinking=True)
      cog = bot.get_cog("MuseumGame")
      if cog is None:
        return await interaction.followup.send(
            "The Museum systems are still loading. Please try again in a moment.",
            ephemeral=True,
        )
      from museum.views import MuseumHubView
      data = cog._load_saves()
      player = cog._get_player(self.uid, data)
      hub = MuseumHubView(cog, self.uid, interaction.user.display_name)
      hub.message = await interaction.followup.send(
          embed=hub.build_home_embed(player), view=hub,
          ephemeral=True, wait=True,
      )
    except discord.NotFound:
      # The user may have clicked an old message after its interaction token
      # expired. Do not attempt a second response with the same expired token.
      print("[ASTRIX] Interactive Hub click arrived after its interaction expired.")
    except Exception as exc:
      message = (
          f"Could not open the Interactive Hub ({type(exc).__name__}). "
          "You can still use the documented `a ...` commands."
      )
      try:
        if interaction.response.is_done():
          await interaction.followup.send(message, ephemeral=True)
        else:
          await interaction.response.send_message(message, ephemeral=True)
      except (discord.NotFound, discord.HTTPException):
        print(f"[ASTRIX] Could not report Interactive Hub error: {exc}")

  @discord.ui.button(label="Back", emoji="↩️", style=discord.ButtonStyle.secondary, row=1, custom_id="astrix_help_home")
  async def btn_home(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    # Back from a command category returns to the Museum category menu;
    # Back from the Museum menu (or another Help section) returns to Help Home.
    if self.mode.startswith("museum_"):
      self.mode = "museum"
    else:
      self.mode = "home"
    self._sync_controls()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Send Suggestion", emoji="✍️", style=discord.ButtonStyle.success, row=1, custom_id="astrix_help_feedback")
  async def btn_feedback(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self._check_owner(interaction):
      return
    if self.mode != "suggestions":
      return await interaction.response.send_message("Open Suggestions first to submit feedback.", ephemeral=True)
    source_url = interaction.message.jump_url if interaction.message else None
    await interaction.response.send_modal(SuggestionModal(source_url))

@bot.hybrid_command(name="help", description="Open the ASTRIX Help Center")
async def help_cmd(ctx: commands.Context):
  view = HelpMenuView(str(ctx.author.id))
  await ctx.send(embed=view.build_embed(), view=view)


@bot.command(name="feedback_digest", hidden=True)
@commands.dm_only()
async def feedback_digest_cmd(ctx: commands.Context):
  if not await _is_bot_owner(ctx.author):
    return
  sent = await _deliver_feedback_digest(force=True)
  if sent:
    await ctx.send("Feedback digest sent to your DMs.")
  else:
    await ctx.send("No new feedback to summarize, or the feedback store is unavailable.")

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
  if not feedback_digest_scheduler.is_running():
    feedback_digest_scheduler.start()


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
