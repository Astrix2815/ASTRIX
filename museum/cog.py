import asyncio
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import io
import json
import os
import random
import re
import discord
from museum.interaction_ui import AstrixView, AstrixLayoutView, AstrixModal
from discord.ext import commands, tasks
from museum import pity as pity_lib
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
    WEEKLY_QUESTS,
    GEODE_STONES,
    PULL_CONFIG,
    SHARD_CURRENCY,
    SHOP_ITEMS,
    TIER_CONFIG,
    TIER_ORDER,
    TITLE_TO_ACH,
    VOTE_URL,
    DIG_REST_HOURS,
)
from museum.storage import SaveStorage
from museum.community_timezone import validate_timezone, get_timezone as get_iana_timezone
from museum.timezone_view import TimezoneSelectView
from museum.i18n import LANGUAGES, normalize_language, language_text, ui_text, localize_embed, localize_view, localize_modal
from museum.phone_mode import (
    PhoneTextPager, PhoneOverviewView, is_phone_mode, set_phone_mode,
    build_phone_overview_embed, build_phone_overview_content,
)
from museum.ui_policy import disable_view, defer_interaction, interaction_is_done, single_flight_view_callback
from museum.automation import build_best_armament_loadout
from museum.economy import daily_streak_for_claim, expedition_elapsed_hours, parse_pull_arguments, player_local_date, geode_drop_weights, geode_full_unlock_chance
from museum.quest_periods import weekly_period_key
from museum.redeem import (REDEEM_CODES, ACTIVE_REDEEM_CODES, normalize_redeem_code, ANNOUNCEMENT_CHANNEL_ID, ANNOUNCEMENT_ROLE_ID, REDEEM_CAMPAIGN_ID, REDEEM_CAMPAIGN_CODE, REDEEM_EXPIRES_AT)
from museum.resonance import (
    build_recommendation_embed,
    get_recommendations,
    owned_recommendations,
)
from museum.build_view import BuildCharacterPickerView, BuildGuideView
from museum.catalog import (
    ASTRIX_CURIO_ARCHIVE,
    find_local_artwork,
    get_curio_description,
    required_fragments_for_entry,
)
from museum.economy_simulation import build_live_supply_crate_balance_report
from museum.progression_simulation import build_progression_upgrade_report
from museum.gameplay_balance_audit import build_gameplay_balance_report

from museum.views import (
    AchievementsView,
    TitleCatalogView,
    MuseumIndexView,
    MuseumShopView,
    MuseumView,
    MuseumUpgradeConfirmView,
    build_upgrade_confirmation_embed,
    InventoryView,
    PullBannerView,
    MuseumHubView,
    CuratorProfileView,
    SectionedUnlockView,
    SectionedIndexView,
    SectionedMuseumView,
    GeodeView,
    GeodeSectionView,
    GeodeCrackResultsView,
    _fetch_remote_bytes,
    _read_profile_avatar,
    safe_add_fields,
)

from museum.views import UnlockedCollectionView


async def _disable_cog_view_on_timeout(view):
  """Disable controls and update the message without reusing consumed files."""
  disable_view(view)
  message = getattr(view, "message", None)
  if message is not None:
    try:
      await message.edit(view=view)
    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
      pass

_ASTRIX_CURIO_IDS = frozenset(str(item.get("id") or "") for item in ASTRIX_CURIO_ARCHIVE)

try:
  from museum.catalog import (
      build_registry,
      get_canonical_character_rarity,
  )
except Exception:
  build_registry = None
  get_canonical_character_rarity = None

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

# Khai báo sẵn tên nhân vật & vũ khí cho từng game trước (chưa có ảnh vẫn hoạt động).
# Khi có file ảnh mới thêm vào thư mục, hệ thống tự quét và gắn ảnh vào sau.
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
            "Saber",
            "Acheron",
            "Firefly",
            "Himeko",
            "Himeko • Nova",
            "Blade",
            "Boothill",
            "Dan Heng • Imbibitor Lunae",
            "The Herta",
            "Hyacine",
            "Aventurine",
            "Aglaea",
            "Castorice",
            "Cipher",
            "Cyrene",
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
  entries = [
      {
          "name": "Sunday",
          "game": "HSR",
          "section": "Characters",
          "rarity": "Legendary",
          "subtitle": "Harmony • Support",
          "lore": (
              "Harmony Support • SPD 134+/160+, Crit DMG 180-220%+ • 4pc"
              " Sacerdos' Relived Ordeal + 2pc Lushaka/Broken Keel."
          ),
      },
      {
          "name": "Robin",
          "game": "HSR",
          "section": "Characters",
          "rarity": "Legendary",
          "subtitle": "Harmony • FuA / Hypercarry",
          "lore": (
              "Harmony Support • ATK 3000-4400+, SPD 120+, ERR Rope • FuA &"
              " Hypercarry buffer."
          ),
      },
      {
          "name": "Saber",
          "game": "HSR",
          "section": "Characters",
          "rarity": "Mythic",
          "subtitle": "Destruction • Carry",
          "lore": (
              "Destruction DPS • ATK 2600-3000+, Crit Rate 80-100%, Crit DMG"
              " 150-180%+, SPD 135 • 4pc Wavestrider Captain."
          ),
      },
      {
          "name": "A Grounded Ascent",
          "game": "HSR",
          "section": "Light Cones",
          "rarity": "Mythic",
          "subtitle": "Sunday",
          "lore": "5-star Harmony Light Cone • Energy & DMG boost on Skill/Ult.",
      },
      {
          "name": "Sacerdos' Relived Ordeal",
          "game": "HSR",
          "section": "Relics",
          "rarity": "Epic",
          "subtitle": "Support Cavern Set",
          "lore": (
              "4-pc Cavern Relic • Boosts ally Crit DMG when using Skill on a"
              " single target."
          ),
      },
      {
          "name": "Wavestrider Captain",
          "game": "HSR",
          "section": "Relics",
          "rarity": "Mythic",
          "subtitle": "Destruction / Crit Cavern Set",
          "lore": (
              "4-pc Cavern Relic • Boosts Crit DMG and ATK stacking when"
              " triggered by allies/abilities."
          ),
      },
      {
          "name": "The Wind-Soaring Valorous",
          "game": "HSR",
          "section": "Relics",
          "rarity": "Legendary",
          "subtitle": "Follow-Up / DPS Cavern Set",
          "lore": (
              "4-pc Cavern Relic • Grants ATK% and boosts Follow-Up Attack"
              " DMG plus Ultimate DMG."
          ),
      },
      {
          "name": "Longevous Disciple",
          "game": "HSR",
          "section": "Relics",
          "rarity": "Epic",
          "subtitle": "HP-Scaling Cavern Set",
          "lore": (
              "4-pc Cavern Relic • Increases Max HP and stacks Crit Rate when"
              " taking hits or losing HP."
          ),
      },
      {
          "name": "Eagle of Twilight Line",
          "game": "HSR",
          "section": "Relics",
          "rarity": "Epic",
          "subtitle": "Wind / Action Advance Cavern Set",
          "lore": (
              "4-pc Cavern Relic • Boosts Wind DMG and advances wearer action"
              " after using Ultimate."
          ),
      },
      {
          "name": "Lushaka, the Sunken Seas",
          "game": "HSR",
          "section": "Relics",
          "rarity": "Epic",
          "subtitle": "ERR / Support Planar Set",
          "lore": (
              "2-pc Planar Ornament • Grants Energy Regeneration Rate and buffs"
              " ATK for slot 1 ally."
          ),
      },
      {
          "name": "Duran, Dynasty of Running Wolves",
          "game": "HSR",
          "section": "Relics",
          "rarity": "Legendary",
          "subtitle": "Follow-Up Planar Set",
          "lore": (
              "2-pc Planar Ornament • Stacks Follow-Up DMG and grants Crit DMG"
              " at max stacks."
          ),
      },
      {
          "name": "Broken Keel",
          "game": "HSR",
          "section": "Relics",
          "rarity": "Rare",
          "subtitle": "Effect RES / Team Crit DMG Planar",
          "lore": (
              "2-pc Planar Ornament • Grants Effect RES and boosts all allies'"
              " Crit DMG once threshold is met."
          ),
      },
      {
          "name": "Rutilant Arena",
          "game": "HSR",
          "section": "Relics",
          "rarity": "Legendary",
          "subtitle": "Basic / Skill DPS Planar Set",
          "lore": (
              "2-pc Planar Ornament • Boosts Crit Rate and enhances Basic ATK &"
              " Skill DMG at 70%+ Crit Rate."
          ),
      },
      {
          "name": "Ruan Mei's Oddity",
          "game": "HSR",
          "section": "Curios",
          "rarity": "Mythic",
          "subtitle": "Simulated Universe Curio",
          "lore": (
              "Simulated Universe Curio • Grants potent combat/blessings"
              " advantage in runs."
          ),
      },
      {
          "name": "Cosmic Big Lotto",
          "game": "HSR",
          "section": "Curios",
          "rarity": "Legendary",
          "subtitle": "Simulated Universe Curio",
          "lore": (
              "Simulated Universe Curio • High-risk, high-reward draw for"
              " Cosmic Fragments and Curios."
          ),
      },
      {
          "name": "Angel Type I to III",
          "game": "HSR",
          "section": "Curios",
          "rarity": "Epic",
          "subtitle": "Simulated Universe Curio",
          "lore": (
              "Simulated Universe Curio • Boosts offensive output and"
              " blessing synergy."
          ),
      },
  ]
  pool = {
      e["name"]: {
          "game": e["game"],
          "rarity": e["rarity"],
          "section": e["section"],
          "local_image": e.get("local_image"),
      }
      for e in entries
  }
  return pool, entries


class RedeemCodeCopyView(AstrixView):
  """Buttons reveal a private, copy-ready code to the clicking user."""
  def __init__(self):
    super().__init__(timeout=None)
    for code in ACTIVE_REDEEM_CODES:
      button = discord.ui.Button(
          label=f"Copy {code}",
          style=discord.ButtonStyle.primary,
          custom_id=f"astrix:redeem:copy:{code.lower()}",
          row=0,
      )
      async def copy_code(interaction: discord.Interaction, value=code):
        language = "en"
        client = getattr(interaction, "client", None)
        cog = client.get_cog("MuseumGame") if client and hasattr(client, "get_cog") else None
        if cog is not None:
          try:
            snapshot_loader = getattr(cog, "_load_player_snapshot", None)
            if callable(snapshot_loader):
              player = await asyncio.to_thread(snapshot_loader, str(interaction.user.id))
            else:
              data = await asyncio.to_thread(cog._load_saves)
              player = cog._get_player(str(interaction.user.id), data)
            language = normalize_language((player or {}).get("language", "en"))
          except Exception:
            # Copy remains available even if player storage cannot be read.
            language = "en"
        copy_template = (
            "Your redeem code:\n"
            + chr(96) * 3 + "{value}" + chr(96) * 3
            + "\nUse " + chr(96) + "/redeem {value}" + chr(96)
            + " or " + chr(96) + "a redeem {value}" + chr(96) + "."
        )
        await interaction.response.send_message(
            ui_text(language, copy_template).format(value=value),
            ephemeral=True,
        )
      button.callback = copy_code
      self.add_item(button)

class MuseumGame(commands.Cog):

  async def interaction_check(self, interaction: discord.Interaction) -> bool:
    # ASTRIX is a public bot. Discord category IDs are guild-local and must
    # never be used as an access-control boundary for public Museum commands.
    # Owner-only operations retain their own @commands.is_owner checks.
    return True

  async def cog_check(self, ctx: commands.Context) -> bool:
    # Channel placement is a server preference, not command authorization.
    # Each privileged command enforces its own owner/permission checks.
    return True

  def __init__(self, bot: commands.Bot):
    globals()["discord"] = discord
    self.bot = bot
    self.save_file = "museum_saves.json"
    self.storage = SaveStorage(self.save_file)
    self.tier_store_file = os.path.join("data", "balanced_tiers.json")
    self.github_token = os.getenv("GITHUB_TOKEN") or os.getenv("astrix_save")
    self.github_repo = os.getenv("GITHUB_REPO", "")
    self.github_raw = os.getenv("GITHUB_RAW_BASE", "").rstrip("/")
    try:
      self.event_channel_id = int((os.getenv("EVENT_CHANNEL_ID") or "0").strip())
    except ValueError:
      self.event_channel_id = 0

    self.artifact_pool: dict[str, dict] = {}
    self.index_entries: list[dict] = []
    self._registry_synced = False
    self._tier_cache_key: tuple[int, int] | None = None
    self._by_tier: dict[str, list[str]] = {}
    self._all_pool_keys: list[str] = []
    self._redeem_announcement_checked = False
    self._redeem_view_registered = False

    self._legacy_curio_names: frozenset[str] = frozenset()
    self._sync_character_registry(force=True)

  async def cog_load(self):
    # discord.py calls cog_load from its async extension lifecycle. Start the
    # background loop here rather than in __init__, where no event loop is
    # guaranteed to exist (and where synchronous test/utility construction
    # must remain safe).
    if not self.auto_geode_event_task.is_running():
      self.auto_geode_event_task.start()

    # A Neon database already containing data is restored by initialize_postgres.
    # On a fresh database, the current JSON/verified GitHub snapshot is migrated.
    if getattr(self.bot, "_astrix_save_pulled", False):
      await self.storage.initialize_postgres()
      await self._cleanup_legacy_curio_saves()
      if not self.cooldown_dm_task.is_running():
        self.cooldown_dm_task.start()
      return

    # Kéo save mới nhất từ GitHub một lần khi bot khởi động (tránh rollback khi
    # container được tạo lại từ image cũ rồi ghi đè backup trên GitHub).
    if getattr(self.bot, "_astrix_save_pulled", False):
      return
    if not (self.storage.github_token and self.storage.github_repo):
      print(
          "[ASTRIX] Private GitHub backup is not configured: "
          f"repo_set={bool(self.storage.github_repo)}, token_set={bool(self.storage.github_token)}."
      )
      await self.storage.initialize_postgres()
      await self._cleanup_legacy_curio_saves()
      self.bot._astrix_save_pulled = True
      if not self.cooldown_dm_task.is_running():
        self.cooldown_dm_task.start()
      return
    print(
        "[ASTRIX] Checking private player backup: "
        f"repo={self.storage.github_repo}, local_save={self.storage.save_file}."
    )
    res = None
    for attempt in range(2):
      try:
        res = await self.storage.pull_from_github()
      except Exception as e:
        print(f"[ASTRIX] GitHub startup pull warning: {e}")
        self.storage.last_pull_failed = True
      if res or not self.storage.last_pull_failed:
        break
      if attempt == 0:
        await asyncio.sleep(3)
    if res:
      print(f"[ASTRIX] Pulled {len(res)} save entries from GitHub.")
    elif self.storage.last_pull_failed:
      self.storage.push_blocked = True
      print(
          "[ASTRIX] WARNING: GitHub startup pull failed. Auto-backup pushes are"
          " paused so a stale local save cannot overwrite the remote backup;"
          " restart the bot once GitHub is reachable."
      )
    elif self.storage.remote_conflict_detected:
      print(
          "[ASTRIX] WARNING: local and private GitHub saves differ. The local "
          "save remains active and the remote snapshot was preserved beside it "
          f"at {self.storage.remote_conflict_path}. Automatic backup is paused "
          "until the two copies are reviewed and reconciled."
      )
    elif self.storage.github_remote_missing:
      # First-time setup: seed the empty private repository from the existing
      # persistent volume instead of waiting for a future player save event.
      if await self.storage.seed_github_backup_from_local():
        print("[ASTRIX] Seeded the private GitHub backup from the persistent local save.")
    # Initialize Neon only after the existing private-backup pull has had
    # a chance to restore the newest known-good snapshot.
    await self.storage.initialize_postgres()
    await self._cleanup_legacy_curio_saves()
    self.bot._astrix_save_pulled = True
    if not self.cooldown_dm_task.is_running():
      self.cooldown_dm_task.start()

  async def cog_unload(self):
    self.auto_geode_event_task.cancel()
    self.cooldown_dm_task.cancel()
    await self.storage.close()

  @staticmethod
  def _is_duplicate_in_team(
      team: list[str], candidate: str, exclude_idx: int | None = None
  ) -> int | None:
    cand_norm = _norm_slug(format_character_display_name(candidate))
    if not cand_norm:
      return None
    for idx, member in enumerate(team):
      if exclude_idx is not None and idx == exclude_idx:
        continue
      if not isinstance(member, str) or not member.strip():
        continue
      if _norm_slug(format_character_display_name(member)) == cand_norm:
        return idx
    return None

  def _refresh_tier_cache(self):
    # Supply Crates contain playable Characters, Armaments and the new
    # first-party ASTRIX Curio archive only. Imported game Curios/Relics are
    # catalogue reference data and must never leak into the live pull pool.
    key = (id(self.artifact_pool), len(self.artifact_pool))
    if self._tier_cache_key == key:
      return
    by_tier: dict[str, list[str]] = {t: [] for t in TIER_ORDER}
    all_keys: list[str] = []
    for name, info in self.artifact_pool.items():
      if not isinstance(info, dict):
        continue
      section = str(info.get("section") or "").strip().lower()
      game = str(info.get("game") or "").strip().upper()
      is_character = section in {"character", "characters"}
      is_armament = section in ARMAMENT_SECTIONS
      is_astrix_curio = (
          game == "ASTRIX"
          and section in {"curio", "curios"}
          and str(info.get("id") or "").startswith("CUR-")
      )
      if not (is_character or is_armament or is_astrix_curio):
        continue
      all_keys.append(name)
      rarity = info.get("rarity", "Common")
      if rarity in by_tier:
        by_tier[rarity].append(name)
      else:
        by_tier["Common"].append(name)
    self._by_tier = by_tier
    self._all_pool_keys = all_keys
    self._tier_cache_key = key

  def _merge_preloaded_roster(self):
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
    # Also keep the tier map inside the main save, which is backed up to
    # GitHub. The local data/ file is lost whenever the container is rebuilt,
    # which used to reshuffle item rarities after a redeploy.
    try:
      save_data = self.storage.load()
      if (
          isinstance(save_data, dict)
          and save_data
          and save_data.get("_assigned_tiers") != tier_map
      ):
        save_data["_assigned_tiers"] = dict(tier_map)
        self.storage.save_sync(save_data)
    except Exception as e:
      print(f"[ASTRIX] Tier persist warning: {e}")
    try:
      os.makedirs(os.path.dirname(self.tier_store_file), exist_ok=True)
      with open(self.tier_store_file, "w", encoding="utf-8") as f:
        json.dump(tier_map, f, ensure_ascii=False, indent=2, sort_keys=True)
    except Exception:
      pass

  def _apply_balanced_tiers(self):
    """Keep catalog rarity authoritative; balance only entries without metadata."""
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

    counts: dict[tuple[str, str, str], int] = {}
    pending: list[tuple[str, dict, str, str, str]] = []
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
      key = _item_tier_key(game_up, sec_str, name)
      current = info.get("rarity")
      canonical = (
          get_canonical_character_rarity(name)
          if sec_str.strip().lower() in {"character", "characters"}
          and callable(get_canonical_character_rarity)
          else None
      )

      # Curated catalog rarity always wins over historical auto-balanced data.
      if canonical in tiers:
        chosen = canonical
      elif current in tiers:
        chosen = current
      elif saved.get(key) in tiers:
        chosen = saved[key]
      else:
        chosen = None

      if chosen:
        info["rarity"] = chosen
        saved[key] = chosen
        counts[(game_up, sec_grp, chosen)] = (
            counts.get((game_up, sec_grp, chosen), 0) + 1
        )
        ent = index_by_slug.get(_norm_slug(name))
        if isinstance(ent, dict):
          ent["rarity"] = chosen
      else:
        pending.append((name, info, game_up, sec_grp, key))

    changed = False
    for name, info, game_up, sec_grp, key in pending:
      chosen = min(
          tiers,
          key=lambda tier: (
              counts.get((game_up, sec_grp, tier), 0),
              tiers.index(tier),
          ),
      )
      info["rarity"] = chosen
      saved[key] = chosen
      counts[(game_up, sec_grp, chosen)] = (
          counts.get((game_up, sec_grp, chosen), 0) + 1
      )
      ent = index_by_slug.get(_norm_slug(name))
      if isinstance(ent, dict):
        ent["rarity"] = chosen
      changed = True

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

    # The file-backed registry already includes versioned game rosters and
    # armaments. PRELOADED_ROSTER is now only a last-resort compatibility
    # source for installations whose JSON catalog cannot be loaded.
    if not loaded_from_catalog:
      self._merge_preloaded_roster()
    # The Museum's curated collection is the original 30-item ASTRIX archive.
    # Game relic sets remain available to their own systems, but are not Museum
    # exhibits. Register the curated records with stable CUR-### IDs and artwork.
    for archive_item in ASTRIX_CURIO_ARCHIVE:
      name = str(archive_item.get("name") or "").strip()
      curio_id = str(archive_item.get("id") or "").strip()
      if not name or not curio_id:
        continue
      info = {
          "id": curio_id,
          "game": "ASTRIX",
          "section": "Curios",
          "category": str(archive_item.get("category") or "Curios"),
          "rarity": "Common",
      }
      info["description"] = get_curio_description(name, info)
      info["lore"] = info["description"]
      info["local_image"] = find_local_artwork(name, info)
      self.artifact_pool[name] = info
      if not any(
          isinstance(entry, dict)
          and _norm_slug(str(entry.get("name") or "")) == _norm_slug(name)
          and str(entry.get("id") or "") == curio_id
          for entry in self.index_entries
      ):
        self.index_entries.append({
            **info,
            "name": name,
            "subtitle": info["category"],
            "lore": info["description"],
        })
    # Capture exact legacy Curio names before removing them so obsolete
    # player fragments/exhibits can be migrated out of persistent saves.
    legacy_sections = {"curio", "curios", "relic", "relics", "artifact", "artifacts", "relic sets"}
    legacy_names = set()
    for name, info in self.artifact_pool.items():
      if (
          isinstance(info, dict)
          and str(info.get("section") or "").strip().lower() in legacy_sections
          and not (
              str(info.get("game") or "").strip().upper() == "ASTRIX"
              and str(info.get("id") or "") in _ASTRIX_CURIO_IDS
          )
      ):
        legacy_names.add(_norm_slug(str(name)))
    for entry in self.index_entries:
      if (
          isinstance(entry, dict)
          and str(entry.get("section") or "").strip().lower() in legacy_sections
          and not (
              str(entry.get("game") or "").strip().upper() == "ASTRIX"
              and str(entry.get("id") or "") in _ASTRIX_CURIO_IDS
          )
      ):
        legacy_names.add(_norm_slug(str(entry.get("name") or "")))
    self._legacy_curio_names = frozenset(name for name in legacy_names if name)

    # The Museum owns exactly the 30 first-party ASTRIX Curios. Imported
    # game relic/Curio sets remain in their source data for Build guides, but
    # are excluded from the Museum and collection registry.
    self.artifact_pool = {
        name: info for name, info in self.artifact_pool.items()
        if not (
            isinstance(info, dict)
            and str(info.get("section") or "").strip().lower()
            in {"curio", "curios", "relic", "relics", "artifact", "artifacts", "relic sets"}
            and not (
                str(info.get("game") or "").strip().upper() == "ASTRIX"
                and str(info.get("id") or "") in _ASTRIX_CURIO_IDS
            )
        )
    }
    self.index_entries = [
        entry for entry in self.index_entries
        if not (
            isinstance(entry, dict)
            and str(entry.get("section") or "").strip().lower()
            in {"curio", "curios", "relic", "relics", "artifact", "artifacts", "relic sets"}
            and not (
                str(entry.get("game") or "").strip().upper() == "ASTRIX"
                and str(entry.get("id") or "") in _ASTRIX_CURIO_IDS
            )
        )
    ]
    self._sync_image_assets_to_registry()
    self._apply_balanced_tiers()
    self._registry_synced = True
    self._tier_cache_key = None
    self._refresh_tier_cache()

  def _user_lock(self, uid) -> asyncio.Lock:
    """One lock per player so load -> check -> save cannot interleave.

    Without it a double click (or two commands) by the same player both read
    the old balance, both pass the check and the later save wins (double spend,
    double claim). Different players never wait for each other.
    """
    locks = self.__dict__.setdefault("_user_locks", {})
    key = str(uid)
    lock = locks.get(key)
    if lock is None:
      lock = locks[key] = asyncio.Lock()
    return lock

  def _global_lock(self) -> asyncio.Lock:
    """Lock for data shared by ALL players (global event, fissure cooldown).

    Lock order: always take this one BEFORE a _user_lock, never the reverse.
    """
    lock = self.__dict__.get("_global_lock_obj")
    if lock is None:
      lock = self.__dict__["_global_lock_obj"] = asyncio.Lock()
    return lock

  def _load_saves(self) -> dict:
    data = self.storage.load()
    return data

  def _load_player_snapshot(self, uid: str) -> dict:
    """Read and normalize one cached player record for read-only UI surfaces."""
    key = str(uid)
    player = self.storage.load_player(key)
    return self._get_player(key, {key: player})

  async def _cleanup_legacy_curio_saves(self) -> None:
    """Remove retired game Curios from player collection state exactly once."""
    legacy_names = self._legacy_curio_names
    if not legacy_names:
      return
    data = await asyncio.to_thread(self._load_saves)
    changed = False
    list_fields = ("completed", "displayed", "profile_showcase")
    for uid, player in data.items():
      if str(uid).startswith("_") or not isinstance(player, dict):
        continue
      if player.get("legacy_curio_archive_cleanup_v1"):
        continue
      fragments = player.get("fragments")
      if isinstance(fragments, dict):
        for key in list(fragments):
          if _norm_slug(str(key)) in legacy_names:
            fragments.pop(key, None)
            changed = True
      for field in list_fields:
        values = player.get(field)
        if isinstance(values, list):
          kept = [
              value for value in values
              if not (isinstance(value, str) and _norm_slug(value) in legacy_names)
          ]
          if len(kept) != len(values):
            player[field] = kept
            changed = True
      player["legacy_curio_archive_cleanup_v1"] = True
      changed = True
    if changed:
      await self._save_data(data)
      print(
          "[ASTRIX] Retired game Curios removed from player collection state; "
          "first-party CUR-001..CUR-030 and character/armament progress preserved."
      )

  async def _save_data(self, data: dict):
    await self.storage.save(data)

  def _shard_key(self) -> str:
    return SHARD_CURRENCY.get("key", "astral_shards")

  def _ensure_daily_quests(self, player: dict) -> dict:
    today_str = player_local_date(player.get("timezone")).isoformat()
    dq = player.get("daily_quests")
    if not isinstance(dq, dict) or dq.get("date") != today_str:
      dq = {
          "date": today_str,
          "progress": {q["id"]: 0 for q in DAILY_QUESTS},
          "claimed": [],
      }
      player["daily_quests"] = dq
    dq.setdefault("progress", {})
    dq.setdefault("claimed", [])
    for q in DAILY_QUESTS:
      dq["progress"].setdefault(q["id"], 0)
    return dq

  def _ensure_weekly_quests(self, player: dict) -> dict:
    week_start = weekly_period_key(player_local_date(player.get("timezone")))
    wq = player.get("weekly_quests")
    if not isinstance(wq, dict) or wq.get("week_start") != week_start:
      wq = {"week_start": week_start, "progress": {q["id"]: 0 for q in WEEKLY_QUESTS}, "claimed": []}
      player["weekly_quests"] = wq
    wq.setdefault("progress", {})
    wq.setdefault("claimed", [])
    for quest in WEEKLY_QUESTS:
      wq["progress"].setdefault(quest["id"], 0)
    return wq

  def _add_quest_progress(self, player: dict, quest_id: str, amount: int = 1):
    if amount <= 0:
      return
    amount = int(amount)
    dq = self._ensure_daily_quests(player)
    dq["progress"][quest_id] = dq["progress"].get(quest_id, 0) + amount
    weekly_id = {
        "claim_expedition": "weekly_expeditions",
        "dig_or_geode": "weekly_excavation",
        "astral_pulls": "weekly_supply",
    }.get(quest_id)
    if weekly_id:
      wq = self._ensure_weekly_quests(player)
      wq["progress"][weekly_id] = int(wq["progress"].get(weekly_id, 0) or 0) + amount

  async def _send_localized(self, ctx, content=None, **kwargs):
    """Send command feedback in the invoking player's configured language."""
    language_override = kwargs.pop("_language", None)
    if language_override:
      language = normalize_language(language_override)
    else:
      try:
        data = await asyncio.to_thread(self._load_saves)
        player = self._get_player(str(ctx.author.id), data)
        language = normalize_language(player.get("language"))
      except Exception:
        language = "en"

    view = kwargs.get("view")
    if isinstance(view, (PhoneTextPager, PhoneOverviewView)):
      # Phone Mode surfaces stay as Discord embeds with native controls.
      # Resolve locale before building the visual payload so every edit uses
      # the same language as the invoking curator.
      view.language = language
      if hasattr(view, "_sync_buttons"):
        view._sync_buttons()
      content = None
      kwargs["embed"] = view.build_embed()
    elif isinstance(content, str):
      content = ui_text(language, content)
    embed = kwargs.get("embed")
    if embed is not None:
      kwargs["embed"] = localize_embed(embed, language)
    embeds = kwargs.get("embeds")
    if isinstance(embeds, (list, tuple)):
      kwargs["embeds"] = [localize_embed(item, language) for item in embeds]
    if view is not None:
      localize_view(view, language)

    # AstrixContext.send reuses this locale instead of parsing the full save
    # file a second time for the same response.
    try:
      ctx._astrix_language = language
    except (AttributeError, TypeError):
      pass
    message = await ctx.send(content, **kwargs)
    # Keep a reference on every interactive view so timeout cleanup can edit
    # the original message and disable controls, including callers that do not
    # manually assign view.message themselves.
    if view is not None:
      try:
        view.message = message
      except (AttributeError, TypeError):
        pass
    return message

  def _get_player(self, uid: str, data: dict) -> dict:
    shard_k = self._shard_key()
    if uid not in data or not isinstance(data[uid], dict):
      data[uid] = {
          "started": False,
          "coins": 500,
          shard_k: 0,
          "museum_lv": 1,
          "dig_lv": 1,
          "fragments": {},
          "completed": [],
          "displayed": [],
          "team": [],
          "equipped_armaments": {},
          "resonance_exp": 0,
          "resonance_bonds": [],
          "stones": {"rough": 1, "astral": 0, "primordial": 0},
          "profile_showcase": [],
          "owned_items": [],
          "item_toggles": {},
          "consumables": {},
          "achievements": [],
          "equipped_title": None,
          "expedition_end": None,
          "dig_start": None,
          "expeditions_claimed": 0,
          "stones_cracked": 0,
          "pity": 0,
          "full_character_pity": 0,
          "full_character_pity_coins": 0,
          "pity_tiers": {"Epic": 0, "Legendary": 0, "Mythic": 0},
          "streak": 0,
          "daily_streak": 0,
          "last_daily": None,
          "last_vote": None,
          "last_income_claim": datetime.now().isoformat(),
      }
    p = data[uid]
    p.setdefault("coins", 500)
    p.setdefault("timezone", None)
    p.setdefault(shard_k, 0)
    p.setdefault("museum_lv", 1)
    p.setdefault("dig_lv", 1)
    p.setdefault("fragments", {})
    p.setdefault("completed", [])
    p.setdefault("profile_showcase", [])
    p.setdefault("displayed", [])
    p.setdefault("team", [])
    p.setdefault("equipped_armaments", {})
    p.setdefault("resonance_exp", 0)
    p.setdefault("resonance_bonds", [])
    p.setdefault("stones", {"rough": 0, "astral": 0, "primordial": 0})
    p.setdefault("owned_items", [])
    # Legacy accessible_mode was an accessibility preference, not a viewport choice.
    # Never migrate it into Phone Mode: doing so silently forced desktop users
    # into compact layouts after an upgrade. Phone Mode is opt-in explicitly.
    p.pop("accessible_mode", None)
    if not p.get("phone_mode_choice_v1"):
      set_phone_mode(p, False)
    else:
      p.setdefault("phone_mode", False)
    p["language"] = normalize_language(p.get("language"))
    p.setdefault("item_toggles", {})
    if not p.get("automation_defaults_off_v1"):
      for automation_id, automation_cfg in SHOP_ITEMS.items():
        if automation_cfg.get("category") == "Automation" and automation_cfg.get("toggleable"):
          p["item_toggles"][automation_id] = False
      p["automation_defaults_off_v1"] = True
    p.setdefault("consumables", {})
    p.setdefault("achievements", [])
    p.setdefault("equipped_title", None)
    p.setdefault("expedition_end", None)
    p.setdefault("stones_cracked", 0)
    p.setdefault("cooldown_dm_notifications", True)
    p.setdefault("pity", 0)
    p["full_character_pity"] = pity_lib.clean_full_character_counter(p.get("full_character_pity", 0))
    p["full_character_pity_coins"] = pity_lib.clean_coin_full_character_counter(
        p.get("full_character_pity_coins", 0)
    )
    if not isinstance(p.get("pity_tiers"), dict):
      p["pity_tiers"] = {
          "Epic": max(0, int(p.get("pity") or 0)),
          "Legendary": 0,
          "Mythic": 0,
      }
    self._ensure_daily_quests(p)

    if p.get("streak") is None and p.get("daily_streak") is not None:
      p["streak"] = p["daily_streak"]
    p.setdefault("streak", 0)
    p.setdefault("daily_streak", p["streak"])

    if p.get("expedition_end") is None and p.get("dig_start"):
      p["expedition_end"] = p["dig_start"]
    elif p.get("dig_start") is None and p.get("expedition_end"):
      p["dig_start"] = p["expedition_end"]

    return p

  def _is_completed_item(self, player: dict, item_name: str) -> bool:
    completed = player.get("completed") or []
    if item_name in completed:
      return True
    target_norm = _norm_slug(item_name)
    return any(
        isinstance(x, str) and _norm_slug(x) == target_norm for x in completed
    )

  def _find_pool_entry(
      self, query: str, allowed_sections: set[str] | frozenset[str] | None = None
  ) -> tuple[str | None, dict]:
    self._sync_character_registry()
    q = (query or "").strip().lower()
    if not q:
      return None, {}
    q_norm = _norm_slug(q)

    aliased = CHARACTER_ALIASES.get(q_norm)
    search_terms = [q]
    if aliased:
      search_terms.insert(0, aliased.lower())

    candidates = []
    for name, info in self.artifact_pool.items():
      if allowed_sections:
        sec = str(info.get("section") or "").lower()
        if sec not in allowed_sections:
          continue
      candidates.append((name, info, name.lower(), _norm_slug(name)))

    for term in search_terms:
      t_norm = _norm_slug(term)
      for name, info, n_low, n_slug in candidates:
        if n_low == term or n_slug == t_norm:
          return name, info

    for term in search_terms:
      t_norm = _norm_slug(term)
      for name, info, n_low, n_slug in candidates:
        if n_low.startswith(term) or n_slug.startswith(t_norm):
          return name, info

    for term in search_terms:
      t_norm = _norm_slug(term)
      for name, info, n_low, n_slug in candidates:
        if term in n_low or (t_norm and t_norm in n_slug):
          return name, info

    if not allowed_sections or "characters" in allowed_sections:
      resolved = aliased or (
          format_character_display_name(query)
          if q_norm in CHARACTER_ALIASES
          else None
      )
      if resolved:
        fallback_info = {
            "game": "HSR",
            "rarity": "Mythic" if q_norm == "sw999" else "Legendary",
            "section": "Characters",
        }
        self.artifact_pool.setdefault(resolved, fallback_info)
        self._tier_cache_key = None
        return resolved, fallback_info

    return None, {}

  def get_unlocked_characters(self, player: dict) -> list[str]:
    self._sync_character_registry()
    completed = [
        x for x in (player.get("completed") or []) if isinstance(x, str)
    ]
    chars = []
    for name in completed:
      sec = str(self.artifact_pool.get(name, {}).get("section") or "").lower()
      disp = format_character_display_name(name)
      if (
          sec == "characters" or _norm_slug(name) in CHARACTER_ALIASES
      ) and disp not in chars:
        chars.append(disp)
    return chars

  def get_unlocked_armaments(self, player: dict) -> list[str]:
    self._sync_character_registry()
    completed = [
        x for x in (player.get("completed") or []) if isinstance(x, str)
    ]
    arms = []
    for name in completed:
      sec = str(self.artifact_pool.get(name, {}).get("section") or "").lower()
      if sec in ARMAMENT_SECTIONS and name not in arms:
        arms.append(name)
    return arms

  def _get_team_buffs(self, player: dict) -> dict:
    team = [
        x for x in (player.get("team") or []) if isinstance(x, str) and x
    ][:4]
    eq_map = (
        player.get("equipped_armaments")
        if isinstance(player.get("equipped_armaments"), dict)
        else {}
    )
    if eq_map:
      return compute_team_loadout_buffs(team, eq_map)
    return get_team_buffs(team)

  def _item_toggle_default(self, item_id: str) -> bool:
    # Automation passes must be explicitly enabled by the player.
    return SHOP_ITEMS.get(item_id, {}).get("category") != "Automation"

  def _has_active_item(self, player: dict, item_id: str) -> bool:
    if item_id not in player.get("owned_items", []):
      return False
    it_cfg = SHOP_ITEMS.get(item_id, {})
    if it_cfg.get("toggleable"):
      return bool(
          player.get("item_toggles", {}).get(
              item_id, self._item_toggle_default(item_id)
          )
      )
    return True

  def _get_title_buff(self, player: dict) -> tuple[str | None, float]:
    eq = player.get("equipped_title")
    if eq and eq in TITLE_TO_ACH:
      ach = TITLE_TO_ACH[eq]
      if ach["id"] in player.get("achievements", []):
        return ach["buff_type"], float(ach["buff_val"])
    return None, 0.0

  def _museum_category_for_name(self, name: str) -> str | None:
    """Return a curated ASTRIX archive category; game relic sets are not exhibits."""
    info = self.artifact_pool.get(name) or {}
    if str(info.get("id") or "") not in _ASTRIX_CURIO_IDS:
      return None
    return str(info.get("category") or "Curios")

  def _museum_eligible_names(self, names) -> list[str]:
    """Keep only restored Curios in the Museum's exhibit set."""
    if not isinstance(names, (list, tuple, set)):
      return []
    eligible: list[str] = []
    seen: set[str] = set()
    for name in names:
      if (
          isinstance(name, str)
          and name not in seen
          and self._museum_category_for_name(name)
      ):
        seen.add(name)
        eligible.append(name)
    return eligible

  def _compute_synergy(self, player: dict) -> float:
    displayed = self._museum_eligible_names(player.get("displayed", []))
    if not displayed:
      base = 1.0
    else:
      pool = self.artifact_pool
      collections = {
          pool.get(name, {}).get("category")
          for name in displayed
          if pool.get(name, {}).get("category")
      }
      if len(collections) >= 3:
        base = 1.50
      elif len(collections) == 2:
        base = 1.25
      else:
        base = 1.0
    team_buffs = self._get_team_buffs(player)
    return round(base + float(team_buffs.get("synergy_flat", 0.0)), 2)

  def _auto_curate_displays(self, player: dict):
    if not self._has_active_item(player, "auto_curate"):
      return
    max_slots = player["museum_lv"] + 2
    pool = self.artifact_pool
    best = sorted(
        self._museum_eligible_names(player.get("completed", [])),
        key=lambda n: (
            TIER_ORDER.index(pool.get(n, {}).get("rarity", "Common"))
            if pool.get(n, {}).get("rarity", "Common") in TIER_ORDER
            else 0
        ),
        reverse=True,
    )
    player["displayed"] = best[:max_slots]

  def _run_auto_upgrade(self, player: dict) -> list[str]:
    if not self._has_active_item(player, "auto_upgrade"):
      return []
    logs = []
    m_ups = 0
    while (
        player["coins"] >= player["museum_lv"] * 1000
        and player["museum_lv"] < 100
    ):
      cost = player["museum_lv"] * 1000
      player["coins"] -= cost
      player["museum_lv"] += 1
      m_ups += 1
    if m_ups > 0:
      logs.append(
          f"⚙️ Auto-upgraded Museum **+{m_ups} Lv** (now"
          f" **Lv.{player['museum_lv']}**)"
      )

    d_ups = 0
    while player["coins"] >= player["dig_lv"] * 800 and player["dig_lv"] < 100:
      cost = player["dig_lv"] * 800
      player["coins"] -= cost
      player["dig_lv"] += 1
      d_ups += 1
    if d_ups > 0:
      logs.append(
          f"⚙️ Auto-upgraded Excavation **+{d_ups} Lv** (now"
          f" **Lv.{player['dig_lv']}**)"
      )

    if m_ups > 0:
      self._auto_curate_displays(player)
    return logs

  def _auto_equip_best_armaments(self, player: dict, team_only: bool = True) -> list[str]:
    """Equip highest-scoring owned compatible armaments for current team only."""
    if not self._has_active_item(player, "auto_equip_best"):
      return []
    team = [format_character_display_name(x) for x in (player.get("team") or [])
            if isinstance(x, str) and x.strip()][:4]
    if not team:
      return ["No team members selected. Set your team first, then run a team command."]
    owned_keys = {_norm_slug(x) for x in self.get_unlocked_characters(player)}
    characters = [x for x in team if _norm_slug(x) in owned_keys]
    if not characters:
      return ["No restored characters found in your current team."]
    armaments = self.get_unlocked_armaments(player)
    current = player.get("equipped_armaments")
    if not isinstance(current, dict):
      current = {}
    team_keys = {_norm_slug(name) for name in characters}
    outside_team = {
        name: armament for name, armament in current.items()
        if isinstance(name, str) and _norm_slug(name) not in team_keys
        and isinstance(armament, str) and armament.strip()
    }
    reserved_outside = {_norm_slug(armament) for armament in outside_team.values()}
    available_armaments = [
        name for name in armaments if _norm_slug(name) not in reserved_outside
    ]
    selected = build_best_armament_loadout(
        unlocked_characters=characters,
        unlocked_armaments=available_armaments,
        artifact_pool=self.artifact_pool,
        recommendation_lookup=get_recommendations,
        tier_order=TIER_ORDER,
        current_equipped=current,
    )
    selected = {**outside_team, **selected}
    old_by_character = {
        _norm_slug(character): str(armament)
        for character, armament in current.items()
        if isinstance(character, str) and isinstance(armament, str)
    }
    player["equipped_armaments"] = selected
    changed = [
        (character, armament)
        for character, armament in selected.items()
        if _norm_slug(old_by_character.get(_norm_slug(character), "")) != _norm_slug(armament)
    ]
    if not changed:
      return []
    lines = [
        f"• **{character}** → {armament}"
        for character, armament in changed[:8]
    ]
    if len(changed) > 8:
      lines.append(f"• Plus **{len(changed) - 8}** more character(s).")
    return [
        f"⚔️ Auto-Equip Best assigned the highest-scoring owned Armament to **{len(changed)}** team member(s):",
        *lines,
    ]

  def _evaluate_achievements(self, player: dict) -> list[str]:
    unlocked = set(player.get("achievements", []))
    newly = []

    def unlock(aid: str):
      if aid not in unlocked and aid in ACHIEVEMENT_MAP:
        unlocked.add(aid)
        ach = ACHIEVEMENT_MAP[aid]
        player["coins"] += ach["reward_coins"]
        if not player.get("equipped_title"):
          player["equipped_title"] = ach["title"]
        newly.append(
            f"🏆 **{ach['name']}** (`{ach['title']}`) —"
            f" +{ach['reward_coins']:,} Coins"
        )

    completed = player.get("completed", [])
    pool = self.artifact_pool
    mythic_cnt = sum(
        1 for k in completed if pool.get(k, {}).get("rarity") == "Mythic"
    )
    legendary_cnt = sum(
        1 for k in completed if pool.get(k, {}).get("rarity") == "Legendary"
    )

    if player.get("started"):
      unlock("novice_curator")
    if len(completed) >= 1:
      unlock("first_restoration")
    if len(completed) >= 10:
      unlock("collector_10")
    if len(completed) >= 30:
      unlock("collector_30")
    if legendary_cnt >= 1:
      unlock("legendary_owner")
    if mythic_cnt >= 1:
      unlock("mythic_owner")
    if mythic_cnt >= 5:
      unlock("mythic_5")
    if self._compute_synergy(player) >= 1.50:
      unlock("synergy_master")
    if player.get("expeditions_claimed", 0) >= 10:
      unlock("expedition_10")
    if max(player.get("streak", 0), player.get("daily_streak", 0)) >= 7:
      unlock("streak_7")
    if player.get("coins", 0) >= 10000:
      unlock("tycoon_10k")
    if player.get("stones_cracked", 0) >= 10:
      unlock("geode_breaker")

    player["achievements"] = list(unlocked)
    return newly

  def _get_pull_cost(self, currency: str, count: int) -> int:
    cur = "shards" if currency == "shards" else "coins"
    cfg = PULL_CONFIG.get(cur, PULL_CONFIG["coins"])
    single = int(cfg.get("single", 450 if cur == "coins" else 6))
    ten = int(cfg.get("ten", single * 9))
    fifty = int(cfg.get("fifty", ten * 5))
    n = max(1, int(count))
    fifties, rem_after_50 = divmod(n, 50)
    tens, rem = divmod(rem_after_50, 10)
    return fifties * fifty + tens * ten + rem * single

  def _roll_item(
      self,
      luck_mult: float = 1.0,
      min_tier: str = "Common",
      currency: str = "coins",
      max_tier: str | None = None,
  ) -> str:
    self._refresh_tier_cache()
    min_idx = TIER_ORDER.index(min_tier) if min_tier in TIER_ORDER else 0
    max_idx = TIER_ORDER.index(max_tier) if max_tier in TIER_ORDER else len(TIER_ORDER) - 1
    if max_idx < min_idx:
      max_idx = min_idx
    allowed = TIER_ORDER[min_idx : max_idx + 1]
    safe_luck = max(0.1, float(luck_mult))
    cur_cfg = PULL_CONFIG.get(
        "shards" if currency == "shards" else "coins", PULL_CONFIG["coins"]
    )
    base_weights = cur_cfg.get("tier_weights") or {
        t: TIER_CONFIG[t]["weight"] for t in TIER_ORDER
    }

    weights = [
        max(
            0.0,
            float(base_weights.get(t, TIER_CONFIG[t]["weight"]))
            * (
                safe_luck
                if t in ("Rare", "Epic", "Legendary", "Mythic")
                else 1.0
            ),
        )
        for t in allowed
    ]
    if sum(weights) <= 0:
      weights = [1.0 for _ in allowed]
    tier = random.choices(allowed, weights=weights, k=1)[0]
    pool = self._by_tier.get(tier) or self._all_pool_keys

    if currency == "shards" and len(pool) > 1:
      char_boost = float(cur_cfg.get("character_boost", 1.25))
      arm_boost = float(cur_cfg.get("armament_boost", 1.25))
      item_weights = []
      for name in pool:
        sec = str(self.artifact_pool.get(name, {}).get("section") or "").lower()
        if sec in ARMAMENT_SECTIONS:
          item_weights.append(arm_boost)
        elif sec == "characters":
          item_weights.append(char_boost)
        else:
          item_weights.append(1.0)
      return random.choices(pool, weights=item_weights, k=1)[0]

    return random.choice(pool)

  async def run_supply_pull(
      self,
      uid: str,
      count: int = 1,
      data: dict | None = None,
      currency: str = "coins",
  ) -> dict:
    async with self._user_lock(uid):
      return await self._run_supply_pull_locked(
          uid, count=count, data=data, currency=currency
      )

  async def _run_supply_pull_locked(
      self,
      uid: str,
      count: int = 1,
      data: dict | None = None,
      currency: str = "coins",
  ) -> dict:
    await asyncio.to_thread(self._sync_character_registry)
    pull_count = max(1, min(100, int(count)))
    cur_type = (
        "shards"
        if str(currency or "coins").strip().lower()
        in ("shards", "shard", "astral_shards", "astral")
        else "coins"
    )
    shard_k = self._shard_key()
    shard_label = SHARD_CURRENCY.get("name", "Astral Shards")
    cost = self._get_pull_cost(cur_type, pull_count)

    if data is None:
      data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(uid, data)
    player["started"] = True

    if cur_type == "shards":
      bal = int(player.get(shard_k, 0))
      if bal < cost:
        return {
            "error": (
                f"❌ Need **{cost:,} {shard_label}** for **{pull_count}x**"
                f" pull (Balance: **{bal:,}**)."
            ),
            "player": player,
        }
      player[shard_k] = bal - cost
      unit_name = shard_label
    else:
      bal = int(player.get("coins", 0))
      if bal < cost:
        return {
            "error": (
                f"❌ Need **{cost:,} Coins** for **{pull_count}x** pull"
                f" (Balance: **{bal:,}**)."
            ),
            "player": player,
        }
      player["coins"] = bal - cost
      unit_name = "Coins"

    ev = self._get_active_event(data)
    b_type, b_val = self._get_title_buff(player)
    team_buffs = self._get_team_buffs(player)
    has_charm = self._has_active_item(player, "luck_charm")
    has_ledger = self._has_active_item(player, "vault_ledger")
    luck_mult = (
        1.0
        + (b_val if b_type == "luck" else 0.0)
        + (0.15 if has_charm else 0.0)
        + float(team_buffs.get("luck_mult", 0.0))
    ) * (ev["multiplier"] if ev else 1.0)
    dup_coins = 90 if has_ledger else 40

    results = []
    pulled_entries: list[dict] = []
    unlocked_any = False
    unlocked_items: list[str] = []
    dup_count = 0
    dup_earned = 0
    tier_counts: dict[str, int] = {t: 0 for t in TIER_ORDER}
    completed_set = set(player["completed"])
    fragments = player["fragments"]
    pity_caps = pity_lib.clean_caps(
        PULL_CONFIG.get(cur_type, PULL_CONFIG["coins"]).get("pity_caps")
    )
    pity_counters = pity_lib.read_counters(player, pity_caps)
    cur_cfg_p = PULL_CONFIG.get(cur_type, PULL_CONFIG["coins"])
    soft_cfg = pity_lib.clean_soft(cur_cfg_p.get("soft_pity"), pity_caps)
    tw = cur_cfg_p.get("tier_weights") or {}
    base_probabilities = pity_lib.adjusted_tier_probabilities(tw, luck_mult)
    # Soft pity must use the same luck-adjusted baseline as _roll_item().
    # Using raw config weights here over-forces Mythic when Luck/Event buffs are active.
    soft_base = base_probabilities.get(soft_cfg["tier"], 0.0) if soft_cfg else 0.0
    rare_plus_base = sum(
        base_probabilities.get(tier, 0.0)
        for tier in ("Rare", "Epic", "Legendary", "Mythic")
    )
    coins = int(player["coins"])
    pool = self.artifact_pool
    # The legacy full_character_pity field is the Shards-only track.
    # Coins have an independent 5x longer guarantee; currencies never share
    # progress and a pity reward resets only the track that triggered it.
    full_character_pity = pity_lib.clean_full_character_counter(
        player.get("full_character_pity", 0)
    )
    full_character_pity_coins = pity_lib.clean_coin_full_character_counter(
        player.get("full_character_pity_coins", 0)
    )

    for _ in range(pull_count):
      if cur_type == "shards":
        full_character_pity, full_pity_chance = pity_lib.advance_full_character_pity(
            full_character_pity, cur_type
        )
        full_pity_trigger = (
            full_character_pity >= pity_lib.FULL_CHARACTER_PITY_CAP
            or random.random() < full_pity_chance
        )
      else:
        full_character_pity_coins, full_pity_chance = (
            pity_lib.advance_coin_full_character_pity(
                full_character_pity_coins, cur_type
            )
        )
        full_pity_trigger = (
            full_character_pity_coins >= pity_lib.FULL_CHARACTER_COIN_PITY_CAP
            or random.random() < full_pity_chance
        )
      min_t = pity_lib.step(pity_counters, pity_caps)
      if soft_cfg and random.random() < pity_lib.soft_force_chance(
          pity_counters, soft_cfg, soft_base
      ):
        if TIER_ORDER.index(soft_cfg["tier"]) > TIER_ORDER.index(min_t):
          min_t = soft_cfg["tier"]
      roll_min, roll_max = pity_lib.roll_bounds(min_t, cur_type)
      item = self._roll_item(
          luck_mult, min_tier=roll_min, currency=cur_type, max_tier=roll_max
      )
      info = pool.get(item, {})
      r = info.get("rarity", "Common")
      if r in tier_counts:
        tier_counts[r] += 1
      pity_lib.resolve(pity_counters, pity_caps, r)
      emoji = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]

      if item in completed_set:
        coins += dup_coins
        dup_count += 1
        dup_earned += dup_coins
        pulled_entries.append({
            "name": item,
            "game": info.get("game", "HSR"),
            "rarity": r,
            "emoji": emoji,
            "tag": f"+{dup_coins} Coins",
            "local_image": info.get("local_image"),
        })
        if pull_count <= 10:
          results.append(
              f"{emoji} **{item}** ({ui_text(player.get('language'), f'Duplicate -> +{dup_coins} Coins')})"
          )
      else:
        is_character = str(info.get("section") or "").strip().lower() == "characters"
        natural_full_rate = pity_lib.full_character_natural_rate(cur_type, r)
        if is_character and random.random() < natural_full_rate:
          fragments.pop(item, None)
          completed_set.add(item)
          player["completed"].append(item)
          unlocked_any = True
          unlocked_items.append(f"{emoji} **{item}**")
          pulled_entries.append({
              "name": item, "game": info.get("game", "HSR"), "rarity": r,
              "emoji": emoji, "tag": "FULL CHARACTER DROP",
              "local_image": info.get("local_image"),
          })
          if pull_count <= 10:
            results.append(f"{emoji} ✨ **{ui_text(player.get('language'), f'FULL CHARACTER DROP: {item}')}**")
        else:
          cur = fragments.get(item, 0) + 1
          required = required_fragments_for_entry(item, info)
          if cur >= required:
            fragments.pop(item, None)
            completed_set.add(item)
            player["completed"].append(item)
            unlocked_any = True
            unlocked_items.append(f"{emoji} **{item}**")
            pulled_entries.append({
                "name": item, "game": info.get("game", "HSR"), "rarity": r,
                "emoji": emoji, "tag": f"{required}/{required} UNLOCKED",
                "local_image": info.get("local_image"),
            })
            if pull_count <= 10:
              results.append(f"{emoji} ✨ **{ui_text(player.get('language'), f'UNLOCKED: {item} ({required}/{required})!')}**")
          else:
            fragments[item] = cur
            pulled_entries.append({
                "name": item, "game": info.get("game", "HSR"), "rarity": r,
                "emoji": emoji, "tag": f"{cur}/{required}",
                "local_image": info.get("local_image"),
            })
            if pull_count <= 10:
              results.append(f"{emoji} **{item}** (`{cur}/{required}`)")

      # Natural full drops never reset pity; only an actual pity reward does.
      if full_pity_trigger:
        all_character_entries = [(name, entry) for name, entry in pool.items()
                                 if str(entry.get("section") or "").strip().lower() == "characters"]
        unowned_character_entries = [(name, entry) for name, entry in all_character_entries
                                     if name not in completed_set]
        # Prefer a genuinely new complete Character; duplicate conversion is
        # only the fallback after the player has completed the entire roster.
        character_entries = unowned_character_entries or all_character_entries
        if character_entries:
          available_tiers = {str(entry.get("rarity") or "Common") for _, entry in character_entries}
          tier_weights = pity_lib.full_character_tier_weights(available_tiers)
          reward_tier = random.choices(list(tier_weights), weights=list(tier_weights.values()), k=1)[0]
          tier_candidates = [(name, entry) for name, entry in character_entries if str(entry.get("rarity") or "Common") == reward_tier]
          reward_name, reward_info = random.choice(tier_candidates or character_entries)
          reward_rarity = str(reward_info.get("rarity") or "Common")
          reward_emoji = TIER_CONFIG.get(reward_rarity, TIER_CONFIG["Common"])["emoji"]
          if reward_name not in completed_set:
            fragments.pop(reward_name, None)
            completed_set.add(reward_name)
            player["completed"].append(reward_name)
            unlocked_any = True
            unlocked_items.append(f"{reward_emoji} **{reward_name}**")
            reward_tag = "FULL PITY · COMPLETE"
            if pull_count <= 10:
              results.append(f"{reward_emoji} 🌠 **{ui_text(player.get('language'), f'FULL PITY: {reward_name} ({reward_rarity})')}**")
          else:
            coins += dup_coins
            dup_count += 1
            dup_earned += dup_coins
            reward_tag = f"FULL PITY DUPLICATE · +{dup_coins} Coins"
            if pull_count <= 10:
              results.append(f"{reward_emoji} 🌠 **{ui_text(player.get('language'), f'FULL PITY: {reward_name} ({reward_rarity}) · duplicate +{dup_coins} Coins')}**")
          pulled_entries.append({
              "name": reward_name, "game": reward_info.get("game", "HSR"),
              "rarity": reward_rarity, "emoji": reward_emoji,
              "tag": reward_tag, "local_image": reward_info.get("local_image"),
          })
          if pity_lib.should_reset_full_character_pity(cur_type):
            full_character_pity = 0
          elif cur_type == "coins":
            full_character_pity_coins = 0

    pity_lib.write_counters(player, pity_counters)
    player["full_character_pity"] = full_character_pity
    player["full_character_pity_coins"] = full_character_pity_coins
    pity_line = pity_lib.format_line(pity_counters, pity_caps, language=player.get("language"))
    player["coins"] = coins
    self._add_quest_progress(player, "astral_pulls", pull_count)

    auto_equip_logs = []
    if unlocked_any:
      self._auto_curate_displays(player)
    notes = self._evaluate_achievements(player)
    auto_logs = self._run_auto_upgrade(player)
    await self._save_data(data)

    if pull_count > 10:
      tier_summary = " • ".join(
          f"{TIER_CONFIG[t]['emoji']} {ui_text(player.get('language'), t)}: **{tier_counts[t]}**"
          for t in reversed(TIER_ORDER)
          if tier_counts[t] > 0
      )
      results = [
          ui_text(player.get("language"), f"📊 **Rarity Breakdown:** {tier_summary or 'None'}"),
          ui_text(player.get("language"), f"✨ **Newly Unlocked:** {len(unlocked_items)}"),
          ui_text(player.get("language"), f"♻️ **Duplicates:** **{dup_count}** (+**{dup_earned:,}** Coins)"),
      ]
      if unlocked_items:
        results.append("🏺 " + ", ".join(unlocked_items[:20]))

    summary_lines = [
        f"**x{pull_count}** (-{cost:,} {ui_text(player.get('language'), unit_name)}) • {ui_text(player.get('language'), 'Pity:')} {pity_line}",
        (
            ui_text(player.get("language"), "Base odds after active Luck/Event modifiers (before pity):")
            + " "
            + pity_lib.format_probability_line(base_probabilities, language=player.get("language"))
        ),
        (
            ui_text(
            player.get("language"),
            f"Combined Rare+ base chance: **{rare_plus_base * 100:.2f}%**. "
            "Luck multiplies Rare+ weights; it does not add percentage points."
        )
        ),
        ui_text(player.get("language"), "Natural full drop chance after a Character is rolled (Coins / Shards): Common 1.80% / 2.25% · Rare 1.00% / 1.25% · Epic 0.40% / 0.50% · Legendary 0.18% / 0.225% · Mythic 0.08% / 0.10%."),
    ]
    if cur_type == "shards":
      summary_lines.extend([
          ui_text(player.get("language"), "Shards Full Character Pity is separate from Coins · soft pity starts at 900 (1% trigger chance, +1% per pull) · guaranteed complete Character at 1,000. Natural full drops do not reset this counter."),
          pity_lib.full_character_progress_line(full_character_pity, language=player.get("language")),
      ])
    else:
      summary_lines.extend([
          ui_text(player.get("language"), "Coin Full Character Pity is separate from Shards and has a 5x higher guarantee · soft pity starts at 4,501 (0.2% trigger chance, +0.2% per pull) · guaranteed complete Character at 5,000. Natural full drops do not reset this counter."),
          pity_lib.coin_full_character_progress_line(
              full_character_pity_coins, language=player.get("language")
          ),
      ])
    summary_lines.extend(results)
    if auto_equip_logs:
      summary_lines.extend(auto_equip_logs)
    if auto_logs:
      summary_lines.extend(auto_logs)
    if notes:
      summary_lines.extend(notes)

    cur_bal_txt = (
        f"{player.get(shard_k, 0):,} {shard_label}"
        if cur_type == "shards"
        else f"{player['coins']:,} Coins"
    )
    embed = discord.Embed(
        title=ui_text(player.get("language"), f"📦 Astral Supply Crate x{pull_count}"),
        description=(
            ui_text(
            player.get("language"),
            f"Spent: **{cost:,} {unit_name}** • Pity: {pity_line} • Balance: **{cur_bal_txt}**"
        )
        ),
        color=discord.Color.purple(),
    )
    safe_add_fields(embed, ui_text(player.get("language"), "🎲 Pull Results"), results)
    if notes:
      safe_add_fields(embed, ui_text(player.get("language"), "🏆 Unlocked"), notes)

    return {
        "count": pull_count,
        "cost": cost,
        "currency": cur_type,
        "pity": player["pity"],
        "pity_tiers": dict(pity_counters),
        "full_character_pity": full_character_pity,
        "full_character_pity_coins": full_character_pity_coins,
        "results": results,
        "entries": pulled_entries,
        "notes": notes,
        "summary": "\n".join(summary_lines),
        "embed": embed,
        "player": player,
    }

  async def run_pull_action(
      self,
      uid: str,
      count: int = 1,
      currency: str = "coins",
      channel: discord.abc.Messageable | None = None,
  ) -> dict:
    return await self.run_supply_pull(
        str(uid), count=count, data=None, currency=currency
    )

  @tasks.loop(hours=2)
  async def auto_geode_event_task(self):
    try:
      await self._run_auto_geode_event()
    except Exception as e:
      print(f"[ASTRIX] auto_geode_event_task error: {type(e).__name__}: {e}")

  async def _run_auto_geode_event(self):
    data = await asyncio.to_thread(self._load_saves)
    if self._get_active_event(data):
      return
    if random.random() < 0.45:
      ev_name = random.choice(AUTO_EVENT_NAMES)
      # This is a server-wide announcement with no invoking player locale;
      # keep the canonical English broadcast rather than guessing a member language.
      msg = await self.set_global_event(
          multiplier=2.0,
          hours=1.0,
          name=ev_name,
          auto_triggered=True,
          language="en",
      )
      channel = (
          self.bot.get_channel(self.event_channel_id)
          if self.event_channel_id
          else None
      )
      if not channel:
        for g in self.bot.guilds:
          if (
              g.system_channel
              and g.system_channel.permissions_for(g.me).send_messages
          ):
            channel = g.system_channel
            break
      if channel:
        embed = discord.Embed(
            title=f"🌋 ARCHAEOLOGICAL GEODE EVENT: {ev_name}!",
            description=(
                f"{msg}\n"
                "• **Primordial Relic Core** (`🌟`) unlocked in `a geode` & `a"
                " crack`!\n"
                "• **100% Geode Stone drop** on every expedition claim (`a"
                " claim`)!"
            ),
            color=discord.Color.orange(),
        )
        await channel.send(embed=embed)

  @auto_geode_event_task.before_loop
  async def _before_auto_event(self):
    await self.bot.wait_until_ready()

  def _due_cooldown_notifications(self, player: dict, now: datetime) -> list[tuple[str, str]]:
    """Return due player cooldown messages with stable de-duplication keys."""
    if not isinstance(player, dict) or not player.get("cooldown_dm_notifications", True):
      return []
    sent = player.get("_cooldown_dm_notified")
    if not isinstance(sent, dict):
      sent = {}
    due_items: list[tuple[str, str]] = []

    current = now
    if current.tzinfo is None:
      current = current.replace(tzinfo=timezone.utc)
    else:
      current = current.astimezone(timezone.utc)

    def parse_local(raw):
      try:
        value = datetime.fromisoformat(str(raw))
        # Legacy naive timestamps were written by the UTC Railway runtime.
        # Interpret them as UTC instead of the host's mutable local timezone.
        if value.tzinfo is None:
          value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
      except (TypeError, ValueError, OverflowError):
        return None

    expedition_raw = player.get("expedition_end") or player.get("dig_start")
    if expedition_raw:
      started = parse_local(expedition_raw)
      key = f"claim:{expedition_raw}"
      if started and current >= started + timedelta(seconds=180) and key not in sent:
        due_items.append((key, "Expedition claim is ready. Run a claim to collect your rewards."))

    rest_raw = player.get("_dig_rest_until")
    if rest_raw:
      rest_until = parse_local(rest_raw)
      key = f"dig:{rest_raw}"
      if rest_until and current >= rest_until and key not in sent:
        due_items.append((key, "Your Dig recovery cooldown has ended. You can start another expedition with a dig."))

    vote_raw = player.get("last_vote")
    if vote_raw:
      last_vote = parse_local(vote_raw)
      key = f"vote:{vote_raw}"
      if last_vote and current >= last_vote + timedelta(hours=12) and key not in sent:
        due_items.append((key, "Your Vote reward cooldown has ended. You can claim another reward with a vote."))

    daily_raw = player.get("last_daily")
    if daily_raw:
      try:
        from datetime import date, time as datetime_time
        from zoneinfo import ZoneInfo
        last_daily = date.fromisoformat(str(daily_raw))
        timezone_name = str(player.get("timezone") or "UTC").strip() or "UTC"
        try:
          tz = ZoneInfo(timezone_name)
        except Exception:
          tz = ZoneInfo("UTC")
        local_now = current.astimezone(tz)
        next_reset = datetime.combine(last_daily + timedelta(days=1), datetime_time.min).replace(tzinfo=tz)
        key = f"daily:{daily_raw}"
        if local_now >= next_reset and key not in sent:
          due_items.append((key, "Your Daily Check-In cooldown has ended. Claim your next reward with a daily." ))
      except (TypeError, ValueError, OverflowError):
        pass

    return due_items

  async def _release_cooldown_notification_markers(
      self, user_id: int, marker_keys: tuple[str, ...], marker_value: str
  ) -> None:
    """Release markers after a transient Discord failure so the next scan retries."""
    from contextlib import AsyncExitStack

    async with AsyncExitStack() as stack:
      if "__fissure__" in marker_keys:
        await stack.enter_async_context(self._global_lock())
      await stack.enter_async_context(self._user_lock(str(user_id)))
      latest = await asyncio.to_thread(self._load_saves)
      changed = False
      if "__fissure__" in marker_keys and latest.get("_fissure_cooldown_notified") == marker_value:
        latest.pop("_fissure_cooldown_notified", None)
        changed = True
      player = latest.get(str(user_id))
      sent = player.get("_cooldown_dm_notified") if isinstance(player, dict) else None
      if isinstance(sent, dict):
        for key in marker_keys:
          if key != "__fissure__" and sent.get(key) == marker_value:
            sent.pop(key, None)
            changed = True
      if changed:
        await self._save_data(latest)

  @tasks.loop(minutes=1)
  async def cooldown_dm_task(self):
    """Privately notify each player once when a persistent game cooldown ends."""
    try:
      snapshot = await asyncio.to_thread(self._load_saves)
      now = datetime.now(timezone.utc)
      candidates = []
      for uid, player in snapshot.items():
        if not str(uid).isdigit() or not isinstance(player, dict):
          continue
        if self._due_cooldown_notifications(player, now):
          candidates.append(str(uid))

      fissure_raw = snapshot.get("_fissure_cooldown_until")
      fissure_owner = str(snapshot.get("_fissure_cooldown_owner") or "")
      fissure_until = None
      if fissure_raw and fissure_owner.isdigit():
        try:
          fissure_until = datetime.fromisoformat(str(fissure_raw))
          if fissure_until.tzinfo is None:
            fissure_until = fissure_until.replace(tzinfo=timezone.utc)
          else:
            fissure_until = fissure_until.astimezone(timezone.utc)
        except (TypeError, ValueError, OverflowError):
          fissure_until = None
      fissure_due = bool(
          fissure_until and now >= fissure_until
          and snapshot.get("_fissure_cooldown_notified") != fissure_raw
      )

      if not candidates and not fissure_due:
        return

      # Acquire locks in the documented global -> user order. The scan only
      # locks users whose timers are due, then commits all reminder markers in
      # one storage transaction rather than writing the full save per player.
      from contextlib import AsyncExitStack
      deliveries: list[tuple[int, str, str, tuple[str, ...], str]] = []
      async with AsyncExitStack() as stack:
        if fissure_due:
          await stack.enter_async_context(self._global_lock())
        for uid in sorted(set(candidates + ([fissure_owner] if fissure_due else []))):
          await stack.enter_async_context(self._user_lock(uid))

        latest = await asyncio.to_thread(self._load_saves)
        changed = False
        for uid in candidates:
          player = latest.get(uid)
          if not isinstance(player, dict):
            continue
          due = self._due_cooldown_notifications(player, now)
          if not due:
            continue
          sent = player.setdefault("_cooldown_dm_notified", {})
          for key, _message in due:
            sent[key] = now.isoformat()
          if len(sent) > 32:
            for old_key in list(sent)[:-24]:
              sent.pop(old_key, None)
          language = normalize_language(player.get("language"))
          body = "\n".join(
              ui_text(language, message) for _key, message in due
          )
          deliveries.append((
              int(uid),
              language,
              ui_text(language, "⏰ **ASTRIX Cooldown Update**") + "\n" + body,
              tuple(key for key, _message in due),
              now.isoformat(),
          ))
          changed = True

        if fissure_due:
          owner = str(latest.get("_fissure_cooldown_owner") or "")
          owner_player = latest.get(owner) if owner.isdigit() else None
          current_raw = latest.get("_fissure_cooldown_until")
          if (
              owner == fissure_owner
              and current_raw == fissure_raw
              and latest.get("_fissure_cooldown_notified") != fissure_raw
              and isinstance(owner_player, dict)
              and owner_player.get("cooldown_dm_notifications", True)
          ):
            latest["_fissure_cooldown_notified"] = fissure_raw
            language = normalize_language(owner_player.get("language"))
            deliveries.append((
                int(owner),
                language,
                ui_text(
                    language,
                    "⏰ Your Fissure Beacon cooldown has ended. You can ignite another Beacon."
                ),
                ("__fissure__",),
                str(fissure_raw),
            ))
            changed = True

        if changed:
          await self._save_data(latest)

      # Send after the one atomic save. Markers are committed first to avoid
      # duplicate DMs if Discord accepts a message but the network times out.
      for user_id, _language, message, marker_keys, marker_value in deliveries:
        try:
          user = self.bot.get_user(user_id)
          if user is None:
            user = await self.bot.fetch_user(user_id)
          await user.send(message)
        except (discord.Forbidden, discord.NotFound):
          # The user has DMs closed or blocked the bot; keep the marker so the
          # bot does not repeatedly attempt an impossible delivery.
          continue
        except discord.HTTPException as exc:
          status = int(getattr(exc, "status", 0) or 0)
          if status == 429 or status >= 500:
            try:
              await self._release_cooldown_notification_markers(
                  user_id, marker_keys, marker_value
              )
            except Exception as release_exc:
              print(
                  "[ASTRIX] Could not release transient cooldown DM marker "
                  f"({type(release_exc).__name__})."
              )
          print(f"[ASTRIX] Cooldown DM delivery failed ({type(exc).__name__}, status={status}).")

    except Exception as exc:
      print(f"[ASTRIX] cooldown_dm_task error: {type(exc).__name__}: {exc}")

  @cooldown_dm_task.before_loop
  async def _before_cooldown_dm_task(self):
    await self.bot.wait_until_ready()

  def _get_active_event(self, data: dict) -> dict | None:
    ev = data.get("_global_event")
    if not isinstance(ev, dict):
      return None
    ends_at_str = ev.get("ends_at")
    if not ends_at_str:
      return None
    ends_at = datetime.fromisoformat(ends_at_str)
    now = datetime.now()
    if now >= ends_at:
      return None
    rem = ends_at - now
    hrs, rem_sec = divmod(int(rem.total_seconds()), 3600)
    mins, _ = divmod(rem_sec, 60)
    return {
        "name": ev.get("name", "Multiverse Fever"),
        "multiplier": float(ev.get("multiplier", 2.0)),
        "time_left": f"{hrs}h {mins}m",
    }

  def _get_dig_rest_left(self, player: dict) -> str | None:
    until = player.get("_dig_rest_until")
    if not until:
      return None
    try:
      end = datetime.fromisoformat(str(until))
    except (TypeError, ValueError):
      return None
    now = datetime.now(end.tzinfo)
    if now >= end:
      return None
    rem = end - now
    hrs, rem_sec = divmod(int(rem.total_seconds()), 3600)
    mins, _ = divmod(rem_sec, 60)
    return f"{hrs}h {mins}m"

  def _get_fissure_cooldown_left(self, data: dict) -> str | None:
    cd_str = data.get("_fissure_cooldown_until")
    if not cd_str:
      return None
    cd_until = datetime.fromisoformat(cd_str)
    now = datetime.now()
    if now >= cd_until:
      return None
    rem = cd_until - now
    hrs, rem_sec = divmod(int(rem.total_seconds()), 3600)
    mins, _ = divmod(rem_sec, 60)
    return f"{hrs}h {mins}m"

  def _format_hms(self, total_seconds: float) -> str:
    sec = max(0, int(total_seconds))
    hrs, rem = divmod(sec, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
      return f"{hrs}h {mins}m"
    if mins > 0:
      return f"{mins}m {secs}s"
    return f"{secs}s"

  def _command_cooldown_lines(self, ctx: commands.Context, language: str = "en") -> list[str]:
    """Return command rate limits using the invoking player's saved locale."""
    from types import SimpleNamespace

    message = getattr(ctx, "message", None) or SimpleNamespace(
        author=ctx.author, guild=ctx.guild, channel=ctx.channel
    )
    lines = []
    seen = set()
    for command in self.bot.walk_commands():
      mapping = getattr(command, "_buckets", None)
      cooldown = getattr(mapping, "_cooldown", None)
      if mapping is None or cooldown is None:
        continue
      name = getattr(command, "qualified_name", getattr(command, "name", "command"))
      if name in seen:
        continue
      seen.add(name)
      retry = 0.0
      try:
        bucket = mapping.get_bucket(message)
        if bucket is not None:
          retry = max(0.0, float(bucket.get_retry_after() or 0.0))
      except Exception:
        retry = 0.0
      interval = float(getattr(cooldown, "per", 0.0) or 0.0)
      rate = int(getattr(cooldown, "rate", 1) or 1)
      limit_template = "{rate} use(s) / {interval}s" if interval else "{rate} use(s)"
      limit = ui_text(language, limit_template).format(
          rate=rate, interval=f"{interval:g}"
      )
      if retry > 0:
        status = ui_text(language, "⏳ `{remaining}` remaining").format(
            remaining=self._format_hms(retry)
        )
      else:
        status = ui_text(language, "✅ Ready ({limit})").format(limit=limit)
      lines.append(ui_text(
          language, "• **{command}:** {status}"
      ).format(command=name.title(), status=status))
    return lines

  @commands.hybrid_command(
      name="cooldown",
      aliases=["cooldowns", "cd", "events"],
      description="View active global events, cooldowns & consumables",
  )
  async def cooldowns_cmd(self, ctx: commands.Context):
    """Cooldown dashboard lives in the core Museum cog, not the optional cog."""
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    try:
      data = await asyncio.to_thread(self._load_saves)
      uid = str(ctx.author.id)
      player = self._get_player(uid, data)
      language = normalize_language(player.get("language"))
      lines = self.get_cooldowns_lines(uid, player, data, language)
      if not isinstance(lines, list):
        lines = list(lines or [])
      command_lines = self._command_cooldown_lines(ctx, language)
      if command_lines:
        lines.extend(["", "⚙️ **Command Rate Limits**", *command_lines])
      if is_phone_mode(player):
        text_view = PhoneTextPager(
            requester_id=ctx.author.id,
            title=ui_text(language, "ASTRIX — {username}'s Cooldowns").format(username=ctx.author.display_name),
            description=ui_text(language, "Active events, player timers and command rate limits."),
            entries=[line for line in lines if str(line).strip()],
            per_page=5,
            empty_message=ui_text(language, "No cooldown data found."),
            language=language,
        )
        return await self._send_localized(
            ctx, embed=text_view.build_embed(), view=text_view
        )
      embed = discord.Embed(
          title=ui_text(language, "⏱️ {username} — Cooldowns & Timers").format(username=ctx.author.display_name),
          description="\n".join(lines) or ui_text(language, "*No cooldown data found.*"),
          color=discord.Color.teal(),
      )
      # Keep the core cooldown command independent of optional cogs while
      # still applying the curator's saved language to its embed.
      await self._send_localized(ctx, embed=embed)
    except Exception:
      import logging
      logging.getLogger(__name__).exception(
          "Failed to render cooldown dashboard for user %s", ctx.author.id
      )
      try:
        await self._send_localized(
            ctx,
            "⚠️ I couldn't load the cooldown dashboard. The error was logged; "
            "please try again shortly.",
        )
      except Exception:
        logging.getLogger(__name__).exception(
            "Could not send cooldown dashboard error response"
        )

  @commands.hybrid_command(
      name="notifications",
      aliases=["notify"],
      description="Enable or disable private cooldown reminders",
  )
  async def notifications_cmd(self, ctx: commands.Context, mode: str = "status"):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    choice = str(mode or "status").strip().lower()
    if choice not in {"on", "off", "status"}:
      return await self._send_localized(ctx, "Usage: a notifications on|off|status.")
    async with self._user_lock(ctx.author.id):
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(ctx.author.id), data)
      language = normalize_language(player.get("language"))
      if choice == "status":
        enabled = bool(player.get("cooldown_dm_notifications", True))
        message = ui_text(
            language,
            "Private cooldown reminders are currently **{status}**.",
        ).format(status="ON" if enabled else "OFF")
        return await self._send_localized(ctx, message, _language=language)
      enabled = choice == "on"
      player["cooldown_dm_notifications"] = enabled
      await self._save_data(data)
    message = ui_text(
        language,
        "Private cooldown reminders are now **{status}**.",
    ).format(status="ON" if enabled else "OFF")
    return await self._send_localized(ctx, message, _language=language)

  def get_cooldowns_lines(
      self, uid: str, player: dict, data: dict, language: str = "en"
  ) -> list[str]:
    """Build the cooldown dashboard directly in the player's saved language."""
    language = normalize_language(language)
    now = datetime.now()
    lines: list[str] = []

    ev = self._get_active_event(data)
    if ev:
      lines.append(ui_text(
          language,
          "🎉 **Global Event:** `{name}` (`x{multiplier}`) — `{time_left}` left"
      ).format(
          name=ev["name"],
          multiplier=f"{float(ev['multiplier']):.2f}",
          time_left=ev["time_left"],
      ))
    else:
      lines.append(ui_text(language, "🎉 **Global Event:** *None active*"))

    try:
      fissure_cd = self._get_fissure_cooldown_left(data)
    except (TypeError, ValueError):
      fissure_cd = None
    if fissure_cd:
      lines.append(ui_text(
          language, "🏮 **Fissure Beacon:** ⏳ `{remaining}` remaining"
      ).format(remaining=fissure_cd))
    else:
      lines.append(ui_text(language, "🏮 **Fissure Beacon:** ✅ Ready"))

    exp_raw = player.get("expedition_end") or player.get("dig_start")
    if exp_raw:
      try:
        exp_start = datetime.fromisoformat(str(exp_raw))
        exp_now = datetime.now(exp_start.tzinfo)
        elapsed = max(0.0, (exp_now - exp_start).total_seconds())
        cap_hrs = 36.0 if self._has_active_item(player, "afk_radar") else 24.0
        capped_sec = min(cap_hrs * 3600, elapsed)
        claim_wait = max(0.0, 180.0 - elapsed)
        lines.append(ui_text(
            language,
            "⛏️ **Expedition Progress:** 🔄 Active (`{elapsed}h / {cap}h AFK cap`)"
        ).format(elapsed=f"{capped_sec / 3600:.1f}", cap=f"{cap_hrs:g}"))
        if claim_wait > 0:
          lines.append(ui_text(
              language, "📦 **Expedition Claim:** ⏳ Available in `{remaining}`"
          ).format(remaining=self._format_hms(claim_wait)))
        else:
          lines.append(ui_text(language, "📦 **Expedition Claim:** ✅ Ready to claim"))
      except (TypeError, ValueError):
        lines.append(ui_text(language, "⛏️ **Expedition:** ⚠️ Could not read its saved timer"))
    else:
      rest_left = self._get_dig_rest_left(player)
      if rest_left:
        lines.append(ui_text(
            language, "⛏️ **Dig Recovery:** ⏳ `{remaining}` remaining"
        ).format(remaining=rest_left))
      else:
        lines.append(ui_text(language, "⛏️ **Expedition (`a dig`):** ✅ Ready"))

    today_date = player_local_date(player.get("timezone"))
    today_str = today_date.isoformat()
    if player.get("last_daily") == today_str:
      from zoneinfo import ZoneInfo
      try:
        daily_zone = ZoneInfo(str(player.get("timezone") or "UTC"))
      except Exception:
        daily_zone = ZoneInfo("UTC")
      daily_now = datetime.now(daily_zone)
      tomorrow = datetime.combine(
          today_date + timedelta(days=1), datetime.min.time(), tzinfo=daily_zone
      )
      rem_daily = (tomorrow - daily_now).total_seconds()
      lines.append(ui_text(
          language, "📅 **Daily Check-In:** ⏳ `{remaining}`"
      ).format(remaining=self._format_hms(rem_daily)))
    else:
      lines.append(ui_text(language, "📅 **Daily Check-In:** ✅ Ready"))

    last_v = player.get("last_vote")
    if last_v:
      try:
        elapsed_v = (now - datetime.fromisoformat(last_v)).total_seconds()
        if elapsed_v < 43200:
          lines.append(ui_text(
              language, "🗳️ **Vote Reward:** ⏳ `{remaining}`"
          ).format(remaining=self._format_hms(43200 - elapsed_v)))
        else:
          lines.append(ui_text(language, "🗳️ **Vote Reward:** ✅ Ready"))
      except Exception:
        lines.append(ui_text(language, "🗳️ **Vote Reward:** ✅ Ready"))
    else:
      lines.append(ui_text(language, "🗳️ **Vote Reward:** ✅ Ready"))

    return lines

  async def set_global_event(
      self,
      multiplier: float,
      hours: float,
      name: str = "Multiverse Fever",
      auto_triggered: bool = False,
      language: str = "en",
  ) -> str:
    language = normalize_language(language)
    data = await asyncio.to_thread(self._load_saves)
    if multiplier <= 1.0 or hours <= 0:
      data.pop("_global_event", None)
      await self._save_data(data)
      return ui_text(
          language,
          "🛑 **Global Event Ended.** Drop rates and Coin income returned to normal.",
      )

    ends_at = datetime.now() + timedelta(hours=hours)
    data["_global_event"] = {
        "name": name,
        "multiplier": round(multiplier, 2),
        "ends_at": ends_at.isoformat(),
    }
    await self._save_data(data)
    return ui_text(
        language,
        "🎉 **Global Event Started: `{name}`!**\n"
        "• **Bonus:** **x{multiplier}** Museum Coin Income & Rare+ Drop Luck\n"
        "• **Duration:** **{hours} hour(s)**",
    ).format(
        name=name,
        multiplier=f"{multiplier:.2f}",
        hours=f"{hours:g}",
    )

  async def process_shop_buy(
      self,
      uid: str,
      item_id: str,
      qty: int = 1,
      channel: discord.abc.Messageable | None = None,
  ) -> str:
    async with self._user_lock(uid):
      return await self._process_shop_buy_locked(
          uid, item_id, qty=qty, channel=channel
      )

  async def _process_shop_buy_locked(
      self,
      uid: str,
      item_id: str,
      qty: int = 1,
      channel: discord.abc.Messageable | None = None,
  ) -> str:
    key = item_id.strip().lower()
    if key not in SHOP_ITEMS:
      valid_ids = ", ".join(f"`{k}`" for k in SHOP_ITEMS)
      return f"❌ Unknown shop item `{item_id}`. Valid IDs: {valid_ids}."
    it = SHOP_ITEMS[key]
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(uid, data)
    player["started"] = True

    currency = str(it.get("currency", "coins")).lower()
    wallet_key = self._shard_key() if currency == "shards" else "coins"
    currency_label = SHARD_CURRENCY.get("name", "Astral Shards") if currency == "shards" else "Coins"
    balance = int(player.get(wallet_key, 0))

    if not it.get("consumable"):
      if key in player.get("owned_items", []):
        return f"ℹ️ You already own **{it['name']}**!"
      if balance < it["cost"]:
        return (
            f"❌ Need **{it['cost']:,} {currency_label}** for **{it['name']}** "
            f"(Balance: **{balance:,}**)."
        )
      player[wallet_key] = balance - int(it["cost"])
      player.setdefault("owned_items", []).append(key)
      if it.get("toggleable"):
        player.setdefault("item_toggles", {})[key] = self._item_toggle_default(key)
      if key == "auto_curate":
        self._auto_curate_displays(player)
      auto_equip_logs = []
      notes = self._evaluate_achievements(player)
      auto_logs = self._run_auto_upgrade(player)
      await self._save_data(data)
      extra_lines = auto_equip_logs + auto_logs + notes
      extra = ("\n" + "\n".join(extra_lines)) if extra_lines else ""
      return f"🎉 Purchased **{it['emoji']} {it['name']}**!{extra}"

    amount = max(1, min(50, int(qty)))
    total_cost = int(it["cost"]) * amount
    if balance < total_cost:
      return (
          f"❌ Need **{total_cost:,} {currency_label}** for "
          f"**{amount}x {it['name']}** (Balance: **{balance:,}**)."
      )

    player[wallet_key] = balance - total_cost
    player["consumables"][key] = player["consumables"].get(key, 0) + amount
    notes = self._evaluate_achievements(player)
    await self._save_data(data)
    extra = ("\n" + "\n".join(notes)) if notes else ""
    return (
        f"🛍️ Purchased **{amount}x {it['emoji']} {it['name']}** for"
        f" **{total_cost:,} {currency_label}**! Use with `a shop use {key}`.{extra}"
    )

  async def grant_full_unlock(self, uid: str, language: str = "en") -> str:
    language = normalize_language(language)
    await asyncio.to_thread(self._sync_character_registry, force=True)
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(uid, data)
    shard_k = self._shard_key()

    player["started"] = True
    player["coins"] += 999999
    player[shard_k] = int(player.get(shard_k, 0)) + 500
    player["museum_lv"] = max(player["museum_lv"], 20)
    player["dig_lv"] = max(player["dig_lv"], 20)
    player["fragments"] = {}
    player["completed"] = list(self._all_pool_keys)
    player["owned_items"] = [
        k for k, v in SHOP_ITEMS.items() if not v.get("consumable")
    ]
    player["item_toggles"] = {k: self._item_toggle_default(k) for k in player["owned_items"]}
    player["consumables"] = {
        k: 10 for k, v in SHOP_ITEMS.items() if v.get("consumable")
    }
    player["achievements"] = [a["id"] for a in ACHIEVEMENTS]
    player["equipped_title"] = "Mythic Chosen"
    player["stones"] = {"rough": 50, "astral": 50, "primordial": 50}

    max_slots = player["museum_lv"] + 2
    pool = self.artifact_pool
    sorted_best = sorted(
        self._museum_eligible_names(player.get("completed", [])),
        key=lambda n: (
            TIER_ORDER.index(pool.get(n, {}).get("rarity", "Common"))
            if pool.get(n, {}).get("rarity", "Common") in TIER_ORDER
            else 0
        ),
        reverse=True,
    )
    player["displayed"] = sorted_best[:max_slots]

    await self._save_data(data)
    return ui_text(
        language,
        "👑 **Owner Full-Unlock Complete!**\n"
        "• **Unlocked Items:** {unlocked} / {total} (100%)\n"
        "• **Achievements:** {achievements} / {achievement_total} (100%)\n"
        "• **Shop Passes & Items:** Unlocked + 10x consumables\n"
        "• **Museum & Excavation:** Lv.{museum_level} / Lv.{excavation_level}\n"
        "• **Balance:** {coins} Coins • {shards} {shard_name}",
    ).format(
        unlocked=len(player["completed"]),
        total=len(pool),
        achievements=len(player["achievements"]),
        achievement_total=len(ACHIEVEMENTS),
        museum_level=player["museum_lv"],
        excavation_level=player["dig_lv"],
        coins=f"{player['coins']:,}",
        shards=f"{player[shard_k]:,}",
        shard_name=SHARD_CURRENCY.get("name", "Astral Shards"),
    )

  @commands.hybrid_command(
      name="profile",
      aliases=["p"],
      description="View your full Multiverse Museum Curator Profile",
  )
  async def profile_cmd(
      self, ctx: commands.Context, member: discord.Member | None = None
  ):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    await asyncio.to_thread(self._sync_character_registry)
    target = member or ctx.author
    async with self._user_lock(target.id):
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(target.id), data)
      before_ach = set(player.get("achievements", []))
      notes = self._evaluate_achievements(player)
      if notes or set(player.get("achievements", [])) != before_ach:
        await self._save_data(data)

    viewer_player = self._get_player(str(ctx.author.id), data)

    embed = discord.Embed(
        color=discord.Color.from_rgb(230, 184, 92),
    )
    showcase_entries = []
    for item_name in player.get("completed", []):
      info = self.artifact_pool.get(item_name) or {}
      if not info:
        continue
      showcase_entries.append({
          "name": item_name,
          "game": info.get("game", "HSR"),
          "rarity": info.get("rarity", "Common"),
          "section": info.get("section", "Characters"),
          "local_image": info.get("local_image"),
          "image_url": info.get("image_url"),
      })
    # Prefer Discord's Asset.read(): it resolves server-specific avatars and
    # uses discord.py's authenticated HTTP session. Fall back to global/default
    # avatars if the guild avatar is unavailable or the CDN request fails.
    avatar_bytes = await _read_profile_avatar(target)
    view = CuratorProfileView(
        self, requester_id=ctx.author.id, target_user=target,
        overview_embed=embed, entries=showcase_entries, player=player,
        avatar_bytes=avatar_bytes,
    )
    # Render the full Stitch Profile dashboard with its multi-select detail menu.
    first_embed, first_files = await asyncio.to_thread(view._build_tab_payload)
    message = await self._send_localized(ctx, 
        embed=first_embed,
        files=first_files,
        view=view,
    )
    view.message = message

  @commands.hybrid_command(
      name="unlock",
      aliases=["u"],
      description=(
          "Browse unlocked characters & armaments with detail & image previews"
      ),
  )
  async def unlock_cmd(
      self, ctx: commands.Context, member: discord.Member | None = None
  ):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await defer_interaction(ctx.interaction, thinking=True)
    await asyncio.to_thread(self._sync_character_registry)
    target = member or ctx.author
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(target.id), data)
    pool = self.artifact_pool

    unlocked_chars = self.get_unlocked_characters(player)
    unlocked_arms = self.get_unlocked_armaments(player)

    unlocked_entries: list[dict] = []
    owned_norm = {_norm_slug(name) for name in (unlocked_chars + unlocked_arms)}
    seen_entries: set[str] = set()
    for ent in self.index_entries:
      if not isinstance(ent, dict) or not ent.get("name"):
        continue
      name = str(ent["name"]).strip()
      slug = _norm_slug(name)
      if not slug or slug in seen_entries:
        continue
      seen_entries.add(slug)
      info = pool.get(name) or {}
      section = str(info.get("section") or ent.get("section") or "Characters")
      sec_low = section.strip().lower()
      is_arm = sec_low in ARMAMENT_SECTIONS
      is_char = sec_low == "characters" or slug in CHARACTER_ALIASES
      if not (is_arm or is_char):
        continue
      game = info.get("game") or ent.get("game") or "HSR"
      unlocked_entries.append({
          "name": name, "game": game, "section": section,
          "rarity": info.get("rarity") or ent.get("rarity") or "Common",
          "subtitle": ent.get("subtitle") or f"{game} {section}",
          "lore": ent.get("lore") or f"{section}: {name}.",
          "local_image": info.get("local_image") or ent.get("local_image"),
          "image_url": info.get("image_url") or ent.get("image_url"),
          "is_unlocked": slug in owned_norm,
      })

    viewer_player = self._get_player(str(ctx.author.id), data)
    view = UnlockedCollectionView(
        self,
        requester_id=ctx.author.id,
        target_user=target,
        entries=unlocked_entries,
        unlocked_chars=unlocked_chars,
        unlocked_arms=unlocked_arms,
        fragments=player.get("fragments") or {},
        language=player.get("language", "en"),
        phone_mode=is_phone_mode(player),
    )
    section_view = SectionedUnlockView(view)
    await section_view._render_async()
    message = await self._send_localized(ctx, files=section_view.banner_files + section_view.render_files, view=section_view)
    section_view.message = message
    return message

  async def _claim_quest_rewards(self, player: dict, state: dict, quests: list[dict]) -> list[str]:
    progress = state.get("progress") or {}
    claimed = set(state.get("claimed") or [])
    shard_key = self._shard_key()
    shard_name = SHARD_CURRENCY.get("name", "Astral Shards")
    rewards = []
    for quest in quests:
      qid = quest["id"]
      if int(progress.get(qid, 0) or 0) < int(quest.get("target", 1) or 1) or qid in claimed:
        continue
      claimed.add(qid)
      coins = int(quest.get("reward_coins", 0) or 0)
      shards = int(quest.get("reward_shards", 0) or 0)
      player["coins"] = int(player.get("coins", 0) or 0) + coins
      player[shard_key] = int(player.get(shard_key, 0) or 0) + shards
      rewards.append(f"✓ {quest['name']} · +{coins:,} Coins · +{shards} {shard_name}")
    state["claimed"] = sorted(claimed)
    return rewards

  @commands.hybrid_command(
      name="quest",
      aliases=["q", "quests", "dq"],
      description="View & claim quick Daily Quests",
  )
  async def quest_cmd(self, ctx: commands.Context, action: str = ""):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    async with self._user_lock(ctx.author.id):
      return await self._quest_cmd_locked(ctx, action)

  async def _quest_cmd_locked(self, ctx: commands.Context, action: str = ""):
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    player["started"] = True
    action_key = action.strip().lower().replace("-", "_")
    if action_key in ("weekly", "week", "w", "weekly_claim", "week_claim"):
      state = self._ensure_weekly_quests(player)
      rewards = []
      if action_key in ("weekly_claim", "week_claim"):
        rewards = await self._claim_quest_rewards(player, state, WEEKLY_QUESTS)
        if rewards:
          self._evaluate_achievements(player)
          self._run_auto_upgrade(player)
      await self._save_data(data)
      quest_view = DailyQuestView(
          self, ctx.author.id, player=player,
          newly_claimed=rewards,
          phone_mode=is_phone_mode(player),
          weekly=True,
      )
      embed, file = await asyncio.to_thread(quest_view.build_payload)
      message = await self._send_localized(ctx, embed=embed, file=file, view=quest_view)
      quest_view.message = message
      return message
    dq = self._ensure_daily_quests(player)
    progress = dq["progress"]
    claimed = set(dq["claimed"])
    shard_k = self._shard_key()
    shard_emoji = SHARD_CURRENCY.get("emoji", "💠")

    claim_mode = action.strip().lower() in ("claim", "all", "collect")
    newly_claimed = []

    if claim_mode:
      for q in DAILY_QUESTS:
        qid = q["id"]
        cur = int(progress.get(qid, 0))
        tgt = int(q.get("target", 1))
        if cur >= tgt and qid not in claimed:
          claimed.add(qid)
          c_rew = int(q.get("reward_coins", 0))
          s_rew = int(q.get("reward_shards", 0))
          player["coins"] = int(player.get("coins", 0)) + c_rew
          player[shard_k] = int(player.get(shard_k, 0)) + s_rew
          newly_claimed.append(
              f"✅ **{q['name']}** (+{c_rew:,} Coins, +{s_rew}"
              f" {shard_emoji} {shard_name})"
          )
      dq["claimed"] = list(claimed)
      if newly_claimed:
        self._evaluate_achievements(player)
        auto_logs = self._run_auto_upgrade(player)
        newly_claimed.extend(auto_logs)
        await self._save_data(data)

    lines = []
    for q in DAILY_QUESTS:
      qid = q["id"]
      cur = min(int(progress.get(qid, 0)), int(q.get("target", 1)))
      tgt = int(q.get("target", 1))
      if qid in claimed:
        badge = "✅ Claimed"
      elif cur >= tgt:
        badge = "🎁 Ready (`a q claim`)"
      else:
        badge = f"`{cur}/{tgt}`"
      lines.append(
          f"• **{q['name']}** {badge} — {q['desc']}\n"
          f"  └ Reward: **+{q.get('reward_coins', 0):,} Coins** &"
          f" **+{q.get('reward_shards', 0)}** {shard_emoji} {shard_name}"
      )

    quest_view = DailyQuestView(
        self, ctx.author.id, player=player,
        newly_claimed=newly_claimed,
        phone_mode=is_phone_mode(player),
    )
    embed, file = await asyncio.to_thread(quest_view.build_payload)
    message = await self._send_localized(ctx, embed=embed, file=file, view=quest_view)
    quest_view.message = message
    return message


  @commands.command(name="admin_unlock_all", hidden=True)
  @commands.is_owner()
  async def admin_unlock_all_cmd(
      self, ctx: commands.Context, user: discord.Member = None
  ):
    target = user or ctx.author
    data = await asyncio.to_thread(self._load_saves)
    language = normalize_language(self._get_player(str(ctx.author.id), data).get("language"))
    summary = await self.grant_full_unlock(str(target.id), language=language)
    await self._send_localized(
        ctx,
        ui_text(language, "Target: {mention}\n{summary}").format(
            mention=target.mention, summary=summary
        ),
        _language=language,
        delete_after=15,
        allowed_mentions=discord.AllowedMentions.none(),
    )

  @commands.command(name="admin_event", hidden=True)
  @commands.is_owner()
  async def admin_event_cmd(
      self,
      ctx: commands.Context,
      multiplier: float = 2.0,
      hours: float = 24.0,
      *,
      name: str = "Multiverse Fever",
  ):
    data = await asyncio.to_thread(self._load_saves)
    language = normalize_language(self._get_player(str(ctx.author.id), data).get("language"))
    msg = await self.set_global_event(
        multiplier, hours, name, language=language
    )
    await self._send_localized(ctx, msg, _language=language)

  # ------------------------------------------------------------------
  # Admin helpers (dùng chung cho lệnh admin_* và Owner Panel)
  # ------------------------------------------------------------------
  @staticmethod
  def _admin_parse_amount(token: str) -> int | None:
    m = re.fullmatch(r"([+-]?\d[\d,_]*)([kKmMbB]?)", (token or "").strip())
    if not m:
      return None
    try:
      base = int(m.group(1).replace(",", "").replace("_", ""))
    except ValueError:
      return None
    mult = {"": 1, "k": 1_000, "m": 1_000_000, "b": 1_000_000_000}
    return base * mult[m.group(2).lower()]

  def _admin_split_amount_name(self, raw: str) -> tuple[int | None, str]:
    tokens = (raw or "").split()
    if not tokens:
      return None, ""
    amt = self._admin_parse_amount(tokens[0])
    if amt is not None:
      return amt, " ".join(tokens[1:]).strip()
    amt = self._admin_parse_amount(tokens[-1])
    if amt is not None:
      return amt, " ".join(tokens[:-1]).strip()
    return None, " ".join(tokens)

  def _admin_resolve_target(self, name: str) -> tuple[str, str, str] | None:
    """Trả về (kind, key, display) với kind: coins/shards/geode/shop/entry."""
    slug = _norm_slug(name)
    if not slug:
      return None
    if slug in ("coin", "coins"):
      return "coins", "coins", "Coins"
    shard_name = SHARD_CURRENCY.get("name", "Astral Shards")
    if slug in {
        "shard",
        "shards",
        "astralshard",
        "astralshards",
        _norm_slug(shard_name),
    }:
      return "shards", self._shard_key(), shard_name
    for key, st in GEODE_STONES.items():
      if slug in {key, f"{key}geode", f"{key}geodestone", _norm_slug(st["name"])}:
        return "geode", key, st["name"]
    for key, it in SHOP_ITEMS.items():
      if slug in {_norm_slug(key), _norm_slug(it["name"])}:
        return "shop", key, it["name"]
    match, _ = self._find_pool_entry(name)
    if match:
      return "entry", match, match
    return None

  def _admin_apply_give(
      self, player: dict, kind: str, key: str, display: str, amount: int
  ) -> str:
    if kind == "coins":
      player["coins"] = int(player.get("coins", 0)) + amount
      return f"**+{amount:,} Coins** (now {player['coins']:,})"
    if kind == "shards":
      player[key] = int(player.get(key, 0)) + amount
      emoji = SHARD_CURRENCY.get("emoji", "💠")
      return f"**+{amount:,} {emoji} {display}** (now {player[key]:,})"
    if kind == "geode":
      stones = player.setdefault("stones", {})
      stones[key] = int(stones.get(key, 0)) + amount
      emoji = GEODE_STONES[key].get("emoji", "🪨")
      return f"**+{amount:,} {emoji} {display}** (now {stones[key]:,})"
    if kind == "shop":
      it = SHOP_ITEMS[key]
      if it.get("consumable"):
        cons = player.setdefault("consumables", {})
        cons[key] = int(cons.get(key, 0)) + amount
        return f"**+{amount:,}x {display}** (now {cons[key]:,})"
      owned = player.setdefault("owned_items", [])
      if key in owned:
        return f"*already owns {display}*"
      owned.append(key)
      if it.get("toggleable"):
        player.setdefault("item_toggles", {})[key] = self._item_toggle_default(key)
      if key == "auto_curate":
        self._auto_curate_displays(player)
      elif key == "auto_upgrade":
        self._run_auto_upgrade(player)
      elif key == "auto_equip_best":
        return f"**{display}** (pass unlocked)"
    # kind == "entry": character / armament / relic
    if self._is_completed_item(player, display):
      return f"*already owns {display}*"
    frags = player.setdefault("fragments", {})
    cur = int(frags.get(display, 0)) + amount
    entry_info = self.artifact_pool.get(display, {})
    required = required_fragments_for_entry(display, entry_info)
    if cur >= required:
      frags.pop(display, None)
      player.setdefault("completed", []).append(display)
      self._auto_curate_displays(player)
      return f"**{display}** ({required}/{required} — fully unlocked)"
    frags[display] = cur
    return f"**+{amount} fragment(s) of {display}** ({cur}/{required})"

  def _admin_apply_take(
      self, player: dict, kind: str, key: str, display: str, amount: int
  ) -> str:
    if kind == "coins":
      removed = min(amount, max(0, int(player.get("coins", 0))))
      player["coins"] = int(player.get("coins", 0)) - removed
      return f"**-{removed:,} Coins** (now {player['coins']:,})"
    if kind == "shards":
      cur = max(0, int(player.get(key, 0)))
      removed = min(amount, cur)
      player[key] = cur - removed
      return f"**-{removed:,} {display}** (now {player[key]:,})"
    if kind == "geode":
      stones = player.setdefault("stones", {})
      cur = max(0, int(stones.get(key, 0)))
      removed = min(amount, cur)
      stones[key] = cur - removed
      return f"**-{removed:,} {display}** (now {stones[key]:,})"
    if kind == "shop":
      if SHOP_ITEMS[key].get("consumable"):
        cons = player.setdefault("consumables", {})
        cur = max(0, int(cons.get(key, 0)))
        removed = min(amount, cur)
        cons[key] = cur - removed
        return f"**-{removed:,}x {display}** (now {cons[key]:,})"
      owned = player.setdefault("owned_items", [])
      if key not in owned:
        return f"*does not own {display}*"
      owned.remove(key)
      player.setdefault("item_toggles", {}).pop(key, None)
      return f"**{display}** (pass revoked)"
    # entry: thu hồi hoàn toàn
    target = _norm_slug(display)
    had = self._is_completed_item(player, display) or display in (
        player.get("fragments") or {}
    )
    player["completed"] = [
        x
        for x in (player.get("completed") or [])
        if not (isinstance(x, str) and _norm_slug(x) == target)
    ]
    player["displayed"] = [
        x
        for x in (player.get("displayed") or [])
        if not (isinstance(x, str) and _norm_slug(x) == target)
    ]
    player["team"] = [
        x
        for x in (player.get("team") or [])
        if not (isinstance(x, str) and _norm_slug(x) == target)
    ]
    (player.get("fragments") or {}).pop(display, None)
    eq = player.get("equipped_armaments") or {}
    for k in list(eq.keys()):
      if _norm_slug(str(k)) == target or _norm_slug(str(eq[k])) == target:
        del eq[k]
    return f"**{display}** (revoked)" if had else f"*did not own {display}*"

  async def admin_reset_cooldowns(self, uid: str, language: str = "en") -> str:
    language = normalize_language(language)
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(uid, data)
    player["last_daily"] = None
    player["last_vote"] = None
    data.pop("_fissure_cooldown_until", None)
    await self._save_data(data)
    return ui_text(
        language,
        "⏱️ Reset `a daily`, `a vote` and the server-wide Fissure Beacon cooldown.",
    )

  def admin_make_backup_file(self) -> "discord.File | None":
    path = self.storage.save_file
    if not os.path.isfile(path):
      return None
    with open(path, "rb") as f:
      buf = io.BytesIO(f.read())
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return discord.File(buf, filename=f"museum_saves_{stamp}.json")

  # ------------------------------------------------------------------
  # Admin commands
  # ------------------------------------------------------------------
  @commands.command(name="admin_give", hidden=True)
  @commands.is_owner()
  async def admin_give_cmd(
      self, ctx: commands.Context, user: discord.Member, *, args: str = ""
  ):
    async with self._user_lock(user.id):
      amount, name = self._admin_split_amount_name(args)
      if amount is None or not name:
        return await self._send_localized(ctx, 
            "❌ Usage: `a admin_give @user <amount> <name>`\n"
            "Name = `coins`, `astral shards`, `rough`/`astral`/`primordial`, a"
            " shop item, or a character/armament (amount = fragments, `3` ="
            " full unlock). Amount accepts `50k` / `5m`.",
            delete_after=25,
        )
      if amount <= 0:
        return await self._send_localized(ctx, 
            "❌ Amount must be positive. Use `a admin_take` to remove things.",
            delete_after=15,
        )
      amount = min(amount, 1_000_000_000_000)

      await asyncio.to_thread(self._sync_character_registry)
      target = self._admin_resolve_target(name)
      if not target:
        return await self._send_localized(ctx, 
            f"❌ Unknown name `{name}`. Try `coins`, `astral shards`, `rough`,"
            " `astral`, `primordial`, a shop item id, or a character/armament"
            " name.",
            delete_after=15,
        )
      kind, key, display = target

      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(user.id), data)
      player["started"] = True
      summary = self._admin_apply_give(player, kind, key, display, amount)
      self._evaluate_achievements(player)
      await self._save_data(data)
      await self._send_localized(ctx, 
          f"✅ Gave {summary} to {user.mention}.",
          delete_after=15,
          allowed_mentions=discord.AllowedMentions.none(),
      )

  @commands.command(name="admin_take", hidden=True)
  @commands.is_owner()
  async def admin_take_cmd(
      self, ctx: commands.Context, user: discord.Member, *, args: str = ""
  ):
    async with self._user_lock(user.id):
      amount, name = self._admin_split_amount_name(args)
      if not name:
        return await self._send_localized(ctx, 
            "❌ Usage: `a admin_take @user <amount> <name>` (amount is ignored"
            " for passes and characters/armaments, which are revoked).",
            delete_after=20,
        )
      await asyncio.to_thread(self._sync_character_registry)
      target = self._admin_resolve_target(name)
      if not target:
        return await self._send_localized(ctx, f"❌ Unknown name `{name}`.", delete_after=15)
      kind, key, display = target
      if amount is None:
        amount = 1
      if amount <= 0:
        return await self._send_localized(ctx, "❌ Amount must be positive.", delete_after=15)
      amount = min(amount, 1_000_000_000_000)

      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(user.id), data)
      summary = self._admin_apply_take(player, kind, key, display, amount)
      await self._save_data(data)
      await self._send_localized(ctx, 
          f"🧹 Took {summary} from {user.mention}.",
          delete_after=15,
          allowed_mentions=discord.AllowedMentions.none(),
      )

  @commands.command(name="admin_set", hidden=True)
  @commands.is_owner()
  async def admin_set_cmd(
      self,
      ctx: commands.Context,
      user: discord.Member,
      field: str = "",
      value: str = "",
  ):
    async with self._user_lock(user.id):
      shard_k = self._shard_key()
      fields: dict[str, tuple[str, str]] = {
          "coins": ("coins", "Coins"),
          "coin": ("coins", "Coins"),
          "shards": (shard_k, "Astral Shards"),
          "shard": (shard_k, "Astral Shards"),
          "museum_lv": ("museum_lv", "Museum Lv"),
          "museum": ("museum_lv", "Museum Lv"),
          "dig_lv": ("dig_lv", "Dig Lv"),
          "dig": ("dig_lv", "Dig Lv"),
          "streak": ("daily_streak", "Daily Streak"),
          "rough": ("stones:rough", "Rough Geodes"),
          "astral": ("stones:astral", "Astral Geodes"),
          "primordial": ("stones:primordial", "Primordial Cores"),
      }
      f_key = (field or "").strip().lower().replace(" ", "_")
      val = self._admin_parse_amount(value)
      if f_key not in fields or val is None or val < 0:
        return await self._send_localized(ctx, 
            "❌ Usage: `a admin_set @user <field> <value>`\nFields: "
            + ", ".join(f"`{k}`" for k in (
                "coins", "shards", "rough", "astral", "primordial",
                "museum_lv", "dig_lv", "streak",
            )),
            delete_after=20,
        )
      path, label = fields[f_key]
      val = min(val, 1_000_000_000_000)
      if path in ("museum_lv", "dig_lv"):
        val = max(1, min(val, 999))

      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(user.id), data)
      player["started"] = True
      if path.startswith("stones:"):
        player.setdefault("stones", {})[path.split(":", 1)[1]] = val
      else:
        player[path] = val
      await self._save_data(data)
      await self._send_localized(ctx, 
          f"🛠️ Set **{label}** of {user.mention} to **{val:,}**.",
          delete_after=15,
          allowed_mentions=discord.AllowedMentions.none(),
      )

  @commands.command(name="admin_progression_audit", hidden=True)
  @commands.is_owner()
  async def admin_progression_audit_cmd(self, ctx: commands.Context):
    """Generate a read-only Excavation and Museum upgrade curve report."""
    report = await asyncio.to_thread(
        build_progression_upgrade_report,
        max_level=100,
        expedition_hours=24.0,
        rest_hours=float(DIG_REST_HOURS),
    )
    first_dig = report["excavation"][0]
    last_dig = report["excavation"][-1]
    first_museum = report["museum"][0]
    content = (
        "📈 **ASTRIX Progression Upgrade Audit**\n"
        f"Excavation Lv.1→2: **{first_dig['next_upgrade_cost']:,} Coins**; "
        f"base full-expedition gain: **+{first_dig['incremental_coins_per_full_expedition']:,.0f} Coins** "
        f"(about {first_dig['full_expedition_claims_to_recover_upgrade_cost']:.2f} full claims to recover).\n"
        f"Excavation Lv.{last_dig['from_level']}→100: **{last_dig['next_upgrade_cost']:,} Coins**.\n"
        f"Museum Lv.1→2: **{first_museum['next_upgrade_cost']:,} Coins** "
        f"for **+1 display slot**; no direct Coin return is assumed.\n"
        f"Total cost Lv.1→100 — Excavation: **{report['total_cost_to_max']['excavation']:,}**; "
        f"Museum: **{report['total_cost_to_max']['museum']:,} Coins**.\n"
        "*Base-case diagnostic only; buffs, event multipliers, stochastic drops, "
        "Curio mix and actual player inventory are excluded.*"
    )
    file = discord.File(
        io.BytesIO(json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8")),
        filename="astrix_progression_upgrade_audit.json",
    )
    await ctx.send(content=content, file=file)

  @commands.command(name="admin_gameplay_audit", hidden=True)
  @commands.is_owner()
  async def admin_gameplay_audit_cmd(self, ctx: commands.Context, trials: int = 20):
    """Audit the live gameplay economy, AFK scenarios, Museum and collection completion."""
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    await asyncio.to_thread(self._sync_character_registry)
    pool_snapshot = {
        name: dict(info)
        for name, info in (self.artifact_pool or {}).items()
        if isinstance(info, dict)
    }
    try:
      report = await asyncio.to_thread(
          build_gameplay_balance_report,
          pool_snapshot,
          trials=max(5, min(100, int(trials))),
          seed=2815,
      )
    except Exception as exc:
      return await self._send_localized(ctx, f"Gameplay audit failed: {type(exc).__name__}: {exc}")
    excavation = report["excavation"]
    collection = report["collection"]
    content = (
        "🧭 **ASTRIX Full Gameplay Balance Audit**\n"
        f"Pool: **{report['pool_entries']:,}** eligible entries. "
        f"Collection restoration workload: **{collection['total_required_fragments']:,} Fragments**.\n"
        f"Excavation base income: 24h **{excavation['standard_24h']['base_coins']:,} Coins**; "
        f"36h Radar **{excavation['radar_36h']['base_coins']:,} Coins** before player/team/event buffs.\n"
        "Museum capacity: **Lv.1 = 3** to **Lv.100 = 102** display slots; "
        "base synergy tiers are 1.00x / 1.25x / 1.50x.\n"
        f"Economy model covers **{len(report['economy']['coin_sources'])} Coin sources** and "
        f"**{len(report['economy']['coin_sinks'])} Coin sinks**.\n"
        "*Read-only model. Collection estimates exclude pity and stochastic bonuses; "
        "no live prices, rewards, balances or drop rates are changed.*"
    )
    file = discord.File(
        io.BytesIO(json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8")),
        filename="astrix_full_gameplay_balance_audit.json",
    )
    await ctx.send(content=content, file=file)

  @commands.command(name="admin_economy_audit", hidden=True)
  @commands.is_owner()
  async def admin_economy_audit_cmd(
      self, ctx: commands.Context, trials: int = 10
  ):
    """Generate an owner-only Supply Crate economy stress report."""
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    await asyncio.to_thread(self._sync_character_registry)
    trial_count = max(3, min(25, int(trials)))
    pool_snapshot = {
        name: dict(info)
        for name, info in (self.artifact_pool or {}).items()
        if isinstance(info, dict)
    }
    try:
      report = await asyncio.to_thread(
          build_live_supply_crate_balance_report,
          pool_snapshot,
          trials=trial_count,
          seed=2815,
      )
    except Exception as exc:
      return await self._send_localized(
          ctx, f"Economy audit failed: {type(exc).__name__}: {exc}"
      )

    lines = [
        f"**{key}** — {row['target']} | {row['fragments_required']} Fragments"
        f" | target odds {row['target_odds_percent']:.5f}%"
        f" | mean {row['mean_pulls']:,.0f} pulls"
        f" | P90 {row['p90_pulls']:,.0f}"
        for key, row in sorted(report.items())
    ]
    payload = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "trials_per_target": trial_count,
        "artifact_pool_entries": len(pool_snapshot),
        "method": (
            "Production PULL_CONFIG, pity helpers, catalog fragment costs, "
            "and post-registry artifact_pool. Worst-case target per rarity "
            "maximizes fragments_required / target_share."
        ),
        "limitations": [
            "Low trial counts are indicative, not publication-grade estimates.",
            "Single-pull-equivalent cost; 10x/50x bundle discounts excluded.",
            "Duplicate compensation, Geodes, AP exchanges, events and inventory excluded.",
        ],
        "results": report,
    }
    file = discord.File(
        io.BytesIO(json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")),
        filename="astrix_supply_crate_balance_audit.json",
    )
    content = (
        "📊 **ASTRIX Supply Crate Economy Audit**\n"
        f"Registry entries: **{len(pool_snapshot)}** • Trials/target: **{trial_count}**\n"
        + ("\n".join(lines) if lines else "No eligible pool targets were found.")
        + "\n\n*Stress-case estimates; not an average-player forecast.*"
    )
    if ctx.interaction:
      await ctx.interaction.followup.send(content=content, file=file)
    else:
      await ctx.send(content=content, file=file)

  @commands.command(name="admin_info", hidden=True)
  @commands.is_owner()
  async def admin_info_cmd(
      self, ctx: commands.Context, user: discord.Member = None
  ):
    target = user or ctx.author
    await asyncio.to_thread(self._sync_character_registry)
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(target.id), data)
    requester = data.get(str(ctx.author.id), {})
    language = normalize_language(
        requester.get("language") if isinstance(requester, dict) else "en"
    )
    shard_k = self._shard_key()
    stones = player.get("stones") or {}
    cons = player.get("consumables") or {}
    shard_name = ui_text(
        language, str(SHARD_CURRENCY.get("name", "Astral Shards"))
    )
    geode_items = " • ".join(
        f"{(st or {}).get('emoji', '🪨')} **{int(stones.get(k, 0) or 0):,}**"
        for k, st in GEODE_STONES.items()
    )
    lines = [
        ui_text(language, "💰 Coins: **{coins}** • {shard_emoji} {shard_name}: **{shards}**").format(
            coins=f"{int(player.get('coins', 0) or 0):,}",
            shard_emoji=SHARD_CURRENCY.get("emoji", "💠"),
            shard_name=shard_name,
            shards=f"{int(player.get(shard_k, 0) or 0):,}",
        ),
        ui_text(language, "🪨 Geodes: {items}").format(items=geode_items),
        ui_text(language, "🏛️ Museum level: **{museum_level}** • ⛏️ Excavation level: **{dig_level}**").format(
            museum_level=int(player.get("museum_lv", 1) or 1),
            dig_level=int(player.get("dig_lv", 1) or 1),
        ),
        ui_text(language, "📚 Completed: **{completed}** / {total} • Fragment entries: **{fragments}**").format(
            completed=len(player.get("completed") or []),
            total=len(self.artifact_pool),
            fragments=len(player.get("fragments") or {}),
        ),
        ui_text(language, "🛍️ Passes: **{passes}** • Consumables: **{consumables}**").format(
            passes=len(player.get("owned_items") or []),
            consumables=sum(int(value) for value in cons.values()),
        ),
        ui_text(language, "🏆 Achievements: **{achievements}** / {achievement_total} • Title: `{title}`").format(
            achievements=len(player.get("achievements") or []),
            achievement_total=len(ACHIEVEMENTS),
            title=str(player.get("equipped_title") or "None"),
        ),
        ui_text(language, "🔥 Daily streak: **{streak}** • Last daily: `{last_daily}`").format(
            streak=int(player.get("daily_streak", 0) or 0),
            last_daily=str(player.get("last_daily") or "-"),
        ),
        ui_text(language, "🗳️ Last vote: `{last_vote}`").format(
            last_vote=str(player.get("last_vote") or "-"),
        ),
        ui_text(language, "⏳ Expedition end: `{expedition_end}`").format(
            expedition_end=str(player.get("expedition_end") or "-"),
        ),
    ]
    embed = discord.Embed(
        title=ui_text(language, "🔎 Admin Info — {username}").format(
            username=discord.utils.escape_markdown(target.display_name)
        ),
        description="\n".join(lines),
        color=discord.Color.dark_gold(),
    )
    await self._send_localized(ctx, embed=embed, _language=language)

  @commands.command(name="admin_ach", hidden=True)
  @commands.is_owner()
  async def admin_ach_cmd(
      self, ctx: commands.Context, user: discord.Member, *, name: str = ""
  ):
    q = _norm_slug(name)
    if not q:
      return await self._send_localized(ctx, 
          "❌ Usage: `a admin_ach @user <achievement id/name/title|all>`"
          " (no Coin reward is paid).",
          delete_after=20,
      )
    if q == "all":
      chosen = list(ACHIEVEMENTS)
    else:
      chosen = [
          a
          for a in ACHIEVEMENTS
          if q in {_norm_slug(a["id"]), _norm_slug(a["name"]), _norm_slug(a["title"])}
      ]
    if not chosen:
      ids = ", ".join(f"`{a['id']}`" for a in ACHIEVEMENTS)
      return await self._send_localized(ctx, 
          f"❌ Unknown achievement `{name}`. IDs: {ids}", delete_after=20
      )
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(user.id), data)
    player["started"] = True
    have = player.setdefault("achievements", [])
    added = 0
    for a in chosen:
      if a["id"] not in have:
        have.append(a["id"])
        added += 1
    if not player.get("equipped_title") and chosen:
      player["equipped_title"] = chosen[0]["title"]
    await self._save_data(data)
    await self._send_localized(ctx, 
        f"🏆 Granted **{added}** achievement(s) to {user.mention}.",
        delete_after=15,
        allowed_mentions=discord.AllowedMentions.none(),
    )

  @commands.command(name="admin_resetcd", hidden=True)
  @commands.is_owner()
  async def admin_resetcd_cmd(
      self, ctx: commands.Context, user: discord.Member = None
  ):
    target = user or ctx.author
    data = await asyncio.to_thread(self._load_saves)
    language = normalize_language(self._get_player(str(ctx.author.id), data).get("language"))
    msg = await self.admin_reset_cooldowns(str(target.id), language=language)
    await self._send_localized(
        ctx,
        ui_text(language, "{message} (Target: {mention})").format(
            message=msg, mention=target.mention
        ),
        _language=language,
        delete_after=15,
        allowed_mentions=discord.AllowedMentions.none(),
    )

  @commands.command(name="admin_backup", hidden=True)
  @commands.is_owner()
  async def admin_backup_cmd(self, ctx: commands.Context):
    file = self.admin_make_backup_file()
    if file is None:
      return await self._send_localized(ctx, "❌ No local save file found.", delete_after=10)
    try:
      await ctx.author.send("📦 Museum save backup:", file=file)
    except discord.Forbidden:
      return await self._send_localized(ctx, 
          "❌ I can't DM you. Enable DMs from server members.", delete_after=10
      )
    except discord.HTTPException as e:
      return await self._send_localized(ctx, f"❌ Could not send backup: `{e}`", delete_after=10)
    await self._send_localized(ctx, "📬 Backup sent to your DMs.", delete_after=8)

  @commands.command(name="admin_skip", hidden=True)
  @commands.is_owner()
  async def admin_skip_cmd(
      self, ctx: commands.Context, user: discord.Member = None
  ):
    target = user or ctx.author
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(target.id), data)
    past_iso = (datetime.now() - timedelta(hours=36)).isoformat()
    player["expedition_end"] = past_iso
    player["dig_start"] = past_iso
    await self._save_data(data)
    await self._send_localized(ctx, 
        f"⏩ Fast-forwarded expedition of {target.mention} past the 24h cap!"
        " Run `a claim`.",
        delete_after=10,
        allowed_mentions=discord.AllowedMentions.none(),
    )

  @commands.command(name="admin_reset", hidden=True)
  @commands.is_owner()
  async def admin_reset_cmd(self, ctx: commands.Context, user: discord.Member):
    data = await asyncio.to_thread(self._load_saves)
    if str(user.id) in data:
      del data[str(user.id)]
      await self._save_data(data)
    await self._send_localized(ctx, 
        f"🗑️ Reset Museum data for {user.mention}.", delete_after=10
    )

  @commands.hybrid_command(
      name="shop",
      aliases=["store"],
      description="Browse Passes, Buffs & Items or buy/toggle/use them",
  )
  async def shop_cmd(
      self,
      ctx: commands.Context,
      action: str = "",
      *,
      item_id: str = "",
  ):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    act = action.strip().lower()
    raw_tail = item_id.strip()
    target_id = raw_tail.lower()

    if act and act not in ("buy", "toggle", "use") and act in SHOP_ITEMS:
      target_id = f"{act} {raw_tail}".strip().lower()
      act = "buy"

    if act == "buy":
      if not target_id:
        valid_ids = ", ".join(f"`{k}`" for k in SHOP_ITEMS)
        return await self._send_localized(ctx, 
            f"❌ Specify an item ID: `a shop buy <id> [qty]` ({valid_ids})."
        )
      parts = target_id.split()
      qty = 1
      if len(parts) >= 2 and parts[-1].isdigit():
        qty = int(parts[-1])
        item_key = " ".join(parts[:-1])
      elif len(parts) >= 2 and parts[0].isdigit():
        qty = int(parts[0])
        item_key = " ".join(parts[1:])
      else:
        item_key = target_id
      msg = await self.process_shop_buy(
          str(ctx.author.id), item_key, qty=qty, channel=ctx.channel
      )
      return await self._send_localized(ctx, msg)

    if act == "toggle":
      toggleables = [k for k, v in SHOP_ITEMS.items() if v.get("toggleable")]
      if target_id not in SHOP_ITEMS or not SHOP_ITEMS[target_id].get(
          "toggleable"
      ):
        opts = ", ".join(f"`{k}`" for k in toggleables)
        return await self._send_localized(ctx, 
            f"❌ That item cannot be toggled. Valid toggles: {opts}."
        )
      async with self._user_lock(ctx.author.id):
        # Reload under the lock so a concurrent claim/pull is not overwritten.
        data = await asyncio.to_thread(self._load_saves)
        player = self._get_player(str(ctx.author.id), data)
        if target_id not in player.get("owned_items", []):
          return await self._send_localized(ctx, 
              f"❌ You don't own **{SHOP_ITEMS[target_id]['name']}** yet! Buy"
              f" it with `a shop buy {target_id}`."
          )
        cur = player.get("item_toggles", {}).get(target_id, self._item_toggle_default(target_id))
        player.setdefault("item_toggles", {})[target_id] = not cur
        auto_action_logs = []
        if not cur:
          if target_id == "auto_curate":
            self._auto_curate_displays(player)
          elif target_id == "auto_upgrade":
            auto_action_logs.extend(self._run_auto_upgrade(player))
          elif target_id == "auto_equip_best":
            pass  # The pass runs only when the player invokes a team command.
        await self._save_data(data)
      state_txt = "ON" if not cur else "OFF"
      extra = "\n" + "\n".join(auto_action_logs) if auto_action_logs else ""
      return await self._send_localized(ctx, 
          f"🔁 Toggled **{SHOP_ITEMS[target_id]['name']}** ->"
          f" **`{state_txt}`**.{extra}"
      )

    if act == "use":
      if target_id == "fissure_beacon":
        # The cooldown / active event are shared by ALL players, so a global
        # lock (taken first) makes check -> reserve atomic across players; the
        # user lock protects this player's beacon count.
        err = None
        async with self._global_lock():
          async with self._user_lock(ctx.author.id):
            data = await asyncio.to_thread(self._load_saves)
            player = self._get_player(str(ctx.author.id), data)
            cnt = player.get("consumables", {}).get("fissure_beacon", 0)
            active_ev = self._get_active_event(data)
            cd_left = self._get_fissure_cooldown_left(data)
            if cnt <= 0:
              err = (
                  "❌ You have no **Fissure Beacon**! Buy one with `a shop buy"
                  " fissure_beacon`."
              )
            elif active_ev:
              err = (
                  f"⏳ A Global Event (**{active_ev['name']}**) is already active"
                  f" (`{active_ev['time_left']}` left)! Wait for it to end before"
                  " igniting a **Fissure Beacon**."
              )
            elif cd_left:
              err = (
                  f"⏳ **Fissure Beacon** is on cooldown! Try again in"
                  f" **{cd_left}**."
              )
            else:
              player["consumables"]["fissure_beacon"] = cnt - 1
              data["_fissure_cooldown_until"] = (
                  datetime.now() + timedelta(hours=6)
              ).isoformat()
              data["_fissure_cooldown_owner"] = str(ctx.author.id)
              data.pop("_fissure_cooldown_notified", None)
              await self._save_data(data)
        if err:
          return await self._send_localized(ctx, err)
        ev_msg = await self.set_global_event(
            multiplier=2.0,
            hours=2.0,
            name=f"{ctx.author.display_name}'s Geode Fissure",
            language=normalize_language(player.get("language")),
        )
        return await self._send_localized(ctx, 
            f"🏮 Ignited **Fissure Beacon**! ({cnt - 1} left)\n{ev_msg}"
        )
      return await self._send_localized(ctx, 
          "❌ No usable action for that item. Try `a shop use fissure_beacon`."
      )

    view = MuseumShopView(self, ctx.author.id, player)
    await self._send_localized(ctx, embed=view.build_embed(refresh=False), view=view)

  @commands.hybrid_command(
      name="phone",
      aliases=["mobile"],
      description="Configure compact phone-friendly interactive screens",
  )
  async def phone_cmd(self, ctx: commands.Context, mode: str = ""):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    selected = (mode or "").strip().lower()
    enable_modes = {"on", "enable", "phone", "mobile"}
    disable_modes = {"off", "disable", "visual"}
    if selected and selected not in enable_modes | disable_modes:
      return await self._send_localized(
          ctx,
          'Use `a phone on` to enable Phone Mode or `a phone off` to disable it.',
      )

    if selected in enable_modes | disable_modes:
      async with self._user_lock(ctx.author.id):
        data = await asyncio.to_thread(self._load_saves)
        player = self._get_player(str(ctx.author.id), data)
        set_phone_mode(player, selected in enable_modes)
        await self._save_data(data)
    else:
      # Opening the settings overview is read-only; only this curator's
      # preference snapshot is needed, not the complete player-save file.
      player = await asyncio.to_thread(
          self._load_player_snapshot, str(ctx.author.id)
      )

    language = normalize_language(player.get("language", "en"))
    if selected in disable_modes:
      hub = MuseumHubView(
          self, ctx.author.id, ctx.author.display_name, language=language
      )
      message = await self._send_localized(
          ctx, embed=hub.build_home_embed(player), view=hub, _language=language
      )
      hub.message = message
      return message

    overview = PhoneOverviewView(
        self, ctx.author.id, ctx.author.display_name, player,
        len(self.artifact_pool),
    )
    message = await self._send_localized(
        ctx, embed=overview.build_embed(), view=overview, _language=language
    )
    overview.message = message
    return message

  @commands.hybrid_command(
      name="menu",
      aliases=["hub"],
      description="Open the unified ASTRIX navigation hub",
  )
  async def menu_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    await asyncio.to_thread(self._sync_character_registry)
    player = await asyncio.to_thread(
        self._load_player_snapshot, str(ctx.author.id)
    )
    if is_phone_mode(player):
      overview = PhoneOverviewView(
          self, ctx.author.id, ctx.author.display_name, player,
          len(self.artifact_pool),
      )
      message = await self._send_localized(
          ctx, embed=overview.build_embed(), view=overview,
          _language=player.get("language", "en"),
      )
      overview.message = message
      return message
    view = MuseumHubView(
        self, ctx.author.id, ctx.author.display_name,
        language=player.get("language", "en"),
    )
    message = await self._send_localized(
        ctx, embed=view.build_home_embed(player), view=view,
        _language=player.get("language", "en"),
    )
    view.message = message

  @commands.hybrid_command(
      name="start",
      aliases=["begin"],
      description="Create your Museum profile & claim Starter Gift",
  )
  async def start_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    async with self._user_lock(ctx.author.id):
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(ctx.author.id), data)
      if player["started"]:
        return await self._send_localized(ctx, 
            "🏛️ Your Museum is already active! Try `a dig`, `a museum`, `a"
            " shop`, or `a index`."
        )
      player["started"] = True
      notes = self._evaluate_achievements(player)
      await self._save_data(data)
      await self._send_localized(ctx, 
          "🏛️ **Welcome to the Multiverse Museum!** Claimed **500 Coins** &"
          " **1x 🪨 Rough Geode Stone**.\n"
          + ("\n".join(notes) if notes else "")
      )

  @commands.hybrid_command(
      name="dig", aliases=["exc"], description="Start an AFK excavation expedition"
  )
  async def dig_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    async with self._user_lock(ctx.author.id):
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(ctx.author.id), data)
      player["started"] = True
      rest_left = self._get_dig_rest_left(player)
      if rest_left:
        return await self._send_localized(ctx, 
            f"😴 Your crew is recovering after the last claim. Try `a dig` again in **{rest_left}**."
        )
      if player.get("expedition_end") or player.get("dig_start"):
        return await self._send_localized(ctx, 
            "⛏️ Your expedition team is already digging! Use `a claim` to collect"
            " rewards."
        )
      now_iso = datetime.now().isoformat()
      player["expedition_end"] = now_iso
      player["dig_start"] = now_iso
      await self._save_data(data)
      cap_hrs = 36 if self._has_active_item(player, "afk_radar") else 24
      await self._send_localized(ctx, 
          "⛏️ **Expedition Dispatched!** Your crew is excavating the Multiverse"
          f" (AFK cap: **{cap_hrs}h**). Run `a claim` anytime!"
      )

  @commands.hybrid_command(
      name="claim",
      aliases=["collect"],
      description="Collect Coins, fragments & Geode stones from your expedition",
  )
  async def claim_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    async with self._user_lock(ctx.author.id):
      return await self._claim_cmd_locked(ctx)

  async def _claim_cmd_locked(self, ctx: commands.Context):
    await asyncio.to_thread(self._sync_character_registry)
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    start_str = player.get("expedition_end") or player.get("dig_start")
    if not start_str:
      return await self._send_localized(ctx, "❌ No active expedition! Run `a dig` first.")

    has_radar = self._has_active_item(player, "afk_radar")
    has_charm = self._has_active_item(player, "luck_charm")
    has_ledger = self._has_active_item(player, "vault_ledger")
    team_buffs = self._get_team_buffs(player)
    shard_k = self._shard_key()
    shard_emoji = SHARD_CURRENCY.get("emoji", "💠")
    shard_name = SHARD_CURRENCY.get("name", "Astral Shards")

    max_hrs = 36.0 if has_radar else 24.0
    elapsed_hrs = expedition_elapsed_hours(
        start_str, max_hours=max_hrs, minimum_seconds=180
    )
    if elapsed_hrs is None:
      return await self._send_localized(ctx, 
          "⏳ Your expedition needs at least **3 minutes** before it can be "
          "claimed. Your expedition is still active."
      )
    player["expedition_end"] = None
    player["dig_start"] = None
    player["_dig_rest_until"] = (datetime.now() + timedelta(hours=DIG_REST_HOURS)).isoformat()
    player["expeditions_claimed"] = player.get("expeditions_claimed", 0) + 1
    self._add_quest_progress(player, "claim_expedition", 1)
    self._add_quest_progress(player, "dig_or_geode", 1)

    ev = self._get_active_event(data)
    b_type, b_val = self._get_title_buff(player)
    luck_mult = (
        1.0
        + (b_val if b_type == "luck" else 0.0)
        + (0.15 if has_charm else 0.0)
        + float(team_buffs.get("luck_mult", 0.0))
    ) * (ev["multiplier"] if ev else 1.0)
    income_mult = (
        (1.0 + (b_val if b_type == "income" else 0.0))
        + (0.20 if has_radar else 0.0)
        + (0.15 if has_ledger else 0.0)
        + float(team_buffs.get("coin_mult", 0.0))
    ) * (ev["multiplier"] if ev else 1.0)
    extra_frags = (
        int(b_val) if b_type == "extra_drop" else 0
    ) + int(team_buffs.get("extra_drop", 0))
    dup_coins = 85 if has_ledger else 35

    coins_earned = int((70 + elapsed_hrs * 42 * player["dig_lv"]) * income_mult)
    player["coins"] += coins_earned

    shard_earned = 0
    dig_chance = float(SHARD_CURRENCY.get("dig_drop_chance", 0.14))
    if ev:
      dig_chance = min(0.50, dig_chance * 1.35)
    # Astral Shards use their own excavation chance. Geode Chance is
    # applied separately to the Geode Stone roll below.
    if random.random() < dig_chance:
      s_min = int(SHARD_CURRENCY.get("dig_min", 1))
      s_max = max(s_min, int(SHARD_CURRENCY.get("dig_max", 2)))
      shard_earned = random.randint(s_min, s_max)
      player[shard_k] = int(player.get(shard_k, 0)) + shard_earned

    drops = max(1, min(5, int(elapsed_hrs // 3) + 1)) + extra_frags
    # Bond and Armament Fragment bonuses have separate caps (10% + 8%).
    # Preserve both budgets in the combined Expedition roll.
    resonance_fragment_chance = min(
        0.18,
        max(0.0, float(team_buffs.get("bonus_fragment_chance", 0.0))),
    )
    resonance_bonus_fragment = int(random.random() < resonance_fragment_chance)
    drops += resonance_bonus_fragment
    found_lines = []
    unlocked_any = False
    completed_set = set(player["completed"])
    fragments = player["fragments"]
    for _ in range(drops):
      item_name = self._roll_item(luck_mult, currency="coins")
      if item_name in completed_set:
        player["coins"] += dup_coins
        found_lines.append(f"• Duplicate **{item_name}** (+{dup_coins} Coins)")
      else:
        cur = fragments.get(item_name, 0) + 1
        item_info = self.artifact_pool.get(item_name, {})
        required = required_fragments_for_entry(item_name, item_info)
        if cur >= required:
          fragments.pop(item_name, None)
          completed_set.add(item_name)
          player["completed"].append(item_name)
          unlocked_any = True
          found_lines.append(f"• ✨ **RESTORED:** **{item_name}** ({required}/{required})!")
        else:
          fragments[item_name] = cur
          found_lines.append(f"• 🧩 **{item_name}** Fragment (`{cur}/{required}`)")

    auto_equip_logs = []
    if unlocked_any:
      self._auto_curate_displays(player)

    stone_msg = ""
    geode_drop_chance = min(
        0.58,  # 40% base + the maximum 18% combined Bond/Armament bonus.
        max(0.0, 0.40 + float(team_buffs.get("geode_chance", 0.0))),
    )
    if ev or random.random() < geode_drop_chance:
      geode_keys, geode_weights = geode_drop_weights(bool(ev))
      s_key = random.choices(geode_keys, weights=geode_weights, k=1)[0]
      player["stones"][s_key] = player["stones"].get(s_key, 0) + 1
      stone_msg = (
          f"\n🎁 **Geode Drop:** +1x {GEODE_STONES[s_key]['emoji']}"
          f" **{GEODE_STONES[s_key]['name']}**"
      )

    shard_msg = (
        f"\n{shard_emoji} **{shard_name}:** **+{shard_earned}**"
        if shard_earned > 0
        else ""
    )

    notes = self._evaluate_achievements(player)
    auto_logs = self._run_auto_upgrade(player)
    await self._save_data(data)

    embed = discord.Embed(
        title="⛏️ Expedition Rewards Claimed",
        description=(
            f"Duration: **{elapsed_hrs:.1f}h** • Earned: **+{coins_earned:,}"
            f" Coins**{shard_msg}{stone_msg}"
        ),
        color=discord.Color.green(),
    )
    safe_add_fields(embed, "📦 Excavated Discoveries", found_lines)
    active_bonds = team_buffs.get("cross_game_bonds") or []
    if active_bonds:
      bond_lines = []
      for bond in active_bonds:
        effects = bond.get("archaeology_buff") or {}
        effect_labels = []
        if effects.get("luck_mult"):
          effect_labels.append(f"+{effects['luck_mult']:.1%} Luck")
        if effects.get("coin_mult"):
          effect_labels.append(f"+{effects['coin_mult']:.1%} Coins")
        if effects.get("geode_chance"):
          effect_labels.append(f"+{effects['geode_chance']:.1%} Geode chance")
        if effects.get("bonus_fragment_chance"):
          effect_labels.append(
              f"+{effects['bonus_fragment_chance']:.1%} bonus Fragment chance"
          )
        if effects.get("synergy_flat"):
          effect_labels.append(f"+{effects['synergy_flat']:.2f} Museum Synergy")
        bond_lines.append(
            f"✦ **{bond['name']}** · {' / '.join(effect_labels) or 'Museum discovery'}"
        )
      safe_add_fields(embed, "🌌 Active Archaeology Bonds", bond_lines)
    active_armaments = [
        slot for slot in (team_buffs.get("slots") or [])
        if slot.get("armament")
        and (slot.get("loadout") or {}).get("equipped")
    ]
    if active_armaments:
      armament_lines = []
      for slot in active_armaments:
        loadout = slot.get("loadout") or {}
        effects = loadout.get("archaeology_buff") or {}
        labels = []
        if effects.get("luck_mult"):
          labels.append(f"+{effects['luck_mult']:.1%} Luck")
        if effects.get("coin_mult"):
          labels.append(f"+{effects['coin_mult']:.1%} Coins")
        if effects.get("geode_chance"):
          labels.append(f"+{effects['geode_chance']:.1%} Geode chance")
        if effects.get("bonus_fragment_chance"):
          labels.append(f"+{effects['bonus_fragment_chance']:.1%} Fragment chance")
        if effects.get("synergy_flat"):
          labels.append(f"+{effects['synergy_flat']:.3f} Museum Synergy")
        if effects.get("extra_drop"):
          labels.append(f"+{effects['extra_drop']} extra find")
        armament_lines.append(
            f"⚒️ **{slot.get('slug', 'Character')}** → {slot['armament']} · "
            f"{' / '.join(labels) or 'Compatible resonance'}"
        )
      safe_add_fields(embed, "⚒️ Equipped Armament Resonance", armament_lines)
    if resonance_bonus_fragment:
      safe_add_fields(
          embed, "✨ Resonance Discovery",
          ["Your active team Resonance uncovered an additional Fragment."],
      )
    automation_logs = auto_equip_logs + auto_logs
    if automation_logs:
      safe_add_fields(embed, "⚙️ Auto-Pass Actions", automation_logs)
    if notes:
      safe_add_fields(embed, "🏆 Unlocked", notes)
    await self._send_localized(ctx, embed=embed)

  @commands.hybrid_command(
      name="language",
      aliases=["lang"],
      description="Choose your preferred ASTRIX language",
  )
  async def language_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    """Open the interactive per-user language selector."""
    from museum.views import LanguageSettingsView
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    language = normalize_language(player.get("language", "en"))
    view = LanguageSettingsView(self, ctx.author.id, language)
    embed = view.build_embed()
    await self._send_localized(
        ctx, embed=embed, view=view, ephemeral=bool(ctx.interaction), _language=language
    )

  @commands.hybrid_command(
      name="museum",
      aliases=["m"],
      description="View and manage your ASTRIX Curio exhibits, level and display synergy",
  )
  async def museum_cmd(self, ctx: commands.Context, action: str = ""):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    async with self._user_lock(ctx.author.id):
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(ctx.author.id), data)
      act = action.strip().lower()

      async def send_upgrade_confirmation(embed, view):
        if ctx.interaction:
          return await self._send_localized(
              ctx, embed=embed, view=view, ephemeral=True
          )
        try:
          message = await ctx.author.send(embed=embed, view=view)
          view.message = message
          return await self._send_localized(
              ctx, "I've sent your private upgrade confirmation in DMs."
          )
        except discord.Forbidden:
          return await self._send_localized(
              ctx, "I couldn't DM you. Enable server-member DMs and try again; no Coins were spent."
          )

      if act == "upgrade":
        level = int(player.get("museum_lv", 1) or 1)
        cost = level * 1000
        balance = int(player.get("coins", 0) or 0)
        if level >= 100:
          return await self._send_localized(ctx, "Your Museum has already reached the maximum level.")
        if balance < cost:
          return await self._send_localized(
              ctx, f"Insufficient Coins. Upgrade requires **{cost:,}**; "
              f"your balance is **{balance:,}**."
          )
        embed = build_upgrade_confirmation_embed(
            player.get("language", "en"), "museum", level, balance
        )
        confirm_view = MuseumUpgradeConfirmView(
            self, ctx.author.id, player.get("language", "en"),
            expected_level=level,
            phone_mode=is_phone_mode(player),
        )
        return await send_upgrade_confirmation(embed, confirm_view)

      if act == "max":
          level = int(player.get("museum_lv", 1) or 1)
          balance = int(player.get("coins", 0) or 0)
          target_level = level
          remaining = balance
          while target_level < 100:
            next_cost = target_level * 1000
            if remaining < next_cost:
              break
            remaining -= next_cost
            target_level += 1
          if target_level == level:
            need = level * 1000
            return await self._send_localized(
                ctx, f"Not enough Coins to upgrade. Need **{need:,}**; "
                f"balance: **{balance:,}**."
            )
          embed = build_upgrade_confirmation_embed(
              player.get("language", "en"), "museum", level, balance,
              target_level=target_level,
          )
          confirm_view = MuseumUpgradeConfirmView(
              self, ctx.author.id, player.get("language", "en"),
              target_level=target_level, expected_level=level,
              phone_mode=is_phone_mode(player),
          )
          return await send_upgrade_confirmation(embed, confirm_view)

      if act in ("auto", "optimize"):
        max_slots = player["museum_lv"] + 2
        pool = self.artifact_pool
        best = sorted(
            self._museum_eligible_names(player.get("completed", [])),
            key=lambda n: (
                TIER_ORDER.index(pool.get(n, {}).get("rarity", "Common"))
                if pool.get(n, {}).get("rarity", "Common") in TIER_ORDER
                else 0
            ),
            reverse=True,
        )
        player["displayed"] = best[:max_slots]
        await self._save_data(data)
        return await self._send_localized(ctx,
            f"✨ Auto-equipped your top **{len(player['displayed'])}** Curios"
            " onto Museum pedestals!"
        )

      max_slots = player["museum_lv"] + 2
      valid_displayed = self._museum_eligible_names(player.get("displayed", []))
      if valid_displayed != player.get("displayed", []):
        player["displayed"] = valid_displayed
        await self._save_data(data)
      eligible_completed = self._museum_eligible_names(player.get("completed", []))
      if not player["displayed"] and eligible_completed:
        player["displayed"] = eligible_completed[:max_slots]
        await self._save_data(data)

      museum_logic = MuseumView(
          self, ctx.author.id, player, display_name=ctx.author.display_name
      )
      initial_payload = await asyncio.to_thread(museum_logic.build_payload, player)
      view = SectionedMuseumView(
          self, ctx.author.id, player, display_name=ctx.author.display_name,
          initial_payload=initial_payload,
      )
      view.message = await self._send_localized(
          ctx, files=view.banner_files, view=view,
          _language=player.get("language", "en")
      )

  @commands.hybrid_command(
      name="index",
      aliases=["dex"],
      description=(
          "Browse Characters, Armaments, ASTRIX Curios & Geodes"
      ),
  )
  async def index_cmd(self, ctx: commands.Context, *, query: str = ""):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await defer_interaction(ctx.interaction, thinking=True)
    await asyncio.to_thread(self._sync_character_registry)
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    view = MuseumIndexView(
        self, ctx.author.id,
        language=player.get("language", "en"),
        phone_mode=is_phone_mode(player),
    )
    if query:
      view.apply_search(query)
    section_view = SectionedIndexView(view)
    await section_view._render_async()
    # Send the generated Index artwork as a regular image attachment. Discord
    # clients have been failing to render the same local attachment when it is
    # nested inside a Components V2 MediaGallery.
    section_view.image_message = await self._send_localized(
        ctx, files=section_view.banner_files
    )
    message = await self._send_localized(ctx, view=section_view)
    section_view.message = message

  @commands.hybrid_command(
      name="progress",
      aliases=["pro", "prog", "pr"],
      description="Track your collection restoration progress",
  )
  async def progress_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    await asyncio.to_thread(self._sync_character_registry)
    self._refresh_tier_cache()
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    eligible_names = set(self._all_pool_keys)
    total = max(1, len(eligible_names))
    done = sum(1 for name in (player.get("completed") or []) if name in eligible_names)
    active_fragments = {
        name: count for name, count in (player.get("fragments") or {}).items()
        if name in eligible_names and max(0, int(count or 0)) > 0
    }
    pct = done / total * 100
    frag_lines = [
        f"🧩 **{k}** — `{v}/{required_fragments_for_entry(k, self.artifact_pool.get(k, {}))}` fragments"
        for k, v in sorted(
            active_fragments.items(), key=lambda x: x[1], reverse=True
        )[:15]
    ]
    if is_phone_mode(player):
      from museum.views import RestorationProgressView

      fragments = {
          str(name): max(0, int(count or 0))
          for name, count in active_fragments.items()
          if str(name) not in set(player.get("completed") or [])
      }
      partial_entries = []
      for name in fragments:
        info = self.artifact_pool.get(name)
        if not isinstance(info, dict):
          normalized = _norm_slug(name)
          info = next(
              (value for key, value in self.artifact_pool.items()
               if _norm_slug(key) == normalized and isinstance(value, dict)),
              {},
          )
        partial_entries.append({
            **dict(info or {}),
            "name": name,
            "is_unlocked": False,
        })

      progress_view = RestorationProgressView(
          self,
          ctx.author.id,
          ctx.author,
          partial_entries,
          fragments,
          total_entries=total,
          restored_count=done,
          language=player.get("language", "en"),
          phone_mode=is_phone_mode(player),
      )
      embeds, files = await asyncio.to_thread(progress_view.build_payload)
      message = await self._send_localized(
          ctx, embeds=embeds, files=files, view=progress_view
      )
      progress_view.message = message
      return message


    embed = discord.Embed(
        title="📊 Multiverse Restoration Progress",
        description=(
            f"Restored: **{done}/{total}** (**{pct:.1f}%**) • In-Progress"
            f" Fragments: **{len(active_fragments)}**"
        ),
        color=discord.Color.blue(),
    )
    safe_add_fields(embed, "🔨 Partial Fragments", frag_lines)
    await self._send_localized(ctx, embed=embed)

  @commands.hybrid_command(
      name="inv",
      aliases=["inventory"],
      description="Browse your owned Armaments, Curios, Geodes, fragments & items",
  )
  async def inv_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    await asyncio.to_thread(self._sync_character_registry)
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    view = InventoryView(
        self,
        ctx.author.id,
        player,
        display_name=ctx.author.display_name,
    )
    message = await self._send_localized(ctx, embed=view.build_embed(), view=view)
    view.message = message

  @commands.Cog.listener()
  async def on_ready(self):
    """Publish the 2027 New Year announcement and redeem gift once."""
    if self._redeem_announcement_checked:
      return
    self._redeem_announcement_checked = True
    channel_id = ANNOUNCEMENT_CHANNEL_ID
    role_id = ANNOUNCEMENT_ROLE_ID
    if not self._redeem_view_registered:
      self.bot.add_view(RedeemCodeCopyView())
      self._redeem_view_registered = True
    try:
      channel = self.bot.get_channel(channel_id) or await self.bot.fetch_channel(channel_id)
      if not hasattr(channel, "send"):
        raise RuntimeError("Configured redeem announcement channel is not sendable")
      async with self._global_lock():
        data = await asyncio.to_thread(self._load_saves)
        state = data.get("_redeem_announcement")
        if isinstance(state, dict) and state.get("campaign_id") == REDEEM_CAMPAIGN_ID and state.get("message_id"):
          return
        now = datetime.now().astimezone()
        expires_at = datetime.fromisoformat(REDEEM_EXPIRES_AT)
        if now >= expires_at:
          print(f"[ASTRIX Redeem] Campaign {REDEEM_CAMPAIGN_ID} already expired; announcement skipped.", flush=True)
          return
        expiry_unix = int(expires_at.timestamp())
        embed = discord.Embed(
            title=ui_text("en", "🎉 HAPPY NEW YEAR 2027 · ASTRIX 🎉"),
            description=ui_text(
                "en",
                "Happy New Year, everyone! Thank you for being part of the ASTRIX community. "
                "May 2027 bring you good health, good luck, peace, happiness, and wonderful "
                "moments with your family and friends. May you achieve many of the things "
                "you hope for this year!",
            ),
            color=discord.Color.from_rgb(111, 92, 220),
        )
        embed.add_field(
            name="🎁 NEW YEAR IN-GAME GIFT",
            value=(
                f"**`{REDEEM_CAMPAIGN_CODE}`**\n"
                "✧ 200,000 Coins\n"
                "✧ 3 Random Characters · Any Tier\n"
                "✧ 250 Astral Shards"
            ),
            inline=False,
        )
        embed.add_field(
            name="💬 A NOTE FROM THE OWNER",
            value=(
                "I'll be mostly inactive for a little while due to upcoming commitments. "
                "When I return, I'll introduce a new game to the server. Thank you for your "
                "patience, and I hope you'll look forward to it!"
            ),
            inline=False,
        )
        embed.add_field(
            name="🌟 HELP ASTRIX GROW",
            value=(
                "During my absence, please help ASTRIX grow by inviting your friends to join. "
                "Let's welcome new members, enjoy the games, make new friends, and build an "
                "even more active and friendly community together!"
            ),
            inline=False,
        )
        embed.add_field(
            name="✦ HOW TO REDEEM",
            value=(
                f"Press **Copy {REDEEM_CAMPAIGN_CODE}** below, then use "
                f"`/redeem {REDEEM_CAMPAIGN_CODE}` or `a redeem {REDEEM_CAMPAIGN_CODE}`."
            ),
            inline=False,
        )
        embed.add_field(name="⌛ Expires", value=f"<t:{expiry_unix}:F>\n<t:{expiry_unix}:R>", inline=True)
        embed.set_footer(text="ASTRIX ARCHIVE  •  One redemption per account")
        message = await channel.send(
            content=f"<@&{role_id}>  **Happy New Year, ASTRIX! Your 2027 in-game gift is ready.**",
            embed=embed,
            view=RedeemCodeCopyView(),
            allowed_mentions=discord.AllowedMentions(roles=True, users=False, everyone=False),
        )
        history = data.setdefault("_redeem_announcement_history", [])
        if isinstance(state, dict) and state.get("message_id"):
          history.append(dict(state))
        data["_redeem_announcement"] = {
            "campaign_id": REDEEM_CAMPAIGN_ID,
            "message_id": int(message.id),
            "channel_id": channel_id,
            "published_at": now.isoformat(),
            "expires_at": expires_at.isoformat(),
        }
        self.storage.save_sync(data)
        print(f"[ASTRIX Redeem] Published New Year announcement message_id={message.id}; expires_at={expires_at.isoformat()}", flush=True)
    except Exception as exc:
      self._redeem_announcement_checked = False
      print(f"[ASTRIX Redeem] Announcement failed: {type(exc).__name__}: {exc}", flush=True)

  @commands.hybrid_command(
      name="redeem",
      description="Redeem an ASTRIX gift code for rewards",
  )
  @commands.cooldown(1, 4.0, commands.BucketType.user)
  async def redeem_cmd(self, ctx: commands.Context, code: str):
    """Redeem a one-time gift code for your account."""
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer(ephemeral=True)
    await asyncio.to_thread(self._sync_character_registry)
    uid = str(ctx.author.id)
    normalized = normalize_redeem_code(code)
    if normalized not in ACTIVE_REDEEM_CODES:
      return await self._send_localized(ctx, "❌ Invalid or expired redeem code.")
    reward = REDEEM_CODES.get(normalized)
    if reward is None:
      return await self._send_localized(ctx, "❌ Invalid or expired redeem code.")
    announcement = (await asyncio.to_thread(self._load_saves)).get("_redeem_announcement")
    expires_at_raw = announcement.get("expires_at") if isinstance(announcement, dict) else None
    try:
      expires_at = datetime.fromisoformat(str(expires_at_raw))
    except (TypeError, ValueError):
      expires_at = None
    if expires_at is None or datetime.now(expires_at.tzinfo) >= expires_at:
      return await self._send_localized(ctx, "⌛ This redeem code has expired or is not active yet.")

    # Serialize the shared ledger across different users and prevent double claims.
    async with self._global_lock():
      async with self._user_lock(uid):
        data = await asyncio.to_thread(self._load_saves)
        redeemed = data.setdefault("_redeemed_codes", {})
        users = redeemed.setdefault(normalized, [])
        if uid in {str(value) for value in users}:
          return await self._send_localized(ctx, "⚠️ You have already redeemed this code.")

        player = self._get_player(uid, data)
        player["coins"] = int(player.get("coins", 0)) + int(reward["coins"])
        reward_lines = [f"🪙 **+{int(reward['coins']):,} Coins**"]

        shard_min = int(reward.get("shards_min", reward.get("shards", 0)))
        shard_max = int(reward.get("shards_max", shard_min))
        if shard_max < shard_min:
          shard_min, shard_max = shard_max, shard_min
        if shard_max > 0:
          shard_key = self._shard_key()
          amount = random.randint(max(0, shard_min), max(0, shard_max))
          player[shard_key] = int(player.get(shard_key, 0)) + amount
          reward_lines.append(f"{SHARD_CURRENCY.get('emoji', '💠')} **+{amount:,} {SHARD_CURRENCY.get('name', 'Astral Shards')}**")

        character_count = int(reward.get("random_character_count", 1 if reward.get("random_character") else 0))
        selected_characters = set()
        for _ in range(max(0, min(10, character_count))):
          candidates = [
              (name, info) for name, info in self.artifact_pool.items()
              if isinstance(info, dict)
              and str(info.get("section") or "").strip().casefold() in {"character", "characters"}
              and name not in selected_characters
              and not self._is_completed_item(player, name)
          ]
          if not candidates:
            candidates = [
                (name, info) for name, info in self.artifact_pool.items()
                if isinstance(info, dict)
                and str(info.get("section") or "").strip().casefold() in {"character", "characters"}
                and name not in selected_characters
            ]
          if not candidates:
            return await self._send_localized(ctx, "❌ Character catalog is unavailable. Please try again later.")
          character, info = random.choice(candidates)
          selected_characters.add(character)
          if self._is_completed_item(player, character):
            reward_lines.append(f"🎭 **{character}** (duplicate character)")
          else:
            player.setdefault("completed", []).append(character)
            player.setdefault("fragments", {}).pop(character, None)
            self._auto_curate_displays(player)
            reward_lines.append(f"🎭 **{character}** · {str(info.get('rarity') or 'Unknown')}")

        if reward.get("random_geode"):
          geode_key = random.choice(tuple(GEODE_STONES))
          stones = player.setdefault("stones", {})
          stones[geode_key] = int(stones.get(geode_key, 0)) + 1
          geode = GEODE_STONES[geode_key]
          reward_lines.append(f"{geode.get('emoji', '🪨')} **{geode.get('name', geode_key)}** ×1")

        users.append(uid)
        self.storage.save_sync(data)
        embed = discord.Embed(
            title="🎁 ASTRIX Redeem Successful",
            description="Your gift code has been redeemed. Rewards have been added to your account.",
            color=discord.Color.blurple(),
        )
        embed.add_field(name="Rewards", value="\n".join(reward_lines), inline=False)
        embed.set_footer(text=f"Code: {normalized}")
        await self._send_localized(ctx, embed=embed)
  @commands.hybrid_command(
      name="pull",
      aliases=["summon"],
      description=(
          "Open Supply Crates x1, x10, or x50 with Coins or Astral Shards"
      ),
  )
  @commands.cooldown(1, 3.0, commands.BucketType.user)
  async def pull_cmd(
      self,
      ctx: commands.Context,
      count: str = "",
      currency: str = "coins",
  ):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    await asyncio.to_thread(self._sync_character_registry)
    uid = str(ctx.author.id)
    roll_cnt, cur_type = parse_pull_arguments(count, currency)

    # data=None: load fresh state under the player's lock (not a stale copy).
    res = await self.run_supply_pull(
        uid, count=roll_cnt, data=None, currency=cur_type
    )
    if res.get("error"):
      player = res.get("player") or {}
      if is_phone_mode(player):
        return await self._send_localized(ctx, str(res["error"]))
      view = PullBannerView(
          self,
          ctx.author.id,
          results=[],
          currency=cur_type,
          description=res["error"],
          phone_mode=is_phone_mode(player),
          language=player.get("language", "en"),
      )
      emb, fls = await asyncio.to_thread(view.build_payload)
      return await self._send_localized(ctx, res["error"], embed=emb, files=fls, view=view)

    player = res.get("player") or {}
    view = PullBannerView(
        self,
        ctx.author.id,
        results=res.get("entries") or res.get("results") or [],
        currency=cur_type,
        description=res.get("summary") or "",
        phone_mode=is_phone_mode(player),
        language=player.get("language", "en"),
    )
    emb, fls = await asyncio.to_thread(view.build_payload)
    await self._send_localized(ctx, embed=emb, files=fls, view=view)

  @commands.hybrid_command(
      name="geode",
      aliases=["stones"],
      description="View, buy and manage all three Geode Stone types",
  )
  async def geode_cmd(self, ctx: commands.Context, buy_tier: str = ""):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    if buy_tier:
      async with self._user_lock(ctx.author.id):
        data = await asyncio.to_thread(self._load_saves)
        player = self._get_player(str(ctx.author.id), data)
        ev = self._get_active_event(data)
        key = buy_tier.strip().lower()
        if key not in GEODE_STONES:
          return await self._send_localized(ctx, "❌ Valid stones: rough, astral, primordial.")
        st = GEODE_STONES[key]
        if st["event_only"] and not ev:
          return await self._send_localized(ctx, "🔒 Primordial Relic Core is only available during an active Geode Event.")
        if player["coins"] < st["cost"]:
          return await self._send_localized(ctx, f"❌ Need **{st['cost']:,} Coins** (Balance: **{player['coins']:,}**).")
        player["coins"] -= st["cost"]
        player["stones"][key] = player["stones"].get(key, 0) + 1
        await self._save_data(data)
      return await self._send_localized(
          ctx, f"🛍️ Purchased **1x {st['emoji']} {st['name']}**!",
          _language=player.get("language", "en"),
      )

    async with self._user_lock(ctx.author.id):
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(ctx.author.id), data)
    view = GeodeSectionView(self, ctx.author.id, player, data=data)
    message = await self._send_localized(
        ctx, view=view, _language=player.get("language", "en")
    )
    view.message = message
    return message

  @commands.hybrid_command(
      name="crack",
      aliases=["open"],
      description="Crack Geode Stones for collection entries and fragments",
  )
  @commands.cooldown(1, 3.0, commands.BucketType.user)
  async def crack_cmd(
      self, ctx: commands.Context, stone_type: str = "", count: int = 1
  ):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    if not stone_type.strip():
      async with self._user_lock(ctx.author.id):
        data = await asyncio.to_thread(self._load_saves)
        player = self._get_player(str(ctx.author.id), data)
      view = GeodeSectionView(self, ctx.author.id, player, data=data)
      message = await self._send_localized(ctx, view=view)
      view.message = message
      return message
    if count not in (1, 5):
      return await self._send_localized(
          ctx, "❌ Choose either 1 or 5 Geode Stones to crack."
      )
    async with self._user_lock(ctx.author.id):
      return await self._crack_cmd_locked(ctx, stone_type, count)

  async def _crack_cmd_locked(
      self, ctx: commands.Context, stone_type: str = "", count: int = 1
  ):
    await asyncio.to_thread(self._sync_character_registry)
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    language = normalize_language(player.get("language"))
    shard_name = ui_text(language, str(SHARD_CURRENCY.get("name", "Astral Shards")))
    ev = self._get_active_event(data)
    shard_k = self._shard_key()
    shard_emoji = SHARD_CURRENCY.get("emoji", "💠")

    key = stone_type.strip().lower()
    if not key:
      for cand in ("primordial", "astral", "rough"):
        if player["stones"].get(cand, 0) > 0:
          key = cand
          break

    if key not in GEODE_STONES or player["stones"].get(key, 0) <= 0:
      return await self._send_localized(ctx, 
          "❌ You don't have that Geode Stone! Use `a geode` to buy or `a dig`"
          " to find them."
      )

    count = min(5 if count >= 5 else 1, player["stones"][key])
    st = GEODE_STONES[key]
    player["stones"][key] -= count
    player["stones_cracked"] = player.get("stones_cracked", 0) + count
    self._add_quest_progress(player, "dig_or_geode", count)

    has_charm = self._has_active_item(player, "luck_charm")
    b_type, b_val = self._get_title_buff(player)
    luck_mult = (
        1.0
        + (b_val if b_type == "luck" else 0.0)
        + (0.15 if has_charm else 0.0)
    ) * (ev["multiplier"] if ev else 1.0)

    lines = []
    result_cards = []
    unlocked_any = False
    completed_set = set(player["completed"])
    fragments = player["fragments"]
    pool = self.artifact_pool
    shards_gained = 0
    g_chance = float(SHARD_CURRENCY.get("geode_drop_chance", 0.25))

    for _ in range(count):
      if random.random() < g_chance:
        g_min = int(SHARD_CURRENCY.get("geode_min", 1))
        g_max = max(g_min, int(SHARD_CURRENCY.get("geode_max", 3)))
        shards_gained += random.randint(g_min, g_max)

      item_name = self._roll_item(
          luck_mult, min_tier=st["min_tier"], currency="coins"
      )
      info = pool[item_name]
      full_chance = geode_full_unlock_chance(
          st, info, has_luck_charm=has_charm
      )
      # Resolve the original category artwork instead of stale legacy thumbnails
      # stored in local_image (those can be cropped Build assets).
      image_path = find_local_artwork(
          item_name,
          {
              **info,
              "name": item_name,
              "game": info.get("game", "HSR"),
              "section": info.get("section", "Characters"),
          },
      )
      r = info.get("rarity", "Common")
      emoji = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]

      if random.random() < full_chance:
        if item_name not in completed_set:
          fragments.pop(item_name, None)
          completed_set.add(item_name)
          player["completed"].append(item_name)
          unlocked_any = True
          lines.append(ui_text(
              language,
              "{emoji} ✨ **JACKPOT FULL RESTORATION:** **{name}** `[{game}]`!",
          ).format(emoji=emoji, name=item_name, game=info.get("game", "HSR")))
        else:
          ref = int(st["cost"] * 0.45)
          player["coins"] += ref
          lines.append(ui_text(
              language,
              "{emoji} Duplicate **{name}** → Refunded **+{refund} Coins**!",
          ).format(emoji=emoji, name=item_name, refund=f"{ref:,}"))
      else:
        frags = st["bonus_fragments"]
        cur = fragments.get(item_name, 0) + frags
        required = required_fragments_for_entry(item_name, info)
        if cur >= required:
          fragments.pop(item_name, None)
          completed_set.add(item_name)
          player["completed"].append(item_name)
          unlocked_any = True
          lines.append(ui_text(
              language, "{emoji} ✨ **COMPLETED ({required}/{required}):** **{name}**!"
          ).format(emoji=emoji, required=required, name=item_name))
        else:
          fragments[item_name] = cur
          lines.append(ui_text(
              language, "{emoji} **+{fragments}x [{name}]** (`{current}/{required}`)"
          ).format(emoji=emoji, fragments=frags, name=item_name, current=cur, required=required))

      result_cards.append({
          "name": item_name,
          "game": info.get("game", "HSR"),
          "rarity": r,
          "result": lines[-1],
          "image": image_path,
      })

    if shards_gained > 0:
      player[shard_k] = int(player.get(shard_k, 0)) + shards_gained
      lines.append(ui_text(
          language, "{shard_emoji} Found **+{amount} {shard_name}** inside the geode!"
      ).format(shard_emoji=shard_emoji, amount=shards_gained, shard_name=shard_name))

    auto_equip_logs = []
    if unlocked_any:
      self._auto_curate_displays(player)
    auto_logs = self._run_auto_upgrade(player)
    notes = self._evaluate_achievements(player)
    await self._save_data(data)

    if is_phone_mode(player):
      # Phone Mode: show one artwork-first result at a time to avoid long scrolling.
      summary_parts = []
      if shards_gained > 0:
        summary_parts.append(f"{shard_emoji} +{shards_gained} {shard_name}")
      automation_logs = auto_equip_logs + auto_logs
      if automation_logs:
        summary_parts.append(ui_text(language, "Auto-Pass: {items}").format(
            items=" · ".join(ui_text(language, str(item)) for item in automation_logs)
        ))
      if notes:
        summary_parts.append(ui_text(language, "Achievements: {items}").format(
            items=" · ".join(ui_text(language, str(item)) for item in notes)
        ))
      result_view = GeodeCrackResultsView(
          owner_id=ctx.author.id,
          stone_name=st["name"],
          stone_emoji=st["emoji"],
          results=result_cards,
          summary="\n".join(summary_parts),
          language=player.get("language", "en"),
      )
      result_embed, result_files = await asyncio.to_thread(result_view.build_payload)
      message = await self._send_localized(
          ctx, embed=result_embed, files=result_files, view=result_view
      )
      result_view.message = message
      return message

    # Desktop Mode retains the complete batch presentation and all artwork.
    result_embeds = []
    result_files = []
    for index, result in enumerate(result_cards, start=1):
      result_embed = discord.Embed(
          title=str(result.get("name") or "Unknown"),
          description=str(result.get("result") or ""),
          color=discord.Color.gold(),
      )
      result_embed.set_author(
          name=ui_text(
              language, "{stone_emoji} Crack Result {index}/{count} • {stone_name}"
          ).format(stone_emoji=st["emoji"], index=index, count=count, stone_name=st["name"])
      )
      result_embed.set_footer(
          text=ui_text(language, "{game} • {rarity}").format(
              game=result.get("game", "HSR"),
              rarity=ui_text(language, str(result.get("rarity", "Common"))),
          )
      )
      image_path = result.get("image")
      if image_path and os.path.isfile(image_path):
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", f"crack_{index}_{os.path.basename(image_path)}")
        result_files.append(discord.File(image_path, filename=safe_name))
        result_embed.set_image(url=f"attachment://{safe_name}")
      result_embeds.append(result_embed)

    batch_summary = discord.Embed(
        title=ui_text(
            language, "{stone_emoji} Cracked {count}x {stone_name}"
        ).format(stone_emoji=st["emoji"], count=count, stone_name=st["name"]),
        color=discord.Color.gold(),
    )
    if shards_gained > 0:
      batch_summary.add_field(
          name=ui_text(language, "💠 Bonus reward"),
          value=f"+{shards_gained} {shard_name}",
          inline=False,
      )
    automation_logs = auto_equip_logs + auto_logs
    if automation_logs:
      safe_add_fields(batch_summary, ui_text(language, "⚙️ Auto-Pass Actions"), automation_logs)
    if notes:
      safe_add_fields(batch_summary, ui_text(language, "🏆 Unlocked"), notes)
    result_embeds.insert(0, batch_summary)
    return await self._send_localized(
        ctx, embeds=result_embeds, files=result_files
    )

  @commands.hybrid_command(
      name="event", aliases=["ev"], description="Check active Server Geode Event & rates"
  )
  async def event_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    language = normalize_language(player.get("language", "en"))
    ev = self._get_active_event(data)
    if not ev:
      return await self._send_localized(ctx, 
          "💤 No active Global Event right now. Events trigger automatically,"
          " via `a shop use fissure_beacon`, or via Admin!", _language=language
      )
    await self._send_localized(ctx, 
        f"🌋 **ACTIVE EVENT: `{ev['name']}`** (`x{ev['multiplier']:.2f}`"
        f" multiplier)\n⏳ Time Remaining: **{ev['time_left']}**\n"
        "• **Primordial Relic Core (`🌟`)** unlocked in `a geode`!",
        _language=language,
    )

  @commands.hybrid_command(
      name="collection",
      aliases=["cb", "milestones"],
      description="Claim one-time rewards for collection milestones",
  )
  async def collection_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    from museum import progress as progress_lib

    async with self._user_lock(ctx.author.id):
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(ctx.author.id), data)
      restored = len({
          name for name in (player.get("completed") or [])
          if isinstance(name, str) and name.strip()
      })
      shard_key = self._shard_key()
      rewards = progress_lib.claim_milestones(player, restored, shard_key)
      if rewards:
        notes = self._evaluate_achievements(player)
        await self._save_data(data)
      else:
        notes = []
      claimed = player.get("collection_claimed", [])
      status = progress_lib.milestone_status(restored, claimed)
      language = normalize_language(player.get("language"))
      shard_name = ui_text(language, str(SHARD_CURRENCY.get("name", "Astral Shards")))
      lines = []
      for milestone in status:
        mark = "✅" if milestone["claimed"] else ("🎁" if milestone["ready"] else "🔒")
        shard_reward = (
            f" + {milestone['shards']} {shard_name}"
            if milestone["shards"] else ""
        )
        lines.append(ui_text(
            language,
            "{mark} **{need} entries** — {coins} Coins{shard_reward}",
        ).format(
            mark=mark,
            need=int(milestone["need"]),
            coins=f"{int(milestone['coins']):,}",
            shard_reward=shard_reward,
        ))
      if is_phone_mode(player):
        phone_entries = list(lines)
        if rewards:
          phone_entries.insert(0, ui_text(
              language, "Rewards claimed: {entries}"
          ).format(entries=", ".join(
              ui_text(language, "{count} entries").format(count=int(item["need"]))
              for item in rewards
          )))
        if notes:
          phone_entries.extend(str(note) for note in notes)
        text_view = PhoneTextPager(
            requester_id=ctx.author.id,
            title=ui_text(language, "ASTRIX — Collection Milestones"),
            description=ui_text(
                language,
                "Restored entries: {restored}. Each milestone can be claimed once.",
            ).format(restored=f"{restored:,}"),
            entries=phone_entries,
            per_page=5,
            empty_message="No collection milestones available.",
            language=language,
        )
        return await self._send_localized(
            ctx, embed=text_view.build_embed(), view=text_view
        )
      embed = discord.Embed(
          title=ui_text(language, "🏛️ Collection Milestones"),
          description=ui_text(
              language, "Restored entries: **{restored}**\n\n{milestones}"
          ).format(restored=f"{restored:,}", milestones="\n".join(lines)),
          color=discord.Color.from_rgb(155, 123, 255),
      )
      if rewards:
        embed.add_field(
            name=ui_text(language, "🎉 Rewards claimed"),
            value=", ".join(
                ui_text(language, "{count} entries").format(count=int(item["need"]))
                for item in rewards
            ),
            inline=False,
        )
      if notes:
        safe_add_fields(embed, ui_text(language, "🏆 Unlocked"), notes)
      embed.set_footer(text=ui_text(language, "Each collection milestone can be claimed once."))
    await self._send_localized(ctx, embed=embed)

  @commands.hybrid_command(
      name="ach",
      aliases=["achievements", "titles"],
      description="View Achievements & equip Titles",
  )
  async def ach_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    async with self._user_lock(ctx.author.id):
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(ctx.author.id), data)
      before_ach = set(player.get("achievements", []))
      notes = self._evaluate_achievements(player)
      if notes or set(player.get("achievements", [])) != before_ach:
        await self._save_data(data)
    view = TitleCatalogView(
        self, ctx.author.id, player, phone_mode=is_phone_mode(player),
    )
    await self._send_localized(ctx, embed=view.build_embed(), view=view)

  @commands.hybrid_command(
      name="title",
      aliases=["ttl"],
      description="Equip an unlocked achievement, AP shop, or seasonal Title",
  )
  async def title_cmd(self, ctx: commands.Context, *, title_name: str = ""):
    """Equip any owned achievement, AP-shop, or seasonal Arcade Title."""
    from museum.arcade_progression import (
        COSMETIC_CATALOG, equip_cosmetic, unequip_cosmetic, season_for_week,
    )

    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    async with self._user_lock(ctx.author.id):
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(ctx.author.id), data)
      language = normalize_language(player.get("language"))
      unlocked = list(dict.fromkeys([
          *[
              ACHIEVEMENT_MAP[a]["title"]
              for a in player.get("achievements", [])
              if a in ACHIEVEMENT_MAP
          ],
          *[
              title for title in (player.get("astral_arcade_titles") or [])
              if isinstance(title, str) and title.strip()
          ],
      ]))
      current_season = season_for_week(datetime.now(timezone.utc).strftime("%G-W%V"))
      seasonal = player.get("astral_arcade_seasonal_cosmetics")
      seasonal_owned = seasonal.get(current_season, []) if isinstance(seasonal, dict) else []
      seasonal_title_ids = {
          cosmetic_id for cosmetic_id in seasonal_owned
          if cosmetic_id in COSMETIC_CATALOG
          and COSMETIC_CATALOG[cosmetic_id].get("kind") == "title"
          and COSMETIC_CATALOG[cosmetic_id].get("seasonal")
      }
      unlocked.extend(
          str(COSMETIC_CATALOG[item_id].get("value") or COSMETIC_CATALOG[item_id].get("name"))
          for item_id in seasonal_title_ids
      )
      unlocked = list(dict.fromkeys(value for value in unlocked if value))
      if not unlocked:
        return await self._send_localized(ctx, ui_text(language, "🔒 No Titles unlocked yet! Check `a ach`."))
      if not title_name:
        idx = (
            (unlocked.index(player["equipped_title"]) + 1) % len(unlocked)
            if player.get("equipped_title") in unlocked
            else 0
        )
        chosen = unlocked[idx]
      else:
        q_low = title_name.casefold()
        chosen = next((t for t in unlocked if q_low in t.casefold()), None)
        if not chosen:
          return await self._send_localized(ctx, ui_text(language, "❌ Title `{title}` not unlocked.").format(title=title_name))

      current_equipped = str(player.get("equipped_title") or "")
      cosmetic_id = next((
          item_id for item_id, item in COSMETIC_CATALOG.items()
          if item.get("kind") == "title"
          and str(item.get("value") or item.get("name") or "").casefold() == chosen.casefold()
          and (not item.get("seasonal") or item_id in seasonal_title_ids)
      ), None)
      if cosmetic_id and current_equipped.casefold() == chosen.casefold():
        unequip_cosmetic(player, "title")
      elif cosmetic_id:
        result = equip_cosmetic(player, cosmetic_id)
        if not result.get("ok"):
          return await self._send_localized(ctx, ui_text(language, "❌ Title `{title}` is no longer unlocked.").format(title=title_name or chosen))
      else:
        if player.get("astral_arcade_seasonal_equipped_title"):
          unequip_cosmetic(player, "title")
        player["equipped_title"] = chosen
      await self._save_data(data)
      achievement = TITLE_TO_ACH.get(chosen)
      buff_text = achievement["buff_text"] if achievement else "Cosmetic title · no gameplay buff"
      state = "Unequipped" if str(player.get("equipped_title") or "").casefold() != chosen.casefold() else "Equipped"
      feedback = ui_text(language, "🎖️ {state} Title **`{title}`** — **{effect}**").format(
          state=ui_text(language, state),
          title=chosen,
          effect=ui_text(language, buff_text),
      )
      await self._send_localized(ctx, feedback)

  @commands.hybrid_command(
      name="top",
      aliases=["lb", "leaderboard"],
      description="View server Museum rankings",
  )
  async def top_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    data = await asyncio.to_thread(self._load_saves)
    rows = []
    for uid, p in data.items():
      if uid.startswith("_") or not isinstance(p, dict):
        continue
      rows.append((uid, p.get("coins", 0), len(p.get("completed", []))))
    rows.sort(key=lambda x: (x[2], x[1]), reverse=True)
    player = self._get_player(str(ctx.author.id), data)
    language = normalize_language(player.get("language"))
    def _collection_count(value: int) -> str:
      return ui_text(language, "{count} collection entries").format(count=value)
    lines = [
        (
            f"{'🥇' if i == 1 else '🥈' if i == 2 else '🥉' if i == 3 else f'**#{i}**'}"
            f" <@{uid}> — **{_collection_count(rels)}** • **{coins:,}** Coins"
        )
        for i, (uid, coins, rels) in enumerate(rows[:10], start=1)
    ]
    if is_phone_mode(player):
      phone_lines = [
          f"#{index} — <@{uid}> — {_collection_count(relics)} — {coins:,} Coins"
          for index, (uid, coins, relics) in enumerate(rows[:10], start=1)
      ]
      text_view = PhoneTextPager(
          requester_id=ctx.author.id,
          title="ASTRIX — Multiverse Museum Leaderboard",
          description="Top curators ranked by restored collection, then Coins.",
          entries=phone_lines,
          per_page=5,
          empty_message="No leaderboard entries yet.",
          language=language,
      )
      return await self._send_localized(
          ctx, embed=text_view.build_embed(), view=text_view
      )
    embed = discord.Embed(
        title="🏆 Multiverse Museum Leaderboard", color=discord.Color.gold()
    )
    safe_add_fields(embed, "Top 10 Curators", lines)
    await self._send_localized(ctx, embed=embed)

  @commands.hybrid_command(
      name="bal",
      aliases=["balance"],
      description="Check Coins, active Title, Geodes & cooldowns",
  )
  async def bal_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    st = player["stones"]
    streak_val = max(player.get("streak", 0), player.get("daily_streak", 0))
    shard_k = self._shard_key()
    language = normalize_language(player.get("language"))
    shard_emoji = SHARD_CURRENCY.get("emoji", "💠")
    shard_name = ui_text(
        language, str(SHARD_CURRENCY.get("name", "Astral Shards"))
    )
    balance_message = ui_text(
        language,
        "💰 **{username}'s Balance:** **{coins} Coins** • {shard_emoji} "
        "**{shard_name}:** **{shards}** | Streak: **{streak}d**\n"
        "🎖️ Active Title: `{title}`\n"
        "🪨 Stones: Rough **{rough}** • Astral **{astral}** • Primordial **{primordial}**",
    ).format(
        username=discord.utils.escape_markdown(ctx.author.display_name),
        coins=f"{int(player['coins']):,}",
        shard_emoji=shard_emoji,
        shard_name=shard_name,
        shards=f"{int(player.get(shard_k, 0) or 0):,}",
        streak=streak_val,
        title=ui_text(language, str(player.get("equipped_title") or "None")),
        rough=int(st.get("rough", 0) or 0),
        astral=int(st.get("astral", 0) or 0),
        primordial=int(st.get("primordial", 0) or 0),
    )
    await self._send_localized(ctx, balance_message, _language=language)

  @commands.hybrid_command(
      name="daily", aliases=["dy"], description="Claim daily Coins & streak bonus"
  )
  async def daily_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    async with self._user_lock(ctx.author.id):
      return await self._daily_cmd_locked(ctx)

  async def _daily_cmd_locked(self, ctx: commands.Context):
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    today_date = player_local_date(player.get("timezone"))
    today = today_date.isoformat()
    if player.get("last_daily") == today:
      return await self._send_localized(ctx, 
          "⏳ You already claimed today's Daily reward! Come back tomorrow."
      )
    cur_streak = daily_streak_for_claim(
        player.get("last_daily"),
        max(player.get("streak", 0), player.get("daily_streak", 0)),
        today=today_date,
    )
    player["last_daily"] = today
    player["streak"] = cur_streak
    player["daily_streak"] = cur_streak
    daily_table = (300, 350, 400, 450, 500, 600, 1000)
    reward = daily_table[(cur_streak - 1) % len(daily_table)]
    player["coins"] += reward
    notes = self._evaluate_achievements(player)
    auto_logs = self._run_auto_upgrade(player)
    await self._save_data(data)
    await self._send_localized(ctx, 
        f"📅 **Daily Check-In (Streak: {cur_streak} days)!** Claimed"
        f" **+{reward:,} Coins**.\n"
        + ("\n".join(auto_logs + notes) if auto_logs or notes else "")
    )

  @commands.hybrid_command(
      name="vote", aliases=["vt"], description="Vote for ASTRIX and open the voting page"
  )
  async def vote_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    now = datetime.now()
    last_v = player.get("last_vote")
    if last_v:
      try:
        elapsed = (now - datetime.fromisoformat(last_v)).total_seconds()
      except (TypeError, ValueError):
        elapsed = 43200
      if elapsed < 43200:
        rem_h = max(1, int((43200 - elapsed) // 3600) + 1)
        return await self._send_localized(ctx, 
            f"🗳️ Vote for ASTRIX: {VOTE_URL}\n"
            f"⏳ Your next verified vote reward will be available in **~{rem_h}h**."
        )

    await self._send_localized(ctx, 
        "🗳️ Thanks for supporting ASTRIX! Vote here: "
        f"{VOTE_URL}\n"
        "🔒 Rewards are granted after the vote is verified. "
        "Automatic vote verification is being prepared; this command does "
        "not grant Coins or items by itself."
    )



  @commands.hybrid_command(
      name="equipweapon",
      aliases=["eqw", "equiparmament", "equipcone"],
      description="Equip an owned armament to one of your characters",
  )
  async def equipweapon_cmd(self, ctx: commands.Context, *, loadout: str = ""):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    await asyncio.to_thread(self._sync_character_registry)
    if "|" not in loadout:
      return await self._send_localized(ctx, 
          "Usage: `a equipweapon <character> | <armament>`\n"
          "Example: `a equipweapon Acheron | Along the Passing Shore`"
      )
    character, weapon = (part.strip() for part in loadout.split("|", 1))
    if not character or not weapon:
      return await self._send_localized(ctx, "Please provide both a character and an armament.")
    async with self._user_lock(ctx.author.id):
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(ctx.author.id), data)
      char_match = self._find_pool_entry(character, {"characters"})
      if not char_match[0]:
        return await self._send_localized(ctx, f"❌ I couldn't find character **{character}**.")
      char_name, char_info = char_match
      owned_chars = {_norm_slug(x) for x in self.get_unlocked_characters(player)}
      if _norm_slug(char_name) not in owned_chars:
        return await self._send_localized(ctx, f"🔒 You must unlock **{char_name}** before equipping an armament.")
      arm_match = self._find_pool_entry(weapon, ARMAMENT_SECTIONS)
      if not arm_match[0]:
        return await self._send_localized(ctx, f"❌ I couldn't find armament **{weapon}** in the ASTRIX catalog.")
      arm_name, arm_info = arm_match
      owned_arms = {_norm_slug(x) for x in self.get_unlocked_armaments(player)}
      if _norm_slug(arm_name) not in owned_arms:
        return await self._send_localized(ctx, f"🔒 You don't own **{arm_name}** yet.")
      char_game = str(char_info.get("game") or "").upper()
      arm_game = str(arm_info.get("game") or "").upper()
      if char_game and arm_game and char_game != arm_game:
        return await self._send_localized(ctx, 
            f"❌ **{char_name}** belongs to {char_game}, but **{arm_name}** belongs to {arm_game}."
        )

      from museum.astral_resonance import evaluate_weapon
      from museum.resonance import get_recommendations
      character_query = f"{char_game} {char_name}" if char_game else char_name
      fit = evaluate_weapon(character_query, arm_name)
      if fit.get("status") == "incompatible":
        return await self._send_localized(ctx, 
            f"❌ **{arm_name}** is a **{fit.get('weapon_class')}** weapon, "
            f"but **{char_name}** requires **{fit.get('character_class')}**. "
            "ASTRAL RESONANCE blocks mismatched weapon families."
        )

      rec = get_recommendations(character_query)
      signature = rec.get("signature") if rec else None
      signature_name = signature.get("name") if isinstance(signature, dict) else signature
      is_signature = bool(
          signature_name and _norm_slug(signature_name) == _norm_slug(arm_name)
      )
      primary = rec.get("primary") if rec else None
      primary_name = primary.get("name") if isinstance(primary, dict) else primary
      is_primary_fit = bool(
          primary_name and _norm_slug(primary_name) == _norm_slug(arm_name)
      )
      alternatives = rec.get("alternatives", []) if rec else []
      is_alternative = any(
          _norm_slug(item.get("name", "") if isinstance(item, dict) else item)
          == _norm_slug(arm_name)
          for item in alternatives
      )

      player.setdefault("equipped_armaments", {})[char_name] = arm_name
      note = ""
      if is_signature or is_primary_fit:
        from museum.astral_resonance import claim_signature_bond
        bond_name = (rec or {}).get("bond", "Perfect Synchronization")
        reward = claim_signature_bond(player, character_query, arm_name)
        bond_kind = "Curated Signature" if is_signature else "ASTRIX Primary Fit"
        if reward["awarded"]:
          note = (
              f"\n✦ **{bond_name} activated!** ({bond_kind}) +{reward['amount']} Resonance EXP "
              "(first activation only)."
          )
        else:
          note = f"\n✦ **{bond_name}** active · Resonance reward already claimed."
      elif is_alternative:
        note = "\n◈ Strong ASTRIX alternative equipped. Signature Bond remains inactive."
      elif fit.get("compatible"):
        note = (
            f"\nASTRAL RESONANCE fit: **{fit.get('score', 0)}/100** · "
            "compatible weapon family."
        )
      else:
        note = (
            "\n⚠️ Weapon family is not verified in the ASTRIX index yet. "
            "Equipped without compatibility bonus; no mismatch was assumed."
        )
      await self._save_data(data)
      await self._send_localized(ctx, f"⚔️ **{arm_name}** is now equipped by **{char_name}**.{note}")

  @commands.hybrid_command(
      name="unequipweapon",
      aliases=["uqw", "unequiparmament", "unequipcone"],
      description="Unequip the armament from one of your characters",
  )
  async def unequipweapon_cmd(self, ctx: commands.Context, *, character: str = ""):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    await asyncio.to_thread(self._sync_character_registry)
    if not character.strip():
      return await self._send_localized(ctx, "Usage: `a unequipweapon <character>`.")
    async with self._user_lock(ctx.author.id):
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(ctx.author.id), data)
      char_match = self._find_pool_entry(character, {"characters"})
      if not char_match[0]:
        return await self._send_localized(ctx, f"❌ I couldn't find character **{character}**.")
      char_name = char_match[0]
      equipped = player.setdefault("equipped_armaments", {})
      removed = equipped.pop(char_name, None)
      if not removed:
        return await self._send_localized(ctx, f"**{char_name}** has no armament equipped.")
      await self._save_data(data)
      await self._send_localized(ctx, f"↩️ Unequipped **{removed}** from **{char_name}**.")

  @commands.hybrid_command(
      name="weapon",
      aliases=["armament", "lightcone", "wengine"],
      description="Open the ASTRIX Weapon Archive for Signature and compatible alternatives",
  )
  async def weapon_cmd(self, ctx: commands.Context, *, character: str = ""):
    # This is ASTRIX's cross-game, native compatibility archive. It is not
    # one of the source-linked per-game Build Data commands, so it must not
    # require a game-specific Build channel.
    if not character.strip():
      return await self._send_localized(ctx, "Usage: `a weapon <character>` — e.g. `a weapon Acheron`.")

    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await defer_interaction(ctx.interaction, thinking=True)
    await asyncio.to_thread(self._sync_character_registry)
    data = await asyncio.to_thread(get_recommendations, character)
    if not data:
      from museum.resonance import character_matches
      matches = character_matches(character)
      hint = ", ".join(matches[:8]) if matches else "Try the character's full name or add a game prefix (HSR, GI, WUWA, ZZZ, AE)."
      return await self._send_localized(ctx, f"❌ I couldn't identify **{character}**. {hint}")

    # Weapon and Build now share the same Stitch / Components V2 dossier.
    # Weapon opens directly on Equipment; the remaining tabs stay available.
    # Weapon dossiers use their own Build/Weapon artwork only. Per-game
    # Build Data commands are registered separately in bot.py.
    from museum.build_view import _resolve_archive_artwork
    player_snapshot = await asyncio.to_thread(
        self._load_player_snapshot, str(ctx.author.id)
    )
    player_locale = player_snapshot.get("language", "en")
    art_path = await asyncio.to_thread(
        _resolve_archive_artwork,
        {"name": data.get("name", character), "game": data.get("game")},
    )
    view = BuildGuideView(
        data, owner_id=ctx.author.id, art_path=art_path,
        initial_tab=1, archive_mode="weapon", language=player_locale, cog=self,
        player_snapshot=player_snapshot,
    )
    embed, file = await asyncio.to_thread(view.build_payload)
    await self._send_localized(ctx, embed=embed, file=file, view=view, _language=player_locale)


  @commands.hybrid_command(
      name="build",
      aliases=["charbuild"],
      description="Open the Museum Build Archive game; separate from per-game Build Data commands.",
  )
  async def build_cmd(self, ctx: commands.Context, *, character: str = ""):
    # The Museum Build Archive is browsed one game at a time through its picker.
    # Per-game Build Data commands live in bot.py and read external game folders.
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await defer_interaction(ctx.interaction, thinking=True)
    await asyncio.to_thread(self._sync_character_registry)
    if not character.strip():
      player_snapshot = await asyncio.to_thread(
          self._load_player_snapshot, str(ctx.author.id)
      )
      picker = BuildCharacterPickerView(
          self, ctx.author.id, player_snapshot=player_snapshot
      )
      picker.message = await self._send_localized(
          ctx, view=picker, _language=player_snapshot.get("language", "en")
      )
      return
    data = await asyncio.to_thread(get_recommendations, character)
    if not data:
      from museum.resonance import character_matches
      matches = character_matches(character)
      hint = ", ".join(matches[:8]) if matches else "Try a shorter name or a game prefix."
      return await self._send_localized(ctx, f"❌ I couldn't identify **{character}**. {hint}")
    # Resolve the selected game's Archive artwork from images/ only.
    # External game-folder Build Data images are intentionally not a fallback.
    from museum.build_view import _resolve_archive_artwork
    player_snapshot = await asyncio.to_thread(
        self._load_player_snapshot, str(ctx.author.id)
    )
    player_locale = player_snapshot.get("language", "en")
    art_path = await asyncio.to_thread(
        _resolve_archive_artwork,
        {"name": data.get("name", character), "game": data.get("game")},
    )
    view = BuildGuideView(
        data, owner_id=ctx.author.id, art_path=art_path,
        language=player_locale, cog=self, player_snapshot=player_snapshot,
    )
    embed, file = await asyncio.to_thread(view.build_payload)
    await self._send_localized(ctx, embed=embed, file=file, view=view, _language=player_locale)

  @commands.hybrid_command(
      name="recommend",
      aliases=["rec", "myweapons"],
      description="Match your owned armaments to curated character recommendations",
  )
  async def recommend_cmd(self, ctx: commands.Context):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await defer_interaction(ctx.interaction, thinking=True)
    await asyncio.to_thread(self._sync_character_registry)
    data = await asyncio.to_thread(self._load_saves)
    player = self._get_player(str(ctx.author.id), data)
    owned = self.get_unlocked_armaments(player)
    owned_character_keys = []
    for raw_name in (player.get("completed") or []):
      if not isinstance(raw_name, str):
        continue
      info = self.artifact_pool.get(raw_name, {})
      if str(info.get("section") or "").lower() != "characters":
        continue
      display_name = format_character_display_name(raw_name)
      game_code = str(info.get("game") or "").upper()
      qualified = f"{game_code} {display_name}" if game_code else display_name
      if qualified not in owned_character_keys:
        owned_character_keys.append(qualified)
    matches = owned_recommendations(owned, owned_character_keys)
    language = normalize_language(player.get("language", "en"))
    if not matches:
      return await self._send_localized(ctx, 
          "No compatible owned armaments were found for your verified character weapon families. "
          "Unlock more items, then try `a recommend` again.", _language=language
      )
    lines = []
    for item in matches[:20]:
      if item.get("missing"):
        status = (
            f"⚠️ No owned **{item['weapon_class']}** weapon"
            + (f" · next ASTRIX pick: **{item['suggested_next']}**" if item.get("suggested_next") else "")
        )
      else:
        status = (
            f"✦ **{item['weapon']}** · **{item['score']}/100** "
            f"· {item['tier']}"
        )
      lines.append(f"**{item['name']}** · {item['game']}\n{status}")
    embed = discord.Embed(
        title="✧ Your Armament Resonance",
        description=(
            "ASTRIX matched your owned characters with weapons in your Inventory. "
            "Wrong weapon families are excluded; missing matches are shown separately."
        ),
        color=discord.Color.from_rgb(85, 200, 232),
    )
    embed.description += "\n\n" + "\n\n".join(lines)
    embed.set_footer(text="ASTRIX fit score · Signature is optional; compatible alternatives remain valid.")
    await self._send_localized(ctx, embed=embed, _language=language)


  @commands.hybrid_command(
      name="synergy",
      aliases=["syn", "resonance"],
      description="Explore the ASTRIX Bond Archive and search cross-game Bonds by character.",
  )
  async def synergy_cmd(self, ctx: commands.Context, *, character: str = ""):
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await defer_interaction(ctx.interaction, thinking=True)

    from museum.buff_research import CROSS_GAME_BONDS, BOND_MEMBER_ALIASES
    from museum.astral_resonance import CHARACTER_DIRECTORY

    game_meta = {
        "HSR": ("🚂", "Honkai: Star Rail"),
        "GI": ("🌿", "Genshin Impact"),
        "WUWA": ("🌊", "Wuthering Waves"),
        "ZZZ": ("⚡", "Zenless Zone Zero"),
        "AE": ("⚙️", "Arknights: Endfield"),
    }

    def normalize(value: str) -> str:
      return re.sub(r"[^a-z0-9]", "", str(value or "").casefold())

    directory = {}
    for profile in CHARACTER_DIRECTORY.values():
      game = str(profile.get("game") or "").upper()
      slug = normalize(profile.get("slug") or profile.get("name"))
      if game and slug:
        directory[(game, slug)] = profile

    def resolve_member(member: str, game: str):
      slug = normalize(member)
      slug = BOND_MEMBER_ALIASES.get(slug, slug)
      profile = directory.get((game, slug))
      if profile:
        return str(profile.get("name") or member)
      for item in CHARACTER_DIRECTORY.values():
        if str(item.get("game") or "").upper() == game and normalize(item.get("name")) == slug:
          return str(item.get("name") or member)
      return str(member).replace("_", " ").title()

    entries = []
    for bond in CROSS_GAME_BONDS:
      names = []
      member_lines = []
      member_games = []
      members = []
      for index, member in enumerate(bond.get("members", ())):
        games = bond.get("games") or ()
        game = str(games[index] if index < len(games) else "?").upper()
        display = resolve_member(str(member), game)
        names.append(display)
        member_games.append(game)
        members.append({"name": display, "game": game})
        icon = game_meta.get(game, ("🎮", game))[0]
        member_lines.append(f"{icon} **{display}**")

      distinct_games = set(member_games)
      if len(distinct_games) > 1:
        category = f"🌌 **MULTIVERSE · {len(distinct_games)} WORLDS**"
      else:
        category = f"🏛️ **SAME-WORLD · {member_games[0] if member_games else 'UNKNOWN'}**"
      bond_type = str(bond.get("bond_type") or "")
      if bond_type:
        category += f"  ·  **{bond_type}**"
      if bond.get("bond_style") == "playful":
        category += "  ·  🎭 PLAYFUL"

      name = str(bond.get("name") or "Unnamed Bond")
      theme = str(bond.get("shared_theme") or "A newly catalogued connection.")
      visual = str(bond.get("special_effect") or "A unique archive effect.")
      members_text = "  ↔  ".join(member_lines) or "🎮 Character records unavailable"
      rendered = (
          f"**✦ {name}**  ·  {category}\n"
          f"👥 {members_text}\n"
          f"> {theme[:240]}\n"
          f"✨ *{visual[:145]}*"
      )
      search_keys = [normalize(name), *(normalize(value) for value in names),
                     *(normalize(value) for value in bond.get("members", ()))]
      phone_rendered = (
          f"**✦ {name}**  ·  {category}\n"
          f"👥 {members_text}\n"
          f"> {theme[:115]}\n"
          f"✨ *{visual[:75]}*"
      )
      entries.append({
          "search_keys": search_keys,
          "rendered": rendered,
          "phone_rendered": phone_rendered,
          "size": len(names),
          "name": name,
          "category": category.replace("**", "").replace("🌌", "").replace("🏛️", "").strip(),
          "bond_type": bond_type,
          "bond_style": str(bond.get("bond_style") or ""),
          "members": members,
          "theme": theme,
          "effect": visual,
      })

    if not entries:
      return await self._send_localized(ctx, "✦ The Bond Archive is empty.")

    viewer_data = await asyncio.to_thread(self._load_saves)
    viewer_player = self._get_player(str(ctx.author.id), viewer_data)
    view = BondArchiveView(
        user_id=ctx.author.id,
        entries=entries,
        query=character.strip(),
        game_meta=game_meta,
        language=normalize_language(viewer_player.get("language")),
        phone_mode=is_phone_mode(viewer_player),
    )
    if character.strip() and not view.filtered_entries:
      q = normalize(character)
      suggestions = [
          str(item.get("name")) for item in CHARACTER_DIRECTORY.values()
          if q and (q in normalize(item.get("name")) or normalize(item.get("name")) in q)
      ][:8]
      hint = " · ".join(dict.fromkeys(suggestions)) if suggestions else "Try a shorter character name."
      return await self._send_localized(ctx, f"🔎 **No Bonds found for “{character[:80]}”.**\n{hint}")
    embed, file = await asyncio.to_thread(view.build_payload)
    message = await self._send_localized(
        ctx, embed=embed, file=file, view=view,
        _language=normalize_language(viewer_player.get("language")),
    )
    view.message = message


  @commands.command(name="timezone", aliases=["tz"])
  async def timezone_command(self, ctx, *, setting: str = ""):
    """Choose a personal timezone interactively, or manage an IANA timezone."""
    parts = setting.strip().split()
    if parts and parts[0].casefold() in {"now", "time", "show"}:
      data = await asyncio.to_thread(self._load_saves)
      player = self._get_player(str(ctx.author.id), data)
      language = normalize_language(player.get("language", "en"))
      if len(parts) > 1:
        try:
          zone_name = validate_timezone(parts[1])
        except ValueError as exc:
          return await self._send_localized(ctx, str(exc), _language=language)
      else:
        guild_zone = (
            data.get("_guild_timezones", {}).get(str(ctx.guild.id))
            if ctx.guild else None
        )
        zone_name = get_iana_timezone(player.get("timezone") or guild_zone or "UTC").key
      zone = get_iana_timezone(zone_name)
      local_now = datetime.now(zone)
      return await self._send_localized(
          ctx,
          ui_text(language, "🕒 **{zone_name}**\\n{local_time} (UTC{utc_offset})").format(
              zone_name=zone_name,
              local_time=local_now.strftime("%A, %d %B %Y · %H:%M:%S %Z"),
              utc_offset=local_now.strftime("%z"),
          ),
          _language=language,
      )
    if not parts:
      async with self._global_lock():
        async with self._user_lock(ctx.author.id):
          data = await asyncio.to_thread(self._load_saves)
          player = self._get_player(str(ctx.author.id), data)
          personal_zone = player.get("timezone")
          guild_zone = (
              data.get("_guild_timezones", {}).get(str(ctx.guild.id))
              if ctx.guild else None
          )
          current_zone = personal_zone or guild_zone or "UTC"
          current_zone = get_iana_timezone(current_zone).key

      async def save_personal_timezone(interaction, selected_zone):
        await defer_interaction(interaction, ephemeral=True, thinking=True)
        async with self._global_lock():
          async with self._user_lock(ctx.author.id):
            latest = await asyncio.to_thread(self._load_saves)
            latest_player = self._get_player(str(ctx.author.id), latest)
            latest_player["timezone"] = selected_zone
            await self._save_data(latest)
        if selected_zone:
          message = ui_text(
              language,
              "Your timezone is now **{timezone}**. Date-based chat recaps will use your local calendar.",
          ).format(timezone=selected_zone)
        else:
          message = ui_text(
              language,
              "Your personal timezone was cleared. ASTRIX will use the server timezone, or UTC.",
          )
        await interaction.followup.send(message, ephemeral=True)

      language = normalize_language(player.get("language"))
      view = TimezoneSelectView(
          user_id=ctx.author.id,
          current_timezone=current_zone,
          on_save=save_personal_timezone,
          language=language,
      )
      message = await ctx.send(embed=view.build_embed(), view=view)
      view.message = message
      return

    async with self._global_lock():
      async with self._user_lock(ctx.author.id):
        data = await asyncio.to_thread(self._load_saves)
        player = self._get_player(str(ctx.author.id), data)

        if parts[0].casefold() == "server":
          if not ctx.guild or not getattr(ctx.author.guild_permissions, "manage_guild", False):
            return await self._send_localized(ctx, "Only members with Manage Server can set the server timezone.")
          if len(parts) != 3 or parts[1].casefold() != "set":
            return await self._send_localized(ctx, "Usage: a timezone server set Area/City")
          try:
            zone_name = validate_timezone(parts[2])
          except ValueError as exc:
            return await ctx.send(str(exc))
          guild_zones = data.setdefault("_guild_timezones", {})
          guild_zones[str(ctx.guild.id)] = zone_name
          await self._save_data(data)
          return await self._send_localized(
              ctx,
              "Server timezone set to {timezone}. Personal timezone settings still take priority.".format(timezone=zone_name),
          )

        if parts[0].casefold() == "clear":
          player["timezone"] = None
          await self._save_data(data)
          return await self._send_localized(
              ctx,
              "Your personal timezone override was cleared. ASTRIX will use the server timezone, or UTC.",
          )
        if parts[0].casefold() != "set" or len(parts) != 2:
          return await self._send_localized(
              ctx,
              "Usage: a timezone [open picker]\n"
              "Or: a timezone set Area/City\n"
              "Examples: Asia/Ho_Chi_Minh, Asia/Tokyo, Europe/Paris, America/New_York.\n"
              "Use a timezone clear to return to the server default.",
          )
        try:
          zone_name = validate_timezone(parts[1])
        except ValueError as exc:
          return await ctx.send(str(exc))
        player["timezone"] = zone_name
        await self._save_data(data)
        return await ctx.send(
            f"Your timezone is now {zone_name}. Date-based chat recaps will use your local calendar."
        )



class DailyQuestView(AstrixView):
  """Interactive Quest board with a real Claim All action and mobile-first artwork."""

  def __init__(self, cog, user_id, player, newly_claimed=None, phone_mode=False, weekly=False):
    super().__init__(timeout=1800)
    self.cog = cog
    self.user_id = str(user_id)
    self.player = dict(player or {})
    self.language = str(self.player.get("language") or "en")
    self.phone_mode = bool(phone_mode)
    self.weekly = bool(weekly)
    self.quests = WEEKLY_QUESTS if self.weekly else DAILY_QUESTS
    self.state_key = "weekly_quests" if self.weekly else "daily_quests"
    self.newly_claimed = list(newly_claimed or [])
    self.show_details = True
    self.message = None
    self._build_controls()

  def _quest_state(self):
    state = self.player.get(self.state_key) or {}
    progress = state.get("progress") or {}
    claimed = set(state.get("claimed") or [])
    claimable = [
        q for q in self.quests
        if int(progress.get(q.get("id"), 0) or 0) >= int(q.get("target", 1) or 1)
        and q.get("id") not in claimed
    ]
    return state, progress, claimed, claimable

  def build_payload(self):
    from museum import stitch_renderers
    quest_state, progress, claimed, claimable = self._quest_state()
    quest_date = str(quest_state.get("week_start") if self.weekly else quest_state.get("date") or "Today")
    image = stitch_renderers.render_quest_banner(
        self.quests, progress, claimed, quest_date,
        phone_mode=self.phone_mode, show_details=self.show_details,
        period_label="Weekly" if self.weekly else "Daily",
        _locale=self.language,
    )
    payload = stitch_renderers.to_png_bytes(image)
    filename = "astrix_weekly_quests.png" if self.weekly else "astrix_daily_quests.png"
    file = discord.File(io.BytesIO(payload), filename=filename)
    period_label = "Weekly" if self.weekly else "Daily"
    embed = discord.Embed(
        title=f"📋 ASTRIX · {period_label} Quests · {quest_date}",
        description=(
            f"**{len(claimed)}/{len(self.quests)} claimed** · "
            f"**{len(claimable)} ready to claim**\n"
            "Quest progress updates automatically as you play."
        ),
        color=discord.Color.from_rgb(230, 184, 92),
    )
    if self.newly_claimed:
      embed.add_field(
          name="Recently claimed",
          value="\n".join(self.newly_claimed[:8])[:1024],
          inline=False,
      )
    if not self.show_details:
      embed.add_field(
          name="Quest details",
          value="Descriptions and reward breakdowns are available in the expanded view.",
          inline=False,
      )
    embed = localize_embed(embed, self.language)
    embed.set_image(url=f"attachment://{filename}")
    embed.set_footer(text=f"ASTRIX Quest Log · {len(claimable)} claimable")
    return embed, file

  def _build_controls(self):
    self.clear_items()
    _dq, _progress, _claimed, claimable = self._quest_state()
    self.claim_button = discord.ui.Button(
        label="Claim All" if not self.phone_mode else "Claim",
        emoji="🎁", style=discord.ButtonStyle.success,
        disabled=not bool(claimable), row=0,
    )
    self.details_button = discord.ui.Button(
        label="Hide Details" if self.show_details else "Show Details",
        emoji="📖", style=discord.ButtonStyle.secondary, row=0,
    )
    self.claim_button.callback = self._claim_all
    self.details_button.callback = self._toggle_details
    self.add_item(self.claim_button)
    self.add_item(self.details_button)

  async def _owner(self, interaction):
    if str(interaction.user.id) == self.user_id:
      return True
    await interaction.response.send_message(
        "Only the curator who opened this Quest board can use its controls.",
        ephemeral=True,
    )
    return False

  async def _refresh(self, interaction):
    self._build_controls()
    embed, file = await asyncio.to_thread(self.build_payload)
    await interaction.message.edit(embed=embed, attachments=[file], view=self)

  async def _toggle_details(self, interaction):
    if not await self._owner(interaction):
      return
    await defer_interaction(interaction)
    self.show_details = not self.show_details
    await self._refresh(interaction)

  @single_flight_view_callback
  async def _claim_all(self, interaction):
    if not await self._owner(interaction):
      return
    await defer_interaction(interaction)
    async with self.cog._user_lock(interaction.user.id):
      data = await asyncio.to_thread(self.cog._load_saves)
      player = self.cog._get_player(self.user_id, data)
      player["started"] = True
      state = self.cog._ensure_weekly_quests(player) if self.weekly else self.cog._ensure_daily_quests(player)
      newly_claimed = await self.cog._claim_quest_rewards(player, state, self.quests)
      if newly_claimed:
        self.cog._evaluate_achievements(player)
        self.cog._run_auto_upgrade(player)
        await self.cog._save_data(data)
      self.player = dict(player)
      self.newly_claimed = newly_claimed or ["No new quests were ready to claim."]
      self.language = str(player.get("language") or self.language)
    await self._refresh(interaction)

  async def on_timeout(self):
    await _disable_cog_view_on_timeout(self)

class _BondSearchModal(AstrixModal, title="Search Bond Archive"):
  query = discord.ui.Label(
      text="Character name",
      component=discord.ui.TextInput(
          placeholder="Enter a character name, e.g. Kafka or Jean",
          required=False,
          max_length=80,
      ),
  )

  def __init__(self, archive: "BondArchiveView"):
    super().__init__(title=ui_text(archive.language, "Search Bond Archive"))
    localize_modal(self, normalize_language(getattr(archive, "language", "en")))
    self.archive = archive
    if archive.query:
      self.query.component.default = archive.query

  async def on_submit(self, interaction: discord.Interaction):
    if str(interaction.user.id) != self.archive.user_id:
      return await interaction.response.send_message(
          ui_text(self.archive.language, "Only the curator who opened this Bond Archive can search it."), ephemeral=True
      )
    self.archive.query = str(self.query.component.value or "").strip()
    self.archive.page = 0
    self.archive.selected_entry = None
    self.archive._filter_entries()
    self.archive._sync()
    await defer_interaction(interaction)
    if self.archive.message:
      embed, file = await asyncio.to_thread(self.archive.build_payload)
      await self.archive.message.edit(
          embed=embed, attachments=[file], view=self.archive
      )


class BondArchiveView(AstrixView):
  """Single-message Bond Archive with card artwork, inspection and search."""

  def __init__(self, user_id: int, entries: list[dict], query: str,
               game_meta: dict[str, tuple[str, str]], language: str = "en",
               phone_mode: bool = False):
    super().__init__(timeout=600)
    self.user_id = str(user_id)
    self.phone_mode = bool(phone_mode)
    self.language = normalize_language(language)
    self.entries = entries or []
    self.query = query
    self.game_meta = game_meta
    self.page = 0
    self.message = None
    self.filtered_entries = []
    self.pages = []
    self.selected_entry = None
    self._filter_entries()
    self.previous_button = discord.ui.Button(label=None, emoji="◀️",
        style=discord.ButtonStyle.secondary, row=0, disabled=True)
    self.previous_button._astrix_icon_only = True
    self.page_button = discord.ui.Button(label="1 / 1",
        style=discord.ButtonStyle.secondary, row=0, disabled=True)
    self.next_button = discord.ui.Button(label=None, emoji="▶️",
        style=discord.ButtonStyle.primary, row=0, disabled=True)
    self.next_button._astrix_icon_only = True
    self.close_button = discord.ui.Button(label="Close", emoji="✖️",
        style=discord.ButtonStyle.danger, row=1 if self.phone_mode else 0)
    self.search_button = discord.ui.Button(
        label="Search" if self.phone_mode else "Search Character",
        emoji="🔎", style=discord.ButtonStyle.success, row=1)
    self.clear_button = discord.ui.Button(label="Clear Search", emoji="✖",
        style=discord.ButtonStyle.secondary, row=1, disabled=not bool(self.query))
    self.inspect_buttons = []
    self.back_button = discord.ui.Button(label="Back to Archive", emoji="↩️",
        style=discord.ButtonStyle.secondary, row=3, disabled=True)
    self.previous_button.callback = self._previous
    self.next_button.callback = self._next
    self.close_button.callback = self._close
    self.search_button.callback = self._search
    self.clear_button.callback = self._clear_search
    self.back_button.callback = self._back_to_archive
    for item in (self.previous_button, self.page_button, self.next_button,
                 self.close_button, self.search_button, self.clear_button,
                 self.back_button):
      self.add_item(item)
    self._sync()
    localize_view(self, self.language)

  def _filter_entries(self):
    q = re.sub(r"[^a-z0-9]", "", self.query.casefold())
    filtered = [
        entry for entry in self.entries
        if not q or any(q in key or key in q
                        for key in entry.get("search_keys", ()) if key)
    ]
    self.filtered_entries = (
        [{**entry, "rendered": entry.get("phone_rendered", entry["rendered"])}
         for entry in filtered]
        if self.phone_mode else filtered
    )
    page_limit = 2 if self.phone_mode else 4
    self.pages = [
        self.filtered_entries[i:i+page_limit]
        for i in range(0, len(self.filtered_entries), page_limit)
    ] or [[]]
    self.page = max(0, min(self.page, len(self.pages)-1))
    if self.selected_entry and self.selected_entry not in self.filtered_entries:
      self.selected_entry = None

  async def _owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) == self.user_id:
      return True
    await interaction.response.send_message(
        ui_text(self.language, "Only the curator who opened this Bond Archive can use its controls."),
        ephemeral=True)
    return False

  def _sync(self):
    self.page = max(0, min(self.page, len(self.pages)-1))
    # Desktop keeps the archive grid and selected detail visible together;
    # phone switches to a dedicated full-height detail screen.
    detail_is_modal = self.phone_mode and self.selected_entry is not None
    self.previous_button.disabled = self.page == 0 or detail_is_modal
    self.next_button.disabled = self.page >= len(self.pages)-1 or detail_is_modal
    self.page_button.label = f"{self.page+1} / {len(self.pages)}"

    # Match the two Stitch interaction states rather than leaving archive
    # controls visible on the phone's dedicated detail screen.
    def _set_visible(item, visible):
      present = item in self.children
      if visible and not present:
        self.add_item(item)
      elif not visible and present:
        self.remove_item(item)

    archive_controls_visible = not detail_is_modal
    _set_visible(self.previous_button, archive_controls_visible)
    _set_visible(self.page_button, archive_controls_visible)
    _set_visible(self.next_button, archive_controls_visible)
    _set_visible(self.search_button, archive_controls_visible)
    _set_visible(self.clear_button, archive_controls_visible)
    _set_visible(self.back_button, self.phone_mode and detail_is_modal)
    self.clear_button.disabled = not bool(self.query)

    # Desktop keeps its persistent detail panel, so it never needs a Back
    # control. Phone detail is a separate screen and exposes Back to Archive.
    current = self.pages[self.page] if self.pages else []
    # Stitch uses direct "Inspect Bond" actions on each card. Mirror that
    # with one real Discord button per visible card instead of a detached select.
    for button in self.inspect_buttons:
      self.remove_item(button)
    self.inspect_buttons = []
    if archive_controls_visible:
      for index, entry in enumerate(current[:4]):
        name = str(entry.get("name") or f"Bond {index+1}")
        button = discord.ui.Button(
            label=f"{ui_text(self.language, 'Inspect Bond')}: {name}"[:80],
            style=discord.ButtonStyle.primary if index == 0 else discord.ButtonStyle.secondary,
            row=2,
        )
        async def inspect_callback(interaction, selected_index=index):
          await self._select_entry(interaction, selected_index)
        button.callback = inspect_callback
        self.inspect_buttons.append(button)
        self.add_item(button)

  def build_embed(self) -> discord.Embed:
    game_order = ("HSR", "GI", "WUWA", "ZZZ", "AE")
    game_line = "  ·  ".join(
        f"{self.game_meta[code][0]} {code if self.phone_mode else self.game_meta[code][1]}"
        for code in game_order)
    heading = (
        f"🔎 **{self.query[:60]}** · **{len(self.filtered_entries)} MATCHES**"
        if self.query else
        f"**{len(self.filtered_entries)} CATALOGUED BONDS** · Same-world factions and cross-world themes")
    description = heading + "\n" + game_line
    if self.selected_entry:
      entry = self.selected_entry
      description += (f"\n\n**{entry.get('name', 'Unnamed Bond')}**"
                      f"\n{entry.get('theme', '')[:500]}"
                      f"\n✧ {entry.get('effect', '')[:400]}")
    else:
      current = self.pages[self.page] if self.pages else []
      description += f"\n\nShowing {len(current)} Bond card(s). Choose **Inspect a Bond** below for member details."
    embed = discord.Embed(
        title=ui_text(self.language, "✦ ASTRIX  /  BOND ARCHIVE"),
        description=description[:4096],
        color=discord.Color.from_rgb(230, 184, 92))
    embed.set_footer(text=ui_text(
        self.language, f"{len(self.filtered_entries)} Bonds · Page {self.page+1}/{len(self.pages)}"))
    return localize_embed(embed, self.language)

  def build_payload(self):
    from museum import stitch_renderers
    current = self.pages[self.page] if self.pages else []
    image = stitch_renderers.render_bond_archive_banner(
        current, self.page, len(self.pages), self.query,
        phone_mode=self.phone_mode, selected=self.selected_entry,
        _locale=self.language)
    payload = stitch_renderers.to_png_bytes(image)
    file = discord.File(io.BytesIO(payload), filename="astrix_bond_archive.png")
    embed = self.build_embed()
    embed.set_image(url="attachment://astrix_bond_archive.png")
    return embed, file

  async def _edit(self, interaction):
    self._sync()
    embed, file = await asyncio.to_thread(self.build_payload)
    await interaction.message.edit(embed=embed, attachments=[file], view=self)

  async def _previous(self, interaction: discord.Interaction):
    if not await self._owner(interaction):
      return
    await defer_interaction(interaction)
    self.page = max(0, self.page-1)
    self.selected_entry = None
    await self._edit(interaction)

  async def _next(self, interaction: discord.Interaction):
    if not await self._owner(interaction):
      return
    await defer_interaction(interaction)
    self.page = min(len(self.pages)-1, self.page+1)
    self.selected_entry = None
    await self._edit(interaction)

  async def _select_entry(self, interaction: discord.Interaction, index: int):
    if not await self._owner(interaction):
      return
    current = self.pages[self.page] if self.pages else []
    if index < 0 or index >= len(current):
      return await interaction.response.send_message(
          "That Bond is no longer on this page.", ephemeral=True)
    self.selected_entry = current[index]
    await defer_interaction(interaction)
    await self._edit(interaction)

  async def _back_to_archive(self, interaction: discord.Interaction):
    if not await self._owner(interaction):
      return
    self.selected_entry = None
    await defer_interaction(interaction)
    await self._edit(interaction)

  async def _search(self, interaction: discord.Interaction):
    if await self._owner(interaction):
      await interaction.response.send_modal(_BondSearchModal(self))

  async def _clear_search(self, interaction: discord.Interaction):
    if not await self._owner(interaction):
      return
    self.query = ""
    self.page = 0
    self.selected_entry = None
    self._filter_entries()
    await defer_interaction(interaction)
    await self._edit(interaction)

  async def _close(self, interaction: discord.Interaction):
    if not await self._owner(interaction):
      return
    await interaction.response.edit_message(view=None)

  async def on_timeout(self):
    await _disable_cog_view_on_timeout(self)

async def setup(bot: commands.Bot):
  globals()["discord"] = discord
  await bot.add_cog(MuseumGame(bot))
