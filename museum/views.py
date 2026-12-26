import asyncio
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import hashlib
import io
import json
import os
import random
import re
import time

from urllib.parse import quote
from urllib.request import Request, urlopen
import discord
from museum.interaction_ui import AstrixView, AstrixLayoutView, AstrixModal
from discord.ext import commands
from museum.config import (
    ACHIEVEMENTS,
    GEODE_STONES,
    PULL_CONFIG,
    SHARD_CURRENCY,
    SHOP_ITEMS,
    TIER_CONFIG,
    TIER_ORDER,
)
from museum.arcade_progression import (
    COSMETIC_CATALOG,
    SEASON_MILESTONES,
    equip_cosmetic,
    season_for_week,
    unequip_cosmetic,
)
from museum.catalog import (
    GEODE_ARTWORK_FILES,
    CURIO_ARCHIVE_FILE,
    GEODE_ARTWORK_BY_NAME,
    ASTRIX_CURIO_ARCHIVE,
    norm_key,
    normalize_section,
    get_canonical_character_rarity,
    CHARACTER_DESCRIPTIONS,
    get_character_description,
    get_weapon_desc,
    get_curio_description,
    find_local_character_art,
    find_character_art,
    find_local_artwork,
    resolve_character_art_url,
    resolve_index_image_url,
    required_fragments_for_entry,
)
from museum.catalog_search import rank_catalog_entries
from PIL import Image, ImageDraw, ImageOps
from museum import ui_assets as _ui
from museum import stitch_renderers as _stitch_renderers
from museum.ui_assets import render_panel_image
from museum.i18n import LANGUAGES, language_text, normalize_language, localize_embed, localize_view, localize_modal, ui_text, translate_catalog_description
from museum.language_policy import SELECTABLE_LANGUAGE_CODES
from museum.phone_mode import is_phone_mode, get_saved_phone_mode
from museum.ui_policy import disable_view, defer_interaction, interaction_is_done, plan_action_rows, single_flight_view_callback, single_flight_callback, claim_view_interaction, release_view_interaction


def _ui_format(language: str | None, template: str, **values) -> str:
  """Format a registered UI template, then localize the rendered phrase."""
  return ui_text(language, template.format(**values))

# Shared bounded render caches: keep Museum artwork warm across command invocations.
@lru_cache(maxsize=16)
def _read_ap_cosmetic_asset(item_id: str) -> bytes | None:
  """Read one bundled AP cosmetic image; cache bytes for profile rerenders."""
  try:
    from museum.arcade_progression import COSMETIC_CATALOG
    item = COSMETIC_CATALOG.get(str(item_id))
    relative = item.get("image") if isinstance(item, dict) else None
    if not relative:
      return None
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), relative)
    with open(path, "rb") as handle:
      return handle.read()
  except (OSError, ImportError, TypeError):
    return None


_MUSEUM_GALLERY_CACHE: dict[tuple, bytes] = {}
_MUSEUM_BANNER_CACHE: dict[tuple, bytes] = {}
_ASTRIX_CURIO_IDS = frozenset(str(item.get("id") or "") for item in ASTRIX_CURIO_ARCHIVE)


def _is_current_supply_item(info: dict | None) -> bool:
  item = info if isinstance(info, dict) else {}
  section = str(item.get("section") or "").strip().lower()
  game = str(item.get("game") or "").strip().upper()
  if section in {"character", "characters"} or section in ARMAMENT_SECTIONS:
    return True
  return (
      game == "ASTRIX"
      and section in {"curio", "curios"}
      and str(item.get("id") or "") in _ASTRIX_CURIO_IDS
  )


def _player_preference_snapshot(cog, user_id):
  """Read only one player's cached preferences, avoiding a full-save deepcopy."""
  if cog is None:
    return {}
  try:
    loader = getattr(cog, "_load_player_snapshot", None)
    if callable(loader):
      player = loader(str(user_id))
      return player if isinstance(player, dict) else {}
    data = cog._load_saves()
    player = cog._get_player(str(user_id), data)
    return player if isinstance(player, dict) else {}
  except Exception as exc:
    print(f"[ASTRIX] Player preference lookup fallback: {type(exc).__name__}: {exc}")
    return {}


def _saved_locale(cog, user_id):
  player = _player_preference_snapshot(cog, user_id)
  return normalize_language(player.get("language"))


def _saved_phone_mode(cog, user_id) -> bool:
  """Read the canonical explicit Phone Mode preference for this player."""
  return get_saved_phone_mode(cog, user_id)


def _view_locale(view) -> str:
  """Resolve the saved locale from a view, modal, or its owning parent view."""
  candidates = [view]
  for attr in ("index_view", "picker", "team_view", "inventory_view", "collection_view", "parent_view", "view"):
    try:
      nested = getattr(view, attr, None)
      if nested is not None and nested not in candidates:
        candidates.append(nested)
    except Exception:
      pass
  for candidate in candidates:
    try:
      direct = getattr(candidate, "language", None)
      if direct:
        return normalize_language(direct)
      player = getattr(candidate, "player", None)
      if isinstance(player, dict) and player.get("language"):
        return normalize_language(player.get("language"))
      cog = getattr(candidate, "cog", None) or getattr(candidate, "museum", None)
      uid = (
          getattr(candidate, "uid", None)
          or getattr(candidate, "user_id", None)
          or getattr(candidate, "owner_id", None)
      )
      if cog is not None and uid is not None:
        player = _player_preference_snapshot(cog, uid)
        return normalize_language(player.get("language"))
    except Exception:
      continue
  return "en"

async def _localized_interaction_send(interaction, language, content=None, **kwargs):
  """Translate ephemeral feedback and all accompanying Discord UI payloads."""
  locale = normalize_language(language)
  if isinstance(content, str):
    content = ui_text(locale, content)
  if kwargs.get("embed") is not None:
    kwargs["embed"] = localize_embed(kwargs["embed"], locale)
  if isinstance(kwargs.get("embeds"), (list, tuple)):
    kwargs["embeds"] = [localize_embed(item, locale) for item in kwargs["embeds"]]
  if kwargs.get("view") is not None:
    localize_view(kwargs["view"], locale)
  # Some callbacks acknowledge first (defer/modal workflows) and only
  # discover that they need to send feedback afterwards. A second initial
  # response raises InteractionResponded and hides the useful error message.
  if interaction_is_done(interaction):
    followup = getattr(interaction, "followup", None)
    sender = getattr(followup, "send", None)
    if not callable(sender):
      raise AttributeError("acknowledged interaction has no follow-up sender")
    return await sender(content, **kwargs)
  return await interaction.response.send_message(content, **kwargs)


async def _localized_followup_send(interaction, language, content=None, **kwargs):
  """Translate follow-up feedback and all accompanying Discord UI payloads."""
  locale = normalize_language(language)
  if isinstance(content, str):
    content = ui_text(locale, content)
  if kwargs.get("embed") is not None:
    kwargs["embed"] = localize_embed(kwargs["embed"], locale)
  if isinstance(kwargs.get("embeds"), (list, tuple)):
    kwargs["embeds"] = [localize_embed(item, locale) for item in kwargs["embeds"]]
  if kwargs.get("view") is not None:
    localize_view(kwargs["view"], locale)
  return await interaction.followup.send(content, **kwargs)


async def _localized_response_edit(interaction, language, **kwargs):
  locale = normalize_language(language)
  if kwargs.get("embed") is not None:
    kwargs["embed"] = localize_embed(kwargs["embed"], locale)
  if isinstance(kwargs.get("embeds"), (list, tuple)):
    kwargs["embeds"] = [localize_embed(item, locale) for item in kwargs["embeds"]]
  if kwargs.get("view") is not None:
    localize_view(kwargs["view"], locale)
  return await interaction.response.edit_message(**kwargs)


async def _localized_message_edit(message, language, **kwargs):
  locale = normalize_language(language)
  if kwargs.get("embed") is not None:
    kwargs["embed"] = localize_embed(kwargs["embed"], locale)
  if isinstance(kwargs.get("embeds"), (list, tuple)):
    kwargs["embeds"] = [localize_embed(item, locale) for item in kwargs["embeds"]]
  if kwargs.get("view") is not None:
    localize_view(kwargs["view"], locale)
  return await message.edit(**kwargs)


async def _localized_original_edit(interaction, language, **kwargs):
  locale = normalize_language(language)
  if kwargs.get("embed") is not None:
    kwargs["embed"] = localize_embed(kwargs["embed"], locale)
  if isinstance(kwargs.get("embeds"), (list, tuple)):
    kwargs["embeds"] = [localize_embed(item, locale) for item in kwargs["embeds"]]
  if kwargs.get("view") is not None:
    localize_view(kwargs["view"], locale)
  return await interaction.edit_original_response(**kwargs)


def _panel_discord_file(kind: str, headline: str, subtitle: str, metrics: list[str], width: int = 960, filename: str | None = None, language: str = "en") -> tuple[discord.File, bytes]:
  image = render_panel_image(kind, headline, subtitle, metrics, width=width, language=language)
  buffer = io.BytesIO()
  # Compress generated panels aggressively; Discord rejects oversized uploads.
  image.save(buffer, format="PNG", optimize=True, compress_level=9)
  payload = buffer.getvalue()
  return discord.File(io.BytesIO(payload), filename=filename or f"astrix_{kind}.png"), payload


GITHUB_OWNER_REPO = "Astrix2815/ASTRIX"
GITHUB_BRANCH = "main"

def _geode_artwork_url(stone_key: str) -> str | None:
  filename = GEODE_ARTWORK_FILES.get(str(stone_key or "").strip().lower())
  if not filename:
    return None
  return (
      f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/"
      f"{GITHUB_BRANCH}/geode/{filename}?v=20261213-astrix-curio-geode2"
  )

try:
  from museum.abilities import (
      compute_team_loadout_buffs as _compute_team_loadout_buffs,
      evaluate_slot_loadout as _evaluate_slot_loadout,
      format_character_display_name as _format_character_display_name,
      get_character_ability as _get_character_ability,
  )
except Exception:
  _compute_team_loadout_buffs = None
  _evaluate_slot_loadout = None
  _format_character_display_name = None
  _get_character_ability = None

DEFAULT_FALLBACK_CHARACTERS = [
    "Sunday",
    "Robin",
    "Saber",
    "Firefly",
    "Silver Wolf",
    "Jing Yuan",
    "Hu Tao",
    "The Herta",
]

SUPPORTED_GAMES = ["HSR", "GI", "WUWA", "ZZZ", "AE"]

ARMAMENT_SECTIONS = frozenset({
    "armaments",
    "weapons",
    "light cones",
    "lightcones",
    "w-engines",
    "wengines",
    "signature",
    "signatures",
})

RELIC_CURIO_SECTIONS = frozenset({
    "relics",
    "relic",
    "curios",
    "curio",
    "artifacts",
    "artifact",
    "curios & relics",
    "relics & curios",
})

def _normalize_team_slots(raw_team) -> list[str]:
  """Preserve slot positions; blank entries must never shift later characters."""
  raw = raw_team if isinstance(raw_team, list) else []
  slots = [
      format_character_display_name(value.strip())
      if isinstance(value, str) and value.strip()
      else ""
      for value in raw[:4]
  ]
  return slots + [""] * (4 - len(slots))


def _team_banner_cache_signature(banner_entries: list[dict], team_buffs: dict | None):
  """Build a hashable signature from only the scalar stats drawn on the banner."""
  entry_sig = tuple(
      (
          entry.get("name", ""),
          entry.get("game", ""),
          entry.get("rarity", ""),
          entry.get("image_path") or "",
          entry.get("image_url") or "",
          entry.get("ability_name", ""),
          entry.get("ability_desc", ""),
          entry.get("armament", ""),
          bool(entry.get("empty")),
          bool(entry.get("selected")),
      )
      for entry in banner_entries
  )
  buffs = team_buffs if isinstance(team_buffs, dict) else {}
  buff_sig = tuple(
      (key, str(buffs.get(key, 0)))
      for key in ("coin_mult", "luck_mult", "synergy_flat", "extra_drop")
  )
  return entry_sig, buff_sig


_REMOTE_IMG_BYTES_CACHE: dict[str, bytes] = {}
_REMOTE_IMG_FAIL_CACHE: dict[str, float] = {}
_REMOTE_IMG_FAIL_TTL = 30.0
_ART_WALK_CACHE: dict[str, tuple[float, list[str]]] = {}
_ART_WALK_TTL = 30.0
_AUTO_TIER_CACHE: dict[str, str] = {}
_AUTO_TIER_FILE = os.path.join("data", "auto_assigned_tiers.json")


def _load_persisted_tiers() -> dict[str, str]:
  global _AUTO_TIER_CACHE
  if _AUTO_TIER_CACHE:
    return _AUTO_TIER_CACHE
  if os.path.isfile(_AUTO_TIER_FILE):
    try:
      with open(_AUTO_TIER_FILE, "r", encoding="utf-8") as f:
        loaded = json.load(f)
      if isinstance(loaded, dict):
        _AUTO_TIER_CACHE = {
            str(k): str(v) for k, v in loaded.items() if isinstance(v, str)
        }
    except Exception:
      pass
  return _AUTO_TIER_CACHE


def _save_persisted_tiers() -> None:
  try:
    os.makedirs(os.path.dirname(_AUTO_TIER_FILE), exist_ok=True)
    with open(_AUTO_TIER_FILE, "w", encoding="utf-8") as f:
      json.dump(_AUTO_TIER_CACHE, f, ensure_ascii=False, indent=2)
  except Exception:
    pass


def _get_tier_weight_map() -> dict[str, float]:
  default_weights = {
      "Mythic": 0.1,
      "Legendary": 2.9,
      "Epic": 12.0,
      "Rare": 25.0,
      "Uncommon": 25.0,
      "Common": 35.0,
  }
  order = (
      list(TIER_ORDER)
      if TIER_ORDER
      else ["Mythic", "Legendary", "Epic", "Rare", "Uncommon", "Common"]
  )
  weights: dict[str, float] = {}
  for t in order:
    w = TIER_CONFIG.get(t, {}).get("weight")
    if w is not None:
      try:
        weights[t] = max(0.0, float(w))
        continue
      except Exception:
        pass
    weights[t] = default_weights.get(t, 5.0)
  return weights


def assign_auto_tier(
    key: str,
    existing_rarity: str | None = None,
    force_reroll: bool = False,
) -> str:
  valid_tiers = set(TIER_CONFIG.keys()) | {
      "Mythic",
      "Legendary",
      "Epic",
      "Rare",
      "Uncommon",
      "Common",
  }
  # "Common" is a valid catalog value, not a signal to reroll.
  if (
      not force_reroll
      and existing_rarity
      and existing_rarity in valid_tiers
  ):
    return existing_rarity

  tiers_store = _load_persisted_tiers()
  norm_key = re.sub(r"[^a-z0-9_]+", "_", (key or "").strip().lower()).strip("_")
  if not force_reroll and norm_key and norm_key in tiers_store:
    cached_t = tiers_store[norm_key]
    if cached_t in valid_tiers:
      return cached_t

  w_map = _get_tier_weight_map()
  candidates = list(w_map.keys())
  weights = [max(0.0, w_map[t]) for t in candidates]
  if sum(weights) <= 0:
    chosen = "Common"
  else:
    seed_val = int(
        hashlib.md5(f"{norm_key}:{time.time_ns()}".encode("utf-8")).hexdigest(),
        16,
    )
    rng = random.Random(seed_val)
    chosen = rng.choices(candidates, weights=weights, k=1)[0]

  if norm_key:
    tiers_store[norm_key] = chosen
    _save_persisted_tiers()
  return chosen


def _prettify_stem_name(stem: str) -> str:
  cleaned = re.sub(r"[-_]+", " ", (stem or "").strip())
  cleaned = re.sub(r"\s+", " ", cleaned).strip()
  if not cleaned:
    return "Unknown"
  return " ".join(w.capitalize() if w.islower() else w for w in cleaned.split(" "))


def safe_add_fields(
    embed: discord.Embed,
    title: str,
    lines: list[str],
    inline: bool = False,
):
  if not lines:
    embed.add_field(name=title, value="*None*", inline=inline)
    return

  chunks = []
  cur = ""
  for line in lines:
    line_str = str(line)
    if len(line_str) > 1000:
      line_str = line_str[:997] + "..."
    candidate = f"{cur}\n{line_str}" if cur else line_str
    if len(candidate) > 1020:
      chunks.append(cur)
      cur = line_str
    else:
      cur = candidate
  if cur:
    chunks.append(cur)

  for idx, chunk in enumerate(chunks):
    field_name = title if idx == 0 else f"{title} (cont. {idx + 1})"
    embed.add_field(name=field_name, value=chunk, inline=inline)


def _load_pil_font(size: int, bold: bool = False, mono: bool = False):
  return _ui.load_font(int(size), bool(bold), bool(mono))


def _wrap_text_to_width(
    draw, text: str, font, max_w: int, max_lines: int = 4
) -> list[str]:
  txt = " ".join((text or "").split()).strip()
  if not txt or max_lines <= 0:
    return []

  words = txt.split(" ")
  lines: list[str] = []
  cur = ""
  truncated = False

  for w in words:
    trial = f"{cur} {w}".strip() if cur else w
    box = draw.textbbox((0, 0), trial, font=font)
    if (box[2] - box[0]) <= max_w:
      cur = trial
    else:
      if cur:
        lines.append(cur)
        if len(lines) >= max_lines:
          truncated = True
          break
        cur = w
      else:
        clipped = w
        while clipped:
          c_box = draw.textbbox((0, 0), clipped + "…", font=font)
          if (c_box[2] - c_box[0]) <= max_w or len(clipped) <= 1:
            break
          clipped = clipped[:-1]
        lines.append(clipped + ("…" if len(w) > 1 else ""))
        if len(lines) >= max_lines:
          truncated = True
          cur = ""
          break
        cur = ""

  if not truncated and cur:
    lines.append(cur)

  if len(lines) > max_lines:
    lines = lines[:max_lines]
    truncated = True

  if truncated and lines:
    last = lines[-1].rstrip("…")
    while last:
      t_box = draw.textbbox((0, 0), last + "…", font=font)
      if (t_box[2] - t_box[0]) <= max_w or len(last) <= 1:
        break
      last = last[:-1]
    lines[-1] = (last + "…") if last else "…"

  return lines


def _player_lock(cog, uid: str):
  """Per-player async lock if the cog provides one, else a no-op context.

  Use as ``async with _player_lock(self.cog, uid):`` around load -> mutate -> save.
  Never hold it across a defer or any network call.
  """
  getter = getattr(cog, "_user_lock", None)
  if callable(getter):
    try:
      lock = getter(uid)
      if hasattr(lock, "__aenter__"):
        return lock
    except Exception:
      pass
  return _NullAsyncLock()


def _global_lock(cog):
  """Lock for data shared by all players (fissure cooldown / global event).

  Uses cog._global_lock() when the cog provides it (Task B), else a no-op.
  Always take it BEFORE _player_lock, never after.
  """
  getter = getattr(cog, "_global_lock", None)
  if callable(getter):
    try:
      lock = getter()
      if hasattr(lock, "__aenter__"):
        return lock
    except Exception:
      pass
  return _NullAsyncLock()


class _NullAsyncLock:
  async def __aenter__(self):
    return self

  async def __aexit__(self, *exc):
    return False


def _is_valid_profile_avatar(payload: bytes | None) -> bool:
  if not payload:
    return False
  try:
    with Image.open(io.BytesIO(payload)) as avatar:
      avatar.verify()
    return True
  except Exception:
    return False


async def _read_profile_avatar(member) -> bytes | None:
  """Prefer a static PNG of the server avatar, then try Discord's other avatars."""
  assets = []
  # Explicitly prioritize the server-specific profile avatar. Animated guild
  # avatars are converted to a static PNG so Pillow can render them reliably.
  guild_asset = getattr(member, "guild_avatar", None)
  if guild_asset is not None:
    try:
      if guild_asset.is_animated():
        guild_asset = guild_asset.with_static_format("png")
    except Exception:
      pass
    assets.append(guild_asset)

  for attr in ("display_avatar", "avatar", "default_avatar"):
    asset = getattr(member, attr, None)
    if asset is None:
      continue
    try:
      if asset.is_animated():
        asset = asset.with_static_format("png")
    except Exception:
      pass
    assets.append(asset)

  seen = set()
  for asset in assets:
    url = str(getattr(asset, "url", "") or "")
    if not url or url in seen:
      continue
    seen.add(url)
    try:
      payload = await asyncio.wait_for(asset.read(), timeout=9.0)
      if _is_valid_profile_avatar(payload):
        return payload
    except Exception:
      pass
    try:
      payload = await asyncio.to_thread(_fetch_remote_bytes, url)
      if _is_valid_profile_avatar(payload):
        return payload
    except Exception:
      pass
  return None


def _fetch_remote_bytes(url: str) -> bytes | None:
  if not url or not url.startswith(("http://", "https://")):
    return None
  if url in _REMOTE_IMG_BYTES_CACHE:
    return _REMOTE_IMG_BYTES_CACHE[url]
  failed_at = _REMOTE_IMG_FAIL_CACHE.get(url)
  if failed_at is not None:
    if time.monotonic() - failed_at < _REMOTE_IMG_FAIL_TTL:
      return None
    _REMOTE_IMG_FAIL_CACHE.pop(url, None)
  try:
    req = Request(url, headers={"User-Agent": "ASTRIX-Bot/1.0"})
    with urlopen(req, timeout=8.0) as resp:
      if resp.status == 200:
        content_length = resp.headers.get("Content-Length")
        if content_length and int(content_length) > 6 * 1024 * 1024:
          _REMOTE_IMG_FAIL_CACHE[url] = time.monotonic()
          return None
        data = resp.read(6 * 1024 * 1024 + 1)
        if data and len(data) <= 6 * 1024 * 1024:
          if len(_REMOTE_IMG_BYTES_CACHE) >= 64:
            _REMOTE_IMG_BYTES_CACHE.clear()
          _REMOTE_IMG_BYTES_CACHE[url] = data
          return data
  except Exception:
    _REMOTE_IMG_FAIL_CACHE[url] = time.monotonic()
  return None


def _open_entry_art(entry: dict) -> Image.Image | None:
  img_path = entry.get("image_path") or entry.get("local_image")
  if img_path and os.path.isfile(img_path):
    try:
      with Image.open(img_path) as src:
        return src.convert("RGBA")
    except Exception:
      pass

  img_url = entry.get("image_url")
  if isinstance(img_url, str) and img_url.startswith(("http://", "https://")):
    raw = _fetch_remote_bytes(img_url)
    if raw:
      try:
        with Image.open(io.BytesIO(raw)) as src:
          return src.convert("RGBA")
      except Exception:
        pass
  return None


def _render_clean_team_banner(banner_entries: list[dict], team_buffs: dict | None = None,
                              language: str = "en", phone_mode: bool = False) -> bytes:
  image = _stitch_renderers.render_team_banner(
      banner_entries, image_loader=_open_entry_art, team_buffs=team_buffs,
      phone_mode=phone_mode, _locale=language
  )
  return _stitch_renderers.to_png_bytes(image)


if "format_character_display_name" not in globals():

  def format_character_display_name(name: str) -> str:
    if callable(_format_character_display_name):
      try:
        return _format_character_display_name(name)
      except Exception:
        pass
    return (name or "").strip()


if "get_character_ability" not in globals():

  def get_character_ability(name: str) -> dict:
    if callable(_get_character_ability):
      try:
        res = _get_character_ability(name)
        if isinstance(res, dict):
          return res
      except Exception:
        pass
    return {"name": "Field Buff", "desc": "Boosts expedition output."}


if "evaluate_slot_loadout" not in globals():

  def evaluate_slot_loadout(member_name: str, wep_name: str | None) -> dict:
    if callable(_evaluate_slot_loadout):
      try:
        res = _evaluate_slot_loadout(member_name, wep_name)
        if isinstance(res, dict):
          return res
      except Exception:
        pass
    return {"label": "Equipped" if wep_name else "None"}


if "compute_team_loadout_buffs" not in globals():

  def compute_team_loadout_buffs(team: list[str], eq_map: dict) -> dict:
    if callable(_compute_team_loadout_buffs):
      try:
        res = _compute_team_loadout_buffs(team, eq_map)
        if isinstance(res, dict):
          return res
      except Exception:
        pass
    return {
        "coin_mult": 0.0,
        "luck_mult": 0.0,
        "synergy_flat": 0.0,
        "extra_drop": 0,
    }


def _walk_art_folder(folder: str) -> list[str]:
  now = time.monotonic()
  cached = _ART_WALK_CACHE.get(folder)
  if cached and (now - cached[0]) < _ART_WALK_TTL:
    return cached[1]
  exts = (".png", ".jpg", ".jpeg", ".webp")
  found: list[str] = []
  for root, _, files in os.walk(folder):
    for fn in files:
      if fn.lower().endswith(exts):
        found.append(os.path.join(root, fn))
  _ART_WALK_CACHE[folder] = (now, found)
  return found


def _scan_local_image_entries(
    game_filter: str | None = None,
) -> list[dict]:
  roots = ["images", "assets"]
  skip_markers = (
      "lightcone",
      "light_cones",
      "weapons",
      "weapon",
      "armaments",
      "armament",
      "relics",
      "curios",
  )
  entries: list[dict] = []
  seen_keys: set[tuple[str, str]] = set()

  for base_root in roots:
    if not os.path.isdir(base_root):
      continue
    for full_path in _walk_art_folder(base_root):
      rel_parts = [
          p.lower()
          for p in os.path.normpath(full_path).split(os.sep)
          if p
      ]
      low_path = "/".join(rel_parts)
      if any(m in rel_parts for m in skip_markers):
        continue

      detected_game = None
      for g in SUPPORTED_GAMES:
        if g.lower() in rel_parts:
          detected_game = g
          break
      if not detected_game:
        detected_game = "HSR"

      if game_filter and game_filter != "All":
        if detected_game.upper() != game_filter.upper():
          continue

      stem = os.path.splitext(os.path.basename(full_path))[0]
      if not stem or stem.startswith("."):
        continue
      norm_stem = re.sub(r"[^a-z0-9]", "", stem.lower())
      dedup_key = (detected_game.upper(), norm_stem)
      if dedup_key in seen_keys:
        continue
      seen_keys.add(dedup_key)

      disp_name = format_character_display_name(_prettify_stem_name(stem))
      canonical_tier = get_canonical_character_rarity(stem)
      tier = canonical_tier or assign_auto_tier(
          f"{detected_game.lower()}_{norm_stem}",
          existing_rarity=None,
      )
      entries.append({
          "name": disp_name,
          "game": detected_game,
          "section": "Characters",
          "rarity": tier,
          "subtitle": f"{detected_game} Character",
          "lore": (
              get_character_description(disp_name, stem, norm_stem)
              or ""
          ),
          "local_image": full_path,
          "image_url": (
              f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}/"
              f"{low_path}"
          ),
      })
  return entries


if "_find_image_file_by_stems" not in globals():

  def _find_image_file_by_stems(
      name: str, game: str = "HSR", section: str = "Characters"
  ) -> str | None:
    # Use the shared category-aware resolver before legacy character scanning.
    try:
      catalog_match = find_local_artwork(
          name, {"game": game, "section": section}
      )
      if catalog_match and os.path.isfile(catalog_match):
        return catalog_match
    except Exception:
      pass
    slug = re.sub(r"[^a-z0-9]", "", (name or "").lower())
    # Character variants such as "Silver Wolf LV.999" reuse the base
    # character artwork when no dedicated variant image exists.
    base_slug = re.sub(r"(?:lv|level)\d+$", "", slug)
    slug_candidates = tuple(dict.fromkeys(
        value for value in (slug, base_slug) if value
    ))
    g_slug = re.sub(r"[^a-z0-9]", "", (game or "").lower())
    search_dirs = [
        f"assets/{g_slug}/character",
        f"images/{g_slug}/character",
        f"assets/{g_slug}",
        f"images/{g_slug}",
        "assets/characters",
        "images/characters",
        "assets",
        "images",
    ]
    skip_markers = ("lightcone", "light_cones", "weapons", "armaments")
    for folder in search_dirs:
      if not os.path.isdir(folder):
        continue
      for full_path in _walk_art_folder(folder):
        low_path = full_path.replace("\\", "/").lower()
        if any(f"/{m}/" in low_path for m in skip_markers):
          continue
        stem = re.sub(
            r"[^a-z0-9]",
            "",
            os.path.splitext(os.path.basename(full_path))[0].lower(),
        )
        if any(stem == candidate or candidate in stem
               for candidate in slug_candidates):
          return full_path
    return None


if "find_local_character_art" not in globals():

  def find_local_character_art(name: str, info: dict | None = None) -> str | None:
    local_img = (info or {}).get("local_image")
    if local_img and os.path.isfile(local_img):
      return local_img
    return _find_image_file_by_stems(name, (info or {}).get("game", "HSR"))


if "find_character_art" not in globals():

  def find_character_art(name: str, info: dict | None = None) -> str | None:
    return find_local_character_art(name, info)


if "resolve_character_art_url" not in globals():

  def resolve_character_art_url(
      name: str, info: dict | None = None, cog=None
  ) -> str | None:
    url = (info or {}).get("image_url") or (info or {}).get("art_url")
    if isinstance(url, str) and url.startswith(("http://", "https://")):
      return url
    return None


if "render_team_banner" not in globals():

  def render_team_banner(banner_entries: list[dict], max_slots: int = 4,
                         language: str = "en") -> bytes:
    return _render_clean_team_banner((banner_entries or [])[:max_slots], language=language)


async def _disable_view_on_timeout(view):
  """Disable stale controls, including nested LayoutView components."""
  disable_view(view)
  message = getattr(view, "message", None)
  if message is not None:
    try:
      await _localized_message_edit(message, _view_locale(view), view=view)
    except (discord.NotFound, discord.HTTPException):
      pass


class PullBannerView(AstrixView):

  SINGLE_COST = int(PULL_CONFIG.get("coins", {}).get("single", 450))
  PITY_CAP = 10
  TIER_FILTERS = ["All", "Mythic", "Legendary", "Epic", "Rare", "Common"]
  CURRENCY_CHOICES = [
      ("coins", "Coins", "🪙"),
      ("shards", "Astral Shards", "💠"),
  ]

  def __init__(
      self,
      cog=None,
      user_id: int | str = 0,
      results: list[dict | str] | None = None,
      currency: str = "coins",
      title: str = "✨ Astral Pull Showcase",
      description: str = "",
      phone_mode: bool | None = None,
      language: str | None = None,
      **kwargs,
  ):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.language = (
        normalize_language(language)
        if language is not None
        else (_saved_locale(cog, self.uid) if cog is not None else "en")
    )
    raw_results = (
        results
        if results is not None
        else (kwargs.get("entries") or kwargs.get("items") or [])
    )
    self.results = list(raw_results)
    cur_raw = currency or kwargs.get("cur") or kwargs.get("mode") or "coins"
    cur_low = str(cur_raw).strip().lower()
    self.currency = (
        "shards"
        if cur_low in ("shards", "shard", "astral_shards", "astral")
        else "coins"
    )
    self.title = title
    self.description = description
    self.game_filter = "All"
    self.tier_filter = "All"
    self.page = 0
    self.phone_mode = (
        bool(phone_mode)
        if phone_mode is not None
        else _saved_phone_mode(cog, self.uid)
    )
    self.per_page = 1 if self.phone_mode else 4
    self.cursor = 0
    # Phone Mode opens each result directly, so no extra item-picker row is needed.
    self.show_detail = self.phone_mode
    self._rebuild_controls()

  async def _refresh_saved_preferences(self) -> bool:
    """Apply the latest explicit Phone/PC and language choices before rebuilding."""
    if self.cog is None or not self.uid or self.uid == "0":
      return False
    try:
      loader = getattr(self.cog, "_load_player_snapshot", None)
      if callable(loader):
        player = await asyncio.to_thread(loader, self.uid)
      else:
        data = await asyncio.to_thread(self.cog._load_saves)
        player = self.cog._get_player(self.uid, data)
      if not isinstance(player, dict):
        return False
      next_phone = is_phone_mode(player)
      next_language = normalize_language(player.get("language", self.language))
    except Exception:
      return False

    changed = next_phone != self.phone_mode or next_language != self.language
    if not changed:
      return False
    was_phone = self.phone_mode
    self.phone_mode = next_phone
    self.per_page = 1 if next_phone else 4
    self.language = next_language
    self.page = 0
    self.cursor = 0
    if next_phone != was_phone:
      self.show_detail = next_phone
    self._rebuild_controls()
    return True

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if self.uid and self.uid != "0" and str(interaction.user.id) != self.uid:
      await _localized_interaction_send(interaction, _view_locale(self), 
          "❌ This pull banner belongs to another curator.", ephemeral=True
      )
      return False
    return True

  def _pack_cost(self, count: int) -> int:
    if self.cog and hasattr(self.cog, "_get_pull_cost"):
      try:
        return int(self.cog._get_pull_cost(self.currency, count))
      except Exception:
        pass
    cfg = PULL_CONFIG.get(self.currency, PULL_CONFIG["coins"])
    single = int(cfg.get("single", 450 if self.currency == "coins" else 6))
    ten = int(cfg.get("ten", single * 9))
    fifty = int(cfg.get("fifty", ten * 5))
    if count == 50:
      return fifty
    if count == 10:
      return ten
    return single * max(1, int(count))

  def _currency_short(self) -> str:
    return "Shards" if self.currency == "shards" else "Coins"

  def _currency_label(self) -> str:
    return "Astral Shards" if self.currency == "shards" else "Coins"

  def _get_tier_rates(self) -> list[tuple[str, float]]:
    cfg = PULL_CONFIG.get(self.currency, PULL_CONFIG["coins"])
    weights_map = cfg.get("tier_weights") or _get_tier_weight_map()
    ordered_tiers = [t for t in reversed(TIER_ORDER) if t in weights_map] + [
        t for t in weights_map if t not in TIER_ORDER
    ]
    raw_weights = {
        t: max(0.0, float(weights_map.get(t, 0.0))) for t in ordered_tiers
    }
    total_w = sum(raw_weights.values())
    if total_w <= 0:
      return [(t, 0.0) for t in ordered_tiers]
    return [(t, (raw_weights[t] / total_w) * 100.0) for t in ordered_tiers]

  def _format_rate_pct(self, pct: float) -> str:
    if 0 < pct < 0.1:
      return f"{pct:.2f}%"
    return f"{pct:.1f}%"

  def _build_pity_line(self) -> str:
    cfg = PULL_CONFIG.get(self.currency, PULL_CONFIG["coins"])
    pity_caps = cfg.get("pity_caps") or {
        "Epic": self.PITY_CAP,
        "Legendary": 50,
        "Mythic": 100,
    }
    player_pity = {}
    if (
        self.cog
        and hasattr(self.cog, "_load_saves")
        and hasattr(self.cog, "_get_player")
    ):
      try:
        p = self.cog._get_player(self.uid, self.cog._load_saves())
        if isinstance(p.get("pity_tiers"), dict):
          player_pity = p["pity_tiers"]
        elif "pity" in p:
          player_pity = {"Epic": int(p.get("pity", 0))}
      except Exception:
        player_pity = {}

    parts = []
    for tier_name in ("Epic", "Legendary", "Mythic"):
      if tier_name in pity_caps:
        cap = int(pity_caps[tier_name])
        cur = int(player_pity.get(tier_name, 0))
        parts.append(f"{ui_text(self.language, tier_name)}: **{cur}/{cap}**")
    full_counter = 0
    if self.cog and hasattr(self.cog, "_load_player_snapshot"):
      try:
        snapshot = self.cog._load_player_snapshot(self.uid)
        full_counter = max(0, min(1000, int(snapshot.get("full_character_pity", 0))))
      except Exception:
        full_counter = 0
    filled = min(10, full_counter // 100)
    progress_bar = "▰" * filled + "▱" * (10 - filled)
    if full_counter >= 1000:
      full_status = ui_text(self.language, "GUARANTEED")
    elif full_counter >= 900:
      full_status = ui_text(self.language, "Soft pity active")
    else:
      full_status = ui_text(self.language, "Soft pity at 900")
    full_heading = _ui_format(self.language, "Full Character Pity (Shards): **{current}/1,000**", current=f"{full_counter:,}")
    natural_rates = ui_text(
        self.language,
        "Natural full drop chance after a Character is rolled (Coins / Shards): "
        "Common 1.80% / 2.25% · Rare 1.00% / 1.25% · Epic 0.40% / 0.50% · "
        "Legendary 0.18% / 0.225% · Mythic 0.08% / 0.10%.",
    )
    full_line = f"\n{full_heading}\n{progress_bar} · {full_status}\n{natural_rates}"
    soft = cfg.get("soft_pity") or {}
    soft_note = ""
    if soft.get("start"):
      soft_note = "\n" + _ui_format(
          self.language,
          "Soft pity: {tier} rate increases by {step}% per pull starting at pull {start}",
          tier=ui_text(self.language, str(soft.get("tier", "Mythic"))),
          step=f"{soft.get('step', 1):g}",
          start=soft.get("start"),
      )
    prefix = ui_text(self.language, "Pity:")
    tier_line = " • ".join(parts) if parts else f"**{0}/{self.PITY_CAP}**"
    return f"{prefix} {tier_line}{soft_note}{full_line}"

  def _build_rates_and_counts_line(self, all_items: list[dict]) -> str:
    tier_counts: dict[str, int] = {}
    for it in all_items:
      r = str(it.get("rarity", "Common"))
      tier_counts[r] = tier_counts.get(r, 0) + 1

    rates = self._get_tier_rates()
    seg = []
    for t_name, pct in rates:
      em = TIER_CONFIG.get(t_name, {}).get("emoji", "•")
      cnt = tier_counts.get(t_name, 0)
      seg.append(f"{em} {ui_text(self.language, t_name)} (`{self._format_rate_pct(pct)}`): **{cnt}**")
    return ui_text(self.language, "Rates:") + " " + " • ".join(seg)

  @staticmethod
  def _rarity_rank(rarity: str) -> int:
    order = (
        list(TIER_ORDER)
        if TIER_ORDER
        else ["Mythic", "Legendary", "Epic", "Rare", "Uncommon", "Common"]
    )
    try:
      return order.index(rarity)
    except ValueError:
      return len(order)

  def _normalized_entries(self) -> list[dict]:
    pool = getattr(self.cog, "artifact_pool", {}) or {} if self.cog else {}
    out = []
    for entry in self.results:
      if isinstance(entry, str):
        clean_name = re.sub(r"\s*\(.*?\)\s*$", "", entry).strip()
        raw_name = clean_name if clean_name in pool else entry
        info = pool.get(raw_name, {})
        name = raw_name or entry
        tag = ""
      elif isinstance(entry, dict):
        name = entry.get("name") or entry.get("item") or "Unknown"
        info = {**pool.get(name, {}), **entry}
        tag = str(info.get("tag") or "")
      else:
        continue

      game = str(info.get("game") or "HSR")
      section = str(info.get("section") or "Characters")
      # Always resolve from the current category artwork index. Legacy
      # local_image values may point at cropped Build thumbnails.
      loc = find_local_artwork(
          name, {**info, "game": game, "section": section}
      )
      img_url = resolve_index_image_url(
          {**info, "name": name, "game": game, "section": section, "local_image": loc},
          cat_key=(
              "armaments"
              if any(token in section.casefold() for token in (
                  "armament", "weapon", "cone", "w-engine", "wengine", "lightcone"
              ))
              else "characters"
          ),
          cog=self.cog,
      )

      rarity = assign_auto_tier(
          f"{game.lower()}_{re.sub(r'[^a-z0-9]', '', name.lower())}",
          existing_rarity=info.get("rarity"),
      )

      out.append({
          "name": name,
          "game": game,
          "rarity": rarity,
          "section": info.get("section", ""),
          "tag": tag,
          "local_image": loc,
          "image_url": img_url,
      })
    return out

  def _available_games(self, entries: list[dict]) -> list[str]:
    seen = set()
    games = []
    for g in SUPPORTED_GAMES:
      seen.add(g.upper())
      games.append(g)
    for it in entries:
      g = str(it.get("game") or "").strip()
      if g and g.upper() not in seen:
        seen.add(g.upper())
        games.append(g)
    return games[:24]

  def get_filtered(self) -> list[dict]:
    items = self._normalized_entries()
    if self.game_filter != "All":
      items = [
          e
          for e in items
          if str(e.get("game") or "").upper() == self.game_filter.upper()
      ]
    if self.tier_filter != "All":
      items = [
          e
          for e in items
          if str(e.get("rarity", "Common")).lower()
          == self.tier_filter.lower()
      ]
    else:
      items = sorted(
          items, key=lambda e: self._rarity_rank(e.get("rarity", "Common")), reverse=True
      )
    return items

  @single_flight_view_callback
  async def _do_pull_count(self, interaction: discord.Interaction, count: int):
    if not await self._check_owner(interaction):
      return
    # Respond inside Discord's 3 s window BEFORE the pull (load/save/RNG) runs.
    if not interaction_is_done(interaction):
      await defer_interaction(interaction)
    await self._refresh_saved_preferences()
    if not self.cog or not hasattr(self.cog, "run_pull_action"):
      return await _localized_followup_send(interaction, _view_locale(self), 
          "❌ Pull handler unavailable.", ephemeral=True
      )
    res = await self.cog.run_pull_action(
        self.uid,
        count=count,
        currency=self.currency,
        channel=interaction.channel,
    )
    if res.get("error"):
      return await _localized_followup_send(interaction, _view_locale(self), res["error"], ephemeral=True)
    self.results = list(res.get("entries") or res.get("results") or [])
    self.description = str(res.get("summary") or "")
    self.page = 0
    self.cursor = 0
    self._rebuild_controls()
    emb, fls = await asyncio.to_thread(self.build_payload)
    await _localized_message_edit(interaction.message, _view_locale(self), embed=emb, attachments=fls, view=self)

  def _rebuild_controls(self):
    self.clear_items()
    all_items = self._normalized_entries()
    filtered = self.get_filtered()
    total_pages = max(1, (len(filtered) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = filtered[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    cur_options = []
    for c_key, c_label, c_emoji in self.CURRENCY_CHOICES:
      c_single = (
          self._pack_cost(1)
          if self.currency == c_key
          else int(
              PULL_CONFIG.get(c_key, {}).get(
                  "single", 450 if c_key == "coins" else 6
              )
          )
      )
      cur_options.append(
          discord.SelectOption(
              label=_ui_format(self.language, "Currency: {label}", label=ui_text(self.language, c_label))[:100],
              value=c_key,
              emoji=c_emoji,
              description=_ui_format(self.language, "x1 costs {cost} {label}", cost=f"{c_single:,}", label=ui_text(self.language, c_label))[:100],
              default=(self.currency == c_key),
          )
      )
    cur_select = discord.ui.Select(
        placeholder=ui_text(self.language, "Choose Roll Currency..."),
        options=cur_options,
        row=0,
    )

    async def _on_currency(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction_is_done(interaction):
        await defer_interaction(interaction)
      await self._refresh_saved_preferences()
      self.currency = interaction.data["values"][0]
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embed=emb, attachments=fls, view=self)

    cur_select.callback = single_flight_callback(self, _on_currency)
    self.add_item(cur_select)

    games = self._available_games(all_items)
    filter_options = [
        discord.SelectOption(
            label=ui_text(self.language, "Game: All"),
            value="game|All",
            emoji="🌐",
            default=False,
        ),
    ]
    for game in games:
      filter_options.append(
          discord.SelectOption(
              label=_ui_format(self.language, "Game: {game}", game=game)[:100],
              value=f"game|{game}"[:100],
              emoji="🎮",
              default=False,
          )
      )
    filter_options.append(
        discord.SelectOption(
            label=ui_text(self.language, "Tier: All"),
            value="tier|All",
            emoji="🌈",
            default=False,
        )
    )
    tier_rates = dict(self._get_tier_rates())
    for tier_name in self.TIER_FILTERS:
      if tier_name == "All":
        continue
      filter_options.append(
          discord.SelectOption(
              label=_ui_format(self.language, "Tier: {tier}", tier=ui_text(self.language, tier_name))[:100],
              value=f"tier|{tier_name}",
              emoji=TIER_CONFIG[tier_name]["emoji"],
              description=_ui_format(self.language, "Rate: {rate}", rate=self._format_rate_pct(tier_rates.get(tier_name, 0.0)))[:100],
              default=False,
          )
      )
    active_filter = " · ".join(
        item for item in (
            f"Game {self.game_filter}" if self.game_filter != "All" else "",
            f"Tier {self.tier_filter}" if self.tier_filter != "All" else "",
        ) if item
    ) or "All games and tiers"
    filter_select = discord.ui.Select(
        placeholder=(_ui_format(self.language, "Filters: {active}", active=active_filter)[:150] if active_filter != "All games and tiers" else ui_text(self.language, "Filter by Game or Tier...")),
        options=filter_options[:25],
        row=1,
    )

    async def _on_filter(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction_is_done(interaction):
        await defer_interaction(interaction)
      filter_kind, selected = interaction.data["values"][0].split("|", 1)
      if filter_kind == "game":
        self.game_filter = selected if selected in self._available_games(all_items) or selected == "All" else "All"
      elif filter_kind == "tier":
        self.tier_filter = selected if selected in self.TIER_FILTERS else "All"
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embed=emb, attachments=fls, view=self)

    filter_select.callback = single_flight_callback(self, _on_filter)
    self.add_item(filter_select)

    if chunk and not self.phone_mode:
      entry_options = []
      for idx, it in enumerate(chunk):
        r = it.get("rarity", "Common")
        em = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]
        tag_txt = f" • {ui_text(self.language, it['tag'])}" if it.get("tag") else ""
        entry_options.append(
            discord.SelectOption(
                label=it.get("name", f"Item {idx + 1}")[:100],
                value=str(idx),
                emoji=em,
                description=f"[{it.get('game', 'HSR')}] {ui_text(self.language, r)}{tag_txt}"[:100],
                default=(idx == self.cursor),
            )
        )
      entry_select = discord.ui.Select(
          placeholder=ui_text(self.language, "Select an item to view detail..."),
          options=entry_options,
          row=2,
      )

      async def _on_entry(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        if not interaction_is_done(interaction):
          await defer_interaction(interaction)
        selected_cursor = int(interaction.data["values"][0])
        if self.phone_mode and selected_cursor == self.cursor and self.show_detail:
          self.show_detail = False
        else:
          self.cursor = selected_cursor
          self.show_detail = True
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await _localized_message_edit(interaction.message, _view_locale(self), embed=emb, attachments=fls, view=self)

      entry_select.callback = single_flight_callback(self, _on_entry)
      self.add_item(entry_select)

    c_short = self._currency_short()
    action_row = 3 if not self.phone_mode else 2
    b1 = discord.ui.Button(
        label=_ui_format(self.language, "x{count} ({cost} {currency})", count=1, cost=f"{self._pack_cost(1):,}", currency=ui_text(self.language, c_short))[:80],
        emoji="🎲",
        style=discord.ButtonStyle.success,
        row=action_row,
    )
    b10 = discord.ui.Button(
        label=_ui_format(self.language, "x{count} ({cost} {currency})", count=10, cost=f"{self._pack_cost(10):,}", currency=ui_text(self.language, c_short))[:80],
        emoji="✨",
        style=discord.ButtonStyle.success,
        row=action_row,
    )
    b50 = discord.ui.Button(
        label=_ui_format(self.language, "x{count} ({cost} {currency})", count=50, cost=f"{self._pack_cost(50):,}", currency=ui_text(self.language, c_short))[:80],
        emoji="🌟",
        style=discord.ButtonStyle.primary,
        row=action_row,
    )
    # The paired arrows already communicate page navigation; avoid repeating
    # "Prev"/"Next" beside them in the Pull action row.
    prev_btn = discord.ui.Button(
        label=None,
        emoji="◀️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page <= 0),
        row=action_row,
    )
    next_btn = discord.ui.Button(
        label=None,
        emoji="▶️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page >= total_pages - 1),
        row=action_row,
    )
    prev_btn._astrix_icon_only = True
    next_btn._astrix_icon_only = True

    async def _on_p1(interaction: discord.Interaction):
      await self._do_pull_count(interaction, 1)

    async def _on_p10(interaction: discord.Interaction):
      await self._do_pull_count(interaction, 10)

    async def _on_p50(interaction: discord.Interaction):
      await self._do_pull_count(interaction, 50)

    async def _on_prev(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction_is_done(interaction):
        await defer_interaction(interaction)
      self.page = max(0, self.page - 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embed=emb, attachments=fls, view=self)

    async def _on_next(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction_is_done(interaction):
        await defer_interaction(interaction)
      self.page = min(total_pages - 1, self.page + 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embed=emb, attachments=fls, view=self)

    b1.callback = _on_p1
    b10.callback = _on_p10
    b50.callback = _on_p50
    prev_btn.callback = single_flight_callback(self, _on_prev)
    next_btn.callback = single_flight_callback(self, _on_next)
    for b in (b1, b10, b50, prev_btn, next_btn):
      self.add_item(b)

  def _build_index_detail_file(self, item: dict) -> discord.File:
    """Render artwork with a comfortably readable, full-width description."""
    width, height = 1200, 1200
    background = tuple(getattr(_ui, "SURFACE", (18, 22, 34)))
    panel = tuple(getattr(_ui, "SURFACE_CARD", (28, 34, 48)))
    accent = tuple(getattr(_ui, "PRIMARY", (120, 100, 220)))
    canvas = Image.new("RGB", (width, height), background)
    draw = ImageDraw.Draw(canvas)

    def font(size: int, bold: bool = False, sample: str = ""):
      # Select Noto CJK for Japanese/Chinese/Korean text; keep Latin on the
      # same clean sans-serif family used elsewhere in ASTRIX.
      if sample and hasattr(_ui, "font_for_text"):
        return _ui.font_for_text(sample, int(size), bold, False)
      return _ui.load_font(int(size), bold)

    art_box = (28, 28, width - 28, 660)
    draw.rounded_rectangle(art_box, radius=22, fill=panel, outline=accent, width=3)
    art_item = dict(item)
    art_name = str(art_item.get("name") or "").strip()
    art_section = str(art_item.get("section") or "Characters")
    art_item["local_image"] = art_item.get("local_image") or find_local_artwork(
        art_name, {**art_item, "section": art_section}
    )
    art_item["image_url"] = art_item.get("image_url") or resolve_index_image_url(
        {**art_item, "name": art_name, "section": art_section},
        cat_key=(
            "armaments"
            if any(token in art_section.casefold() for token in (
                "armament", "weapon", "cone", "w-engine", "wengines", "lightcone"
            ))
            else "characters"
        ),
        cog=getattr(self, "cog", None),
    )
    art = _open_entry_art(art_item)
    if art is not None:
      try:
        fitted = ImageOps.contain(
            art.convert("RGB"),
            (art_box[2] - art_box[0] - 28, art_box[3] - art_box[1] - 28),
        )
        x = (width - fitted.width) // 2
        y = art_box[1] + ((art_box[3] - art_box[1]) - fitted.height) // 2
        canvas.paste(fitted, (x, y))
      except Exception:
        art = None
    if art is None:
      label = "ARTWORK UNAVAILABLE"
      label_font = font(30, sample=label)
      box = draw.textbbox((0, 0), label, font=label_font)
      draw.text(((width - (box[2] - box[0])) // 2, 320), label,
                font=label_font, fill=(150, 155, 170))

    # Give the text panel almost half the image height. This remains legible
    # after Discord scales the attachment down in the message preview.
    draw.rounded_rectangle((28, 680, width - 28, height - 28), radius=22,
                           fill=panel, outline=accent, width=2)
    name = str(item.get("name") or "Unknown")
    rarity = str(item.get("rarity") or "Common")
    section = self._format_section_label(item.get("section"))
    game = str(item.get("game") or "HSR")
    name_font = font(42, True, name)
    draw.text((62, 706), name[:58], font=name_font, fill=(245, 246, 250))
    meta = f"{game}  •  {rarity}  •  {section}"
    draw.text((64, 770), meta, font=font(25, True, meta), fill=accent)

    lore = str(item.get("lore") or item.get("subtitle") or
               "No additional description available.").strip()
    # Translate the curated character/weapon prose itself, not just its labels.
    # The translator caches successful results and safely falls back to English
    # when the external translation service cannot be reached.
    lore = translate_catalog_description(getattr(self, "language", "en"), lore)
    max_width = width - 128
    body_font = font(30, sample=lore)
    lines: list[str] = []
    current = ""

    def fits(value: str) -> bool:
      return draw.textbbox((0, 0), value, font=body_font)[2] <= max_width

    # Word wrapping for Latin text, character wrapping for CJK/no-space text.
    tokens = list(lore) if any("\u3000" <= ch <= "\u9fff" or
                               "\u3040" <= ch <= "\u30ff" for ch in lore) else lore.split()
    for token in tokens:
      candidate = current + token if tokens and isinstance(tokens[0], str) and len(tokens[0]) == 1 and any(
          "\u3000" <= ch <= "\u9fff" or "\u3040" <= ch <= "\u30ff" for ch in lore
      ) else f"{current} {token}".strip()
      if fits(candidate):
        current = candidate
      else:
        if current:
          lines.append(current)
        current = token
      if len(lines) >= 9:
        break
    if current and len(lines) < 10:
      lines.append(current)
    if len(lines) >= 10 or (lines and len(" ".join(lines)) < len(lore)):
      lines = lines[:10]
      lines[-1] = lines[-1].rstrip(" .") + "…"

    for index, line in enumerate(lines[:10]):
      draw.text((64, 820 + index * 34), line,
                font=body_font, fill=(220, 224, 235))

    buffer = io.BytesIO()
    canvas.save(buffer, format="PNG", optimize=True)
    buffer.seek(0)
    return discord.File(buffer, filename="astrix_index_detail.png")

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    if self.cog is not None:
      self.language = _saved_locale(self.cog, self.uid)
    all_items = self._normalized_entries()
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    filters_txt = [ui_text(self.language, self._currency_label())]
    if self.game_filter != "All":
      filters_txt.append(_ui_format(self.language, "Game: {game}", game=self.game_filter))
    if self.tier_filter != "All":
      filters_txt.append(_ui_format(self.language, "Tier: {tier}", tier=ui_text(self.language, self.tier_filter)))
    else:
      filters_txt.append(ui_text(self.language, "Rarity: highest first"))

    rate_lines = []
    for tier_name, pct in self._get_tier_rates():
      emoji = TIER_CONFIG.get(tier_name, {}).get("emoji", "•")
      count = sum(1 for entry in all_items if str(entry.get("rarity", "Common")) == tier_name)
      rate_lines.append(f"{emoji} **{ui_text(self.language, tier_name)}**  {self._format_rate_pct(pct)}  ·  {count} {ui_text(self.language, 'in pool')}")

    if self.phone_mode:
      # Phone layout: one compact status line; controls and artwork stay visible.
      active = " · ".join(
          value if value == self.game_filter else ui_text(self.language, value)
          for value in (self.game_filter, self.tier_filter)
          if value != "All"
      ) or ui_text(self.language, "All entries")
      description = _ui_format(self.language, "**{count} results** · Page {page}/{total} · {active}", count=len(items), page=self.page + 1, total=total_pages, active=active)
    else:
      description = (self.description.strip() + "\n\n") if self.description.strip() else ""
      description += (
          _ui_format(self.language, "Choose a summon pack below. Showing **{shown}** of **{total}** results.", shown=len(chunk), total=len(items))
          + "\n" + _ui_format(self.language, "**Active filters:** {filters}", filters="  ·  ".join(filters_txt))
          + "\n" + _ui_format(self.language, "**Page:** {page} / {total}", page=self.page + 1, total=total_pages)
      )
    embed = discord.Embed(
        title=ui_text(self.language, "ASTRIX  /  ASTRAL SUMMON"),
        description=description,
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    if self.phone_mode:
      # Keep only the useful pity counter; omit the long probability breakdown.
      embed.add_field(
          name=ui_text(self.language, "Pity"),
          value=self._build_pity_line()[:420],
          inline=False,
      )
    else:
      embed.add_field(name=ui_text(self.language, "Pity Tracker"), value=self._build_pity_line()[:1024], inline=False)
      embed.add_field(
          name=ui_text(self.language, "Summon Rates  /  Pool"),
          value="\n".join(rate_lines)[:1024] if rate_lines else ui_text(self.language, "No rate data available."),
          inline=True,
      )
      embed.add_field(
          name=ui_text(self.language, "Pool Size"),
          value=(f"**{len(all_items):,}** {ui_text(self.language, 'entries')}\n**{len(items):,}** {ui_text(self.language, 'match current filters')}"),
          inline=True,
      )

    if chunk:
      page_lines = []
      for index, item in enumerate(chunk):
        rarity = str(item.get("rarity") or "Common")
        emoji = TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["emoji"]
        selected = "▸ " if self.show_detail and index == self.cursor else ""
        tag = f"  ·  {ui_text(self.language, item['tag'])}" if item.get("tag") else ""
        page_lines.append(
            f"{selected}{index + 1:02d}  {emoji} **{item.get('name', 'Unknown')}**"
            f"  {item.get('game', 'HSR')}  ·  {ui_text(self.language, rarity)}{tag}"
        )
      embed.add_field(
          name=_ui_format(self.language, "Summon Results  /  {range}", range=f"{start + 1}–{start + len(chunk)}"),
          value="\n".join(page_lines)[:1024],
          inline=False,
      )
    else:
      embed.add_field(
          name=ui_text(self.language, "No matching entries"),
          value=ui_text(self.language, "Change the game or rarity filter to view more results."),
          inline=False,
      )

    files: list[discord.File] = []
    if not self.phone_mode:
      panel_file, _ = _panel_discord_file(
          "pull",
          "ASTRAL SUMMON  /  RESULTS",
          "SUMMON  •  DISCOVER  •  COMPLETE YOUR COLLECTION",
          [
              _ui_format(self.language, "POOL {count}", count=f"{len(all_items):,}"),
              _ui_format(self.language, "RESULTS {count}", count=f"{len(items):,}"),
              _ui_format(self.language, "CURRENCY {currency}", currency=ui_text(self.language, self._currency_short().upper())),
              _ui_format(self.language, "PAGE {page}/{total}", page=self.page + 1, total=total_pages),
          ],
          width=1200,
          filename="astrix_astral_summon.png",
          language=self.language,
      )
      files.append(panel_file)
      embed.set_image(url="attachment://astrix_astral_summon.png")

    if self.show_detail and chunk:
      current = chunk[self.cursor]
      tag_line = f"\n{_ui_format(self.language, '**Status:** {status}', status=ui_text(self.language, current['tag']))}" if current.get("tag") else ""
      section_line = f"\n{_ui_format(self.language, '**Section:** {section}', section=ui_text(self.language, current['section']))}" if current.get("section") else ""
      embed.add_field(
          name=_ui_format(self.language, "Selected Discovery  /  {name}", name=current.get("name", "Unknown")),
          value=(
              _ui_format(
              self.language, "**Game:** {game}  ·  **Rarity:** **{rarity}**",
              game=current.get("game", "HSR"), rarity=ui_text(self.language, current.get("rarity", "Common"))
          )
          + f"{section_line}{tag_line}"
          ),
          inline=False,
      )
      local_image = current.get("local_image")
      attached_art = False
      if local_image and os.path.isfile(local_image):
        # Repository artwork can be full-resolution source material. Re-encode
        # only the one displayed discovery as bounded WebP before upload.
        try:
          with Image.open(local_image) as source_image:
            source_image.load()
            art = source_image.copy()
          art.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
          if art.mode not in ("RGB", "RGBA"):
            art = art.convert("RGBA" if "A" in art.getbands() else "RGB")
          art_buffer = io.BytesIO()
          art.save(art_buffer, format="WEBP", quality=82, method=6)
          art_bytes = art_buffer.getvalue()
          if art_bytes and len(art_bytes) <= 8 * 1024 * 1024:
            safe_name = "astrix_pull_discovery.webp"
            files.append(discord.File(io.BytesIO(art_bytes), filename=safe_name))
            if self.phone_mode:
              embed.set_image(url=f"attachment://{safe_name}")
            else:
              embed.set_thumbnail(url=f"attachment://{safe_name}")
            attached_art = True
        except Exception as image_error:
          print(f"[ASTRIX Pull] Artwork compression fallback: {type(image_error).__name__}")
      if not attached_art and current.get("image_url"):
        if self.phone_mode:
          embed.set_image(url=current["image_url"])
        else:
          embed.set_thumbnail(url=current["image_url"])

    embed.set_footer(text=ui_text(self.language, "ASTRIX  •  Your next discovery is one summon away"))
    return embed, files


  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class _MuseumSearchModal(AstrixModal, title="Search Curio archive"):
  query = discord.ui.Label(
      text="Curio name",
      component=discord.ui.TextInput(
          placeholder="Search Curios, collections or categories...",
          required=False,
          max_length=80,
      ),
  )

  def __init__(self, view):
    language = normalize_language(getattr(view, "language", "en"))
    super().__init__(title=ui_text(language, "Search Curio Archive"))
    localize_modal(self, language)
    self.gallery_view = view

  async def on_submit(self, interaction: discord.Interaction):
    view = self.gallery_view
    if not await view._check_owner(interaction):
      return
    if not interaction_is_done(interaction):
      await defer_interaction(interaction)
    message = getattr(view, "message", None) or getattr(interaction, "message", None)
    if message is None:
      return await _localized_followup_send(interaction, _view_locale(self), 
          "The original Museum panel is no longer available. Run a museum command again.",
          ephemeral=True,
      )
    view.search_query = str(self.query.component.value or "").strip()
    view.page = 0
    view._rebuild_controls()
    embed, files = await asyncio.to_thread(view.build_payload)
    await _localized_message_edit(message, _view_locale(self), embed=embed, attachments=files, view=view)
    view.message = message


  async def on_timeout(self):
    """A timed-out search modal must not attempt to edit a message with a Modal as its View.

    The gallery itself remains usable; the player can reopen Search from its controls.
    """
    return

def build_upgrade_confirmation_embed(language: str, upgrade_type: str, level: int, balance: int, target_level: int | None = None) -> discord.Embed:
  """Build a readable, localized purchase card shared by all upgrade entry points."""
  locale = normalize_language(language)
  is_excavation = str(upgrade_type or "").lower() == "excavation"
  unit_cost = 800 if is_excavation else 1000
  target = min(100, max(int(level) + 1, int(target_level or (int(level) + 1))))
  cost = sum(range(int(level), target)) * unit_cost

  if is_excavation:
    title = "Confirm Excavation Upgrade"
    benefit = ui_text(locale, "Expedition Coin rewards improve with each level.")
    accent = (92, 225, 230)
  else:
    title = (
        "Confirm Bulk Museum Upgrade"
        if target > int(level) + 1
        else "Confirm Museum Upgrade"
    )
    benefit = ui_text(
        locale,
        "Museum display capacity: {current} → {next} Curios.",
    ).format(current=int(level) + 2, next=target + 2)
    accent = (230, 184, 92)

  embed = discord.Embed(
      title=ui_text(locale, title),
      description=_ui_format(locale, "**Lv. {current}**  →  **Lv. {target}**", current=int(level), target=target),
      color=discord.Color.from_rgb(*accent),
  )
  embed.add_field(
      name=ui_text(locale, "Upgrade Cost"),
      value=_ui_format(locale, "🪙 **{cost} Coins**", cost=f"{cost:,}"),
      inline=False,
  )
  embed.add_field(
      name=ui_text(locale, "Balance After"),
      value=_ui_format(locale, "**{balance} Coins**", balance=f"{max(0, int(balance) - cost):,}"),
      inline=False,
  )
  embed.add_field(
      name=ui_text(locale, "Upgrade Benefit"),
      value=benefit,
      inline=False,
  )
  embed.set_footer(text=ui_text(locale, "No Coins are spent until you confirm."))
  return embed


class MuseumProgressionView(AstrixView):
  """Private, responsive hub for Museum and Excavation level upgrades."""

  def __init__(self, cog, user_id: int, player: dict, parent_view=None):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player if isinstance(player, dict) else {}
    self.language = normalize_language(self.player.get("language", "en"))
    self.phone_mode = is_phone_mode(self.player)
    self.parent_view = parent_view
    self.message = None
    self._rebuild_controls()

  def _levels_and_balance(self):
    player = self.player if isinstance(self.player, dict) else {}
    museum_level = max(1, min(100, int(player.get("museum_lv", 1) or 1)))
    excavation_level = max(1, min(100, int(player.get("dig_lv", 1) or 1)))
    balance = max(0, int(player.get("coins", 0) or 0))
    return museum_level, excavation_level, balance

  def build_embed(self, notice: str | None = None) -> discord.Embed:
    museum_level, excavation_level, balance = self._levels_and_balance()
    embed = discord.Embed(
        title=ui_text(self.language, "Upgrade Center"),
        description=ui_text(
            self.language,
            "Choose a system to upgrade. Review the next level and Coin cost before confirming.",
        ),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )

    if museum_level >= 100:
      museum_value = ui_text(self.language, "MAX LEVEL — Fully upgraded.")
    else:
      museum_cost = museum_level * 1000
      museum_value = ui_text(
          self.language,
          f"Level: **{museum_level}** → **{museum_level + 1}**\n"
          f"Next cost: **{museum_cost:,} Coins**\n"
          f"Display slots: **{museum_level + 2}** → **{museum_level + 3}** Curios",
      )
      if balance < museum_cost:
        museum_value += "\n" + ui_text(
            self.language, f"Short by {museum_cost - balance:,} Coins."
        )

    if excavation_level >= 100:
      excavation_value = ui_text(self.language, "MAX LEVEL — Fully upgraded.")
    else:
      excavation_cost = excavation_level * 800
      excavation_value = ui_text(
          self.language,
          f"Level: **{excavation_level}** → **{excavation_level + 1}**\n"
          f"Next cost: **{excavation_cost:,} Coins**\n"
          "Effect: Better Coin rewards from expeditions.",
      )
      if balance < excavation_cost:
        excavation_value += "\n" + ui_text(
            self.language, f"Short by {excavation_cost - balance:,} Coins."
        )

    embed.add_field(
        name=ui_text(self.language, "Museum Upgrade"),
        value=museum_value,
        inline=not self.phone_mode,
    )
    embed.add_field(
        name=ui_text(self.language, "Excavation Upgrade"),
        value=excavation_value,
        inline=not self.phone_mode,
    )
    embed.add_field(
        name=ui_text(self.language, "Coin Balance"),
        value=ui_text(self.language, f"**{balance:,} Coins**"),
        inline=False,
    )
    if notice:
      embed.description = (embed.description or "") + "\n\n" + ui_text(self.language, notice)
    embed.set_footer(
        text=ui_text(self.language, "Prices and balance are checked again before purchase.")
    )
    return embed

  def _rebuild_controls(self):
    self.clear_items()
    museum_level, excavation_level, balance = self._levels_and_balance()
    museum_cost = museum_level * 1000
    excavation_cost = excavation_level * 800

    museum_label = (
        ui_text(self.language, "Museum · MAX")
        if museum_level >= 100
        else (
            ui_text(self.language, "Upgrade Museum")
            if self.phone_mode
            else ui_text(self.language, f"Upgrade Museum · {museum_cost:,} Coins")
        )
    )
    excavation_label = (
        ui_text(self.language, "Excavation · MAX")
        if excavation_level >= 100
        else (
            ui_text(self.language, "Upgrade Excavation")
            if self.phone_mode
            else ui_text(self.language, f"Upgrade Excavation · {excavation_cost:,} Coins")
        )
    )
    row_plan = plan_action_rows(
        ("museum", "excavation", "refresh", "close"),
        phone_mode=self.phone_mode,
        max_rows=5,
    )[0]
    action_rows = {
        action: row_index
        for row_index, row in enumerate(row_plan)
        for action in row
    }
    museum_button = discord.ui.Button(
        label=museum_label,
        emoji="🏛️",
        style=discord.ButtonStyle.secondary,
        disabled=(museum_level >= 100 or balance < museum_cost),
        row=action_rows["museum"],
    )
    excavation_button = discord.ui.Button(
        label=excavation_label,
        emoji="⛏️",
        style=discord.ButtonStyle.secondary,
        disabled=(excavation_level >= 100 or balance < excavation_cost),
        row=action_rows["excavation"],
    )
    museum_button.callback = single_flight_callback(self, self._open_museum_upgrade)
    excavation_button.callback = single_flight_callback(self, self._open_excavation_upgrade)
    self.add_item(museum_button)
    self.add_item(excavation_button)

    refresh_button = discord.ui.Button(
        label=ui_text(self.language, "Refresh"),
        emoji="🔄",
        style=discord.ButtonStyle.secondary,
        row=action_rows["refresh"],
    )
    close_button = discord.ui.Button(
        label=ui_text(self.language, "Close"),
        emoji="✖️",
        style=discord.ButtonStyle.secondary,
        row=action_rows["close"],
    )
    refresh_button.callback = single_flight_callback(self, self._refresh_panel)
    close_button.callback = single_flight_callback(self, self._close)
    self.add_item(refresh_button)
    self.add_item(close_button)

  async def interaction_check(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) == self.uid:
      return True
    await interaction.response.send_message(
        ui_text(self.language, "Your upgrade panel belongs to another player."),
        ephemeral=True,
    )
    return False

  async def _reload_player(self):
    data = await asyncio.to_thread(self.cog._load_saves)
    self.player = self.cog._get_player(self.uid, data)
    self.language = normalize_language(self.player.get("language", self.language))
    self.phone_mode = is_phone_mode(self.player)
    return self.player

  async def _refresh_panel(self, interaction: discord.Interaction):
    if not await self.interaction_check(interaction):
      return
    await defer_interaction(interaction)
    await self._reload_player()
    self._rebuild_controls()
    await interaction.edit_original_response(embed=self.build_embed(), view=self)

  async def _close(self, interaction: discord.Interaction):
    if not await self.interaction_check(interaction):
      return
    await interaction.response.edit_message(
        content=ui_text(self.language, "Upgrade Center closed."),
        embed=None,
        view=None,
    )

  async def _open_upgrade(self, interaction: discord.Interaction, upgrade_type: str):
    if not await self.interaction_check(interaction):
      return
    await defer_interaction(interaction)
    await self._reload_player()
    museum_level, excavation_level, balance = self._levels_and_balance()
    is_excavation = upgrade_type == "excavation"
    level = excavation_level if is_excavation else museum_level
    unit_cost = 800 if is_excavation else 1000
    cost = level * unit_cost
    label = "Excavation" if is_excavation else "Museum"
    if level >= 100:
      self._rebuild_controls()
      await interaction.edit_original_response(
          embed=self.build_embed(f"Your {label} has already reached the maximum level."),
          view=self,
      )
      return
    if balance < cost:
      self._rebuild_controls()
      await interaction.edit_original_response(
          embed=self.build_embed(
              f"Insufficient Coins. You need {cost:,}, but have {balance:,}."
          ),
          view=self,
      )
      return
    confirm_view = MuseumUpgradeConfirmView(
        self.cog,
        interaction.user.id,
        self.language,
        self,
        expected_level=level,
        upgrade_type=upgrade_type,
    )
    confirm_view.message = interaction.message
    localize_view(confirm_view, self.language)
    await interaction.edit_original_response(
        embed=build_upgrade_confirmation_embed(
            self.language, upgrade_type, level, balance
        ),
        view=confirm_view,
    )

  async def _open_museum_upgrade(self, interaction: discord.Interaction):
    await self._open_upgrade(interaction, "museum")

  async def _open_excavation_upgrade(self, interaction: discord.Interaction):
    await self._open_upgrade(interaction, "excavation")

  async def refresh_parent_gallery(self, player: dict | None = None):
    parent = self.parent_view
    if parent is None:
      return
    try:
      if player is not None:
        parent.player = player
      else:
        data = await asyncio.to_thread(parent.cog._load_saves)
        parent.player = parent.cog._get_player(parent.uid, data)
      parent._rebuild_controls()
      embed, files = await asyncio.to_thread(parent.build_payload, parent.player)
      locale = _view_locale(parent)
      if parent.image_message is not None:
        await _localized_message_edit(parent.image_message, locale, attachments=files)
        if parent.message is not None:
          await _localized_message_edit(parent.message, locale, embed=embed, view=parent)
      elif parent.message is not None:
        if files:
          embed.set_image(url=f"attachment://{files[0].filename}")
        await _localized_message_edit(
            parent.message, locale, embed=embed, attachments=files, view=parent
        )
    except (discord.NotFound, discord.Forbidden, discord.HTTPException, AttributeError, TypeError):
      pass

  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class MuseumUpgradeConfirmView(AstrixView):
  """Private, owner-only confirmation for Museum level purchases."""

  def __init__(self, cog, user_id: int, language: str, parent_view=None, target_level: int | None = None, expected_level: int | None = None, upgrade_type: str = "museum", phone_mode: bool | None = None):
    super().__init__(timeout=600)
    self.cog = cog
    self.uid = str(user_id)
    self.language = normalize_language(language)
    self.parent_view = parent_view
    self.target_level = target_level
    self.expected_level = expected_level
    self.upgrade_type = "excavation" if upgrade_type == "excavation" else "museum"
    self.phone_mode = bool(
        phone_mode if phone_mode is not None else getattr(parent_view, "phone_mode", False)
    )
    if self.phone_mode:
      for item in self.children:
        if isinstance(item, discord.ui.Button) and item.label == "Cancel":
          item.row = 1

  async def interaction_check(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) == self.uid:
      return True
    await interaction.response.send_message(
        ui_text(self.language, "This upgrade confirmation belongs to another player."),
        ephemeral=True,
    )
    return False

  async def on_timeout(self):
    await _disable_view_on_timeout(self)

  @discord.ui.button(label="Confirm Upgrade", emoji="⬆️", style=discord.ButtonStyle.success)
  @single_flight_view_callback
  async def confirm_upgrade(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self.interaction_check(interaction):
      return
    await defer_interaction(interaction)
    error = None
    result_level = None
    cost = 0
    async with _player_lock(self.cog, self.uid):
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.uid, data)
      level_key = "dig_lv" if self.upgrade_type == "excavation" else "museum_lv"
      unit_cost = 800 if self.upgrade_type == "excavation" else 1000
      level = int(player.get(level_key, 1) or 1)
      target_level = min(100, max(level + 1, int(self.target_level or (level + 1))))
      label = "Excavation" if self.upgrade_type == "excavation" else "Museum"
      if self.expected_level is not None and level != self.expected_level:
        error = f"Your {label} level changed after this prompt was opened. Please reopen the upgrade screen."
      elif level >= 100:
        error = f"Your {label} has already reached the maximum level."
      else:
        cost = sum(range(level, target_level)) * unit_cost
        balance = int(player.get("coins", 0) or 0)
        if balance < cost:
          error = f"Insufficient Coins. You need {cost:,}, but have {balance:,}."
        else:
          player["coins"] = balance - cost
          player[level_key] = target_level
          if self.upgrade_type == "museum" and hasattr(self.cog, "_auto_curate_displays"):
            self.cog._auto_curate_displays(player)
          await self.cog._save_data(data)
          result_level = target_level
    for child in self.children:
      child.disabled = True
    if error:
      if await self._return_to_progression(interaction, error):
        return
      await interaction.edit_original_response(
          content=ui_text(self.language, error), view=self
      )
      return
    success_message = (
        f"Upgrade complete! Excavation Lv.{result_level} unlocked. "
        f"Spent {cost:,} Coins. Expedition Coin rewards are now improved."
        if self.upgrade_type == "excavation"
        else f"Upgrade complete! Museum Lv.{result_level} unlocked. "
             f"Spent {cost:,} Coins. Your display capacity is now {result_level + 2}."
    )
    if await self._return_to_progression(interaction, success_message):
      return
    await interaction.edit_original_response(
        content=ui_text(self.language, success_message),
        view=self,
    )

  async def _return_to_progression(self, interaction, notice: str) -> bool:
    parent = self.parent_view
    if not isinstance(parent, MuseumProgressionView):
      return False
    try:
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.uid, data)
      parent.player = player
      parent.language = normalize_language(player.get("language", self.language))
      parent.phone_mode = is_phone_mode(player)
      parent._rebuild_controls()
      await interaction.edit_original_response(
          content=None,
          embed=parent.build_embed(notice=notice),
          view=parent,
      )
      await parent.refresh_parent_gallery(player)
      return True
    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
      return False

  @discord.ui.button(label="Cancel", emoji="✖️", style=discord.ButtonStyle.secondary)
  @single_flight_view_callback
  async def cancel_upgrade(self, interaction: discord.Interaction, button: discord.ui.Button):
    if not await self.interaction_check(interaction):
      return
    if isinstance(self.parent_view, MuseumProgressionView):
      await defer_interaction(interaction)
      await self.parent_view._reload_player()
      self.parent_view._rebuild_controls()
      await interaction.edit_original_response(
          embed=self.parent_view.build_embed(
              notice="Upgrade cancelled. No Coins were spent."
          ),
          view=self.parent_view,
      )
      return
    for child in self.children:
      child.disabled = True
    await interaction.response.edit_message(
        content=ui_text(self.language, "Upgrade cancelled. No Coins were spent."),
        view=self,
    )


class MuseumView(AstrixView):
  """Searchable four-card gallery of the curator's restored collection."""

  PER_PAGE = 4

  def __init__(
      self, cog, user_id: int, player: dict,
      display_name: str = "Curator", initial_payload=None,
  ):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.display_name = display_name
    self.language = normalize_language(player.get("language", "en"))
    self.phone_mode = is_phone_mode(player)
    # Phone gets one large, portrait-led Curio detail per page; desktop keeps
    # the original four-card 2×2 exhibition grid.
    self.PER_PAGE = 2 if self.phone_mode else type(self).PER_PAGE
    self.page = 0
    self.search_query = ""
    self.category_filter = "All"
    self.game_filter = "All"
    self.tier_filter = "All"
    self.sort_order = "az"
    self.message = None
    self.image_message = None
    # Reuse generated artwork between separate Museum command invocations.
    self._gallery_cache = _MUSEUM_GALLERY_CACHE
    self._banner_cache = _MUSEUM_BANNER_CACHE
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await _localized_interaction_send(interaction, _view_locale(self), 
          "❌ Run `a museum` yourself to manage your own exhibition.",
          ephemeral=True,
      )
      return False
    return True

  def _museum_category(self, name: str, pool: dict | None = None) -> str | None:
    source_pool = pool if isinstance(pool, dict) else (
        getattr(self.cog, "artifact_pool", {}) or {}
    )
    info = source_pool.get(name) or {}
    if str(info.get("id") or "") not in _ASTRIX_CURIO_IDS:
      return None
    return str(info.get("category") or "Curios")

  def _is_museum_exhibit(self, name: str, pool: dict | None = None) -> bool:
    return self._museum_category(name, pool) is not None

  def _get_active_displayed(self, player: dict | None = None) -> list[str]:
    p = player or self.player
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    return [
        name for name in (p.get("displayed") or [])
        if isinstance(name, str) and name in pool
        and self._is_museum_exhibit(name, pool)
    ]

  def _get_displayed(self, player: dict | None = None) -> list[str]:
    p = player or self.player
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    # Browse the full restored gallery; displayed entries are visually highlighted.
    # Include both restored and currently displayed records; old save entries
    # must not hide a newly curated Curio when the legacy completed list exists.
    source = list(p.get("completed") or []) + list(p.get("displayed") or [])
    names = []
    seen = set()
    for name in source:
      if (
          isinstance(name, str) and name not in seen
          and name in pool and self._is_museum_exhibit(name, pool)
      ):
        seen.add(name)
        names.append(name)
    if self.category_filter != "All":
      names = [
          name for name in names
          if self._museum_category(name, pool) == self.category_filter
      ]
    if self.search_query.strip():
      search_entries = [
          {"name": name, "aliases": (pool.get(name) or {}).get("aliases", []),
           "search_terms": (pool.get(name) or {}).get("search_terms", []),
           "subtitle": (pool.get(name) or {}).get("subtitle", ""),
           "section": (pool.get(name) or {}).get("section", ""),
           "game": (pool.get(name) or {}).get("game", "")}
          for name in names
      ]
      names = [str(entry.get("name") or "")
               for entry in rank_catalog_entries(self.search_query, search_entries)]
    else:
      names = sorted(names, key=str.casefold, reverse=self.sort_order == "za")
    # Keep the actual exhibition visible on the first page on both desktop
    # and phone. Apply the chosen alphabetical order within each group.
    active_displayed = set(self._get_active_displayed(p))
    return (
        [name for name in names if name in active_displayed]
        + [name for name in names if name not in active_displayed]
    )

  def _build_museum_gallery(self, player: dict, names: list[str], page: int,
                            max_slots: int, synergy: float) -> discord.File:
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    active_displayed = self._get_active_displayed(player)
    render_player = dict(player)
    render_player["displayed"] = active_displayed
    banner_locale = getattr(self, "language", "en")
    render_player["language"] = banner_locale
    frame_active = (
        bool(self.cog._has_active_item(player, "celestial_frame"))
        if hasattr(self.cog, "_has_active_item")
        else (
            "celestial_frame" in (player.get("owned_items") or [])
            and bool((player.get("item_toggles") or {}).get("celestial_frame", True))
        )
    )
    art_signature = tuple(
        (
            name,
            str((pool.get(name) or {}).get("local_image") or ""),
            os.stat((pool.get(name) or {}).get("local_image")).st_mtime_ns
            if (pool.get(name) or {}).get("local_image")
            and os.path.isfile((pool.get(name) or {}).get("local_image"))
            else 0,
        )
        for name in names
    )
    cache_key = (
        banner_locale, str(player.get("museum_name") or ""), page, max_slots,
        round(float(synergy), 4), tuple(names), tuple(active_displayed),
        int(player.get("museum_lv", 1) or 1), self.PER_PAGE, frame_active,
        art_signature,
    )
    cached = self._gallery_cache.get(cache_key)
    if cached is not None:
      return discord.File(io.BytesIO(cached), filename="astrix_museum_exhibition.jpg")
    def resolve_art(name: str, info: dict) -> str | None:
      path = info.get("local_image")
      if not (path and os.path.isfile(path)):
        path = find_local_artwork(name, info)
      return path if path and os.path.isfile(path) else None
    image = _stitch_renderers.render_museum_gallery(
        render_player, names, page, max_slots, synergy, pool, resolve_art,
        per_page=self.PER_PAGE,
        _locale=render_player.get("language", "en"))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=95, optimize=True, subsampling=0)
    payload = buffer.getvalue()
    if len(self._gallery_cache) >= 12: self._gallery_cache.clear()
    self._gallery_cache[cache_key] = payload
    return discord.File(io.BytesIO(payload), filename="astrix_museum_exhibition.jpg")

  def _build_museum_banner(self, player: dict, names: list[str], max_slots: int, synergy: float = 1.0) -> discord.File:
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    # The phone hero must represent the curator's actual exhibition, not a
    # hard-coded archive sample. Prefer the first valid displayed Curio, then
    # a restored Curio in the current collection, and only then CUR-001.
    displayed_names = self._get_active_displayed(player)
    featured_name = next(
        (name for name in displayed_names if name in pool),
        None,
    ) or next(
        (name for name in names if name in pool and self._is_museum_exhibit(name, pool)),
        None,
    ) or next(
        (
            name for name, info in pool.items()
            if str((info or {}).get("id") or "") == "CUR-001"
        ),
        ASTRIX_CURIO_ARCHIVE[0]["name"],
    )
    featured_info = dict(pool.get(featured_name) or {})
    if not featured_info:
      archive_item = next(
          (item for item in ASTRIX_CURIO_ARCHIVE if item.get("name") == featured_name),
          ASTRIX_CURIO_ARCHIVE[0],
      )
      featured_info = {
          "id": archive_item.get("id") or "CUR-001",
          "category": archive_item.get("category") or "Curios",
          "description": get_curio_description(featured_name),
      }
    image_path = featured_info.get("local_image")
    if not (image_path and os.path.isfile(image_path)):
      image_path = find_local_artwork(featured_name, featured_info)
    displayed_count = len(displayed_names)
    locale = normalize_language(player.get("language") or self.language)
    cache_key = (
        locale, featured_name, str(image_path or ""),
        tuple(displayed_names),
        int(player.get("museum_lv", 1) or 1),
        str(player.get("museum_name") or ""),
        len(names), displayed_count, max_slots, self.phone_mode, round(float(synergy), 4),
        os.path.getmtime(image_path) if image_path and os.path.isfile(image_path) else 0,
    )
    payload = self._banner_cache.get(cache_key)
    if payload is None:
      render_player = dict(player)
      render_player["language"] = locale
      image = _stitch_renderers.render_museum_banner(
          render_player, featured_name, featured_info, image_path,
          max_slots, len(names), displayed_count,
          phone_mode=self.phone_mode,
          synergy=synergy,
          _locale=locale,
      )
      buffer = io.BytesIO()
      image.save(buffer, format="JPEG", quality=95, optimize=True, subsampling=0)
      payload = buffer.getvalue()
      if len(self._banner_cache) >= 8:
        self._banner_cache.clear()
      self._banner_cache[cache_key] = payload
    return discord.File(io.BytesIO(payload), filename="astrix_museum_banner.jpg")

  def build_payload(self, player: dict | None = None) -> tuple[discord.Embed, list[discord.File]]:
    p = player or self.player
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    displayed_all = self._get_active_displayed(p)
    names = self._get_displayed(p)
    max_slots = int(p.get("museum_lv", 1)) + 2
    synergy = self.cog._compute_synergy(p) if hasattr(self.cog, "_compute_synergy") else 1.0
    pages = max(1, (len(names) + self.PER_PAGE - 1) // self.PER_PAGE)
    self.page = max(0, min(self.page, pages - 1))
    chunk = names[self.page*self.PER_PAGE:(self.page+1)*self.PER_PAGE]
    embed = discord.Embed(
        title=ui_text(self.language, "🏛️ {display_name}'s Multiverse Museum").format(display_name=self.display_name),
        description=(
            ui_text(self.language, f"Lv. {p.get('museum_lv', 1)} • {len(displayed_all)}/{max_slots} displayed • ×{synergy:.2f}")
            if self.phone_mode else (
                ui_text(self.language, "A personal gallery for restored Curios. Browse your collection and curate the pieces on display.") + "\n"
                + ui_text(self.language, f"Level {p.get('museum_lv', 1)} • {len(displayed_all)}/{max_slots} Curio exhibits displayed • ×{synergy:.2f} collection synergy") + "\n"
                + ui_text(self.language, f"{len(names)} Curios • Collection: {self.category_filter}")
            )
        ),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    if not self.phone_mode:
      automation_states = []
      for item_id, label in (
          ("auto_curate", "Auto-Curate Pedestals"),
          ("auto_upgrade", "Auto-Upgrade Engine"),
      ):
        is_owned = item_id in (p.get("owned_items") or [])
        is_active = (
            self.cog._has_active_item(p, item_id)
            if hasattr(self.cog, "_has_active_item") else False
        )
        state = "ON" if is_active else ("OFF" if is_owned else "LOCKED")
        automation_states.append(f"**{ui_text(self.language, label)}** · {ui_text(self.language, state)}")
      embed.add_field(
          name=ui_text(self.language, "AUTOMATION STATUS"),
          value="\n".join(automation_states) + "\n" + ui_text(self.language, "Open More Actions to manage automation passes."),
          inline=False,
      )
  
    if chunk and not self.phone_mode:
      notes = []
      for name in chunk:
        info = pool.get(name) or {}
        notes.append(f"**{name}** — {translate_catalog_description(self.language, get_curio_description(name, info))[:220]}")
      embed.add_field(name=ui_text(self.language, "EXHIBIT NOTES"), value="\n".join(notes)[:1024], inline=False)
    gallery = self._build_museum_gallery(p, names, self.page, max_slots, synergy)

    if self.phone_mode:
      # The phone reference has a compact featured Curio hero above its
      # vertically stacked exhibition cards. Desktop uses the single wide
      # header + 2×2 grid and must not duplicate that hero.
      banner = self._build_museum_banner(p, names, max_slots, synergy)
      banner.fp.seek(0)
      gallery.fp.seek(0)
      with Image.open(banner.fp) as banner_image, Image.open(gallery.fp) as gallery_image:
        banner_rgb = banner_image.convert("RGB")
        gallery_rgb = gallery_image.convert("RGB")
        gap = 18
        canvas = Image.new(
            "RGB",
            (max(banner_rgb.width, gallery_rgb.width),
             banner_rgb.height + gap + gallery_rgb.height),
            _ui.SURFACE,
        )
        canvas.paste(banner_rgb, (0, 0))
        canvas.paste(gallery_rgb, (0, banner_rgb.height + gap))
        output = io.BytesIO()
        canvas.save(output, format="JPEG", quality=95, optimize=True, subsampling=0)
        composed = output.getvalue()
      banner.close()
      gallery.close()
      artwork = discord.File(io.BytesIO(composed), filename="astrix_museum_exhibition.jpg")
    else:
      artwork = gallery

    embed.set_footer(text=ui_text(self.language, f"Page {self.page + 1}/{pages} • Browse restored Curios • Highlighted entries are on display"))
    # One artwork attachment prevents Discord's multi-image two-column layout.
    return embed, [artwork]

  async def _update_gallery(
      self, interaction: discord.Interaction,
      embed: discord.Embed, files: list[discord.File],
  ):
    locale = _view_locale(self)
    image_message = getattr(self, "image_message", None)
    if image_message is not None:
      await _localized_message_edit(image_message, locale, attachments=files)
      await _localized_message_edit(
          interaction.message, locale, embed=embed, view=self,
      )
      return
    # Defensive fallback for restored views whose image-message reference is gone.
    if files:
      embed.set_image(url="attachment://astrix_museum_exhibition.jpg")
      await _localized_message_edit(
          interaction.message, locale, embed=embed,
          attachments=[files[-1]], view=self,
      )
    else:
      await _localized_message_edit(interaction.message, locale, embed=embed, view=self)

  def _rebuild_controls(self):
    self.category_filter = getattr(self, "category_filter", "All")
    self.sort_order = getattr(self, "sort_order", "az")
    self.search_query = getattr(self, "search_query", "")
    self.page = getattr(self, "page", 0)
    self.player = getattr(self, "player", {}) or {}
    self.language = getattr(self, "language", "en")
    self.phone_mode = bool(getattr(self, "phone_mode", is_phone_mode(self.player)))
    self.clear_items()
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    categories = sorted(
        {
            str(item.get("category") or "Curios")
            for item in ASTRIX_CURIO_ARCHIVE
            if item.get("category")
        },
        key=str.casefold,
    )
    if self.category_filter not in {"All", *categories}:
      self.category_filter = "All"
    names = self._get_displayed(self.player)
    pages = max(1, (len(names) + self.PER_PAGE - 1) // self.PER_PAGE)
    self.page = max(0, min(self.page, pages - 1))

    category_options = [
        discord.SelectOption(
            label=ui_text(self.language, "All Curio Collections"),
            value="category|All",
            emoji="🌌",
            default=self.category_filter == "All",
        )
    ]
    for category in categories:
      category_options.append(discord.SelectOption(
          label=translate_catalog_description(self.language, category)[:100],
          value=f"category|{category}"[:100],
          emoji="🏛️",
          default=self.category_filter == category,
      ))
    category_select = discord.ui.Select(
        placeholder=ui_text(getattr(self, "language", "en"), "Choose a Curio collection..."),
        options=category_options[:25],
        min_values=1,
        max_values=1,
        row=0,
    )

    async def _on_category(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      selected = str(interaction.data["values"][0]).partition("|")[2]
      if selected == "All" or selected in categories:
        self.category_filter = selected
      self.page = 0
      self._rebuild_controls()
      embed, files = await asyncio.to_thread(self.build_payload)
      await self._update_gallery(interaction, embed, files)

    category_select.callback = single_flight_callback(self, _on_category)
    self.add_item(category_select)

    sort_options = [
        discord.SelectOption(
            label=ui_text(self.language, "A–Z"), value="az", emoji="🔤",
            default=self.sort_order == "az",
        ),
        discord.SelectOption(
            label=ui_text(self.language, "Z–A"), value="za", emoji="🔠",
            default=self.sort_order == "za",
        ),
    ]
    sort_select = discord.ui.Select(
        placeholder=ui_text(self.language, "Sort Curios..."),
        options=sort_options,
        min_values=1,
        max_values=1,
        row=1,
    )

    async def _on_sort(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      selected = str(interaction.data["values"][0])
      if selected in {"az", "za"}:
        self.sort_order = selected
      self.page = 0
      self._rebuild_controls()
      embed, files = await asyncio.to_thread(self.build_payload)
      await self._update_gallery(interaction, embed, files)

    sort_select.callback = single_flight_callback(self, _on_sort)
    self.add_item(sort_select)

    search_btn = discord.ui.Button(
        label="Search", emoji="🔎", style=discord.ButtonStyle.primary, row=2
    )
    prev_btn = discord.ui.Button(
        label=None, emoji="◀", style=discord.ButtonStyle.secondary,
        row=2, disabled=self.page <= 0,
    )
    prev_btn._astrix_icon_only = True
    page_btn = discord.ui.Button(
        label=f"{self.page + 1}/{pages}", style=discord.ButtonStyle.secondary,
        row=2, disabled=True,
    )
    next_btn = discord.ui.Button(
        label=None, emoji="▶", style=discord.ButtonStyle.secondary,
        row=2, disabled=self.page >= pages - 1,
    )
    next_btn._astrix_icon_only = True
    curate_active = (
        self.cog._has_active_item(self.player, "auto_curate")
        if hasattr(self.cog, "_has_active_item") else False
    )
    auto_curate_owned = "auto_curate" in self.player.get("owned_items", [])
    auto_upgrade_owned = "auto_upgrade" in self.player.get("owned_items", [])
    auto_curate_enabled = bool(self.player.get("item_toggles", {}).get("auto_curate", False))
    auto_upgrade_enabled = bool(self.player.get("item_toggles", {}).get("auto_upgrade", False))
    management_row = 4 if self.phone_mode else 3

    # Keep costly level purchases out of the crowded gallery controls. The
    # single entry point opens a private, responsive Upgrade Center.
    progression_btn = discord.ui.Button(
        label=ui_text(self.language, "Upgrades"),
        emoji="⬆️",
        style=discord.ButtonStyle.primary,
        row=3,
    )
    # Keep primary actions visible, but consolidate secondary management
    # controls into one compact menu on both PC and Phone Mode.
    auto_btn = discord.ui.Button(
        label=ui_text(self.language, "Curate Now"),
        emoji="✨",
        style=discord.ButtonStyle.success,
        row=management_row,
    ) if curate_active and not self.phone_mode else None

    more_options = []
    if auto_curate_owned:
      more_options.append(discord.SelectOption(
          label=ui_text(
              self.language,
              f"Auto-Curate: {'ON' if auto_curate_enabled else 'OFF'}",
          ),
          value="toggle_auto_curate",
          emoji="🖼️",
      ))
    if auto_upgrade_owned:
      more_options.append(discord.SelectOption(
          label=ui_text(
              self.language,
              f"Auto-Upgrade Engine: {'ON' if auto_upgrade_enabled else 'OFF'}",
          ),
          value="toggle_auto_upgrade",
          emoji="⚙️",
      ))
    if self.phone_mode and curate_active:
      more_options.append(discord.SelectOption(
          label=ui_text(self.language, "Curate Now"),
          value="curate",
          emoji="✨",
      ))
    has_active_filters = (
        self.category_filter != "All"
        or self.sort_order != "az"
        or bool(self.search_query)
    )
    if has_active_filters:
      more_options.append(discord.SelectOption(
          label=ui_text(self.language, "Reset filters"),
          value="reset_filters",
          emoji="🔄",
      ))
    more_options.append(discord.SelectOption(
        label=ui_text(self.language, "Refresh"),
        value="refresh",
        emoji="🔄",
    ))
    more_actions_select = discord.ui.Select(
        placeholder=ui_text(self.language, "More Actions"),
        options=more_options[:25],
        min_values=1,
        max_values=1,
        row=4,
    )

    async def search(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.send_modal(_MuseumSearchModal(self))

    async def clear_filters(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      self.category_filter = "All"
      self.game_filter = "All"
      self.tier_filter = "All"
      self.sort_order = "az"
      self.search_query = ""
      self.page = 0
      self._rebuild_controls()
      embed, files = await asyncio.to_thread(self.build_payload)
      await self._update_gallery(interaction, embed, files)

    async def change_page(interaction: discord.Interaction, delta: int):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      self.page = max(0, min(pages - 1, self.page + delta))
      self._rebuild_controls()
      embed, files = await asyncio.to_thread(self.build_payload)
      await self._update_gallery(interaction, embed, files)

    async def _auto_curate_impl(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      async with _player_lock(self.cog, self.uid):
        data = await asyncio.to_thread(self.cog._load_saves)
        player = self.cog._get_player(self.uid, data)
        if hasattr(self.cog, "_auto_curate_displays"):
          self.cog._auto_curate_displays(player)
        await self.cog._save_data(data)
      self.player = player
      self.page = 0
      self._rebuild_controls()
      embed, files = await asyncio.to_thread(self.build_payload, player)
      await self._update_gallery(interaction, embed, files)

    async def open_progression(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction, ephemeral=True, thinking=True)
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.uid, data)
      self.player = player
      progression_view = MuseumProgressionView(
          self.cog, interaction.user.id, player, parent_view=self
      )
      message = await interaction.edit_original_response(
          embed=progression_view.build_embed(),
          view=progression_view,
      )
      progression_view.message = message

    async def refresh(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      data = await asyncio.to_thread(self.cog._load_saves)
      self.player = self.cog._get_player(self.uid, data)
      self._rebuild_controls()
      embed, files = await asyncio.to_thread(self.build_payload)
      await self._update_gallery(interaction, embed, files)

    async def auto_curate(interaction: discord.Interaction):
      if not claim_view_interaction(self):
        if not interaction_is_done(interaction):
          await _localized_interaction_send(
              interaction, _view_locale(self),
              "This action is already being processed. Please wait.",
              ephemeral=True,
          )
        return
      try:
        await _auto_curate_impl(interaction)
      finally:
        release_view_interaction(self)

    async def _toggle_automation_impl(interaction: discord.Interaction, item_id: str):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      action_logs = []
      async with _player_lock(self.cog, self.uid):
        data = await asyncio.to_thread(self.cog._load_saves)
        player = self.cog._get_player(self.uid, data)
        if item_id not in player.get("owned_items", []):
          return await _localized_followup_send(
              interaction, _view_locale(self),
              "You need to own this pass before toggling it.",
              ephemeral=True,
          )
        current = bool(
            player.get("item_toggles", {}).get(
                item_id, self.cog._item_toggle_default(item_id)
            )
        )
        player.setdefault("item_toggles", {})[item_id] = not current
        if not current:
          if item_id == "auto_curate":
            self.cog._auto_curate_displays(player)
          elif item_id == "auto_upgrade":
            action_logs.extend(self.cog._run_auto_upgrade(player))
        await self.cog._save_data(data)
      self.player = player
      self._rebuild_controls()
      embed, files = await asyncio.to_thread(self.build_payload, player)
      await self._update_gallery(interaction, embed, files)
      state = "ON" if not current else "OFF"
      message = f"{SHOP_ITEMS[item_id]['name']} is now {state}."
      if action_logs:
        message += "\n" + "\n".join(action_logs)
      await _localized_followup_send(
          interaction, _view_locale(self), message, ephemeral=True
      )

    async def toggle_automation(interaction: discord.Interaction, item_id: str):
      if not claim_view_interaction(self):
        if not interaction_is_done(interaction):
          await _localized_interaction_send(
              interaction, _view_locale(self),
              "This action is already being processed. Please wait.",
              ephemeral=True,
          )
        return
      try:
        await _toggle_automation_impl(interaction, item_id)
      finally:
        release_view_interaction(self)

    async def choose_more_action(interaction: discord.Interaction):
      selected = str((interaction.data or {}).get("values", ["refresh"])[0])
      if selected == "toggle_auto_curate" and auto_curate_owned:
        return await _toggle_automation_impl(interaction, "auto_curate")
      if selected == "toggle_auto_upgrade" and auto_upgrade_owned:
        return await _toggle_automation_impl(interaction, "auto_upgrade")
      if selected == "curate" and self.phone_mode and curate_active:
        return await _auto_curate_impl(interaction)
      if selected == "reset_filters" and has_active_filters:
        return await clear_filters(interaction)
      return await refresh(interaction)

    search_btn.callback = single_flight_callback(self, search)
    prev_btn.callback = single_flight_callback(self, lambda i: change_page(i, -1))
    next_btn.callback = single_flight_callback(self, lambda i: change_page(i, 1))
    progression_btn.callback = single_flight_callback(self, open_progression)
    if auto_btn is not None:
      auto_btn.callback = auto_curate
    more_actions_select.callback = single_flight_callback(self, choose_more_action)

    gallery_buttons = (
        search_btn, prev_btn, next_btn, progression_btn, auto_btn,
        more_actions_select,
    )
    if not self.phone_mode:
      gallery_buttons = (
          search_btn, prev_btn, page_btn, next_btn, progression_btn,
          auto_btn, more_actions_select,
      )
    for item in gallery_buttons:
      if item is not None:
        self.add_item(item)

  async def on_timeout(self):
    await _disable_view_on_timeout(self)


class _SectionedMuseumSearchModal(AstrixModal):
  def __init__(self, parent):
    self.parent_view = parent
    super().__init__(title=ui_text(parent.language, "Search Curio Archive"))
    self.query_input = discord.ui.TextInput(
        placeholder=ui_text(parent.language, "Search Curios, collections or categories..."),
        required=False, max_length=80,
    )
    self.add_item(discord.ui.Label(
        text=ui_text(parent.language, "Curio name or keyword"),
        component=self.query_input,
    ))
    localize_modal(self, parent.language)

  async def on_submit(self, interaction: discord.Interaction):
    parent = self.parent_view
    if not await parent._check_owner(interaction):
      return
    if not interaction_is_done(interaction):
      await defer_interaction(interaction)
    parent.logic.search_query = str(self.query_input.value or "").strip()
    parent.logic.page = 0
    payload = await asyncio.to_thread(parent.logic.build_payload, parent.player)
    parent._render(payload)
    message = getattr(parent, "message", None) or getattr(interaction, "message", None)
    if message is None:
      return await _localized_followup_send(
          interaction, parent.language,
          "The original Museum panel is no longer available. Run a museum command again.",
          ephemeral=True,
      )
    await _localized_message_edit(
        message, parent.language, view=parent, attachments=parent.banner_files
    )
    parent.message = message


class SectionedMuseumView(AstrixLayoutView):
  """Components V2 Curio Museum. Reuses the existing Curio renderer and save logic."""

  def __init__(
      self, cog, user_id: int, player: dict,
      display_name: str = "Curator", initial_payload=None,
  ):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.player = dict(player or {})
    self.display_name = display_name
    self.language = normalize_language(self.player.get("language", "en"))
    self.phone_mode = is_phone_mode(self.player)
    self.logic = MuseumView(cog, user_id, self.player, display_name=display_name)
    self.logic.clear_items()
    self.logic.message = None
    self.logic.image_message = None
    self.banner_files: list[discord.File] = []
    self.message = None
    # Initial Pillow/banner rendering is prepared by the async caller in a
    # worker thread; callbacks may still supply their already-built payload.
    self._pending_payload = initial_payload
    self._render()

  def _page_count(self) -> int:
    names = self.logic._get_displayed(self.player)
    per_page = max(1, int(self.logic.PER_PAGE))
    return max(1, (len(names) + per_page - 1) // per_page)

  def _render(self, payload=None):
    self.clear_items()
    self.logic.player = self.player
    self.logic.language = self.language
    self.logic.phone_mode = self.phone_mode
    if payload is None:
      payload = getattr(self, "_pending_payload", None)
    if payload is None:
      raise RuntimeError(
          "SectionedMuseumView requires a pre-rendered payload; "
          "prepare MuseumView.build_payload with asyncio.to_thread first."
      )
    self._pending_payload = None
    embed, files = payload
    self.banner_files = list(files or [])
    if self.banner_files:
      for file in self.banner_files:
        file.fp.seek(0)
      gallery = discord.ui.MediaGallery()
      gallery.add_item(media=self.banner_files[0])
      self.add_item(gallery)

    parts = []
    if embed.title:
      parts.append(f"# {embed.title}")
    if embed.description:
      parts.append(embed.description)
    if not self.phone_mode:
      for field in embed.fields:
        parts.append(f"**{field.name}**\n{field.value}")
      footer = getattr(embed, "footer", None)
      if getattr(footer, "text", None):
        parts.append(f"*{footer.text}*")
    self.add_item(discord.ui.TextDisplay("\n\n".join(parts)[:3900]))
    self.add_item(discord.ui.Separator())

    categories = sorted({
        str(item.get("category") or "Curios")
        for item in ASTRIX_CURIO_ARCHIVE if item.get("category")
    }, key=str.casefold)
    options = [discord.SelectOption(
        label=ui_text(self.language, "All Curio Collections"),
        value="All", emoji="🌌", default=self.logic.category_filter == "All",
    )]
    options.extend(discord.SelectOption(
        label=translate_catalog_description(self.language, category)[:100],
        value=category[:100], emoji="🏛️",
        default=self.logic.category_filter == category,
    ) for category in categories)
    category_select = discord.ui.Select(
        placeholder=ui_text(self.language, "Choose a Curio collection..."),
        min_values=1, max_values=1, options=options[:25],
    )
    category_select.callback = single_flight_callback(self, self._on_category)
    self.add_item(discord.ui.ActionRow(category_select))

    sort_select = discord.ui.Select(
        placeholder=ui_text(self.language, "Sort Curios..."),
        min_values=1, max_values=1,
        options=[
            discord.SelectOption(label=ui_text(self.language, "A–Z"), value="az", emoji="🔤",
                                 default=self.logic.sort_order == "az"),
            discord.SelectOption(label=ui_text(self.language, "Z–A"), value="za", emoji="🔠",
                                 default=self.logic.sort_order == "za"),
        ],
    )
    sort_select.callback = single_flight_callback(self, self._on_sort)
    self.add_item(discord.ui.ActionRow(sort_select))

    page_count = self._page_count()
    self.logic.page = max(0, min(int(self.logic.page), page_count - 1))
    search = discord.ui.Button(label=ui_text(self.language, "Search"), emoji="🔎",
                               style=discord.ButtonStyle.primary)
    previous = discord.ui.Button(label=None, emoji="◀️", style=discord.ButtonStyle.secondary,
                                  disabled=self.logic.page <= 0)
    previous._astrix_icon_only = True
    page = discord.ui.Button(label=f"{self.logic.page + 1}/{page_count}",
                             style=discord.ButtonStyle.secondary, disabled=True)
    next_button = discord.ui.Button(label=None, emoji="▶️", style=discord.ButtonStyle.secondary,
                                    disabled=self.logic.page >= page_count - 1)
    next_button._astrix_icon_only = True
    reset = discord.ui.Button(label=ui_text(self.language, "Reset"), emoji="🔄",
                              style=discord.ButtonStyle.secondary,
                              disabled=(self.logic.category_filter == "All"
                                        and self.logic.sort_order == "az"
                                        and not self.logic.search_query))
    search.callback = single_flight_callback(self, self._search)
    previous.callback = single_flight_callback(self, self._previous)
    next_button.callback = single_flight_callback(self, self._next)
    reset.callback = single_flight_callback(self, self._reset)
    self.add_item(discord.ui.ActionRow(search, previous, page, next_button, reset))

    owned = set(self.player.get("owned_items") or [])
    toggles = self.player.get("item_toggles") or {}
    actions = [
        discord.ui.Button(label=ui_text(self.language, "Upgrades"), emoji="⬆️",
                          style=discord.ButtonStyle.primary),
        discord.ui.Button(label=ui_text(self.language, "Refresh"), emoji="🔄",
                          style=discord.ButtonStyle.secondary),
    ]
    has_curate = (hasattr(self.cog, "_has_active_item")
                  and self.cog._has_active_item(self.player, "auto_curate"))
    if has_curate:
      actions.append(discord.ui.Button(label=ui_text(self.language, "Curate Now"),
                                       emoji="✨", style=discord.ButtonStyle.success))
    if "auto_curate" in owned:
      actions.append(discord.ui.Button(
          label=ui_text(self.language, "Auto-Curate") + ": " + ui_text(self.language, "ON" if toggles.get("auto_curate", False) else "OFF"),
          emoji="🖼️", style=discord.ButtonStyle.secondary))
    if "auto_upgrade" in owned:
      actions.append(discord.ui.Button(
          label=ui_text(self.language, "Auto-Upgrade") + ": " + ui_text(self.language, "ON" if toggles.get("auto_upgrade", False) else "OFF"),
          emoji="⚙️", style=discord.ButtonStyle.secondary))
    actions[0].callback = single_flight_callback(self, self._open_upgrades)
    actions[1].callback = single_flight_callback(self, self._refresh_museum)
    cursor = 2
    if has_curate:
      actions[cursor].callback = single_flight_callback(self, self._auto_curate)
      cursor += 1
    if "auto_curate" in owned:
      actions[cursor].callback = single_flight_callback(self, lambda i: self._toggle_automation(i, "auto_curate"))
      cursor += 1
    if "auto_upgrade" in owned:
      actions[cursor].callback = single_flight_callback(self, lambda i: self._toggle_automation(i, "auto_upgrade"))
    self.add_item(discord.ui.ActionRow(*actions[:5]))
    localize_view(self, self.language)

  async def _render_and_edit(self, interaction):
    payload = await asyncio.to_thread(self.logic.build_payload, self.player)
    self._pending_payload = payload
    self._render()
    await interaction.edit_original_response(view=self, attachments=self.banner_files)

  async def _check_owner(self, interaction) -> bool:
    return await self.logic._check_owner(interaction)

  async def _on_category(self, interaction):
    if not await self._check_owner(interaction):
      return
    selected = str((interaction.data or {}).get("values", ["All"])[0])
    categories = {str(item.get("category") or "Curios") for item in ASTRIX_CURIO_ARCHIVE}
    if selected == "All" or selected in categories:
      self.logic.category_filter = selected
    self.logic.page = 0
    await self._update(interaction)

  async def _on_sort(self, interaction):
    if not await self._check_owner(interaction):
      return
    selected = str((interaction.data or {}).get("values", ["az"])[0])
    if selected in {"az", "za"}:
      self.logic.sort_order = selected
    self.logic.page = 0
    await self._update(interaction)

  async def _update(self, interaction):
    await defer_interaction(interaction)
    payload = await asyncio.to_thread(self.logic.build_payload, self.player)
    self._pending_payload = payload
    self._render()
    await interaction.edit_original_response(view=self, attachments=self.banner_files)

  async def _search(self, interaction):
    if not await self._check_owner(interaction):
      return
    await interaction.response.send_modal(_SectionedMuseumSearchModal(self))

  async def _previous(self, interaction):
    if not await self._check_owner(interaction):
      return
    self.logic.page = max(0, self.logic.page - 1)
    await self._update(interaction)

  async def _next(self, interaction):
    if not await self._check_owner(interaction):
      return
    self.logic.page = min(self._page_count() - 1, self.logic.page + 1)
    await self._update(interaction)

  async def _reset(self, interaction):
    if not await self._check_owner(interaction):
      return
    self.logic.category_filter = "All"
    self.logic.sort_order = "az"
    self.logic.search_query = ""
    self.logic.page = 0
    await self._update(interaction)

  async def _refresh_museum(self, interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    async with _player_lock(self.cog, self.uid):
      data = await asyncio.to_thread(self.cog._load_saves)
      self.player = self.cog._get_player(self.uid, data)
    self.language = normalize_language(self.player.get("language", "en"))
    self.phone_mode = is_phone_mode(self.player)
    self.logic.player = self.player
    self.logic.language = self.language
    self.logic.phone_mode = self.phone_mode
    await self._render_and_edit(interaction)

  async def _auto_curate(self, interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    async with _player_lock(self.cog, self.uid):
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.uid, data)
      if hasattr(self.cog, "_auto_curate_displays"):
        self.cog._auto_curate_displays(player)
      await self.cog._save_data(data)
    self.player = player
    self.logic.player = player
    self.logic.page = 0
    await self._render_and_edit(interaction)

  async def _toggle_automation(self, interaction, item_id: str):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    logs = []
    async with _player_lock(self.cog, self.uid):
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.uid, data)
      if item_id not in (player.get("owned_items") or []):
        return await _localized_followup_send(interaction, self.language,
            "You need to own this pass before toggling it.", ephemeral=True)
      toggles = player.setdefault("item_toggles", {})
      current = bool(toggles.get(item_id, self.cog._item_toggle_default(item_id)))
      toggles[item_id] = not current
      if not current:
        if item_id == "auto_curate":
          self.cog._auto_curate_displays(player)
        elif item_id == "auto_upgrade":
          logs.extend(self.cog._run_auto_upgrade(player))
      await self.cog._save_data(data)
    self.player = player
    self.logic.player = player
    await self._render_and_edit(interaction)
    message = ui_text(self.language, "Automation setting updated: {item} is now {state}.").format(
        item=ui_text(self.language, SHOP_ITEMS[item_id]["name"]),
        state=ui_text(self.language, "ON" if not current else "OFF"),
    )
    if logs:
      message += "\n" + "\n".join(logs)
    await _localized_followup_send(interaction, self.language, message, ephemeral=True)

  async def _open_upgrades(self, interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction, ephemeral=True, thinking=True)
    data = await asyncio.to_thread(self.cog._load_saves)
    player = self.cog._get_player(self.uid, data)
    progression = MuseumProgressionView(self.cog, interaction.user.id, player, parent_view=self.logic)
    sent = await interaction.followup.send(
        embed=progression.build_embed(), view=progression, ephemeral=True, wait=True
    )
    progression.message = sent

  async def on_timeout(self):
    await _disable_view_on_timeout(self)



class _InventorySearchModal(AstrixModal, title="Search Inventory"):
  query_input = discord.ui.Label(
      text="Item name / keyword",
      component=discord.ui.TextInput(
          placeholder="Search Armaments, Curios, Geodes or items...",
          required=False,
          max_length=80,
      ),
  )

  def __init__(self, inventory_view: "InventoryView"):
    language = normalize_language(getattr(inventory_view, "language", "en"))
    super().__init__(title=ui_text(language, "Search Inventory"))
    localize_modal(self, language)
    self.inventory_view = inventory_view
    if inventory_view.search_query:
      self.query_input.component.default = inventory_view.search_query

  async def on_submit(self, interaction: discord.Interaction):
    view = self.inventory_view
    if not await view._check_owner(interaction):
      return
    message = getattr(view, "message", None) or getattr(interaction, "message", None)
    if message is None:
      return await _localized_interaction_send(interaction, _view_locale(self),
          "I couldn't reconnect this search to the original Inventory panel. Run a inv command again.",
          ephemeral=True,
      )
    if not interaction_is_done(interaction):
      await defer_interaction(interaction)
    view.search_query = str(self.query_input.component.value or "").strip()
    view.page = 0
    view._rebuild_controls()
    embed = view.build_embed()
    await _localized_message_edit(message, _view_locale(self), embed=embed, view=view)
    view.message = message


  async def on_timeout(self):
    """Leave the parent view usable when this search modal expires."""
    return

class InventoryView(AstrixView):
  """Paginated list of a curator's owned Armaments, Curios, Geodes and items."""

  CATEGORIES = [
      ("armaments", "Armaments", "⚔️"),
      ("curios", "Curios", "🏺"),
      ("geodes", "Geodes", "💎"),
      ("fragments", "Fragments", "🧩"),
      ("items", "Passes & Items", "🎒"),
  ]
  PER_PAGE = 8

  def __init__(self, cog, user_id: int, player: dict, display_name: str = "Curator"):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.display_name = display_name
    self.phone_mode = is_phone_mode(player)
    self.PER_PAGE = 3 if self.phone_mode else type(self).PER_PAGE
    self.category = "armaments"
    self.search_query = ""
    self.sort_order = "az"
    self.page = 0
    self.message = None
    # Open the first category that actually contains something owned. A new
    # curator usually starts with Geodes, not an empty Armaments list.
    for category_key, _, _ in self.CATEGORIES:
      self.category = category_key
      if self._get_category_entries():
        break
    else:
      self.category = "armaments"
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await _localized_interaction_send(interaction, _view_locale(self), 
          "Run a inventory command yourself to view your own items.",
          ephemeral=True,
      )
      return False
    return True

  def _get_category_entries(self) -> list[dict]:
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    entries: list[dict] = []
    completed = self.player.get("completed") or []
    if not isinstance(completed, list):
      completed = []

    if self.category in {"armaments", "curios"}:
      for name in dict.fromkeys(x for x in completed if isinstance(x, str)):
        info = pool.get(name) or {}
        section = str(info.get("section") or "").strip().lower()
        is_armament = section in ARMAMENT_SECTIONS
        is_curio = (
            str(info.get("game") or "").strip().upper() == "ASTRIX"
            and str(info.get("id") or "") in _ASTRIX_CURIO_IDS
            and section in {"curio", "curios"}
        )
        if (self.category == "armaments" and not is_armament) or (
            self.category == "curios" and not is_curio
        ):
          continue
        rarity = str(info.get("rarity") or "Common")
        game = str(info.get("game") or "ASTRAL")
        entries.append({
            "name": name,
            "emoji": "⚔️" if self.category == "armaments" else "🏺",
            "rarity": rarity,
            "quantity": 1,
            "detail": f"{game} • {section.title()} • Restored",
        })

    elif self.category == "geodes":
      stones = self.player.get("stones") or {}
      if not isinstance(stones, dict):
        stones = {}
      for stone_key, config in GEODE_STONES.items():
        quantity = max(0, int(stones.get(stone_key, 0) or 0))
        if quantity <= 0:
          continue
        entries.append({
            "name": str(config.get("name") or stone_key.title()),
            "emoji": str(config.get("emoji") or "💎"),
            "rarity": str(config.get("min_tier") or "Common"),
            "quantity": quantity,
            "detail": f"Minimum rarity: {config.get('min_tier', 'Common')} • Use a crack command",
        })

    elif self.category == "fragments":
      fragments = self.player.get("fragments") or {}
      if not isinstance(fragments, dict):
        fragments = {}
      for name, raw_count in fragments.items():
        quantity = max(0, int(raw_count or 0))
        if quantity <= 0:
          continue
        info = pool.get(name) or {}
        if not _is_current_supply_item(info):
          continue
        rarity = str(info.get("rarity") or "Common")
        required = required_fragments_for_entry(str(name), info)
        entries.append({
            "name": str(name),
            "emoji": "🧩",
            "rarity": rarity,
            "quantity": quantity,
            "detail": f"{info.get('game', 'Unknown game')} • {quantity}/{required} fragments",
        })

    elif self.category == "items":
      owned = set(self.player.get("owned_items") or [])
      consumables = self.player.get("consumables") or {}
      if not isinstance(consumables, dict):
        consumables = {}
      for item_id, config in SHOP_ITEMS.items():
        quantity = max(0, int(consumables.get(item_id, 0) or 0))
        if item_id in owned and not config.get("consumable"):
          if config.get("toggleable"):
            state = "ON" if (self.player.get("item_toggles") or {}).get(item_id, self.cog._item_toggle_default(item_id)) else "OFF"
            category_label = ui_text(self.language, str(config.get("category") or "Item"))
            state_label = f"{category_label} • {ui_text(self.language, state)}"
          else:
            category_label = ui_text(self.language, str(config.get("category") or "Item"))
            state_label = f"{category_label} • {ui_text(self.language, 'Owned')}"
          entries.append({
              "name": str(config.get("name") or item_id.replace("_", " ").title()),
              "emoji": str(config.get("emoji") or "🎒"),
              "rarity": "Common",
              "quantity": 1,
              "detail": state_label,
          })
        elif quantity > 0:
          entries.append({
              "name": str(config.get("name") or item_id.replace("_", " ").title()),
              "emoji": str(config.get("emoji") or "🎒"),
              "rarity": "Common",
              "quantity": quantity,
              "detail": f"{ui_text(self.language, str(config.get('category') or 'Consumable'))} • {ui_text(self.language, 'Consumable')}",
          })
      for item_id, raw_count in consumables.items():
        if item_id in SHOP_ITEMS:
          continue
        quantity = max(0, int(raw_count or 0))
        if quantity > 0:
          entries.append({
              "name": str(item_id).replace("_", " ").title(),
              "emoji": "🎒",
              "rarity": "Common",
              "quantity": quantity,
              "detail": "Consumable",
          })

    entries.sort(
        key=lambda entry: str(entry.get("name") or "").casefold(),
        reverse=self.sort_order == "za",
    )
    query = self.search_query.strip().casefold()
    if query:
      entries = [
          entry for entry in entries
          if query in str(entry.get("name") or "").casefold()
          or query in str(entry.get("detail") or "").casefold()
      ]
    return entries

  def build_embed(self) -> discord.Embed:
    language = _view_locale(self)
    entries = self._get_category_entries()
    total_pages = max(1, (len(entries) + self.PER_PAGE - 1) // self.PER_PAGE)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.PER_PAGE
    chunk = entries[start:start + self.PER_PAGE]
    category_label, category_emoji = next(
        ((label, emoji) for key, label, emoji in self.CATEGORIES if key == self.category),
        ("Inventory", "🎒"),
    )
    shard_key = SHARD_CURRENCY.get("key", "astral_shards")
    balance = ui_text(
        language,
        "💰 Coins: **{coins}** • {shard_emoji} {shard_name}: **{shards}**",
    ).format(
        coins=f"{int(self.player.get('coins', 0) or 0):,}",
        shard_emoji=SHARD_CURRENCY.get("emoji", "💠"),
        shard_name=ui_text(language, str(SHARD_CURRENCY.get("name", "Astral Shards"))),
        shards=f"{int(self.player.get(shard_key, 0) or 0):,}",
    )
    lines = []
    for entry in chunk:
      rarity = str(entry.get("rarity", "Common"))
      rarity_emoji = TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["emoji"]
      lines.append(
          f"{entry.get('emoji', rarity_emoji)} {rarity_emoji} **{entry['name']}** • x{int(entry['quantity'])}\n"
          f"   {ui_text(language, str(entry.get('detail', rarity)))}"
      )
    body = "\n".join(lines) if lines else ui_text(
        language, "No owned entries found in this category."
    )
    query_line = ui_text(language, "\nSearch: **{query}**").format(
        query=self.search_query
    ) if self.search_query else ""
    description = ui_text(
        language,
        "{balance}\n\n**{category_emoji} {category}** • {count} items{query_line}\n\n"
        "{body}\n\nPage {page}/{total} • {count} items total",
    ).format(
        balance=balance,
        category_emoji=category_emoji,
        category=ui_text(language, category_label),
        count=f"{len(entries):,}",
        query_line=query_line,
        body=body,
        page=self.page + 1,
        total=total_pages,
    )
    embed = discord.Embed(
        title=ui_text(language, "🎒 {display_name}'s Inventory").format(
            display_name=discord.utils.escape_markdown(self.display_name)
        ),
        description=description,
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    embed.set_footer(
        text=ui_text(language, "ASTRIX • Your owned items, sorted by rarity")
    )
    return embed

  def _rebuild_controls(self):
    self.clear_items()
    # Keep category and sort in separate single-select menus. Combining them
    # creates two default options in one component (Discord error 50035).
    self.category = self.category if self.category in {key for key, _, _ in self.CATEGORIES} else "armaments"
    self.sort_order = self.sort_order if self.sort_order in {"az", "za"} else "az"

    if self.phone_mode:
      combined_options = [
          discord.SelectOption(
              label=ui_text(_view_locale(self), "Category · {category}").format(category=ui_text(_view_locale(self), label)),
              value=f"category:{key}",
              emoji=emoji,
          )
          for key, label, emoji in self.CATEGORIES
      ]
      combined_options.extend([
          discord.SelectOption(label=ui_text(_view_locale(self), "Sort: A–Z"), value="sort:az", emoji="🔤"),
          discord.SelectOption(label=ui_text(_view_locale(self), "Sort: Z–A"), value="sort:za", emoji="🔠"),
      ])
      if self.search_query:
        combined_options.append(discord.SelectOption(
            label=ui_text(_view_locale(self), "Clear Search"), value="clear:search", emoji="✖",
        ))
      combined_select = discord.ui.Select(
          placeholder=ui_text(_view_locale(self), "Choose inventory category..."),
          min_values=1,
          max_values=1,
          options=combined_options,
      )

      async def _on_phone_category_sort(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        await defer_interaction(interaction)
        selected = (interaction.data or {}).get("values", [""])[0]
        kind, _, value = selected.partition(":")
        if kind == "category" and value in {key for key, _, _ in self.CATEGORIES}:
          self.category = value
        elif kind == "sort" and value in {"az", "za"}:
          self.sort_order = value
        elif kind == "clear" and value == "search":
          self.search_query = ""
        self.page = 0
        self._rebuild_controls()
        await _localized_message_edit(interaction.message, _view_locale(self), embed=self.build_embed(), view=self)

      combined_select.callback = single_flight_callback(self, _on_phone_category_sort)
      self.add_item(combined_select)
    else:
      category_options = [
          discord.SelectOption(
              label=ui_text(_view_locale(self), label),
              value=key,
              emoji=emoji,
              default=(self.category == key),
          )
          for key, label, emoji in self.CATEGORIES
      ]
      category_select = discord.ui.Select(
          placeholder=ui_text(_view_locale(self), "Choose inventory category..."),
          min_values=1,
          max_values=1,
          options=category_options,
          row=0,
      )

      async def _on_category(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        await defer_interaction(interaction)
        selected_category = (interaction.data or {}).get("values", [""])[0]
        if selected_category in {key for key, _, _ in self.CATEGORIES}:
          self.category = selected_category
        self.page = 0
        self._rebuild_controls()
        await _localized_message_edit(interaction.message, _view_locale(self), embed=self.build_embed(), view=self)

      category_select.callback = single_flight_callback(self, _on_category)
      self.add_item(category_select)

      sort_options = [
          discord.SelectOption(
              label=ui_text(_view_locale(self), "Sort: A–Z"), value="az", emoji="🔤",
              default=self.sort_order == "az",
          ),
          discord.SelectOption(
              label=ui_text(_view_locale(self), "Sort: Z–A"), value="za", emoji="🔠",
              default=self.sort_order == "za",
          ),
      ]
      sort_select = discord.ui.Select(
          placeholder=ui_text(_view_locale(self), "Sort inventory alphabetically..."),
          min_values=1,
          max_values=1,
          options=sort_options,
          row=1,
      )

      async def _on_sort(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        await defer_interaction(interaction)
        selected_sort = (interaction.data or {}).get("values", [""])[0]
        if selected_sort in {"az", "za"}:
          self.sort_order = selected_sort
        self.page = 0
        self._rebuild_controls()
        await _localized_message_edit(interaction.message, _view_locale(self), embed=self.build_embed(), view=self)

      sort_select.callback = single_flight_callback(self, _on_sort)
      self.add_item(sort_select)

    entries = self._get_category_entries()
    pages = max(1, (len(entries) + self.PER_PAGE - 1) // self.PER_PAGE)
    self.page = max(0, min(self.page, pages - 1))
    search_btn = discord.ui.Button(
        label=ui_text(_view_locale(self), "Search"), emoji="🔎", style=discord.ButtonStyle.primary, row=2
    )
    clear_btn = discord.ui.Button(
        label=ui_text(_view_locale(self), "Clear Search"), emoji="✖", style=discord.ButtonStyle.secondary,
        row=2, disabled=not self.search_query,
    )
    prev_btn = discord.ui.Button(
        label=None, emoji="◀", style=discord.ButtonStyle.secondary,
        row=2, disabled=self.page <= 0,
    )
    prev_btn._astrix_icon_only = True
    next_btn = discord.ui.Button(
        label=None, emoji="▶", style=discord.ButtonStyle.secondary,
        row=2, disabled=self.page >= pages - 1,
    )
    next_btn._astrix_icon_only = True

    async def _on_search(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.send_modal(_InventorySearchModal(self))

    async def _on_clear(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      self.search_query = ""
      self.page = 0
      self._rebuild_controls()
      await _localized_message_edit(interaction.message, _view_locale(self), embed=self.build_embed(), view=self)

    async def _on_page(interaction: discord.Interaction, delta: int):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      self.page = max(0, min(pages - 1, self.page + delta))
      self._rebuild_controls()
      await _localized_message_edit(interaction.message, _view_locale(self), embed=self.build_embed(), view=self)

    search_btn.callback = single_flight_callback(self, _on_search)
    clear_btn.callback = single_flight_callback(self, _on_clear)
    prev_btn.callback = single_flight_callback(self, lambda i: _on_page(i, -1))
    next_btn.callback = single_flight_callback(self, lambda i: _on_page(i, 1))
    action_buttons = (search_btn, prev_btn, next_btn)
    if not self.phone_mode:
      action_buttons = (search_btn, clear_btn, prev_btn, next_btn)
    for item in action_buttons:
      self.add_item(item)

  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class GeodeCrackResultsView(AstrixView):
  """Compact, artwork-first result pager for one- or five-stone crack batches."""

  def __init__(
      self,
      owner_id: int,
      stone_name: str,
      stone_emoji: str,
      results: list[dict],
      summary: str = "",
      language: str = "en",
  ):
    super().__init__(timeout=600)
    self.owner_id = int(owner_id)
    self.stone_name = str(stone_name or "Geode")
    self.stone_emoji = str(stone_emoji or "🪨")
    self.results = [item for item in (results or []) if isinstance(item, dict)]
    self.summary = str(summary or "").strip()
    self.language = normalize_language(language)
    self.page = 0
    self.message = None
    self._rebuild_controls()

  def _rebuild_controls(self):
    self.clear_items()
    total = max(1, len(self.results))
    previous = discord.ui.Button(
        label=None,
        emoji="◀️",
        style=discord.ButtonStyle.secondary,
        disabled=self.page <= 0,
        row=0,
    )
    previous._astrix_icon_only = True
    next_button = discord.ui.Button(
        label=None,
        emoji="▶️",
        style=discord.ButtonStyle.secondary,
        disabled=self.page >= total - 1,
        row=0,
    )
    next_button._astrix_icon_only = True
    page_label = discord.ui.Button(
        label=f"{self.page + 1}/{total}",
        style=discord.ButtonStyle.secondary,
        disabled=True,
        row=0,
    )
    previous.callback = single_flight_callback(self, self._previous)
    next_button.callback = single_flight_callback(self, self._next)
    self.add_item(previous)
    self.add_item(page_label)
    self.add_item(next_button)

  async def _change_page(self, interaction: discord.Interaction, delta: int):
    if int(interaction.user.id) != self.owner_id:
      return await _localized_interaction_send(
          interaction, self.language,
          "❌ This crack result belongs to another curator.",
          ephemeral=True,
      )
    if not interaction_is_done(interaction):
      await defer_interaction(interaction)
    self.page = max(0, min(len(self.results) - 1, self.page + delta))
    self._rebuild_controls()
    embed, files = await asyncio.to_thread(self.build_payload)
    await _localized_message_edit(
        interaction.message, self.language,
        embed=embed, attachments=files, view=self,
    )

  async def _previous(self, interaction: discord.Interaction):
    await self._change_page(interaction, -1)

  async def _next(self, interaction: discord.Interaction):
    await self._change_page(interaction, 1)

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    total = len(self.results)
    if not total:
      embed = discord.Embed(
          title=ui_text(self.language, "{stone_emoji} Crack Results").format(stone_emoji=self.stone_emoji),
          description=ui_text(self.language, "No result details are available."),
          color=discord.Color.gold(),
      )
      return embed, []

    self.page = max(0, min(self.page, total - 1))
    result = self.results[self.page]
    name = str(result.get("name") or ui_text(self.language, "Unknown Entry"))
    game = str(result.get("game") or ui_text(self.language, "Unknown game"))
    rarity = ui_text(self.language, str(result.get("rarity") or "Common"))
    embed = discord.Embed(
        title=f"{self.stone_emoji} {name}",
        description=ui_text(self.language, str(result.get("result") or "Entry discovered.")),
        color=discord.Color.gold(),
    )
    embed.set_author(
        name=ui_text(
            self.language,
            "Crack Result {page}/{total} · {stone_name}",
        ).format(page=self.page + 1, total=total, stone_name=ui_text(self.language, self.stone_name))
    )
    embed.add_field(
        name=ui_text(self.language, "Discovery"),
        value=f"**{game}** · **{rarity}**",
        inline=False,
    )
    if self.page == 0 and self.summary:
      embed.add_field(
          name=ui_text(self.language, "Batch Summary"),
          value=ui_text(self.language, self.summary)[:1024],
          inline=False,
      )
    embed.set_footer(
        text=ui_text(
            self.language, "ASTRIX • {page} of {total} results"
        ).format(page=self.page + 1, total=total)
    )

    files: list[discord.File] = []
    image_path = result.get("image")
    if image_path and os.path.isfile(image_path):
      safe_name = re.sub(
          r"[^a-zA-Z0-9._-]", "_",
          f"crack_result_{self.page + 1}_{os.path.basename(image_path)}",
      )
      files.append(discord.File(image_path, filename=safe_name))
      embed.set_image(url=f"attachment://{safe_name}")
    return embed, files

  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class GeodeView(AstrixView):

  def __init__(self, cog, user_id: int, player: dict):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.selected_stone = next(
        (key for key in ('primordial', 'astral', 'rough')
         if int(player.get('stones', {}).get(key, 0) or 0) > 0),
        'rough',
    )
    self.crack_count = 1
    self.last_crack_at = 0.0
    self.message = None
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await _localized_interaction_send(interaction, _view_locale(self),
          '❌ Only the command requester can manage these Geode Stones.', ephemeral=True)
      return False
    return True

  def _refresh_player(self):
    loader = getattr(self.cog, "_load_player_snapshot", None)
    if callable(loader):
      self.player = loader(self.uid)
    else:
      data = self.cog._load_saves()
      self.player = self.cog._get_player(self.uid, data)
    return self.player

  def _rebuild_controls(self):
    self.clear_items()
    options = []
    for key, cfg in GEODE_STONES.items():
      count = int(self.player.get('stones', {}).get(key, 0) or 0)
      options.append(discord.SelectOption(
          label=f"{cfg['name']} · x{count}"[:100], value=key,
          description=f"{cfg['min_tier']}+ • {cfg['cost']:,} Coins"[:100],
          emoji=cfg.get('emoji'), default=(key == self.selected_stone)))
    select = discord.ui.Select(placeholder=ui_text(self.player.get("language"), "Choose a Geode Stone..."), options=options, row=0)
    select.callback = self._on_stone_select
    self.add_item(select)
    count_select = discord.ui.Select(
        placeholder=ui_text(self.player.get("language"), "Crack quantity: 1 or 5"),
        options=[
            discord.SelectOption(label='Crack 1', value='1', emoji='🔹', default=self.crack_count == 1),
            discord.SelectOption(label='Crack 5', value='5', emoji='💠', default=self.crack_count == 5),
        ], row=1)
    count_select.callback = self._on_count_select
    self.add_item(count_select)
    cfg = GEODE_STONES[self.selected_stone]
    owned = int(self.player.get('stones', {}).get(self.selected_stone, 0) or 0)
    event = self.cog._get_active_event(self.cog._load_saves()) if hasattr(self.cog, '_get_active_event') else None
    can_buy = (not cfg.get('event_only') or bool(event)) and int(self.player.get('coins', 0) or 0) >= int(cfg['cost'])
    buy = discord.ui.Button(label=ui_text(self.player.get("language"), "Buy · {cost} Coins").format(cost=f"{cfg['cost']:,}"), emoji='🛒',
        style=discord.ButtonStyle.success,
        disabled=(cfg.get('event_only', False) and not event) or not can_buy, row=2)
    buy.callback = self._on_buy
    self.add_item(buy)
    effective_count = min(self.crack_count, owned)
    crack = discord.ui.Button(label=ui_text(self.player.get("language"), "Crack ×{count}").format(count=effective_count), emoji='💥',
        style=discord.ButtonStyle.primary, disabled=owned <= 0, row=2)
    crack.callback = self._on_crack
    self.add_item(crack)
    localize_view(self, self.player.get('language'))

  def build_embed(self) -> discord.Embed:
    self._refresh_player()
    language = normalize_language(self.player.get("language", "en"))
    event = self.cog._get_active_event(self.cog._load_saves()) if hasattr(self.cog, "_get_active_event") else None
    stones = self.player.get("stones", {})
    lines = []
    for key, cfg in GEODE_STONES.items():
      count = int(stones.get(key, 0) or 0)
      status = "Event exclusive" if cfg.get("event_only") else "Available"
      if cfg.get("event_only") and event:
        status = "Event active"
      lines.append(ui_text(
          language,
          "{emoji} **{name}** · **x{count}**\n{description}\n{cost} Coins · {status}",
      ).format(
          emoji=cfg["emoji"],
          name=cfg["name"],
          count=count,
          description=ui_text(language, str(cfg["desc"])),
          cost=f"{cfg['cost']:,}",
          status=ui_text(language, status),
      ))
    selected = GEODE_STONES[self.selected_stone]
    balance = int(self.player.get("coins", 0) or 0)
    embed = discord.Embed(
        title=ui_text(language, "💎 ASTRIX  /  GEODE ARCHIVE"),
        description=ui_text(
            language,
            "**Wallet:** {coins} Coins\nSelect a stone and quantity below, then Buy or Crack.",
        ).format(coins=f"{balance:,}"),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    embed.add_field(
        name=ui_text(language, "STONE INVENTORY"),
        value="\n\n".join(lines)[:1024],
        inline=False,
    )
    embed.add_field(
        name=ui_text(language, "SELECTED"),
        value=ui_text(
            language,
            "{emoji} **{name}**\nMinimum rarity: **{rarity}+**\n"
            "Full Character unlock: **{character_chance}** • Other entries: **{item_chance}** • Bonus fragments: **+{fragments}**",
        ).format(
            emoji=selected["emoji"],
            name=selected["name"],
            rarity=ui_text(language, str(selected["min_tier"])),
            character_chance=f"{selected['full_character_chance']:.0%}",
            item_chance=f"{selected['full_item_chance']:.0%}",
            fragments=selected["bonus_fragments"],
        ),
        inline=False,
    )
    artwork_url = _geode_artwork_url(self.selected_stone)
    if artwork_url:
      # Show the complete stone artwork; thumbnails crop it into a small side panel.
      embed.set_image(url=artwork_url)
    embed.set_footer(
        text=ui_text(
            language,
            "ASTRIX • Geode Stones • Purchases and cracks are saved to your profile",
        )
    )
    return localize_embed(embed, language)

  @single_flight_view_callback
  async def _on_stone_select(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    self.selected_stone = interaction.data['values'][0]
    self._refresh_player()
    self._rebuild_controls()
    await _localized_original_edit(interaction, _view_locale(self), embed=self.build_embed(), view=self)

  @single_flight_view_callback
  async def _on_count_select(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    self.crack_count = int(interaction.data['values'][0])
    self._refresh_player()
    self._rebuild_controls()
    await _localized_original_edit(interaction, _view_locale(self), embed=self.build_embed(), view=self)

  @single_flight_view_callback
  async def _on_buy(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    message = ''
    async with _player_lock(self.cog, self.uid):
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.uid, data)
      cfg = GEODE_STONES[self.selected_stone]
      event = self.cog._get_active_event(data) if hasattr(self.cog, '_get_active_event') else None
      if cfg.get('event_only') and not event:
        message = '🔒 Primordial Relic Core is only available during an active Geode Event.'
      elif int(player.get('coins', 0) or 0) < int(cfg['cost']):
        message = f"❌ Need {cfg['cost']:,} Coins. Balance: {int(player.get('coins', 0) or 0):,}."
      else:
        player['coins'] -= int(cfg['cost'])
        player.setdefault('stones', {})[self.selected_stone] = int(player.get('stones', {}).get(self.selected_stone, 0) or 0) + 1
        await self.cog._save_data(data)
        message = f"🛍️ Purchased 1x {cfg['emoji']} {cfg['name']}."
      self.player = player
    self._rebuild_controls()
    await _localized_original_edit(interaction, _view_locale(self), embed=self.build_embed(), view=self)
    await _localized_followup_send(interaction, _view_locale(self), ui_text(self.player.get('language'), message), ephemeral=True)

  @single_flight_view_callback
  async def _on_crack(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    now = time.monotonic()
    if now - self.last_crack_at < 3.0:
      return await _localized_interaction_send(
          interaction, _view_locale(self),
          "⏳ Please wait a moment before cracking another batch.",
          ephemeral=True,
      )
    self.last_crack_at = now
    await defer_interaction(interaction)
    # Component interactions do not contain application-command data;
    # Context.from_interaction() raises ValueError for this callback.
    class _CrackInteractionContext:
      author = interaction.user

      async def send(_self, content=None, **kwargs):
        return await interaction.followup.send(content, **kwargs)

    ctx = _CrackInteractionContext()
    async with _player_lock(self.cog, self.uid):
      await self.cog._crack_cmd_locked(ctx, self.selected_stone, self.crack_count)
    self._refresh_player()
    self._rebuild_controls()
    await _localized_original_edit(interaction, _view_locale(self), embed=self.build_embed(), view=self)

  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class GeodeSectionView(AstrixLayoutView):
  """Compact Geode panel with item descriptions and right-side purchase actions."""

  def __init__(self, cog, user_id: int, player: dict, data: dict | None = None):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.player = dict(player or {})
    self.language = normalize_language(self.player.get("language", "en"))
    self.phone_mode = is_phone_mode(self.player)
    self.selected_stone = next(
        (key for key in ("primordial", "astral", "rough")
         if int(self.player.get("stones", {}).get(key, 0) or 0) > 0),
        "rough",
    )
    self.crack_count = 1
    self.last_crack_at = 0.0
    self.message = None
    self._render(data)

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await _localized_interaction_send(
          interaction, self.language,
          "Only the curator who opened this Geode panel can use it.",
          ephemeral=True,
      )
      return False
    return True

  def _load_player(self, data=None):
    if data is None:
      data = self.cog._load_saves()
    self.player = self.cog._get_player(self.uid, data)
    self.language = normalize_language(self.player.get("language"))
    # A saved device-mode change should take effect on the next render.
    self.phone_mode = is_phone_mode(self.player)
    return data

  def _render(self, data=None):
    self.clear_items()
    data = self._load_player(data)
    coins = int(self.player.get("coins", 0) or 0)
    self.add_item(discord.ui.TextDisplay(
        ui_text(
            self.language,
            "# 💎 ASTRIX / GEODE ARCHIVE\n"
            "**Wallet:** {coins} Coins\n"
            "Choose a stone below. Each Buy button stays beside its item description.",
        ).format(coins=f"{coins:,}")
    ))
    self.add_item(discord.ui.Separator())
    # Keep the Geode archive visual: show the selected stone on phones and all
    # three existing stones on wider layouts without changing purchase logic.
    artwork_gallery = discord.ui.MediaGallery()
    artwork_keys = (
        [self.selected_stone]
        if self.phone_mode
        else list(GEODE_ARTWORK_FILES)
    )
    for stone_key in artwork_keys:
      artwork_url = _geode_artwork_url(stone_key)
      if artwork_url:
        artwork_gallery.add_item(
            media=artwork_url,
            description=GEODE_STONES[stone_key]["name"][:256],
        )
    self.add_item(artwork_gallery)
    event = self.cog._get_active_event(data) if hasattr(self.cog, "_get_active_event") else None
    if self.phone_mode:
      selected_cfg = GEODE_STONES[self.selected_stone]
      selected_owned = int(self.player.get("stones", {}).get(self.selected_stone, 0) or 0)
      event_locked = bool(selected_cfg.get("event_only") and not event)
      can_buy = not event_locked and coins >= int(selected_cfg["cost"])
      status = "Event exclusive — currently unavailable" if event_locked else "Available"
      if selected_cfg.get("event_only") and event:
        status = "Geode Event active"
      self.add_item(discord.ui.TextDisplay(
          ui_text(
              self.language,
              "## {emoji} {name}  ·  ×{owned}\n"
              "Minimum rarity: **{rarity}+** · **{cost} Coins**\n"
              "Full Character unlock: **{character_chance}** • Other entries: **{item_chance}** • Bonus fragments: **+{fragments}**\n"
              "{status}\n\n"
              "Select another stone below to inspect it. Buy and Crack actions stay together here.",
          ).format(
              emoji=selected_cfg["emoji"],
              name=selected_cfg["name"],
              owned=selected_owned,
              rarity=ui_text(self.language, str(selected_cfg["min_tier"])),
              cost=f"{selected_cfg['cost']:,}",
              character_chance=f"{selected_cfg['full_character_chance']:.0%}",
              item_chance=f"{selected_cfg['full_item_chance']:.0%}",
              fragments=selected_cfg["bonus_fragments"],
              status=ui_text(self.language, status),
          )
      ))
      buy = discord.ui.Button(label=ui_text(self.language, "Buy · {cost}").format(cost=f"{selected_cfg['cost']:,}"), emoji="🛒",
          style=discord.ButtonStyle.success, disabled=not can_buy)
      buy.callback = lambda interaction, stone=self.selected_stone: self._buy(interaction, stone)
      self.add_item(discord.ui.ActionRow(buy))
    else:
      for key, cfg in GEODE_STONES.items():
        owned = int(self.player.get("stones", {}).get(key, 0) or 0)
        event_locked = bool(cfg.get("event_only") and not event)
        can_buy = not event_locked and coins >= int(cfg["cost"])
        status = "Event exclusive — currently unavailable" if event_locked else "Available"
        if cfg.get("event_only") and event:
          status = "Geode Event active"
        description = ui_text(
            self.language,
            "**{emoji} {name}** · Owned: **×{owned}**\n"
            "{description}\n"
            "Minimum rarity: **{rarity}+** · Full Character unlock: **{character_chance}** • Other entries: **{item_chance}** • Bonus fragments: **+{fragments}**\n"
            "Price: **{cost} Coins** · {status}",
        ).format(
            emoji=cfg["emoji"],
            name=cfg["name"],
            owned=owned,
            description=ui_text(self.language, str(cfg["desc"])),
            rarity=ui_text(self.language, str(cfg["min_tier"])),
            character_chance=f"{cfg['full_character_chance']:.0%}",
            item_chance=f"{cfg['full_item_chance']:.0%}",
            fragments=cfg["bonus_fragments"],
            cost=f"{cfg['cost']:,}",
            status=ui_text(self.language, status),
        )
        buy = discord.ui.Button(label=ui_text(self.language, "Buy"), emoji="🛒", style=discord.ButtonStyle.success, disabled=not can_buy)
        buy.callback = lambda interaction, stone=key: self._buy(interaction, stone)
        self.add_item(discord.ui.Section(discord.ui.TextDisplay(description), accessory=buy))
        self.add_item(discord.ui.Separator(visible=True))
      selected_cfg = GEODE_STONES[self.selected_stone]
      selected_owned = int(self.player.get("stones", {}).get(self.selected_stone, 0) or 0)
      selected_details = ui_text(
          self.language,
          "**Crack stones**\nSelected: **{name}** · Owned: **×{owned}**",
      ).format(name=selected_cfg["name"], owned=selected_owned)
      self.add_item(discord.ui.TextDisplay(selected_details))
    stone_options = [
        discord.SelectOption(
            label=f"{cfg['name']} · ×{int(self.player.get('stones', {}).get(key, 0) or 0)}",
            value=key,
            emoji=cfg.get("emoji"),
            default=(key == self.selected_stone),
        )
        for key, cfg in GEODE_STONES.items()
    ]
    stone_select = discord.ui.Select(
        placeholder=ui_text(self.language, "Choose which stone to crack..."),
        options=stone_options,
        min_values=1,
        max_values=1,
    )
    stone_select.callback = self._select_stone
    self.add_item(discord.ui.ActionRow(stone_select))

    one = discord.ui.Button(label="Crack 1", emoji="💥", style=discord.ButtonStyle.primary,
        disabled=int(self.player.get("stones", {}).get(self.selected_stone, 0) or 0) < 1)
    five = discord.ui.Button(label="Crack 5", emoji="💠", style=discord.ButtonStyle.primary,
        disabled=int(self.player.get("stones", {}).get(self.selected_stone, 0) or 0) < 5)
    one.callback = lambda interaction: self._crack(interaction, 1)
    five.callback = lambda interaction: self._crack(interaction, 5)
    self.add_item(discord.ui.ActionRow(one, five))
    self.add_item(discord.ui.TextDisplay(ui_text(
        self.language,
        "Purchases and cracks are saved to your Curator profile. Only the person who opened this panel can use its controls.",
    )))
    localize_view(self, self.language)

  @single_flight_view_callback
  async def _select_stone(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    self.selected_stone = interaction.data["values"][0]
    data = await asyncio.to_thread(self.cog._load_saves)
    self._render(data)
    await interaction.edit_original_response(view=self)

  @single_flight_view_callback
  async def _buy(self, interaction: discord.Interaction, stone_key: str):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    message = ""
    async with _player_lock(self.cog, self.uid):
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.uid, data)
      cfg = GEODE_STONES[stone_key]
      event = self.cog._get_active_event(data) if hasattr(self.cog, "_get_active_event") else None
      if cfg.get("event_only") and not event:
        message = ui_text(self.language, "This stone is only available during an active Geode Event.")
      elif int(player.get("coins", 0) or 0) < int(cfg["cost"]):
        message = ui_text(
            self.language,
            "Not enough Coins. Need {cost}; balance: {balance}.",
        ).format(cost=f"{cfg['cost']:,}", balance=f"{int(player.get('coins', 0) or 0):,}")
      else:
        player["coins"] = int(player.get("coins", 0) or 0) - int(cfg["cost"])
        player.setdefault("stones", {})[stone_key] = int(player.get("stones", {}).get(stone_key, 0) or 0) + 1
        await self.cog._save_data(data)
        self.selected_stone = stone_key
        message = ui_text(
            self.language, "Purchased 1x {name}."
        ).format(name=cfg["name"])
      self.player = player
    self._render(data)
    await interaction.edit_original_response(view=self)
    await _localized_followup_send(interaction, self.language, message, ephemeral=True)

  @single_flight_view_callback
  async def _crack(self, interaction: discord.Interaction, count: int):
    if not await self._check_owner(interaction):
      return
    now = time.monotonic()
    if now - self.last_crack_at < 3.0:
      return await _localized_interaction_send(
          interaction, self.language,
          "Please wait a moment before cracking another batch.",
          ephemeral=True,
      )
    self.last_crack_at = now
    await defer_interaction(interaction)
    # A component interaction has no command payload, so it cannot be
    # converted with Context.from_interaction(). Provide the small context
    # interface used by _crack_cmd_locked instead, routing its result to the
    # interaction follow-up.
    class _CrackInteractionContext:
      author = interaction.user

      async def send(_self, content=None, **kwargs):
        return await interaction.followup.send(content, **kwargs)

    ctx = _CrackInteractionContext()
    async with _player_lock(self.cog, self.uid):
      await self.cog._crack_cmd_locked(ctx, self.selected_stone, count)
    data = await asyncio.to_thread(self.cog._load_saves)
    self.player = self.cog._get_player(self.uid, data)
    self._render(data)
    await interaction.edit_original_response(view=self)

  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class _TeamSlotSectionModal(AstrixModal):
  def __init__(self, parent, slot: int):
    self.parent_view = parent
    self.language = _view_locale(parent)
    self.slot = slot
    current = parent._team_slots()[slot]
    member = current or ""
    armament = parent._equipped(member) if member else ""
    super().__init__(title=ui_text(
        self.language, "Edit Team Slot {slot}"
    ).format(slot=slot + 1))
    self.character = discord.ui.TextInput(
        placeholder=ui_text(self.language, "Enter a restored character name"),
        default=member[:80] if member else None,
        required=False,
        max_length=80,
    )
    self.armament = discord.ui.TextInput(
        placeholder=ui_text(self.language, "Enter a restored Armament name"),
        default=armament[:80] if armament else None,
        required=False,
        max_length=80,
    )
    self.add_item(discord.ui.Label(
        text=ui_text(self.language, "Character name (blank clears slot)"), component=self.character
    ))
    self.add_item(discord.ui.Label(
        text=ui_text(self.language, "Armament name (blank unequips)"), component=self.armament
    ))
    localize_modal(self, _view_locale(parent))

  @single_flight_view_callback
  async def on_submit(self, interaction: discord.Interaction):
    parent = self.parent_view
    if str(interaction.user.id) != parent.uid:
      return await interaction.response.send_message(
          ui_text(self.language, "Only the curator who opened this Team panel can edit it."), ephemeral=True
      )
    char_name = str(self.character.value or "").strip()
    arm_name = str(self.armament.value or "").strip()
    error = None
    await defer_interaction(interaction)
    async with _player_lock(parent.cog, parent.uid):
      data = await asyncio.to_thread(parent.cog._load_saves)
      player = parent.cog._get_player(parent.uid, data)
      team = _normalize_team_slots(player.get("team"))
      old_member = team[self.slot] if self.slot < len(team) else ""
      if not char_name:
        team[self.slot] = ""
        if old_member:
          player.setdefault("equipped_armaments", {}).pop(old_member, None)
        arm_name = ""
      else:
        canonical = format_character_display_name(char_name)
        pool = getattr(parent.cog, "artifact_pool", {}) or {}
        info = pool.get(canonical) or next(
            (v for k, v in pool.items()
             if format_character_display_name(k).casefold() == canonical.casefold()),
            None,
        )
        completed = {
            re.sub(r"[^a-z0-9]", "", str(x).casefold())
            for x in (player.get("completed") or [])
        }
        norm = re.sub(r"[^a-z0-9]", "", canonical.casefold())
        if not info or str(info.get("section") or "").casefold() not in {"characters", "character"} or norm not in completed:
          error = ui_text(
              self.language, "{name} is not a restored Character in your collection."
          ).format(name=canonical)
        else:
          for idx, existing in enumerate(team):
            if idx != self.slot and existing and format_character_display_name(existing).casefold() == canonical.casefold():
              error = ui_text(
                  self.language, "{name} is already assigned to Slot {slot}."
              ).format(name=canonical, slot=idx + 1)
              break
          if error is None:
            team[self.slot] = canonical
            if old_member and old_member != canonical:
              player.setdefault("equipped_armaments", {}).pop(old_member, None)
            if arm_name:
              arm_norm = re.sub(r"[^a-z0-9]", "", arm_name.casefold())
              armament_match = next(
                  (name for name, item in pool.items()
                   if str((item or {}).get("section") or "").casefold() in ARMAMENT_SECTIONS
                   and re.sub(r"[^a-z0-9]", "", str(name).casefold()) == arm_norm
                   and re.sub(r"[^a-z0-9]", "", str(name).casefold()) in completed),
                  None,
              )
              if not armament_match:
                error = ui_text(
                    self.language, "{name} is not a restored Armament in your collection."
                ).format(name=arm_name)
              else:
                player.setdefault("equipped_armaments", {})[canonical] = armament_match
            else:
              player.setdefault("equipped_armaments", {}).pop(canonical, None)
      if error is None:
        player["team"] = team
        await parent.cog._save_data(data)
    if error:
      return await _localized_followup_send(interaction, parent.language, f"❌ {error}", ephemeral=True)
    parent.player = player
    await parent._render_async()
    # A modal-submit interaction has no reliable original message reference.
    # Edit the actual Team panel that opened the modal instead.
    message = getattr(parent, "message", None)
    if message is not None:
      await _localized_message_edit(
          message, parent.language, view=parent, attachments=parent.banner_files
      )
    else:
      await _localized_followup_send(
          interaction, parent.language,
          ui_text(self.language, "Team updated. Reopen your Team panel to see the latest lineup."),
          ephemeral=True,
      )


class SectionedTeamView(AstrixLayoutView):
  """Four concise team rows with one edit action aligned to the right."""

  def __init__(self, cog, user_id: int, player: dict, display_name: str = "Curator"):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.player = dict(player or {})
    self.display_name = display_name
    self.language = normalize_language(self.player.get("language", "en"))
    self.phone_mode = is_phone_mode(self.player)
    # Phone Mode starts with the useful team summary and keeps per-character
    # descriptions behind one explicit control. Artwork and edit actions remain.
    self.show_details = not self.phone_mode
    self.slot_page = 0
    self.message = None
    self.logic = TeamView(cog, user_id, player, display_name)
    self.banner_files: list[discord.File] = []
    # Component construction is cheap; render the Pillow banner in the
    # asynchronous preparation step before this view is sent.
    self._render(banner_files=[])

  async def _render_async(self):
    """Render artwork off the event loop, then rebuild Discord components."""
    self.logic.player = self.player
    _, files = await asyncio.to_thread(self.logic.build_payload, self.player)
    self._render(banner_files=files)

  def _team_slots(self):
    self.logic.player = self.player
    return self.logic._get_team_slots(self.player)

  def _equipped(self, member):
    if not member:
      return ""
    return self.logic._get_equipped_for_member(self.player, member) or ""

  def _render(self, banner_files=None):
    self.clear_items()
    self.logic.player = self.player
    team = self._team_slots()
    buffs = compute_team_loadout_buffs(
        team, self.player.get("equipped_armaments") or {}
    )
    # Preserve the existing illustrated team banner inside the V2 layout.
    if banner_files is None:
      # Pagination and detail toggles do not change the team artwork. Reuse
      # the last rendered banner; data-changing actions call _render_async().
      banner_files = self.banner_files
    self.banner_files = banner_files
    if banner_files:
      gallery = discord.ui.MediaGallery()
      gallery.add_item(media=banner_files[0])
      self.add_item(gallery)
    synergy = self.cog._compute_synergy(self.player) if hasattr(self.cog, "_compute_synergy") else 1.0
    bonus_template = (
        "**Team totals:** +{coin_bonus} Coins · +{luck_bonus} Luck · "
        "+{synergy_bonus} Synergy · +{extra_drop} bonus fragments · "
        "+{geode_chance} Geode chance · +{fragment_chance} Fragment chance"
    )
    bonus_values = dict(
        coin_bonus=f"{buffs.get('coin_mult', 0.0):.0%}",
        luck_bonus=f"{buffs.get('luck_mult', 0.0):.0%}",
        synergy_bonus=f"{buffs.get('synergy_flat', 0.0):.2f}",
        extra_drop=int(buffs.get("extra_drop", 0)),
        geode_chance=f"{buffs.get('geode_chance', 0.0):.1%}",
        fragment_chance=f"{buffs.get('bonus_fragment_chance', 0.0):.1%}",
    )
    bonus_summary = ui_text(self.language, bonus_template).format(**bonus_values)
    if buffs.get("team_amp") is not None:
      bonus_summary += ui_text(
          self.language, " · ×{team_amp} Team Amplification"
      ).format(team_amp=f"{1 + float(buffs.get('team_amp', 0) or 0):.2f}")
    header = ui_text(
        self.language,
        "# 👥 {display_name}'s Active Team\n"
        "**Museum Synergy:** ×{synergy} · **Slots:** {slots}/4\n{page}{bonus}",
    ).format(
        display_name=discord.utils.escape_markdown(self.display_name),
        synergy=f"{synergy:.2f}",
        slots=sum(bool(x) for x in team),
        page=ui_text(self.language, "**Page:** {page}/2\n").format(page=self.slot_page + 1) if self.phone_mode else "",
        bonus=bonus_summary,
    )
    self.add_item(discord.ui.TextDisplay(header))
    self.add_item(discord.ui.Separator())
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    slot_start = self.slot_page * 2 if self.phone_mode else 0
    slot_end = min(slot_start + 2, 4) if self.phone_mode else 4
    for idx in range(slot_start, slot_end):
      member = team[idx] if idx < len(team) else ""
      armament = self._equipped(member)
      ability = get_character_ability(member) if member else {}
      ability_text = (
          translate_catalog_description(self.language, str(ability.get("desc") or "No character assigned yet."))
          if member else ui_text(self.language, "Assign a restored Character to this slot.")
      )
      info = pool.get(member) or {}
      game = info.get("game", "—") if member else "—"
      rarity = info.get("rarity", "—") if member else "—"
      body = ui_text(
          self.language,
          "**Slot {slot} · {member}**\n{game} · {rarity}\nArmament: **{armament}**",
      ).format(
          slot=idx + 1,
          member=member or ui_text(self.language, "Empty"),
          game=game,
          rarity=ui_text(self.language, str(rarity)),
          armament=armament or ui_text(self.language, "None"),
      )
      if self.show_details:
        body += f"\n{ability_text}"
      edit = discord.ui.Button(
          label=ui_text(self.language, "Edit" if member else "Assign"),
          emoji="✏️" if member else "➕",
          style=discord.ButtonStyle.primary,
      )
      edit.callback = single_flight_callback(self, lambda interaction, slot=idx: self._edit_slot(interaction, slot))
      self.add_item(discord.ui.Section(
          discord.ui.TextDisplay(body),
          accessory=edit,
      ))
      self.add_item(discord.ui.Separator(visible=True))

    owned_auto = "auto_equip_best" in (self.player.get("owned_items") or [])
    auto_enabled = bool((self.player.get("item_toggles") or {}).get("auto_equip_best"))
    auto_button = discord.ui.Button(
        label=ui_text(self.language, ("ON" if auto_enabled else "OFF") if owned_auto else "Locked"),
        emoji="⚔️",
        style=discord.ButtonStyle.success if owned_auto and auto_enabled else discord.ButtonStyle.secondary,
        disabled=not owned_auto,
    )
    auto_button.callback = self._toggle_auto_equip
    clear = discord.ui.Button(label=ui_text(self.language, "Clear Team"), emoji="🗑️", style=discord.ButtonStyle.danger)
    clear.callback = self._clear_team
    refresh = discord.ui.Button(label=ui_text(self.language, "Refresh"), emoji="🔄", style=discord.ButtonStyle.secondary)
    refresh.callback = single_flight_callback(self, self._refresh_panel)
    if self.phone_mode:
      details_button = discord.ui.Button(
          label=ui_text(self.language, "Hide details" if self.show_details else "Show details"),
          emoji="📖",
          style=discord.ButtonStyle.secondary,
      )
      details_button.callback = single_flight_callback(self, self._toggle_details)
      previous = discord.ui.Button(
          label=None, emoji="◀️", style=discord.ButtonStyle.secondary,
          disabled=self.slot_page <= 0,
      )
      previous.callback = single_flight_callback(self, self._previous_slots)
      next_button = discord.ui.Button(
          label=None, emoji="▶️", style=discord.ButtonStyle.secondary,
          disabled=self.slot_page >= 1,
      )
      next_button.callback = single_flight_callback(self, self._next_slots)
      self.add_item(discord.ui.ActionRow(details_button, previous, next_button))
      phone_actions = [clear, refresh]
      if owned_auto:
        phone_actions.insert(0, auto_button)
      self.add_item(discord.ui.ActionRow(*phone_actions))
    else:
      self.add_item(discord.ui.Section(
          discord.ui.TextDisplay(
              ui_text(
                  self.language,
                  "**Auto Equip Best**\n{description}",
              ).format(description=ui_text(
                  self.language,
                  "Automatically equip the highest-scoring owned compatible Armament when you run a Team command."
                  if owned_auto else "Requires the Auto-Equip Best pass.",
              ))
          ),
          accessory=auto_button,
      ))
      self.add_item(discord.ui.Section(
          discord.ui.TextDisplay(ui_text(self.language, "**Clear Team**\nRemove all assigned characters and equipped armaments.")),
          accessory=clear,
      ))
      self.add_item(discord.ui.Section(
          discord.ui.TextDisplay(ui_text(self.language, "**Refresh Team**\nReload your saved team and current bonuses.")),
          accessory=refresh,
      ))
    localize_view(self, self.language)

  async def _previous_slots(self, interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    self.slot_page = max(0, self.slot_page - 1)
    self._render()
    await interaction.edit_original_response(view=self, attachments=self.banner_files)

  async def _next_slots(self, interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    self.slot_page = min(1, self.slot_page + 1)
    self._render()
    await interaction.edit_original_response(view=self, attachments=self.banner_files)

  async def _toggle_details(self, interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    self.show_details = not self.show_details
    self._render()
    await interaction.edit_original_response(view=self, attachments=self.banner_files)

  async def _check_owner(self, interaction):
    if str(interaction.user.id) != self.uid:
      await _localized_interaction_send(interaction, self.language, "Only the curator who opened this Team panel can use it.", ephemeral=True)
      return False
    return True

  async def _edit_slot(self, interaction, slot):
    if not await self._check_owner(interaction):
      return
    await interaction.response.send_modal(_TeamSlotSectionModal(self, slot))

  @single_flight_view_callback
  async def _toggle_auto_equip(self, interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    async with _player_lock(self.cog, self.uid):
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.uid, data)
      if "auto_equip_best" not in (player.get("owned_items") or []):
        return await _localized_followup_send(
            interaction, self.language,
            "You need to own Auto-Equip Best before enabling it.",
            ephemeral=True,
        )
      toggles = player.setdefault("item_toggles", {})
      toggles["auto_equip_best"] = not bool(toggles.get("auto_equip_best"))
      await self.cog._save_data(data)
    self.player = player
    await self._render_async()
    await interaction.edit_original_response(view=self, attachments=self.banner_files)

  @single_flight_view_callback
  async def _clear_team(self, interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    async with _player_lock(self.cog, self.uid):
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.uid, data)
      player["team"] = []
      player["equipped_armaments"] = {}
      await self.cog._save_data(data)
    self.player = player
    await self._render_async()
    await interaction.edit_original_response(view=self, attachments=self.banner_files)

  async def _refresh_panel(self, interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    data = await asyncio.to_thread(self.cog._load_saves)
    self.player = self.cog._get_player(self.uid, data)
    await self._render_async()
    await interaction.edit_original_response(view=self, attachments=self.banner_files)

  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class _SectionedCatalogSearchModal(AstrixModal):
  def __init__(self, parent):
    self.parent_view = parent
    super().__init__(title=ui_text(parent.language, "Search Collection"))
    self.query_input = discord.ui.TextInput(
        placeholder="Enter a character, Armament, game or keyword...",
        required=False,
        max_length=80,
    )
    self.add_item(discord.ui.Label(
        text=ui_text(parent.language, "Name, game or keyword"),
        component=self.query_input,
    ))
    localize_modal(self, parent.language)

  async def on_submit(self, interaction: discord.Interaction):
    parent = self.parent_view
    if str(interaction.user.id) != parent.uid:
      return await interaction.response.send_message(ui_text(parent.language, "Only the curator who opened this panel can search it."), ephemeral=True)
    if not interaction_is_done(interaction):
      await defer_interaction(interaction)
    parent.logic.search_query = str(self.query_input.value or "").strip()
    parent.logic.page = 0
    parent.logic.cursor = 0
    parent.logic.show_detail = False
    parent._clear_logic_cache()
    await parent._render_async()
    # Modal submissions are not component-message callbacks. Update the
    # original catalog message through its stored message handle instead.
    message = getattr(parent, "message", None)
    if message is None:
      return await _localized_followup_send(
          interaction, parent.language,
          "I couldn't reconnect this search to the original panel. Run the command again.",
          ephemeral=True,
      )
    if parent.kind == "index" and parent.image_message is not None:
      await parent.image_message.edit(attachments=parent.banner_files)
      await _localized_message_edit(
          message, parent.language, view=parent, attachments=parent.render_files,
      )
    else:
      await _localized_message_edit(
          message, parent.language, view=parent,
          attachments=parent.banner_files + parent.render_files,
      )


class _SectionedCatalogView(AstrixLayoutView):
  """Reusable V2 list: each entry is a text section with a right-side Detail button."""

  def __init__(self, logic, kind: str):
    super().__init__(timeout=43200)
    self.logic = logic
    self.kind = kind
    self.uid = str(getattr(logic, "uid", getattr(logic, "requester_id", "")))
    self.language = _view_locale(logic)
    self.message = None
    self.image_message = None
    self.render_files: list[discord.File] = []
    # Each Section contributes nested text + accessory components. With
    # filters, separators and navigation, six entries exceed Discord's
    # 40-child limit; four keeps the full tree safely below the hard cap.
    self.phone_mode = bool(getattr(logic, "phone_mode", False))
    self.logic.per_page = 2 if self.phone_mode else 4
    self.banner_files: list[discord.File] = []
    # Build the component tree immediately; Pillow artwork is prepared by
    # _render_async() after the caller has acknowledged the command.
    self._render()

  async def _render_async(self):
    items, chunk, total_pages = self._filtered()
    banner_component = await asyncio.to_thread(
        self._make_banner, items, chunk, total_pages
    )
    self._render(banner_component=banner_component)

  def _local_art(self, item):
    name = str((item or {}).get("name") or "").strip()
    if not name:
      return None
    try:
      # Index owns a category-aware resolver with explicit Curio archive and
      # Geode fallbacks. Do not bypass it here: this LayoutView is the live
      # command surface, while MuseumIndexView's older embed renderer is not
      # used by the command.
      if self.kind == "index":
        resolver = getattr(self.logic, "_resolve_index_art", None)
        if callable(resolver):
          path = resolver(item)
        else:
          path = find_local_artwork(name, item)
      else:
        path = find_local_artwork(name, item)
      return path if path and os.path.isfile(path) else None
    except Exception:
      return None

  def _make_banner(self, items, chunk, total_pages):
    page = int(getattr(self.logic, "page", 0) or 0)
    if self.logic.show_detail and chunk:
      selected = dict(chunk[self.logic.cursor])
      if self.kind == "unlock":
        selected["fragments"] = int(self.logic.fragments.get(str(selected.get("name") or ""), 0) or 0)
        selected["required_fragments"] = required_fragments_for_entry(
            str(selected.get("name") or ""), selected
        )
      image = _stitch_renderers.render_index_detail_banner(
          selected, detail_resolver=self._local_art, phone_mode=self.phone_mode, _locale=self.language
      )
      filename = "astrix_catalog_detail.png"
    elif self.kind == "unlock":
      metrics = [
          f"CHARACTERS  {len(self.logic.unlocked_chars)}",
          f"ARMAMENTS  {len(self.logic.unlocked_arms)}",
          f"ENTRIES  {len(items):,}",
          f"STATUS  {self.logic.status_filter}",
      ]
      if self.phone_mode:
        # Match the two-entry phone list with two enlarged, readable artworks.
        banner_page = page
        banner_total_pages = total_pages
      else:
        banner_page = page
        banner_total_pages = total_pages
      banner_chunk = [
          {
              **entry,
              "fragments": int(self.logic.fragments.get(str(entry.get("name") or ""), 0) or 0),
              "required_fragments": required_fragments_for_entry(
                  str(entry.get("name") or ""), entry
              ),
          }
          for entry in chunk
      ]
      image = _stitch_renderers.render_unlock_grid(
          banner_chunk, getattr(self.logic.target_user, "display_name", "CURATOR"),
          metrics, banner_page, banner_total_pages, self._local_art,
          phone_mode=self.phone_mode, _locale=self.language,
      )
      filename = "astrix_unlock_archive.png"
    else:
      label = next((name for key, name, _ in self.logic.CATEGORY_TABS
                    if key == self.logic.cat_key), self.logic.cat_key.title())
      metrics = [
          f"ENTRIES  {len(items):,}",
          f"PAGE  {page + 1}/{total_pages}",
          f"GAME  {self.logic.game_filter}",
          f"RARITY  {self.logic.tier_filter}",
      ]
      if self.phone_mode:
        # Phone artwork follows the two-entry list so names and art remain legible.
        banner_page = page
        banner_total_pages = total_pages
        banner_chunk = chunk
      else:
        # Desktop keeps the denser eight-entry visual archive across two list pages.
        banner_page = page // 2
        banner_total_pages = max(1, (len(items) + 7) // 8)
        banner_start = banner_page * 8
        banner_chunk = items[banner_start:banner_start + 8]
      image = _stitch_renderers.render_index_grid(
          banner_chunk, label, metrics, banner_page, banner_total_pages,
          self._local_art, phone_mode=self.phone_mode, _locale=self.language,
      )
      filename = "astrix_index_archive.png"
    file = discord.File(io.BytesIO(_stitch_renderers.to_png_bytes(image)), filename=filename)
    self.banner_files = [file]
    # Discord's V2 MediaGallery attachment reference is intermittently rendered
    # as "Image failed to load" by clients for locally generated files. The live
    # Index sends this PNG as a normal image attachment in a companion message;
    # keep the older gallery path for other catalogue views.
    if self.kind == "index":
      return None
    gallery = discord.ui.MediaGallery()
    gallery.add_item(media=file)
    return gallery

  def _clear_logic_cache(self):
    for attr in ("_filtered_cache", "_category_cache"):
      cache = getattr(self.logic, attr, None)
      if isinstance(cache, dict):
        cache.clear()

  def _owner(self, interaction):
    return str(interaction.user.id) == self.uid

  async def _check_owner(self, interaction):
    if not self._owner(interaction):
      await _localized_interaction_send(interaction, self.language, "Only the curator who opened this panel can use it.", ephemeral=True)
      return False
    return True

  def _filtered(self):
    items = self.logic.get_filtered()
    per_page = max(1, int(getattr(self.logic, "per_page", 6) or 6))
    total_pages = max(1, (len(items) + per_page - 1) // per_page)
    self.logic.page = max(0, min(int(self.logic.page), total_pages - 1))
    start = self.logic.page * per_page
    chunk = items[start:start + per_page]
    self.logic.cursor = max(0, min(int(self.logic.cursor), max(0, len(chunk) - 1)))
    return items, chunk, total_pages

  def _header(self, items, total_pages):
    if self.kind == "unlock":
      title = ui_text(
          self.language,
          "🔓 {display_name}'s Unlocked Collection",
      ).format(display_name=self.logic.target_user.display_name)
      summary = ui_text(
          self.language,
          "**{characters} Characters** · **{armaments} Armaments** · "
          "**{count} matching entries** · Page **{page}/{total}**",
      ).format(
          characters=len(self.logic.unlocked_chars),
          armaments=len(self.logic.unlocked_arms),
          count=f"{len(items):,}",
          page=self.logic.page + 1,
          total=total_pages,
      )
    else:
      label = next(
          (name for key, name, _ in self.logic.CATEGORY_TABS if key == self.logic.cat_key),
          self.logic.cat_key.title(),
      )
      title = ui_text(
          self.language, "📚 ASTRIX Museum Index / {category}"
      ).format(category=ui_text(self.language, label))
      summary = ui_text(
          self.language, "**{count} matching entries** · Page **{page}/{total}**"
      ).format(count=f"{len(items):,}", page=self.logic.page + 1, total=total_pages)

    filters = []
    if getattr(self.logic, "game_filter", "All") != "All":
      filters.append(ui_text(self.language, "Game: {value}").format(value=self.logic.game_filter))
    if self.kind == "unlock":
      if self.logic.type_filter != "All":
        filters.append(ui_text(self.language, "Type: {value}").format(
            value=ui_text(self.language, str(self.logic.type_filter))
        ))
      if self.logic.status_filter != "All":
        filters.append(ui_text(self.language, "Status: {value}").format(
            value=ui_text(self.language, str(self.logic.status_filter))
        ))
    elif self.logic.tier_filter != "All":
      filters.append(ui_text(self.language, "Rarity: {value}").format(
          value=ui_text(self.language, str(self.logic.tier_filter))
      ))
    if self.logic.search_query:
      filters.append(ui_text(self.language, "Search: {query}").format(query=self.logic.search_query))
    if filters:
      summary += "\n" + " · ".join(filters)
    self.add_item(discord.ui.TextDisplay(f"# {title}\n{summary}"))
    self.add_item(discord.ui.Separator())

  def _add_select(self, placeholder, options, callback):
    select = discord.ui.Select(
        placeholder=ui_text(self.language, placeholder),
        options=options,
        min_values=1,
        max_values=1,
    )
    select.callback = single_flight_callback(self, callback)
    self.add_item(discord.ui.ActionRow(select))

  def _render(self, banner_component=None):
    self.clear_items()
    self.render_files = []
    items, chunk, total_pages = self._filtered()
    # Restore the Stitch-designed artwork banner after its async render.
    if banner_component is not None:
      self.add_item(banner_component)
    self._header(items, total_pages)

    if self.phone_mode:
      # Keep the primary Search action full-width on phones. Reset is a
      # secondary action and lives in the combined filter menu below.
      search = discord.ui.Button(label=ui_text(self.language, "Search"), emoji="🔎", style=discord.ButtonStyle.primary)
      search.callback = single_flight_callback(self, self._search)
      self.add_item(discord.ui.ActionRow(search))
    else:
      # Stitch-style action directory: explain each action on the left and put
      # its single, obvious button on the right instead of stacking a button bar.
      search = discord.ui.Button(label=ui_text(self.language, "Search"), emoji="🔎", style=discord.ButtonStyle.primary)
      search.callback = single_flight_callback(self, self._search)
      self.add_item(discord.ui.Section(
          discord.ui.TextDisplay(ui_text(self.language, "**Search entries**\nFind a character, armament or catalogue entry by name.")),
          accessory=search,
      ))
      clear = discord.ui.Button(label=ui_text(self.language, "Reset filters"), emoji="🔄", style=discord.ButtonStyle.secondary)
      clear.callback = single_flight_callback(self, self._clear)
      self.add_item(discord.ui.Section(
          discord.ui.TextDisplay(ui_text(self.language, "**Reset browsing**\nClear the active search, game and rarity filters.")),
          accessory=clear,
      ))

    if self.logic.show_detail and chunk:
      selected = chunk[self.logic.cursor]
      name = str(selected.get("name") or "Unknown")
      details = (
          f"**{name}**\n"
          + ui_text(
              self.language,
              "Game: **{game}** · Section: **{section}** · Rarity: **{rarity}**",
          ).format(
              game=selected.get("game", "Unknown"),
              section=ui_text(self.language, str(selected.get("section", "Entry"))),
              rarity=ui_text(self.language, str(selected.get("rarity", "Unrated"))),
          )
          + f"\n{translate_catalog_description(self.language, str(selected.get('subtitle') or ''))}\n"
          + f"{translate_catalog_description(self.language, str(selected.get('lore') or ''))}"
      )
      if self.kind == "unlock":
        fragments = int(self.logic.fragments.get(name, 0) or 0)
        required = required_fragments_for_entry(name, selected)
        status = ui_text(self.language, "Restored") if selected.get("is_unlocked") else ui_text(
            self.language, "{fragments}/{required} Fragments"
        ).format(fragments=fragments, required=required)
        details += "\n" + ui_text(self.language, "Restoration: **{status}**").format(status=status)
      back = discord.ui.Button(label=ui_text(self.language, "Back to List"), emoji="↩️", style=discord.ButtonStyle.secondary)
      back.callback = single_flight_callback(self, self._back_to_list)
      self.add_item(discord.ui.Section(discord.ui.TextDisplay(details), accessory=back))
      image_url = None
      local_path = None
      if self.kind == "unlock":
        local_path, image_url = self.logic._resolve_entry_image(selected)
      else:
        image_url = self.logic._resolve_image_url(selected)
      if self.kind != "index":
        if local_path and os.path.isfile(local_path):
          gallery = discord.ui.MediaGallery()
          detail_file = discord.File(local_path, filename="astrix_collection_detail.jpg")
          self.render_files.append(detail_file)
          gallery.add_item(media=detail_file)
          self.add_item(gallery)
        elif image_url and str(image_url).startswith(("http://", "https://")):
          gallery = discord.ui.MediaGallery()
          gallery.add_item(media=image_url, description=name[:256])
          self.add_item(gallery)
    else:
      if not chunk:
        self.add_item(discord.ui.TextDisplay(ui_text(self.language, "No matching entries. Try another filter or search term.")))
      for offset, entry in enumerate(chunk):
        name = str(entry.get("name") or "Unknown")
        game = str(entry.get("game") or "Unknown")
        rarity = str(entry.get("rarity") or "Unrated")
        if self.kind == "unlock":
          owned = bool(entry.get("is_unlocked")) or name.casefold() in {x.casefold() for x in self.logic.unlocked_chars + self.logic.unlocked_arms}
          state = ui_text(self.language, "RESTORED" if owned else "MISSING")
          sub = ui_text(self.language, "{game} · {rarity} · {status}").format(
              game=game, rarity=ui_text(self.language, rarity), status=state
          )
        else:
          sub = ui_text(self.language, "{game} · {rarity} · {section}").format(
              game=game,
              rarity=ui_text(self.language, rarity),
              section=ui_text(self.language, str(entry.get("section", "Entry"))),
          )
        button = discord.ui.Button(label=ui_text(self.language, "Details"), emoji="↗️", style=discord.ButtonStyle.primary)
        button.callback = single_flight_callback(self, lambda interaction, index=offset: self._show_detail(interaction, index))
        subtitle_text = translate_catalog_description(
            self.language, str(entry.get("subtitle") or "")
        )
        self.add_item(discord.ui.Section(
            discord.ui.TextDisplay(f"**{name}**\n{sub}\n{subtitle_text}"),
            accessory=button,
        ))
        self.add_item(discord.ui.Separator(visible=True))

    if self.phone_mode:
      filter_options = []
      if self.kind == "unlock":
        filter_options.extend(
            discord.SelectOption(label=ui_text(self.language, "Type · {type}").format(type=ui_text(self.language, label)), value=f"type:{key}", emoji=emoji)
            for key, label, emoji in self.logic.TYPE_FILTERS
        )
        filter_options.extend(
            discord.SelectOption(label=ui_text(self.language, "Status · {status}").format(status=ui_text(self.language, status)), value=f"status:{status}")
            for status in ("All", "Unlocked", "Missing")
        )
        games = self.logic._available_games()
        filter_options.append(discord.SelectOption(label=ui_text(self.language, "Game: All"), value="game:All"))
        filter_options.extend(
            discord.SelectOption(label=ui_text(self.language, "Game · {game}").format(game=game), value=f"game:{game}")
            for game in games[:10]
        )
        filter_options.extend([
            discord.SelectOption(label=ui_text(self.language, "Sort: A–Z"), value="sort:az"),
            discord.SelectOption(label=ui_text(self.language, "Sort: Z–A"), value="sort:za"),
        ])
        placeholder = ui_text(self.language, "Filters · {type_filter} · {status_filter} · {game_filter}").format(type_filter=ui_text(self.language, str(self.logic.type_filter)), status_filter=ui_text(self.language, str(self.logic.status_filter)), game_filter=self.logic.game_filter)
      else:
        filter_options.extend(
            discord.SelectOption(label=ui_text(self.language, "Category · {category}").format(category=ui_text(self.language, label)), value=f"category:{key}", emoji=emoji)
            for key, label, emoji in self.logic.CATEGORY_TABS
        )
        games = self.logic._available_games(self.logic._category_items())
        filter_options.append(discord.SelectOption(label=ui_text(self.language, "Game: All"), value="game:All"))
        filter_options.extend(
            discord.SelectOption(label=ui_text(self.language, "Game · {game}").format(game=game), value=f"game:{game}")
            for game in games[:10]
        )
        filter_options.extend(
            discord.SelectOption(label=ui_text(self.language, "Rarity · {rarity}").format(rarity=ui_text(self.language, tier)), value=f"tier:{tier}")
            for tier in self.logic.TIER_FILTERS
        )
        filter_options.extend([
            discord.SelectOption(label=ui_text(self.language, "Sort: A–Z"), value="sort:az"),
            discord.SelectOption(label=ui_text(self.language, "Sort: Z–A"), value="sort:za"),
        ])
        placeholder = ui_text(self.language, "Filters · {category} · {game_filter} · {rarity_filter}").format(category=ui_text(self.language, self.logic.cat_key.replace("_", " ").title()), game_filter=self.logic.game_filter, rarity_filter=ui_text(self.language, str(self.logic.tier_filter)))
      filter_options.append(discord.SelectOption(
          label=ui_text(self.language, "Reset filters"), value="reset:all", emoji="🔄",
      ))
      filter_select = discord.ui.Select(
          placeholder=placeholder[:150],
          options=filter_options[:25],
          min_values=1,
          max_values=1,
      )
      filter_select.callback = single_flight_callback(self, self._on_phone_filter)
      self.add_item(discord.ui.ActionRow(filter_select))
    else:
      if self.kind == "unlock":
        type_options = [
            discord.SelectOption(label=label, value=key, default=self.logic.type_filter == key, emoji=emoji)
            for key, label, emoji in self.logic.TYPE_FILTERS
        ]
        self._add_select("Collection type...", type_options, self._on_type)
        status_options = [
            discord.SelectOption(label=ui_text(self.language, "All Entries"), value="All", default=self.logic.status_filter == "All"),
            discord.SelectOption(label=ui_text(self.language, "Unlocked"), value="Unlocked", default=self.logic.status_filter == "Unlocked"),
            discord.SelectOption(label=ui_text(self.language, "Missing"), value="Missing", default=self.logic.status_filter == "Missing"),
            discord.SelectOption(label=ui_text(self.language, "Sort A–Z"), value="__SORT_AZ__"),
            discord.SelectOption(label=ui_text(self.language, "Sort Z–A"), value="__SORT_ZA__"),
        ]
        self._add_select("Status / Sort...", status_options, self._on_status)
        games = self.logic._available_games()
        game_options = [discord.SelectOption(label=ui_text(self.language, "All Games"), value="All", default=self.logic.game_filter == "All")]
        game_options.extend(discord.SelectOption(label=g[:100], value=g[:100], default=self.logic.game_filter.upper() == g.upper()) for g in games[:24])
        self._add_select("Filter by Game...", game_options, self._on_game)
      else:
        category_options = [
            discord.SelectOption(label=label, value=key, emoji=emoji, default=self.logic.cat_key == key)
            for key, label, emoji in self.logic.CATEGORY_TABS
        ]
        self._add_select("Index category...", category_options, self._on_category)
        games = self.logic._available_games(self.logic._category_items())
        game_options = [discord.SelectOption(label=ui_text(self.language, "All Games"), value="All", default=self.logic.game_filter == "All")]
        game_options.extend(discord.SelectOption(label=g[:100], value=g[:100], default=self.logic.game_filter.upper() == g.upper()) for g in games[:24])
        self._add_select("Filter by Game...", game_options, self._on_game)
        tier_options = [
            discord.SelectOption(label=ui_text(self.language, "Rarity: {rarity}").format(rarity=ui_text(self.language, tier)), value=tier, default=self.logic.tier_filter == tier)
            for tier in self.logic.TIER_FILTERS
        ]
        tier_options.extend([
            discord.SelectOption(label=ui_text(self.language, "Sort A–Z"), value="__SORT_AZ__"),
            discord.SelectOption(label=ui_text(self.language, "Sort Z–A"), value="__SORT_ZA__"),
        ])
        self._add_select("Rarity / Sort...", tier_options, self._on_tier)

    # Keep pagination as a single compact arrow bar beside the filter controls.
    # Discord requires selects and buttons to occupy separate ActionRows, so the
    # two arrows share one row rather than adding two full-width explanatory Sections.
    prev = discord.ui.Button(label=None, emoji="◀️", style=discord.ButtonStyle.secondary, disabled=self.logic.page <= 0)
    prev.callback = single_flight_callback(self, self._previous)
    next_button = discord.ui.Button(label=None, emoji="▶️", style=discord.ButtonStyle.secondary, disabled=self.logic.page >= total_pages - 1)
    next_button.callback = single_flight_callback(self, self._next)
    self.add_item(discord.ui.ActionRow(prev, next_button))
    localize_view(self, self.language)

  async def _update(self, interaction):
    await defer_interaction(interaction)
    await self._render_async()
    if self.kind == "index" and self.image_message is not None:
      # Keep the generated artwork as a normal Discord image attachment rather
      # than a V2 MediaGallery item; update it alongside the interactive panel.
      await self.image_message.edit(attachments=self.banner_files)
      await interaction.edit_original_response(view=self, attachments=self.render_files)
    else:
      await interaction.edit_original_response(view=self, attachments=self.banner_files + self.render_files)

  async def _show_detail(self, interaction, index):
    if not await self._check_owner(interaction):
      return
    self.logic.cursor = index
    self.logic.show_detail = True
    await self._update(interaction)

  async def _back_to_list(self, interaction):
    if not await self._check_owner(interaction):
      return
    self.logic.show_detail = False
    await self._update(interaction)

  async def _on_type(self, interaction):
    if not await self._check_owner(interaction):
      return
    self.logic.type_filter = interaction.data["values"][0]
    self.logic.page = self.logic.cursor = 0
    self.logic.show_detail = False
    self._clear_logic_cache()
    await self._update(interaction)

  async def _on_status(self, interaction):
    if not await self._check_owner(interaction):
      return
    value = interaction.data["values"][0]
    if value == "__SORT_AZ__":
      self.logic.sort_order = "az"
    elif value == "__SORT_ZA__":
      self.logic.sort_order = "za"
    else:
      self.logic.status_filter = value
    self.logic.page = self.logic.cursor = 0
    self.logic.show_detail = False
    self._clear_logic_cache()
    await self._update(interaction)

  async def _on_game(self, interaction):
    if not await self._check_owner(interaction):
      return
    self.logic.game_filter = interaction.data["values"][0]
    self.logic.page = self.logic.cursor = 0
    self.logic.show_detail = False
    self._clear_logic_cache()
    await self._update(interaction)

  async def _on_category(self, interaction):
    if not await self._check_owner(interaction):
      return
    self.logic.cat_key = interaction.data["values"][0]
    self.logic.game_filter = "All"
    self.logic.tier_filter = "All"
    self.logic.page = self.logic.cursor = 0
    self.logic.show_detail = False
    self._clear_logic_cache()
    await self._update(interaction)

  async def _on_tier(self, interaction):
    if not await self._check_owner(interaction):
      return
    value = interaction.data["values"][0]
    if value == "__SORT_AZ__":
      self.logic.sort_order = "az"
    elif value == "__SORT_ZA__":
      self.logic.sort_order = "za"
    else:
      self.logic.tier_filter = value
    self.logic.page = self.logic.cursor = 0
    self.logic.show_detail = False
    self._clear_logic_cache()
    await self._update(interaction)

  async def _on_phone_filter(self, interaction):
    if not await self._check_owner(interaction):
      return
    value = (interaction.data or {}).get("values", [""])[0]
    kind, _, selected = value.partition(":")
    if kind == "reset":
      self.logic.game_filter = "All"
      self.logic.search_query = ""
      self.logic.sort_order = "az"
      if self.kind == "unlock":
        self.logic.type_filter = "All"
        self.logic.status_filter = "Unlocked"
      else:
        self.logic.tier_filter = "All"
    elif kind == "type" and self.kind == "unlock":
      self.logic.type_filter = selected
    elif kind == "status" and self.kind == "unlock":
      self.logic.status_filter = selected
    elif kind == "category" and self.kind == "index":
      self.logic.cat_key = selected
      self.logic.game_filter = "All"
      self.logic.tier_filter = "All"
    elif kind == "game":
      self.logic.game_filter = selected
    elif kind == "tier" and self.kind == "index":
      self.logic.tier_filter = selected
    elif kind == "sort":
      self.logic.sort_order = selected
    else:
      return
    self.logic.page = self.logic.cursor = 0
    self.logic.show_detail = False
    self._clear_logic_cache()
    await self._update(interaction)

  async def _previous(self, interaction):
    if not await self._check_owner(interaction):
      return
    self.logic.page = max(0, self.logic.page - 1)
    self.logic.cursor = 0
    self.logic.show_detail = False
    await self._update(interaction)

  async def _next(self, interaction):
    if not await self._check_owner(interaction):
      return
    _, _, total = self._filtered()
    self.logic.page = min(total - 1, self.logic.page + 1)
    self.logic.cursor = 0
    self.logic.show_detail = False
    await self._update(interaction)

  async def _search(self, interaction):
    if not await self._check_owner(interaction):
      return
    await interaction.response.send_modal(_SectionedCatalogSearchModal(self))

  async def _clear(self, interaction):
    if not await self._check_owner(interaction):
      return
    self.logic.game_filter = "All"
    self.logic.search_query = ""
    self.logic.page = self.logic.cursor = 0
    self.logic.show_detail = False
    if self.kind == "unlock":
      self.logic.type_filter = "All"
      self.logic.status_filter = "Unlocked"
      self.logic.sort_order = "az"
    else:
      self.logic.tier_filter = "All"
      self.logic.sort_order = "az"
    self._clear_logic_cache()
    await self._update(interaction)

  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class SectionedUnlockView(_SectionedCatalogView):
  def __init__(self, logic):
    super().__init__(logic, "unlock")


class SectionedIndexView(_SectionedCatalogView):
  def __init__(self, logic):
    super().__init__(logic, "index")


class MuseumShopView(AstrixView):

  def __init__(self, cog, user_id: int, player: dict):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.phone_mode = is_phone_mode(player)
    self.selected_id = next(iter(SHOP_ITEMS.keys()), "afk_radar")
    self._rebuild_controls()

  def _rebuild_controls(self):
    self.clear_items()

    options = []
    for item_id, cfg in SHOP_ITEMS.items():
      owned = item_id in self.player.get("owned_items", [])
      cons_cnt = self.player.get("consumables", {}).get(item_id, 0)
      status = (
          f" (x{cons_cnt})"
          if cfg.get("consumable")
          else (" [Owned]" if owned else "")
      )
      label = f"{cfg['name']}{status}"[:100]
      currency_label = "Astral Shards" if str(cfg.get("currency", "coins")).lower() == "shards" else "Coins"
      desc = f"{cfg['cost']:,} {currency_label} • {cfg['category']}"[:100]
      options.append(
          discord.SelectOption(
              label=label,
              value=item_id,
              description=desc,
              emoji=cfg.get("emoji"),
              default=(item_id == self.selected_id),
          )
      )

    select = discord.ui.Select(
        placeholder="Choose a Pass, Buff, or Item...",
        options=options[:25],
        row=0,
    )
    select.callback = self._on_select
    self.add_item(select)

    cfg = SHOP_ITEMS.get(self.selected_id, {})
    owned = self.selected_id in self.player.get("owned_items", [])
    cons_cnt = self.player.get("consumables", {}).get(self.selected_id, 0)

    currency = str(cfg.get("currency", "coins")).lower()
    wallet_key = getattr(self.cog, "_shard_key", lambda: "astral_shards")() if currency == "shards" else "coins"
    currency_label = "Shards" if currency == "shards" else "Coins"
    buy_btn = discord.ui.Button(
        label=f"Buy ({cfg.get('cost', 0):,} {currency_label})",
        style=discord.ButtonStyle.success,
        emoji="🛍️",
        disabled=(
            (not cfg.get("consumable") and owned)
            or (self.player.get(wallet_key, 0) < cfg.get("cost", 0))
        ),
        row=1,
    )
    buy_btn.callback = self._on_buy
    self.add_item(buy_btn)

    if cfg.get("toggleable") and cfg.get("category") != "Automation" and owned:
      enabled = bool(
          self.player.get("item_toggles", {}).get(self.selected_id, self.cog._item_toggle_default(self.selected_id))
      )
      toggle_btn = discord.ui.Button(
          label=f"Toggle: {'ON' if enabled else 'OFF'}",
          style=(
              discord.ButtonStyle.primary
              if enabled
              else discord.ButtonStyle.secondary
          ),
          emoji="🔁",
          disabled=not owned,
          row=2 if self.phone_mode else 1,
      )
      toggle_btn.callback = self._on_toggle
      self.add_item(toggle_btn)

    if cfg.get("consumable") and cons_cnt > 0:
      use_btn = discord.ui.Button(
          label=f"Use Item ({cons_cnt})",
          style=discord.ButtonStyle.danger,
          emoji="🏮",
          disabled=cons_cnt <= 0,
          row=2 if self.phone_mode else 1,
      )
      use_btn.callback = self._on_use
      self.add_item(use_btn)

    # Keep owned Automation switches together; unowned passes stay discoverable
    # in the item selector with their price and description.
    automation_items = [
        (item_id, item_cfg)
        for item_id, item_cfg in SHOP_ITEMS.items()
        if item_cfg.get("category") == "Automation" and item_cfg.get("toggleable")
    ]
    short_labels = {
        "auto_curate": "Auto Curate",
        "auto_upgrade": "Auto Upgrade",
        "auto_equip_best": "Equip Best",
    }
    for item_id, item_cfg in automation_items[:5]:
      is_owned = item_id in self.player.get("owned_items", [])
      # The item selector already exposes unowned passes and their prices.
      # Do not duplicate them as dead, disabled LOCKED switches below it.
      if not is_owned:
        continue
      enabled = bool(self.player.get("item_toggles", {}).get(item_id, self.cog._item_toggle_default(item_id)))
      state = "ON" if enabled else "OFF"
      control = discord.ui.Button(
          label=f"{short_labels.get(item_id, item_cfg['name'])}: {state}"[:80],
          style=(
              discord.ButtonStyle.primary
              if is_owned and enabled
              else discord.ButtonStyle.secondary
          ),
          emoji=item_cfg.get("emoji"),
          disabled=not is_owned,
          row=3 if self.phone_mode else 2,
      )
      control.callback = lambda interaction, target=item_id: self._toggle_item(
          interaction, target
      )
      self.add_item(control)

    # Re-apply the saved locale whenever controls are rebuilt after interaction.
    localize_view(self, self.player.get("language"))

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await _localized_interaction_send(interaction, _view_locale(self), 
          "❌ Run `a shop` or `/shop` yourself to use this shop menu.",
          ephemeral=True,
      )
      return False
    return True

  def _refresh_player(self):
    loader = getattr(self.cog, "_load_player_snapshot", None)
    if callable(loader):
      self.player = loader(self.uid)
    else:
      data = self.cog._load_saves()
      self.player = self.cog._get_player(self.uid, data)
    # Keep the open Shop aligned with the latest explicit saved preference.
    self.phone_mode = is_phone_mode(self.player)

  def build_embed(self, *, refresh: bool = True) -> discord.Embed:
    if refresh:
      self._refresh_player()
    cfg = SHOP_ITEMS.get(self.selected_id, {})
    owned = self.selected_id in self.player.get("owned_items", [])
    cons_cnt = self.player.get("consumables", {}).get(self.selected_id, 0)
    toggled = bool(
        self.player.get("item_toggles", {}).get(self.selected_id, self.cog._item_toggle_default(self.selected_id))
    )

    if cfg.get("consumable"):
      own_status = f"Consumable Stock: **{cons_cnt}**"
    elif owned:
      own_status = (
          f"Owned (`{'ON' if toggled else 'OFF'}`)"
          if cfg.get("toggleable")
          else "Owned"
      )
    else:
      own_status = "Not Owned"

    shard_key = getattr(self.cog, "_shard_key", lambda: "astral_shards")()
    coins = int(self.player.get("coins", 0) or 0)
    shards = int(self.player.get(shard_key, 0) or 0)
    currency = str(cfg.get("currency", "coins")).lower()
    price_label = "Astral Shards" if currency == "shards" else "Coins"
    price = int(cfg.get("cost", 0) or 0)
    balance = shards if currency == "shards" else coins
    can_afford = balance >= price
    category = str(cfg.get("category", "Item")).replace("_", " ").title()

    embed = discord.Embed(
        title=("✦ ASTRIX  /  MOBILE EXCHANGE" if self.phone_mode else "✦ ASTRIX  /  ASTRAL EXCHANGE"),
        description=(
            "Choose an item, inspect its effect and use the action controls below."
            if self.phone_mode else
            "A curated marketplace for collection upgrades, expedition tools "
            "and permanent museum utilities.\n"
            "Select an item above to inspect its cost, ownership and effect."
        ),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    embed.add_field(
        name="YOUR WALLET",
        value=f"**{coins:,}**  Coins\n**{shards:,}**  Astral Shards",
        inline=not self.phone_mode,
    )
    embed.add_field(
        name="SELECTED ITEM",
        value=f"**{cfg.get('name', self.selected_id)}**\n{category}",
        inline=not self.phone_mode,
    )
    embed.add_field(
        name="PRICE  /  OWNERSHIP",
        value=(
            f"**{price:,} {price_label}**\n"
            f"{own_status}\n"
            f"{'You can afford this item.' if can_afford else f'You need {price - balance:,} more {price_label}.'}"
        ),
        inline=not self.phone_mode,
    )
    description = str(cfg.get("desc", "")).strip() or "No additional description is available."
    embed.add_field(
        name="ITEM INTEL",
        value=description[:1024],
        inline=False,
    )
    action_hints = []
    if cfg.get("consumable"):
      action_hints.append(f"Use the **Use Item** button when you have stock ({cons_cnt}).")
    if cfg.get("toggleable") and cfg.get("category") != "Automation":
      action_hints.append("Use Toggle to enable or disable this owned upgrade.")
    if cfg.get("category") == "Automation":
      action_hints.append("Use the dedicated ON/OFF buttons below to control every Automation pass.")
    if not cfg.get("consumable") and not owned:
      action_hints.append("Purchase once to permanently add this upgrade to your account.")
    embed.add_field(
        name="HOW TO USE",
        value="\n".join(action_hints) or "This item is managed automatically after purchase.",
        inline=False,
    )
    automation_lines = []
    for item_id, item_cfg in SHOP_ITEMS.items():
      if item_cfg.get("category") != "Automation" or not item_cfg.get("toggleable"):
        continue
      is_owned = item_id in self.player.get("owned_items", [])
      state = (
          "ON" if self.player.get("item_toggles", {}).get(item_id, self.cog._item_toggle_default(item_id)) else "OFF"
      ) if is_owned else "LOCKED"
      automation_lines.append(f"**{item_cfg['name']}** · {state}")
    if automation_lines:
      embed.add_field(
          name="AUTOMATION SWITCHBOARD",
          value="\n".join(automation_lines),
          inline=False,
      )
    embed.set_footer(text="ASTRIX  •  Select an item to preview  •  Purchases are saved to your curator profile")
    return localize_embed(embed, self.player.get("language"))

  @single_flight_view_callback
  async def _on_select(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    self.selected_id = interaction.data["values"][0]
    await asyncio.to_thread(self._refresh_player)
    self._rebuild_controls()
    embed = self.build_embed(refresh=False)
    await _localized_original_edit(interaction, _view_locale(self),
        embed=embed, view=self
    )

  @single_flight_view_callback
  async def _on_buy(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    msg = await self.cog.process_shop_buy(
        self.uid, self.selected_id, channel=interaction.channel
    )
    msg = ui_text(self.player.get("language"), msg)
    await asyncio.to_thread(self._refresh_player)
    self._rebuild_controls()
    embed = self.build_embed(refresh=False)
    await _localized_original_edit(interaction, _view_locale(self), 
        embed=embed, view=self
    )
    await _localized_followup_send(interaction, _view_locale(self), msg, ephemeral=True)

  async def _on_toggle(self, interaction: discord.Interaction):
    return await self._toggle_item(interaction, self.selected_id)

  @single_flight_view_callback
  async def _toggle_item(self, interaction: discord.Interaction, item_id: str):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    auto_logs = []
    async with _player_lock(self.cog, self.uid):
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.uid, data)
      if item_id not in player.get("owned_items", []):
        return await _localized_followup_send(interaction, _view_locale(self), 
            ui_text(player.get("language"), "❌ You don't own this item yet."),
            ephemeral=True,
        )
      cur = bool(player.get("item_toggles", {}).get(item_id, self.cog._item_toggle_default(item_id)))
      player.setdefault("item_toggles", {})[item_id] = not cur
      if not cur:
        if item_id == "auto_curate":
          self.cog._auto_curate_displays(player)
        elif item_id == "auto_upgrade":
          auto_logs.extend(self.cog._run_auto_upgrade(player))
        elif item_id == "auto_equip_best":
          pass  # The pass runs only when the player invokes a team command.
      await self.cog._save_data(data)
    self.selected_id = item_id
    self.player = player
    self._rebuild_controls()
    embed = self.build_embed(refresh=False)
    await _localized_original_edit(interaction, _view_locale(self), 
        embed=embed, view=self
    )
    state = "ON" if not cur else "OFF"
    message = ui_text(
        player.get("language"),
        f"🔁 **{SHOP_ITEMS[item_id]['name']}** is now **{state}**.",
    )
    if auto_logs:
      message += "\n" + "\n".join(auto_logs)
    await _localized_followup_send(interaction, _view_locale(self), message, ephemeral=True)

  @single_flight_view_callback
  async def _on_use(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await defer_interaction(interaction)
    if self.selected_id != "fissure_beacon":
      return await _localized_followup_send(interaction, _view_locale(self), 
          ui_text(self.player.get("language"), "❌ Cannot use this item directly."),
          ephemeral=True,
      )
    cnt = 0
    # Cooldown/active event are shared by ALL players: global lock first, then
    # the player lock (same order as the cog) so two players cannot both pass.
    async with _global_lock(self.cog):
      async with _player_lock(self.cog, self.uid):
        data = await asyncio.to_thread(self.cog._load_saves)
        player = self.cog._get_player(self.uid, data)
        cnt = player.get("consumables", {}).get("fissure_beacon", 0)
        if cnt <= 0:
          return await _localized_followup_send(interaction, _view_locale(self), 
              ui_text(player.get("language"), "❌ Out of **Fissure Beacon**."),
              ephemeral=True,
          )
        if hasattr(self.cog, "_get_active_event"):
          active_ev = self.cog._get_active_event(data)
          if active_ev:
            return await _localized_followup_send(interaction, _view_locale(self), 
                ui_text(
                    player.get("language"),
                    f"⏳ Global Event (**{active_ev['name']}**) is already active"
                    f" (`{active_ev['time_left']}` left).",
                ),
                ephemeral=True,
            )
        if hasattr(self.cog, "_get_fissure_cooldown_left"):
          cd_left = self.cog._get_fissure_cooldown_left(data)
          if cd_left:
            return await _localized_followup_send(interaction, _view_locale(self), 
                ui_text(
                    player.get("language"),
                    f"⏳ **Fissure Beacon** is on cooldown (**{cd_left}** left).",
                ),
                ephemeral=True,
            )
        player["consumables"]["fissure_beacon"] = cnt - 1
        data["_fissure_cooldown_until"] = (
            datetime.now() + timedelta(hours=6)
        ).isoformat()
        data["_fissure_cooldown_owner"] = str(self.uid)
        data.pop("_fissure_cooldown_notified", None)
        await self.cog._save_data(data)
    ev_msg = await self.cog.set_global_event(
        multiplier=2.0,
        hours=2.0,
        name=f"{interaction.user.display_name}'s Geode Fissure",
        language=_view_locale(self),
    )
    await asyncio.to_thread(self._refresh_player)
    self._rebuild_controls()
    embed = self.build_embed(refresh=False)
    await _localized_original_edit(interaction, _view_locale(self), 
        embed=embed, view=self
    )
    await _localized_followup_send(interaction, _view_locale(self), 
        ui_text(
            self.player.get("language"),
            f"🏮 Ignited **Fissure Beacon**! ({cnt - 1} left)\n{ev_msg}",
        ),
        ephemeral=True,
    )


  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class _IndexNameSearchModal(AstrixModal, title="Search Museum Index by Name"):
  query_input = discord.ui.Label(
      text="Name / Keyword",
      component=discord.ui.TextInput(
          placeholder="e.g. Black Swan, Excalibur, Geode...",
          required=True,
          max_length=80,
      ),
  )

  def __init__(self, index_view: "MuseumIndexView"):
    super().__init__(title=ui_text(index_view.language, "Search Museum Index by Name"))
    localize_modal(self, index_view.language)
    self.index_view = index_view
    if index_view.search_query:
      self.query_input.component.default = index_view.search_query

  async def on_submit(self, interaction: discord.Interaction):
    view = self.index_view
    if not await view._check_owner(interaction):
      return
    if not interaction_is_done(interaction):
      await defer_interaction(interaction)
    view.apply_search(self.query_input.component.value)
    emb, fls = await asyncio.to_thread(view.build_payload)
    message = getattr(view, "message", None) or getattr(interaction, "message", None)
    if message is None:
      return await _localized_followup_send(interaction, _view_locale(self), 
          "I couldn't reconnect this search to its original Index panel. Please run /index again.",
          ephemeral=True,
      )
    await _localized_message_edit(message, _view_locale(self), embeds=emb, attachments=fls, view=view)
    view.message = message


  async def on_timeout(self):
    """Leave the parent view usable when this search modal expires."""
    return

class MuseumIndexView(AstrixView):

  CATEGORY_TABS = [
      ("characters", "Characters", "🧙"),
      ("light_cones", "Armaments", "⚔️"),
      ("relics", "ASTRIX Curios", "🏺"),
      ("geodes", "Geodes", "💎"),
  ]

  TIER_FILTERS = [
      "All",
      "Mythic",
      "Legendary",
      "Epic",
      "Rare",
      "Common",
  ]

  def __init__(
      self, cog, user_id: int, *,
      language: str | None = None, phone_mode: bool | None = None,
  ):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.language = (
        normalize_language(language) if language is not None
        else _saved_locale(cog, self.uid)
    )
    self.phone_mode = (
        bool(phone_mode) if phone_mode is not None
        else _saved_phone_mode(cog, self.uid)
    )
    self.cat_key = "characters"
    self.game_filter = "All"
    self.tier_filter = "All"
    self.sort_order = "az"
    self.search_query = ""
    self.page = 0
    self.per_page = 2 if self.phone_mode else 8
    self.cursor = 0
    self.show_detail = False
    self._url_cache: dict[tuple, str | None] = {}
    self._category_cache: dict[str, list[dict]] = {}
    self._filtered_cache: dict[tuple, list[dict]] = {}
    self._grid_cache: dict[tuple, bytes] = {}
    self._rebuild_controls()

  def _resolve_image_url(self, item: dict) -> str | None:
    name = str(item.get("name") or "").strip()
    if not name:
      return None
    game = str(item.get("game") or "HSR").strip().upper()
    section = str(item.get("section") or (
        "Armaments" if self.cat_key == "light_cones" else
        "Curios" if self.cat_key == "relics" else "Characters"
    ))
    key = (name.casefold(), game, section.casefold(), self.cat_key)
    if key not in self._url_cache:
      resolved_item = {**item, "name": name, "game": game, "section": section}
      self._url_cache[key] = resolve_index_image_url(
          resolved_item, cat_key=self.cat_key, cog=self.cog
      )
    return self._url_cache[key]

  def _format_section_label(self, raw_section: str | None) -> str:
    sec_low = (raw_section or "").strip().lower()
    if self.cat_key == "relics" or sec_low in {"curios", "curio"}:
      return "ASTRIX Curios"
    if sec_low in {"relics", "relic", "artifacts", "artifact"}:
      return "Game Relics"
    return (raw_section or "Entry").strip()

  def _merge_auto_characters(
      self, base_items: list[dict], game_filter: str | None = None
  ) -> list[dict]:
    merged: list[dict] = []
    seen: set[tuple[str, str]] = set()

    for item in base_items:
      g = str(item.get("game") or "HSR").strip()
      n = str(item.get("name") or "").strip()
      norm_n = re.sub(r"[^a-z0-9]", "", n.lower())
      canonical_tier = get_canonical_character_rarity(n)
      tier = canonical_tier or assign_auto_tier(
          f"{g.lower()}_{norm_n}",
          existing_rarity=item.get("rarity"),
      )
      updated = {**item, "game": g, "rarity": tier}
      curated_description = get_character_description(
          n,
          item.get("canonical_name"),
          item.get("slug"),
          item.get("id"),
          item.get("character_description"),
      )
      if curated_description:
        # The curated character biography must replace legacy build advice,
        # generic archive text, or stale imported descriptions in the Index.
        updated["lore"] = curated_description
        updated["character_description"] = curated_description
      if not updated.get("subtitle"):
        updated["subtitle"] = f"{g} Character"
      merged.append(updated)
      if norm_n:
        seen.add((g.upper(), norm_n))

    for scanned in _scan_local_image_entries(game_filter=game_filter):
      g = str(scanned.get("game") or "HSR").strip()
      n = str(scanned.get("name") or "").strip()
      norm_n = re.sub(r"[^a-z0-9]", "", n.lower())
      if norm_n and (g.upper(), norm_n) not in seen:
        seen.add((g.upper(), norm_n))
        merged.append(scanned)

    return merged

  def _category_items(self) -> list[dict]:
    cached = self._category_cache.get(self.cat_key)
    if cached is not None:
      return cached
    result = self._build_category_items_uncached()
    self._category_cache[self.cat_key] = result
    return result

  def _build_category_items_uncached(self) -> list[dict]:
    if self.cat_key == "geodes":
      return [
          {
              "name": st["name"],
              "game": "EVENT" if st.get("event_only") else "CORE",
              "section": "Geodes",
              "rarity": (
                  "Mythic"
                  if st.get("min_tier") == "Legendary"
                  else ("Legendary" if st.get("min_tier") == "Epic" else "Rare")
              ),
              "subtitle": (
                  f"Cost: {st.get('cost', 0):,} Coins • Min:"
                  f" {st.get('min_tier', 'Common')}"
              ),
              "lore": st.get("desc", ""),
          }
          for st in GEODE_STONES.values()
      ]

    entries = getattr(self.cog, "index_entries", None)
    if entries:
      if self.cat_key == "characters":
        sec_filter = {"characters", "character", ""}
        matched = [
            e
            for e in entries
            if e.get("section", "Characters").strip().lower() in sec_filter
        ]
        return self._merge_auto_characters(matched)
      elif self.cat_key == "light_cones":
        sec_filter = {"light cones", "light cone", "weapons", "weapon"} | set(
            ARMAMENT_SECTIONS
        )
      else:
        sec_filter = set(RELIC_CURIO_SECTIONS)

      if self.cat_key == "relics":
        # The Index relic/Curio tab is now the dedicated ASTRIX Curio archive.
        # Do not re-import legacy game Curios from old snapshots or artifact_pool.
        # Those old rows caused stale names and duplicates beside the 30 curated
        # ASTRIX entries. Gameplay/drop data remains untouched.
        matched = [
            {
                "id": archive_item["id"],
                "name": archive_item["name"],
                "game": "ASTRIX",
                "section": archive_item["category"],
                "rarity": "Unrated",
                "subtitle": "Original ASTRIX Curio",
                "lore": (
                    f"Original ASTRIX Curio from the "
                    f"{archive_item['category']} archive."
                ),
            }
            for archive_item in ASTRIX_CURIO_ARCHIVE
        ]
      else:
        matched = [
            e
            for e in entries
            if e.get("section", "Characters").strip().lower() in sec_filter
        ]
      if self.cat_key == "light_cones":
        # Use the dedicated, game-keyed weapon catalog instead of stale
        # imported summaries or generic archive text in Index entries.
        source_items = matched
        enriched = []
        for entry in source_items:
          item = dict(entry)
          description = get_weapon_desc(
              str(item.get("name") or ""),
              item.get("owners") if isinstance(item.get("owners"), list) else [],
              str(item.get("game") or "HSR"),
          )
          if description and not description.startswith(
              "A verified in-game description is not available"
          ):
            item["lore"] = description
            item["weapon_description"] = description
          enriched.append(item)
        return enriched
      return matched

    pool = getattr(self.cog, "artifact_pool", {}) or {}
    base = [
        {
            "name": name,
            "game": info.get("game", "HSR"),
            "section": info.get("section", "Relics & Curios"),
            "rarity": info.get("rarity", "Common"),
            "subtitle": info.get("section", "Relics & Curios"),
            "lore": f"Restorable {info.get('game', 'HSR')} entry.",
            "local_image": info.get("local_image"),
            "image_url": info.get("image_url"),
        }
        for name, info in pool.items()
    ]
    if self.cat_key == "characters":
      return self._merge_auto_characters(base)
    if self.cat_key == "relics":
      # Same canonical archive as the imported-index path above. Never expose
      # retired third-party Curio rows from artifact_pool in the ASTRIX Index.
      return [
          {
              "id": archive_item["id"],
              "name": archive_item["name"],
              "game": "ASTRIX",
              "section": archive_item["category"],
              "rarity": "Unrated",
              "subtitle": "Original ASTRIX Curio",
              "lore": (
                  f"Original ASTRIX collectible artifact from the "
                  f"{archive_item['category']} archive."
              ),
          }
          for archive_item in ASTRIX_CURIO_ARCHIVE
      ]
    return base

  def _available_games(self, base_items: list[dict]) -> list[str]:
    seen = set()
    games = []
    if self.cat_key == "characters":
      for g in SUPPORTED_GAMES:
        seen.add(g.upper())
        games.append(g)
    for it in base_items:
      g = str(it.get("game") or "").strip()
      if g and g.upper() not in seen:
        seen.add(g.upper())
        games.append(g)
    return games[:20]

  def get_filtered(self) -> list[dict]:
    key = (self.cat_key, self.game_filter, self.tier_filter, self.search_query, self.sort_order)
    cached = self._filtered_cache.get(key)
    if cached is not None:
      return cached
    result = self._compute_filtered()
    if len(self._filtered_cache) >= 32:
      self._filtered_cache.clear()
    self._filtered_cache[key] = result
    return result

  def apply_search(self, query: str):
    """Search all Index categories and open the first category with matches."""
    self.search_query = str(query or "").strip()
    self.page = 0
    self.cursor = 0
    self.show_detail = bool(self.search_query)
    if not self.search_query:
      self._rebuild_controls()
      return
    original_category = self.cat_key
    for tab_key, _, _ in self.CATEGORY_TABS:
      self.cat_key = tab_key
      if self.get_filtered():
        self._rebuild_controls()
        return
    self.cat_key = original_category
    self.show_detail = False
    self._rebuild_controls()

  def _compute_filtered(self) -> list[dict]:
    base_items = self._category_items()

    if self.game_filter != "All":
      base_items = [
          e
          for e in base_items
          if str(e.get("game") or "").upper() == self.game_filter.upper()
      ]

    if self.tier_filter != "All":
      base_items = [
          e
          for e in base_items
          if str(e.get("rarity", "Common")).lower()
          == self.tier_filter.lower()
      ]

    if self.search_query.strip():
      return rank_catalog_entries(self.search_query, base_items)
    return sorted(base_items, key=lambda e: str(e.get("name") or "").casefold(),
                   reverse=self.sort_order == "za")

  def _rebuild_controls(self):
    self.clear_items()
    # Keep persisted filter state valid before constructing Discord defaults.
    if self.tier_filter not in self.TIER_FILTERS:
      self.tier_filter = "All"
    if self.sort_order not in {"az", "za"}:
      self.sort_order = "az"
    cat_base = self._category_items()
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    async def _switch_category(interaction: discord.Interaction, tk: str):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      self.cat_key = tk
      self.game_filter = "All"
      self.tier_filter = "All"
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    if self.phone_mode:
      # A single full-width category selector is easier to tap than five
      # compressed category buttons on a phone screen.
      category_options = [
          discord.SelectOption(
              label=label,
              value=tab_key,
              emoji=emoji,
              default=(self.cat_key == tab_key),
          )
          for tab_key, label, emoji in self.CATEGORY_TABS
      ]
      category_select = discord.ui.Select(
          placeholder=ui_text(self.language, "Choose Index category..."),
          min_values=1,
          max_values=1,
          options=category_options,
          row=0,
      )

      async def _on_category_select(interaction: discord.Interaction):
        values = (interaction.data or {}).get("values") or []
        if values and values[0] in {key for key, _, _ in self.CATEGORY_TABS}:
          await _switch_category(interaction, values[0])
          return
        await _localized_interaction_send(
            interaction, _view_locale(self), "Choose a valid Index category.",
            ephemeral=True,
        )

      category_select.callback = single_flight_callback(self, _on_category_select)
      self.add_item(category_select)
    else:
      for tab_key, label, emoji in self.CATEGORY_TABS:
        btn = discord.ui.Button(
            label=label,
            emoji=emoji,
            style=(
                discord.ButtonStyle.primary
                if self.cat_key == tab_key
                else discord.ButtonStyle.secondary
            ),
            row=0,
        )
        btn.callback = single_flight_callback(self, lambda interaction, tk=tab_key: _switch_category(interaction, tk))
        self.add_item(btn)

    games = self._available_games(cat_base)
    game_options = [
        discord.SelectOption(
            label="Game: All",
            value="All",
            emoji="🌐",
            description="Show all games",
            default=(self.game_filter == "All"),
        )
    ]
    for g in games[:24]:
      game_options.append(
          discord.SelectOption(
              label=f"Game: {g}"[:100],
              value=g[:100],
              emoji="🎮",
              description=f"Filter {g} entries"[:100],
              default=(self.game_filter.upper() == g.upper()),
          )
      )
    game_select = discord.ui.Select(
        placeholder="Filter by Game...",
        options=game_options,
        row=1,
    )

    async def _on_game_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      self.game_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    game_select.callback = single_flight_callback(self, _on_game_select)
    self.add_item(game_select)

    tier_options = []
    # Select exactly one default by index, never by a loose state comparison.
    active_tier_index = self.TIER_FILTERS.index(self.tier_filter)
    for tier_index, t_name in enumerate(self.TIER_FILTERS):
      em = "🌈" if t_name == "All" else TIER_CONFIG[t_name]["emoji"]
      tier_options.append(
          discord.SelectOption(
              label=f"Tier: {t_name}",
              value=t_name,
              emoji=em,
              description=(
                  "Show all rarities"
                  if t_name == "All"
                  else f"Filter {t_name} entries"
              ),
              default=(tier_index == active_tier_index),
          )
      )
    # Discord single-select menus may have at most one default option.
    # The active rarity is the sole default; show the sort state in the
    # placeholder instead of marking a second default option.
    tier_options.extend([
        discord.SelectOption(label="Sort: A–Z", value="__SORT_AZ__", emoji="🔤"),
        discord.SelectOption(label="Sort: Z–A", value="__SORT_ZA__", emoji="🔠"),
    ])
    if self.phone_mode:
      tier_options.append(discord.SelectOption(
          label="Reset filters", value="__RESET__", emoji="🔄",
          description="Clear game, rarity, sort and search filters",
      ))
    sort_label = "A–Z" if self.sort_order == "az" else "Z–A"
    tier_select = discord.ui.Select(
        placeholder=f"Rarity / Sort: {sort_label}",
        min_values=1,
        max_values=1,
        options=tier_options,
        row=2,
    )

    async def _on_tier_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      selected_filter = interaction.data["values"][0]
      if selected_filter == "__SORT_AZ__":
        self.sort_order = "az"
      elif selected_filter == "__SORT_ZA__":
        self.sort_order = "za"
      elif selected_filter == "__RESET__":
        self.game_filter = "All"
        self.tier_filter = "All"
        self.sort_order = "az"
        self.search_query = ""
      else:
        self.tier_filter = selected_filter
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    tier_select.callback = single_flight_callback(self, _on_tier_select)
    self.add_item(tier_select)

    if chunk:
      entry_options = []
      for idx, entry in enumerate(chunk):
        r = entry.get("rarity", "Common")
        em = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]
        sub = (entry.get("subtitle") or entry.get("game") or "")[:65]
        entry_options.append(
            discord.SelectOption(
                label=entry.get("name", f"Item {idx + 1}")[:100],
                value=str(idx),
                emoji=em,
                description=f"[{r}] {sub}"[:100],
                default=(idx == self.cursor),
            )
        )
      entry_select = discord.ui.Select(
          placeholder=(
              "Select an entry to view details; select it again to hide"
              if self.phone_mode else "Select an entry on this page to inspect..."
          ),
          min_values=1,
          max_values=1,
          options=entry_options,
          row=3,
      )

      async def _on_entry_select(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        await defer_interaction(interaction)
        selected_cursor = int(interaction.data["values"][0])
        if self.phone_mode and selected_cursor == self.cursor and self.show_detail:
          self.show_detail = False
        else:
          self.cursor = selected_cursor
          self.show_detail = True
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

      entry_select.callback = single_flight_callback(self, _on_entry_select)
      self.add_item(entry_select)

    prev_btn = discord.ui.Button(
        label=None,
        emoji="◀️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page <= 0),
        row=4,
    )
    prev_btn._astrix_icon_only = True
    next_btn = discord.ui.Button(
        label=None,
        emoji="▶️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page >= total_pages - 1),
        row=4,
    )
    next_btn._astrix_icon_only = True
    search_btn = discord.ui.Button(
        label="Name",
        emoji="🔎",
        style=discord.ButtonStyle.primary,
        row=4,
    )
    detail_btn = discord.ui.Button(
        label="Hide Detail" if self.show_detail else "View Detail",
        emoji="🖼️",
        style=discord.ButtonStyle.success,
        disabled=(len(chunk) == 0),
        row=4,
    )
    reset_btn = discord.ui.Button(
        label="Clear Filters",
        emoji="🔄",
        style=discord.ButtonStyle.secondary,
        row=4,
    )

    async def _on_prev(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      self.page = max(0, self.page - 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    async def _on_next(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      self.page = min(total_pages - 1, self.page + 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    async def _on_search(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.send_modal(_IndexNameSearchModal(self))

    async def _on_detail(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      self.show_detail = not self.show_detail
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    async def _on_reset(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      self.game_filter = "All"
      self.tier_filter = "All"
      self.search_query = ""
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    prev_btn.callback = single_flight_callback(self, _on_prev)
    next_btn.callback = single_flight_callback(self, _on_next)
    search_btn.callback = single_flight_callback(self, _on_search)
    detail_btn.callback = single_flight_callback(self, _on_detail)
    reset_btn.callback = single_flight_callback(self, _on_reset)

    action_buttons = (prev_btn, next_btn, search_btn)
    if not self.phone_mode:
      action_buttons += (detail_btn, reset_btn)
    for b in action_buttons:
      self.add_item(b)

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await _localized_interaction_send(interaction, _view_locale(self), 
          "❌ Run `a index` or `/index` yourself to browse.", ephemeral=True
      )
      return False
    return True

  def _resolve_index_art(self, item: dict) -> str | None:
    info = {**item, "section": item.get("section") or (
        "Armaments" if self.cat_key == "light_cones" else
        "Curios" if self.cat_key == "relics" else
        "Geodes" if self.cat_key == "geodes" else "Characters"
    )}
    section = normalize_section(str(info.get("section") or "Characters"))
    # Curios without verified item art use the dedicated Curio archive image.
    # Geodes always use their matching stone illustration, never character art.
    if section == "Geodes":
      path = find_local_artwork(str(item.get("name") or ""), info)
    elif section == "Curios":
      path = find_local_artwork(str(item.get("name") or ""), info)
      if not path or not os.path.isfile(path):
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "images", "curios", CURIO_ARCHIVE_FILE)
    else:
      path = find_local_artwork(str(item.get("name") or ""), info)
    return path if path and os.path.isfile(path) else None

  def _build_index_grid(self, chunk: list[dict]) -> discord.File | None:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    tab_label = next((label for key, label, _ in self.CATEGORY_TABS if key == self.cat_key), self.cat_key.title())
    metrics = [f"CATALOG  {len(self._category_items())}", f"RESULTS  {len(items)}",
               f"GAME  {self.game_filter}", f"RARITY  {self.tier_filter}"]
    self.language = _saved_locale(self.cog, self.uid)
    cache_key = (self.language, self.phone_mode, self.cat_key, self.game_filter, self.tier_filter, self.search_query,
                 self.page, tuple(str(item.get("name") or "") for item in chunk))
    cached = self._grid_cache.get(cache_key)
    if cached is not None:
      return discord.File(io.BytesIO(cached), filename="astrix_index_codex.jpg")
    image = _stitch_renderers.render_index_grid(
        chunk, tab_label.upper(), metrics, self.page, total_pages,
        self._resolve_index_art, phone_mode=self.phone_mode, _locale=self.language)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=96, optimize=True, subsampling=0)
    payload = buffer.getvalue()
    if len(self._grid_cache) >= 12: self._grid_cache.clear()
    self._grid_cache[cache_key] = payload
    return discord.File(io.BytesIO(payload), filename="astrix_index_codex.jpg")

  def _build_detail_banner(self, detail_item: dict) -> discord.File:
    self.language = _saved_locale(self.cog, self.uid)
    image = _stitch_renderers.render_index_detail_banner(
        detail_item, detail_resolver=self._resolve_index_art, phone_mode=self.phone_mode, _locale=self.language)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=92, optimize=True, subsampling=0)
    return discord.File(io.BytesIO(buffer.getvalue()), filename="astrix_index_detail.jpg")

  def build_payload(self) -> tuple[list[discord.Embed], list[discord.File]]:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))
    tab_label = next((lbl for key, lbl, _ in self.CATEGORY_TABS if key == self.cat_key),
                     self.cat_key.replace("_", " ").title())
    meta_parts = []
    if self.game_filter != "All": meta_parts.append(f"Game: **{self.game_filter}**")
    if self.tier_filter != "All": meta_parts.append(f"Tier: **{self.tier_filter}**")
    if self.search_query: meta_parts.append(f"Search: **`{self.search_query}`**")
    extra_meta = f" • {' • '.join(meta_parts)}" if meta_parts else ""
    embed = discord.Embed(
        title=f"📚 ASTRIX Museum Index — {tab_label}{extra_meta}",
        description=f"{len(items):,} matching entries • Page {self.page + 1}/{total_pages}",
        color=discord.Color.from_rgb(*_ui.PRIMARY))
    selected = chunk[self.cursor] if self.show_detail and chunk else None
    if selected:
      embed.description = (f"{len(items):,} entries • Page {self.page + 1}/{total_pages}"
                           f"\n**Selected:** {selected.get('name', 'Unknown')} — detail artwork is shown in the separate panel below.")
    grid_file = self._build_index_grid(chunk)
    files = [grid_file] if grid_file else []
    embed.set_image(url="attachment://astrix_index_codex.jpg") if grid_file else None
    embeds = [embed]
    if selected:
      detail_file = self._build_detail_banner(selected)
      detail_embed = discord.Embed(
          title=f"🖼️ Character Detail — {selected.get('name', 'Unknown')}",
          color=discord.Color.from_rgb(*_ui.PRIMARY))
      detail_embed.set_image(url="attachment://astrix_index_detail.jpg")
      embeds.append(detail_embed)
      files.append(detail_file)
    embed.set_footer(text=f"◀   PAGE {self.page + 1}/{total_pages}   ▶")
    return embeds, files
  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class AchievementsView(AstrixView):

  PER_PAGE = 5

  def __init__(
      self,
      user_id: int,
      unlocked_ids: list[str],
      equipped_title: str | None,
      phone_mode: bool = False,
  ):
    super().__init__(timeout=43200)
    self.uid = str(user_id)
    self.unlocked = set(unlocked_ids or [])
    self.equipped_title = equipped_title
    self.phone_mode = bool(phone_mode)
    self.PER_PAGE = 3 if self.phone_mode else type(self).PER_PAGE
    self.page = 0
    self.total_pages = max(1, (len(ACHIEVEMENTS) + self.PER_PAGE - 1) // self.PER_PAGE)
    # Keep pagination compact on PC, but stack controls vertically on
    # Phone Mode so the touch targets do not sit side-by-side.
    row_plan = plan_action_rows(
        ("previous", "next"), phone_mode=self.phone_mode, max_rows=4
    )[0]
    action_rows = {
        action: row_index + 1
        for row_index, row in enumerate(row_plan)
        for action in row
    }
    self.prev_button = discord.ui.Button(
        label=None, emoji="◀", style=discord.ButtonStyle.secondary,
        row=action_rows["previous"], disabled=True,
    )
    self.prev_button._astrix_icon_only = True
    self.next_button = discord.ui.Button(
        label=None, emoji="▶", style=discord.ButtonStyle.primary,
        row=action_rows["next"], disabled=self.total_pages <= 1,
    )
    self.next_button._astrix_icon_only = True
    self.prev_button.callback = single_flight_callback(self, self._on_prev)
    self.next_button.callback = single_flight_callback(self, self._on_next)
    self.add_item(self.prev_button)
    self.add_item(self.next_button)

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await _localized_interaction_send(interaction, _view_locale(self), 
          "Only the curator who opened this achievement page can navigate it.",
          ephemeral=True,
      )
      return False
    return True

  def _sync_pagination(self):
    self.total_pages = max(1, (len(ACHIEVEMENTS) + self.PER_PAGE - 1) // self.PER_PAGE)
    self.page = max(0, min(self.page, self.total_pages - 1))
    self.prev_button.disabled = self.page <= 0
    self.next_button.disabled = self.page >= self.total_pages - 1

  async def _on_prev(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.page = max(0, self.page - 1)
    self._sync_pagination()
    await _localized_response_edit(interaction, _view_locale(self), embed=self.build_embed(), view=self)

  async def _on_next(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.page = min(self.total_pages - 1, self.page + 1)
    self._sync_pagination()
    await _localized_response_edit(interaction, _view_locale(self), embed=self.build_embed(), view=self)

  def build_embed(self) -> discord.Embed:
    self._sync_pagination()
    start = self.page * self.PER_PAGE
    chunk = ACHIEVEMENTS[start:start + self.PER_PAGE]
    progress = len(self.unlocked)
    percent = progress / max(1, len(ACHIEVEMENTS)) * 100
    embed = discord.Embed(
        title="✦ ASTRIX  /  ACHIEVEMENT ARCHIVE",
        description=(
            f"**{progress} / {len(ACHIEVEMENTS)}** milestones completed  ·  "
            f"**{percent:.1f}%**\n"
            f"Equipped title: **{self.equipped_title or 'Unassigned'}**\n"
            "Earn milestones to unlock titles and permanent bonuses."
        ),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    for ach in chunk:
      done = ach["id"] in self.unlocked
      status = "UNLOCKED" if done else "LOCKED"
      icon = "✦" if done else "◇"
      embed.add_field(
          name=f"{icon}  {ach['name']}  ·  {status}",
          value=(
              f"Title: **{ach['title']}**  ·  Bonus: *{ach['buff_text']}*\n"
              f"{ach['desc']}"
          ),
          inline=False,
      )
    embed.set_footer(
        text=f"ASTRIX ARCHIVE  •  PAGE {self.page + 1}/{self.total_pages}  •  Equip with a title <name>"
    )
    return embed


  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class _TeamArmamentSearchModal(AstrixModal, title="Search Armaments"):
  query_input = discord.ui.Label(
      text="Armament name",
      component=discord.ui.TextInput(
          placeholder="Enter the weapon / Light Cone / W-Engine name...",
          required=False,
          max_length=80,
      ),
  )

  def __init__(self, team_view: "TeamView"):
    language = normalize_language(getattr(team_view, "language", "en"))
    super().__init__(title=ui_text(language, "Search Armaments"))
    localize_modal(self, language)
    self.team_view = team_view
    if team_view.armament_search_query:
      self.query_input.component.default = team_view.armament_search_query

  async def on_submit(self, interaction: discord.Interaction):
    view = self.team_view
    if not await view._check_owner(interaction):
      return
    if not interaction_is_done(interaction):
      await defer_interaction(interaction)
    view.armament_search_query = str(self.query_input.component.value or "").strip()
    view.armament_page = 0
    view._rebuild_controls()
    message = getattr(view, "message", None) or getattr(interaction, "message", None)
    if message is None:
      return await _localized_followup_send(interaction, _view_locale(self), 
          "I couldn't reconnect this search to the original Team panel. Run a team command again.",
          ephemeral=True,
      )
    embed, files = await view.build_payload_async(player=view.player)
    await _localized_message_edit(message, _view_locale(self), embed=embed, attachments=files, view=view)
    view.message = message


class _TeamCharacterSearchModal(AstrixModal, title="Search Characters"):
  query_input = discord.ui.Label(
      text="Character name",
      component=discord.ui.TextInput(
          placeholder="Enter a character name...",
          required=False, max_length=80,
      ),
  )

  def __init__(self, team_view: "TeamView"):
    language = normalize_language(getattr(team_view, "language", "en"))
    super().__init__(title=ui_text(language, "Search Characters"))
    localize_modal(self, language)
    self.team_view = team_view
    if team_view.character_search_query:
      self.query_input.component.default = team_view.character_search_query

  async def on_submit(self, interaction: discord.Interaction):
    view = self.team_view
    if not await view._check_owner(interaction):
      return
    if not interaction_is_done(interaction):
      await defer_interaction(interaction)
    view.character_search_query = str(self.query_input.component.value or "").strip()
    view.character_page = 0
    view._rebuild_controls()
    message = getattr(view, "message", None) or getattr(interaction, "message", None)
    if message is None:
      return await _localized_followup_send(interaction, _view_locale(self), 
          "I couldn't reconnect this search to the original Team panel. Run a team command again.",
          ephemeral=True,
      )
    embed, files = await view.build_payload_async(player=view.player)
    await _localized_message_edit(message, _view_locale(self), embed=embed, attachments=files, view=view)
    view.message = message


  async def on_timeout(self):
    """Leave the parent view usable when this search modal expires."""
    return

class TeamView(AstrixView):

  def __init__(
      self,
      cog,
      user_id: int,
      player: dict,
      display_name: str = "Curator",
  ):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.display_name = display_name
    self.selected_slot = 0
    self.character_search_query = ""
    self.armament_search_query = ""
    self.character_page = 0
    self.armament_page = 0
    self.message = None
    self.phone_mode = is_phone_mode(player)
    self.select_page_size = 10 if self.phone_mode else 23
    self._art_cache: dict[str, str | None] = {}
    self._banner_cache: dict[tuple, bytes] = {}
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await _localized_interaction_send(interaction, _view_locale(self), 
          "❌ Run `a team` or `/team` yourself to manage your own team.",
          ephemeral=True,
      )
      return False
    return True

  async def _safe_defer(self, interaction: discord.Interaction):
    if not interaction_is_done(interaction):
      await defer_interaction(interaction)

  async def _apply_message_update(
      self,
      interaction: discord.Interaction,
      emb: discord.Embed,
      fls: list[discord.File],
  ):
    self._rebuild_controls()
    message = getattr(interaction, "message", None) or self.message
    if message is not None:
      await _localized_message_edit(message, _view_locale(self), embed=emb, attachments=fls, view=self)
      self.message = message

  async def build_payload_async(
      self, player: dict | None = None
  ) -> tuple[discord.Embed, list[discord.File]]:
    return await asyncio.to_thread(self.build_payload, player)

  def _refresh_player(self) -> dict:
    loader = getattr(self.cog, "_load_player_snapshot", None)
    if callable(loader):
      self.player = loader(self.uid)
    elif hasattr(self.cog, "_load_saves") and hasattr(self.cog, "_get_player"):
      data = self.cog._load_saves()
      self.player = self.cog._get_player(self.uid, data)
    return self.player

  @staticmethod
  def _norm_char_key(name: str) -> str:
    return re.sub(
        r"[^a-z0-9]", "", format_character_display_name(name).lower()
    )

  def _find_duplicate_slot(
      self, team: list[str], candidate: str, exclude_slot: int
  ) -> int | None:
    cand_key = self._norm_char_key(candidate)
    if not cand_key:
      return None
    for idx, member in enumerate(team):
      if idx == exclude_slot:
        continue
      if isinstance(member, str) and member.strip():
        if self._norm_char_key(member) == cand_key:
          return idx
    return None

  def _resolve_character_image(self, name: str, info: dict) -> str | None:
    game = (info or {}).get("game", "HSR")
    local_img = (info or {}).get("local_image")
    cache_key = f"{name}::{game}::{local_img or ''}"
    if cache_key in self._art_cache:
      return self._art_cache[cache_key]

    if local_img and os.path.isfile(local_img):
      self._art_cache[cache_key] = local_img
      return local_img

    for fn in (find_local_character_art, find_character_art):
      try:
        p = fn(name, info)
      except Exception:
        p = None
      if p and os.path.isfile(p):
        self._art_cache[cache_key] = p
        return p

    found = _find_image_file_by_stems(name, game)
    if found and os.path.isfile(found):
      self._art_cache[cache_key] = found
      return found

    url = resolve_character_art_url(name, info, self.cog)
    self._art_cache[cache_key] = url
    return url

  def _render_cached_banner(self, banner_entries: list[dict], team_buffs: dict | None = None) -> bytes:
    self.language = _saved_locale(self.cog, self.uid)
    sig = (self.language, _team_banner_cache_signature(banner_entries, team_buffs))
    cached = self._banner_cache.get(sig)
    if cached is not None:
      return cached

    raw = _render_clean_team_banner(banner_entries, team_buffs, language=self.language,
                                    phone_mode=self.phone_mode)
    if len(self._banner_cache) >= 24:
      self._banner_cache.clear()
    self._banner_cache[sig] = raw
    return raw

  def _get_character_choices(self) -> list[str]:
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    completed = [
        x for x in (self.player.get("completed") or []) if isinstance(x, str)
    ]
    out: list[str] = []

    for name in completed:
      sec = str((pool.get(name) or {}).get("section") or "").lower()
      disp = format_character_display_name(name)
      if sec == "characters" and disp and disp not in out:
        out.append(disp)

    for m in self.player.get("team") or []:
      if isinstance(m, str) and m.strip():
        disp = format_character_display_name(m.strip())
        if disp and disp not in out:
          out.append(disp)

    if not out:
      for name, info in pool.items():
        if str((info or {}).get("section") or "").strip().lower() in {"characters", "character"}:
          disp = format_character_display_name(name)
          if disp and disp not in out:
            out.append(disp)

    query = self.character_search_query.strip().casefold()
    if query:
      out = [name for name in out if query in name.casefold()]
    # Never offer locked fallback characters: dropdown options must be owned.
    return sorted(out, key=str.casefold)

  def _get_unlocked_by_sections(
      self, sections: set[str], query: str = "", limit: int | None = 24
  ) -> list[str]:
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    completed = [
        x for x in (self.player.get("completed") or []) if isinstance(x, str)
    ]
    out = []
    for name in completed:
      sec = str((pool.get(name) or {}).get("section") or "").lower()
      if sec in sections and name not in out:
        out.append(name)
    normalized_query = self._norm_char_key(query) if query else ""
    if normalized_query:
      def search_rank(name: str):
        normalized_name = self._norm_char_key(name)
        if normalized_name == normalized_query:
          return (0, name.casefold())
        if normalized_name.startswith(normalized_query):
          return (1, name.casefold())
        return (2, name.casefold())
      out = [
          name for name in out
          if normalized_query in self._norm_char_key(name)
          or query.casefold() in name.casefold()
      ]
      out.sort(key=search_rank)
    out.sort(key=str.casefold)
    if limit is not None:
      return out[:limit]
    return out

  def _get_team_slots(self, player: dict | None = None) -> list[str]:
    source = player if isinstance(player, dict) else self.player
    return _normalize_team_slots(source.get("team"))

  def _get_slot_member(self, team: list[str], idx: int) -> str | None:
    if 0 <= idx < len(team):
      val = team[idx]
      if isinstance(val, str) and val.strip():
        return format_character_display_name(val.strip())
    return None

  def _get_equipped_for_member(
      self, player: dict, member_name: str
  ) -> str | None:
    eq = player.get("equipped_armaments") or {}
    if member_name in eq and eq[member_name]:
      return str(eq[member_name])
    norm_m = self._norm_char_key(member_name)
    for k, v in eq.items():
      if v and self._norm_char_key(str(k)) == norm_m:
        return str(v)
    return None

  def _rebuild_controls(self):
    self.clear_items()
    team = self._get_team_slots()
    self.selected_slot = max(0, min(3, int(self.selected_slot)))
    active_member = self._get_slot_member(team, self.selected_slot)

    slot_opts = []
    for i in range(4):
      m = self._get_slot_member(team, i)
      slot_opts.append(
          discord.SelectOption(
              label=f"Slot {i + 1}: {m or 'Empty'}"[:100],
              value=str(i),
              description="Select slot to edit character & armament",
              default=(i == self.selected_slot),
          )
      )
    slot_select = discord.ui.Select(
        placeholder="1) Choose Team Slot (1-4)...",
        options=slot_opts,
        row=0,
    )

    async def _on_slot_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      self.selected_slot = int(interaction.data["values"][0])
      emb, fls = await self.build_payload_async(player=self.player)
      await self._apply_message_update(interaction, emb, fls)

    slot_select.callback = single_flight_callback(self, _on_slot_select)
    self.add_item(slot_select)

    char_choices = self._get_character_choices()
    char_pages = max(1, (len(char_choices) + self.select_page_size - 1) // self.select_page_size)
    self.character_page = max(0, min(self.character_page, char_pages - 1))
    visible_chars = char_choices[self.character_page * self.select_page_size:(self.character_page + 1) * self.select_page_size]
    char_opts = [
        discord.SelectOption(
            label="[Empty Slot]",
            value="__EMPTY__",
            description="Clear this team slot",
            default=(active_member is None),
        )
    ]
    for cname in visible_chars:
      char_opts.append(
          discord.SelectOption(
              label=cname[:100],
              value=cname[:100],
              description="Equip character to selected slot",
              default=(
                  bool(active_member)
                  and active_member.lower() == cname.lower()
              ),
          )
      )
    char_select = discord.ui.Select(
        placeholder=(
            f"2) Character · {self.character_page + 1}/{char_pages} · Slot {self.selected_slot + 1}"
        ),
        options=char_opts,
        row=1,
    )

    async def _on_char_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      chosen = interaction.data["values"][0]
      error = None
      # load -> validate -> mutate -> save under the player lock, after the defer.
      async with _player_lock(self.cog, self.uid):
        data = await asyncio.to_thread(self.cog._load_saves)
        player = self.cog._get_player(self.uid, data)
        cur_team = self._get_team_slots(player)

        if chosen != "__EMPTY__":
          chosen_disp = format_character_display_name(chosen)
          if hasattr(self.cog, "_is_completed_item") and not self.cog._is_completed_item(player, chosen_disp):
            entry_info = (getattr(self.cog, "artifact_pool", {}) or {}).get(chosen_disp, {})
            required = required_fragments_for_entry(chosen_disp, entry_info)
            current = int((player.get("fragments") or {}).get(chosen_disp, 0) or 0)
            error = f"❌ You haven't restored **{chosen_disp}** yet ({current}/{required} fragments)."
          else:
            dup_slot = self._find_duplicate_slot(
                cur_team, chosen_disp, self.selected_slot
            )
            if dup_slot is not None:
              error = (
                  f"❌ **{chosen_disp}** is already in **Slot {dup_slot + 1}**! A"
                  " team cannot have duplicate characters."
              )
          chosen = chosen_disp
        if error is None:
          cur_team[self.selected_slot] = "" if chosen == "__EMPTY__" else chosen
          player["team"] = cur_team
          await self.cog._save_data(data)
      if error:
        return await _localized_followup_send(interaction, _view_locale(self), error, ephemeral=True)
      self.player = player
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    char_select.callback = single_flight_callback(self, _on_char_select)
    self.add_item(char_select)

    unlocked_arms = self._get_unlocked_by_sections(
        set(ARMAMENT_SECTIONS), query=self.armament_search_query, limit=None
    )
    arm_pages = max(1, (len(unlocked_arms) + self.select_page_size - 1) // self.select_page_size)
    self.armament_page = max(0, min(self.armament_page, arm_pages - 1))
    visible_arms = unlocked_arms[self.armament_page * self.select_page_size:(self.armament_page + 1) * self.select_page_size]
    cur_wep = (
        self._get_equipped_for_member(self.player, active_member)
        if active_member
        else None
    )

    arm_opts = [
        discord.SelectOption(
            label="[Unequip Armament]",
            value="__NONE__",
            description="Remove armament from slot character",
            default=(cur_wep is None),
        )
    ]
    for wname in visible_arms:
      arm_opts.append(
          discord.SelectOption(
              label=wname[:100],
              value=wname[:100],
              description="Equip armament to slot character",
              default=(bool(cur_wep) and cur_wep.lower() == wname.lower()),
          )
      )
    if not visible_arms and active_member is not None:
      arm_opts.append(discord.SelectOption(
          label="[No matching Armaments]",
          value="__NO_MATCH__",
          description="Use Search Armament to change the search",
      ))
    search_label = (
        f" • {len(unlocked_arms)} result(s)" if self.armament_search_query else ""
    )
    arm_select = discord.ui.Select(
        placeholder=(
            f"3) Armament · {self.armament_page + 1}/{arm_pages} -> "
            f"{active_member or f'Slot {self.selected_slot + 1}'}{search_label}"
        )[:150],
        options=arm_opts,
        disabled=(active_member is None),
        row=2,
    )

    async def _on_arm_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      chosen_w = interaction.data["values"][0]
      if chosen_w == "__NO_MATCH__":
        return await _localized_followup_send(interaction, _view_locale(self), 
            "No Armaments matched that name. Try a shorter keyword.",
            ephemeral=True,
        )
      error = None
      async with _player_lock(self.cog, self.uid):
        data = await asyncio.to_thread(self.cog._load_saves)
        player = self.cog._get_player(self.uid, data)
        cur_team = self._get_team_slots(player)
        member = self._get_slot_member(cur_team, self.selected_slot)
        if not member:
          error = "❌ Equip a character to this slot first."
        else:
          eq_map = player.setdefault("equipped_armaments", {})
          if chosen_w == "__NONE__":
            eq_map.pop(member, None)
          else:
            eq_map[member] = chosen_w
          await self.cog._save_data(data)
      if error:
        return await _localized_followup_send(interaction, _view_locale(self), error, ephemeral=True)
      self.player = player
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    arm_select.callback = single_flight_callback(self, _on_arm_select)
    self.add_item(arm_select)

    guide_btn = discord.ui.Button(
        label="Guide",
        style=discord.ButtonStyle.secondary,
        emoji="❓",
        row=3,
    )
    clear_btn = discord.ui.Button(
        label="Clear Team",
        style=discord.ButtonStyle.danger,
        emoji="🗑️",
        row=3,
    )
    refresh_btn = discord.ui.Button(
        label="Refresh",
        style=discord.ButtonStyle.secondary,
        emoji="🔄",
        row=3,
    )
    search_armament_btn = discord.ui.Button(
        label="Search Armament",
        style=discord.ButtonStyle.primary,
        emoji="🔎",
        row=3,
        disabled=(active_member is None),
    )
    search_character_btn = discord.ui.Button(
        label="Search Character", style=discord.ButtonStyle.primary,
        emoji="🔎", row=3,
    )

    async def _on_search_armament(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.send_modal(_TeamArmamentSearchModal(self))

    async def _on_search_character(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.send_modal(_TeamCharacterSearchModal(self))

    async def _on_guide(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      msg = (
          "**Team Quick Guide**\n"
          "1. Use **dropdown 1** to choose a team slot (Slot 1–4).\n"
          "2. Use **dropdown 2** to choose a restored character. The "
          "**Char ◀ / Char ▶** arrow buttons browse every page of your roster; "
          "**Search Character** jumps to matching names.\n"
          "3. Use **dropdown 3** to equip a restored Armament to that "
          "character. **Arm ◀ / Arm ▶** browse every page of your Armament "
          "collection.\n"
          "4. Use **Search Armament** to find a weapon by name. Submit an "
          "empty search to clear the keyword and restore the full list.\n"
          "5. To remove an equipped Armament, choose **[Unequip Armament]** "
          "in dropdown 3. Add a character to the slot first.\n"
          "6. **Prefix commands:** `a team set <slot> <character>` "
          "assigns a character; `a team equip <character> | <armament>` "
          "equips an Armament; `a team unequip <character>` removes it.\n"
          "   Example: `a team equip Firefly | Whereabouts Should Dreams Rest`. "
          "Both the character and Armament must be restored first.\n"
          "7. **Auto Equip Best** applies only when you run `a team`. It equips "
          "the highest-scoring owned compatible Armament for each current team "
          "member using the ASTRIX Build ranking. It never equips locked items "
          "or changes characters outside your team.\n"
          "8. **Clear Team** removes all characters and equipped Armaments. "
          "**Refresh** reloads your saved team."
      )
      msg = ui_text(_saved_locale(self.cog, self.uid), msg)
      if interaction_is_done(interaction):
        await _localized_followup_send(interaction, _view_locale(self), msg, ephemeral=True)
      else:
        await _localized_interaction_send(interaction, _view_locale(self), msg, ephemeral=True)

    async def _on_clear(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      async with _player_lock(self.cog, self.uid):
        data = await asyncio.to_thread(self.cog._load_saves)
        player = self.cog._get_player(self.uid, data)
        player["team"] = []
        player["equipped_armaments"] = {}
        await self.cog._save_data(data)
      self.player = player
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    async def _on_refresh(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      player = await asyncio.to_thread(self._refresh_player)
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    guide_btn.callback = single_flight_callback(self, _on_guide)
    clear_btn.callback = single_flight_callback(self, _on_clear)
    refresh_btn.callback = single_flight_callback(self, _on_refresh)
    search_armament_btn.callback = single_flight_callback(self, _on_search_armament)
    search_character_btn.callback = single_flight_callback(self, _on_search_character)
    self.add_item(guide_btn)
    self.add_item(clear_btn)
    self.add_item(refresh_btn)
    self.add_item(search_armament_btn)
    self.add_item(search_character_btn)

    auto_equip_owned = "auto_equip_best" in self.player.get("owned_items", [])
    auto_equip_enabled = bool(
        self.player.get("item_toggles", {}).get("auto_equip_best", False)
    )
    auto_equip_btn = discord.ui.Button(
        label=(
            f"Auto Equip Best: {'ON' if auto_equip_enabled else 'OFF'}"
            if auto_equip_owned else "Auto Equip Best: LOCKED"
        ),
        emoji="⚔️",
        style=(
            discord.ButtonStyle.primary
            if auto_equip_owned and auto_equip_enabled
            else discord.ButtonStyle.secondary
        ),
        disabled=not auto_equip_owned,
        row=4,
    )

    async def _on_auto_equip_toggle_impl(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      logs = []
      error = None
      async with _player_lock(self.cog, self.uid):
        data = await asyncio.to_thread(self.cog._load_saves)
        player = self.cog._get_player(self.uid, data)
        if "auto_equip_best" not in player.get("owned_items", []):
          error = "You need to own Auto-Equip Best Armaments before enabling it."
        else:
          current = bool(player.get("item_toggles", {}).get("auto_equip_best", False))
          player.setdefault("item_toggles", {})["auto_equip_best"] = not current
          # The pass runs only when the player invokes a team command.
          await self.cog._save_data(data)
      if error:
        return await _localized_followup_send(interaction, _view_locale(self), error, ephemeral=True)
      self.player = player
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)
      state = "ON" if not current else "OFF"
      status = f"Auto-Equip Best is now **{state}**."
      if logs:
        status += "\n" + "\n".join(logs)
      await _localized_followup_send(interaction, _view_locale(self), status, ephemeral=True)

    async def _on_auto_equip_toggle(interaction: discord.Interaction):
      if not claim_view_interaction(self):
        return await _localized_interaction_send(
            interaction, _view_locale(self),
            "Your Auto-Equip preference is already being updated. Please wait.",
            ephemeral=True,
        )
      try:
        return await _on_auto_equip_toggle_impl(interaction)
      finally:
        release_view_interaction(self)

    auto_equip_btn.callback = _on_auto_equip_toggle

    async def _on_roster_page(interaction: discord.Interaction, target: str, delta: int):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      if target == "character":
        choices = self._get_character_choices()
        pages = max(1, (len(choices) + self.select_page_size - 1) // self.select_page_size)
        self.character_page = max(0, min(pages - 1, self.character_page + delta))
      else:
        choices = self._get_unlocked_by_sections(
            set(ARMAMENT_SECTIONS), query=self.armament_search_query, limit=None
        )
        pages = max(1, (len(choices) + self.select_page_size - 1) // self.select_page_size)
        self.armament_page = max(0, min(pages - 1, self.armament_page + delta))
      emb, fls = await self.build_payload_async(player=self.player)
      await self._apply_message_update(interaction, emb, fls)

    for label, emoji, target, delta, disabled in (
        ("Char ◀", "⬆️", "character", -1, self.character_page <= 0),
        ("Char ▶", "⬇️", "character", 1, self.character_page >= char_pages - 1),
        ("Arm ◀", "⬆️", "armament", -1, self.armament_page <= 0),
        ("Arm ▶", "⬇️", "armament", 1, self.armament_page >= arm_pages - 1),
    ):
      page_btn = discord.ui.Button(
          label=label, emoji=emoji, style=discord.ButtonStyle.secondary,
          row=4, disabled=disabled,
      )
      async def _page_callback(interaction: discord.Interaction, t=target, d=delta):
        await _on_roster_page(interaction, t, d)
      page_btn.callback = single_flight_callback(self, _page_callback)
      self.add_item(page_btn)

    self.add_item(auto_equip_btn)

  def build_payload(
      self, player: dict | None = None
  ) -> tuple[discord.Embed, list[discord.File]]:
    player = player if player is not None else self._refresh_player()
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    team = self._get_team_slots(player)
    eq_map = (
        player.get("equipped_armaments")
        if isinstance(player.get("equipped_armaments"), dict)
        else {}
    )
    team_buffs = compute_team_loadout_buffs(team, eq_map)
    total_synergy = (
        self.cog._compute_synergy(player)
        if hasattr(self.cog, "_compute_synergy")
        else 1.0
    )

    embed = discord.Embed(
        title=f"👥 {self.display_name}'s Active Team",
        description=(
            f"Editing Slot {self.selected_slot + 1} • "
            f"Synergy: **×{total_synergy:.2f}**\n"
            f"Auto-Equip Best: **{('ON' if self.cog._has_active_item(player, 'auto_equip_best') else 'OFF') if hasattr(self.cog, '_has_active_item') and 'auto_equip_best' in (player.get('owned_items') or []) else 'LOCKED'}**"
            + (
                f"\nArmament search: **{self.armament_search_query}**"
                if self.armament_search_query else ""
            )
        ),
        color=discord.Color.from_rgb(*_ui.SECONDARY),
    )

    # Show the live Museum economy effects and any research-backed team
    # pairing so players can see why a particular lineup is rewarding.
    museum_bonus_lines = [
        f"🪙 Coins: **+{team_buffs.get('coin_mult', 0.0):.0%}**",
        f"🍀 Rare+ discovery: **+{team_buffs.get('luck_mult', 0.0):.0%}**",
        f"✨ Museum synergy: **+{team_buffs.get('synergy_flat', 0.0):.2f}×**",
        f"🧩 Bonus fragments: **+{int(team_buffs.get('extra_drop', 0))}**",
    ]
    if team_buffs.get("team_amp"):
      museum_bonus_lines.append(
          f"📣 Team ability amplification: **+{team_buffs['team_amp']:.0%}**"
      )
    embed.add_field(
        name="Museum Buffs · Live",
        value="\\n".join(museum_bonus_lines),
        inline=True,
    )
    active_pair_lines = [
        f"**{pair['name']}** — {pair['museum_effect']} "
        f"([Research]({pair['source_url']}))"
        for pair in team_buffs.get("pair_synergies", [])
    ]
    embed.add_field(
        name="Research-Backed Pairings",
        value="\n".join(active_pair_lines) if active_pair_lines else (
            "No researched pair bonus is active. Individual passives and "
            "equipped Armament bonuses still apply."
        ),
        inline=True,
    )
    cross_bond_lines = [
        f"**{bond['name']}** · {bond['games'][0]} × {bond['games'][1]}\n"
        f"{bond['shared_theme']}\n"
        f"✧ {bond['special_effect']}"
        for bond in team_buffs.get("cross_game_bonds", [])
    ]
    embed.add_field(
        name="Cross-Game Astral Bonds · Collection",
        value="\n\n".join(cross_bond_lines) if cross_bond_lines else (
            "Mix characters from different universes to discover special "
            "collection Bonds. These are ASTRIX-only visual effects and do "
            "not alter source-game combat stats."
        ),
        inline=False,
    )


    lineup_lines = []
    armament_lines = []
    banner_entries = []

    for idx in range(4):
      is_selected = idx == self.selected_slot
      prefix = "▸ " if is_selected else " "
      member_name = self._get_slot_member(team, idx)
      if member_name:
        info = pool.get(member_name) or next(
            (
                v
                for k, v in pool.items()
                if format_character_display_name(k).lower()
                == member_name.lower()
            ),
            {},
        )
        ab = get_character_ability(member_name)
        wep_name = self._get_equipped_for_member(player, member_name)
        eval_info = evaluate_slot_loadout(member_name, wep_name)

        status_badge = (
            "`[ACTIVE · SELECTED]`" if is_selected else "`[ACTIVE]`"
        )
        ab_short = (ab.get("desc") or "Boosts expedition output.").strip()
        lineup_lines.append(
            f"{prefix}**Slot {idx + 1} · {member_name}** {status_badge}"
        )
        if wep_name:
          lineup_lines.append(f" └ {wep_name}")
        score_text = (
            f" · {eval_info['weapon_score']}/100"
            if eval_info.get("weapon_score") is not None else ""
        )
        armament_lines.append(
            f"{prefix}**{member_name}** · {wep_name or 'None'}"
            f" `[{eval_info.get('label', 'Equipped' if wep_name else 'None')}]`"
            f"{score_text}"
        )
        if eval_info.get("match_type") == "incompatible":
          armament_lines.append(
              "  ⚠️ Weapon family mismatch — no Resonance bonus is applied."
          )
        elif eval_info.get("match_type") in {
            "character_weapon_family_unverified", "weapon_type_unverified"
        }:
          armament_lines.append(
              "  Weapon family not verified — no compatibility bonus is applied."
          )
        if eval_info.get("special_bond"):
          bond = eval_info["special_bond"]
          armament_lines.append(
              f"  ✦ **{bond['title']}** · {bond['name']}\n"
              f"  {bond['description']} · Collection visual only"
          )
        lineup_lines.append(f" {ab_short}")

        img_ref = self._resolve_character_image(member_name, info)
        banner_entries.append({
            "name": member_name,
            "game": info.get("game", "HSR"),
            "rarity": info.get("rarity", "Common"),
            "image_path": (
                img_ref if (img_ref and os.path.exists(img_ref)) else None
            ),
            "image_url": (
                img_ref
                if (img_ref and str(img_ref).startswith(("http://", "https://")))
                else None
            ),
            "ability_name": ab.get("name", "Passive"),
            "ability_desc": ab_short,
            "armament": wep_name or "",
            "selected": is_selected,
        })
      else:
        empty_badge = "`[SELECTED]`" if is_selected else "`[EMPTY]`"
        lineup_lines.append(f"{prefix}**Slot {idx + 1} · Empty** {empty_badge}")
        banner_entries.append({"empty": True, "selected": is_selected})

    embed.set_footer(text="Use the selectors below to change slots, characters and armaments.")
    files: list[discord.File] = []
    if banner_entries:
      try:
        raw_png = self._render_cached_banner(banner_entries, team_buffs)
        files.append(
            discord.File(io.BytesIO(raw_png), filename="team_banner.png")
        )
        embed.set_image(url="attachment://team_banner.png")
      except Exception as exc:
        print(f"[ASTRIX] Team banner render failed for user {self.uid}: {type(exc).__name__}: {exc}")
        try:
          fallback_png = _stitch_renderers.to_png_bytes(
              _stitch_renderers.render_team_banner(
                  banner_entries,
                  image_loader=lambda entry: None,
                  team_buffs=team_buffs,
                  phone_mode=self.phone_mode,
                  _locale=self.language,
              )
          )
          files.append(discord.File(io.BytesIO(fallback_png), filename="team_banner.png"))
          embed.set_image(url="attachment://team_banner.png")
        except Exception as fallback_exc:
          print(f"[ASTRIX] Team banner fallback failed: {type(fallback_exc).__name__}: {fallback_exc}")

    return embed, files


  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class _UnlockNameSearchModal(AstrixModal, title="Search Collection"):
  query_input = discord.ui.Label(
      text="Name / Keyword",
      component=discord.ui.TextInput(
          placeholder="Search characters or armaments...",
          required=False, max_length=80,
      ),
  )

  def __init__(self, collection_view: "UnlockedCollectionView"):
    super().__init__(title=ui_text(collection_view.language, "Search Collection"))
    localize_modal(self, collection_view.language)
    self.collection_view = collection_view
    if collection_view.search_query:
      self.query_input.component.default = collection_view.search_query

  async def on_submit(self, interaction: discord.Interaction):
    view = self.collection_view
    if str(interaction.user.id) != view.requester_id:
      return await _localized_interaction_send(interaction, _view_locale(self), 
          "❌ Only the command requester can search this collection.",
          ephemeral=True,
      )
    if not interaction_is_done(interaction):
      await defer_interaction(interaction)
    view.search_query = self.query_input.component.value.strip()
    view.page = 0
    view.cursor = 0
    view._rebuild_controls()
    embed, files = await asyncio.to_thread(view.build_payload)
    message = getattr(view, "message", None) or getattr(interaction, "message", None)
    if message is None:
      return await _localized_followup_send(interaction, _view_locale(self), 
          "I couldn't reconnect this search to its original Collection panel. Please run /unlock again.",
          ephemeral=True,
      )
    await _localized_message_edit(message, _view_locale(self), embed=embed, attachments=files, view=view)
    view.message = message


  async def on_timeout(self):
    """Leave the parent view usable when this search modal expires."""
    return

class UnlockedCollectionView(AstrixView):

  TYPE_FILTERS = [
      ("All", "All Unlocked", "✨"),
      ("Characters", "Characters", "🧙"),
      ("Armaments", "Armaments", "⚔️"),
  ]

  def __init__(
      self,
      cog,
      requester_id: int | str,
      target_user: discord.abc.User,
      entries: list[dict] | None = None,
      unlocked_chars: list[str] | None = None,
      unlocked_arms: list[str] | None = None,
      fragments: dict | None = None,
      *, language: str | None = None, phone_mode: bool | None = None,
  ):
    super().__init__(timeout=43200)
    self.cog = cog
    self.requester_id = str(requester_id)
    self.language = (
        normalize_language(language) if language is not None
        else _saved_locale(cog, self.requester_id)
    )
    self.phone_mode = (
        bool(phone_mode) if phone_mode is not None
        else _saved_phone_mode(cog, self.requester_id)
    )
    self.target_user = target_user
    self.entries: list[dict] = list(entries or [])
    self.unlocked_chars: list[str] = list(unlocked_chars or [])
    self.unlocked_arms: list[str] = list(unlocked_arms or [])
    self.fragments: dict = dict(fragments or {})
    self.owned_names = {
        re.sub(r"[^a-z0-9]", "", str(e.get("name") or "").lower())
        for e in self.entries if e.get("is_unlocked")
    }
    if not self.owned_names:
      self.owned_names = {
          re.sub(r"[^a-z0-9]", "", str(n).lower())
          for n in (self.unlocked_chars + self.unlocked_arms)
      }

    self.type_filter = "All"
    self.status_filter = "Unlocked"
    self.game_filter = "All"
    self.sort_order = "az"
    self.search_query = ""
    self.page = 0
    self.per_page = 2 if self.phone_mode else 6
    self.cursor = 0
    self.show_detail = False
    self._filtered_cache: dict[tuple, list[dict]] = {}
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if self.requester_id and str(interaction.user.id) != self.requester_id:
      await _localized_interaction_send(interaction, _view_locale(self), 
          "❌ Only the command requester can navigate this unlocked list.",
          ephemeral=True,
      )
      return False
    return True

  def _available_games(self) -> list[str]:
    seen = set()
    games = []
    for g in SUPPORTED_GAMES:
      seen.add(g.upper())
      games.append(g)
    for it in self.entries:
      g = str(it.get("game") or "").strip()
      if g and g.upper() not in seen:
        seen.add(g.upper())
        games.append(g)
    return games[:24]

  def _is_armament_entry(self, item: dict) -> bool:
    sec = str(item.get("section") or "").strip().lower()
    return sec in ARMAMENT_SECTIONS or "weapon" in sec or "cone" in sec

  def get_filtered(self) -> list[dict]:
    cache_key = (
        self.type_filter, self.status_filter, self.game_filter,
        self.sort_order, self.search_query.strip().casefold(),
    )
    cached = self._filtered_cache.get(cache_key)
    if cached is not None:
      return cached

    items = list(self.entries)
    if self.type_filter == "Characters":
      items = [e for e in items if not self._is_armament_entry(e)]
    elif self.type_filter == "Armaments":
      items = [e for e in items if self._is_armament_entry(e)]

    if self.status_filter != "All":
      want_unlocked = self.status_filter == "Unlocked"
      items = [
          e for e in items
          if bool(e.get("is_unlocked") or
                  re.sub(r"[^a-z0-9]", "", str(e.get("name") or "").lower()) in self.owned_names)
          == want_unlocked
      ]

    if self.game_filter != "All":
      game = self.game_filter.upper()
      items = [e for e in items if str(e.get("game") or "").upper() == game]
    query = self.search_query.strip().casefold()
    if query:
      items = [
          e for e in items
          if query in str(e.get("name") or "").casefold()
          or query in str(e.get("subtitle") or "").casefold()
      ]
    result = sorted(
        items, key=lambda e: str(e.get("name") or "").casefold(),
        reverse=self.sort_order == "za",
    )
    if len(self._filtered_cache) >= 24:
      self._filtered_cache.clear()
    self._filtered_cache[cache_key] = result
    return result

  def _resolve_entry_image(self, item: dict) -> tuple[str | None, str | None]:
    name = str(item.get("name") or "").strip()
    if not name:
      return None, None
    section = str(item.get("section") or (
        "Armaments" if self._is_armament_entry(item) else "Characters"
    ))
    info = {**item, "section": section}
    local_path = find_local_artwork(name, info)
    if local_path and os.path.isfile(local_path):
      return local_path, None
    url = resolve_index_image_url(
        info,
        cat_key="armaments" if self._is_armament_entry(item) else "characters",
        cog=self.cog,
    )
    return None, url

  def _rebuild_controls(self):
    self.clear_items()
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    async def _set_type_filter(interaction: discord.Interaction, selected_type: str):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      self.type_filter = selected_type
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    if self.phone_mode:
      type_options = [
          discord.SelectOption(
              label=label,
              value=key,
              emoji=emoji,
              default=(self.type_filter == key),
          )
          for key, label, emoji in self.TYPE_FILTERS
      ]
      type_select = discord.ui.Select(
          placeholder=ui_text(self.language, "Choose collection type..."),
          min_values=1,
          max_values=1,
          options=type_options,
          row=0,
      )

      async def _on_type_select(interaction: discord.Interaction):
        selected = (interaction.data or {}).get("values") or []
        valid_types = {key for key, _, _ in self.TYPE_FILTERS}
        if selected and selected[0] in valid_types:
          await _set_type_filter(interaction, selected[0])
          return
        await _localized_interaction_send(
            interaction, _view_locale(self), "Choose a valid collection type.",
            ephemeral=True,
        )

      type_select.callback = single_flight_callback(self, _on_type_select)
      self.add_item(type_select)
    else:
      for t_key, t_label, t_emoji in self.TYPE_FILTERS:
        btn = discord.ui.Button(
            label=t_label,
            emoji=t_emoji,
            style=(
                discord.ButtonStyle.primary
                if self.type_filter == t_key
                else discord.ButtonStyle.secondary
            ),
            row=0,
        )
        btn.callback = single_flight_callback(self, lambda interaction, tk=t_key: _set_type_filter(interaction, tk))
        self.add_item(btn)

    status_options = [
        discord.SelectOption(label="All Entries", value="All", emoji="🌌", default=self.status_filter == "All"),
        discord.SelectOption(label="Unlocked", value="Unlocked", emoji="✅", default=self.status_filter == "Unlocked"),
        discord.SelectOption(label="Missing", value="Missing", emoji="🔒", default=self.status_filter == "Missing"),
        # Sorting shares this menu with the status filter. Keep sort options
        # non-default so the single-select never submits two defaults.
        discord.SelectOption(label="Sort: A–Z", value="__SORT_AZ__", emoji="🔤"),
        discord.SelectOption(label="Sort: Z–A", value="__SORT_ZA__", emoji="🔠"),
    ]
    if self.phone_mode:
      status_options.append(discord.SelectOption(
          label="Reset filters", value="__RESET__", emoji="🔄",
          description="Clear collection, status, game, sort and search filters",
      ))
    status_select = discord.ui.Select(placeholder="Collection status...", options=status_options, row=1)

    async def _on_status(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await defer_interaction(interaction)
      selected_filter = interaction.data["values"][0]
      if selected_filter == "__SORT_AZ__":
        self.sort_order = "az"
      elif selected_filter == "__SORT_ZA__":
        self.sort_order = "za"
      elif selected_filter == "__RESET__":
        self.type_filter = "All"
        self.status_filter = "Unlocked"
        self.game_filter = "All"
        self.sort_order = "az"
        self.search_query = ""
      else:
        self.status_filter = selected_filter
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    status_select.callback = single_flight_callback(self, _on_status)
    self.add_item(status_select)

    # Row 2: Game filter select
    games = self._available_games()
    game_options = [
        discord.SelectOption(
            label="Game: All",
            value="All",
            emoji="🌐",
            default=(self.game_filter == "All"),
        )
    ]
    for g in games:
      game_options.append(
          discord.SelectOption(
              label=f"Game: {g}"[:100],
              value=g[:100],
              emoji="🎮",
              default=(self.game_filter.upper() == g.upper()),
          )
      )
    game_select = discord.ui.Select(
        placeholder="Filter unlocked by Game...",
        options=game_options[:25],
        row=2,
    )

    async def _on_game(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction_is_done(interaction):
        await defer_interaction(interaction)
      self.game_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    game_select.callback = single_flight_callback(self, _on_game)
    self.add_item(game_select)

    # Row 2: Entry selector on current page
    if chunk:
      entry_options = []
      for idx, entry in enumerate(chunk):
        r = entry.get("rarity", "Common")
        em = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]
        g = entry.get("game", "HSR")
        entry_options.append(
            discord.SelectOption(
                label=entry.get("name", f"Item {idx + 1}")[:100],
                value=str(idx),
                emoji=em,
                description=f"[{g}] {r}"[:100],
                default=(idx == self.cursor),
            )
        )
      entry_select = discord.ui.Select(
          placeholder=(
              "Select an item to view details; select it again to hide"
              if self.phone_mode else "Select unlocked item to view image & detail..."
          ),
          options=entry_options,
          row=3,
      )

      async def _on_entry(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        if not interaction_is_done(interaction):
          await defer_interaction(interaction)
        self.cursor = int(interaction.data["values"][0])
        self.show_detail = True
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

      entry_select.callback = single_flight_callback(self, _on_entry)
      self.add_item(entry_select)

    # Row 3: Navigation & Detail controls
    prev_btn = discord.ui.Button(
        label=None,
        emoji="◀️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page <= 0),
        row=4,
    )
    prev_btn._astrix_icon_only = True
    next_btn = discord.ui.Button(
        label=None,
        emoji="▶️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page >= total_pages - 1),
        row=4,
    )
    next_btn._astrix_icon_only = True
    search_btn = discord.ui.Button(label="Search", emoji="🔎", style=discord.ButtonStyle.primary, row=4)
    detail_btn = discord.ui.Button(
        label="Hide Detail" if self.show_detail else "Detail",
        emoji="🖼️",
        style=discord.ButtonStyle.success,
        disabled=(len(chunk) == 0),
        row=4,
    )
    reset_btn = discord.ui.Button(
        label="Clear Filters",
        emoji="🔄",
        style=discord.ButtonStyle.secondary,
        row=4,
    )

    async def _on_prev(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction_is_done(interaction):
        await defer_interaction(interaction)
      self.page = max(0, self.page - 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    async def _on_next(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction_is_done(interaction):
        await defer_interaction(interaction)
      self.page = min(total_pages - 1, self.page + 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    async def _on_search(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.send_modal(_UnlockNameSearchModal(self))

    async def _on_detail(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction_is_done(interaction):
        await defer_interaction(interaction)
      self.show_detail = not self.show_detail
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    async def _on_reset(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction_is_done(interaction):
        await defer_interaction(interaction)
      self.type_filter = "All"
      self.status_filter = "Unlocked"
      self.game_filter = "All"
      self.search_query = ""
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await _localized_message_edit(interaction.message, _view_locale(self), embeds=emb, attachments=fls, view=self)

    prev_btn.callback = single_flight_callback(self, _on_prev)
    next_btn.callback = single_flight_callback(self, _on_next)
    search_btn.callback = single_flight_callback(self, _on_search)
    detail_btn.callback = single_flight_callback(self, _on_detail)
    reset_btn.callback = single_flight_callback(self, _on_reset)

    action_buttons = (prev_btn, next_btn, search_btn)
    if not self.phone_mode:
      action_buttons += (detail_btn, reset_btn)
    for b in action_buttons:
      self.add_item(b)

  def _build_grid_file(self, chunk: list[dict]) -> discord.File | None:
    self.language = _saved_locale(self.cog, self.requester_id)
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    total_chars = sum(1 for entry in self.entries if not self._is_armament_entry(entry))
    total_arms = sum(1 for entry in self.entries if self._is_armament_entry(entry))
    owned = len(self.unlocked_chars) + len(self.unlocked_arms)
    normalized = []
    for entry in chunk:
      name_key = re.sub(r"[^a-z0-9]", "", str(entry.get("name") or "").lower())
      normalized.append({
          **entry,
          "is_unlocked": bool(entry.get("is_unlocked")) or name_key in self.owned_names,
      })

    def resolve_art(item: dict) -> str | None:
      local_path, _ = self._resolve_entry_image(item)
      return local_path if local_path and os.path.isfile(local_path) else None

    image = _stitch_renderers.render_unlock_grid(
        normalized, self.target_user.display_name,
        [f"OWNED  {owned}", f"CHARACTERS  {len(self.unlocked_chars)}/{total_chars}",
         f"ARMAMENTS  {len(self.unlocked_arms)}/{total_arms}",
         f"COMPLETION  {owned/max(1,len(self.entries))*100:.1f}%"],
        self.page, total_pages, resolve_art, phone_mode=self.phone_mode,
        _locale=self.language,
    )
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=92, optimize=True)
    buffer.seek(0)
    return discord.File(buffer, filename="astrix_personal_collection.jpg")

  def build_payload(self) -> tuple[list[discord.Embed], list[discord.File]]:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    total_chars = sum(1 for e in self.entries if not self._is_armament_entry(e))
    total_arms = sum(1 for e in self.entries if self._is_armament_entry(e))
    meta = [
        f"🧙 Characters: **{len(self.unlocked_chars)}/{total_chars}**",
        f"⚔️ Armaments: **{len(self.unlocked_arms)}/{total_arms}**",
    ]
    if self.type_filter != "All":
      meta.append(f"Type: **{self.type_filter}**")
    if self.game_filter != "All":
      meta.append(f"Game: **{self.game_filter}**")
    meta.append(f"Status: **{self.status_filter}**")
    if self.search_query:
      meta.append(f"Search: **`{self.search_query}`**")
    meta.append(f"Page **`{self.page + 1}/{total_pages}`**")

    selected = chunk[self.cursor] if self.show_detail and chunk else None
    embed = discord.Embed(
        title=f"🔓 {self.target_user.display_name}'s Unlocked Collection",
        description=f"{len(items):,} entries • Page {self.page + 1}/{total_pages}",
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    if selected:
      embed.description = (
          f"{len(items):,} entries • Page {self.page + 1}/{total_pages}"
          f"\n**Selected:** {selected.get('name', 'Unknown')} — detail artwork is shown in the separate panel below."
      )
    embed.set_footer(text=f"◀   PAGE {self.page + 1}/{total_pages}   ▶")

    files: list[discord.File] = []
    embeds: list[discord.Embed] = [embed]
    grid_file = self._build_grid_file(chunk)
    if grid_file:
      files.append(grid_file)
      embed.set_image(url="attachment://astrix_personal_collection.jpg")
    if selected:
      detail_item = dict(selected)
      detail_item["fragments"] = int(
          self.fragments.get(str(selected.get("name") or ""), 0) or 0
      )
      def _resolve_unlock_detail_art(item: dict) -> str | None:
        local_path, _ = self._resolve_entry_image(item)
        return local_path if local_path and os.path.isfile(local_path) else None
      detail_image = _stitch_renderers.render_index_detail_banner(
          detail_item, detail_resolver=_resolve_unlock_detail_art, phone_mode=self.phone_mode, _locale=self.language
      )
      buffer = io.BytesIO()
      detail_image.save(buffer, format="JPEG", quality=92, optimize=True, subsampling=0)
      detail_file = discord.File(
          io.BytesIO(buffer.getvalue()), filename="astrix_unlock_detail.jpg"
      )
      detail_embed = discord.Embed(
          title=f"🖼️ Collection Detail — {selected.get('name', 'Unknown')}",
          color=discord.Color.from_rgb(*_ui.PRIMARY),
      )
      detail_embed.set_image(url="attachment://astrix_unlock_detail.jpg")
      embeds.append(detail_embed)
      files.append(detail_file)

    return embeds, files


  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class RestorationProgressView(UnlockedCollectionView):
  """Artwork-first browser for entries that are still being restored."""

  TYPE_FILTERS = [
      ("All", "All Entries", "✨"),
      ("Characters", "Characters", "🧙"),
      ("Armaments", "Armaments", "⚔️"),
  ]

  def __init__(
      self, cog, requester_id, target_user, entries, fragments,
      *, total_entries: int, restored_count: int,
      language: str | None = None, phone_mode: bool | None = None,
  ):
    self.total_entries = max(0, int(total_entries))
    self.restored_count = max(0, int(restored_count))
    super().__init__(
        cog, requester_id, target_user,
        entries=entries, unlocked_chars=[], unlocked_arms=[],
        fragments=fragments, language=language, phone_mode=phone_mode,
    )
    # Restoration has a larger two-card phone banner; keep its list page in sync.
    if self.phone_mode:
      self.per_page = 2
      self._rebuild_controls()

  def _rebuild_controls(self):
    # Progress view contains only partial entries, so an Unlocked/Missing
    # selector would be misleading. Keep type, game, search, detail and paging.
    self.status_filter = "All"
    super()._rebuild_controls()
    for child in list(self.children):
      if (
          isinstance(child, discord.ui.Select)
          and child.placeholder == "Collection status..."
      ):
        self.remove_item(child)

  def _build_grid_file(self, chunk: list[dict]) -> discord.File | None:
    self.language = _saved_locale(self.cog, self.requester_id)
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)

    def resolve_art(item: dict) -> str | None:
      local_path, _ = self._resolve_entry_image(item)
      return local_path if local_path and os.path.isfile(local_path) else None

    normalized = [
        {
            **entry,
            "is_unlocked": False,
            "fragments": int(self.fragments.get(str(entry.get("name") or ""), 0) or 0),
            "required_fragments": required_fragments_for_entry(
                str(entry.get("name") or ""), entry
            ),
        }
        for entry in chunk
    ]
    total_fragments = sum(int(value or 0) for value in self.fragments.values())
    metrics = [
        f"IN PROGRESS  {len(items)}",
        f"RESTORED  {self.restored_count}/{self.total_entries}",
        f"FRAGMENTS  {total_fragments}",
        f"COMPLETION  {self.restored_count / max(1, self.total_entries) * 100:.1f}%",
    ]
    image = _stitch_renderers.render_unlock_grid(
        normalized, self.target_user.display_name, metrics,
        self.page, total_pages, resolve_art,
        heading="RESTORATION PROGRESS",
        subtitle="Partial entries • select an entry to inspect its artwork and fragments",
        empty_text="No partial entries to restore",
        phone_mode=self.phone_mode,
        _locale=self.language,
    )
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=92, optimize=True, subsampling=0)
    buffer.seek(0)
    return discord.File(buffer, filename="astrix_restoration_progress.jpg")

  def build_payload(self) -> tuple[list[discord.Embed], list[discord.File]]:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start:start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))
    pct = self.restored_count / max(1, self.total_entries) * 100
    embed = discord.Embed(
        title=f"📊 {self.target_user.display_name}'s Restoration Progress",
        description=(
            f"Restored **{self.restored_count:,}/{self.total_entries:,}** entries "
            f"({pct:.1f}%) · **{len(self.entries):,}** entries in progress"
            f" · Page **{self.page + 1}/{total_pages}**"
        ),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    files: list[discord.File] = []
    embeds: list[discord.Embed] = [embed]
    grid_file = self._build_grid_file(chunk)
    if grid_file:
      files.append(grid_file)
      embed.set_image(url="attachment://astrix_restoration_progress.jpg")

    selected = chunk[self.cursor] if self.show_detail and chunk else None
    if selected:
      detail_item = dict(selected)
      detail_item["fragments"] = int(
          self.fragments.get(str(selected.get("name") or ""), 0) or 0
      )

      def resolve_detail_art(item: dict) -> str | None:
        local_path, _ = self._resolve_entry_image(item)
        return local_path if local_path and os.path.isfile(local_path) else None

      detail_image = _stitch_renderers.render_index_detail_banner(
          detail_item, detail_resolver=resolve_detail_art, phone_mode=self.phone_mode, _locale=self.language
      )
      buffer = io.BytesIO()
      detail_image.save(buffer, format="JPEG", quality=92, optimize=True, subsampling=0)
      files.append(discord.File(
          io.BytesIO(buffer.getvalue()), filename="astrix_restoration_detail.jpg"
      ))
      detail_embed = discord.Embed(
          title=f"🖼️ Restoration Detail — {selected.get('name', 'Unknown')}",
          color=discord.Color.from_rgb(*_ui.PRIMARY),
      )
      detail_embed.set_image(url="attachment://astrix_restoration_detail.jpg")
      embeds.append(detail_embed)

    embed.set_footer(text=f"ASTRIX • Restoration Archive • Page {self.page + 1}/{total_pages}")
    return embeds, files


class CuratorProfileView(AstrixView):
  """Profile: one banner + one navigation dropdown (row 0) + a detail multi-select (row 1)."""

  # One dropdown (row 0) switches between these banner tabs; each renders its own page.
  TAB_OPTIONS = (
      ("overview", "Profile", "🪪", "Identity, team and progress at a glance"),
      ("team", "Team", "👥", "Active lineup and armaments"),
      ("resources", "Resources", "💎", "Coins, shards and geodes"),
      ("progression", "Progression", "🏛️", "Museum, excavation and achievements"),
  )

  DETAIL_OPTIONS = (
      ("buffs", "Buffs & Effects", "⚡", "Title, team and active item buffs"),
      ("stats", "Account Stats", "📊", "Curator and collection statistics"),
      ("resources", "Resources", "💎", "Coins, shards, geodes and consumables"),
      ("progression", "Progression", "🏛️", "Museum, excavation and achievements"),
      ("team", "Active Team", "👥", "Characters, armaments and team bonuses"),
      ("collection", "Collection", "📚", "Restored entries and fragments"),
      ("achievements", "Achievements", "🏆", "Unlocked achievements and title"),
  )

  def __init__(self, cog, requester_id: int | str, target_user,
               overview_embed: discord.Embed, entries: list[dict], player: dict,
               overview_image: bytes | None = None, avatar_bytes: bytes | None = None):
    super().__init__(timeout=43200)
    self.cog = cog
    self.requester_id = str(requester_id)
    self.target_user = target_user
    self.overview_embed = overview_embed
    self.overview_image = overview_image
    self.avatar_bytes = avatar_bytes
    self.entries = list(entries or [])
    self.player = dict(player or {})
    self.phone_mode = is_phone_mode(self.player)
    equipped_frame = self.player.get("astral_arcade_equipped_frame")
    if not equipped_frame and "Eclipse Profile Frame" in (self.player.get("astral_arcade_frames") or []):
      equipped_frame = "eclipse_profile_frame"
    self.avatar_frame_bytes = _read_ap_cosmetic_asset(str(equipped_frame)) if equipped_frame else None
    primary_badge = self.player.get("astral_arcade_primary_badge")
    if not primary_badge:
      from museum.arcade_progression import COSMETIC_CATALOG
      primary_badge = next((
          item_id for item_id, item in COSMETIC_CATALOG.items()
          if item.get("kind") == "badge" and item.get("value") in (self.player.get("astral_arcade_badges") or [])
      ), None)
    self.primary_badge_bytes = _read_ap_cosmetic_asset(str(primary_badge)) if primary_badge else None
    self.selected_details: list[str] = []
    self.active_section = "overview"
    self.message = None
    self._dashboard_cache: dict[str, bytes] = {}
    # The legacy overview image is desktop-composed. Phone Mode must render
    # its own vertical overview rather than reusing that cached attachment.
    if overview_image is not None and not self.phone_mode:
      self._dashboard_cache["overview"] = overview_image
    self._rebuild_controls()

  def _is_owner(self, interaction: discord.Interaction) -> bool:
    return str(interaction.user.id) == self.requester_id

  def _render_profile_dashboard(self, tab: str | None = None) -> bytes:
    latest_locale = _saved_locale(self.cog, self.requester_id)
    if normalize_language(self.player.get("language")) != latest_locale:
      self.player["language"] = latest_locale
      self._dashboard_cache.clear()
    tab = tab if tab in self._tab_keys() else "overview"
    cached = self._dashboard_cache.get(tab)
    if cached is not None:
      return cached
    shard_key = self.cog._shard_key() if hasattr(self.cog, "_shard_key") else "astral_shards"
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    if hasattr(self.cog, "_refresh_tier_cache"):
      self.cog._refresh_tier_cache()
    eligible_names = set(getattr(self.cog, "_all_pool_keys", []) or [])
    if not eligible_names:
      eligible_names = {
          name for name, info in pool.items()
          if _is_current_supply_item(info)
      }
    render_player = dict(self.player)
    render_player["completed"] = [
        name for name in (self.player.get("completed") or [])
        if name in eligible_names
    ]
    render_player["fragments"] = {
        name: count for name, count in (self.player.get("fragments") or {}).items()
        if name in eligible_names
    }
    try:
      render_player["synergy"] = self.cog._compute_synergy(self.player)
    except Exception:
      render_player["synergy"] = 1.0
    image = _stitch_renderers.render_profile_dashboard(
        player=render_player,
        display_name=str(getattr(self.target_user, "display_name", "Curator")),
        avatar_bytes=self.avatar_bytes,
        pool=pool,
        total=max(1, len(eligible_names)),
        achievement_total=len(ACHIEVEMENTS),
        shard_key=shard_key,
        find_image=lambda name, info: find_local_artwork(name, info),
        tab=tab,
        image_loader=_open_entry_art,
        phone_mode=self.phone_mode,
        avatar_frame_bytes=self.avatar_frame_bytes,
        badge_bytes=self.primary_badge_bytes,
        _locale=render_player.get("language", "en"),
    )
    data = _stitch_renderers.to_png_bytes(image)
    self._dashboard_cache[tab] = data
    return data

  def _format_details(self) -> list[tuple[str, str]]:
    p = self.player
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    shard_key = self.cog._shard_key() if hasattr(self.cog, "_shard_key") else "astral_shards"
    shards = int(p.get(shard_key, p.get("astral_shards", p.get("shards", 0))) or 0)
    stones = p.get("stones") or {}
    if hasattr(self.cog, "_refresh_tier_cache"):
      self.cog._refresh_tier_cache()
    eligible_names = set(getattr(self.cog, "_all_pool_keys", []) or [])
    if not eligible_names:
      eligible_names = {
          name for name, info in pool.items()
          if _is_current_supply_item(info)
      }
    completed = [
        name for name in (p.get("completed") or [])
        if name in eligible_names
    ]
    fragments = {
        name: count for name, count in (p.get("fragments") or {}).items()
        if name in eligible_names
    }
    team = [str(x) for x in (p.get("team") or []) if isinstance(x, str) and x][:4]
    equipped = p.get("equipped_armaments") if isinstance(p.get("equipped_armaments"), dict) else {}
    out = []

    for key in self.selected_details:
      if key == "buffs":
        lines = []
        try:
          buff_type, buff_val = self.cog._get_title_buff(p)
          if buff_type and buff_val:
            lines.extend([f"Equipped Title: **{p.get('equipped_title')}**",
                          f"Title buff: **{buff_type.replace('_', ' ').title()} +{buff_val:g}**"])
          else:
            lines.append(f"Equipped Title: **{p.get('equipped_title') or 'None'}** (no active title buff)")
        except Exception:
          lines.append(f"Equipped Title: **{p.get('equipped_title') or 'None'}**")
        try:
          for k, v in (self.cog._get_team_buffs(p) or {}).items():
            if isinstance(v, (int, float)) and v:
              lines.append(f"{str(k).replace('_', ' ').title()}: **{v:+g}**")
        except Exception:
          lines.append("Team buffs: unavailable")
        owned = list(p.get("owned_items") or [])
        toggles = p.get("item_toggles") or {}
        owned_effects = []
        for item_id in owned:
          config = SHOP_ITEMS.get(item_id)
          if not config:
            continue
          if config.get("toggleable"):
            state = "ON" if toggles.get(item_id, True) else "OFF"
          else:
            state = "ACTIVE"
          owned_effects.append(f"• **{config.get('name', item_id)}** · ({state})")
        if owned_effects:
          lines.append("**Owned Passes & Effects**\n" + "\n".join(owned_effects[:12]))
          if len(owned_effects) > 12:
            lines.append(f"+ {len(owned_effects) - 12} more owned effect(s)")
        out.append(("⚡ Buffs & Effects", "\n".join(lines or ["No active buffs recorded."])[:1024]))

      elif key == "stats":
        total = max(1, len(pool))
        rate = len(completed) / total * 100
        lines = [
            f"Curator Level: **{int(p.get('museum_lv', 1) or 1)}**",
            f"Excavation Level: **{int(p.get('dig_lv', 1) or 1)}**",
            f"Restored: **{len(completed):,}/{total:,}** ({rate:.1f}%)",
            f"Fragmented entries: **{len(fragments):,}**",
            f"Daily streak: **{max(int(p.get('streak', 0) or 0), int(p.get('daily_streak', 0) or 0))} days**",
            f"Pull pity: **{int(p.get('pity', 0) or 0)}**",
            f"Astral Resonance: **{int(p.get('resonance_exp', 0) or 0):,} EXP**",
            f"Signature Bonds claimed: **{len(p.get('resonance_bonds') or [])}**",
            f"{ui_text(p.get('language'), 'Astral Arcade lifetime AP')}: **{int(p.get('astral_activity_points', 0) or 0):,}**",
            f"{ui_text(p.get('language'), 'Spendable AP')}: **{int(p.get('astral_activity_spendable_ap', 0) or 0):,}**",
        ]
        pity = p.get("pity_tiers") or {}
        if pity:
          lines.append("Tier pity: " + " • ".join(f"{k}: {v}" for k, v in pity.items()))
        out.append(("📊 Account Stats", "\n".join(lines)[:1024]))

      elif key == "resources":
        lines = [
            f"Coins: **{int(p.get('coins', 0) or 0):,}**",
            f"Astral Shards: **{shards:,}**",
            f"Rough Geodes: **{int(stones.get('rough', 0) or 0):,}**",
            f"Astral Geodes: **{int(stones.get('astral', 0) or 0):,}**",
            f"Primordial Cores: **{int(stones.get('primordial', 0) or 0):,}**",
            f"{ui_text(p.get('language'), 'Spendable Astral Points')}: **{int(p.get('astral_activity_spendable_ap', 0) or 0):,}**",
        ]
        cons = p.get("consumables") or {}
        if cons:
          lines.append("Consumables: " + ", ".join(f"{k} ×{v}" for k, v in list(cons.items())[:10]))
        out.append(("💎 Resources", "\n".join(lines)[:1024]))

      elif key == "progression":
        achievements = list(p.get("achievements") or [])
        displayed = list(p.get("displayed") or [])
        try:
          synergy = self.cog._compute_synergy(p)
        except Exception:
          synergy = None
        lines = [
            f"Museum: **Lv.{int(p.get('museum_lv', 1) or 1)}**",
            f"Excavation: **Lv.{int(p.get('dig_lv', 1) or 1)}**",
            f"Restored: **{len(completed):,}/{max(1, len(pool)):,}**",
            f"Achievements: **{len(achievements):,}/{len(ACHIEVEMENTS):,}**",
            f"Displayed exhibits: **{len(displayed):,}**",
        ]
        if synergy is not None:
          lines.append(f"Museum synergy: **×{synergy:.2f}**")
        out.append(("🏛️ Progression", "\n".join(lines)[:1024]))

      elif key == "team":
        lines = []
        if not team:
          lines.append("No active team assigned.")
        for i, member in enumerate(team, 1):
          info = pool.get(member) or {}
          arm = equipped.get(member) or info.get("armament") or "None"
          lines.append(f"**Slot {i}: {member}**\n{info.get('game', 'Unknown')} • {info.get('rarity', 'Unknown')} • Armament: {arm}")
        try:
          buffs = self.cog._get_team_buffs(p) or {}
          bonuses = [f"{str(k).replace('_', ' ').title()}: {v}" for k, v in buffs.items() if v]
          if bonuses:
            lines.append("**Team bonuses**\n" + " • ".join(bonuses))
        except Exception:
          pass
        out.append(("👥 Active Team", "\n".join(lines)[:1024]))

      elif key == "collection":
        lines = [f"Restored entries: **{len(completed):,}**"]
        if completed:
          lines.append("**Recently restored**\n" + "\n".join(f"• {x}" for x in completed[-12:]))
        if fragments:
          partial = sorted(fragments.items(), key=lambda x: int(x[1] or 0), reverse=True)[:10]
          lines.append(
              "**Fragments in progress**\n" + "\n".join(
                  f"• {n} — {c}/{required_fragments_for_entry(n, pool.get(n, {}))}"
                  for n, c in partial
              )
          )
        out.append(("📚 Collection", "\n".join(lines)[:1024]))

      elif key == "achievements":
        unlocked = list(p.get("achievements") or [])
        lines = [f"Unlocked: **{len(unlocked):,}/{len(ACHIEVEMENTS):,}**",
                 f"Equipped title: **{p.get('equipped_title') or 'None'}**"]
        if unlocked:
          lines.append("**Unlocked achievements**\n" + "\n".join(f"• {x}" for x in unlocked[:15]))
        out.append(("🏆 Achievements", "\n".join(lines)[:1024]))
    locale = self.player.get("language")
    # Translate only registered UI phrases/templates, leaving character names,
    # armament names and player-selected titles untouched.
    return [
        (ui_text(locale, title),
         "\n".join(ui_text(locale, line) for line in value.splitlines()))
        for title, value in out
    ]

  def _tab_keys(self) -> list[str]:
    return [key for key, *_ in self.TAB_OPTIONS]

  def _navigation_sections(self) -> list[str]:
    """Phone gets one complete section menu; desktop adds optional detail sections."""
    tabs = self._tab_keys()
    if self.phone_mode:
      return tabs + [k for k, *_ in self.DETAIL_OPTIONS if k not in tabs]
    return tabs + [k for k in self.selected_details if k not in tabs]

  def _section_meta(self, key: str) -> tuple[str, str, str]:
    """(emoji, label, description) for a tab or detail section."""
    for k, label, emoji, desc in self.TAB_OPTIONS:
      if k == key:
        return emoji, label, desc
    for k, label, emoji, desc in self.DETAIL_OPTIONS:
      if k == key:
        return emoji, label, desc
    return "🪪", "Profile", ""

  def _normalize_section(self, key: str | None) -> str:
    key = "overview" if key in (None, "", "profile") else str(key)
    return key if key in self._navigation_sections() else "overview"

  def _build_tab_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    self.active_section = self._normalize_section(self.active_section)
    section = self.active_section
    banner_tab = section if section in self._tab_keys() else "overview"
    image_bytes = self._render_profile_dashboard(banner_tab)
    self.overview_image = image_bytes
    emoji, label, _ = self._section_meta(section)
    embed = discord.Embed(
        title=f"{emoji} {self.target_user.display_name}  /  {label}",
        description=(
            (
                f"**{self.player.get('equipped_title') or ui_text(self.player.get('language'), 'Unassigned')}** · "
                f"Lv. **{int(self.player.get('museum_lv', 1) or 1)}**"
                + (f" · ✦ {', '.join(ui_text(self.player.get('language'), badge) for badge in (self.player.get('astral_arcade_badges') or []))}" if self.player.get("astral_arcade_badges") else "")
            )
            if self.phone_mode else
            (
                f"**{self.player.get('equipped_title') or ui_text(self.player.get('language'), 'Unassigned')}**  •  "
                f"{ui_text(self.player.get('language'), 'Curator Level')} **{int(self.player.get('museum_lv', 1) or 1)}**\n"
                f"{ui_text(self.player.get('language'), 'Pick a section from the first menu. Use the second menu to add more detail sections.')}"
                + (f"\n✦ {ui_text(self.player.get('language'), 'Arcade Badge')}: **{', '.join(ui_text(self.player.get('language'), badge) for badge in (self.player.get('astral_arcade_badges') or []))}**" if self.player.get("astral_arcade_badges") else "")
            )
        ),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    embed.set_image(url="attachment://astrix_profile_page.png")
    extra_detail_keys = {key for key, *_ in self.DETAIL_OPTIONS if key not in self._tab_keys()}
    if section in self.selected_details or (self.phone_mode and section in extra_detail_keys):
      detail_label = next(
          (f"{e} {l}" for k, l, e, _d in self.DETAIL_OPTIONS if k == section), label)
      detail_value = next(
          (value for field_name, value in self._format_details()
           if field_name == ui_text(self.player.get("language"), detail_label)),
          "No details recorded for this section.",
      )
      embed.add_field(name=label, value=detail_value[:1024], inline=False)
    sections_now = self._navigation_sections()
    position = sections_now.index(section) + 1
    footer_text = (
        f"SECTION {position}/{len(sections_now)}  •  PHONE SECTION NAVIGATION"
        if self.phone_mode else
        f"SECTION {position}/{len(sections_now)}  •  {len(self.selected_details)} extra detail section(s) enabled"
    )
    embed.set_footer(text=ui_text(self.player.get("language"), footer_text))
    return embed, [discord.File(io.BytesIO(image_bytes), filename="astrix_profile_page.png")]

  async def _deny_non_owner(self, interaction: discord.Interaction) -> bool:
    if self._is_owner(interaction):
      return False
    await _localized_interaction_send(interaction, _view_locale(self), 
        "Only the person who opened this Profile can use its controls.",
        ephemeral=True,
    )
    return True

  async def _refresh_profile(self, interaction: discord.Interaction):
    """Defer already happened: render off the loop, then edit the same message."""
    try:
      self._rebuild_controls()
      embed, files = await asyncio.to_thread(self._build_tab_payload)
      await _localized_original_edit(interaction, _view_locale(self), embed=embed, attachments=files, view=self)
    except Exception as exc:
      await _localized_followup_send(interaction, _view_locale(self), 
          f"Could not update the profile ({type(exc).__name__}). Try again.",
          ephemeral=True,
      )

  def _rebuild_controls(self):
    self.clear_items()
    self.active_section = self._normalize_section(self.active_section)

    # Row 0: ONE dropdown for navigation. The current section is checked.
    nav_options = [
        discord.SelectOption(
            label=label, value=key, emoji=emoji, description=desc[:100],
            default=(key == self.active_section),
        )
        for key in self._navigation_sections()
        for emoji, label, desc in [self._section_meta(key)]
    ]
    nav = discord.ui.Select(
        placeholder="Choose a profile section...",
        min_values=1, max_values=1, options=nav_options[:25], row=0,
    )

    async def _on_section(interaction: discord.Interaction):
      if await self._deny_non_owner(interaction):
        return
      await defer_interaction(interaction)
      values = (interaction.data or {}).get("values") or []
      if values and values[0] in self._navigation_sections():
        self.active_section = values[0]
        detail_keys = {key for key, *_ in self.DETAIL_OPTIONS if key not in self._tab_keys()}
        if self.phone_mode and self.active_section in detail_keys and self.active_section not in self.selected_details:
          self.selected_details.append(self.active_section)
      await self._refresh_profile(interaction)

    nav.callback = single_flight_callback(self, _on_section)
    self.add_item(nav)

    # Phone uses one complete navigation menu to reduce nested controls and taps.
    if self.phone_mode:
      return

    # Row 1: secondary control - extra detail sections (multi-select).
    options = [
        discord.SelectOption(
            label=label, value=key, emoji=emoji,
            description=description, default=key in self.selected_details,
        )
        for key, label, emoji, description in self.DETAIL_OPTIONS
    ]
    select = discord.ui.Select(
        placeholder="Show details",
        min_values=0, max_values=len(options), options=options, row=1,
    )

    async def _select_details(interaction: discord.Interaction):
      if await self._deny_non_owner(interaction):
        return
      await defer_interaction(interaction)
      selected = (interaction.data or {}).get("values", [])
      self.selected_details = [key for key, *_ in self.DETAIL_OPTIONS if key in selected]
      self.active_section = self._normalize_section(self.active_section)
      await self._refresh_profile(interaction)

    select.callback = single_flight_callback(self, _select_details)
    self.add_item(select)

  async def on_timeout(self):
    await _disable_view_on_timeout(self)

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    return self._build_tab_payload()


class LanguageSettingsView(AstrixView):
  """Interactive, persistent language selector scoped to one Discord user."""

  def __init__(self, cog, user_id: int | str, language: str = "en"):
    super().__init__(timeout=300)
    self.cog = cog
    self.uid = str(user_id)
    self.language = normalize_language(language)
    self.message = None
    options = [
        discord.SelectOption(
            label=meta["name"],
            value=code,
            description=meta["native"],
            emoji=meta["emoji"],
            default=(code == self.language),
        )
        for code in SELECTABLE_LANGUAGE_CODES
        for meta in (LANGUAGES[code],)
    ]
    select = discord.ui.Select(
        placeholder=language_text(self.language, "prompt"),
        min_values=1,
        max_values=1,
        options=options,
        row=0,
    )

    async def _select_language(interaction: discord.Interaction):
      if str(interaction.user.id) != self.uid:
        return await _localized_interaction_send(interaction, _view_locale(self), 
            language_text(self.language, "not_owner"), ephemeral=True
        )
      selected = normalize_language(interaction.data.get("values", ["en"])[0])
      await defer_interaction(interaction)
      async with self.cog._user_lock(self.uid):
        data = await asyncio.to_thread(self.cog._load_saves)
        player = self.cog._get_player(self.uid, data)
        player["language"] = selected
        await self.cog._save_data(data)
      # Community chat keeps a short per-player locale cache. Invalidate it
      # immediately so the very next message uses the newly saved language.
      community = None
      bot = getattr(self.cog, "bot", None)
      if bot is not None and callable(getattr(bot, "get_cog", None)):
        community = bot.get_cog("CommunityCog")
      if community is not None and callable(
          getattr(community, "invalidate_message_profile_context", None)
      ):
        community.invalidate_message_profile_context(int(self.uid))
      self.language = selected
      self._rebuild_select()
      embed = self.build_embed(
          confirmation=language_text(
              selected, "saved", language=LANGUAGES[selected]["native"]
          )
      )
      await _localized_original_edit(interaction, _view_locale(self), embed=embed, view=self)
      self.message = interaction.message

    select.callback = single_flight_callback(self, _select_language)
    self.add_item(select)

  def _rebuild_select(self):
    self.clear_items()
    options = [
        discord.SelectOption(
            label=meta["name"], value=code, description=meta["native"],
            emoji=meta["emoji"], default=(code == self.language),
        )
        for code in SELECTABLE_LANGUAGE_CODES
        for meta in (LANGUAGES[code],)
    ]
    select = discord.ui.Select(
        placeholder=language_text(self.language, "prompt"),
        min_values=1, max_values=1, options=options, row=0,
    )

    async def _select_language(interaction: discord.Interaction):
      if str(interaction.user.id) != self.uid:
        return await _localized_interaction_send(interaction, _view_locale(self), 
            language_text(self.language, "not_owner"), ephemeral=True
        )
      selected = normalize_language(interaction.data.get("values", ["en"])[0])
      await defer_interaction(interaction)
      async with self.cog._user_lock(self.uid):
        data = await asyncio.to_thread(self.cog._load_saves)
        player = self.cog._get_player(self.uid, data)
        player["language"] = selected
        await self.cog._save_data(data)
      # A rebuilt selector has its own callback; invalidate the chat locale
      # cache here too so repeated language changes take effect immediately.
      bot = getattr(self.cog, "bot", None)
      community = (
          bot.get_cog("CommunityCog")
          if bot is not None and callable(getattr(bot, "get_cog", None))
          else None
      )
      if community is not None and callable(
          getattr(community, "invalidate_message_profile_context", None)
      ):
        community.invalidate_message_profile_context(int(self.uid))
      self.language = selected
      self._rebuild_select()
      await _localized_original_edit(interaction, _view_locale(self), 
          embed=self.build_embed(confirmation=language_text(
              selected, "saved", language=LANGUAGES[selected]["native"]
          )),
          view=self,
      )

    select.callback = single_flight_callback(self, _select_language)
    self.add_item(select)

  def build_embed(self, confirmation: str | None = None) -> discord.Embed:
    current = LANGUAGES[self.language]
    description = language_text(self.language, "description")
    if confirmation:
      description += "\n\n" + confirmation
    embed = discord.Embed(
        title="✦ " + language_text(self.language, "title"),
        description=description,
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    embed.add_field(
        name=language_text(self.language, "current"),
        value=f"{current['emoji']} **{current['native']}**",
        inline=False,
    )
    embed.set_footer(text="ASTRIX • Language preference is saved per user")
    return embed


  async def on_timeout(self):
    await _disable_view_on_timeout(self)

class MuseumHubView(AstrixView):
  """Unified entry point for ASTRIX's existing interactive game screens."""

  MENU_OPTIONS = [
      ("profile", "Curator Profile", "🪪", "Your collection, stats and showcase"),
      ("index", "Multiverse Index", "📚", "Browse Characters, Armaments, ASTRIX Curios & Geodes"),
      ("collection", "My Collection", "🔓", "Owned entries and missing discoveries"),
      ("pull", "Summon", "🎲", "View rates, pity and summon options"),
      ("museum", "Museum", "🏛️", "Manage your exhibition and upgrades"),
      ("shop", "Astral Shop", "🛒", "Browse and manage shop items"),
      ("team", "Team Builder", "👥", "Arrange your active lineup and equipment"),
      ("geode", "Geode Stones", "💎", "Buy and crack Rough, Astral and Primordial stones"),
      ("achievements", "Achievements", "🏅", "Milestones and curator titles"),
  ]

  def __init__(self, cog, user_id: int | str, display_name: str = "Curator",
               language: str = "en"):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.display_name = display_name
    self.language = normalize_language(language)
    self.message = None
    self._rebuild_controls()

  async def on_timeout(self):
    await _disable_view_on_timeout(self)

  def _rebuild_controls(self):
    self.clear_items()
    self.language = normalize_language(getattr(self, "language", "en"))
    options = [
        discord.SelectOption(
            label=ui_text(self.language, label),
            value=key,
            emoji=emoji,
            description=ui_text(self.language, desc),
        )
        for key, label, emoji, desc in self.MENU_OPTIONS
    ]
    select = discord.ui.Select(
        placeholder=ui_text(self.language, "Choose an ASTRIX destination..."),
        min_values=1, max_values=1, options=options, row=0,
    )

    async def _open_destination(interaction: discord.Interaction):
      if str(interaction.user.id) != self.uid:
        return await _localized_interaction_send(interaction, _view_locale(self), 
            "Only the curator who opened this menu can use its navigation.",
            ephemeral=True,
        )
      await defer_interaction(interaction)
      try:
        await asyncio.to_thread(self.cog._sync_character_registry)
        data = await asyncio.to_thread(self.cog._load_saves)
        player = self.cog._get_player(self.uid, data)
        destination = interaction.data.get("values", [""])[0]
        target_view, embed, files = None, None, []

        if destination == "profile":
          total = max(1, len(getattr(self.cog, "artifact_pool", {})))
          completed = list(player.get("completed", []))
          embed = discord.Embed(
              title=f"✦ {interaction.user.display_name}  /  Curator Profile",
              description=(
                  f"**{player.get('equipped_title') or 'Unassigned'}**  •  "
                  f"Level {player.get('museum_lv', 1)} Curator\n"
                  "Your identity, active team and multiverse progress."
              ),
              color=discord.Color.from_rgb(*_ui.PRIMARY),
          )
          pool = getattr(self.cog, "artifact_pool", {}) or {}
          entries = []
          for name in completed:
            info = pool.get(name) or {}
            entries.append({
                "name": name, "game": info.get("game", "Unknown"),
                "rarity": info.get("rarity", "Common"),
                "section": info.get("section", "Entry"),
                "local_image": info.get("local_image"),
                "image_url": info.get("image_url"),
            })
          avatar_bytes = await _read_profile_avatar(interaction.user)
          target_view = CuratorProfileView(
              self.cog, self.uid, interaction.user, embed, entries, player,
              avatar_bytes=avatar_bytes,
          )
          embed, files = await asyncio.to_thread(target_view._build_tab_payload)

        elif destination == "index":
          index_logic = MuseumIndexView(
              self.cog, int(self.uid),
              language=player.get("language", "en"),
              phone_mode=is_phone_mode(player),
          )
          target_view = SectionedIndexView(index_logic)
          await target_view._render_async()
          embed, files = None, []

        elif destination == "collection":
          unlocked_chars = self.cog.get_unlocked_characters(player)
          unlocked_arms = self.cog.get_unlocked_armaments(player)
          owned = {
              re.sub(r"[^a-z0-9]", "", str(name).lower())
              for name in unlocked_chars + unlocked_arms
          }
          pool = getattr(self.cog, "artifact_pool", {}) or {}
          entries = []
          for item in getattr(self.cog, "index_entries", []):
            if not isinstance(item, dict) or not item.get("name"):
              continue
            name = str(item["name"]).strip()
            info = pool.get(name) or {}
            section = str(info.get("section") or item.get("section") or "Characters")
            entries.append({
                "name": name, "game": info.get("game") or item.get("game") or "HSR",
                "section": section,
                "rarity": info.get("rarity") or item.get("rarity") or "Common",
                "subtitle": item.get("subtitle") or f"{section} • {name}",
                "lore": item.get("lore") or "",
                "local_image": info.get("local_image") or item.get("local_image"),
                "image_url": info.get("image_url") or item.get("image_url"),
                "is_unlocked": re.sub(r"[^a-z0-9]", "", name.lower()) in owned,
            })
          unlock_logic = UnlockedCollectionView(
              self.cog, requester_id=self.uid, target_user=interaction.user,
              entries=entries, unlocked_chars=unlocked_chars,
              unlocked_arms=unlocked_arms, fragments=player.get("fragments") or {},
              language=player.get("language", "en"),
              phone_mode=is_phone_mode(player),
          )
          target_view = SectionedUnlockView(unlock_logic)
          await target_view._render_async()
          embed, files = None, []

        elif destination == "pull":
          target_view = PullBannerView(
              self.cog,
              user_id=int(self.uid),
              phone_mode=is_phone_mode(player),
              language=player.get("language", "en"),
          )
          embed, files = await asyncio.to_thread(target_view.build_payload)

        elif destination == "museum":
          museum_logic = MuseumView(
              self.cog, int(self.uid), player,
              display_name=interaction.user.display_name,
          )
          initial_payload = await asyncio.to_thread(
              museum_logic.build_payload, player
          )
          target_view = SectionedMuseumView(
              self.cog, int(self.uid), player,
              display_name=interaction.user.display_name,
              initial_payload=initial_payload,
          )
          embed, files = None, []

        elif destination == "shop":
          target_view = MuseumShopView(self.cog, int(self.uid), player)
          embed = target_view.build_embed(refresh=False)

        elif destination == "team":
          target_view = SectionedTeamView(
              self.cog, int(self.uid), player,
              display_name=interaction.user.display_name,
          )
          await target_view._render_async()
          embed, files = None, []

        elif destination == "geode":
          target_view = GeodeSectionView(
              self.cog, int(self.uid), player, data=data
          )
          embed, files = None, []

        elif destination == "achievements":
          target_view = TitleCatalogView(
              self.cog, int(self.uid), player,
              phone_mode=is_phone_mode(player),
          )
          embed = target_view.build_embed()

        if target_view is None:
          raise ValueError("Unknown ASTRIX destination")
        locale = normalize_language(player.get("language", "en"))
        if isinstance(target_view, discord.ui.LayoutView):
          localize_view(target_view, locale)
          layout_files = getattr(target_view, "banner_files", None) or []
          if isinstance(target_view, _SectionedCatalogView) and target_view.kind == "index":
            # LayoutView does not render an unattached PNG just because it is
            # included in the message attachments. Send the Stitch artwork as
            # a companion ephemeral message and keep its handle for pagination.
            sent_message = await interaction.followup.send(
                view=target_view, ephemeral=True, wait=True
            )
            target_view.message = sent_message
            if layout_files:
              target_view.image_message = await interaction.followup.send(
                  file=layout_files[0], ephemeral=True, wait=True
              )
            return
          sent_message = await interaction.followup.send(
              view=target_view, files=layout_files, ephemeral=True, wait=True
          )
          target_view.message = sent_message
          return
        if embed is None:
          raise ValueError("The selected ASTRIX destination did not render.")
        # Apply the requester's saved locale to every Museum destination,
        # including embeds and interactive component labels/options.
        locale = normalize_language(player.get("language", "en"))
        if isinstance(embed, list):
          embed = [localize_embed(item, locale) for item in embed]
        else:
          embed = localize_embed(embed, locale)
        localize_view(target_view, locale)
        async def _send_fresh_screen():
          # The original menu can disappear (for example, an old ephemeral
          # response). Keep the selected destination usable by sending a new
          # screen instead of returning a dead-end NotFound message.
          payload = {
              "content": None,
              "files": files,
              "view": target_view,
              "ephemeral": True,
          }
          if isinstance(embed, list):
            payload["embeds"] = embed
          else:
            payload["embed"] = embed
          sent_message = await _localized_followup_send(interaction, _view_locale(self), **payload)
          target_view.message = sent_message

        source_message = interaction.message
        if source_message is None:
          await _send_fresh_screen()
        else:
          try:
            if isinstance(embed, list):
              await _localized_message_edit(source_message, _view_locale(self), 
                  content=None, embeds=embed, attachments=files, view=target_view
              )
            else:
              await _localized_message_edit(source_message, _view_locale(self), 
                  content=None, embed=embed, attachments=files, view=target_view
              )
            target_view.message = source_message
          except discord.NotFound:
            await _send_fresh_screen()
      except Exception as exc:
        await _localized_followup_send(interaction, _view_locale(self), 
            ui_text(self.language, "Could not open that ASTRIX screen. Run a menu again and choose another section."),
            ephemeral=True,
        )

    select.callback = single_flight_callback(self, _open_destination)
    self.add_item(select)

    language_btn = discord.ui.Button(
        label=language_text(self.language, "button"), emoji="🌐",
        style=discord.ButtonStyle.secondary, row=1,
    )

    async def _open_language_settings(interaction: discord.Interaction):
      if str(interaction.user.id) != self.uid:
        return await _localized_interaction_send(interaction, _view_locale(self), 
            "Only the curator who opened this menu can change their language.",
            ephemeral=True,
        )
      await defer_interaction(interaction, ephemeral=True, thinking=True)
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.uid, data)
      language_view = LanguageSettingsView(
          self.cog, self.uid, player.get("language", "en")
      )
      await _localized_interaction_send(interaction, _view_locale(self), 
          embed=language_view.build_embed(), view=language_view, ephemeral=True
      )

    language_btn.callback = single_flight_callback(self, _open_language_settings)
    self.add_item(language_btn)

  def build_home_embed(self, player: dict) -> discord.Embed:
    total = max(1, len(getattr(self.cog, "artifact_pool", {})))
    completed = len(player.get("completed", []))
    shard_key = self.cog._shard_key() if hasattr(self.cog, "_shard_key") else "shards"
    self.language = normalize_language(player.get("language", "en"))
    embed = discord.Embed(
        title=ui_text(self.language, "✦ ASTRIX • MULTIVERSE CONTROL CENTER"),
        description=(
            f"Welcome back, **{self.display_name}**.\n"
            "Choose a destination from the menu below to open its interactive panel."
        ),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    embed.add_field(
        name="💠 Your Resources",
        value=ui_text(self.language, f"**{int(player.get('coins', 0)):,}** Coins\n**{int(player.get(shard_key, 0)):,}** Astral Shards"),
        inline=True,
    )
    embed.add_field(
        name="📚 Collection Progress",
        value=f"**{completed}/{total}** restored • **{completed / total * 100:.1f}%**",
        inline=True,
    )
    embed.add_field(
        name="🏛️ Progression",
        value=f"Museum **Lv.{player.get('museum_lv', 1)}**\nAchievements **{len(player.get('achievements', []))}**",
        inline=True,
    )
    embed.set_footer(text=ui_text(self.language, "ASTRIX • One menu for your entire Multiverse journey"))
    return localize_embed(embed, self.language)


class TitleCatalogView(AstrixView):
  """Complete achievement, AP shop and seasonal title catalog with equip controls."""

  PER_PAGE = 4

  def __init__(self, cog, user_id: int, player: dict, phone_mode: bool = False):
    super().__init__(timeout=43200)
    self.cog = cog
    self.uid = str(user_id)
    self.player = dict(player or {})
    self.language = normalize_language(self.player.get("language"))
    self.phone_mode = bool(phone_mode)
    self.per_page = 3 if self.phone_mode else self.PER_PAGE
    self.page = 0
    self.catalog = [dict(item) for item in ACHIEVEMENTS]
    known = {str(item.get("title") or "").casefold() for item in self.catalog}
    # AP shop titles (including the season-limited cosmetic) must be visible
    # even before a player buys or unlocks them.
    for cosmetic_id, cosmetic in COSMETIC_CATALOG.items():
      if cosmetic.get("kind") != "title":
        continue
      title = str(cosmetic.get("value") or cosmetic.get("name") or "").strip()
      if not title or title.casefold() in known:
        continue
      self.catalog.append({
          "id": "cosmetic:" + cosmetic_id,
          "name": title,
          "title": title,
          "desc": (
              f"Reach {int(cosmetic.get('season_score_required') or 0):,} season points and "
              f"purchase for {int(cosmetic.get('cost') or 0):,} AP during the active season."
              if cosmetic.get("seasonal") else
              f"Purchase from the Astral Arcade AP shop for {int(cosmetic.get('cost') or 0):,} AP."
          ),
          "description": cosmetic.get("description") or "",
          "buff_text": "Cosmetic title · no gameplay buff",
          "cosmetic_id": cosmetic_id,
          "seasonal": bool(cosmetic.get("seasonal")),
      })
      known.add(title.casefold())
    # Seasonal point milestones grant titles independently of the AP shop.
    for milestone in SEASON_MILESTONES:
      if milestone.get("kind") != "title":
        continue
      title = str(milestone.get("value") or "").strip()
      if not title or title.casefold() in known:
        continue
      self.catalog.append({
          "id": "season:" + str(milestone.get("id") or title.casefold()),
          "name": title,
          "title": title,
          "desc": f"Reach {int(milestone.get('points') or 0):,} points in an Astral Arcade season and claim the milestone.",
          "buff_text": "Cosmetic title · no gameplay buff",
      })
      known.add(title.casefold())
    # Retain legacy or migrated player titles that no longer have a catalog
    # definition so an already-owned/equipped title never disappears.
    legacy_titles = list(self.player.get("astral_arcade_titles") or [])
    if self.player.get("equipped_title"):
      legacy_titles.append(self.player.get("equipped_title"))
    for title in legacy_titles:
      if isinstance(title, str) and title.strip() and title.casefold() not in known:
        self.catalog.append({
            "id": "legacy:" + title.strip().casefold(),
            "name": title.strip(),
            "title": title.strip(),
            "desc": "Previously earned or equipped Title retained from player data.",
            "buff_text": "Cosmetic title · no gameplay buff",
        })
        known.add(title.casefold())
    self.unlocked_ids = set(self.player.get("achievements") or [])
    self.extra_titles = {
        str(value).casefold() for value in (self.player.get("astral_arcade_titles") or [])
        if isinstance(value, str)
    }
    self.equipped = str(self.player.get("equipped_title") or "")
    self._rebuild()

  @staticmethod
  def _current_season_id():
    return season_for_week(datetime.now(timezone.utc).strftime("%G-W%V"))

  def _is_owned(self, item):
    if item.get("id") in self.unlocked_ids:
      return True
    title = str(item.get("title") or "").casefold()
    if title in self.extra_titles or title == self.equipped.casefold():
      return True
    cosmetic_id = item.get("cosmetic_id")
    if cosmetic_id and item.get("seasonal"):
      seasonal = self.player.get("astral_arcade_seasonal_cosmetics")
      season_items = seasonal.get(self._current_season_id(), []) if isinstance(seasonal, dict) else []
      return cosmetic_id in season_items
    return False

  def _rebuild(self):
    self.clear_items()
    total_pages = max(1, (len(self.catalog) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = self.catalog[start:start + self.per_page]
    nav = discord.ui.Button(label="◀", style=discord.ButtonStyle.secondary,
                            row=0, disabled=self.page == 0)
    nav._astrix_icon_only = True
    async def previous(interaction):
      if not await self._check_owner(interaction): return
      self.page -= 1
      self._rebuild()
      await _localized_response_edit(interaction, self.language, embed=self.build_embed(), view=self)
    nav.callback = single_flight_callback(self, previous)
    self.add_item(nav)
    nxt = discord.ui.Button(label="▶", style=discord.ButtonStyle.primary,
                            row=0, disabled=self.page >= total_pages - 1)
    nxt._astrix_icon_only = True
    async def next_page(interaction):
      if not await self._check_owner(interaction): return
      self.page += 1
      self._rebuild()
      await _localized_response_edit(interaction, self.language, embed=self.build_embed(), view=self)
    nxt.callback = single_flight_callback(self, next_page)
    self.add_item(nxt)
    for offset, item in enumerate(chunk, start=1):
      owned = self._is_owned(item)
      title = str(item.get("title") or item.get("name") or "Unknown")
      if not owned:
        continue
      is_equipped = title.casefold() == self.equipped.casefold()
      button = discord.ui.Button(
          label=ui_text(self.language, "Unequip" if is_equipped else f"Equip · {title}")[:80],
          style=discord.ButtonStyle.success if is_equipped else discord.ButtonStyle.primary,
          row=min(4, offset),
          disabled=is_equipped and not self.equipped,
      )
      async def toggle(interaction, selected=title, active=is_equipped):
        if not await self._check_owner(interaction): return
        if not interaction_is_done(interaction):
          await defer_interaction(interaction)
        async with self.cog._user_lock(interaction.user.id):
          data = await asyncio.to_thread(self.cog._load_saves)
          player = self.cog._get_player(str(interaction.user.id), data)
          owned_titles = {
              item.get("title")
              for item in ACHIEVEMENTS
              if item.get("id") in (player.get("achievements") or [])
          }
          owned_titles.update(
              value for value in (player.get("astral_arcade_titles") or [])
              if isinstance(value, str)
          )
          if player.get("equipped_title"):
            owned_titles.add(str(player.get("equipped_title")))
          active_season = self._current_season_id()
          seasonal = player.get("astral_arcade_seasonal_cosmetics")
          seasonal_owned = seasonal.get(active_season, []) if isinstance(seasonal, dict) else []
          seasonal_title_items = {
              cosmetic_id: cosmetic for cosmetic_id, cosmetic in COSMETIC_CATALOG.items()
              if cosmetic.get("kind") == "title" and cosmetic.get("seasonal")
              and cosmetic_id in seasonal_owned
          }
          owned_titles.update(str(item.get("value")) for item in seasonal_title_items.values())
          match = next((value for value in owned_titles
                        if isinstance(value, str) and value.casefold() == selected.casefold()), None)
          if match is None:
            return await _localized_followup_send(interaction, self.language,
                "That Title is no longer unlocked.", ephemeral=True)
          currently_equipped = str(player.get("equipped_title") or "")
          selected_item = next((entry for entry in self.catalog
                                if str(entry.get("title") or "").casefold() == match.casefold()), {})
          cosmetic_id = selected_item.get("cosmetic_id")
          if currently_equipped.casefold() == match.casefold():
            if cosmetic_id and selected_item.get("seasonal"):
              unequip_cosmetic(player, "title")
            else:
              player["equipped_title"] = None
          elif cosmetic_id:
            result = equip_cosmetic(player, cosmetic_id)
            if not result.get("ok"):
              return await _localized_followup_send(interaction, self.language,
                  "That Title is no longer unlocked.", ephemeral=True)
          else:
            # Clear stale seasonal bookkeeping before equipping a permanent title.
            if player.get("astral_arcade_seasonal_equipped_title"):
              unequip_cosmetic(player, "title")
            player["equipped_title"] = match
          await self.cog._save_data(data)
          self.player = dict(player)
          self.equipped = str(player.get("equipped_title") or "")
          self.unlocked_ids = set(player.get("achievements") or [])
          self.extra_titles = {str(value).casefold() for value in (player.get("astral_arcade_titles") or [])}
          self._rebuild()
          await _localized_original_edit(interaction, self.language, embed=self.build_embed(), view=self)
      button.callback = single_flight_callback(self, toggle)
      self.add_item(button)

  async def _check_owner(self, interaction):
    if str(interaction.user.id) != self.uid:
      await _localized_interaction_send(interaction, self.language,
          "Only the curator who opened this Title catalog can use it.", ephemeral=True)
      return False
    return True

  def build_embed(self):
    total = len(self.catalog)
    owned = sum(1 for item in self.catalog if self._is_owned(item))
    total_pages = max(1, (total + self.per_page - 1) // self.per_page)
    description = (
        f"**{owned} / {total} Titles unlocked**\n"
        f"Equipped: **{self.equipped or 'None'}**\n"
        "All achievement, AP shop, and seasonal Titles are listed, including locked rewards. "
        "Unlock conditions and effects are shown below."
    )
    embed = discord.Embed(
        title=ui_text(self.language, "✦ ASTRIX  /  TITLE ARCHIVE"),
        description=ui_text(self.language, description),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    start = self.page * self.per_page
    for item in self.catalog[start:start + self.per_page]:
      title = str(item.get("title") or item.get("name") or "Unknown")
      is_owned = self._is_owned(item)
      status = "EQUIPPED" if title.casefold() == self.equipped.casefold() else ("UNLOCKED" if is_owned else "LOCKED")
      status_label = ui_text(self.language, status)
      bonus = ui_text(self.language, item.get("buff_text") or "Cosmetic title · no gameplay buff")
      condition_label = ui_text(self.language, "Unlock condition:")
      effect_label = ui_text(self.language, "Effect:")
      condition = ui_text(self.language, item.get("desc") or "See achievement details.")
      embed.add_field(
          name=f"{'✦' if is_owned else '◇'} {title} · {status_label}",
          value=f"**{condition_label}** {condition}\n**{effect_label}** {bonus}",
          inline=False,
      )
    embed.set_footer(text=ui_text(
        self.language,
        f"ASTRIX TITLE ARCHIVE · PAGE {self.page + 1}/{total_pages} · Equip or unequip with the buttons",
    ))
    return localize_embed(embed, self.language)

  async def on_timeout(self):
    await _disable_view_on_timeout(self)
