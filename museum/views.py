import asyncio
from datetime import datetime, timedelta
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
from museum.config import (
    ACHIEVEMENTS,
    GEODE_STONES,
    PULL_CONFIG,
    SHOP_ITEMS,
    TIER_CONFIG,
    TIER_ORDER,
)
from museum.catalog import get_canonical_character_rarity
from PIL import Image, ImageDraw, ImageOps
from museum import ui_assets as _ui
from museum.ui_assets import render_panel_image

def _panel_discord_file(kind: str, headline: str, subtitle: str, metrics: list[str], width: int = 960, filename: str | None = None) -> tuple[discord.File, bytes]:
  image = render_panel_image(kind, headline, subtitle, metrics, width=width)
  buffer = io.BytesIO()
  image.save(buffer, format="PNG", compress_level=3)
  payload = buffer.getvalue()
  return discord.File(io.BytesIO(payload), filename=filename or f"astrix_{kind}.png"), payload


GITHUB_OWNER_REPO = "chillchill1825-png/ASTRIX"
GITHUB_BRANCH = "main"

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

_REMOTE_IMG_BYTES_CACHE: dict[str, bytes] = {}
_REMOTE_IMG_FAIL_CACHE: dict[str, float] = {}
_REMOTE_IMG_FAIL_TTL = 120.0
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
    with urlopen(req, timeout=0.5) as resp:
      if resp.status == 200:
        data = resp.read()
        if data:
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
        return src.convert("RGB")
    except Exception:
      pass

  img_url = entry.get("image_url")
  if isinstance(img_url, str) and img_url.startswith(("http://", "https://")):
    raw = _fetch_remote_bytes(img_url)
    if raw:
      try:
        with Image.open(io.BytesIO(raw)) as src:
          return src.convert("RGB")
      except Exception:
        pass
  return None


def _draw_corner_brackets(
    draw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    color,
    length: int = 18,
    width: int = 3,
):
  draw.line([(x0, y0), (x0 + length, y0)], fill=color, width=width)
  draw.line([(x0, y0), (x0, y0 + length)], fill=color, width=width)
  draw.line([(x1 - length, y0), (x1, y0)], fill=color, width=width)
  draw.line([(x1, y0), (x1, y0 + length)], fill=color, width=width)
  draw.line([(x0, y1 - length), (x0, y1)], fill=color, width=width)
  draw.line([(x0, y1), (x0 + length, y1)], fill=color, width=width)
  draw.line([(x1 - length, y1), (x1, y1)], fill=color, width=width)
  draw.line([(x1, y1 - length), (x1, y1)], fill=color, width=width)


def _render_clean_team_banner(banner_entries: list[dict]) -> bytes:
  card_w, card_h = 340, 420
  gap = 20
  pad_x, pad_y = 20, 18
  total_w = pad_x * 2 + card_w * 4 + gap * 3
  total_h = pad_y * 2 + card_h

  # ASTRIX Discord UI System tokens.
  bg_color = (*_ui.SURFACE, 255)
  panel_color = (*_ui.SURFACE_CARD, 255)
  inner_frame_bg = (*_ui.SURFACE_SLOT, 255)
  empty_panel_color = (*_ui.SURFACE_LOW, 255)
  accent_selected = (*_ui.PRIMARY, 255)
  text_primary = (*_ui.ON_SURFACE, 255)
  text_secondary = (*_ui.ON_MUTED, 255)
  text_muted = (*_ui.ON_SUBTLE, 255)

  canvas = Image.new("RGBA", (total_w, total_h), bg_color)
  draw = ImageDraw.Draw(canvas)

  # Faint dot grid and a gradient accent line, as in the design.
  for gx in range(10, total_w, 20):
    for gy in range(10, total_h, 20):
      draw.point((gx, gy), fill=(*_ui.SECONDARY, 30))
  for gx in range(total_w):
    top = _ui._gradient_color(
        (_ui.SECONDARY, _ui.PRIMARY, _ui.SECONDARY), gx / max(1, total_w - 1)
    )
    draw.line([(gx, 0), (gx, 3)], fill=(*top, 220))

  f_title = _load_pil_font(22, bold=True)
  f_sub = _load_pil_font(15, bold=True, mono=True)
  f_body = _load_pil_font(15, bold=False)
  f_plus = _load_pil_font(62, bold=True)

  rarity_colors = {
      "Mythic": (*_ui.RARITY_MYTHIC, 255),
      "Legendary": (*_ui.RARITY_LEGENDARY, 255),
      "Epic": (*_ui.RARITY_EPIC, 255),
      "Rare": (*_ui.RARITY_RARE, 255),
      "Uncommon": (*_ui.STATUS_OK, 255),
      "Common": (*_ui.ON_MUTED, 255),
  }

  for idx in range(4):
    entry = banner_entries[idx] if idx < len(banner_entries) else {"empty": True}
    x0 = pad_x + idx * (card_w + gap)
    y0 = pad_y
    x1 = x0 + card_w
    y1 = y0 + card_h

    is_empty = bool(entry.get("empty"))
    is_selected = bool(entry.get("selected"))
    rarity = entry.get("rarity", "Common")
    frame_color = (
        accent_selected
        if is_selected
        else rarity_colors.get(rarity, rarity_colors["Common"])
    )

    draw.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=16,
        fill=empty_panel_color if is_empty else panel_color,
        outline=frame_color,
        width=4 if is_selected else 2,
    )

    if is_empty:
      inset = 16
      _draw_corner_brackets(
          draw,
          x0 + inset,
          y0 + inset,
          x1 - inset,
          y1 - inset,
          accent_selected if is_selected else (*_ui.OUTLINE, 255),
          length=20,
          width=3 if is_selected else 2,
      )
      plus_txt = "+"
      slot_txt = f"SLOT {idx + 1}"
      p_box = draw.textbbox((0, 0), plus_txt, font=f_plus)
      s_box = draw.textbbox((0, 0), slot_txt, font=f_sub)
      center_y = y0 + card_h // 2
      draw.text(
          (x0 + (card_w - (p_box[2] - p_box[0])) // 2, center_y - 54),
          plus_txt,
          fill=accent_selected if is_selected else text_primary,
          font=f_plus,
      )
      draw.text(
          (x0 + (card_w - (s_box[2] - s_box[0])) // 2, center_y + 22),
          slot_txt,
          fill=accent_selected if is_selected else text_muted,
          font=f_sub,
      )
      continue

    art_pad = 10
    art_x0 = x0 + art_pad
    art_y0 = y0 + art_pad
    art_w = card_w - art_pad * 2
    art_h = 334

    draw.rounded_rectangle(
        [art_x0, art_y0, art_x0 + art_w, art_y0 + art_h],
        radius=12,
        fill=inner_frame_bg,
        outline=frame_color,
        width=2,
    )

    art_placed = False
    rgb_src = _open_entry_art(entry)
    if rgb_src is not None:
      try:
        inner_pad = 3
        iw = art_w - inner_pad * 2
        ih = art_h - inner_pad * 2
        fitted = ImageOps.fit(
            rgb_src,
            (iw, ih),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.15),
        )
        mask = Image.new("L", (iw, ih), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            [0, 0, iw, ih], radius=10, fill=255
        )
        canvas.paste(fitted, (art_x0 + inner_pad, art_y0 + inner_pad), mask)
        art_placed = True
      except Exception:
        art_placed = False
      finally:
        rgb_src.close()

    if not art_placed:
      draw.rounded_rectangle(
          [art_x0 + 3, art_y0 + 3, art_x0 + art_w - 3, art_y0 + art_h - 3],
          radius=10,
          fill=(*_ui.SURFACE_ELEVATED, 255),
      )

    _draw_corner_brackets(
        draw,
        art_x0 + 6,
        art_y0 + 6,
        art_x0 + art_w - 6,
        art_y0 + art_h - 6,
        frame_color,
        length=14,
        width=2,
    )

    cur_y = art_y0 + art_h + 9
    max_txt_w = card_w - 24

    for nl in _wrap_text_to_width(
        draw, entry.get("name", ""), f_title, max_txt_w, max_lines=1
    ):
      draw.text((x0 + 12, cur_y), nl, fill=text_primary, font=f_title)
      cur_y += 26

    ab_desc = (entry.get("ability_desc") or "").strip()
    if ab_desc:
      rem_h = max(0, (y1 - 8) - cur_y)
      max_desc_lines = max(1, min(2, rem_h // 18))
      for dl in _wrap_text_to_width(
          draw, ab_desc, f_body, max_txt_w, max_lines=max_desc_lines
      ):
        draw.text((x0 + 12, cur_y), dl, fill=text_secondary, font=f_body)
        cur_y += 18

  out = io.BytesIO()
  canvas.convert("RGB").save(out, format="PNG", compress_level=1)
  return out.getvalue()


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
          "lore": f"Auto-indexed {detected_game} character from local media.",
          "local_image": full_path,
          "image_url": (
              f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}/"
              f"{low_path}"
          ),
      })
  return entries


if "_find_image_file_by_stems" not in globals():

  def _find_image_file_by_stems(name: str, game: str = "HSR") -> str | None:
    slug = re.sub(r"[^a-z0-9]", "", (name or "").lower())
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
        if stem == slug or (slug and slug in stem):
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

  def render_team_banner(banner_entries: list[dict], max_slots: int = 4) -> bytes:
    return _render_clean_team_banner((banner_entries or [])[:max_slots])


class PullBannerView(discord.ui.View):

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
      **kwargs,
  ):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = str(user_id)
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
    self.per_page = 4
    self.cursor = 0
    self.show_detail = False
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if self.uid and self.uid != "0" and str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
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
    ordered_tiers = [t for t in TIER_ORDER if t in weights_map] + [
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
        parts.append(f"{tier_name}: **{cur}/{cap}**")
    soft = cfg.get("soft_pity") or {}
    soft_note = (
        f"\nSoft pity: {soft.get('tier', 'Mythic')} tăng +{soft.get('step', 1):g}%"
        f" mỗi pull từ pull {soft.get('start')}"
        if soft.get("start")
        else ""
    )
    return (
        "Pity: " + " • ".join(parts) + soft_note
        if parts
        else f"Pity: **{0}/{self.PITY_CAP}**"
    )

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
      seg.append(f"{em} {t_name} (`{self._format_rate_pct(pct)}`): **{cnt}**")
    return "Rates: " + " • ".join(seg)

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
    raw_base = (
        (getattr(self.cog, "github_raw", "") or "").strip().rstrip("/")
        if self.cog
        else ""
    )
    if not raw_base:
      raw_base = (
          f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}"
      )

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
      sec = str(info.get("section") or "").lower()
      loc = info.get("local_image") or _find_image_file_by_stems(name, game)
      img_url = info.get("image_url")
      if not img_url and name:
        slug = re.sub(r"[^a-z0-9]", "", name.lower())
        folder = (
            "images/hsr/lightcone"
            if (game.lower() == "hsr" and ("cone" in sec or "weapon" in sec))
            else f"images/{game.lower()}/character"
        )
        img_url = f"{raw_base}/{folder}/{quote(f'{slug}.png')}"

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
          items, key=lambda e: self._rarity_rank(e.get("rarity", "Common"))
      )
    return items

  async def _do_pull_count(self, interaction: discord.Interaction, count: int):
    if not await self._check_owner(interaction):
      return
    if not self.cog or not hasattr(self.cog, "run_pull_action"):
      return await interaction.response.send_message(
          "❌ Pull handler unavailable.", ephemeral=True
      )
    res = await self.cog.run_pull_action(
        self.uid,
        count=count,
        currency=self.currency,
        channel=interaction.channel,
    )
    if res.get("error"):
      return await interaction.response.send_message(
          res["error"], ephemeral=True
      )
    if not interaction.response.is_done():
      await interaction.response.defer()
    self.results = list(res.get("entries") or res.get("results") or [])
    self.description = str(res.get("summary") or "")
    self.page = 0
    self.cursor = 0
    self._rebuild_controls()
    emb, fls = await asyncio.to_thread(self.build_payload)
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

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
              label=f"Currency: {c_label}"[:100],
              value=c_key,
              emoji=c_emoji,
              description=f"x1 costs {c_single:,} {c_label}"[:100],
              default=(self.currency == c_key),
          )
      )
    cur_select = discord.ui.Select(
        placeholder="Choose Roll Currency...",
        options=cur_options,
        row=0,
    )

    async def _on_currency(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.currency = interaction.data["values"][0]
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    cur_select.callback = _on_currency
    self.add_item(cur_select)

    games = self._available_games(all_items)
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
        placeholder="Filter by Game...",
        options=game_options[:25],
        row=1,
    )

    async def _on_game(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.game_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    game_select.callback = _on_game
    self.add_item(game_select)

    tier_rates = dict(self._get_tier_rates())
    tier_options = []
    for t_name in self.TIER_FILTERS:
      em = "🌈" if t_name == "All" else TIER_CONFIG[t_name]["emoji"]
      rate_desc = (
          "Show all tiers (High -> Low)"
          if t_name == "All"
          else f"Rate: {self._format_rate_pct(tier_rates.get(t_name, 0.0))}"
      )
      tier_options.append(
          discord.SelectOption(
              label=(
                  f"Tier: {t_name}"
                  if t_name != "All"
                  else "Tier: All (High -> Low)"
              ),
              value=t_name,
              emoji=em,
              description=rate_desc[:100],
              default=(self.tier_filter == t_name),
          )
      )
    tier_select = discord.ui.Select(
        placeholder="Filter by Tier...",
        options=tier_options,
        row=2,
    )

    async def _on_tier(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.tier_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    tier_select.callback = _on_tier
    self.add_item(tier_select)

    if chunk:
      entry_options = []
      for idx, it in enumerate(chunk):
        r = it.get("rarity", "Common")
        em = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]
        tag_txt = f" • {it['tag']}" if it.get("tag") else ""
        entry_options.append(
            discord.SelectOption(
                label=it.get("name", f"Item {idx + 1}")[:100],
                value=str(idx),
                emoji=em,
                description=f"[{it.get('game', 'HSR')}] {r}{tag_txt}"[:100],
                default=(idx == self.cursor),
            )
        )
      entry_select = discord.ui.Select(
          placeholder="Select an item to view detail...",
          options=entry_options,
          row=3,
      )

      async def _on_entry(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        if not interaction.response.is_done():
          await interaction.response.defer()
        self.cursor = int(interaction.data["values"][0])
        self.show_detail = True
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await interaction.message.edit(embed=emb, attachments=fls, view=self)

      entry_select.callback = _on_entry
      self.add_item(entry_select)

    c_short = self._currency_short()
    b1 = discord.ui.Button(
        label=f"x1 ({self._pack_cost(1):,} {c_short})"[:80],
        emoji="🎲",
        style=discord.ButtonStyle.success,
        row=4,
    )
    b10 = discord.ui.Button(
        label=f"x10 ({self._pack_cost(10):,} {c_short})"[:80],
        emoji="✨",
        style=discord.ButtonStyle.success,
        row=4,
    )
    b50 = discord.ui.Button(
        label=f"x50 ({self._pack_cost(50):,} {c_short})"[:80],
        emoji="🌟",
        style=discord.ButtonStyle.primary,
        row=4,
    )
    prev_btn = discord.ui.Button(
        label="Prev",
        emoji="◀️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page <= 0),
        row=4,
    )
    next_btn = discord.ui.Button(
        label="Next",
        emoji="▶️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page >= total_pages - 1),
        row=4,
    )

    async def _on_p1(interaction: discord.Interaction):
      await self._do_pull_count(interaction, 1)

    async def _on_p10(interaction: discord.Interaction):
      await self._do_pull_count(interaction, 10)

    async def _on_p50(interaction: discord.Interaction):
      await self._do_pull_count(interaction, 50)

    async def _on_prev(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.page = max(0, self.page - 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_next(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.page = min(total_pages - 1, self.page + 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    b1.callback = _on_p1
    b10.callback = _on_p10
    b50.callback = _on_p50
    prev_btn.callback = _on_prev
    next_btn.callback = _on_next
    for b in (b1, b10, b50, prev_btn, next_btn):
      self.add_item(b)

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    all_items = self._normalized_entries()
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    filters_txt = [self._currency_label()]
    if self.game_filter != "All":
      filters_txt.append(self.game_filter)
    if self.tier_filter != "All":
      filters_txt.append(self.tier_filter)
    else:
      filters_txt.append("Rarity: highest first")

    rate_lines = []
    for tier_name, pct in self._get_tier_rates():
      emoji = TIER_CONFIG.get(tier_name, {}).get("emoji", "•")
      count = sum(1 for entry in all_items if str(entry.get("rarity", "Common")) == tier_name)
      rate_lines.append(f"{emoji} **{tier_name}**  {self._format_rate_pct(pct)}  ·  {count} in pool")

    description = (self.description.strip() + "\n\n") if self.description.strip() else ""
    description += (
        f"Choose a summon pack below. Your view shows **{len(chunk)}** of **{len(items)}** results.\n"
        f"**Active filters:** {'  ·  '.join(filters_txt)}\n"
        f"**Page:** {self.page + 1} / {total_pages}"
    )
    embed = discord.Embed(
        title="ASTRIX  /  ASTRAL SUMMON",
        description=description,
        color=discord.Color.from_rgb(157, 126, 255),
    )
    embed.add_field(name="Pity Tracker", value=self._build_pity_line()[:1024], inline=False)
    embed.add_field(
        name="Summon Rates  /  Pool",
        value="\n".join(rate_lines)[:1024] if rate_lines else "No rate data available.",
        inline=True,
    )
    embed.add_field(
        name="Pool Size",
        value=f"**{len(all_items):,}** entries\n**{len(items):,}** match current filters",
        inline=True,
    )

    if chunk:
      page_lines = []
      for index, item in enumerate(chunk):
        rarity = str(item.get("rarity") or "Common")
        emoji = TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["emoji"]
        selected = "▸ " if self.show_detail and index == self.cursor else ""
        tag = f"  ·  {item['tag']}" if item.get("tag") else ""
        page_lines.append(
            f"{selected}{index + 1:02d}  {emoji} **{item.get('name', 'Unknown')}**"
            f"  {item.get('game', 'HSR')}  ·  {rarity}{tag}"
        )
      embed.add_field(
          name=f"Summon Results  /  {start + 1}–{start + len(chunk)}",
          value="\n".join(page_lines)[:1024],
          inline=False,
      )
    else:
      embed.add_field(
          name="No matching entries",
          value="Change the game or rarity filter to view more results.",
          inline=False,
      )

    panel_file, _ = _panel_discord_file(
        "pull",
        "ASTRAL SUMMON  /  RESULTS",
        "SUMMON  •  DISCOVER  •  COMPLETE YOUR COLLECTION",
        [
            f"POOL  {len(all_items):,}",
            f"RESULTS  {len(items):,}",
            f"CURRENCY  {self._currency_short().upper()}",
            f"PAGE  {self.page + 1}/{total_pages}",
        ],
        width=1200,
        filename="astrix_astral_summon.png",
    )
    files: list[discord.File] = [panel_file]
    embed.set_image(url="attachment://astrix_astral_summon.png")

    if self.show_detail and chunk:
      current = chunk[self.cursor]
      tag_line = f"\n**Status:** {current['tag']}" if current.get("tag") else ""
      section_line = f"\n**Section:** {current['section']}" if current.get("section") else ""
      embed.add_field(
          name=f"Selected Discovery  /  {current.get('name', 'Unknown')}",
          value=(
              f"**Game:** {current.get('game', 'HSR')}  ·  "
              f"**Rarity:** **{current.get('rarity', 'Common')}**"
              f"{section_line}{tag_line}"
          ),
          inline=False,
      )
      local_image = current.get("local_image")
      if local_image and os.path.isfile(local_image):
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", os.path.basename(local_image))
        files.append(discord.File(local_image, filename=safe_name))
        embed.set_thumbnail(url=f"attachment://{safe_name}")
      elif current.get("image_url"):
        embed.set_thumbnail(url=current["image_url"])

    embed.set_footer(text="ASTRIX  •  Your next discovery is one summon away")
    return embed, files


class _MuseumSearchModal(discord.ui.Modal, title="Search your exhibition"):
  query = discord.ui.TextInput(
      label="Entry name",
      placeholder="Search characters, weapons or relics...",
      required=False,
      max_length=80,
  )

  def __init__(self, view):
    super().__init__()
    self.gallery_view = view

  async def on_submit(self, interaction: discord.Interaction):
    view = self.gallery_view
    if not await view._check_owner(interaction):
      return
    view.search_query = str(self.query.value or "").strip()
    view.page = 0
    view._rebuild_controls()
    embed, files = view.build_payload()
    await interaction.response.edit_message(embed=embed, attachments=files, view=view)


class MuseumView(discord.ui.View):
  """Searchable four-card gallery of the curator's restored collection."""

  PER_PAGE = 4

  def __init__(self, cog, user_id: int, player: dict, display_name: str = "Curator"):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.display_name = display_name
    self.page = 0
    self.search_query = ""
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a museum` yourself to manage your own exhibition.",
          ephemeral=True,
      )
      return False
    return True

  def _get_displayed(self, player: dict | None = None) -> list[str]:
    p = player or self.player
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    # Browse the full restored gallery; displayed entries are visually highlighted.
    source = p.get("completed") or p.get("displayed") or []
    names = [x for x in source if isinstance(x, str) and x in pool]
    query = self.search_query.casefold()
    if query:
      names = [name for name in names if query in name.casefold()]
    return names

  def _build_museum_gallery(self, player: dict, names: list[str], page: int,
                            max_slots: int, synergy: float) -> discord.File:
    panel = render_panel_image(
        "museum", f"{self.display_name.upper()}  /  CURATOR HALL",
        "A FOUR-PIECE VIEW OF YOUR MULTIVERSE EXHIBITION",
        [f"MUSEUM  LV.{player.get('museum_lv', 1)}",
         f"ON DISPLAY  {len(player.get('displayed', []))}/{max_slots}",
         f"SYNERGY  x{synergy:.2f}",
         f"PAGE  {page + 1}"],
        width=1200,
    )
    card_w, card_h, cols = 600, 360, 2
    shown = names[page * self.PER_PAGE:(page + 1) * self.PER_PAGE]
    canvas = Image.new("RGB", (1200, panel.height + 2 * card_h), _ui.SURFACE)
    canvas.paste(panel, (0, 0))
    draw = ImageDraw.Draw(canvas)
    title_font = _load_pil_font(30, True)
    meta_font = _load_pil_font(22, True)
    small_font = _load_pil_font(19, False)
    rarity_colors = {
        "Common": _ui.ON_MUTED, "Rare": _ui.RARITY_RARE,
        "Epic": _ui.RARITY_EPIC, "Legendary": _ui.RARITY_LEGENDARY,
        "Mythic": _ui.RARITY_MYTHIC,
    }
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    for slot in range(self.PER_PAGE):
      name = shown[slot] if slot < len(shown) else None
      col, row = slot % cols, slot // cols
      x, y = col * card_w, panel.height + row * card_h
      if not name:
        draw.rounded_rectangle((x+18,y+18,x+card_w-18,y+card_h-18), radius=18,
                               fill=_ui.SURFACE_LOW, outline=_ui.OUTLINE, width=2)
        draw.text((x+42,y+48), f"EMPTY DISPLAY  /  {page*self.PER_PAGE+slot+1}",
                  fill=_ui.ON_SUBTLE, font=meta_font)
        draw.text((x+42,y+90), "Restore an entry and curate it here.",
                  fill=_ui.ON_MUTED, font=small_font)
        continue
      info = pool.get(name, {})
      rarity = str(info.get("rarity") or "Common")
      accent = rarity_colors.get(rarity, rarity_colors["Common"])
      draw.rounded_rectangle((x+18,y+18,x+card_w-18,y+card_h-18), radius=18,
                             fill=_ui.SURFACE_CARD, outline=accent, width=3)
      art_box = (x+34,y+34,x+250,y+326)
      draw.rounded_rectangle(art_box, radius=12, fill=_ui.SURFACE_SLOT)
      image_path = info.get("local_image")
      if not (image_path and os.path.isfile(image_path)):
        image_path = _find_image_file_by_stems(name, str(info.get("game") or "HSR"))
      if image_path and os.path.isfile(image_path):
        try:
          with Image.open(image_path) as source:
            thumb = ImageOps.fit(source.convert("RGB"), (art_box[2]-art_box[0]-8, art_box[3]-art_box[1]-8),
                                 method=Image.Resampling.LANCZOS, centering=(0.5,0.16))
          canvas.paste(thumb, (art_box[0]+4, art_box[1]+4))
        except Exception:
          image_path = None
      if not image_path:
        draw.text((x+54,y+165), "NO ARTWORK", fill=_ui.ON_MUTED, font=meta_font)
      text_x = x + 310
      for line_no, line in enumerate(_wrap_text_to_width(draw, str(name), title_font, 286, max_lines=2)):
        draw.text((text_x,y+48+line_no*38), line, fill=_ui.ON_SURFACE, font=title_font)
      game = str(info.get("game") or "HSR")
      section = str(info.get("section") or "Entry")
      draw.text((text_x,y+132), f"{game}  /  {section[:18]}", fill=_ui.ON_MUTED, font=small_font)
      draw.rounded_rectangle((text_x,y+172,text_x+230,y+216), radius=10,
                             fill=(accent[0],accent[1],accent[2]))
      draw.text((text_x+14,y+182), rarity.upper(), fill=_ui.SURFACE, font=meta_font)
      display_state = "ON DISPLAY" if name in set(player.get("displayed", [])) else "ARCHIVE"
      draw.text((text_x,y+248), display_state,
                fill=_ui.SECONDARY if display_state == "ON DISPLAY" else _ui.ON_MUTED, font=small_font)
      draw.text((text_x,y+286), f"ENTRY  {page*self.PER_PAGE+slot+1:02d}  /  ASTRIX",
                fill=_ui.ON_SUBTLE, font=small_font)
    buffer = io.BytesIO()
    canvas.save(buffer, format="JPEG", quality=91, optimize=True)
    buffer.seek(0)
    return discord.File(buffer, filename="astrix_museum_exhibition.jpg")

  def build_payload(self, player: dict | None = None) -> tuple[discord.Embed, list[discord.File]]:
    p = player or self.player
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    displayed_all = [x for x in (p.get("displayed") or []) if isinstance(x, str) and x in pool]
    names = self._get_displayed(p)
    max_slots = int(p.get("museum_lv", 1)) + 2
    synergy = self.cog._compute_synergy(p) if hasattr(self.cog, "_compute_synergy") else 1.0
    pages = max(1, (len(names) + self.PER_PAGE - 1) // self.PER_PAGE)
    self.page = max(0, min(self.page, pages - 1))
    chunk = names[self.page*self.PER_PAGE:(self.page+1)*self.PER_PAGE]
    embed = discord.Embed(
        title=f"🏛️ {self.display_name}'s Multiverse Museum",
        description=(
            f"**Lv.{p.get('museum_lv', 1)}**  •  **{len(displayed_all)}/{max_slots}** entries on display"
            f"  •  **x{synergy:.2f}** collection synergy\n"
            f"Showing **{len(chunk)}** of **{len(names)}** matching displays"
            + (f" for `{self.search_query}`" if self.search_query else "")
        ),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    if chunk:
      lines = []
      for index, name in enumerate(chunk, start=self.page*self.PER_PAGE+1):
        info = pool.get(name, {})
        lines.append(f"`{index:02d}` **{name}**  •  {info.get('game','HSR')} / {info.get('rarity','Common')}")
      embed.add_field(name="On Display", value="\n".join(lines), inline=False)
    elif self.search_query:
      embed.add_field(name="No matching exhibits", value="Try another name or clear the search.", inline=False)
    else:
      embed.add_field(name="Your exhibition is empty", value="Restore entries, then use **Auto Curate** to place them on display.", inline=False)
    gallery = self._build_museum_gallery(p, names, self.page, max_slots, synergy)
    embed.set_image(url="attachment://astrix_museum_exhibition.jpg")
    embed.set_footer(text=f"Page {self.page + 1}/{pages}  •  Search the full restored gallery • Highlighted entries are on display")
    return embed, [gallery]

  def _rebuild_controls(self):
    self.clear_items()
    p = self.player
    names = self._get_displayed(p)
    pages = max(1, (len(names) + self.PER_PAGE - 1) // self.PER_PAGE)
    self.page = max(0, min(self.page, pages - 1))
    prev_btn = discord.ui.Button(label="Previous", emoji="◀", style=discord.ButtonStyle.secondary, row=0, disabled=self.page <= 0)
    next_btn = discord.ui.Button(label="Next", emoji="▶", style=discord.ButtonStyle.secondary, row=0, disabled=self.page >= pages - 1)
    search_btn = discord.ui.Button(label="Search", emoji="🔎", style=discord.ButtonStyle.primary, row=0)
    clear_btn = discord.ui.Button(label="Clear Search", emoji="✖", style=discord.ButtonStyle.secondary, row=0, disabled=not self.search_query)
    auto_btn = discord.ui.Button(label="Auto Curate", emoji="✨", style=discord.ButtonStyle.success, row=1)
    upgrade_btn = discord.ui.Button(label="Upgrade Museum", emoji="⬆️", style=discord.ButtonStyle.primary, row=1)
    refresh_btn = discord.ui.Button(label="Refresh", emoji="🔄", style=discord.ButtonStyle.secondary, row=1)

    async def change_page(interaction: discord.Interaction, delta: int):
      if not await self._check_owner(interaction): return
      self.page += delta
      self._rebuild_controls()
      embed, files = self.build_payload()
      await interaction.response.edit_message(embed=embed, attachments=files, view=self)

    async def search(interaction: discord.Interaction):
      if not await self._check_owner(interaction): return
      await interaction.response.send_modal(_MuseumSearchModal(self))

    async def clear_search(interaction: discord.Interaction):
      if not await self._check_owner(interaction): return
      self.search_query = ""
      self.page = 0
      self._rebuild_controls()
      embed, files = self.build_payload()
      await interaction.response.edit_message(embed=embed, attachments=files, view=self)

    async def auto_curate(interaction: discord.Interaction):
      if not await self._check_owner(interaction): return
      await interaction.response.defer()
      data = self.cog._load_saves()
      player = self.cog._get_player(self.uid, data)
      if hasattr(self.cog, "_auto_curate_displays"): self.cog._auto_curate_displays(player)
      self.player = player
      self.page = 0
      await self.cog._save_data(data)
      self._rebuild_controls()
      embed, files = self.build_payload(player)
      await interaction.message.edit(embed=embed, attachments=files, view=self)

    async def upgrade(interaction: discord.Interaction):
      if not await self._check_owner(interaction): return
      data = self.cog._load_saves()
      player = self.cog._get_player(self.uid, data)
      cost = int(player.get("museum_lv", 1)) * 1000
      if int(player.get("coins", 0)) < cost:
        return await interaction.response.send_message(
            f"❌ Need **{cost:,} Coins** to upgrade (Balance: **{int(player.get('coins', 0)):,}**).",
            ephemeral=True,
        )
      await interaction.response.defer()
      player["coins"] = int(player.get("coins", 0)) - cost
      player["museum_lv"] = int(player.get("museum_lv", 1)) + 1
      if hasattr(self.cog, "_auto_curate_displays"): self.cog._auto_curate_displays(player)
      self.player = player
      self.page = 0
      await self.cog._save_data(data)
      self._rebuild_controls()
      embed, files = self.build_payload(player)
      await interaction.message.edit(embed=embed, attachments=files, view=self)

    async def refresh(interaction: discord.Interaction):
      if not await self._check_owner(interaction): return
      await interaction.response.defer()
      data = self.cog._load_saves()
      self.player = self.cog._get_player(self.uid, data)
      self._rebuild_controls()
      embed, files = self.build_payload()
      await interaction.message.edit(embed=embed, attachments=files, view=self)

    prev_btn.callback = lambda i: change_page(i, -1)
    next_btn.callback = lambda i: change_page(i, 1)
    search_btn.callback = search
    clear_btn.callback = clear_search
    auto_btn.callback = auto_curate
    upgrade_btn.callback = upgrade
    refresh_btn.callback = refresh
    for item in (prev_btn, next_btn, search_btn, clear_btn, auto_btn, upgrade_btn, refresh_btn):
      self.add_item(item)


class MuseumShopView(discord.ui.View):

  def __init__(self, cog, user_id: int, player: dict):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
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

    if cfg.get("toggleable"):
      enabled = bool(
          self.player.get("item_toggles", {}).get(self.selected_id, True)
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
          row=1,
      )
      toggle_btn.callback = self._on_toggle
      self.add_item(toggle_btn)

    if cfg.get("consumable"):
      use_btn = discord.ui.Button(
          label=f"Use Item ({cons_cnt})",
          style=discord.ButtonStyle.danger,
          emoji="🏮",
          disabled=cons_cnt <= 0,
          row=1,
      )
      use_btn.callback = self._on_use
      self.add_item(use_btn)

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a shop` or `/shop` yourself to use this shop menu.",
          ephemeral=True,
      )
      return False
    return True

  def _refresh_player(self):
    data = self.cog._load_saves()
    self.player = self.cog._get_player(self.uid, data)

  def build_embed(self) -> discord.Embed:
    self._refresh_player()
    cfg = SHOP_ITEMS.get(self.selected_id, {})
    owned = self.selected_id in self.player.get("owned_items", [])
    cons_cnt = self.player.get("consumables", {}).get(self.selected_id, 0)
    toggled = bool(
        self.player.get("item_toggles", {}).get(self.selected_id, True)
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
        title="✦ ASTRIX  /  ASTRAL EXCHANGE",
        description=(
            "A curated marketplace for collection upgrades, expedition tools "
            "and permanent museum utilities.\n"
            "Select an item above to inspect its cost, ownership and effect."
        ),
        color=discord.Color.from_rgb(155, 123, 255),
    )
    embed.add_field(
        name="YOUR WALLET",
        value=f"**{coins:,}**  Coins\n**{shards:,}**  Astral Shards",
        inline=True,
    )
    embed.add_field(
        name="SELECTED ITEM",
        value=f"**{cfg.get('name', self.selected_id)}**\n{category}",
        inline=True,
    )
    embed.add_field(
        name="PRICE  /  OWNERSHIP",
        value=(
            f"**{price:,} {price_label}**\n"
            f"{own_status}\n"
            f"{'You can afford this item.' if can_afford else f'You need {price - balance:,} more {price_label}.'}"
        ),
        inline=True,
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
    if cfg.get("toggleable"):
      action_hints.append("Use **Toggle** to enable or disable this owned upgrade.")
    if not cfg.get("consumable") and not owned:
      action_hints.append("Purchase once to permanently add this upgrade to your account.")
    embed.add_field(
        name="HOW TO USE",
        value="\n".join(action_hints) or "This item is managed automatically after purchase.",
        inline=False,
    )
    embed.set_footer(text="ASTRIX  •  Select an item to preview  •  Purchases are saved to your curator profile")
    return embed

  async def _on_select(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.selected_id = interaction.data["values"][0]
    self._rebuild_controls()
    await interaction.response.edit_message(
        embed=self.build_embed(), view=self
    )

  async def _on_buy(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    msg = await self.cog.process_shop_buy(
        self.uid, self.selected_id, channel=interaction.channel
    )
    self._rebuild_controls()
    await interaction.response.edit_message(
        embed=self.build_embed(), view=self
    )
    await interaction.followup.send(msg, ephemeral=True)

  async def _on_toggle(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    if self.selected_id not in player.get("owned_items", []):
      return await interaction.response.send_message(
          "❌ You don't own this item yet.", ephemeral=True
      )
    cur = bool(player.get("item_toggles", {}).get(self.selected_id, True))
    player.setdefault("item_toggles", {})[self.selected_id] = not cur
    if self.selected_id == "auto_curate" and not cur:
      self.cog._auto_curate_displays(player)
    await self.cog._save_data(data)
    self._rebuild_controls()
    await interaction.response.edit_message(
        embed=self.build_embed(), view=self
    )

  async def _on_use(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    if self.selected_id != "fissure_beacon":
      return await interaction.response.send_message(
          "❌ Cannot use this item directly.", ephemeral=True
      )
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    cnt = player.get("consumables", {}).get("fissure_beacon", 0)
    if cnt <= 0:
      return await interaction.response.send_message(
          "❌ Out of **Fissure Beacon**.", ephemeral=True
      )
    if hasattr(self.cog, "_get_active_event"):
      active_ev = self.cog._get_active_event(data)
      if active_ev:
        return await interaction.response.send_message(
            f"⏳ Global Event (**{active_ev['name']}**) is already active"
            f" (`{active_ev['time_left']}` left).",
            ephemeral=True,
        )
    if hasattr(self.cog, "_get_fissure_cooldown_left"):
      cd_left = self.cog._get_fissure_cooldown_left(data)
      if cd_left:
        return await interaction.response.send_message(
            f"⏳ **Fissure Beacon** is on cooldown (**{cd_left}** left).",
            ephemeral=True,
        )

    player["consumables"]["fissure_beacon"] = cnt - 1
    data["_fissure_cooldown_until"] = (
        datetime.now() + timedelta(hours=6)
    ).isoformat()
    await self.cog._save_data(data)
    ev_msg = await self.cog.set_global_event(
        multiplier=2.0,
        hours=2.0,
        name=f"{interaction.user.display_name}'s Geode Fissure",
    )
    self._rebuild_controls()
    await interaction.response.edit_message(
        embed=self.build_embed(), view=self
    )
    await interaction.followup.send(
        f"🏮 Ignited **Fissure Beacon**! ({cnt - 1} left)\n{ev_msg}",
        ephemeral=True,
    )


class _IndexNameSearchModal(discord.ui.Modal, title="Search Museum Index by Name"):
  query_input = discord.ui.TextInput(
      label="Name / Keyword",
      placeholder="e.g. Black Swan, Excalibur, Geode...",
      required=True,
      max_length=80,
  )

  def __init__(self, index_view: "MuseumIndexView"):
    super().__init__()
    self.index_view = index_view
    if index_view.search_query:
      self.query_input.default = index_view.search_query

  async def on_submit(self, interaction: discord.Interaction):
    view = self.index_view
    if not await view._check_owner(interaction):
      return
    view.search_query = self.query_input.value.strip()
    view.page = 0
    view.cursor = 0
    view.show_detail = True
    view._rebuild_controls()
    emb, fls = await asyncio.to_thread(view.build_payload)
    message = getattr(view, "message", None) or getattr(interaction, "message", None)
    if message is None:
      return await interaction.response.send_message(
          "I couldn't reconnect this search to its original Index panel. Please run /index again.",
          ephemeral=True,
      )
    if not interaction.response.is_done():
      await interaction.response.defer()
    await message.edit(embed=emb, attachments=fls, view=view)
    view.message = message


class MuseumIndexView(discord.ui.View):

  CATEGORY_TABS = [
      ("characters", "Characters", "🧙"),
      ("light_cones", "Armaments", "⚔️"),
      ("relics", "Relics & Curios", "🏺"),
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

  def __init__(self, cog, user_id: int):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = str(user_id)
    self.cat_key = "characters"
    self.game_filter = "All"
    self.tier_filter = "All"
    self.search_query = ""
    self.page = 0
    self.per_page = 4
    self.cursor = 0
    self.show_detail = True
    self._url_cache: dict[tuple, str | None] = {}
    self._rebuild_controls()

  def _resolve_image_url(self, item: dict) -> str | None:
    if item.get("image_url"):
      return item["image_url"]

    name = (item.get("name") or "").strip()
    if not name:
      return None

    game = (item.get("game") or "hsr").strip().lower()
    sec = (item.get("section") or "").strip().lower()
    key = (name.lower(), game, sec, self.cat_key)
    if key in self._url_cache:
      return self._url_cache[key]

    raw_base = (getattr(self.cog, "github_raw", "") or "").strip().rstrip("/")
    if not raw_base:
      raw_base = (
          f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}"
      )

    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if game == "hsr":
      if (
          "cone" in sec
          or "weapon" in sec
          or "armament" in sec
          or self.cat_key == "light_cones"
      ):
        folder = "images/hsr/lightcone"
      else:
        folder = "images/hsr/character"
    else:
      folder = f"images/{game}/character"

    fname = quote(f"{slug}.png")
    url = f"{raw_base}/{folder}/{fname}"
    self._url_cache[key] = url
    return url

  def _format_section_label(self, raw_section: str | None) -> str:
    sec_low = (raw_section or "").strip().lower()
    if sec_low in {"curios", "curio"}:
      return "Curios (Relics)"
    if sec_low in {"relics", "relic", "artifacts", "artifact"}:
      return "Relics & Curios"
    if self.cat_key == "relics":
      return "Relics & Curios"
    return (raw_section or "Relics & Curios").strip()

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
        base = matched if matched else list(entries)
        return self._merge_auto_characters(base)
      elif self.cat_key == "light_cones":
        sec_filter = {"light cones", "light cone", "weapons", "weapon"} | set(
            ARMAMENT_SECTIONS
        )
      else:
        sec_filter = set(RELIC_CURIO_SECTIONS)

      matched = [
          e
          for e in entries
          if e.get("section", "Characters").strip().lower() in sec_filter
      ]
      return matched if matched else list(entries)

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

    q = (self.search_query or "").strip().lower()
    if q:
      base_items = [
          e
          for e in base_items
          if q in str(e.get("name") or "").lower()
          or q in str(e.get("lore") or "").lower()
          or q in str(e.get("subtitle") or "").lower()
          or q in str(e.get("section") or "").lower()
      ]

    return base_items

  def _rebuild_controls(self):
    self.clear_items()
    cat_base = self._category_items()
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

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

      async def _switch_tab(
          interaction: discord.Interaction, tk: str = tab_key
      ):
        if not await self._check_owner(interaction):
          return
        await interaction.response.defer()
        self.cat_key = tk
        self.game_filter = "All"
        self.tier_filter = "All"
        self.page = 0
        self.cursor = 0
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await interaction.message.edit(embed=emb, attachments=fls, view=self)

      btn.callback = _switch_tab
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
      await interaction.response.defer()
      self.game_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    game_select.callback = _on_game_select
    self.add_item(game_select)

    tier_options = []
    for t_name in self.TIER_FILTERS:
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
              default=(self.tier_filter == t_name),
          )
      )
    tier_select = discord.ui.Select(
        placeholder="Select Rarity Tier (Mythic -> Common)...",
        options=tier_options,
        row=2,
    )

    async def _on_tier_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.tier_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    tier_select.callback = _on_tier_select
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
          placeholder="Select an entry on this page to inspect...",
          options=entry_options,
          row=3,
      )

      async def _on_entry_select(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        await interaction.response.defer()
        self.cursor = int(interaction.data["values"][0])
        self.show_detail = True
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await interaction.message.edit(embed=emb, attachments=fls, view=self)

      entry_select.callback = _on_entry_select
      self.add_item(entry_select)

    prev_btn = discord.ui.Button(
        label="Prev",
        emoji="◀️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page <= 0),
        row=4,
    )
    next_btn = discord.ui.Button(
        label="Next",
        emoji="▶️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page >= total_pages - 1),
        row=4,
    )
    search_btn = discord.ui.Button(
        label="Name",
        emoji="🔎",
        style=discord.ButtonStyle.primary,
        row=4,
    )
    detail_btn = discord.ui.Button(
        label="Hide Detail" if self.show_detail else "Detail",
        emoji="🖼️",
        style=discord.ButtonStyle.success,
        disabled=(len(chunk) == 0),
        row=4,
    )
    reset_btn = discord.ui.Button(
        label="Clear Filters",
        emoji="↺",
        style=discord.ButtonStyle.secondary,
        row=0,
    )

    async def _on_prev(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.page = max(0, self.page - 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_next(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.page = min(total_pages - 1, self.page + 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_search(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.send_modal(_IndexNameSearchModal(self))

    async def _on_detail(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.show_detail = not self.show_detail
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_reset(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.game_filter = "All"
      self.tier_filter = "All"
      self.search_query = ""
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    prev_btn.callback = _on_prev
    next_btn.callback = _on_next
    search_btn.callback = _on_search
    detail_btn.callback = _on_detail
    reset_btn.callback = _on_reset

    for b in (prev_btn, next_btn, search_btn, detail_btn, reset_btn):
      self.add_item(b)

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a index` or `/index` yourself to browse.", ephemeral=True
      )
      return False
    return True

  def _build_index_grid(self, chunk: list[dict]) -> discord.File | None:
    items = self.get_filtered()
    tab_label = next((label for key, label, _ in self.CATEGORY_TABS if key == self.cat_key), self.cat_key.title())
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    panel = render_panel_image(
        "index", f"{tab_label.upper()}  /  ARCHIVE PAGE {self.page + 1} OF {total_pages}",
        "MULTIVERSE CODEX  •  ARTWORK FIRST  •  DETAILS IN THE PANEL BELOW",
        [f"CATALOG  {len(self._category_items())}", f"RESULTS  {len(items)}",
         f"GAME  {self.game_filter}", f"RARITY  {self.tier_filter}"],
        width=1200,
    )
    tile_w, tile_h, cols = 600, 430, 2
    rows = max(1, (len(chunk) + cols - 1) // cols) if chunk else 0
    header_h = panel.height
    canvas = Image.new("RGB", (1200, header_h + rows * tile_h), _ui.SURFACE)
    canvas.paste(panel, (0, 0))
    draw = ImageDraw.Draw(canvas)
    title_font = _load_pil_font(30, True)
    meta_font = _load_pil_font(22, True)
    small_font = _load_pil_font(19, False)
    rarity_colors = {"Common": _ui.ON_MUTED, "Rare": _ui.RARITY_RARE, "Epic": _ui.RARITY_EPIC, "Legendary": _ui.RARITY_LEGENDARY, "Mythic": _ui.RARITY_MYTHIC}
    for idx, item in enumerate(chunk):
      x, y = (idx % cols) * tile_w, header_h + (idx // cols) * tile_h
      rarity = str(item.get("rarity") or "Common")
      border = rarity_colors.get(rarity, rarity_colors["Common"])
      draw.rounded_rectangle((x+14,y+12,x+tile_w-14,y+tile_h-12), radius=22, fill=_ui.SURFACE_LOW, outline=border, width=3)
      art_box = (x+28,y+24,x+292,y+406)
      draw.rounded_rectangle(art_box, radius=14, fill=_ui.SURFACE_SLOT)
      image_path = item.get("local_image")
      if not (image_path and os.path.isfile(image_path)):
        image_path = _find_image_file_by_stems(str(item.get("name") or ""), str(item.get("game") or "HSR"))
      if image_path and os.path.isfile(image_path):
        try:
          with Image.open(image_path) as source:
            thumb = ImageOps.fit(source.convert("RGB"), (256,376), method=Image.Resampling.LANCZOS, centering=(0.5,0.16))
          canvas.paste(thumb, (x+32,y+28))
        except Exception:
          image_path = None
      text_x = x + 310
      if not image_path:
        draw.text((text_x,y+100), "ARTWORK UNAVAILABLE", fill=_ui.ON_MUTED, font=small_font)
      name = str(item.get("name") or "Unknown")
      for line_no, line in enumerate(_wrap_text_to_width(draw, name, title_font, 250, max_lines=2)):
        draw.text((text_x,y+48+line_no*39), line, fill=_ui.ON_SURFACE, font=title_font)
      game = str(item.get("game") or "HSR")
      draw.text((text_x,y+158), f"{game}  /  {rarity.upper()}", fill=border, font=meta_font)
      section = str(item.get("section") or item.get("subtitle") or "Museum Entry")
      for line_no, line in enumerate(_wrap_text_to_width(draw, section, small_font, 250, max_lines=2)):
        draw.text((text_x,y+204+line_no*26), line, fill=_ui.ON_MUTED, font=small_font)
      draw.rounded_rectangle((text_x,y+332,text_x+270,y+382), radius=12, fill=_ui.SURFACE_CARD, outline=border, width=2)
      draw.text((text_x+14,y+345), f"ENTRY  {self.page*self.per_page+idx+1:02d}", fill=_ui.ON_SURFACE, font=small_font)
    buffer = io.BytesIO()
    canvas.save(buffer, format="JPEG", quality=92, optimize=True)
    buffer.seek(0)
    return discord.File(buffer, filename="astrix_index_codex.jpg")

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    tab_label = next(
        (lbl for key, lbl, _ in self.CATEGORY_TABS if key == self.cat_key),
        self.cat_key.replace("_", " ").title(),
    )
    meta_parts = []
    if self.game_filter != "All":
      meta_parts.append(f"Game: **{self.game_filter}**")
    if self.tier_filter != "All":
      meta_parts.append(f"Tier: **{self.tier_filter}**")
    if self.search_query:
      meta_parts.append(f"Search: **`{self.search_query}`**")
    extra_meta = f" • {' • '.join(meta_parts)}" if meta_parts else ""

    embed = discord.Embed(
        title=f"📚 ASTRIX Museum Index — {tab_label}{extra_meta}",
        description=(
            f"Catalog: **{len(self._category_items())}** entries • Showing "
            f"**{len(chunk)}** of **{len(items)}** filtered • Page "
            f"**`{self.page + 1}/{total_pages}`**"
        ),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )

    if chunk:
      page_lines = []
      for offset, item in enumerate(chunk, start=start + 1):
        page_lines.append(
            f"`{offset:02d}` **{item.get('name', 'Unknown')}**  •  "
            f"{item.get('game', 'HSR')} / {item.get('rarity', 'Common')}"
        )
      embed.add_field(name="This Page", value="\n".join(page_lines), inline=False)
    else:
      embed.add_field(name="No entries found", value="Try clearing a filter or changing your search.", inline=False)

    files: list[discord.File] = []
    grid_file = self._build_index_grid(chunk)
    if grid_file:
      files.append(grid_file)
      embed.set_image(url="attachment://astrix_index_codex.jpg")
    if self.show_detail and chunk:
      cur_item = chunk[self.cursor]
      sec_display = self._format_section_label(cur_item.get("section"))
      embed.add_field(
          name=f"🔎 Detail: {cur_item.get('name')}",
          value=(
              f"**Rarity:** {cur_item.get('rarity', 'Common')} •"
              f" **Section:** {sec_display}\n"
              f"{cur_item.get('lore', 'No additional details.')}"
          ),
          inline=False,
      )
      loc_img = cur_item.get("local_image")
      if loc_img and os.path.exists(loc_img):
        safe_f = re.sub(r"[^a-zA-Z0-9._-]", "_", os.path.basename(loc_img))
        files.append(discord.File(loc_img, filename=safe_f))
        embed.set_thumbnail(url=f"attachment://{safe_f}")
      else:
        gh_url = self._resolve_image_url(cur_item)
        if gh_url:
          embed.set_thumbnail(url=gh_url)

    return embed, files


class AchievementsView(discord.ui.View):

  PER_PAGE = 5

  def __init__(
      self,
      user_id: int,
      unlocked_ids: list[str],
      equipped_title: str | None,
  ):
    super().__init__(timeout=900)
    self.uid = str(user_id)
    self.unlocked = set(unlocked_ids or [])
    self.equipped_title = equipped_title
    self.page = 0
    self.total_pages = max(1, (len(ACHIEVEMENTS) + self.PER_PAGE - 1) // self.PER_PAGE)
    self.prev_button = discord.ui.Button(
        label="Previous", emoji="◀", style=discord.ButtonStyle.secondary,
        row=1, disabled=True,
    )
    self.next_button = discord.ui.Button(
        label="Next", emoji="▶", style=discord.ButtonStyle.primary,
        row=1, disabled=self.total_pages <= 1,
    )
    self.prev_button.callback = self._on_prev
    self.next_button.callback = self._on_next
    self.add_item(self.prev_button)
    self.add_item(self.next_button)

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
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
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  async def _on_next(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.page = min(self.total_pages - 1, self.page + 1)
    self._sync_pagination()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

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
        color=discord.Color.from_rgb(155, 123, 255),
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


class TeamView(discord.ui.View):

  def __init__(
      self,
      cog,
      user_id: int,
      player: dict,
      display_name: str = "Curator",
  ):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.display_name = display_name
    self.selected_slot = 0
    self._art_cache: dict[str, str | None] = {}
    self._banner_cache: dict[tuple, bytes] = {}
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a team` or `/team` yourself to manage your own team.",
          ephemeral=True,
      )
      return False
    return True

  async def _safe_defer(self, interaction: discord.Interaction):
    if not interaction.response.is_done():
      await interaction.response.defer()

  async def _apply_message_update(
      self,
      interaction: discord.Interaction,
      emb: discord.Embed,
      fls: list[discord.File],
  ):
    self._rebuild_controls()
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

  async def build_payload_async(
      self, player: dict | None = None
  ) -> tuple[discord.Embed, list[discord.File]]:
    return await asyncio.to_thread(self.build_payload, player)

  def _refresh_player(self) -> dict:
    if hasattr(self.cog, "_load_saves") and hasattr(self.cog, "_get_player"):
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

  def _render_cached_banner(self, banner_entries: list[dict]) -> bytes:
    sig = tuple(
        (
            entry.get("name", ""),
            entry.get("game", ""),
            entry.get("rarity", ""),
            entry.get("image_path") or "",
            entry.get("image_url") or "",
            entry.get("armament", ""),
            bool(entry.get("empty")),
            bool(entry.get("selected")),
        )
        for entry in banner_entries
    )
    cached = self._banner_cache.get(sig)
    if cached is not None:
      return cached

    raw = _render_clean_team_banner(banner_entries)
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
        if str((info or {}).get("section") or "").lower() == "characters":
          disp = format_character_display_name(name)
          if disp and disp not in out:
            out.append(disp)
        if len(out) >= 24:
          break

    if not out:
      out = list(DEFAULT_FALLBACK_CHARACTERS)

    return out[:24]

  def _get_unlocked_by_sections(self, sections: set[str]) -> list[str]:
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    completed = [
        x for x in (self.player.get("completed") or []) if isinstance(x, str)
    ]
    out = []
    for name in completed:
      sec = str((pool.get(name) or {}).get("section") or "").lower()
      if sec in sections and name not in out:
        out.append(name)
    return out[:24]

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
    norm_m = re.sub(r"[^a-z0-9]", "", member_name.lower())
    for k, v in eq.items():
      if v and re.sub(r"[^a-z0-9]", "", str(k).lower()) == norm_m:
        return str(v)
    return None

  def _rebuild_controls(self):
    self.clear_items()
    team = [
        format_character_display_name(x)
        for x in (self.player.get("team") or [])
        if isinstance(x, str) and x
    ][:4]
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

    slot_select.callback = _on_slot_select
    self.add_item(slot_select)

    char_choices = self._get_character_choices()
    char_opts = [
        discord.SelectOption(
            label="[Empty Slot]",
            value="__EMPTY__",
            description="Clear this team slot",
            default=(active_member is None),
        )
    ]
    for cname in char_choices[:24]:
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
            f"2) Equip Character -> Slot {self.selected_slot + 1}..."
        ),
        options=char_opts,
        row=1,
    )

    async def _on_char_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      chosen = interaction.data["values"][0]
      data = self.cog._load_saves()
      player = self.cog._get_player(self.uid, data)
      cur_team = [
          format_character_display_name(x)
          for x in (player.get("team") or [])
          if isinstance(x, str) and x
      ][:4]
      while len(cur_team) < 4:
        cur_team.append("")

      if chosen != "__EMPTY__":
        chosen_disp = format_character_display_name(chosen)
        dup_slot = self._find_duplicate_slot(
            cur_team, chosen_disp, self.selected_slot
        )
        if dup_slot is not None:
          return await interaction.response.send_message(
              f"❌ **{chosen_disp}** is already in **Slot {dup_slot + 1}**! A"
              " team cannot have duplicate characters.",
              ephemeral=True,
          )
        chosen = chosen_disp

      await self._safe_defer(interaction)
      cur_team[self.selected_slot] = "" if chosen == "__EMPTY__" else chosen
      player["team"] = [x for x in cur_team if x][:4]
      self.player = player
      await self.cog._save_data(data)
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    char_select.callback = _on_char_select
    self.add_item(char_select)

    unlocked_arms = self._get_unlocked_by_sections(set(ARMAMENT_SECTIONS))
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
    for wname in unlocked_arms[:24]:
      arm_opts.append(
          discord.SelectOption(
              label=wname[:100],
              value=wname[:100],
              description="Equip armament to slot character",
              default=(bool(cur_wep) and cur_wep.lower() == wname.lower()),
          )
      )
    arm_select = discord.ui.Select(
        placeholder=(
            "3) Equip Armament ->"
            f" {active_member or f'Slot {self.selected_slot + 1}'}..."
        ),
        options=arm_opts,
        disabled=(active_member is None),
        row=2,
    )

    async def _on_arm_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      data = self.cog._load_saves()
      player = self.cog._get_player(self.uid, data)
      cur_team = [
          format_character_display_name(x)
          for x in (player.get("team") or [])
          if isinstance(x, str) and x
      ][:4]
      member = self._get_slot_member(cur_team, self.selected_slot)
      if not member:
        return await interaction.response.send_message(
            "❌ Equip a character to this slot first.", ephemeral=True
        )
      await self._safe_defer(interaction)
      chosen_w = interaction.data["values"][0]
      eq_map = player.setdefault("equipped_armaments", {})
      if chosen_w == "__NONE__":
        eq_map.pop(member, None)
      else:
        eq_map[member] = chosen_w
      self.player = player
      await self.cog._save_data(data)
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    arm_select.callback = _on_arm_select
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

    async def _on_guide(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      msg = (
          "**Team Quick Guide**\n"
          "• Use dropdown 1 to pick **Slot 1–4**, dropdown 2 to equip a"
          " character, dropdown 3 to equip an armament.\n"
          "• **Clear Team**: clear all slots & armaments.\n"
          "• CLI shortcuts: `a team set <slot> <character>` • `a team clear`."
      )
      if interaction.response.is_done():
        await interaction.followup.send(msg, ephemeral=True)
      else:
        await interaction.response.send_message(msg, ephemeral=True)

    async def _on_clear(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      data = self.cog._load_saves()
      player = self.cog._get_player(self.uid, data)
      player["team"] = []
      player["equipped_armaments"] = {}
      self.player = player
      await self.cog._save_data(data)
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    async def _on_refresh(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      player = self._refresh_player()
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    guide_btn.callback = _on_guide
    clear_btn.callback = _on_clear
    refresh_btn.callback = _on_refresh
    self.add_item(guide_btn)
    self.add_item(clear_btn)
    self.add_item(refresh_btn)

  def build_payload(
      self, player: dict | None = None
  ) -> tuple[discord.Embed, list[discord.File]]:
    player = player if player is not None else self._refresh_player()
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    team = [
        format_character_display_name(x)
        for x in (player.get("team") or [])
        if isinstance(x, str) and x
    ][:4]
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
            f"Synergy: **×{total_synergy:.2f}**"
        ),
        color=discord.Color.from_rgb(138, 104, 232),
    )

    lineup_lines = []
    armament_lines = []
    banner_entries = []

    for idx in range(4):
      is_selected = idx == self.selected_slot
      prefix = "▸ " if is_selected else " "
      if idx < len(team):
        member_name = team[idx]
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
        armament_lines.append(
            f"{prefix}**{member_name}** · {wep_name or 'None'}"
            f" `[{eval_info.get('label', 'Equipped' if wep_name else 'None')}]`"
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

    safe_add_fields(embed, "01 — TEAM LINEUP", lineup_lines)
    safe_add_fields(embed, "02 — TEAM ARMAMENTS", armament_lines)

    if team_buffs:
      syn_bonus = float(team_buffs.get("synergy_flat", 0.0))
      syn_bonus_txt = f"+{syn_bonus:.2f}x" if syn_bonus > 0 else "0.00x"
      embed.add_field(
          name="03 — TOTAL TEAM BUFFS",
          value="\u200b",
          inline=False,
      )
      embed.add_field(
          name="🪙 COIN",
          value=f"`+{team_buffs.get('coin_mult', 0.0) * 100:.1f}%`",
          inline=True,
      )
      embed.add_field(
          name="🍀 LUCK",
          value=f"`+{team_buffs.get('luck_mult', 0.0) * 100:.1f}%`",
          inline=True,
      )
      embed.add_field(
          name="✨ SYNERGY",
          value=f"`{syn_bonus_txt}`",
          inline=True,
      )
      embed.add_field(
          name="📦 EXTRA DROP",
          value=f"`+{team_buffs.get('extra_drop', 0)}`",
          inline=True,
      )

    files: list[discord.File] = []
    if banner_entries:
      try:
        raw_png = self._render_cached_banner(banner_entries)
        files.append(
            discord.File(io.BytesIO(raw_png), filename="team_banner.png")
        )
        embed.set_image(url="attachment://team_banner.png")
      except Exception:
        pass

    return embed, files


class _UnlockNameSearchModal(discord.ui.Modal, title="Search Collection"):
  query_input = discord.ui.TextInput(label="Name / Keyword", placeholder="Search characters or armaments...", required=False, max_length=80)

  def __init__(self, collection_view: "UnlockedCollectionView"):
    super().__init__()
    self.collection_view = collection_view
    if collection_view.search_query:
      self.query_input.default = collection_view.search_query

  async def on_submit(self, interaction: discord.Interaction):
    view = self.collection_view
    if str(interaction.user.id) != view.requester_id:
      return await interaction.response.send_message(
          "❌ Only the command requester can search this collection.",
          ephemeral=True,
      )
    view.search_query = self.query_input.value.strip()
    view.page = 0
    view.cursor = 0
    view._rebuild_controls()
    embed, files = await asyncio.to_thread(view.build_payload)
    message = getattr(view, "message", None) or getattr(interaction, "message", None)
    if message is None:
      return await interaction.response.send_message(
          "I couldn't reconnect this search to its original Collection panel. Please run /unlock again.",
          ephemeral=True,
      )
    if not interaction.response.is_done():
      await interaction.response.defer()
    await message.edit(embed=embed, attachments=files, view=view)
    view.message = message


class UnlockedCollectionView(discord.ui.View):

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
  ):
    super().__init__(timeout=900)
    self.cog = cog
    self.requester_id = str(requester_id)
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
    self.search_query = ""
    self.page = 0
    self.per_page = 4
    self.cursor = 0
    self.show_detail = True
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if self.requester_id and str(interaction.user.id) != self.requester_id:
      await interaction.response.send_message(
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
    items = list(self.entries)
    if self.type_filter == "Characters":
      items = [e for e in items if not self._is_armament_entry(e)]
    elif self.type_filter == "Armaments":
      items = [e for e in items if self._is_armament_entry(e)]

    if self.status_filter == "Unlocked":
      items = [e for e in items if e.get("is_unlocked") or re.sub(r"[^a-z0-9]", "", str(e.get("name") or "").lower()) in self.owned_names]
    elif self.status_filter == "Missing":
      items = [e for e in items if not (e.get("is_unlocked") or re.sub(r"[^a-z0-9]", "", str(e.get("name") or "").lower()) in self.owned_names)]

    if self.game_filter != "All":
      items = [e for e in items if str(e.get("game") or "").upper() == self.game_filter.upper()]
    query = self.search_query.strip().lower()
    if query:
      items = [e for e in items if query in str(e.get("name") or "").lower() or query in str(e.get("subtitle") or "").lower()]
    return items

  def _resolve_entry_image(self, item: dict) -> tuple[str | None, str | None]:
    loc = item.get("local_image")
    if loc and os.path.isfile(loc):
      return loc, None
    name = str(item.get("name") or "").strip()
    game = str(item.get("game") or "HSR").strip()
    found = _find_image_file_by_stems(name, game)
    if found and os.path.isfile(found):
      return found, None

    url = item.get("image_url")
    if not url and name:
      raw_base = (
          (getattr(self.cog, "github_raw", "") or "").strip().rstrip("/")
          if self.cog
          else ""
      )
      if not raw_base:
        raw_base = (
            f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}"
        )
      slug = re.sub(r"[^a-z0-9]", "", name.lower())
      folder = (
          "images/hsr/lightcone"
          if (game.lower() == "hsr" and self._is_armament_entry(item))
          else f"images/{game.lower()}/character"
      )
      url = f"{raw_base}/{folder}/{quote(f'{slug}.png')}"
    return None, url

  def _rebuild_controls(self):
    self.clear_items()
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    # Row 0: Type filter buttons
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

      async def _on_type(interaction: discord.Interaction, tk: str = t_key):
        if not await self._check_owner(interaction):
          return
        if not interaction.response.is_done():
          await interaction.response.defer()
        self.type_filter = tk
        self.page = 0
        self.cursor = 0
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await interaction.message.edit(embed=emb, attachments=fls, view=self)

      btn.callback = _on_type
      self.add_item(btn)

    status_options = [
        discord.SelectOption(label="All Entries", value="All", emoji="🌌", default=self.status_filter == "All"),
        discord.SelectOption(label="Unlocked", value="Unlocked", emoji="✅", default=self.status_filter == "Unlocked"),
        discord.SelectOption(label="Missing", value="Missing", emoji="🔒", default=self.status_filter == "Missing"),
    ]
    status_select = discord.ui.Select(placeholder="Collection status...", options=status_options, row=1)

    async def _on_status(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.status_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    status_select.callback = _on_status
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
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.game_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    game_select.callback = _on_game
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
          placeholder="Select unlocked item to view image & detail...",
          options=entry_options,
          row=4,
      )

      async def _on_entry(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        if not interaction.response.is_done():
          await interaction.response.defer()
        self.cursor = int(interaction.data["values"][0])
        self.show_detail = True
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await interaction.message.edit(embed=emb, attachments=fls, view=self)

      entry_select.callback = _on_entry
      self.add_item(entry_select)

    # Row 3: Navigation & Detail controls
    prev_btn = discord.ui.Button(
        label="Prev",
        emoji="◀️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page <= 0),
        row=3,
    )
    next_btn = discord.ui.Button(
        label="Next",
        emoji="▶️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page >= total_pages - 1),
        row=3,
    )
    search_btn = discord.ui.Button(label="Search", emoji="🔎", style=discord.ButtonStyle.primary, row=3)
    detail_btn = discord.ui.Button(
        label="Hide Detail" if self.show_detail else "Detail",
        emoji="🖼️",
        style=discord.ButtonStyle.success,
        disabled=(len(chunk) == 0),
        row=3,
    )
    reset_btn = discord.ui.Button(
        label="Clear Filters",
        emoji="↺",
        style=discord.ButtonStyle.secondary,
        row=0,
    )

    async def _on_prev(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.page = max(0, self.page - 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_next(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.page = min(total_pages - 1, self.page + 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_search(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.send_modal(_UnlockNameSearchModal(self))

    async def _on_detail(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.show_detail = not self.show_detail
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_reset(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.type_filter = "All"
      self.status_filter = "Unlocked"
      self.game_filter = "All"
      self.search_query = ""
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    prev_btn.callback = _on_prev
    next_btn.callback = _on_next
    search_btn.callback = _on_search
    detail_btn.callback = _on_detail
    reset_btn.callback = _on_reset

    for b in (prev_btn, next_btn, search_btn, detail_btn, reset_btn):
      self.add_item(b)

  def _build_grid_file(self, chunk: list[dict]) -> discord.File | None:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    owned = len(self.unlocked_chars) + len(self.unlocked_arms)
    pct = owned / max(1, len(self.entries)) * 100
    panel = render_panel_image(
        "unlock", f"{self.target_user.display_name.upper()}  /  COLLECTION",
        "YOUR RESTORED ENTRIES  •  OWNED AND MISSING, CLEARLY MARKED",
        [f"OWNED  {owned}", f"CATALOG  {len(self.entries)}",
         f"COMPLETION  {pct:.1f}%", f"PAGE  {self.page + 1}/{total_pages}"],
        width=1200,
    )
    tile_w, tile_h, cols = 600, 430, 2
    rows = max(1, (len(chunk) + cols - 1) // cols) if chunk else 0
    header_h = panel.height
    canvas = Image.new("RGB", (1200, header_h + rows * tile_h), _ui.SURFACE)
    canvas.paste(panel, (0, 0))
    draw = ImageDraw.Draw(canvas)
    title_font = _load_pil_font(30, True)
    meta_font = _load_pil_font(22, True)
    small_font = _load_pil_font(19, True)
    rarity_colors = {"Common": _ui.ON_MUTED, "Rare": _ui.RARITY_RARE, "Epic": _ui.RARITY_EPIC, "Legendary": _ui.RARITY_LEGENDARY, "Mythic": _ui.RARITY_MYTHIC}
    for idx, item in enumerate(chunk):
      x, y = (idx % cols) * tile_w, header_h + (idx // cols) * tile_h
      rarity = str(item.get("rarity") or "Common")
      border = rarity_colors.get(rarity, rarity_colors["Common"])
      unlocked = bool(item.get("is_unlocked")) or re.sub(r"[^a-z0-9]", "", str(item.get("name") or "").lower()) in self.owned_names
      draw.rounded_rectangle((x+14,y+12,x+tile_w-14,y+tile_h-12), radius=22, fill=_ui.SURFACE_LOW, outline=border, width=4)
      art_box = (x+28,y+24,x+292,y+406)
      draw.rounded_rectangle(art_box, radius=14, fill=_ui.SURFACE_SLOT)
      image_path, _ = self._resolve_entry_image(item)
      if image_path and os.path.isfile(image_path):
        try:
          with Image.open(image_path) as source:
            thumb = ImageOps.fit(source.convert("RGB"), (256,376), method=Image.Resampling.LANCZOS, centering=(0.5,0.16))
          canvas.paste(thumb, (x+32,y+28))
        except Exception:
          image_path = None
      text_x = x + 310
      if not image_path:
        draw.text((text_x,y+100), "ARTWORK UNAVAILABLE", fill=_ui.ON_MUTED, font=small_font)
      name = str(item.get("name") or "Unknown")
      for line_no, line in enumerate(_wrap_text_to_width(draw, name, title_font, 250, max_lines=2)):
        draw.text((text_x,y+48+line_no*39), line, fill=_ui.ON_SURFACE, font=title_font)
      game = str(item.get("game") or "HSR")
      draw.text((text_x,y+158), f"{game}  /  {rarity.upper()}", fill=border, font=meta_font)
      status = "OWNED  ✓" if unlocked else "NOT YET FOUND  ·  LOCKED"
      status_color = (105,224,170) if unlocked else (190,198,220)
      draw.rounded_rectangle((text_x,y+332,text_x+270,y+382), radius=12, fill=_ui.SURFACE_CARD, outline=status_color, width=2)
      draw.text((text_x+12,y+345), status, fill=status_color, font=small_font)
    buffer = io.BytesIO()
    canvas.save(buffer, format="JPEG", quality=92, optimize=True)
    buffer.seek(0)
    return discord.File(buffer, filename="astrix_personal_collection.jpg")

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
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

    embed = discord.Embed(
        title=f"🔓 {self.target_user.display_name}'s Unlocked Collection",
        description=" • ".join(meta),
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )

    if chunk:
      page_lines = []
      for offset, item in enumerate(chunk, start=start + 1):
        is_owned = bool(item.get("is_unlocked")) or re.sub(r"[^a-z0-9]", "", str(item.get("name") or "").lower()) in self.owned_names
        state = "Owned" if is_owned else "Missing"
        page_lines.append(
            f"`{offset:02d}` **{item.get('name', 'Unknown')}**  •  "
            f"{item.get('game', 'HSR')} / {item.get('rarity', 'Common')}  —  {state}"
        )
      embed.add_field(name="Collection Entries", value="\n".join(page_lines), inline=False)
    else:
      embed.add_field(name="No matching entries", value="Try another status, game, or search filter.", inline=False)

    files: list[discord.File] = []
    grid_file = self._build_grid_file(chunk)
    if grid_file:
      files.append(grid_file)
      embed.set_image(url="attachment://astrix_personal_collection.jpg")
    if self.show_detail and chunk:
      cur = chunk[self.cursor]
      c_name = str(cur.get("name") or "Unknown")
      frag_cnt = int(self.fragments.get(c_name, 0) or 0)
      frag_txt = f" • **Shards:** `{frag_cnt}`" if frag_cnt > 0 else ""
      embed.add_field(
          name=f"🔎 Detail: {c_name}",
          value=(
              f"**Game:** `{cur.get('game', 'HSR')}` • **Rarity:**"
              f" **{cur.get('rarity', 'Common')}** • **Section:**"
              f" `{cur.get('section', 'Characters')}`{frag_txt}"
          ),
          inline=False,
      )
      loc_img, remote_url = self._resolve_entry_image(cur)
      if loc_img and os.path.isfile(loc_img):
        safe_f = re.sub(r"[^a-zA-Z0-9._-]", "_", os.path.basename(loc_img))
        files.append(discord.File(loc_img, filename=safe_f))
        embed.set_thumbnail(url=f"attachment://{safe_f}")
      elif remote_url:
        embed.set_thumbnail(url=remote_url)

    return embed, files


class CuratorProfileView(discord.ui.View):

  def __init__(
      self, cog, requester_id: int | str, target_user,
      overview_embed: discord.Embed, entries: list[dict], player: dict,
      overview_image: bytes | None = None, avatar_bytes: bytes | None = None,
  ):
    super().__init__(timeout=900)
    self.cog = cog
    self.requester_id = str(requester_id)
    self.target_user = target_user
    self.overview_embed = overview_embed
    self.overview_image = overview_image
    self.avatar_bytes = avatar_bytes
    self.entries = list(entries or [])
    self.player = dict(player or {})
    self.active_tab = "overview"
    self._rebuild_controls()

  def _is_owner(self, interaction: discord.Interaction) -> bool:
    return str(interaction.user.id) == self.requester_id

  def _render_profile_dashboard(self) -> bytes:
    """Render a balanced profile card: centered avatar, side stats, team below."""
    width, height = 1200, 960
    canvas = Image.new("RGBA", (width, height), (*_ui.SURFACE, 255))
    draw = ImageDraw.Draw(canvas)
    accent = _ui.PRIMARY
    panel = _ui.SURFACE_CARD
    panel_alt = _ui.SURFACE_LOW
    primary = _ui.ON_SURFACE
    secondary = _ui.ON_MUTED
    muted = _ui.ON_SUBTLE
    f_brand = _load_pil_font(22, True)
    f_name = _load_pil_font(46, True)
    f_title = _load_pil_font(24, True)
    f_label = _load_pil_font(21, True)
    f_value = _load_pil_font(27, True)
    f_small = _load_pil_font(18, False)

    draw.rounded_rectangle((22, 22, 1178, 938), radius=28, fill=_ui.SURFACE,
                           outline=_ui.OUTLINE, width=2)
    for gx in range(34, width - 24, 24):
      for gy in range(34, height - 24, 24):
        draw.point((gx, gy), fill=(*_ui.SECONDARY, 18))
    from museum.stitch_ui import gradient_bar as _stitch_gradient_bar
    _stitch_gradient_bar(draw, width - 44, 23, (_ui.SECONDARY, _ui.PRIMARY, _ui.SECONDARY), height=4, inset=22)
    draw.text((58, 48), "A S T R I X   /   MULTIVERSE ARCHIVE", fill=accent, font=f_brand)
    draw.text((58, 82), "CURATOR PROFILE", fill=primary, font=f_name)
    draw.text((60, 128), "YOUR IDENTITY  •  YOUR TEAM  •  YOUR JOURNEY", fill=secondary, font=f_small)

    # Side panels frame the centered identity instead of competing with it.
    left_box, right_box = (48, 190, 380, 610), (820, 190, 1152, 610)
    for box in (left_box, right_box):
      draw.rounded_rectangle(box, radius=22, fill=panel, outline=_ui.OUTLINE, width=2)
    draw.text((76, 218), "RESOURCES", fill=accent, font=f_title)
    draw.text((848, 218), "PROGRESSION", fill=accent, font=f_title)

    p = self.player
    stones = p.get("stones") or {}
    shard_key = self.cog._shard_key() if hasattr(self.cog, "_shard_key") else "astral_shards"
    shards = int(p.get(shard_key, p.get("astral_shards", p.get("shards", 0))) or 0)
    left_stats = [
        ("COINS", f"{int(p.get('coins', 0)):,}"),
        ("ASTRAL SHARDS", f"{shards:,}"),
        ("ROUGH GEODES", str(int(stones.get("rough", 0) or 0))),
        ("ASTRAL GEODES", str(int(stones.get("astral", 0) or 0))),
        ("PRIMORDIAL CORES", str(int(stones.get("primordial", 0) or 0))),
    ]
    total = max(1, len(getattr(self.cog, "artifact_pool", {}) or {}))
    restored = len(p.get("completed", []) or [])
    streak = max(int(p.get("streak", 0) or 0), int(p.get("daily_streak", 0) or 0))
    right_stats = [
        ("RESTORED", f"{restored:,} / {total:,}"),
        ("COLLECTION RATE", f"{restored / total * 100:.1f}%"),
        ("ACHIEVEMENTS", f"{len(p.get('achievements', []) or [])} / {len(ACHIEVEMENTS)}"),
        ("MUSEUM LEVEL", f"Lv. {int(p.get('museum_lv', 1) or 1)}"),
        ("EXCAVATION LEVEL", f"Lv. {int(p.get('dig_lv', 1) or 1)}"),
        ("DAILY STREAK", f"{streak} days"),
    ]
    def draw_stats(items, x, y):
      for label, value in items:
        draw.text((x, y), label, fill=muted, font=f_label)
        draw.text((x, y+23), value, fill=primary, font=f_value)
        y += 55
    draw_stats(left_stats, 76, 270)
    draw_stats(right_stats, 848, 270)

    # Center avatar and player title.
    avatar_size = 220
    avatar_x, avatar_y = (width-avatar_size)//2, 190
    draw.ellipse((avatar_x-8, avatar_y-8, avatar_x+avatar_size+8, avatar_y+avatar_size+8),
                 fill=_ui.SURFACE_ELEVATED, outline=accent, width=5)
    avatar_bytes = self.avatar_bytes
    if avatar_bytes:
      try:
        with Image.open(io.BytesIO(avatar_bytes)) as avatar_src:
          avatar = ImageOps.fit(avatar_src.convert("RGB"), (avatar_size, avatar_size),
                                method=Image.Resampling.LANCZOS)
        mask = Image.new("L", (avatar_size, avatar_size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, avatar_size-1, avatar_size-1), fill=255)
        canvas.paste(avatar, (avatar_x, avatar_y), mask)
      except Exception:
        avatar_bytes = None
    if not avatar_bytes:
      draw.ellipse((avatar_x, avatar_y, avatar_x+avatar_size, avatar_y+avatar_size),
                   fill=_ui.SURFACE_SLOT)
      draw.text((avatar_x+66, avatar_y+90), "ASTRIX", fill=primary, font=f_title)

    display_name = str(getattr(self.target_user, "display_name", "Curator"))
    name_box = draw.textbbox((0, 0), display_name[:24], font=f_name)
    draw.text(((width-(name_box[2]-name_box[0]))//2, 426), display_name[:24],
              fill=primary, font=f_name)
    equipped = str(p.get("equipped_title") or "Unassigned")
    title_text = f"✦  {equipped.upper()[:24]}  ✦"
    title_box = draw.textbbox((0, 0), title_text, font=f_title)
    draw.text(((width-(title_box[2]-title_box[0]))//2, 474), title_text,
              fill=_ui.SECONDARY, font=f_title)

    # Team is the visual anchor below the avatar.
    draw.text((58, 630), "ACTIVE TEAM", fill=accent, font=f_title)
    team = [str(x) for x in (p.get("team") or []) if isinstance(x, str) and x][:4]
    card_w, card_h, gap = 264, 210, 18
    start_x = (width - (card_w*4 + gap*3)) // 2
    for index in range(4):
      x, y = start_x + index*(card_w+gap), 665
      draw.rounded_rectangle((x, y, x+card_w, y+card_h), radius=16,
                             fill=panel_alt, outline=_ui.OUTLINE, width=2)
      if index < len(team):
        char_name = team[index]
        info = (getattr(self.cog, "artifact_pool", {}) or {}).get(char_name, {})
        image_path = info.get("local_image") or _find_image_file_by_stems(
            char_name, str(info.get("game") or "HSR"))
        if image_path and os.path.isfile(image_path):
          try:
            with Image.open(image_path) as source:
              thumb = ImageOps.fit(source.convert("RGB"), (card_w-20, 142),
                                   method=Image.Resampling.LANCZOS, centering=(0.5, 0.12))
            canvas.paste(thumb, (x+10, y+10))
          except Exception:
            image_path = None
        if not image_path:
          draw.text((x+76, y+64), "NO ARTWORK", fill=muted, font=f_small)
        draw.text((x+14, y+164), char_name[:27], fill=primary, font=f_label)
        draw.text((x+14, y+187), str(info.get("game") or "MULTIVERSE").upper(),
                  fill=secondary, font=f_small)
      else:
        draw.text((x+104, y+64), "+", fill=_ui.ON_SUBTLE, font=_load_pil_font(54, True))
        draw.text((x+72, y+142), f"EMPTY SLOT {index+1}", fill=muted, font=f_label)

    draw.text((58, 914), "ASTRIX  •  EVERY WORLD HAS A STORY", fill=muted, font=f_small)
    output = io.BytesIO()
    canvas.save(output, format="PNG", optimize=True)
    return output.getvalue()

  def add_accessible_summary(self, embed: discord.Embed) -> discord.Embed:
    """Mirror key dashboard information in native Discord text for mobile and accessibility."""
    p = self.player
    stones = p.get("stones") or {}
    shard_key = self.cog._shard_key() if hasattr(self.cog, "_shard_key") else "astral_shards"
    shards = int(p.get(shard_key, p.get("astral_shards", p.get("shards", 0))) or 0)
    total = max(1, len(getattr(self.cog, "artifact_pool", {}) or {}))
    restored = len(p.get("completed", []) or [])
    embed.add_field(
        name="Resources",
        value=(
            f"🪙 **{int(p.get('coins', 0)):,}** Coins\n"
            f"💠 **{shards:,}** Astral Shards\n"
            f"🪨 Rough **{int(stones.get('rough', 0) or 0)}**  •  "
            f"✨ Astral **{int(stones.get('astral', 0) or 0)}**\n"
            f"🌟 Primordial **{int(stones.get('primordial', 0) or 0)}**"
        ),
        inline=True,
    )
    embed.add_field(
        name="Progression",
        value=(
            f"🏺 **{restored:,}/{total:,}** restored ({restored / total * 100:.1f}%)\n"
            f"🏛️ Museum Lv. **{int(p.get('museum_lv', 1) or 1)}**  •  "
            f"⛏️ Excavation Lv. **{int(p.get('dig_lv', 1) or 1)}**\n"
            f"🏆 Achievements **{len(p.get('achievements', []) or [])}/{len(ACHIEVEMENTS)}**\n"
            f"🔥 Daily streak **{max(int(p.get('streak', 0) or 0), int(p.get('daily_streak', 0) or 0))} days**"
        ),
        inline=True,
    )
    team = [str(name) for name in (p.get("team") or []) if isinstance(name, str) and name][:4]
    embed.add_field(
        name="Active Team",
        value="  •  ".join(f"**{index}.** {name}" for index, name in enumerate(team, 1)) if team else "No characters assigned yet.",
        inline=False,
    )
    return embed

  def _rebuild_controls(self):
    self.clear_items()
    overview_btn = discord.ui.Button(
        label="Overview", emoji="🪪",
        style=discord.ButtonStyle.primary if self.active_tab == "overview" else discord.ButtonStyle.secondary,
        row=0,
    )
    showcase_btn = discord.ui.Button(
        label="Showcase", emoji="🖼️",
        style=discord.ButtonStyle.primary if self.active_tab == "showcase" else discord.ButtonStyle.secondary,
        row=0,
    )

    async def _overview(interaction: discord.Interaction):
      if not self._is_owner(interaction):
        return await interaction.response.send_message("❌ Open your own profile to navigate this panel.", ephemeral=True)
      self.active_tab = "overview"
      self._rebuild_controls()
      self.overview_image = self._render_profile_dashboard()
      self.overview_embed.set_image(url="attachment://astrix_profile_dashboard.png")
      files = [discord.File(io.BytesIO(self.overview_image), filename="astrix_profile_dashboard.png")]
      await interaction.response.edit_message(embed=self.overview_embed, attachments=files, view=self)

    async def _showcase(interaction: discord.Interaction):
      if not self._is_owner(interaction):
        return await interaction.response.send_message("❌ Open your own profile to navigate this panel.", ephemeral=True)
      self.active_tab = "showcase"
      self._rebuild_controls()
      embed, files = self._build_showcase()
      await interaction.response.edit_message(embed=embed, attachments=files, view=self)

    overview_btn.callback = _overview
    showcase_btn.callback = _showcase
    self.add_item(overview_btn)
    self.add_item(showcase_btn)

    if self.active_tab == "showcase" and self.requester_id == str(self.target_user.id):
      options = []
      featured = set(self.player.get("profile_showcase", []))
      ordered_entries = sorted(
          self.entries,
          key=lambda entry: str(entry.get("name") or "") not in featured,
      )
      for entry in ordered_entries[:25]:
        name = str(entry.get("name") or "")
        if not name:
          continue
        rarity = str(entry.get("rarity") or "Common")
        options.append(discord.SelectOption(
            label=name[:100], value=name,
            description=f"{entry.get('game', 'HSR')} • {rarity}"[:100],
            default=name in featured,
        ))
      if options:
        select = discord.ui.Select(
            placeholder="Choose up to 3 owned items for your Showcase...",
            options=options, min_values=0, max_values=min(3, len(options)), row=1,
        )

        async def _save_showcase(interaction: discord.Interaction):
          if not self._is_owner(interaction):
            return await interaction.response.send_message("❌ Only the account owner can edit this Showcase.", ephemeral=True)
          selected = interaction.data.get("values", [])[:3]
          data = self.cog._load_saves()
          player = self.cog._get_player(self.requester_id, data)
          owned = set(player.get("completed", []))
          player["profile_showcase"] = [name for name in selected if name in owned][:3]
          await self.cog._save_data(data)
          self.player = player
          self._rebuild_controls()
          embed, files = self._build_showcase()
          await interaction.response.edit_message(embed=embed, attachments=files, view=self)
          await interaction.followup.send("✨ Showcase updated.", ephemeral=True)

        select.callback = _save_showcase
        self.add_item(select)

  def _build_showcase(self) -> tuple[discord.Embed, list[discord.File]]:
    data = self.cog._load_saves()
    target_id = str(self.target_user.id)
    player = self.cog._get_player(target_id, data)
    self.player = player
    featured = list(player.get("profile_showcase", []))[:3]
    embed = discord.Embed(
        title=f"🖼️ {self.target_user.display_name}'s Showcase",
        description="A curated display of owned entries from the Multiverse Museum.",
        color=discord.Color.from_rgb(*_ui.PRIMARY),
    )
    embed.set_thumbnail(url=self.target_user.display_avatar.url)
    files: list[discord.File] = []
    panel_file, _ = _panel_discord_file(
        "profile", f"{self.target_user.display_name.upper()}  /  SHOWCASE",
        "A curated display of your most treasured discoveries",
        [f"FEATURED  {len(featured)}/3", "PERSONAL COLLECTION"],
        width=960, filename="astrix_showcase.png",
    )
    files.append(panel_file)
    embed.set_image(url="attachment://astrix_showcase.png")
    if not featured:
      embed.add_field(name="No Featured Items",
                      value="This curator has not selected any showcase entries yet.",
                      inline=False)
      return embed, files

    by_name = {str(e.get("name")): e for e in self.entries}
    for index, name in enumerate(featured, start=1):
      entry = by_name.get(name, {})
      embed.add_field(
          name=f"{index}. {name}",
          value=f"**Game:** {entry.get('game', 'Unknown')} • **Rarity:** {entry.get('rarity', 'Unknown')} • **Type:** {entry.get('section', 'Entry')}",
          inline=False,
      )
    selected_entry = by_name.get(featured[0], {})
    image_path = selected_entry.get("local_image")
    if image_path and os.path.isfile(image_path):
      try:
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", os.path.basename(image_path))
        files.append(discord.File(image_path, filename=safe_name))
        embed.set_image(url=f"attachment://{safe_name}")
      except Exception:
        pass
    elif selected_entry.get("image_url"):
      embed.set_image(url=selected_entry["image_url"])
    return embed, files


class MuseumHubView(discord.ui.View):
  """Unified entry point for ASTRIX's existing interactive game screens."""

  MENU_OPTIONS = [
      ("profile", "Curator Profile", "🪪", "Your collection, stats and showcase"),
      ("index", "Multiverse Index", "📚", "Browse characters, armaments and relics"),
      ("collection", "My Collection", "🔓", "Owned entries and missing discoveries"),
      ("pull", "Summon", "🎲", "View rates, pity and summon options"),
      ("museum", "Museum", "🏛️", "Manage your exhibition and upgrades"),
      ("shop", "Astral Shop", "🛒", "Browse and manage shop items"),
      ("team", "Team Builder", "👥", "Arrange your active lineup and equipment"),
      ("achievements", "Achievements", "🏅", "Milestones and curator titles"),
  ]

  def __init__(self, cog, user_id: int | str, display_name: str = "Curator"):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = str(user_id)
    self.display_name = display_name
    self._rebuild_controls()

  def _rebuild_controls(self):
    self.clear_items()
    options = [
        discord.SelectOption(label=label, value=key, emoji=emoji, description=desc)
        for key, label, emoji, desc in self.MENU_OPTIONS
    ]
    select = discord.ui.Select(
        placeholder="Choose an ASTRIX destination...",
        min_values=1, max_values=1, options=options, row=0,
    )

    async def _open_destination(interaction: discord.Interaction):
      if str(interaction.user.id) != self.uid:
        return await interaction.response.send_message(
            "Only the curator who opened this menu can use its navigation.",
            ephemeral=True,
        )
      await interaction.response.defer()
      try:
        data = self.cog._load_saves()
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
          avatar_bytes = await asyncio.to_thread(
              _fetch_remote_bytes, str(interaction.user.display_avatar.url)
          )
          target_view = CuratorProfileView(
              self.cog, self.uid, interaction.user, embed, entries, player,
              avatar_bytes=avatar_bytes,
          )
          target_view.add_accessible_summary(embed)
          dashboard = target_view._render_profile_dashboard()
          target_view.overview_image = dashboard
          embed.set_image(url="attachment://astrix_profile_dashboard.png")
          files = [discord.File(io.BytesIO(dashboard), filename="astrix_profile_dashboard.png")]

        elif destination == "index":
          target_view = MuseumIndexView(self.cog, int(self.uid))
          embed, files = target_view.build_payload()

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
          target_view = UnlockedCollectionView(
              self.cog, requester_id=self.uid, target_user=interaction.user,
              entries=entries, unlocked_chars=unlocked_chars,
              unlocked_arms=unlocked_arms, fragments=player.get("fragments") or {},
          )
          embed, files = target_view.build_payload()

        elif destination == "pull":
          target_view = PullBannerView(self.cog, user_id=int(self.uid))
          embed, files = target_view.build_payload()

        elif destination == "museum":
          target_view = MuseumView(
              self.cog, int(self.uid), player,
              display_name=interaction.user.display_name,
          )
          embed, files = target_view.build_payload(player=player)

        elif destination == "shop":
          target_view = MuseumShopView(self.cog, int(self.uid), player)
          embed = target_view.build_embed()

        elif destination == "team":
          target_view = TeamView(
              self.cog, int(self.uid), player,
              display_name=interaction.user.display_name,
          )
          embed, files = target_view.build_payload(player=player)

        elif destination == "achievements":
          target_view = AchievementsView(
              int(self.uid), player.get("achievements", []),
              player.get("equipped_title"),
          )
          embed = target_view.build_embed()

        if target_view is None or embed is None:
          raise ValueError("Unknown ASTRIX destination")
        target_view.message = interaction.message
        await interaction.message.edit(
            content=None, embed=embed, attachments=files, view=target_view
        )
      except Exception as exc:
        await interaction.followup.send(
            f"Could not open that ASTRIX screen ({type(exc).__name__}). "
            "Run a menu again and choose another section.",
            ephemeral=True,
        )

    select.callback = _open_destination
    self.add_item(select)

  def build_home_embed(self, player: dict) -> discord.Embed:
    total = max(1, len(getattr(self.cog, "artifact_pool", {})))
    completed = len(player.get("completed", []))
    shard_key = self.cog._shard_key() if hasattr(self.cog, "_shard_key") else "shards"
    embed = discord.Embed(
        title="✦ ASTRIX • MULTIVERSE CONTROL CENTER",
        description=(
            f"Welcome back, **{self.display_name}**.\n"
            "Choose a destination from the menu below to open its interactive panel."
        ),
        color=discord.Color.from_rgb(88, 104, 190),
    )
    embed.add_field(
        name="💠 Your Resources",
        value=f"**{int(player.get('coins', 0)):,}** Coins\n**{int(player.get(shard_key, 0)):,}** Astral Shards",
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
    embed.set_footer(text="ASTRIX • One menu for your entire Multiverse journey")
    return embed
