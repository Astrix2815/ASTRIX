import asyncio
import contextvars
import copy
import difflib
import importlib
import hashlib
import hmac
import json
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
from museum.interaction_ui import AstrixView, AstrixLayoutView, AstrixModal
from discord import app_commands
from museum.i18n import localize_view, localize_modal, normalize_language, ui_text
from museum.help_i18n import help_text
from museum.ui_policy import disable_view, defer_interaction, interaction_is_done
from museum.health import bot_is_ready
from museum.catalog import ASTRIX_CURIO_ARCHIVE, get_curio_description
from museum.pocket_worlds_bridge import build_pocket_worlds_museum_snapshot
from museum.maintenance import audit_runtime
from museum.build_guides import resolve_build_guide, GUIDE_ROSTERS
from discord.ext import commands, tasks
from discord.ext.commands.view import StringView

_raw_owner = (os.getenv("OWNER_ID") or os.getenv("BOT_OWNER_ID") or "0").strip()
OWNER_ID = int(_raw_owner) if _raw_owner.isdigit() else 0

async def _disable_bot_view_on_timeout(view):
  """Disable expired core bot controls and update the original message."""
  disable_view(view)
  message = getattr(view, "message", None)
  if message is not None:
    try:
      await message.edit(view=view)
    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
      pass


MUSEUM_EXTENSIONS = ["museum.cog"]
EXTRA_MUSEUM_EXTENSIONS = ["museum.extra_cog", "museum.community", "museum.community_reports", "museum.activities"]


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
      "museum.ui_policy",
      "museum.phone_mode",
      "museum.build_view",
      "museum.timezone_view",
      "museum.pity",
      "museum.economy",
      "museum.abilities",
      "museum.automation",
      "museum.player_progression",
      "museum.catalog",
      "museum.stitch_ui",
      "museum.ui_assets",
      # Renderers must reload before views rebind their module reference.
      "museum.stitch_renderers",
      "museum.views",
      "museum.arcade_session",
      "museum.arcade_discord",
      "museum.arcade_web_api",
      "museum.activities",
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

    async def live(_request):
      # Liveness only: the process and event loop can answer HTTP.
      return web.json_response({"status": "alive"})

    async def health(_request):
      # Readiness: don't report healthy merely because aiohttp started. Render
      # and external monitors should wait until Discord Gateway is connected
      # and the core game cog (including storage) has loaded successfully.
      ready = bot_is_ready(bot)
      return web.json_response(
          {"status": "ready" if ready else "starting"},
          status=200 if ready else 503,
      )

    async def pocket_worlds_museum_snapshot(request):
      """Read-only Curio ownership snapshot for a trusted Pocket Worlds backend."""
      configured = (os.getenv("POCKET_WORLDS_BRIDGE_TOKEN") or "").strip()
      supplied = (request.headers.get("Authorization") or "")
      expected = "Bearer " + configured if configured else ""
      if len(configured) < 32 or not hmac.compare_digest(supplied, expected):
        return web.json_response({"error": "unauthorized"}, status=401)

      discord_user_id = (request.headers.get("X-ASTRIX-Discord-User") or "").strip()
      if not discord_user_id.isdigit() or len(discord_user_id) > 24:
        return web.json_response({"error": "invalid_account"}, status=400)
      cog = bot.get_cog("MuseumGame")
      if cog is None or not bot_is_ready(bot):
        return web.json_response({"error": "museum_unavailable"}, status=503)

      try:
        player = await asyncio.to_thread(cog._load_player_snapshot, discord_user_id)
        completed = player.get("completed", []) if isinstance(player, dict) else []
        if not isinstance(completed, (list, tuple, set)):
          completed = []
        payload = build_pocket_worlds_museum_snapshot(
          discord_user_id,
          completed,
          configured,
          ASTRIX_CURIO_ARCHIVE,
          get_curio_description,
        )
        return web.json_response(payload, headers={"Cache-Control": "no-store"})
      except Exception as exc:
        print(f"[Pocket Worlds Bridge] Museum snapshot failed: {type(exc).__name__}")
        return web.json_response({"error": "snapshot_unavailable"}, status=503)

    app.router.add_get(
        "/", lambda request: web.Response(text="ASTRIX Bot is online!")
    )
    app.router.add_get("/live", live)
    app.router.add_get("/health", health)
    app.router.add_get("/v1/pocket-worlds/museum/snapshot", pocket_worlds_museum_snapshot)

    async def pocket_worlds_arcade_create(request):
      from museum.arcade_web_api import create_arcade_session
      if not bot_is_ready(bot):
        return web.json_response({"error": "arcade_unavailable", "code": "ARCADE_UNAVAILABLE"}, status=503)
      return await create_arcade_session(request, bot)

    async def pocket_worlds_arcade_get(request):
      from museum.arcade_web_api import get_arcade_session
      if not bot_is_ready(bot):
        return web.json_response({"error": "arcade_unavailable", "code": "ARCADE_UNAVAILABLE"}, status=503)
      return await get_arcade_session(request, bot)

    async def pocket_worlds_arcade_action(request):
      from museum.arcade_web_api import act_on_arcade_session
      if not bot_is_ready(bot):
        return web.json_response({"error": "arcade_unavailable", "code": "ARCADE_UNAVAILABLE"}, status=503)
      return await act_on_arcade_session(request, bot)

    app.router.add_post("/v1/pocket-worlds/arcade/session", pocket_worlds_arcade_create)
    app.router.add_get("/v1/pocket-worlds/arcade/session", pocket_worlds_arcade_get)
    app.router.add_post("/v1/pocket-worlds/arcade/action", pocket_worlds_arcade_action)

    async def pocket_worlds_arcade_create(request):
      from museum.arcade_web_api import create_arcade_session
      if not bot_is_ready(bot):
        return web.json_response({"error": "arcade_unavailable", "code": "ARCADE_UNAVAILABLE"}, status=503)
      return await create_arcade_session(request, bot)

    async def pocket_worlds_arcade_get(request):
      from museum.arcade_web_api import get_arcade_session
      if not bot_is_ready(bot):
        return web.json_response({"error": "arcade_unavailable", "code": "ARCADE_UNAVAILABLE"}, status=503)
      return await get_arcade_session(request, bot)

    async def pocket_worlds_arcade_action(request):
      from museum.arcade_web_api import act_on_arcade_session
      if not bot_is_ready(bot):
        return web.json_response({"error": "arcade_unavailable", "code": "ARCADE_UNAVAILABLE"}, status=503)
      return await act_on_arcade_session(request, bot)

    app.router.add_post("/v1/pocket-worlds/arcade/session", pocket_worlds_arcade_create)
    app.router.add_get("/v1/pocket-worlds/arcade/session", pocket_worlds_arcade_get)
    app.router.add_post("/v1/pocket-worlds/arcade/action", pocket_worlds_arcade_action)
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
    language = getattr(self, "_astrix_language", None) or "en"
    try:
      cog = self.cog or self.bot.get_cog("MuseumGame")
      if not getattr(self, "_astrix_language", None) and cog is not None and hasattr(cog, "_load_saves"):
        # Save reads parse the complete player snapshot; keep that disk work off
        # Discord's event loop and reuse the locale resolved by _send_localized.
        data = await asyncio.to_thread(cog._load_saves)
        player = cog._get_player(str(self.author.id), data)
        language = normalize_language(player.get("language"))
        self._astrix_language = language
      from museum.i18n import ui_text, localize_embed, localize_view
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
  # Component callbacks set this once in _scheduled_task; response wrappers
  # must not reload the full save snapshot for every send/edit within that callback.
  active_locale = _ASTRIX_ACTIVE_LOCALE.get()
  if active_locale:
    return active_locale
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


async def _astrix_locale_for_async(user_id):
  """Resolve locale without blocking the event loop; reuse callback context when available."""
  active_locale = _ASTRIX_ACTIVE_LOCALE.get()
  if active_locale:
    return active_locale
  return await asyncio.to_thread(_astrix_locale_for, user_id)


async def _astrix_player_snapshot_for_async(user_id):
  """Load only one player's preferences without blocking Discord's event loop."""
  cog = bot.get_cog("MuseumGame")
  if cog is None:
    return {}
  try:
    loader = getattr(cog, "_load_player_snapshot", None)
    if callable(loader):
      return await asyncio.to_thread(loader, str(user_id))
    data = await asyncio.to_thread(cog._load_saves)
    return cog._get_player(str(user_id), data)
  except Exception as exc:
    print(f"[ASTRIX] Could not resolve player snapshot: {type(exc).__name__}: {exc}")
    return {}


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
    # discord.py uses its MISSING sentinel for omitted keyword arguments.
    # Do not treat that sentinel as an Embed/View: doing so corrupts edits
    # such as Message.edit(view=self) when a timed-out UI is disabled.
    embed = kwargs.get("embed")
    if isinstance(embed, discord.Embed):
      kwargs["embed"] = localize_embed(embed, language)
    embeds = kwargs.get("embeds")
    if isinstance(embeds, (list, tuple)):
      kwargs["embeds"] = [localize_embed(item, language) for item in embeds]
    view = kwargs.get("view")
    if isinstance(view, discord.ui.View):
      kwargs["view"] = localize_view(view, language)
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
    # This is the initial Discord ACK path. Never wait for player storage here:
    # use the locale attached to the active View/Modal, or a no-I/O English
    # fallback. Slash-command replies still use AstrixContext localization.
    language = _ASTRIX_ACTIVE_LOCALE.get() or "en"
    args, kwargs = _astrix_localize_payload(language, args, kwargs)
    return await original_send_message(self, *args, **kwargs)
  response_cls.send_message = _send_message

  original_edit_message = response_cls.edit_message
  async def _edit_message(self, *args, **kwargs):
    # edit_message is also an initial ACK (type 7/6); keep it storage-free.
    language = _ASTRIX_ACTIVE_LOCALE.get() or "en"
    args, kwargs = _astrix_localize_payload(language, args, kwargs)
    return await original_edit_message(self, *args, **kwargs)
  response_cls.edit_message = _edit_message

  original_send_modal = response_cls.send_modal
  async def _send_modal(self, modal, *args, **kwargs):
    # Opening a modal is an initial ACK too; do not load player data first.
    language = _ASTRIX_ACTIVE_LOCALE.get() or "en"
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
    language = await _astrix_locale_for_async(self.user.id)
    args, kwargs = _astrix_localize_payload(language, args, kwargs)
    return await original_edit_original(self, *args, **kwargs)
  interaction_cls.edit_original_response = _edit_original_response

  # View callbacks often edit their source Message directly or send via the
  # interaction follow-up Webhook after defer(). Carry the invoking user's
  # locale through the whole callback using a ContextVar, safe across tasks.
  def _astrix_locale_from_object(owner):
    """Read a locale already attached to a View/Modal without touching storage."""
    candidates = [owner]
    for attr in ("parent_view", "gallery_view", "view", "index_view", "picker",
                 "team_view", "inventory_view", "collection_view"):
      try:
        nested = getattr(owner, attr, None)
        if nested is not None and nested not in candidates:
          candidates.append(nested)
      except Exception:
        pass
    for candidate in candidates:
      try:
        direct = getattr(candidate, "language", None)
        if direct:
          from museum.i18n import normalize_language
          return normalize_language(direct)
        player = getattr(candidate, "player", None)
        if isinstance(player, dict) and player.get("language"):
          from museum.i18n import normalize_language
          return normalize_language(player.get("language"))
      except Exception:
        continue
    # Never wait for storage just to translate the first component ACK.
    return "en"

  view_cls = discord.ui.View
  original_scheduled_task = view_cls._scheduled_task
  async def _scheduled_task(self, item, interaction, *args, **kwargs):
    # Dispatch immediately: no save lookup before the callback can defer/ACK.
    token = _ASTRIX_ACTIVE_LOCALE.set(_astrix_locale_from_object(self))
    started = time.perf_counter()
    try:
      return await original_scheduled_task(self, item, interaction, *args, **kwargs)
    finally:
      elapsed = time.perf_counter() - started
      if elapsed >= 10:
        print(
            f"[ASTRIX Interaction] slow_view_callback "
            f"custom_id={getattr(item, 'custom_id', None)!r} "
            f"elapsed={elapsed:.2f}s acknowledged={interaction_is_done(interaction)}",
            flush=True,
        )
      _ASTRIX_ACTIVE_LOCALE.reset(token)
  view_cls._scheduled_task = _scheduled_task

  # Modal submissions are a separate Discord callback path from View buttons.
  modal_cls = discord.ui.Modal
  original_modal_task = modal_cls._scheduled_task
  async def _modal_scheduled_task(self, interaction, *args, **kwargs):
    token = _ASTRIX_ACTIVE_LOCALE.set(_astrix_locale_from_object(self))
    started = time.perf_counter()
    try:
      return await original_modal_task(self, interaction, *args, **kwargs)
    finally:
      elapsed = time.perf_counter() - started
      if elapsed >= 10:
        print(
            f"[ASTRIX Interaction] slow_modal_callback "
            f"modal={type(self).__name__} elapsed={elapsed:.2f}s "
            f"acknowledged={interaction_is_done(interaction)}",
            flush=True,
        )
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
    print("[ASTRIX] Starting Museum extension load.", flush=True)
    try:
      loaded, info = await self.load_museum_extension()
      print(f"[ASTRIX] Museum extension result: loaded={loaded}, info={info}.", flush=True)
    except Exception as exc:
      print(f"[ASTRIX] Museum extension startup failed: {type(exc).__name__}: {exc}", flush=True)
      traceback.print_exc()
    # MuseumGame.cog_load() has already pulled the private backup and made
    # the single Neon initialization attempt. Do not initialize the same
    # storage twice in one startup; report the result without a second DB pass.
    museum_cog = self.get_cog("MuseumGame")
    if museum_cog is not None:
      storage = getattr(museum_cog, "storage", None)
      if storage is not None:
        print(
            "[ASTRIX] Save backend status: "
            f"postgres_configured={bool(getattr(storage, 'database_url', ''))}, "
            f"postgres_ready={bool(getattr(storage, 'postgres_ready', False))}, "
            f"postgres_error={getattr(storage, 'postgres_error', None)}.",
            flush=True,
        )
    else:
      print("[ASTRIX] Save backend status: MuseumGame cog is not loaded.", flush=True)
    try:
      synced = await self.tree.sync()
      print(f"[ASTRIX] Synced {len(synced)} slash commands.", flush=True)
    except Exception as e:
      print(f"[ASTRIX] Slash sync warning: {e}", flush=True)


bot = AstrixBot()
_feedback_lock = asyncio.Lock()


# Hybrid commands that return report bodies, moderator inboxes, or server
# error digests must create an ephemeral deferred response. Discord fixes the
# visibility of the first follow-up when the interaction is deferred; setting
# ephemeral=True only on a later send is too late.
_PRIVATE_HYBRID_COMMANDS = frozenset({
    "report",
    "reports",
    "pulse_results",
    "pulse_end",
    "runtime_errors",
    "report_status",
    "report_channel",
})


@bot.before_invoke
async def _defer_slash_commands(ctx: commands.Context):
  """Acknowledge slash commands promptly, preserving private-command visibility.

  Discord drops an interaction that is not acknowledged within 3 seconds.
  Defer before storage/rendering, and defer sensitive hybrid commands
  ephemerally so private report/moderator data can never become public.
  """
  interaction = ctx.interaction
  if interaction is not None and not interaction_is_done(interaction):
    qualified_name = str(
        getattr(getattr(ctx, "command", None), "qualified_name", "") or ""
    ).strip().lower()
    ephemeral = qualified_name in _PRIVATE_HYBRID_COMMANDS
    try:
      await ctx.defer(ephemeral=ephemeral)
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
  """List external Build Data images for one game (cached for a minute).

  Only the uploaded game-root folder (hsr/, gi/, wuwa/, zzz/ or ae/) is
  searched. The images/ artwork tree is reserved for the Build Archive.
  An empty game folder correctly returns no Build Data image.
  """
  now = time.monotonic()
  cached = _GAME_FILES_CACHE.get(game_code)
  if cached and now - cached[0] < _GAME_FILES_TTL:
    return cached[2]

  root_dir = os.path.dirname(os.path.abspath(__file__))
  # Build Data artwork lives only in the uploaded game-root folders
  # (hsr/, gi/, wuwa/, zzz/, ae/). The images/ tree belongs to the
  # separate game-specific Build Archive / Index and is never a Build Data fallback.
  candidates = [
      os.path.join(root_dir, game_code),
      game_code,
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


class RosterSearchModal(AstrixModal):
  """A low-friction, typo-tolerant search for long character rosters."""

  def __init__(self, roster_view):
    self.roster_view = roster_view
    language = roster_view.language
    super().__init__(title=ui_text(language, "Find a character"), timeout=180)
    self.query = discord.ui.TextInput(
        placeholder=ui_text(language, "e.g. silver wolf, ach, firefly…"),
        min_length=1,
        max_length=64,
        required=True,
    )
    self.add_item(discord.ui.Label(
        text=ui_text(language, "Character name or part of a name"),
        component=self.query,
    ))
    localize_modal(self, language)

  async def on_submit(self, interaction: discord.Interaction):
    view = self.roster_view
    if str(interaction.user.id) != view.uid:
      return await interaction.response.send_message(
          ui_text(view.language, "Please run the roster command yourself to search your list."),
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


class RosterPaginatorView(AstrixView):

  def __init__(self, uid: str, game_code: str, stems: list[str], language: str = "en"):
    super().__init__(timeout=600)
    self.uid = uid
    self.language = normalize_language(language)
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
          ui_text(self.language, "❌ Run the lookup command yourself to browse your own page."),
          ephemeral=True,
      )
      return False
    return True

  def build_embed(self) -> discord.Embed:
    start = self.page * self.per_page
    end = start + self.per_page
    chunk = self.stems[start:end]

    def t(template, **values):
      return ui_text(self.language, template).format(**values)

    body = (
        ", ".join(f"`{name}`" for name in chunk)
        if chunk
        else (
            t("No close matches for **{query}**. Try a shorter name.", query=self.search_query)
            if self.search_query
            else t("No character cards found in `{game_code}/`.", game_code=self.game_code)
        )
    )
    status = (
        t(
            "Showing **{start}–{end}** of **{count}**",
            start=start + 1,
            end=min(end, len(self.stems)),
            count=len(self.stems),
        )
        if self.stems
        else t("No close matches. Try a shorter name or spelling.")
    )
    description = t(
        "Use `a {game_code} <name>` or press **Search** to find a character.",
        game_code=self.game_code,
    )
    if self.search_query:
      description += "\n" + t("Search: **{query}** · ", query=self.search_query) + status
    else:
      description += "\n" + status
    description += " • " + t(
        "Page **`{page}/{total}`**", page=self.page + 1, total=self.total_pages
    )

    embed = discord.Embed(
        title=t("📊 {game_title} — Character Roster", game_title=self.game_title),
        description=description,
        color=discord.Color.from_rgb(0, 168, 255),
    )
    if len(body) > 1024:
      body = body[:1021].rsplit(", ", 1)[0] + " …"
    embed.add_field(
        name=t("📜 Characters (Page {page}/{total})", page=self.page + 1, total=self.total_pages),
        value=body,
        inline=False,
    )
    embed.set_footer(text=t("ASTRIX Database • {game_title}", game_title=self.game_title))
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

  async def on_timeout(self):
    await _disable_bot_view_on_timeout(self)

async def _send_character_lookup(
    ctx: commands.Context, game_code: str, query: str
):
  """Open per-game Build Data; character artwork is optional supporting media."""
  game_code = str(game_code or "").strip().lower()
  game_key = game_code.upper()
  game_title = GAME_FOLDERS[game_code]
  clean_query = (query or "").strip()
  if ctx.interaction is not None and not interaction_is_done(ctx.interaction):
    await ctx.defer()
  if not clean_query:
    stems = list(GUIDE_ROSTERS.get(game_key, ()))
    language = await _astrix_locale_for_async(ctx.author.id)
    ctx._astrix_language = language
    view = RosterPaginatorView(str(ctx.author.id), game_code, stems, language=language)
    message = await ctx.send(embed=view.build_embed(), view=view)
    view.message = message
    return message
  player_snapshot = await _astrix_player_snapshot_for_async(ctx.author.id)
  from museum.i18n import normalize_language
  language = normalize_language(player_snapshot.get("language", "en"))
  ctx._astrix_language = language
  guide = resolve_build_guide(clean_query, preferred_game=game_key)
  if not guide:
    names = GUIDE_ROSTERS.get(game_key, ())
    key = _normalize_key(clean_query)
    suggestions = [name for name in names if key and (
        key in _normalize_key(name) or _normalize_key(name) in key
    )][:8]
    hint = (
        "\n" + ui_text(language, "Did you mean: {names}").format(
            names=", ".join("`%s`" % name for name in suggestions)
        )
        if suggestions else "\n" + ui_text(
            language,
            "Run `a {game_code}` to browse this game's Build Data roster.",
        ).format(game_code=game_code)
    )
    return await ctx.send(ui_text(
        language,
        "❌ No Build Data entry found for **{name}** in **{game_title}**.{hint}"
    ).format(name=clean_query[:80], game_title=game_title, hint=hint))
  canonical_name = guide["name"]

  # Prefer the local ASTRIX build profile / legacy catalogue data whenever it
  # exists. The old per-game command only returned external search links, so
  # uploaded/catalogued build information was invisible from `a hsr`, `a gi`,
  # `a wuwa`, `a zzz` and `a ae`.
  try:
    from museum.resonance import get_recommendations
    build_data = await asyncio.to_thread(
        get_recommendations, f"{game_key} {canonical_name}"
    )
  except Exception as exc:
    print(f"[ASTRIX] Per-game Build profile fallback: {type(exc).__name__}: {exc}")
    build_data = None

  from museum.build_view import BuildGuideView, _resolve_build_artwork
  art_path = await asyncio.to_thread(
      _resolve_build_artwork,
      {"name": canonical_name, "game": game_key},
  )
  if art_path:
    # Per-game Build Data is a complete uploaded card image. Only open this
    # view when the original game-root card exists; structured Museum profile
    # data alone must never route a per-game command into an Archive renderer.
    build_data = dict(build_data or {})
    build_data.setdefault("name", canonical_name)
    build_data.setdefault("game", game_key)
    build_data.setdefault("role", "Build Data")
    build_data["game_name"] = game_title
    build_data["reference_url"] = guide.get("index_url")
    view = BuildGuideView(
        build_data,
        owner_id=ctx.author.id,
        art_path=art_path,
        build_data_mode=True,
        language=language,
        cog=bot.get_cog("MuseumGame"),
        player_snapshot=player_snapshot,
    )
    embed, file_obj = await asyncio.to_thread(view.build_payload)
    source_links = [
        f"[{str(source.get('name') or 'Build source')}]({source.get('url')})"
        for source in guide.get("sources", [])[:4]
        if str(source.get("url") or "").startswith("https://")
    ]
    if source_links:
      embed.add_field(
          name=ui_text(language, "External build references"),
          value=" · ".join(source_links),
          inline=False,
      )
    message = await ctx.send(embed=embed, file=file_obj, view=view)
    view.message = message
    return message

  # Characters without a curated profile or legacy build data retain the
  # external research directory; never manufacture stats or equipment.
  img_path, _ = await asyncio.to_thread(
      _find_character_file, game_code, canonical_name
  )
  embed = discord.Embed(
      title=ui_text(
          language, "✦ {character} — {game_title} Build Data"
      ).format(character=canonical_name, game_title=game_title),
      description=ui_text(
          language,
          "**Equipment:** {equipment}\\n"
          "**Reference directory:** [{source}]({url})\\n"
          "No local build profile is curated yet; use the source links to review the current build.",
      ).format(
          equipment=guide.get("equipment", "See source guide"),
          source=guide.get("source", "Build source"),
          url=guide.get("index_url", ""),
      ),
      color=discord.Color.from_rgb(0, 168, 255),
  )
  for source in guide.get("sources", [])[:5]:
    source_name = str(source.get("name") or "Build source")
    source_url = str(source.get("url") or "")
    if source_url.startswith("https://"):
      embed.add_field(
          name=source_name,
          value=ui_text(
              language, "[Open {character} research]({url})"
          ).format(character=canonical_name, url=source_url),
          inline=True,
      )
  if img_path and os.path.isfile(img_path):
    fname = os.path.basename(img_path)
    embed.set_image(url=f"attachment://{fname}")
    file_obj = discord.File(img_path, filename=fname)
    await ctx.send(embed=embed, file=file_obj)
  else:
    embed.add_field(
        name=ui_text(language, "Character artwork"),
        value=ui_text(
            language,
            "No local portrait is available yet; Build Data links are still available above.",
        ),
        inline=False,
    )
    await ctx.send(embed=embed)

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


class OwnerSecretView(AstrixView):

  def __init__(self, language: str = "en"):
    super().__init__(timeout=300)
    self.language = normalize_language(language)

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
          ui_text(self.language, "❌ Owner only."), ephemeral=True
      )
    cog = bot.get_cog("MuseumGame")
    if not cog:
      return await interaction.response.send_message(
          ui_text(self.language, "❌ Museum cog is not loaded."), ephemeral=True
      )
    await defer_interaction(interaction, ephemeral=True)
    summary = await cog.grant_full_unlock(str(interaction.user.id), language=self.language)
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
          ui_text(self.language, "❌ Owner only."), ephemeral=True
      )
    cog = bot.get_cog("MuseumGame")
    if not cog:
      return await interaction.response.send_message(
          ui_text(self.language, "❌ Museum cog is not loaded."), ephemeral=True
      )
    await defer_interaction(interaction, ephemeral=True)
    msg = await cog.set_global_event(
        multiplier=2.0,
        hours=6.0,
        name="Admin Astral Geode Surge",
        auto_triggered=False,
        language=self.language,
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
          ui_text(self.language, "❌ Owner only."), ephemeral=True
      )
    cog = bot.get_cog("MuseumGame")
    if not cog:
      return await interaction.response.send_message(
          ui_text(self.language, "❌ Museum cog is not loaded."), ephemeral=True
      )
    await defer_interaction(interaction, ephemeral=True)
    msg = await cog.set_global_event(multiplier=1.0, hours=0, language=self.language)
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
          ui_text(self.language, "❌ Owner only."), ephemeral=True
      )
    await defer_interaction(interaction, ephemeral=True, thinking=True)
    ok, info = await bot.load_museum_extension()
    if ok:
      await interaction.followup.send(
          ui_text(self.language, "✅ Successfully loaded/reloaded `{extension}`!").format(extension=info), ephemeral=True
      )
    else:
      await interaction.followup.send(
          ui_text(self.language, "❌ Failed to reload museum extension: `{error}`").format(error=info), ephemeral=True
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
          ui_text(self.language, "❌ Owner only."), ephemeral=True
      )
    await defer_interaction(interaction, ephemeral=True)
    try:
      synced = await bot.tree.sync()
      await interaction.followup.send(
          ui_text(self.language, "✅ Synced **{count}** global slash commands!").format(count=len(synced)),
          ephemeral=True,
      )
    except Exception as e:
      await interaction.followup.send(
          ui_text(self.language, "❌ Slash sync error: `{error}`").format(error=e), ephemeral=True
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
          ui_text(self.language, "❌ Owner only."), ephemeral=True
      )
    cog = bot.get_cog("MuseumGame")
    if not cog:
      return await interaction.response.send_message(
          ui_text(self.language, "❌ Museum cog is not loaded."), ephemeral=True
      )
    await defer_interaction(interaction, ephemeral=True)
    msg = await cog.admin_reset_cooldowns(str(interaction.user.id), language=self.language)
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
          ui_text(self.language, "❌ Owner only."), ephemeral=True
      )
    cog = bot.get_cog("MuseumGame")
    if not cog:
      return await interaction.response.send_message(
          ui_text(self.language, "❌ Museum cog is not loaded."), ephemeral=True
      )
    await defer_interaction(interaction, ephemeral=True)
    file = await asyncio.to_thread(cog.admin_make_backup_file)
    if file is None:
      return await interaction.followup.send(
          ui_text(self.language, "❌ No local save file found."), ephemeral=True
      )
    await interaction.followup.send(
        ui_text(self.language, "📦 Museum save backup:"), file=file, ephemeral=True
    )

  @discord.ui.button(
      label="AI Answer Quality Report",
      style=discord.ButtonStyle.primary,
      emoji="🧠",
      row=3,
  )
  async def ai_quality_report(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(ui_text(self.language, "❌ Owner only."), ephemeral=True)
    cog = bot.get_cog("CommunityCog")
    if cog is None:
      return await interaction.response.send_message(ui_text(self.language, "❌ Community AI module is not loaded."), ephemeral=True)
    store = getattr(cog.assistant, "answer_quality", None)
    if store is None or not store.available:
      return await interaction.response.send_message(
          ui_text(self.language, "AI quality storage is unavailable. Configure ASTRIX_DATA_DIR on a persistent Railway Volume."),
          ephemeral=True,
      )
    await defer_interaction(interaction, ephemeral=True, thinking=True)
    stats = await asyncio.to_thread(store.summary)
    flagged = await asyncio.to_thread(store.list_flagged, limit=5)
    lines = [
        ui_text(self.language, "**ASTRIX · AI Answer Quality**"),
        ui_text(self.language, "Responses tracked: **{total}**").format(total=stats["total"]),
        ui_text(
            self.language,
            "Helpful: **{helpful}** · Incorrect: **{incorrect}** · Incomplete: **{incomplete}** · Awaiting feedback: **{pending}**",
        ).format(
            helpful=stats["helpful"],
            incorrect=stats["incorrect"],
            incomplete=stats["incomplete"],
            pending=stats["pending"],
        ),
        "",
        ui_text(self.language, "**Latest reports requiring review:**"),
    ]
    if not flagged:
      lines.append(ui_text(
          self.language,
          "No high-risk or user-flagged answers are awaiting review.",
      ))
    for item in flagged:
      question = discord.utils.escape_markdown(str(item.get("question", "")))[:150]
      answer = discord.utils.escape_markdown(str(item.get("answer", "")))[:210]
      reasons = item.get("risk_reasons", "[]")
      try:
        reasons = json.loads(reasons) if isinstance(reasons, str) else reasons
      except (TypeError, ValueError):
        reasons = []
      reason_text = "; ".join(str(reason) for reason in (reasons or [])[:2])[:180]
      lines.append(ui_text(
          self.language,
          "• **{risk} risk** · score \`{score}/100\` · feedback \`{vote}\`"
          "\nServer \`{guild_id}\` · response \`{response_id}\`"
          "\nQ: {question}\nA: {answer}\nWhy: {reason}"
          "\nResolve after review: \`a ai_quality_resolve {guild_id} {response_id}\`",
      ).format(
          risk=str(item.get("risk_level", "low")).upper(),
          score=item.get("risk_score", 0),
          vote=item.get("vote", "unknown"),
          guild_id=item.get("guild_id", "unknown"),
          response_id=item.get("response_id", "unknown"),
          question=question,
          answer=answer,
          reason=reason_text or ui_text(self.language, "User feedback"),
      ))
    lines.append("\n" + ui_text(
        self.language,
        "Reports are signals for manual review, not proof that an answer is false.",
    ))
    await interaction.followup.send("\n".join(lines)[:1950], ephemeral=True)

  @discord.ui.button(
      label="Runtime Health",
      style=discord.ButtonStyle.primary,
      emoji="🩺",
      row=3,
  )
  async def runtime_health(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(ui_text(self.language, "❌ Owner only."), ephemeral=True)
    await defer_interaction(interaction, ephemeral=True, thinking=True)
    await interaction.followup.send(
        embed=await _build_owner_health_embed(self.language), ephemeral=True
    )

  @discord.ui.button(
      label="Knowledge Intelligence",
      style=discord.ButtonStyle.primary,
      emoji="📚",
      row=4,
  )
  async def knowledge_intelligence(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(ui_text(self.language, "❌ Owner only."), ephemeral=True)
    await defer_interaction(interaction, ephemeral=True, thinking=True)
    await interaction.followup.send(
        embed=await _build_owner_knowledge_embed(self.language), ephemeral=True
    )

  @discord.ui.button(
      label="Maintenance Audit",
      style=discord.ButtonStyle.primary,
      emoji="🛠️",
      row=4,
  )
  async def maintenance_audit(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await _is_bot_owner(interaction.user):
      return await interaction.response.send_message(ui_text(self.language, "❌ Owner only."), ephemeral=True)
    await defer_interaction(interaction, ephemeral=True, thinking=True)
    await interaction.followup.send(
        embed=await _build_owner_maintenance_embed(language=self.language), ephemeral=True
    )

  async def on_timeout(self):
    await _disable_bot_view_on_timeout(self)

async def _build_owner_health_embed(language: str = "en") -> discord.Embed:
  """Private, metadata-only runtime and persistent-save diagnostics."""
  def t(template: str, **values) -> str:
    return ui_text(language, template).format(**values)

  embed = discord.Embed(
      title=ui_text(language, "🩺 ASTRIX · Runtime Health"),
      color=discord.Color.green() if bot.is_ready() else discord.Color.orange(),
      timestamp=datetime.now(timezone.utc),
  )
  latency = round(float(bot.latency) * 1000) if bot.latency is not None else None
  embed.add_field(name=ui_text(language, "Gateway"), value=ui_text(language, "Online" if bot.is_ready() else "Not ready"), inline=True)
  embed.add_field(
      name=ui_text(language, "Latency"),
      value=t("{latency} ms", latency=latency) if latency is not None else ui_text(language, "Unknown"),
      inline=True,
  )
  embed.add_field(name=ui_text(language, "Servers"), value=str(len(bot.guilds)), inline=True)
  embed.add_field(name=ui_text(language, "Cached users"), value=str(len(bot.users)), inline=True)
  embed.add_field(name=ui_text(language, "Prefix commands"), value=str(len(bot.commands)), inline=True)
  embed.add_field(name=ui_text(language, "Slash commands"), value=str(len(bot.tree.get_commands())), inline=True)
  embed.add_field(
      name=ui_text(language, "Loaded modules"),
      value=", ".join(sorted(bot.cogs.keys()))[:900] or ui_text(language, "None"),
      inline=False,
  )
  cog = bot.get_cog("MuseumGame")
  if cog is not None and getattr(cog, "storage", None) is not None:
    storage = cog.storage
    path = str(getattr(storage, "save_file", "unknown"))
    exists = os.path.isfile(path)
    size = os.path.getsize(path) if exists else 0
    backup = os.path.isfile(str(getattr(storage, "backup_file", f"{path}.bak")))
    remote_configured = bool(getattr(storage, "github_repo", "") and getattr(storage, "github_token", ""))
    embed.add_field(
        name=ui_text(language, "Persistent Save"),
        value=t(
            "Path: {path}\n"
            "Exists: **{exists}** · Size: **{size} bytes**\n"
            "Local backup: **{backup}**\n"
            "Private remote configured: **{remote_configured}**\n"
            "Push blocked: **{push_blocked}** · Remote conflict: **{remote_conflict}**",
            path=path[:180],
            exists="Yes" if exists else "No",
            size=f"{size:,}",
            backup="Yes" if backup else "No",
            remote_configured="Yes" if remote_configured else "No",
            push_blocked="Yes" if getattr(storage, "push_blocked", False) else "No",
            remote_conflict="Yes" if getattr(storage, "remote_conflict_detected", False) else "No",
        ),
        inline=False,
    )
    postgres_configured = bool(getattr(storage, "database_url", ""))
    postgres_ready = bool(getattr(storage, "postgres_ready", False))
    postgres_error = str(getattr(storage, "postgres_error", "") or "")
    embed.add_field(
        name=ui_text(language, "Neon PostgreSQL"),
        value=t(
            "Configured: **{configured}** · Ready: **{ready}**\n"
            "Storage mode: **{storage_mode}**\n"
            "Read source: **Local JSON snapshot** (restored from Neon at startup when database records exist)\n"
            "Initialization error: **{initialization_error}**",
            configured="Yes" if postgres_configured else "No",
            ready="Yes" if postgres_ready else "No",
            storage_mode="Neon durable store + JSON working snapshot" if postgres_ready else "Local JSON fallback",
            initialization_error=discord.utils.escape_markdown(postgres_error[:80]) if postgres_error else "None",
        ),
        inline=False,
    )
    backup_status = str(getattr(storage, "github_last_push_status", "never") or "never")
    backup_digest = str(getattr(storage, "github_last_push_sha256", "") or "")
    backup_commit = str(getattr(storage, "github_last_push_commit", "") or "")
    backup_timestamp = getattr(storage, "github_last_push_at", None)
    backup_time_label = (
        datetime.fromtimestamp(float(backup_timestamp), timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        if backup_timestamp else "Not verified in this process yet"
    )
    embed.add_field(
        name=ui_text(language, "Private Backup Verification"),
        value=t(
            "Last status this process: **{status}**\n"
            "Records in last verified push: **{records}**\n"
            "SHA-256: **{hash}** · Commit: **{commit}**\n"
            "Verified at: **{verified_at}**",
            status=discord.utils.escape_markdown(backup_status[:60]),
            records=f"{int(getattr(storage, 'github_last_push_players', 0) or 0):,}",
            hash=backup_digest[:12] if backup_digest else "N/A",
            commit=backup_commit[:10] if backup_commit else "N/A",
            verified_at=backup_time_label,
        ),
        inline=False,
    )
  else:
    embed.add_field(
        name=ui_text(language, "Persistent Save"),
        value=ui_text(language, "MuseumGame storage is not loaded."),
        inline=False,
    )
  embed.set_footer(
      text=t("Python {version} · Read-only diagnostics; no player data exposed", version=platform.python_version())
  )
  return localize_embed(embed, language)


async def _build_owner_knowledge_embed(language: str = "en") -> discord.Embed:
  """Aggregate knowledge-system health across guilds without exposing questions or answers."""
  embed = discord.Embed(
      title="📚 ASTRIX · Knowledge Intelligence",
      description="Guild-level aggregate only. No question text, user IDs, or answer content is displayed.",
      color=discord.Color.blurple(),
      timestamp=datetime.now(timezone.utc),
  )
  community = bot.get_cog("CommunityCog")
  if community is None:
    embed.description = "Community AI module is not loaded."
    return localize_embed(embed, language)
  gaps = getattr(getattr(community, "assistant", None), "knowledge_gaps", None)
  evolution = getattr(community, "knowledge_evolution", None)
  if gaps is None or not getattr(gaps, "available", False):
    embed.description = "Knowledge storage is unavailable. Check the persistent data directory and SQLite initialization."
    return localize_embed(embed, language)

  enabled_guilds = 0
  pending_gaps = 0
  flagged_entries = 0
  open_updates = 0
  checked_guilds = 0
  for guild in list(bot.guilds)[:100]:
    guild_id = int(guild.id)
    status = await asyncio.to_thread(gaps.status, guild_id)
    if not status.get("available"):
      continue
    checked_guilds += 1
    if status.get("enabled"):
      enabled_guilds += 1
    pending = await asyncio.to_thread(gaps.list_pending, guild_id, limit=20)
    pending_gaps += len(pending)
    audit = await asyncio.to_thread(gaps.integrity_audit, guild_id, limit=20)
    flagged_entries += len(audit.get("conflicts", [])) + len(audit.get("review", []))
    if evolution is not None and getattr(evolution, "available", False):
      proposals = await asyncio.to_thread(evolution.list_proposals, guild_id, limit=20)
      open_updates += sum(1 for item in proposals if str(item.get("status", "pending")).lower() in {"pending", "proposed", "review"})

  embed.add_field(name="Guilds checked", value=str(checked_guilds), inline=True)
  embed.add_field(name="Opt-in enabled", value=str(enabled_guilds), inline=True)
  embed.add_field(name="Unanswered topics", value=str(pending_gaps), inline=True)
  embed.add_field(name="Evidence review flags", value=str(flagged_entries), inline=True)
  embed.add_field(name="Open update proposals", value=str(open_updates), inline=True)
  embed.add_field(
      name="Trust policy",
      value="Trusted answers are not auto-replaced. Evidence changes and quality flags remain review candidates until Owner approval.",
      inline=False,
  )
  embed.set_footer(text="Aggregate counts only · capped at 100 connected guilds")
  return localize_embed(embed, language)


async def _collect_owner_maintenance_report() -> dict:
  cog = bot.get_cog("MuseumGame")
  if cog is None or getattr(cog, "storage", None) is None:
    return {
        "severity": "critical",
        "issues": ["MuseumGame storage is not loaded"],
        "checks": [],
        "artwork_files": 0,
        "empty_artwork": 0,
        "save_records": 0,
        "backup_records": 0,
        "disk_free_bytes": 0,
        "save_bytes": 0,
        "bytes_per_player": 0,
        "estimated_total_players": None,
    }
  storage = cog.storage
  return await asyncio.to_thread(
      audit_runtime,
      str(getattr(storage, "save_file", "museum_saves.json")),
      str(getattr(storage, "backup_file", "museum_saves.json.bak")),
      remote_push_blocked=bool(getattr(storage, "push_blocked", False)),
      remote_conflict=bool(getattr(storage, "remote_conflict_detected", False)),
      remote_status_detail=str(getattr(storage, "github_auth_status", "")),
  )


async def _build_owner_maintenance_embed(
    report: dict | None = None, language: str = "en"
) -> discord.Embed:
  report = report or await _collect_owner_maintenance_report()

  def t(template: str, **values) -> str:
    return ui_text(language, template).format(**values)

  colors = {
      "ok": discord.Color.green(),
      "warning": discord.Color.orange(),
      "critical": discord.Color.red(),
  }
  severity = str(report["severity"]).upper()
  embed = discord.Embed(
      title=ui_text(language, "🛠️ ASTRIX · Maintenance Audit"),
      description=t(
          "Overall status: **{severity}**\n"
          "Read-only inspection. No saves, backups, or artwork files were changed.",
          severity=ui_text(language, severity),
      ),
      color=colors.get(report["severity"], discord.Color.orange()),
      timestamp=datetime.now(timezone.utc),
  )
  capacity = report.get("estimated_total_players")
  capacity_line = (
      t(
          "Estimated capacity: **~{capacity} players** (conservative; includes one local backup)",
          capacity=f"{capacity:,}",
      )
      if capacity is not None else ui_text(language, "Estimated capacity: unavailable")
  )
  remote_detail = str(next(
      (item.get("detail", "") for item in report.get("checks", [])
       if item.get("label") == "Remote backup sync"),
      "",
  ) or "not configured")
  embed.add_field(
      name=ui_text(language, "Persistent data"),
      value=t(
          "Primary save records: **{save_records}**\n"
          "Backup records: **{backup_records}**\n"
          "Free disk: **{free_disk} MB**\n"
          "Save size: **{save_size} KB**\n"
          "{capacity_line}\n"
          "Remote backup auth: **{remote_detail}**",
          save_records=f"{report['save_records']:,}",
          backup_records=f"{report['backup_records']:,}",
          free_disk=f"{report['disk_free_bytes'] / (1024 * 1024):.1f}",
          save_size=f"{report.get('save_bytes', 0) / 1024:.1f}",
          capacity_line=capacity_line,
          remote_detail=remote_detail[:80],
      ),
      inline=True,
  )
  embed.add_field(
      name=ui_text(language, "Artwork inventory"),
      value=t(
          "Image files scanned: **{artwork_files}**\n"
          "Empty/unreadable: **{empty_artwork}**",
          artwork_files=f"{report['artwork_files']:,}",
          empty_artwork=f"{report['empty_artwork']:,}",
      ),
      inline=True,
  )
  if report["issues"]:
    embed.add_field(
        name=ui_text(language, "Items requiring attention"),
        value="\n".join(
            f"• {ui_text(language, str(issue)[:220])}"
            for issue in report["issues"][:8]
        )[:1000],
        inline=False,
    )
  else:
    embed.add_field(
        name=ui_text(language, "Result"),
        value=ui_text(language, "All configured checks passed."),
        inline=False,
    )
  embed.set_footer(
      text=ui_text(language, "Metadata and file-structure checks only · No automatic repair")
  )
  return localize_embed(embed, language)


_last_maintenance_alert_fingerprint: str | None = None


def _maintenance_alert_state_path() -> str:
  cog = bot.get_cog("MuseumGame")
  storage = getattr(cog, "storage", None) if cog is not None else None
  save_path = str(getattr(storage, "save_file", "") or "")
  directory = os.path.dirname(os.path.abspath(save_path)) if save_path else os.path.abspath(os.getenv("ASTRIX_DATA_DIR", "/data"))
  return os.path.join(directory, ".maintenance_alert_state.json")


def _read_maintenance_alert_fingerprint() -> str | None:
  try:
    with open(_maintenance_alert_state_path(), "r", encoding="utf-8") as handle:
      state = json.load(handle)
    value = state.get("fingerprint") if isinstance(state, dict) else None
    return value if isinstance(value, str) else None
  except (OSError, ValueError, TypeError):
    return _last_maintenance_alert_fingerprint


def _write_maintenance_alert_fingerprint(fingerprint: str | None) -> None:
  global _last_maintenance_alert_fingerprint
  _last_maintenance_alert_fingerprint = fingerprint
  path = _maintenance_alert_state_path()
  temporary = f"{path}.tmp"
  try:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(temporary, "w", encoding="utf-8") as handle:
      json.dump({"fingerprint": fingerprint}, handle)
      handle.flush()
      os.fsync(handle.fileno())
    os.replace(temporary, path)
  except OSError as exc:
    print(f"[ASTRIX] Maintenance alert state could not be persisted: {type(exc).__name__}")


async def _send_owner_maintenance_alert() -> None:
  if not OWNER_ID:
    return
  report = await _collect_owner_maintenance_report()
  if report["severity"] == "ok":
    # Clear the incident so a future, genuinely new issue can alert again.
    if _read_maintenance_alert_fingerprint() is not None:
      _write_maintenance_alert_fingerprint(None)
    return

  # Ignore changing byte counts/free-space decimals: only a changed incident
  # (severity, issue set, or check status) should generate another DM.
  fingerprint = json.dumps(
      {
          "severity": report["severity"],
          "issues": sorted(report.get("issues", [])),
          "checks": sorted(
              (item.get("label"), item.get("status"))
              for item in report.get("checks", [])
          ),
      },
      ensure_ascii=False,
      sort_keys=True,
      separators=(",", ":"),
  )
  if fingerprint == _read_maintenance_alert_fingerprint():
    return

  try:
    owner = bot.get_user(OWNER_ID) or await bot.fetch_user(OWNER_ID)
    owner_locale = normalize_language(await _astrix_locale_for_async(OWNER_ID))
    await owner.send(
        ui_text(
            owner_locale,
            "⚠️ **ASTRIX scheduled maintenance check found a new or changed issue.**",
        ),
        embed=await _build_owner_maintenance_embed(report, owner_locale),
    )
    _write_maintenance_alert_fingerprint(fingerprint)
  except (discord.Forbidden, discord.NotFound, discord.HTTPException) as exc:
    print(f"[ASTRIX] Maintenance alert could not be delivered to Owner: {type(exc).__name__}")


@tasks.loop(hours=24)
async def maintenance_watchdog():
  await _send_owner_maintenance_alert()


@maintenance_watchdog.before_loop
async def _before_maintenance_watchdog():
  await bot.wait_until_ready()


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
      name="🎮 Astral Arcade Operations",
      value=(
          "• a admin_activities — Arcade-wide participation, AP issued and top five.\n"
          "• a admin_activities @user — Inspect lifetime/spendable AP, daily/weekly scores, game wins and exchange ledger.\n"
          "• a progression_sync — Audit and reconcile all earned progression, collection, activity and special roles.\n"
          "• a progression_role @user <add|remove> <Founder|Supporter|...> — Manage manual special honors.\n"
          "• a admin_activity_reset @user — Reset only Arcade scores, AP wallets and Arcade achievements; all other Museum progress is preserved.\n"
          "• a arcade admin — Daily game/AP health and reward-cap breakdown.\n"
          "• a arcade admin player @user — Inspect daily eligibility, per-game wins and AP wallets.\n"
          "• a arcade admin reset @user [game|all] — Reset daily eligibility without changing lifetime/weekly scores.\n"
          "• a arcade admin preview [game] [difficulty] — Generate a no-reward test challenge.\n"
          "• Player: a arcade exchange <coins|fragments|shards|rough|astral> [amount] [target] — Exchange spendable AP within weekly caps."
      ),
      inline=False,
  )
  embed.add_field(
      name="🩺 Operations & Knowledge Intelligence",
      value=(
          "• Button **Runtime Health** — Gateway, latency, modules, persistent save and remote-backup safety state.\n"
          "• Button **Knowledge Intelligence** — Aggregate opt-in coverage, unanswered topics, evidence flags and pending update proposals.\n"
          "• Direct commands: `a admin_health` and `a admin_knowledge`."
      ),
      inline=False,
  )
  embed.add_field(
      name="🛠️ Autonomous Maintenance",
      value=(
          "• Button **Maintenance Audit** — Read-only checks for save JSON, local backup, disk space, artwork files and remote-sync safety.\n"
          "• " + "`a admin_maintenance`" + " — Run the same audit manually.\n"
          "• A daily watchdog privately alerts the Owner when a check needs attention; it never edits or deletes data."
      ),
      inline=False,
  )
  embed.add_field(
      name="🧠 AI Answer Quality & Reliability",
      value=(
          "• Use the **AI Answer Quality Report** button below to inspect helpful/incorrect/incomplete feedback.\n"
          "• Incorrect and incomplete reports are review candidates; they are not automatically treated as facts.\n"
          "• Review the question and answer before changing trusted knowledge."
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
          "• `a owner` — Open this panel via DM\n• `a ai_quality_resolve <server_id> <response_id>` — Resolve a reviewed AI answer report"
      ),
      inline=False,
  )
  embed.set_footer(text="Only the Bot Owner can see or execute these controls")
  return embed


@bot.command(name="owner", aliases=["ownerpanel"], hidden=True)
async def owner_panel_cmd(ctx: commands.Context):
  """Open the private owner panel from either a server channel or DM."""
  if not await _is_bot_owner(ctx.author):
    language = normalize_language(await _astrix_locale_for_async(ctx.author.id))
    return await ctx.reply(
        ui_text(
            language,
            "❌ Owner access denied. Check that Railway's OWNER_ID matches your Discord user ID.",
        ),
        mention_author=False,
        delete_after=15,
    )
  try:
    from museum.i18n import localize_embed, localize_view
    owner_locale = _astrix_locale_for(ctx.author.id)
    owner_view = localize_view(OwnerSecretView(owner_locale), owner_locale)
    owner_embed = localize_embed(_build_owner_secret_embed(), owner_locale)
    owner_view.message = await ctx.author.send(embed=owner_embed, view=owner_view)
  except discord.Forbidden:
    return await ctx.reply(
        ui_text(
            owner_locale,
            "❌ I can't DM you. Enable direct messages from server members, then run `a owner` again.",
        ),
        mention_author=False,
        delete_after=15,
    )
  try:
    await ctx.message.delete()
  except (discord.Forbidden, discord.HTTPException):
    pass
  if ctx.guild is not None:
    try:
      await ctx.send(ui_text(owner_locale, "📬 Owner panel sent to your DMs."), delete_after=8)
    except discord.HTTPException:
      pass


@bot.command(name="admin_health", hidden=True)
async def admin_health_cmd(ctx: commands.Context):
  """Owner-only read-only runtime and storage health report."""
  if not await _is_bot_owner(ctx.author):
    return
  language = normalize_language(_astrix_locale_for(ctx.author.id))
  await ctx.send(embed=await _build_owner_health_embed(language))


@bot.command(name="admin_knowledge", hidden=True)
async def admin_knowledge_cmd(ctx: commands.Context):
  """Owner-only aggregate knowledge intelligence report."""
  if not await _is_bot_owner(ctx.author):
    return
  language = normalize_language(_astrix_locale_for(ctx.author.id))
  await ctx.send(embed=await _build_owner_knowledge_embed(language))


@bot.command(name="admin_maintenance", hidden=True)
async def admin_maintenance_cmd(ctx: commands.Context):
  """Owner-only read-only maintenance audit."""
  if not await _is_bot_owner(ctx.author):
    return
  language = normalize_language(_astrix_locale_for(ctx.author.id))
  await ctx.send(embed=await _build_owner_maintenance_embed(language=language))


@bot.command(name="admin_activities", hidden=True)
async def admin_activities_cmd(ctx: commands.Context, member: discord.User | None = None):
  """Owner-only Astral Arcade health, score and player activity report."""
  if not await _is_bot_owner(ctx.author):
    return
  language = normalize_language(await _astrix_locale_for_async(ctx.author.id))
  def t(template: str, **values) -> str:
    return ui_text(language, template).format(**values)
  cog = bot.get_cog("MuseumGame")
  if cog is None:
    return await ctx.send(ui_text(language, "❌ Museum save system is not loaded."))
  data = await asyncio.to_thread(cog._load_saves)
  if member is not None:
    player = cog._get_player(str(member.id), data)
    daily = player.get("astral_activities") if isinstance(player.get("astral_activities"), dict) else {}
    weekly = player.get("astral_activity_week") if isinstance(player.get("astral_activity_week"), dict) else {}
    game_stats = player.get("arcade_game_stats")
    game_stats = game_stats if isinstance(game_stats, dict) else {}
    game_wins = []
    for game_key, value in game_stats.items():
      if not isinstance(value, dict):
        continue
      try:
        wins = max(0, int(value.get("wins", 0) or 0))
      except (TypeError, ValueError, OverflowError):
        wins = 0
      game_wins.append(f"{game_key}={wins}")
    exchange_week = player.get("astral_activity_exchange_week")
    exchange_week = exchange_week if isinstance(exchange_week, dict) else {}
    description = t(
        "Lifetime AP: **{lifetime}**\n"
        "Spendable AP: **{spendable}**\n"
        "Daily AP: **{daily_ap}/100**\n"
        "Scored games: **{scored_games}**\n"
        "Daily wins: **{daily_wins}**\n"
        "Weekly AP: **{weekly_ap}**\n"
        "Arcade wins by game: **{game_wins}**\n"
        "Weekly exchange: **{weekly_exchange}**",
        lifetime=f"{int(player.get('astral_activity_points', 0) or 0):,}",
        spendable=f"{int(player.get('astral_activity_spendable_ap', 0) or 0):,}",
        daily_ap=f"{int(daily.get('points', 0) or 0):,}",
        scored_games=", ".join(daily.get("played", [])) or "None",
        daily_wins=int(daily.get("wins", 0) or 0),
        weekly_ap=f"{int(weekly.get('points', 0) or 0):,}",
        game_wins=", ".join(game_wins) or "None",
        weekly_exchange=exchange_week.get("week", "None"),
    )
    embed = discord.Embed(
        title=t("🎮 Astral Arcade · {display_name}", display_name=member.display_name),
        description=description,
        color=discord.Color.from_rgb(75, 65, 140),
    )
    embed.set_footer(text=t("Player ID: {player_id} · Read-only report", player_id=member.id))
  else:
    participants, today_players, today_points, weekly_points = [], 0, 0, 0
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()
    week_key = f"{now.isocalendar().year}-W{now.isocalendar().week:02d}"
    for uid, player in data.items():
      if str(uid).startswith("_") or not isinstance(player, dict):
        continue
      total = int(player.get("astral_activity_points", 0))
      daily, weekly = player.get("astral_activities"), player.get("astral_activity_week")
      if total > 0:
        participants.append((total, str(uid)))
      if isinstance(daily, dict) and daily.get("date") == today:
        today_players += 1
        today_points += int(daily.get("points", 0))
      if isinstance(weekly, dict) and weekly.get("week") == week_key:
        weekly_points += int(weekly.get("points", 0))
    participants.sort(reverse=True)
    top = "\n".join(f"**{i}.** <@{uid}> · {score:,} AP" for i, (score, uid) in enumerate(participants[:5], 1)) or ui_text(language, "No ranked players yet.")
    description = t(
        "Ranked players: **{ranked}**\n"
        "Players active today: **{active_today}**\n"
        "Daily AP issued: **{daily_ap}**\n"
        "Weekly AP issued: **{weekly_ap}**\n\n"
        "**Hall of Explorers**\n{top}",
        ranked=len(participants),
        active_today=today_players,
        daily_ap=f"{today_points:,}",
        weekly_ap=f"{weekly_points:,}",
        top=top,
    )
    embed = discord.Embed(
        title=ui_text(language, "🎮 ASTRIX · Astral Arcade Operations"),
        description=description,
        color=discord.Color.from_rgb(75, 65, 140),
    )
    embed.set_footer(text=ui_text(language, "100 AP daily combined ceiling · no farmable currency"))
  await ctx.send(embed=localize_embed(embed, language), allowed_mentions=discord.AllowedMentions.none())


@bot.command(name="admin_activity_reset", hidden=True)
async def admin_activity_reset_cmd(ctx: commands.Context, member: discord.User):
  """Owner-only reset of one player Astral Arcade scores and records."""
  if not await _is_bot_owner(ctx.author):
    return
  language = normalize_language(await _astrix_locale_for_async(ctx.author.id))
  cog = bot.get_cog("MuseumGame")
  if cog is None:
    return await ctx.send(ui_text(language, "❌ Museum save system is not loaded."))
  async with cog._user_lock(member.id):
    data = await asyncio.to_thread(cog._load_saves)
    player = cog._get_player(str(member.id), data)
    for key in ("astral_activities", "astral_activity_points", "astral_activity_spendable_ap", "astral_activity_week", "astral_activity_exchange_week", "arcade_game_stats"):
      player.pop(key, None)
    # Arcade achievements share the normal title collection; remove only their
    # prefixed IDs and preserve every Museum/collection achievement.
    achievements = player.get("achievements")
    if isinstance(achievements, list):
      player["achievements"] = [
          item for item in achievements
          if not (isinstance(item, str) and item.startswith("arcade_"))
      ]
    await cog._save_data(data)
  await ctx.send(
      ui_text(
          language,
          "♻️ Reset only Astral Arcade records for {mention}. All other Museum progress was preserved.",
      ).format(mention=member.mention),
      allowed_mentions=discord.AllowedMentions.none(),
  )

@bot.command(name="reload", hidden=True)
async def reload_cog_cmd(ctx: commands.Context):
  if not await _is_bot_owner(ctx.author):
    return
  language = normalize_language(await _astrix_locale_for_async(ctx.author.id))
  ok, info = await bot.load_museum_extension()
  if ok:
    await ctx.send(ui_text(language, "✅ Reloaded `{extension}`.").format(extension=info), delete_after=8)
  else:
    await ctx.send(ui_text(language, "❌ Reload error: `{error}`").format(error=info), delete_after=12)


@bot.command(name="ai_quality_resolve", hidden=True)
async def ai_quality_resolve_cmd(ctx: commands.Context, guild_id: int, response_id: int):
  """Resolve an incorrect/incomplete answer after Owner review."""
  if not await _is_bot_owner(ctx.author):
    return
  language = normalize_language(await _astrix_locale_for_async(ctx.author.id))
  cog = bot.get_cog("CommunityCog")
  store = getattr(getattr(cog, "assistant", None), "answer_quality", None) if cog else None
  if store is None or not store.available:
    return await ctx.send(ui_text(language, "❌ AI quality storage is unavailable."), delete_after=10)
  removed = await asyncio.to_thread(store.resolve, guild_id, response_id)
  await ctx.send(
      ui_text(
          language,
          "✅ Review item resolved and removed from the queue."
          if removed else "⚠️ No matching flagged answer was found.",
      ),
      delete_after=12,
  )


@bot.command(name="sync", hidden=True)
async def sync_tree_cmd(ctx: commands.Context):
  if not await _is_bot_owner(ctx.author):
    return
  language = normalize_language(await _astrix_locale_for_async(ctx.author.id))
  synced = await bot.tree.sync()
  await ctx.send(ui_text(language, "✅ Synced **{count}** slash commands.").format(count=len(synced)), delete_after=8)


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


class SuggestionModal(AstrixModal):
  def __init__(self, source_url: str | None = None, language: str = "en"):
    self.language = normalize_language(language)
    super().__init__(
        title=ui_text(self.language, "ASTRIX • Suggestions & Feedback"),
        timeout=300,
    )
    self.source_url = source_url
    # Keep the accepted category tokens canonical; _feedback_category parses
    # these English values into the stable stored category names.
    self.category = discord.ui.TextInput(
        placeholder="Feature Request / Balance Change / Bug Report / UI/UX / Other",
        max_length=32,
    )
    self.title_input = discord.ui.TextInput(
        placeholder=ui_text(self.language, "A clear one-line summary"), max_length=90
    )
    self.details = discord.ui.TextInput(
        style=discord.TextStyle.paragraph,
        placeholder=ui_text(self.language, "What should change? Why would it improve ASTRIX?"),
        max_length=1500,
    )
    self.game = discord.ui.TextInput(
        placeholder=ui_text(self.language, "e.g. Museum, Team, HSR, Pull system"),
        required=False,
        max_length=60,
    )
    for label, component in (
        ("Category", self.category),
        ("Short title", self.title_input),
        ("Describe your idea or issue", self.details),
        ("Related game or feature (optional)", self.game),
    ):
      self.add_item(discord.ui.Label(
          text=ui_text(self.language, label), component=component
      ))
    localize_modal(self, self.language)

  async def on_submit(self, interaction: discord.Interaction):
    category = _feedback_category(self.category.value)
    if category is None:
      return await interaction.response.send_message(
          ui_text(self.language, "Please use: Feature Request, Balance Change, Bug Report, UI/UX, or Other."),
          ephemeral=True,
      )
    title = " ".join(self.title_input.value.split())
    details = self.details.value.strip()
    if len(title) < 4 or len(details) < 12:
      return await interaction.response.send_message(
          ui_text(self.language, "Please provide a title (at least 4 characters) and more detail (at least 12 characters)."),
          ephemeral=True,
      )

    await defer_interaction(interaction, ephemeral=True, thinking=True)
    async with _feedback_lock:
      cog = bot.get_cog("MuseumGame")
      if cog is None:
        return await interaction.followup.send(
            ui_text(self.language, "The feedback system is temporarily unavailable. Please try again later."),
            ephemeral=True,
        )
      data = await asyncio.to_thread(cog._load_saves)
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
            ui_text(self.language, "Please wait two minutes before submitting another suggestion."),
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
          ui_text(self.language,
            f"Thanks! Your feedback #{suggestion_id} was saved and linked to "
            f"similar suggestion #{duplicate['id']}. This helps us see how many "
            "players want the same change.")
      )
    else:
      confirmation = (
          ui_text(self.language,
            f"Thanks! Your feedback #{suggestion_id} has been saved for review. "
            "Your submission is private.")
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
    data = await asyncio.to_thread(cog._load_saves)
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


class HelpMenuView(AstrixLayoutView):
  """Quick-start Help Center with grouped commands and clear right-aligned actions."""

  MUSEUM_CATEGORIES = (
      ("museum_start", "01 / Start & Daily", "🌱", "Create your profile, claim daily rewards, track quests and read the quick-start guide."),
      ("museum_collection", "02 / Collection", "📚", "Browse the Index, restored entries, inventory, milestones and achievements."),
      ("museum_expedition", "03 / Expeditions", "⛏️", "Start expeditions, claim rewards and follow expedition quests."),
      ("museum_economy", "04 / Museum & Economy", "💎", "Manage the Museum, shop, currency, Geode Stones and summons."),
      ("museum_team", "05 / Team & Armaments", "⚔️", "Build your four-character lineup and manage compatible Armaments."),
      ("museum_events", "06 / Events & Community", "🎉", "View events, timers, rankings, surveys and community support."),
      ("museum_controls", "07 / Interactive & Phone Mode", "🎛️", "Open the Hub, choose language, set your timezone and toggle Phone Mode."),
      ("museum_community", "08 / Community Assistant & Privacy", "🤖", "Chat with ASTRIX, manage optional saved AI memory and review knowledge controls."),
      ("museum_activities", "09 / Astral Activities", "🎮", "Play four skill games, track daily and weekly scores, earn Astral Points and collect seasonal cosmetics."),
  )

  MUSEUM_COMMANDS = {
      "museum_start": (
          ("a start", "Create your Curator profile and claim the Starter Gift.", "start", True),
          ("a daily (a dy)", "Claim daily rewards.", "daily", True),
          ("a quest", "View daily quests and claim completed rewards.", "quest", True),
          ("a profile", "Open your Curator dashboard.", "profile", True),
      ),
      "museum_collection": (
          ("a index (a dex)", "Browse and search Characters, Armaments, Curios and Geodes.", "index", True),
          ("a unlock", "Open your personal restored collection.", "unlock", True),
          ("a inventory", "Inspect owned items and resources.", "inventory", True),
          ("a progress (a pro)", "Track restoration and collection progress.", "progress", True),
          ("a collection (a cb)", "Claim one-time rewards for collection milestones.", "collection", True),
          ("a achievements", "View milestones and unlocked titles.", "ach", True),
          ("a title (a ttl)", "Browse or equip a Curator title.", "title", True),
      ),
      "museum_expedition": (
          ("a dig", "Dispatch your expedition team.", "dig", True),
          ("a claim", "Collect expedition rewards when ready.", "claim", True),
      ),
      "museum_economy": (
          ("a museum", "Open your Curio-only Museum and manage displayed Curios.", "museum", True),
          ("a shop", "Browse Passes, effects and consumable items.", "shop", True),
          ("a balance", "View your Coins and Astral Shards.", "balance", True),
          ("a pull", "Open Supply Crates. Add a count and currency to pull.", "pull", True),
          ("a geode", "View all three Geode Stone types and purchase them.", "geode", True),
          ("a crack", "Open the interactive Geode selector and crack stones.", "crack", True),
          ("a redeem <code>", "Usage: a redeem <code> — redeem an active one-time ASTRIX gift code. Each account can claim a code once.", "redeem", False),
      ),
      "museum_team": (
          ("a team", "Open your four-slot team editor.", "team", True),
          ("a team set", "Assign a restored character to a slot. Usage: a team set <slot> <character>.", "team", False),
          ("a team equip", "Equip a restored Armament from your Team editor. Usage: a team equip <character> | <armament>.", "team", False),
          ("a team unequip", "Remove an Armament from your Team. Usage: a team unequip <character>.", "team", False),
          ("a equipweapon (a eqw)", "Equip an owned Armament with ASTRAL RESONANCE compatibility checks. A Signature or Primary Fit may activate a Character Bond. Usage: a equipweapon <character> | <armament>.", "equipweapon", False),
          ("a unequipweapon (a uqw)", "Unequip an Armament from a Character. Usage: a unequipweapon <character>.", "unequipweapon", False),
          ("a team clear", "Clear the active lineup. Usage: a team clear.", "team", False),
          ("a build (a charbuild)", "Open the Build Archive and choose its game (HSR, GI, WUWA, ZZZ or AE). It uses artwork from images/; external game-folder images belong to per-game Build Data commands.", "build", True),
          ("a weapon (a armament)", "Browse cross-game Armament recommendations for all five supported games. Works in any channel; no per-game Build channel is required.", "weapon", False),
          ("a synergy (a syn)", "Browse cross-game collection Bonds.", "synergy", True),
          ("a recommend", "Compare your owned Armaments with your restored Characters. No character name is needed.", "recommend", True),
      ),
      "museum_events": (
          ("a event", "View active and upcoming events.", "event", True),
          ("a cooldown (a cd)", "Check event, expedition and reward timers.", "cooldown", True),
          ("a notifications (a notify)", "Enable or disable private DMs when game cooldowns end.", "notifications", True),
          ("a top", "View the leaderboard.", "top", True),
          ("a vote (a vt)", "Open the community voting page.", "vote", True),
          ("a pulse", "Create a survey for the server. Usage: a pulse #channel \"Question text\" \"Option A, Option B\". Requires Manage Server.", "pulse", False),
          ("a pulse_results <id>", "Usage: a pulse_results <survey_id> — view aggregated results privately. Requires Manage Messages, Manage Server or Administrator.", "pulse_results", False),
          ("a pulse_end <id>", "Usage: a pulse_end <survey_id> — close an active survey. Requires Manage Messages, Manage Server or Administrator.", "pulse_end", False),
          ("a servercheck", "Check basic server and ASTRIX connectivity.", "servercheck", True),
      ),
      "museum_controls": (
          ("a menu", "Open the Interactive Hub.", "menu", True),
          ("a phone (a mobile)", "Open Phone Mode settings, or use `a phone on/off` to switch layouts immediately.", "phone", True),
          ("a language (a lang)", "Choose your preferred ASTRIX language.", "language", True),
          ("a timezone (a tz)", "Choose the timezone used for local timers and history.", "timezone", True),
      ),
      "museum_activities": (
          ("a arcade (a ar)", "Open the private ASTRAL ARCADE: choose Memory, Cipher, Geode Expedition or Astral Raid, then Easy / Medium / Hard / Impossible. Each game has one reward-eligible attempt per day; unlimited Practice Mode gives no rewards. Use /arcade for a private session.", "arcade", True),
          ("a arcade top", "View the lifetime Astral Activities Hall of Explorers leaderboard.", "arcade top", True),
          ("a arcade weekly", "View this week's Astral Activities leaderboard.", "arcade weekly", True),
          ("a arcade exchange", "Usage: a arcade exchange <coins|fragments|shards|rough|astral|mythic> [amount] [target] — exchange spendable AP for limited weekly resources. Fragment exchanges require an exact Index entry name; weekly AP and resource caps apply.", "arcade exchange", False),
          ("a arcade cosmetics", "Browse the Arcade cosmetic shop and preview available frames, badges and titles.", "arcade cosmetics", True),
          ("a arcade cosmetic_buy", "Usage: a arcade cosmetic_buy <item_id> — purchase an available cosmetic with spendable AP.", "arcade cosmetic_buy", False),
          ("a arcade cosmetic_equip", "Usage: a arcade cosmetic_equip <item_id> — equip an owned frame, badge or title.", "arcade cosmetic_equip", False),
          ("a arcade cosmetic_unequip", "Usage: a arcade cosmetic_unequip <frame|badge|title> — remove the equipped cosmetic of that type.", "arcade cosmetic_unequip", False),
          ("a arcade season", "View your current four-week Arcade season and Season Score. Use a arcade season claim to collect reached reward milestones, or a arcade season top to view the current season ranking.", "arcade season", True),
          ("a arcade history", "Review your recent AP exchanges and cosmetic purchases.", "arcade history", True),
      ),
      "museum_community": (
          ("a community", "Open the server setup, role menu, AI memory and knowledge command guide.", "community", True),
          ("a community memory", "Review optional saved AI memory, retention and provider-sharing controls.", "community memory", True),
          ("/memory", "Open the private /memory manager to view, save, update or delete AI notes and control external AI sharing.", "memory", False),
          ("a report", "Submit a private bug, exploit, player-safety or server report using a private form.", "report", True),
          ("a reports", "Review the private moderator inbox. Requires Manage Messages, Manage Server or Administrator.", "reports", True),
          ("a runtime_errors", "Review aggregated command errors privately (defaults to the last 7 days). Requires moderator permissions.", "runtime_errors", True),
          ("a report_status <id> <status>", "Usage: a report_status <report_id> <open|investigating|resolved|wont_fix> — update report triage privately.", "report_status", False),
          ("a report_channel #channel", "Usage: a report_channel #private-channel — set a private moderator inbox. @everyone must not be able to view it.", "report_channel", False),
          ("a community knowledge", "Review the knowledge-gap collection and its server-manager controls. Private review output.", "community knowledge", True),
          ("a community setup", "Create the Game Museum channels and game roles. Requires server-management permissions.", "community setup", True),
          ("a community roles", "Post the self-assign game-role menu. Requires Manage Server.", "community roles", True),
          ("a rolepanel (a notificationroles)", "Create the self-assignable notification-role panel. Requires Manage Roles and the bot role above the notification roles.", "rolepanel", True),
      ),
  }

  def __init__(self, uid: str, language: str = "en"):
    super().__init__(timeout=600)
    self.uid = str(uid)
    self.language = normalize_language(language)
    self.mode = "home"
    self.message = None
    self._render()

  def _copy(self, value: str) -> str:
    """Translate a complete Help Center phrase before composing Components V2 text."""
    return help_text(getattr(self, "language", "en"), value, ui_text)

  def _section(self, title: str, description: str, label: str, callback,
               emoji: str | None = None, style=discord.ButtonStyle.secondary):
    button = discord.ui.Button(label=self._copy(label), emoji=emoji, style=style)
    button.callback = callback
    self.add_item(discord.ui.Section(
        discord.ui.TextDisplay(f"**{self._copy(title)}**\n{self._copy(description)}"),
        accessory=button,
    ))

  def _header(self, title: str, description: str):
    self.add_item(discord.ui.TextDisplay(
        f"# {self._copy(title)}\n{self._copy(description)}"
    ))
    self.add_item(discord.ui.Separator())

  def _nav(self, label: str, callback):
    self._section("Navigation", "Return to the previous Help Center section.", label, callback, "↩️")

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          self._copy("Run a help command yourself to open your own Help Center."), ephemeral=True
      )
      return False
    return True

  async def _switch(self, interaction: discord.Interaction, mode: str):
    if not await self._check_owner(interaction):
      return
    # Acknowledge the component interaction before doing the saved-locale lookup.
    # This read may involve disk/database fallback and must not block Discord's ACK.
    await defer_interaction(interaction)
    self.language = normalize_language(await _astrix_locale_for_async(self.uid))
    self.mode = mode
    self._render()
    await interaction.edit_original_response(view=self)

  async def _run_command(self, interaction: discord.Interaction, command_name: str):
    if not await self._check_owner(interaction):
      return
    command = bot.get_command(command_name)
    if command is None:
      return await interaction.response.send_message(
          self._copy(f"Command {command_name} is not currently registered. Use the Help Center for the guide."),
          ephemeral=True,
      )
    # The command response is dispatched through a synthetic prefix Context
    # into the channel. Keep this component interaction's own acknowledgement
    # ephemeral so public command output and the Help Center status stay
    # separate, and sensitive command status never becomes a public placeholder.
    await defer_interaction(interaction, ephemeral=True, thinking=True)
    # Component interactions have no application-command payload; Context.from_interaction() raises ValueError.
    if interaction.message is None:
      return await interaction.followup.send(
          self._copy("❌ The Help Center message is no longer available. Run a help again."),
          ephemeral=True,
      )
    # Context.author reads Message.author (the bot for component messages),
    # so use a shallow message copy carrying the actual clicking member.
    synthetic_message = copy.copy(interaction.message)
    synthetic_message.author = interaction.user
    ctx = commands.Context(
        message=synthetic_message,
        bot=bot,
        view=StringView(""),
        args=[],
        kwargs={},
        prefix="a ",
        command=command,
        invoked_with=command.name,
        # This is a component-button action, not a slash-command invocation.
        # Keep Context.interaction unset so HybridCommand.invoke uses its normal
        # prefix-command path instead of treating the component as a slash
        # interaction with an incomplete application-command namespace.
    )
    try:
      # Command.invoke() performs prepare(), checks and cooldown handling itself.
      # Calling prepare() here as well consumed cooldowns twice and could make
      # Help Center Run buttons fail before the callback was reached.
      await command.invoke(ctx)
      # A few commands intentionally deliver private data through DMs. Finish
      # the Help Center interaction with a private acknowledgement rather than
      # leaving its deferred response in a permanent loading state.
      private_commands = {
          "report", "reports", "runtime_errors", "report_status",
          "report_channel", "community memory", "community knowledge",
      }
      if command_name in private_commands:
        acknowledgement = self._copy(
            "This command sends private details or a report form to your DMs. Check your DMs; if they are closed, follow the private-delivery notice in the channel."
        )
      else:
        acknowledgement = self._copy(
            "The command was run. See its response in the current channel."
        )
      await interaction.followup.send(
          acknowledgement,
          ephemeral=True,
          allowed_mentions=discord.AllowedMentions.none(),
      )
    except Exception as exc:
      print(f"[ASTRIX] Help Center command {command_name!r} failed: {type(exc).__name__}: {exc}")
      traceback.print_exc()
      await interaction.followup.send(
          self._copy(f"❌ Could not run `{command_name}`. Please use `a {command_name}` in chat."),
          ephemeral=True,
          allowed_mentions=discord.AllowedMentions.none(),
      )

  async def _show_usage(self, interaction: discord.Interaction, usage: str):
    if not await self._check_owner(interaction):
      return
    instruction = (
        "Use this slash command from Discord's command picker."
        if usage.strip().startswith("/")
        else "Replace the placeholders, then send the command in chat."
    )
    message = (
        f"**{self._copy('Command format')}**\n"
        f"{chr(96)}{usage}{chr(96)}\n\n"
        f"{self._copy(instruction)}"
    )
    await interaction.response.send_message(message, ephemeral=True)

  def _render(self):
    self.clear_items()
    if self.mode == "home":
      self._header("✦ ASTRIX | Help Center", "Choose a system below. Each section explains its features and opens the relevant commands.")
      quick_start_path = " → ".join(
          f"{chr(96)}{command}{chr(96)}"
          for command in ("a start", "a daily", "a quest", "a index", "a unlock")
      )
      self.add_item(discord.ui.TextDisplay(
          f"## {self._copy('Quick start')}\n"
          f"**{self._copy('First time here? Follow this path:')}**\n"
          + quick_start_path + "\n"
          + self._copy('Create your profile → claim daily rewards → complete quests → browse the global Index → view your own collection.')
      ))
      self.add_item(discord.ui.Separator())
      self._section("🎮 Build Archive · 5 games", "Open ASTRIX's curated cross-game Build Archive. For game-specific character data, use a hsr, a gi, a wuwa, a zzz or a ae.", "Open", lambda i: self._switch(i, "build"), "🎮", discord.ButtonStyle.primary)
      self._section("🏛️ Museum Guide", "Nine short categories for gameplay, collection, community tools and every Museum system.", "Open", lambda i: self._switch(i, "museum"), "🏛️", discord.ButtonStyle.primary)
      self._section("💡 Suggestions & Feedback", "Send feature ideas, balance feedback, UI/UX suggestions or bug reports.", "Open", lambda i: self._switch(i, "suggestions"), "💡")
      self._section("🤖 Community Assistant & Privacy", "Learn how to chat with ASTRIX. Use /memory for private notes and provider-sharing controls.", "Open", lambda i: self._switch(i, "museum_community"), "🤖")
      self._section("🌐 Language", "Change the language used by ASTRIX interfaces and messages.", "Open", self._open_language, "🌐")
      self._section("🎛️ Interactive Hub", "Open the visual Museum dashboard and its interactive modules.", "Open", self._open_hub, "🎛️")
      localize_view(self, self.language)
      return

    if self.mode == "museum":
      self._header("🏛️ Museum Guide", "Pick a system to see its commands and what each one does.")
      for key, title, emoji, description in self.MUSEUM_CATEGORIES:
        self._section(f"{emoji} {title}", description, "Open", lambda i, target=key: self._switch(i, target), emoji,
            discord.ButtonStyle.primary if key in {"museum_collection", "museum_team", "museum_economy"} else discord.ButtonStyle.secondary)
      self._nav("Back to Help", lambda i: self._switch(i, "home"))
      localize_view(self, self.language)
      return

    if self.mode in self.MUSEUM_COMMANDS:
      category = next((item for item in self.MUSEUM_CATEGORIES if item[0] == self.mode), None)
      title = category[1] if category else "Museum Commands"
      button_guide = "Run executes a command that needs no extra input. View syntax shows the exact format for commands that require arguments."
      community_guide = self._copy("Mention @ASTRIX or reply to one of its messages to chat. Untagged messages are answered only in the configured assistant channel. Long-term memory is opt-in, and external AI sharing requires separate consent.")
      section_description = (
          f"{community_guide}\n\n{self._copy(button_guide)}"
          if self.mode == "museum_community"
          else button_guide
      )
      self._header(f"🏛️ {title}", section_description)
      for label, description, command_name, runnable in self.MUSEUM_COMMANDS[self.mode]:
        usage_text = description.split("Usage: ", 1)[1] if "Usage: " in description else label
        if command_name == "weapon":
          usage_text = "a weapon <character>"
        elif command_name == "recommend":
          usage_text = "a recommend"
        callback = ((lambda i, name=command_name: self._run_command(i, name)) if runnable
                    else (lambda i, usage=usage_text: self._show_usage(i, usage)))
        self._section(label, description, "Run" if runnable else "View syntax", callback,
            "▶️" if runnable else "ℹ️",
            discord.ButtonStyle.success if runnable else discord.ButtonStyle.secondary)
      self._nav("Back to Categories", lambda i: self._switch(i, "museum"))
      localize_view(self, self.language)
      return

    if self.mode == "build":
      self._header(
          "✦ Per-game Build Data",
          "Use any channel; each command selects its own game. This page is for game-specific character Build Data. Use a build in the Museum Guide for ASTRIX's curated cross-game archive."
      )
      for alias, game in (("hsr", "Honkai: Star Rail"), ("gi", "Genshin Impact"), ("wuwa", "Wuthering Waves"), ("zzz", "Zenless Zone Zero"), ("ae", "Arknights: Endfield")):
        self._section(
            f"a {alias} [name]",
            f"Browse the {game} roster, or add a character name to open its Build Data entry with artwork and source links.",
            "Run",
            lambda i, cmd=alias: self._run_command(i, cmd),
            "▶️",
            discord.ButtonStyle.success,
        )
      self._nav("Back to Help", lambda i: self._switch(i, "home"))
      localize_view(self, self.language)
      return

    if self.mode == "suggestions":
      self._header("💡 Suggestions & Feedback", "Help shape the next version of ASTRIX. Submissions are private and reviewed by the owner.")
      self._section("Feature Request", "Suggest a new Museum system or quality-of-life improvement.", "Send", self._open_suggestion, "✨", discord.ButtonStyle.success)
      self._section("Balance Change", "Suggest changes to economy, rates, rewards or progression.", "Send", self._open_suggestion, "⚖️", discord.ButtonStyle.success)
      self._section("Bug Report", "Report a broken command or interaction and include steps to reproduce it.", "Send", self._open_suggestion, "🐛", discord.ButtonStyle.success)
      self._section("UI / UX", "Suggest layout, readability and interaction improvements.", "Send", self._open_suggestion, "🎨", discord.ButtonStyle.success)
      self._nav("Back to Help", lambda i: self._switch(i, "home"))

    localize_view(self, self.language)

  async def _open_language(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction, ephemeral=True, thinking=True)
    cog = bot.get_cog("MuseumGame")
    if cog is None:
      return await interaction.followup.send(self._copy("The Museum systems are still loading. Please try again."), ephemeral=True)
    from museum.views import LanguageSettingsView
    player = await _astrix_player_snapshot_for_async(self.uid)
    view = LanguageSettingsView(cog, self.uid, player.get("language", "en"))
    await interaction.followup.send(embed=view.build_embed(), view=view, ephemeral=True)

  async def _open_hub(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction, ephemeral=True, thinking=True)
    cog = bot.get_cog("MuseumGame")
    if cog is None:
      return await interaction.followup.send(self._copy("The Museum systems are still loading. Please try again."), ephemeral=True)
    from museum.views import MuseumHubView
    player = await _astrix_player_snapshot_for_async(self.uid)
    hub = MuseumHubView(
        cog, self.uid, interaction.user.display_name,
        language=player.get("language", "en"),
    )
    await interaction.followup.send(embed=hub.build_home_embed(player), view=hub, ephemeral=True)

  async def _open_suggestion(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await interaction.response.send_modal(SuggestionModal(
        interaction.message.jump_url if interaction.message else None,
        language=self.language,
    ))

  async def on_timeout(self):
    await _disable_bot_view_on_timeout(self)

@bot.hybrid_command(
    name="help",
    aliases=["guide", "manual"],
    description="Open the ASTRIX Help Center",
)
async def help_cmd(ctx: commands.Context):
  language = normalize_language(await _astrix_locale_for_async(ctx.author.id))
  view = HelpMenuView(str(ctx.author.id), language=language)
  view.message = await ctx.send(view=view)


@bot.tree.command(name="guide", description="Open the ASTRIX Help Center")
async def guide_slash_cmd(interaction: discord.Interaction):
  # Preserve the former hybrid /guide entry point while routing it to the
  # consolidated Help Center. Acknowledge before resolving the saved locale.
  await defer_interaction(interaction, thinking=True)
  language = normalize_language(await _astrix_locale_for_async(interaction.user.id))
  view = HelpMenuView(str(interaction.user.id), language=language)
  view.message = await interaction.followup.send(view=view, wait=True)


@bot.command(name="feedback_digest", hidden=True)
@commands.dm_only()
async def feedback_digest_cmd(ctx: commands.Context):
  if not await _is_bot_owner(ctx.author):
    return
  sent = await _deliver_feedback_digest(force=True)
  language = normalize_language(await _astrix_locale_for_async(ctx.author.id))
  if sent:
    await ctx.send(ui_text(language, "Feedback digest sent to your DMs."))
  else:
    await ctx.send(ui_text(language, "No new feedback to summarize, or the feedback store is unavailable."))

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
  if not maintenance_watchdog.is_running():
    maintenance_watchdog.start()


async def _record_runtime_error(guild_id: int | None, command_name: str, error_type: str):
  """Persist a privacy-minimized aggregate for admin diagnostics."""
  if not guild_id:
    return
  cog = bot.get_cog("CommunityReportsCog")
  if cog is None:
    return
  try:
    await asyncio.to_thread(
        cog.store.record_runtime_error, guild_id, command_name, error_type
    )
  except Exception as telemetry_error:
    # Telemetry must never break the original command error handler.
    print(f"[ASTRIX] Runtime error telemetry skipped: {type(telemetry_error).__name__}")


@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
  # Checks and argument conversion errors are expected user-facing failures,
  # not silent exits. Avoid replying twice when a command/check already sent
  # its own initial response; deferred interactions still need a follow-up.
  response_type = getattr(interaction.response, "type", None)
  deferred_types = {
      discord.InteractionResponseType.deferred_channel_message,
      discord.InteractionResponseType.deferred_message_update,
  }
  if interaction_is_done(interaction) and response_type not in deferred_types:
    return
  if not interaction_is_done(interaction):
    try:
      await defer_interaction(interaction, ephemeral=True, thinking=True)
    except (discord.HTTPException, AttributeError):
      return

  try:
    language = normalize_language(await _astrix_locale_for_async(interaction.user.id))
    if isinstance(error, app_commands.CommandOnCooldown):
      message = ui_text(language, "⏳ Slow down! Try again in **{seconds}s**.").format(
          seconds=f"{error.retry_after:.1f}"
      )
    elif error.__class__.__name__ == "BotMissingPermissions":
      missing = getattr(error, "missing_permissions", ()) or ()
      permissions = ", ".join(str(value).replace("_", " ").title() for value in missing)
      message = ui_text(
          language,
          "❌ ASTRIX is missing required permissions: {permissions}. Ask an administrator to check the bot role and channel overwrites.",
      ).format(permissions=permissions or "Discord permissions")
    elif error.__class__.__name__ == "NoPrivateMessage":
      message = ui_text(language, "❌ This command must be used inside a server, not in a DM.")
    elif isinstance(error, app_commands.TransformerError):
      message = ui_text(language, "❌ Invalid input. See `a help` for the usage.")
    elif isinstance(error, (app_commands.MissingPermissions, app_commands.CheckFailure)):
      message = ui_text(language, "❌ You don't have permission to use this command.")
    else:
      original = getattr(error, "original", error)
      command = getattr(interaction, "command", None)
      command_name = getattr(command, "qualified_name", None) or getattr(command, "name", "unknown")
      await _record_runtime_error(interaction.guild_id, command_name, type(original).__name__)
      print(f"[ASTRIX] Application command {command_name!r} failed: {type(original).__name__}")
      traceback.print_exception(type(original), original, original.__traceback__)
      message = ui_text(
          language,
          "Something went wrong while running that command. The error was recorded for the server admins.",
      )
    await interaction.followup.send(message, ephemeral=True)
  except (discord.Forbidden, discord.HTTPException):
    pass


@bot.event
async def on_command_error(ctx: commands.Context, error):
  language = normalize_language(await _astrix_locale_for_async(ctx.author.id))
  if isinstance(error, commands.CommandNotFound):
    raw = str(getattr(getattr(ctx, "message", None), "content", "") or "").strip()
    prefix = str(getattr(ctx, "prefix", "") or "")
    if prefix and raw.casefold().startswith(prefix.casefold()):
      raw = raw[len(prefix):].strip()
    typed = " ".join(raw.split()[:2]) or str(getattr(ctx, "invoked_with", "") or "unknown")
    typed = typed[:80]

    visible_commands = []
    for command in bot.walk_commands():
      current = command
      hidden = False
      while current is not None:
        if bool(getattr(current, "hidden", False)):
          hidden = True
          break
        current = getattr(current, "parent", None)
      if hidden:
        continue
      qualified = str(getattr(command, "qualified_name", "") or "").strip().casefold()
      if qualified:
        visible_commands.append(qualified)
      parent = getattr(command, "parent", None)
      for alias in (getattr(command, "aliases", None) or ()):
        alias_name = str(alias).strip().casefold()
        if not alias_name:
          continue
        visible_commands.append(
            f"{getattr(parent, 'qualified_name', '').strip().casefold()} {alias_name}".strip()
        )

    matches = difflib.get_close_matches(
        typed.casefold(), list(dict.fromkeys(visible_commands)), n=3, cutoff=0.48
    )
    command_label = discord.utils.escape_markdown(
        discord.utils.escape_mentions(typed)
    )
    message = ui_text(
        language,
        "❓ I don't recognize `a {command}`. Run `a help` to browse available commands.",
    ).format(command=command_label)
    if matches:
      suggestions = ", ".join(f"`a {name}`" for name in matches)
      message += "\n" + ui_text(
          language, "Closest matches: {suggestions}"
      ).format(suggestions=suggestions)
    return await ctx.send(
        message, delete_after=18, allowed_mentions=discord.AllowedMentions.none()
    )
  if isinstance(error, commands.NotOwner):
    return await ctx.send(
        ui_text(
            language,
            "🔒 This command is restricted to the ASTRIX bot owner. If you are the owner, ask the maintainer to verify `OWNER_ID` or `BOT_OWNER_ID` in Railway."
        ),
        delete_after=20,
    )
  if isinstance(error, commands.CommandOnCooldown):
    return await ctx.send(
        ui_text(language, "⏳ Slow down! Try again in **{seconds}s**.").format(
            seconds=f"{error.retry_after:.1f}"
        ),
        delete_after=5,
    )
  if isinstance(error, commands.MissingRequiredArgument):
    return await ctx.send(
        ui_text(
            language, "❌ Missing `{parameter}`. See `a help` for the usage."
        ).format(parameter=error.param.name),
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
        ui_text(language, "❌ Invalid input. See `a help` for the usage."), delete_after=12
    )
  if error.__class__.__name__ == "BotMissingPermissions":
    missing = getattr(error, "missing_permissions", ()) or ()
    permissions = ", ".join(str(value).replace("_", " ").title() for value in missing)
    return await ctx.send(
        ui_text(
            language,
            "❌ ASTRIX is missing required permissions: {permissions}. Ask an administrator to check the bot role and channel overwrites.",
        ).format(permissions=permissions or "Discord permissions"),
        delete_after=20,
    )
  if error.__class__.__name__ == "NoPrivateMessage":
    return await ctx.send(
        ui_text(language, "❌ This command must be used inside a server, not in a DM."),
        delete_after=12,
    )
  if isinstance(error, (commands.MissingPermissions, commands.CheckFailure)):
    return await ctx.send(
        ui_text(language, "❌ You don't have permission to use this command."),
        delete_after=10,
    )

  orig = getattr(error, "original", error)
  command_name = getattr(ctx.command, "qualified_name", None) or "unknown"
  await _record_runtime_error(
      getattr(ctx.guild, "id", None), command_name, type(orig).__name__
  )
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
      ui_text(
          language,
          "⚠️ Something went wrong with `{command}`. Please try again.{detail}",
      ).format(command=ctx.command, detail=detail),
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
