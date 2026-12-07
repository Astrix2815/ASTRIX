from datetime import datetime, timedelta
from functools import lru_cache
import hashlib
import json
import os
import random
import re
import discord
from discord.ext import commands, tasks
from museum.abilities import (
    compute_team_loadout_buffs,
    format_character_display_name,
    get_team_buffs,
)
from museum.config import (
    ACHIEVEMENT_MAP,
    ACHIEVEMENTS,
    AUTO_EVENT_NAMES,
    DAILY_QUESTS,
    GEODE_STONES,
    PULL_CONFIG,
    SHARD_CURRENCY,
    SHOP_ITEMS,
    TIER_CONFIG,
    TIER_ORDER,
    TITLE_TO_ACH,
    VOTE_URL,
)
from museum.storage import SaveStorage
from museum.views import (
    AchievementsView,
    MuseumIndexView,
    MuseumShopView,
    MuseumView,
    PullBannerView,
    safe_add_fields,
)

try:
  from museum.views import UnlockedCollectionView
except Exception:
  UnlockedCollectionView = None

try:
  from museum.catalog import build_registry
except Exception:
  build_registry = None

CHARACTER_ALIASES: dict[str, str] = {
    "sw999": "Silver Wolf Lv.999",
    "silverwolflv999": "Silver Wolf Lv.999",
    "danhengil": "Dan Heng • Imbibitor Lunae",
    "danhengpt": "Dan Heng • Permansor Terrae",
    "himekonova": "Himeko • Nova",
    "robinsummer": "Robin • Summeretto",
    "waveflair": "Aventurine • Waveflair",
    "theherta": "The Herta",
    "janedoe": "Jane Doe",
    "zhuyuan": "Zhu Yuan",
    "mblade": "Mortenax Blade",
    "sparxie": "Sparxie",
    "hyacine": "Hyacine",
}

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

# Khai báo sẵn danh sách nhân vật & vũ khí cho từng game trước (chưa cần ảnh vẫn có mặt).
# Khi có ảnh mới trong thư mục, hệ thống tự quét và gắn ảnh sau.
PRELOADED_ROSTER: dict[str, dict[str, list[str]]] = {
    "HSR": {
        "Characters": [
            "Jing Yuan",
            "Kafka",
            "Phainon",
            "Robin",
            "Robin • Summeretto",
            "Silver Wolf",
            "Silver Wolf Lv.999",
            "Sparkle",
            "Sunday",
            "Acheron",
            "Firefly",
            "Himeko",
            "Himeko • Nova",
            "Blade",
            "Boothill",
            "Dan Heng • Imbibitor Lunae",
            "The Herta",
            "Hyacine",
        ],
        "Light Cones": [
            "Before Dawn",
            "Patience Is All You Need",
            "Thus Burns the Dawn",
            "Flowing Nightglow",
            "Incessant Rain",
            "Earthly Escapade",
            "A Grounded Ascent",
            "Along the Passing Shore",
            "Where Shall I Go Today",
            "Into the Unreachable Veil",
            "Baptism of Pure Thought",
            "Sailing Towards a Second Life",
        ],
    },
    "GI": {
        "Characters": [
            "Hu Tao",
            "Furina",
            "Arlecchino",
            "Neuvillette",
            "Raiden Shogun",
            "Nahida",
            "Yelan",
            "Zhongli",
            "Kazuha",
            "Alhaitham",
            "Navia",
            "Mavuika",
        ],
        "Weapons": [
            "Staff of Homa",
            "Splendor of Tranquil Waters",
            "Crimson Moon's Semblance",
            "Tome of the Eternal Flow",
            "Engulfing Lightning",
            "A Thousand Floating Dreams",
            "Aqua Simulacra",
            "Freedom-Sworn",
        ],
    },
    "WUWA": {
        "Characters": [
            "Camellya",
            "The Shorekeeper",
            "Changli",
            "Jinhsi",
            "Jiyan",
            "Zhezhi",
            "Carlotta",
            "Zani",
            "Aalto",
            "Baizhi",
            "Calcharo",
            "Encore",
        ],
        "Weapons": [
            "Red Spring",
            "Stellar Symphony",
            "Blazing Brilliance",
            "Ages of Harvest",
            "Verdant Summit",
            "Rime-Draped Sprouts",
            "The Last Dance",
            "Blazing Justice",
        ],
    },
    "ZZZ": {
        "Characters": [
            "Hoshimi Miyabi",
            "Ellen Joe",
            "Zhu Yuan",
            "Jane Doe",
            "Qingyi",
            "Caesar",
            "Burnice",
            "Yanagi",
            "Lighter",
            "Evelyn",
            "Astra Yao",
            "Anby",
        ],
        "W-Engines": [
            "Hailstorm Shrine",
            "Deep Sea Visitor",
            "Riot Suppressor",
            "Sharpgaze",
            "Ice-Jade Teapot",
            "Tusks of Fury",
            "Flamemaker Shaker",
            "Timeweaver",
        ],
    },
    "AE": {
        "Characters": [
            "Endministrator",
            "Perlica",
            "Chen Qianyu",
            "Wulfgard",
            "Avywenna",
            "Gilberta",
            "Lifeng",
            "Snowshine",
            "Da Pan",
            "Ember",
            "Ardelia",
            "Pogranichnik",
        ],
        "Armaments": [
            "Thermite Cutter",
            "Wedge",
            "Grand Vision",
            "JET",
            "Forge of the Sky",
            "Never Rest",
            "Crucible",
            "Oath",
        ],
    },
}


@lru_cache(maxsize=2048)
def _norm_slug(text: str) -> str:
  return re.sub(r"[^a-z0-9]", "", (text or "").strip().lower())


def _item_tier_key(game: str, section: str, name: str) -> str:
  sec_low = (section or "Characters").strip().lower()
  sec_group = "armaments" if sec_low in ARMAMENT_SECTIONS else sec_low
  return (
      f"{(game or 'HSR').strip().upper()}::{sec_group}::{_norm_slug(name)}"
  )


def _default_registry() -> tuple[dict[str, dict], list[dict]]:
  entries: list[dict] = []
  pool: dict[str, dict] = {}
  default_tier = (
      TIER_ORDER[len(TIER_ORDER) // 2] if TIER_ORDER else "Common"
  )

  for game_code, sections in PRELOADED_ROSTER.items():
    for sec_name, names in sections.items():
      is_arm = sec_name.lower() in ARMAMENT_SECTIONS
      for raw_name in names:
        clean_name = " ".join(str(raw_name).strip().split())
        if not clean_name or clean_name in pool:
          continue
        subtitle = (
            f"{game_code} Armament / Signature"
            if is_arm
            else f"{game_code} Character"
        )
        lore = (
            f"{subtitle} — {clean_name}. Auto-synced with local/repo assets"
            " as soon as images are added."
        )
        entry = {
            "name": clean_name,
            "game": game_code,
            "section": sec_name,
            "rarity": default_tier,
            "subtitle": subtitle,
            "lore": lore,
            "local_image": None,
        }
        entries.append(entry)
        pool[clean_name] = {
            "game": game_code,
            "rarity": default_tier,
            "section": sec_name,
            "local_image": None,
        }

  return pool, entries


class MuseumGame(commands.Cog):

  def __init__(self, bot: commands.Bot):
    self.bot = bot
    self.save_file = "museum_saves.json"
    self.storage = SaveStorage(self.save_file)
    self.tier_store_file = os.path.join("data", "balanced_tiers.json")
    self.github_token = os.getenv("GITHUB_TOKEN") or os.getenv("astrix_save")
    self.github_repo = os.getenv("GITHUB_REPO", "")
    self.github_raw = os.getenv("GITHUB_RAW_BASE", "").rstrip("/")
    self.event_channel_id = int(os.getenv("EVENT_CHANNEL_ID", "0"))

    self.artifact_pool: dict[str, dict] = {}
    self.index_entries: list[dict] = []
    self._registry_synced = False
    self._tier_cache_key: tuple[int, int] | None = None
    self._by_tier: dict[str, list[str]] = {}
    self._all_pool_keys: list[str] = []
    self._alias_cache: dict[str, dict[str, str]] | None = None

    self._sync_character_registry(force=True)
    self.auto_geode_event_task.start()

  def _merge_preloaded_roster(self):
    """Đảm bảo mọi nhân vật & vũ khí đã khai báo sẵn đều có mặt kể cả khi chưa có ảnh."""
    if not isinstance(self.artifact_pool, dict):
      self.artifact_pool = {}
    if not isinstance(self.index_entries, list):
      self.index_entries = []

    existing_slugs = {_norm_slug(k) for k in self.artifact_pool.keys()}
    default_tier = (
        TIER_ORDER[len(TIER_ORDER) // 2] if TIER_ORDER else "Common"
    )

    for game_code, sections in PRELOADED_ROSTER.items():
      for sec_name, names in sections.items():
        is_arm = sec_name.lower() in ARMAMENT_SECTIONS
        for raw_name in names:
          clean_name = " ".join(str(raw_name).strip().split())
          sl = _norm_slug(clean_name)
          if not clean_name or sl in existing_slugs:
            continue
          existing_slugs.add(sl)
          subtitle = (
              f"{game_code} Armament / Signature"
              if is_arm
              else f"{game_code} Character"
          )
          lore = (
              f"{subtitle} — {clean_name}. Image will attach automatically when"
              " added."
          )
          self.artifact_pool[clean_name] = {
              "game": game_code,
              "rarity": default_tier,
              "section": sec_name,
              "local_image": None,
          }
          self.index_entries.append({
              "name": clean_name,
              "game": game_code,
              "section": sec_name,
              "rarity": default_tier,
              "subtitle": subtitle,
              "lore": lore,
              "local_image": None,
          })

  def _load_saved_tiers(self) -> dict[str, str]:
    saved: dict[str, str] = {}
    if os.path.isfile(self.tier_store_file):
      try:
        with open(self.tier_store_file, "r", encoding="utf-8") as f:
          raw = json.load(f)
        if isinstance(raw, dict):
          saved = {
              str(k): str(v) for k, v in raw.items() if v in TIER_ORDER
          }
      except Exception:
        saved = {}

    # Đồng bộ thêm tier nếu đã từng lưu trong museum_saves.json
    try:
      save_data = self.storage.load()
      if isinstance(save_data, dict) and isinstance(
          save_data.get("_assigned_tiers"), dict
      ):
        for k, v in save_data["_assigned_tiers"].items():
          if v in TIER_ORDER and k not in saved:
            saved[str(k)] = str(v)
    except Exception:
      pass
    return saved

  def _persist_tiers(self, tier_map: dict[str, str]):
    try:
      os.makedirs(os.path.dirname(self.tier_store_file), exist_ok=True)
      with open(self.tier_store_file, "w", encoding="utf-8") as f:
        json.dump(tier_map, f, ensure_ascii=False, indent=2, sort_keys=True)
    except Exception:
      pass

  def _apply_balanced_tiers(self):
    """Chia đều số lượng nhân vật/vũ khí giữa các Tier theo từng game & nhóm, giữ cố định món cũ."""
    if not TIER_ORDER or not isinstance(self.artifact_pool, dict):
      return
    tiers = list(TIER_ORDER)
    saved = self._load_saved_tiers()

    index_by_slug: dict[str, dict] = {}
    for ent in self.index_entries:
      if isinstance(ent, dict) and ent.get("name"):
        sl = _norm_slug(str(ent["name"]))
        if sl and sl not in index_by_slug:
          index_by_slug[sl] = ent

    # Đếm số lượng hiện có trong từng (game, group, tier)
    counts: dict[tuple[str, str, str], int] = {}
    all_items: list[tuple[str, dict]] = []
    for name, info in self.artifact_pool.items():
      if not isinstance(info, dict):
        continue
      game_up = str(info.get("game") or "HSR").upper()
      sec_str = str(info.get("section") or "Characters")
      sec_grp = (
          "armaments"
          if sec_str.strip().lower() in ARMAMENT_SECTIONS
          else sec_str.strip().lower()
      )
      t_key = _item_tier_key(game_up, sec_str, name)
      all_items.append((name, info))
      if t_key in saved and saved[t_key] in tiers:
        grp = (game_up, sec_grp, saved[t_key])
        counts[grp] = counts.get(grp, 0) + 1

    # Sắp xếp ổn định theo hash của key để thêm mới không làm xáo trộn thứ tự cũ
    all_items.sort(
        key=lambda pair: hashlib.sha256(
            _item_tier_key(
                str(pair[1].get("game") or "HSR"),
                str(pair[1].get("section") or "Characters"),
                pair[0],
            ).encode("utf-8")
        ).hexdigest()
    )

    changed = False
    for name, info in all_items:
      game_up = str(info.get("game") or "HSR").upper()
      sec_str = str(info.get("section") or "Characters")
      sec_grp = (
          "armaments"
          if sec_str.strip().lower() in ARMAMENT_SECTIONS
          else sec_str.strip().lower()
      )
      t_key = _item_tier_key(game_up, sec_str, name)

      if t_key in saved and saved[t_key] in tiers:
        chosen_tier = saved[t_key]
      else:
        chosen_tier = min(
            tiers,
            key=lambda t: (
                counts.get((game_up, sec_grp, t), 0),
                tiers.index(t),
            ),
        )
        saved[t_key] = chosen_tier
        counts[(game_up, sec_grp, chosen_tier)] = (
            counts.get((game_up, sec_grp, chosen_tier), 0) + 1
        )
        changed = True

      info["rarity"] = chosen_tier
      ent = index_by_slug.get(_norm_slug(name))
      if isinstance(ent, dict):
        ent["rarity"] = chosen_tier

    if changed:
      self._persist_tiers(saved)

  def _sync_image_assets_to_registry(self):
    if not isinstance(self.artifact_pool, dict):
      self.artifact_pool = {}
    if not isinstance(self.index_entries, list):
      self.index_entries = []

    slug_to_pool_name: dict[str, str] = {}
    for name in self.artifact_pool.keys():
      sl = _norm_slug(name)
      if sl and sl not in slug_to_pool_name:
        slug_to_pool_name[sl] = name

    index_by_slug: dict[str, dict] = {}
    for ent in self.index_entries:
      if isinstance(ent, dict) and ent.get("name"):
        sl = _norm_slug(str(ent["name"]))
        if sl and sl not in index_by_slug:
          index_by_slug[sl] = ent

    exts = (".png", ".jpg", ".jpeg", ".webp")
    roots = ["images", "assets"]
    default_tier = (
        TIER_ORDER[len(TIER_ORDER) // 2] if TIER_ORDER else "Common"
    )

    for root_dir in roots:
      if not os.path.isdir(root_dir):
        continue
      for game_dir in sorted(os.listdir(root_dir)):
        char_dir = os.path.join(root_dir, game_dir, "character")
        if not os.path.isdir(char_dir):
          continue
        game_code = game_dir.upper()
        for fname in sorted(os.listdir(char_dir)):
          if not fname.lower().endswith(exts):
            continue
          full_path = os.path.join(char_dir, fname)
          stem = os.path.splitext(fname)[0]
          sl = _norm_slug(stem)
          if not sl:
            continue

          aliased_target = CHARACTER_ALIASES.get(sl)
          existing_name = (
              aliased_target
              if aliased_target and aliased_target in self.artifact_pool
              else slug_to_pool_name.get(sl)
          )
          if existing_name:
            self.artifact_pool[existing_name]["local_image"] = full_path
            self.artifact_pool[existing_name]["section"] = "Characters"
            target_sl = _norm_slug(existing_name)
            if target_sl in index_by_slug:
              index_by_slug[target_sl]["local_image"] = full_path
            if sl in index_by_slug:
              index_by_slug[sl]["local_image"] = full_path
            continue

          disp_name = aliased_target or " ".join(
              part.capitalize()
              for part in re.split(r"[_\-\s]+", stem.strip())
              if part
          )
          if not disp_name:
            continue

          rarity = "Mythic" if sl == "sw999" else default_tier
          self.artifact_pool[disp_name] = {
              "game": game_code,
              "rarity": rarity,
              "section": "Characters",
              "local_image": full_path,
          }
          slug_to_pool_name[sl] = disp_name
          slug_to_pool_name[_norm_slug(disp_name)] = disp_name

          disp_sl = _norm_slug(disp_name)
          if disp_sl in index_by_slug:
            index_by_slug[disp_sl]["local_image"] = full_path
          elif sl not in index_by_slug:
            new_ent = {
                "name": disp_name,
                "game": game_code,
                "section": "Characters",
                "rarity": rarity,
                "subtitle": f"{game_code} Character",
                "lore": f"Character from {game_code} ({disp_name}).",
                "local_image": full_path,
            }
            self.index_entries.append(new_ent)
            index_by_slug[disp_sl] = new_ent

  def _sync_character_registry(self, force: bool = False):
    if self._registry_synced and not force:
      return
    loaded_from_catalog = False
    if callable(build_registry):
      try:
        pool, entries = build_registry()
        if pool and entries:
          self.artifact_pool = pool
          self.index_entries = entries
          loaded_from_catalog = True
      except Exception as e:
        print(f"[Catalog Registry Warning]: {e}")

    if not loaded_from_catalog:
      self.artifact_pool, self.index_entries = _default_registry()

    self._merge_preloaded_roster()
    self._sync_image_assets_to_registry()
    self._apply_balanced_tiers()
    self._registry_synced = True
    self._tier_cache_key = None
    self._refresh_tier_cache()
