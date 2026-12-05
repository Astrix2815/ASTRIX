import asyncio
import base64
from datetime import datetime, timedelta
import json
import os
import random
import re
import aiohttp
from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands

TOKEN = os.getenv("DISCORD_TOKEN") or os.getenv("BOT_TOKEN")
PREFIX = os.getenv("BOT_PREFIX", "a ")
PORT = int(os.getenv("PORT", "10000"))
OWNER_ID_RAW = (
    os.getenv("BOT_OWNER_ID") or os.getenv("OWNER_ID") or ""
).strip()
OWNER_ID = int(OWNER_ID_RAW) if OWNER_ID_RAW.isdigit() else None
VOTE_URL = os.getenv("BOT_VOTE_URL", "https://top.gg/")

SAVE_FILE = "museum_saves.json"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN") or os.getenv("astrix_save")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")

GAME_FOLDERS = {
    "gi": ["gi", "images/gi"],
    "hsr": ["hsr", "images/hsr"],
    "wuwa": ["wuwa", "images/wuwa"],
    "zzz": ["zzz", "images/zzz"],
    "ae": ["ae", "images/ae"],
}
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif")

SHOP_ITEMS = {
    "auto_upgrade": {
        "id": "auto_upgrade",
        "name": "Auto-Upgrade Pass",
        "category": "pass",
        "emoji": "⚙️",
        "cost": 2500,
        "toggleable": True,
        "desc": (
            "Automatically upgrades Museum & Excavation levels with spare Coins"
            " when claiming rewards. Toggle anytime with `a shop toggle"
            " auto_upgrade`."
        ),
    },
    "auto_curate": {
        "id": "auto_curate",
        "name": "Auto-Curate Pass",
        "category": "pass",
        "emoji": "🖼️",
        "cost": 1800,
        "toggleable": True,
        "desc": (
            "Automatically equips your highest-tier completed relics onto"
            " Museum display slots whenever new items are restored."
        ),
    },
    "afk_radar": {
        "id": "afk_radar",
        "name": "Deep-Space Radar Pass",
        "category": "pass",
        "emoji": "📡",
        "cost": 3200,
        "toggleable": False,
        "desc": (
            "Extends max AFK expedition cap from **24h to 36h** and boosts"
            " excavation Coin output by **+20%**."
        ),
    },
    "luck_charm": {
        "id": "luck_charm",
        "name": "Curator's Luck Charm",
        "category": "buff",
        "emoji": "🍀",
        "cost": 2800,
        "toggleable": False,
        "desc": (
            "Permanent charm granting **+15% Rare+ Drop Luck** and **+10%"
            " instant full 3/3 restoration chance** when cracking Geodes."
        ),
    },
    "vault_ledger": {
        "id": "vault_ledger",
        "name": "IPC Vault Ledger",
        "category": "buff",
        "emoji": "📒",
        "cost": 2600,
        "toggleable": False,
        "desc": (
            "Permanent ledger boosting **+20% Coin income** and granting"
            " **+150 Coins** per duplicate artifact."
        ),
    },
    "fissure_beacon": {
        "id": "fissure_beacon",
        "name": "Fissure Beacon",
        "category": "item",
        "emoji": "🏮",
        "cost": 3500,
        "consumable": True,
        "desc": (
            "Consumable beacon: triggers a **2h x2.0 Geode Fissure Event** in"
            " the current channel & unlocks `Primordial Relic Core`."
        ),
    },
    "celestial_frame": {
        "id": "celestial_frame",
        "name": "Astral Pedestal Frame",
        "category": "item",
        "emoji": "✨",
        "cost": 1500,
        "toggleable": True,
        "desc": (
            "Signature showcase frame for your Museum embed. Toggle with `a"
            " shop toggle celestial_frame`."
        ),
    },
}

SAMPLE_RELICS = [
    ("A Grounded Ascent", "HSR", "Mythic", "🔴", 2.5),
    ("Night on the Milky Way", "HSR", "Legendary", "🟡", 2.0),
    ("I Shall Be My Own Sword", "HSR", "Legendary", "🟡", 2.0),
    ("Whereabouts Should Dreams Rest", "HSR", "Epic", "🟣", 1.6),
    ("In the Name of the World", "HSR", "Epic", "🟣", 1.6),
    ("Mistsplitter Reforged", "GI", "Legendary", "🟡", 2.0),
    ("Staff of Homa", "GI", "Legendary", "🟡", 2.0),
    ("Blazing Suns", "WUWA", "Legendary", "🟡", 2.0),
    ("Fusion Accretion", "ZZZ", "Epic", "🟣", 1.6),
    ("Astral Archival Seal", "AE", "Rare", "🔵", 1.35),
]


def _normalize_key(text: str) -> str:
  return re.sub(r"[^a-z0-9]", "", text.lower())


def list_game_builds(game: str | None = None) -> list[dict]:
  target_games = (
      [game.lower()] if game and game.lower() in GAME_FOLDERS else list(GAME_FOLDERS.keys())
  )
  results: list[dict] = []
  seen: set[tuple[str, str]] = set()

  for g in target_games:
    for folder in GAME_FOLDERS[g]:
      if not os.path.isdir(folder):
        continue
      for root, _, files in os.walk(folder):
        for fname in sorted(files):
          if fname.startswith(".") or not fname.lower().endswith(IMAGE_EXTS):
            continue
          full_path = os.path.join(root, fname)
          char_name = os.path.splitext(fname)[0].replace("_", " ").replace("-", " ").strip()
          dedup_key = (g, _normalize_key(char_name))
          if dedup_key in seen:
            continue
          seen.add(dedup_key)
          results.append({
              "game": g.upper(),
              "name": char_name,
              "key": _normalize_key(char_name),
              "path": full_path,
              "filename": fname,
          })
  return results


def find_build(query: str, game: str | None = None) -> tuple[dict | None, list[dict]]:
  entries = list_game_builds(game)
  q_norm = _normalize_key(query)
  if not q_norm:
    return None, entries[:15]

  exact = [e for e in entries if e["key"] == q_norm or e["name"].lower() == query.strip().lower()]
  if exact:
    return exact[0], exact

  partial = [e for e in entries if q_norm in e["key"] or query.strip().lower() in e["name"].lower()]
  if partial:
    return partial[0], partial[:15]

  return None, []


def load_saves() -> dict:
  if os.path.exists(SAVE_FILE):
    try:
      with open(SAVE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
        if isinstance(data, dict):
          return data
    except Exception:
      pass
  return {}


async def save_data(data: dict):
  with open(SAVE_FILE, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

  if GITHUB_TOKEN and GITHUB_REPO:
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{SAVE_FILE}"
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json",
    }
    try:
      async with aiohttp.ClientSession() as session:
        sha = None
        async with session.get(url, headers=headers) as resp:
          if resp.status == 200:
            sha = (await resp.json()).get("sha")
        payload = {
            "message": "Update museum_saves.json",
            "content": base64.b64encode(
                json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
            ).decode("utf-8"),
        }
        if sha:
          payload["sha"] = sha
        async with session.put(url, headers=headers, json=payload) as _:
          pass
    except Exception as e:
      print(f"[GitHub Sync Error]: {e}")


def get_player(uid: str, data: dict) -> dict:
  if uid not in data or not isinstance(data[uid], dict):
    data[uid] = {
        "started": False,
        "coins": 500,
        "museum_lv": 1,
        "dig_lv": 1,
        "fragments": {},
        "completed": [],
        "displayed": [],
        "stones": {"rough": 1, "astral": 0, "primordial": 0},
        "owned_items": [],
        "item_toggles": {},
        "consumables": {},
        "expedition_end": None,
        "pity": 0,
        "streak": 0,
        "last_daily": None,
        "last_vote": None,
    }
  p = data[uid]
  p.setdefault("stones", {"rough": 0, "astral": 0, "primordial": 0})
  p.setdefault("owned_items", [])
  p.setdefault("item_toggles", {})
  p.setdefault("consumables", {})
  p.setdefault("completed", [])
  p.setdefault("displayed", [])
  p.setdefault("fragments", {})
  p.setdefault("pity", 0)
  p.setdefault("streak", 0)
  return p


def has_active_item(player: dict, item_id: str) -> bool:
  if item_id not in player.get("owned_items", []):
    return False
  cfg = SHOP_ITEMS.get(item_id, {})
  if cfg.get("toggleable"):
    return bool(player.get("item_toggles", {}).get(item_id, True))
  return True


def auto_curate_displays(player: dict):
  if not has_active_item(player, "auto_curate"):
    return
  max_slots = player["museum_lv"] + 2
  player["displayed"] = list(reversed(player["completed"]))[:max_slots]


def run_auto_upgrade(player: dict) -> list[str]:
  if not has_active_item(player, "auto_upgrade"):
    return []
  logs = []
  m_ups = 0
  while (
      player["coins"] >= player["museum_lv"] * 1000
      and player["museum_lv"] < 100
  ):
    player["coins"] -= player["museum_lv"] * 1000
    player["museum_lv"] += 1
    m_ups += 1
  if m_ups:
    logs.append(
        f"⚙️ Auto-upgraded Museum **+{m_ups} Lv** (now"
        f" **Lv.{player['museum_lv']}**)"
    )

  d_ups = 0
  while player["coins"] >= player["dig_lv"] * 800 and player["dig_lv"] < 100:
    player["coins"] -= player["dig_lv"] * 800
    player["dig_lv"] += 1
    d_ups += 1
  if d_ups:
    logs.append(
        f"⚙️ Auto-upgraded Excavation **+{d_ups} Lv** (now"
        f" **Lv.{player['dig_lv']}**)"
    )

  if m_ups:
    auto_curate_displays(player)
  return logs


def get_active_event(data: dict) -> dict | None:
  ev = data.get("_global_event")
  if not isinstance(ev, dict) or not ev.get("ends_at"):
    return None
  ends_at = datetime.fromisoformat(ev["ends_at"])
  if datetime.now() >= ends_at:
    return None
  rem = ends_at - datetime.now()
  hrs, rem_sec = divmod(int(rem.total_seconds()), 3600)
  mins, _ = divmod(rem_sec, 60)
  return {
      "name": ev.get("name", "Geode Fissure Event"),
      "multiplier": float(ev.get("multiplier", 2.0)),
      "time_left": f"{hrs}h {mins}m",
  }


async def set_global_event(
    multiplier: float, hours: float, name: str = "Geode Fissure Event"
) -> str:
  data = load_saves()
  if multiplier <= 1.0 or hours <= 0:
    data.pop("_global_event", None)
    await save_data(data)
    return "🛑 **Global Event Ended.** Rates returned to normal."
  ends_at = datetime.now() + timedelta(hours=hours)
  data["_global_event"] = {
      "name": name,
      "multiplier": round(multiplier, 2),
      "ends_at": ends_at.isoformat(),
  }
  await save_data(data)
  return (
      f"🎉 **Global Event Started: `{name}`!**\n"
      f"• **Bonus:** **x{multiplier:.2f}** Coins & Drop Luck\n"
      f"• **Duration:** **{hours:g} hour(s)**"
  )


class AstrixBot(commands.Bot):

  def __init__(self):
    intents = discord.Intents.default()
    intents.message_content = True
    intents.members = True
    super().__init__(
        command_prefix=commands.when_mentioned_or(PREFIX),
        intents=intents,
        help_command=None,
        owner_id=OWNER_ID,
    )

  async def is_owner(self, user: discord.User) -> bool:
    if OWNER_ID is not None and user.id == OWNER_ID:
      return True
    return await super().is_owner(user)

  async def setup_hook(self):
    if os.path.exists("museum/cog.py"):
      try:
        await self.load_extension("museum.cog")
        print("[Extension] Loaded museum.cog")
      except Exception as e:
        print(f"[Extension Warning]: {e}")
    try:
      await self.tree.sync()
    except Exception as e:
      print(f"[Slash Sync Warning]: {e}")

  async def on_ready(self):
    print(f"[ASTRIX] Logged in as {self.user} (ID: {self.user.id})")
    try:
      await self.change_presence(
          activity=discord.Game(name="a help | Builds & Museum")
      )
    except Exception:
      pass


bot = AstrixBot()


async def _send_build_lookup(
    ctx_or_inter: commands.Context | discord.Interaction,
    game: str,
    character: str,
):
  match, candidates = find_build(character, game)
  g_tag = game.upper()

  if not character.strip():
    names = ", ".join(f"`{c['name']}`" for c in candidates) or "*No build cards found yet*"
    msg = f"🎮 **{g_tag} Build Cards:** {names}"
    if isinstance(ctx_or_inter, discord.Interaction):
      return await ctx_or_inter.response.send_message(msg)
    return await ctx_or_inter.send(msg)

  if not match:
    msg = f"❌ No **{g_tag}** build found matching `{character}`."
    if isinstance(ctx_or_inter, discord.Interaction):
      return await ctx_or_inter.response.send_message(msg)
    return await ctx_or_inter.send(msg)

  safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", match["filename"])
  file_obj = discord.File(match["path"], filename=safe_name)
  embed = discord.Embed(
      title=f"✨ {match['name'].title()} — {g_tag} Build",
      color=discord.Color.blurple(),
  )
  embed.set_image(url=f"attachment://{safe_name}")
  if len(candidates) > 1:
    embed.set_footer(
        text="Matches: " + ", ".join(c["name"] for c in candidates[:6])
    )

  if isinstance(ctx_or_inter, discord.Interaction):
    await ctx_or_inter.response.send_message(embed=embed, file=file_obj)
  else:
    await ctx_or_inter.send(embed=embed, file=file_obj)


for _g_code in GAME_FOLDERS:
  async def _make_prefix_cmd(ctx: commands.Context, *, character: str = "", _g=_g_code):
    await _send_build_lookup(ctx, _g, character)

  _make_prefix_cmd.__name__ = f"{_g_code}_build_cmd"
  bot.add_command(
      commands.Command(_make_prefix_cmd, name=_g_code, help=f"Lookup {_g_code.upper()} character build")
  )

  @bot.tree.command(name=_g_code, description=f"Lookup {_g_code.upper()} character build")
  @app_commands.describe(character="Character name")
  async def _slash_build(interaction: discord.Interaction, character: str = "", _g=_g_code):
    await _send_build_lookup(interaction, _g, character)


@bot.hybrid_command(name="build", description="Search character build across GI, HSR, WUWA, ZZZ, AE")
async def build_cmd(ctx: commands.Context, *, query: str = ""):
  if not query.strip():
    counts = {g.upper(): len(list_game_builds(g)) for g in GAME_FOLDERS}
    summary = " • ".join(f"**{k}**: {v}" for k, v in counts.items())
    return await ctx.send(f"🔍 **Build Cards Loaded:** {summary}\nUse `a <gi|hsr|wuwa|zzz|ae> <name>` or `a build <name>`.")

  match, candidates = find_build(query, None)
  if not match:
    return await ctx.send(f"❌ No build card found matching `{query}`.")
  await _send_build_lookup(ctx, match["game"], match["name"])


class ShopBuySelect(discord.ui.Select):

  def __init__(self, parent_view: "MuseumShopView"):
    self.parent_view = parent_view
    items = parent_view.get_category_items()
    options = [
        discord.SelectOption(
            label=f"{item['name']} ({item['cost']:,} Coins)"[:100],
            value=item["id"],
            description=f"ID: {item['id']} • {item['category'].upper()}"[:100],
            emoji=item["emoji"],
        )
        for item in items[:25]
    ]
    super().__init__(
        placeholder="🛒 Select a Pass, Buff, or Item to buy...",
        min_values=1,
        max_values=1,
        options=options,
        row=1,
    )

  async def callback(self, interaction: discord.Interaction):
    if interaction.user.id != self.parent_view.user_id:
      return await interaction.response.send_message(
          "This shop menu belongs to someone else.", ephemeral=True
      )
    msg = await process_shop_purchase(str(interaction.user.id), self.values[0])
    await interaction.response.send_message(msg, ephemeral=True)
    data = load_saves()
    self.parent_view.player = get_player(str(interaction.user.id), data)
    await interaction.message.edit(
        embed=self.parent_view.build_embed(), view=self.parent_view
    )


class MuseumShopView(discord.ui.View):
  TABS = [
      ("pass", "Passes", "🎟️"),
      ("buff", "Buffs", "🍀"),
      ("item", "Items", "🏮"),
  ]

  def __init__(self, user_id: int, player: dict):
    super().__init__(timeout=180)
    self.user_id = user_id
    self.player = player
    self.cat_key = "pass"
    self._rebuild_controls()

  def get_category_items(self) -> list[dict]:
    return [v for v in SHOP_ITEMS.values() if v["category"] == self.cat_key]

  def _rebuild_controls(self):
    self.clear_items()
    for key, label, emo in self.TABS:
      btn = discord.ui.Button(
          label=label,
          emoji=emo,
          style=(
              discord.ButtonStyle.primary
              if self.cat_key == key
              else discord.ButtonStyle.secondary
          ),
          row=0,
      )
      btn.callback = self._make_tab_cb(key)
      self.add_item(btn)
    self.add_item(ShopBuySelect(self))

  def _make_tab_cb(self, key: str):
    async def _cb(interaction: discord.Interaction):
      if interaction.user.id != self.user_id:
        return await interaction.response.send_message(
            "This shop menu belongs to someone else.", ephemeral=True
        )
      self.cat_key = key
      data = load_saves()
      self.player = get_player(str(self.user_id), data)
      self._rebuild_controls()
      await interaction.response.edit_message(
          embed=self.build_embed(), view=self
      )

    return _cb

  def build_embed(self) -> discord.Embed:
    owned = set(self.player.get("owned_items", []))
    toggles = self.player.get("item_toggles", {})
    cons = self.player.get("consumables", {})
    tab_title = dict((k, f"{emo} {lbl}") for k, lbl, emo in self.TABS)[
        self.cat_key
    ]

    lines = []
    for it in self.get_category_items():
      iid = it["id"]
      if it.get("consumable"):
        status = f"Owned: **{cons.get(iid, 0)}**"
      elif iid in owned:
        if it.get("toggleable"):
          status = "✅ Owned • " + (
              "`ON`" if toggles.get(iid, True) else "`OFF`"
          )
        else:
          status = "✅ Owned (Active)"
      else:
        status = f"💰 **{it['cost']:,} Coins**"
      lines.append(
          f"{it['emoji']} **{it['name']}** (`{iid}`) — {status}\n┗ {it['desc']}"
      )

    return discord.Embed(
        title=f"🛒 ASTRIX Museum Shop — {tab_title}",
        description=(
            f"Balance: **{self.player.get('coins', 0):,} Coins**\n"
            "Commands: `a shop buy <id>` • `a shop toggle <id>` • `a shop use"
            " <id>`"
        ),
        color=discord.Color.gold(),
    ).add_field(
        name="Available Offerings", value="\n".join(lines) or "*None*", inline=False
    )


async def process_shop_purchase(uid: str, item_id: str) -> str:
  key = item_id.strip().lower()
  if key not in SHOP_ITEMS:
    valid_ids = ", ".join(f"`{k}`" for k in SHOP_ITEMS)
    return f"❌ Unknown item `{item_id}`. Valid IDs: {valid_ids}."
  it = SHOP_ITEMS[key]
  data = load_saves()
  player = get_player(uid, data)
  player["started"] = True

  if player["coins"] < it["cost"]:
    return (
        f"❌ Need **{it['cost']:,} Coins** for **{it['name']}** (Balance:"
        f" **{player['coins']:,}**)."
    )

  if it.get("consumable"):
    player["coins"] -= it["cost"]
    player["consumables"][key] = player["consumables"].get(key, 0) + 1
    await save_data(data)
    return (
        f"🛍️ Purchased **1x {it['emoji']} {it['name']}**! Use with `a shop"
        f" use {key}`."
    )

  if key in player.get("owned_items", []):
    return f"ℹ️ You already own **{it['name']}**!"

  player["coins"] -= it["cost"]
  player.setdefault("owned_items", []).append(key)
  if it.get("toggleable"):
    player.setdefault("item_toggles", {})[key] = True
  if key == "auto_curate":
    auto_curate_displays(player)
  await save_data(data)
  return f"🎉 Purchased **{it['emoji']} {it['name']}**!"


class HelpMenuView(discord.ui.View):

  def __init__(self, author_id: int):
    super().__init__(timeout=180)
    self.author_id = author_id
    self.page = "overview"

  def build_embed(self) -> discord.Embed:
    if self.page == "characters":
      embed = discord.Embed(
          title="🔍 ASTRIX — Character Lookups & Build Guide",
          description=(
              "🎮 **Supported Games:** `GI` • `HSR` • `WUWA` • `ZZZ` • `AE`\n"
              "┗ Lookup build cards via `a <game> <character>` or `a build"
              " <character>`."
          ),
          color=discord.Color.blue(),
      )
      embed.add_field(
          name="🧭 Character & Build Commands",
          value=(
              "• `a gi <name>` / `/gi` — Genshin Impact build card\n"
              "• `a hsr <name>` / `/hsr` — Honkai: Star Rail build card\n"
              "• `a wuwa <name>` / `/wuwa` — Wuthering Waves build card\n"
              "• `a zzz <name>` / `/zzz` — Zenless Zone Zero build card\n"
              "• `a ae <name>` / `/ae` — Arknights: Endfield build card\n"
              "• `a build <name>` — Search across all supported games"
          ),
          inline=False,
      )
      return embed

    if self.page == "museum":
      embed = discord.Embed(
          title="🏛️ ASTRIX — Museum, Shop & Events Guide",
          description=(
              "🧩 **How the Game Works:**\n"
              "┗ Dispatch AFK expeditions with `a dig`, claim Coins, Geode"
              " stones & `1/3` fragments via `a claim`, restore `3/3` relics,"
              " and display them in your Museum (`a museum`).\n\n"
              "🛒 **Shop, Passes & Time-Savers:**\n"
              "┗ Buy **Auto Passes** (`auto_upgrade`, `auto_curate`), **AFK"
              " Radar** (`afk_radar` up to 36h), **Buffs** (`luck_charm`,"
              " `vault_ledger`), and **Items** (`fissure_beacon`,"
              " `celestial_frame`)."
          ),
          color=discord.Color.gold(),
      )
      embed.add_field(
          name="⛏️ Core Loop & Museum",
          value=(
              "• `a start` — Create profile & claim Starter Gift\n"
              "• `a dig` — Start an AFK expedition (24h default, 36h with"
              " Radar Pass)\n"
              "• `a claim` — Collect Coins, fragments & trigger Auto-Pass"
              " actions\n"
              "• `a museum` `[upgrade|max|auto]` — View Museum, upgrade 1 Lv or"
              " max, or auto-equip relics\n"
              "• `a inv` — View fragments & owned Passes/Items"
          ),
          inline=False,
      )
      embed.add_field(
          name="🛒 Shop, Gacha & Rewards",
          value=(
              "• `a shop` / `a shop buy <id>` / `a shop toggle <id>` / `a"
              " shop use fissure_beacon`\n"
              "• `a pull [1|5]` — Open Supply Crates (Epic+ pity at 15)\n"
              "• `a event` • `a bal` • `a daily` • `a vote`"
          ),
          inline=False,
      )
      return embed

    if self.page == "owner":
      embed = discord.Embed(
          title="🔒 ASTRIX — Owner Panel",
          description=(
              "⚠️ **Bot Owner Only** — Administrative & testing controls for"
              " `bot.py` & `museum.cog`."
          ),
          color=discord.Color.red(),
      )
      embed.add_field(
          name="🛠️ Owner & Admin Commands",
          value=(
              "• `a owner` — Open this Owner Panel & check owner ID status\n"
              "• `a reload [ext]` — Reload extension (default `museum.cog`)\n"
              "• `a admin_unlock_all [@user]` • `a admin_event <mult>"
              " <hours> [name]`\n"
              "• `a admin_give [@user] <coins> [item]` • `a admin_skip` • `a"
              " admin_reset [@user]`"
          ),
          inline=False,
      )
      return embed

    embed = discord.Embed(
        title="✨ ASTRIX Command Center",
        description=(
            "📌 **Prefix:** `a ` (also supports `/` slash commands where"
            " enabled)\n"
            "┗ Use the buttons below or run `a help"
            " <characters|museum|owner>`."
        ),
        color=discord.Color.blurple(),
    )
    embed.add_field(
        name="🧭 Quick Command Map",
        value=(
            "• **Character Builds:** `a gi` • `a hsr` • `a wuwa` • `a zzz`"
            " • `a ae` • `a build`\n"
            "• **Museum & Shop:** `a start` • `a dig` • `a claim` • `a"
            " museum` • `a shop` • `a inv`\n"
            "• **Gacha & Rewards:** `a pull` • `a event` • `a bal` • `a"
            " daily` • `a vote`\n"
            "• **Utility & Owner:** `a ping` • `a owner` • `a reload`"
        ),
        inline=False,
    )
    return embed

  @discord.ui.button(
      label="Overview", emoji="📋", style=discord.ButtonStyle.primary, row=0
  )
  async def overview_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if interaction.user.id != self.author_id:
      return await interaction.response.send_message(
          "This help menu belongs to someone else.", ephemeral=True
      )
    self.page = "overview"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Character Lookups",
      emoji="🔍",
      style=discord.ButtonStyle.secondary,
      row=0,
  )
  async def characters_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if interaction.user.id != self.author_id:
      return await interaction.response.send_message(
          "This help menu belongs to someone else.", ephemeral=True
      )
    self.page = "characters"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Museum & Events",
      emoji="🏛️",
      style=discord.ButtonStyle.success,
      row=0,
  )
  async def museum_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if interaction.user.id != self.author_id:
      return await interaction.response.send_message(
          "This help menu belongs to someone else.", ephemeral=True
      )
    self.page = "museum"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Owner Panel", emoji="🔒", style=discord.ButtonStyle.danger, row=1
  )
  async def owner_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if interaction.user.id != self.author_id:
      return await interaction.response.send_message(
          "This help menu belongs to someone else.", ephemeral=True
      )
    self.page = "owner"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)


@bot.hybrid_command(
    name="help",
    aliases=["h"],
    description="Show ASTRIX commands, character lookups, museum & owner panel",
)
async def help_cmd(ctx: commands.Context, section: str = ""):
  view = HelpMenuView(ctx.author.id)
  sec = section.strip().lower()
  if sec in (
      "char",
      "chars",
      "character",
      "characters",
      "lookup",
      "lookups",
      "build",
      "builds",
  ):
    view.page = "characters"
  elif sec in ("museum", "shop", "game", "pass", "passes", "event", "events"):
    view.page = "museum"
  elif sec in ("owner", "admin", "panel"):
    view.page = "owner"
  await ctx.send(embed=view.build_embed(), view=view)


@bot.hybrid_command(name="owner", description="Show Owner Panel & owner status")
async def owner_cmd(ctx: commands.Context):
  is_own = await bot.is_owner(ctx.author)
  view = HelpMenuView(ctx.author.id)
  view.page = "owner"
  status_txt = (
      "✅ Recognized as Bot Owner"
      if is_own
      else (
          f"🔒 Not recognized as Bot Owner (Your ID: `{ctx.author.id}`,"
          f" Configured `BOT_OWNER_ID`: `{OWNER_ID or 'Not set'}`)"
      )
  )
  embed = view.build_embed()
  embed.description = f"{status_txt}\n\n{embed.description}"
  await ctx.send(embed=embed, view=view)


@bot.hybrid_command(
    name="shop",
    description="Browse Passes, Buffs & Items or buy/toggle/use them",
)
async def shop_cmd(
    ctx: commands.Context, action: str = "", *, item_id: str = ""
):
  data = load_saves()
  player = get_player(str(ctx.author.id), data)
  act = action.strip().lower()
  target_id = item_id.strip().lower()

  if act and act not in ("buy", "toggle", "use") and act in SHOP_ITEMS:
    target_id = act
    act = "buy"

  if act == "buy":
    if not target_id:
      valid_ids = ", ".join(f"`{k}`" for k in SHOP_ITEMS)
      return await ctx.send(
          f"❌ Specify an item ID: `a shop buy <id>` ({valid_ids})."
      )
    return await ctx.send(
        await process_shop_purchase(str(ctx.author.id), target_id)
    )

  if act == "toggle":
    toggleables = [k for k, v in SHOP_ITEMS.items() if v.get("toggleable")]
    if target_id not in SHOP_ITEMS or not SHOP_ITEMS[target_id].get(
        "toggleable"
    ):
      opts = ", ".join(f"`{k}`" for k in toggleables)
      return await ctx.send(
          f"❌ That item cannot be toggled. Valid toggles: {opts}."
      )
    if target_id not in player.get("owned_items", []):
      return await ctx.send(
          f"❌ You don't own **{SHOP_ITEMS[target_id]['name']}** yet! Buy with"
          f" `a shop buy {target_id}`."
      )
    cur = player.get("item_toggles", {}).get(target_id, True)
    player.setdefault("item_toggles", {})[target_id] = not cur
    if target_id == "auto_curate" and not cur:
      auto_curate_displays(player)
    await save_data(data)
    return await ctx.send(
        f"🔁 Toggled **{SHOP_ITEMS[target_id]['name']}** ->"
        f" **`{'ON' if not cur else 'OFF'}`**."
    )

  if act == "use":
    if target_id == "fissure_beacon":
      cnt = player.get("consumables", {}).get("fissure_beacon", 0)
      if cnt <= 0:
        return await ctx.send(
            "❌ You have no **Fissure Beacon**! Buy with `a shop buy"
            " fissure_beacon`."
        )
      player["consumables"]["fissure_beacon"] = cnt - 1
      await save_data(data)
      ev_msg = await set_global_event(
          2.0, 2.0, f"{ctx.author.display_name}'s Geode Fissure"
      )
      return await ctx.send(
          f"🏮 Ignited **Fissure Beacon**! ({cnt - 1} left)\n{ev_msg}"
      )
    return await ctx.send(
        "❌ No usable action for that item. Try `a shop use fissure_beacon`."
    )

  view = MuseumShopView(ctx.author.id, player)
  await ctx.send(embed=view.build_embed(), view=view)


@bot.hybrid_command(
    name="start", description="Create your Museum profile & claim Starter Gift"
)
async def start_cmd(ctx: commands.Context):
  data = load_saves()
  player = get_player(str(ctx.author.id), data)
  if player["started"]:
    return await ctx.send(
        "🏛️ Your Museum is already active! Try `a dig`, `a museum`, `a shop`,"
        " or `a pull`."
    )
  player["started"] = True
  await save_data(data)
  await ctx.send(
      "🏛️ **Welcome to the Multiverse Museum!** Claimed **500 Coins** & **1x"
      " 🪨 Rough Geode Stone**."
  )


@bot.hybrid_command(name="dig", description="Start an AFK excavation expedition")
async def dig_cmd(ctx: commands.Context):
  data = load_saves()
  player = get_player(str(ctx.author.id), data)
  player["started"] = True
  if player.get("expedition_end"):
    return await ctx.send(
        "⛏️ Your expedition team is already digging! Use `a claim` to collect"
        " rewards."
    )
  player["expedition_end"] = datetime.now().isoformat()
  await save_data(data)
  cap_hrs = 36 if has_active_item(player, "afk_radar") else 24
  await ctx.send(
      "⛏️ **Expedition Dispatched!** Your crew is excavating the Multiverse"
      f" (AFK cap: **{cap_hrs}h**). Run `a claim` anytime!"
  )


@bot.hybrid_command(
    name="claim",
    description="Collect Coins, fragments & trigger Auto-Pass upgrades",
)
async def claim_cmd(ctx: commands.Context):
  data = load_saves()
  player = get_player(str(ctx.author.id), data)
  start_str = player.get("expedition_end")
  if not start_str:
    return await ctx.send("❌ No active expedition! Run `a dig` first.")

  has_radar = has_active_item(player, "afk_radar")
  has_ledger = has_active_item(player, "vault_ledger")
  ev = get_active_event(data)

  max_hrs = 36.0 if has_radar else 24.0
  elapsed_hrs = min(
      max_hrs,
      max(
          0.05,
          (datetime.now() - datetime.fromisoformat(start_str)).total_seconds()
          / 3600,
      ),
  )
  player["expedition_end"] = None

  income_mult = (
      (1.20 if has_radar else 1.0)
      * (1.20 if has_ledger else 1.0)
      * (ev["multiplier"] if ev else 1.0)
  )
  dup_coins = 225 if has_ledger else 75
  coins_earned = int((120 + elapsed_hrs * 80 * player["dig_lv"]) * income_mult)
  player["coins"] += coins_earned

  drops = max(1, min(6, int(elapsed_hrs // 2) + 1))
  lines = []
  unlocked_any = False
  for _ in range(drops):
    r_name, r_game, r_tier, r_emo, _ = random.choice(SAMPLE_RELICS)
    if r_name in player["completed"]:
      player["coins"] += dup_coins
      lines.append(f"• {r_emo} Duplicate **{r_name}** (+{dup_coins} Coins)")
    else:
      cur = player["fragments"].get(r_name, 0) + 1
      if cur >= 3:
        player["fragments"].pop(r_name, None)
        player["completed"].append(r_name)
        unlocked_any = True
        lines.append(
            f"• {r_emo} ✨ **RESTORED:** **{r_name}** `[{r_game}]` (3/3)!"
        )
      else:
        player["fragments"][r_name] = cur
        lines.append(f"• {r_emo} 🧩 **{r_name}** (`{cur}/3`)")

  if unlocked_any:
    auto_curate_displays(player)

  auto_logs = run_auto_upgrade(player)
  await save_data(data)

  embed = discord.Embed(
      title="⛏️ Expedition Rewards Claimed",
      description=(
          f"Duration: **{elapsed_hrs:.1f}h** • Earned: **+{coins_earned:,}"
          " Coins**"
      ),
      color=discord.Color.green(),
  ).add_field(
      name="📦 Excavated Relics", value="\n".join(lines) or "*None*", inline=False
  )
  if auto_logs:
    embed.add_field(
        name="⚙️ Auto-Pass Actions", value="\n".join(auto_logs), inline=False
    )
  await ctx.send(embed=embed)


@bot.hybrid_command(
    name="museum",
    description="View your Museum, upgrade (1 Lv or max), or auto-equip relics",
)
async def museum_cmd(ctx: commands.Context, action: str = ""):
  data = load_saves()
  player = get_player(str(ctx.author.id), data)
  act = action.strip().lower()

  if act in ("upgrade", "max"):
    if act == "max":
      ups = 0
      spent = 0
      while (
          player["coins"] >= player["museum_lv"] * 1000
          and player["museum_lv"] < 100
      ):
        c = player["museum_lv"] * 1000
        player["coins"] -= c
        spent += c
        player["museum_lv"] += 1
        ups += 1
      if ups == 0:
        need = player["museum_lv"] * 1000
        return await ctx.send(
            f"❌ Not enough Coins to upgrade (Need **{need:,}**, Balance:"
            f" **{player['coins']:,}**)."
        )
      auto_curate_displays(player)
      await save_data(data)
      return await ctx.send(
          f"🏛️ Bulk-upgraded Museum **+{ups} Lv** to"
          f" **Lv.{player['museum_lv']}** (Spent **{spent:,} Coins**)! Max"
          f" slots: **{player['museum_lv'] + 2}**."
      )

    cost = player["museum_lv"] * 1000
    if player["coins"] < cost:
      return await ctx.send(
          f"❌ Upgrade requires **{cost:,} Coins** (Balance:"
          f" **{player['coins']:,}**)."
      )
    player["coins"] -= cost
    player["museum_lv"] += 1
    auto_curate_displays(player)
    await save_data(data)
    return await ctx.send(
        f"🏛️ Upgraded Museum to **Lv.{player['museum_lv']}**! Max display"
        f" slots: **{player['museum_lv'] + 2}**."
    )

  if act in ("auto", "optimize"):
    max_slots = player["museum_lv"] + 2
    player["displayed"] = list(reversed(player["completed"]))[:max_slots]
    await save_data(data)
    return await ctx.send(
        f"✨ Auto-equipped your top **{len(player['displayed'])}** relics"
        " onto Museum pedestals!"
    )

  max_slots = player["museum_lv"] + 2
  if not player["displayed"] and player["completed"]:
    player["displayed"] = player["completed"][:max_slots]

  has_frame = has_active_item(player, "celestial_frame")
  disp_lines = [f"• **{name}**" for name in player["displayed"]]
  embed = discord.Embed(
      title=(
          f"🏛️ {'✨ Astral Frame • ' if has_frame else ''}"
          f"{ctx.author.display_name}'s Multiverse Museum"
          f" (Lv.{player['museum_lv']})"
      ),
      description=(
          f"💰 Coins: **{player['coins']:,}** • Unlocked Relics:"
          f" **{len(player['completed'])}**\nCommands: `a museum upgrade` •"
          " `a museum max` • `a museum auto`"
      ),
      color=discord.Color.gold() if has_frame else discord.Color.teal(),
  ).add_field(
      name=f"🖼️ Displayed Relics ({len(player['displayed'])}/{max_slots})",
      value="\n".join(disp_lines) or "*No relics displayed yet.*",
      inline=False,
  )
  await ctx.send(embed=embed)


@bot.hybrid_command(
    name="pull",
    description="Open Supply Crates (250 Coins/pull, Epic+ pity at 15)",
)
async def pull_cmd(ctx: commands.Context, count: int = 1):
  count = 5 if count >= 5 else 1
  cost = count * 250
  data = load_saves()
  player = get_player(str(ctx.author.id), data)
  if player["coins"] < cost:
    return await ctx.send(
        f"❌ Need **{cost:,} Coins** for {count}x pull (Balance:"
        f" **{player['coins']:,}**)."
    )

  player["coins"] -= cost
  has_ledger = has_active_item(player, "vault_ledger")
  dup_coins = 250 if has_ledger else 100

  results = []
  unlocked_any = False
  for _ in range(count):
    player["pity"] = player.get("pity", 0) + 1
    pity_hit = player["pity"] >= 15
    if pity_hit:
      player["pity"] = 0
      pool = [x for x in SAMPLE_RELICS if x[2] in ("Epic", "Legendary", "Mythic")]
      r_name, r_game, r_tier, r_emo, _ = random.choice(pool)
    else:
      r_name, r_game, r_tier, r_emo, _ = random.choice(SAMPLE_RELICS)
      if r_tier in ("Epic", "Legendary", "Mythic"):
        player["pity"] = 0

    if r_name in player["completed"]:
      player["coins"] += dup_coins
      results.append(f"{r_emo} **{r_name}** (Duplicate -> +{dup_coins} Coins)")
    else:
      cur = player["fragments"].get(r_name, 0) + 1
      if cur >= 3:
        player["fragments"].pop(r_name, None)
        player["completed"].append(r_name)
        unlocked_any = True
        results.append(f"{r_emo} ✨ **UNLOCKED: {r_name}** (3/3)!")
      else:
        player["fragments"][r_name] = cur
        results.append(f"{r_emo} **{r_name}** (`{cur}/3`)")

  if unlocked_any:
    auto_curate_displays(player)
  await save_data(data)
  embed = discord.Embed(
      title=f"📦 Astral Supply Crate x{count}",
      description=f"Pity Counter: **{player['pity']}/15**",
      color=discord.Color.purple(),
  ).add_field(name="🎲 Pull Results", value="\n".join(results), inline=False)
  await ctx.send(embed=embed)


@bot.hybrid_command(name="inv", aliases=["inventory"], description="View inventory")
async def inv_cmd(ctx: commands.Context):
  data = load_saves()
  player = get_player(str(ctx.author.id), data)
  cons = player.get("consumables", {})
  perms = player.get("owned_items", [])
  embed = discord.Embed(
      title=f"🎒 {ctx.author.display_name}'s Inventory",
      description=(
          f"💰 Coins: **{player['coins']:,}** • Passes/Buffs:"
          f" **{len(perms)}** • Fissure Beacons:"
          f" **{cons.get('fissure_beacon', 0)}**"
      ),
      color=discord.Color.gold(),
  ).add_field(
      name=f"🏺 Unlocked Relics ({len(player['completed'])})",
      value=", ".join(player["completed"][:20]) or "*None*",
      inline=False,
  )
  await ctx.send(embed=embed)


@bot.hybrid_command(name="bal", aliases=["balance"], description="Check balance")
async def bal_cmd(ctx: commands.Context):
  data = load_saves()
  player = get_player(str(ctx.author.id), data)
  await ctx.send(
      f"💰 **{ctx.author.display_name}'s Balance:** **{player['coins']:,}"
      f" Coins** | Streak: **{player.get('streak', 0)}d**"
  )


@bot.hybrid_command(name="daily", description="Claim daily Coins & streak")
async def daily_cmd(ctx: commands.Context):
  data = load_saves()
  player = get_player(str(ctx.author.id), data)
  today = datetime.now().date().isoformat()
  if player.get("last_daily") == today:
    return await ctx.send(
        "⏳ You already claimed today's Daily reward! Come back tomorrow."
    )
  player["last_daily"] = today
  player["streak"] = player.get("streak", 0) + 1
  reward = 300 + player["streak"] * 50
  player["coins"] += reward
  await save_data(data)
  await ctx.send(
      f"📅 **Daily Check-In (Streak: {player['streak']} days)!** Claimed"
      f" **+{reward:,} Coins**."
  )


@bot.hybrid_command(name="vote", description="Vote for ASTRIX & claim reward")
async def vote_cmd(ctx: commands.Context):
  data = load_saves()
  player = get_player(str(ctx.author.id), data)
  now = datetime.now()
  last_v = player.get("last_vote")
  if last_v and (now - datetime.fromisoformat(last_v)).total_seconds() < 43200:
    rem_h = (
        int(
            (43200 - (now - datetime.fromisoformat(last_v)).total_seconds())
            // 3600
        )
        + 1
    )
    return await ctx.send(
        f"🗳️ Vote link: {VOTE_URL}\n⏳ Next vote reward in **~{rem_h}h**."
    )
  player["last_vote"] = now.isoformat()
  player["coins"] += 400
  await save_data(data)
  await ctx.send(
      f"🗳️ Thank you for voting at {VOTE_URL}! Claimed **+400 Coins**."
  )


@bot.hybrid_command(name="event", description="Check active Global Event")
async def event_cmd(ctx: commands.Context):
  data = load_saves()
  ev = get_active_event(data)
  if not ev:
    return await ctx.send(
        "💤 No active Global Event right now. Trigger one with `a shop use"
        " fissure_beacon`!"
    )
  await ctx.send(
      f"🌋 **ACTIVE EVENT: `{ev['name']}`** (`x{ev['multiplier']:.2f}`"
      f" multiplier)\n⏳ Time Remaining: **{ev['time_left']}**"
  )


@bot.hybrid_command(name="ping", description="Check ASTRIX response latency")
async def ping_cmd(ctx: commands.Context):
  await ctx.send(f"🏓 Pong! Latency: **`{round(bot.latency * 1000)}ms`**")


@bot.command(name="admin_unlock_all", hidden=True)
@commands.is_owner()
async def admin_unlock_all_cmd(
    ctx: commands.Context, user: discord.Member = None
):
  target = user or ctx.author
  cog = bot.get_cog("MuseumGame")
  if cog and hasattr(cog, "grant_full_unlock"):
    msg = await cog.grant_full_unlock(str(target.id))
    return await ctx.send(f"Target: {target.mention}\n{msg}", delete_after=15)

  data = load_saves()
  player = get_player(str(target.id), data)
  player["started"] = True
  player["coins"] += 999999
  player["museum_lv"] = max(player["museum_lv"], 20)
  player["dig_lv"] = max(player["dig_lv"], 20)
  player["fragments"] = {}
  player["completed"] = [x[0] for x in SAMPLE_RELICS]
  player["owned_items"] = [
      k for k, v in SHOP_ITEMS.items() if not v.get("consumable")
  ]
  player["item_toggles"] = {k: True for k in player["owned_items"]}
  player["consumables"] = {
      k: 10 for k, v in SHOP_ITEMS.items() if v.get("consumable")
  }
  max_slots = player["museum_lv"] + 2
  player["displayed"] = player["completed"][:max_slots]
  await save_data(data)
  await ctx.send(
      f"👑 Full-unlocked Museum data for {target.mention}!", delete_after=15
  )


@bot.command(name="admin_event", hidden=True)
@commands.is_owner()
async def admin_event_cmd(
    ctx: commands.Context,
    multiplier: float = 2.0,
    hours: float = 24.0,
    *,
    name: str = "Multiverse Fever",
):
  msg = await set_global_event(multiplier, hours, name)
  await ctx.send(msg)


@bot.command(name="admin_give", hidden=True)
@commands.is_owner()
async def admin_give_cmd(
    ctx: commands.Context,
    user: discord.Member,
    coins: int = 0,
    *,
    item: str = "",
):
  data = load_saves()
  player = get_player(str(user.id), data)
  player["started"] = True
  player["coins"] += coins
  extra = ""
  key = item.strip().lower()
  if key in SHOP_ITEMS:
    if SHOP_ITEMS[key].get("consumable"):
      player["consumables"][key] = player["consumables"].get(key, 0) + 3
      extra = f" + **3x {SHOP_ITEMS[key]['name']}**"
    elif key not in player["owned_items"]:
      player["owned_items"].append(key)
      extra = f" + **{SHOP_ITEMS[key]['name']}**"
  elif item:
    match = next(
        (x[0] for x in SAMPLE_RELICS if item.lower() in x[0].lower()), None
    )
    if match and match not in player["completed"]:
      player["completed"].append(match)
      extra = f" + **{match}**"
  await save_data(data)
  await ctx.send(
      f"✅ Granted **+{coins:,} Coins**{extra} to {user.mention}.",
      delete_after=15,
  )


@bot.command(name="admin_skip", hidden=True)
@commands.is_owner()
async def admin_skip_cmd(ctx: commands.Context):
  data = load_saves()
  player = get_player(str(ctx.author.id), data)
  past_iso = (datetime.now() - timedelta(hours=36)).isoformat()
  player["expedition_end"] = past_iso
  player["dig_start"] = past_iso
  await save_data(data)
  await ctx.send(
      "⏩ Fast-forwarded your expedition to 36.0h! Run `a claim`.",
      delete_after=10,
  )


@bot.command(name="admin_reset", hidden=True)
@commands.is_owner()
async def admin_reset_cmd(ctx: commands.Context, user: discord.Member):
  data = load_saves()
  if str(user.id) in data:
    del data[str(user.id)]
    await save_data(data)
  await ctx.send(f"🗑️ Reset Museum data for {user.mention}.", delete_after=10)


@bot.command(name="reload", hidden=True)
@commands.is_owner()
async def reload_cmd(ctx: commands.Context, ext: str = "museum.cog"):
  try:
    await bot.reload_extension(ext)
    await ctx.send(f"♻️ Reloaded **`{ext}`** successfully.")
  except Exception as e:
    await ctx.send(f"❌ Failed to reload **`{ext}`**: `{e}`")


@bot.event
async def on_command_error(ctx: commands.Context, error: commands.CommandError):
  if isinstance(error, commands.CommandNotFound):
    return
  if isinstance(error, commands.NotOwner):
    return await ctx.send("❌ Only the bot owner can use this command.")
  if isinstance(error, commands.MissingRequiredArgument):
    return await ctx.send(
        f"❌ Missing argument `{error.param.name}`. Check `a help museum`."
    )
  if isinstance(error, commands.BadArgument):
    return await ctx.send("❌ Invalid argument type. Check `a help museum`.")
  print(f"[Command Error in {ctx.command}]: {error}")


async def _health_handler(request: web.Request) -> web.Response:
  return web.Response(text="OK")


async def start_web_server():
  app = web.Application()
  app.router.add_get("/", _health_handler)
  app.router.add_get("/health", _health_handler)
  runner = web.AppRunner(app)
  await runner.setup()
  site = web.TCPSite(runner, "0.0.0.0", PORT)
  await site.start()
  print(f"[Web Server] Listening on port {PORT}")


async def main():
  if not TOKEN:
    raise RuntimeError(
        "Missing DISCORD_TOKEN or BOT_TOKEN in environment variables."
    )
  await start_web_server()
  async with bot:
    await bot.start(TOKEN)


if __name__ == "__main__":
  asyncio.run(main())
