import base64
from datetime import datetime, timedelta
import glob
import json
import os
import random
import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

VOTE_URL = os.getenv("BOT_VOTE_URL", "https://top.gg/")

KNOWN_CHAR_DATA = {
    # --- HONKAI: STAR RAIL ---
    "acheron": (
        "Acheron",
        ["Along the Passing Shore", "Good Night and Sleep Well"],
        [
            "Pioneer Diver of Dead Waters",
            "Izumo Gensei and Takama Divine Realm",
        ],
    ),
    "aglaea": (
        "Aglaea",
        ["Time Woven Into Gold", "Sweat Now, Cry Less"],
        [
            "Hero of Triumphant Song",
            "The Wondrous BananAmusement Park",
        ],
    ),
    "aha": (
        "Aeon ★ Aha",
        ['Upon the First Echo of "Aha"', "Mushy Shroomy's Adventures"],
        ["Dreamlit Actor", "God's Moment of Joy"],
    ),
    "anaxa": (
        "Anaxa",
        ["Life Should Be Cast to Flames", "Eternal Calculus"],
        ["Scholar Lost in Erudition", "Rutilant Arena"],
    ),
    "archer": (
        "Archer",
        ["The Hell Where Ideals Burn", "The Finale of a Lie"],
        ["Genius of Brilliant Stars", "Rutilant Arena"],
    ),
    "argenti": (
        "Argenti",
        ["An Instant Before A Gaze", "Today Is Another Peaceful Day"],
        ["Scholar Lost in Erudition", "Sigonia, the Unclaimed Desolation"],
    ),
    "ashveil": (
        "Ashveil",
        ["The Finale of a Lie", "Baptism of Pure Thought"],
        ["The Ashblazing Grand Duke", "Duran, Dynasty of Running Wolves"],
    ),
    "aventurine": (
        "Aventurine",
        ["Inherently Unjust Destiny", "Moment of Victory"],
        ["Self-Enshrouded Recluse", "Broken Keel"],
    ),
    "blackswan": (
        "Black Swan",
        ["Reforged Remembrance", "Eyes of the Prey"],
        ["Prisoner in Deep Confinement", "Revelry by the Sea"],
    ),
    "blade": (
        "Blade",
        ["Flame of Blood, Blaze My Path", "The Unreachable Side"],
        ["Longevous Disciple", "Bone Collection's Serene Demesne"],
    ),
    "boothill": (
        "Boothill",
        ["Sailing Towards A Second Life", "Shadowed by Night"],
        ["Iron Cavalry Against the Scourge", "Talia: Kingdom of Banditry"],
    ),
    "bronya": (
        "Bronya",
        ["A Grounded Ascent", "But the Battle Isn't Over"],
        ["Sacerdos' Relived Ordeal", "Broken Keel"],
    ),
    "castorice": (
        "Castorice",
        ["Make Farewells More Beautiful", "Sweat Now, Cry Less"],
        ["Poet of Mourning Collapse", "Bone Collection's Serene Demesne"],
    ),
    "cerydra": (
        "Cerydra",
        ["Epoch Etched in Golden Blood", "Dance! Dance! Dance!"],
        ["Sacerdos' Relived Ordeal", "Lushaka, the Sunken Seas"],
    ),
    "cipher": (
        "Cipher",
        ["Lies Dance on the Breeze", "Resolution Shines As Pearls of Sweat"],
        ["Pioneer Diver of Dead Waters", "Lushaka, the Sunken Seas"],
    ),
    "cyrene": (
        "Cyrene",
        ["This Love, Forever", "Victory In a Blink"],
        ["World-Remaking Deliverer", "Amphoreus, The Eternal Land"],
    ),
    "danhengil": (
        "Dan Heng • Imbibitor Lunae",
        ["Brighter Than the Sun", "On the Fall of an Aeon"],
        ["Scholar Lost in Erudition", "Rutilant Arena"],
    ),
    "danhengpt": (
        "Dan Heng • Permansor Terrae",
        ["Though Worlds Apart", "Texture of Memories"],
        ["Self-Enshrouded Recluse", "Lushaka, the Sunken Seas"],
    ),
    "elation": (
        "Trailblazer (Elation)",
        ["When She Decided to See", "Tomorrow, Together"],
        ["Dreamlit Actor", "Punklorde Stage Zero"],
    ),
    "evan": (
        "Evanescia",
        ["Until the Flowers Bloom Again", "Elation Brimming With Blessings"],
        ["Ever-Glorious Magical Girl", "Punklorde Stage Zero"],
    ),
    "evernight": (
        "Evernight",
        ["To Evernight's Stars", "Memory's Curtain Never Falls"],
        ["World-Remaking Deliverer", "Bone Collection's Serene Demesne"],
    ),
    "feixiao": (
        "Feixiao",
        ["I Venture Forth to Hunt", "Cruising in the Stellar Sea"],
        ["The Wind-Soaring Valorous", "Duran, Dynasty of Running Wolves"],
    ),
    "firefly": (
        "Firefly",
        ["Whereabouts Should Dreams Rest", "On the Fall of an Aeon"],
        [
            "Iron Cavalry Against the Scourge",
            "Forge of the Kalpagni Lantern",
        ],
    ),
    "fugue": (
        "Fugue",
        ["Long Road Leads Home", "Resolution Shines As Pearls of Sweat"],
        [
            "Iron Cavalry Against the Scourge",
            "Forge of the Kalpagni Lantern",
        ],
    ),
    "fuxuan": (
        "Fu Xuan",
        ["She Already Shut Her Eyes", "Texture of Memories"],
        ["Longevous Disciple", "Broken Keel"],
    ),
    "gilamesh": (
        "Gilgamesh",
        ["I Am As You Behold", "A Thankless Coronation"],
        ["Scholar Lost in Erudition", "Inert Salsotto"],
    ),
    "harmony": (
        "Trailblazer (Harmony)",
        ["Past Self in Mirror", "Memories of the Past"],
        [
            "Watchmaker, Master of Dream Machinations",
            "Talia: Kingdom of Banditry",
        ],
    ),
    "himeko": (
        "Himeko",
        ["Before Dawn", "Night on the Milky Way"],
        ["The Ashblazing Grand Duke", "Sigonia, the Unclaimed Desolation"],
    ),
    "himekonova": (
        "Himeko • Nova",
        ["A Star That Lights the Night", "Into the Unreachable Veil"],
        ["Scholar Lost in Erudition", "Rutilant Arena"],
    ),
    "huohuo": (
        "Huohuo",
        ["Night of Fright", "Shared Feeling"],
        ["Warrior Goddess of Sun and Thunder", "Lushaka, the Sunken Seas"],
    ),
    "hyacine": (
        "Hyacine",
        ["Long May Rainbows Adorn the Sky", "Memory's Curtain Never Falls"],
        [
            "Warrior Goddess of Sun and Thunder",
            "Giant Tree of Rapt Brooding",
        ],
    ),
    "hysilens": (
        "Hysilens",
        ["Why Does the Ocean Sing", "Reforged Remembrance"],
        ["Prisoner in Deep Confinement", "Revelry by the Sea"],
    ),
    "jade": (
        "Jade",
        ["Yet Hope Is Priceless", "Eternal Calculus"],
        ["The Ashblazing Grand Duke", "Sigonia, the Unclaimed Desolation"],
    ),
    "jiaoqiu-hsr": (
        "Jiaoqiu",
        ["Those Many Springs", "Eyes of the Prey"],
        ["Prisoner in Deep Confinement", "Lushaka, the Sunken Seas"],
    ),
    "jingliu": (
        "Jingliu",
        ["I Shall Be My Own Sword", "Flame of Blood, Blaze My Path"],
        ["Scholar Lost in Erudition", "Bone Collection's Serene Demesne"],
    ),
    "jingyuan": (
        "Jing Yuan",
        ["Before Dawn", "Today Is Another Peaceful Day"],
        [
            "The Ashblazing Grand Duke",
            "The Wondrous BananAmusement Park",
        ],
    ),
    "kafka": (
        "Kafka",
        ["Why Does the Ocean Sing", "Patience Is All You Need"],
        ["Prisoner in Deep Confinement", "Revelry by the Sea"],
    ),
    "lingsha": (
        "Lingsha",
        ["Scent Alone Stays True", "What Is Real?"],
        [
            "Iron Cavalry Against the Scourge",
            "Forge of the Kalpagni Lantern",
        ],
    ),
    "luocha": (
        "Luocha",
        ["Echoes of the Coffin", "Multiplication"],
        [
            "Warrior Goddess of Sun and Thunder",
            "Giant Tree of Rapt Brooding",
        ],
    ),
    "mblade": (
        "Mortenax Blade",
        ["Reforged in Hellfire", "Lies Dance on the Breeze"],
        ["Pioneer Diver of Dead Waters", "Duran, Dynasty of Running Wolves"],
    ),
    "mydei": (
        "Mydei",
        ["Flame of Blood, Blaze My Path", "Ninja Record: Sound Hunt"],
        ["Scholar Lost in Erudition", "Bone Collection's Serene Demesne"],
    ),
    "pearl": (
        "Pearl",
        ["Colors for Tomorrow", "When She Decided to See"],
        ["Dreamlit Actor", "Broken Keel"],
    ),
    "phainon": (
        "Phainon",
        ["Thus Burns the Dawn", "On the Fall of an Aeon"],
        ["Wavestrider Captain", "Arcadia of Woven Dreams"],
    ),
    "rappa": (
        "Rappa",
        [
            "Ninjutsu Inscription: Dazzling Evilbreaker",
            "After the Charmony Fall",
        ],
        ["Iron Cavalry Against the Scourge", "Talia: Kingdom of Banditry"],
    ),
    "remembrance": (
        "Trailblazer (Remembrance)",
        ["This Love, Forever", "Victory In a Blink"],
        ["Sacerdos' Relived Ordeal", "Amphoreus, The Eternal Land"],
    ),
    "rin": (
        "Rin Tohsaka",
        ["Flickering Stars", "Into the Unreachable Veil"],
        ["Genius of Brilliant Stars", "Rutilant Arena"],
    ),
    "robin": (
        "Robin",
        ["Flowing Nightglow", "For Tomorrow's Journey"],
        ["Musketeer of Wild Wheat", "Lushaka, the Sunken Seas"],
    ),
    "robinsummer": (
        "Robin • Summeretto",
        ["Rise and Sing", "Long May Rainbows Adorn the Sky"],
        ["Sacerdos' Relived Ordeal", "Amphoreus, The Eternal Land"],
    ),
    "ruanmei": (
        "Ruan Mei",
        ["Past Self in Mirror", "Memories of the Past"],
        [
            "Watchmaker, Master of Dream Machinations",
            "Subspace ASC Center",
        ],
    ),
    "saber": (
        "Saber",
        ["A Thankless Coronation", "I Am As You Behold"],
        ["Wavestrider Captain", "Rutilant Arena"],
    ),
    "seele": (
        "Seele",
        ["In the Night", "Cruising in the Stellar Sea"],
        ["Genius of Brilliant Stars", "Rutilant Arena"],
    ),
    "silverwolf": (
        "Silver Wolf",
        ["Lies Dance on the Breeze", "Incessant Rain"],
        ["Eagle of Twilight Line", "Lushaka, the Sunken Seas"],
    ),
    "sparkle": (
        "Sparkle",
        ["Earthly Escapade", "Dance! Dance! Dance!"],
        ["Sacerdos' Relived Ordeal", "Lushaka, the Sunken Seas"],
    ),
    "sparxie": (
        "Sparxie",
        ["Dazzled by a Flowery World", "Today's Good Luck"],
        ["Ever-Glorious Magical Girl", "Punklorde Stage Zero"],
    ),
    "sunday": (
        "Sunday",
        ["A Grounded Ascent", "But the Battle Isn't Over"],
        ["Sacerdos' Relived Ordeal", "Lushaka, the Sunken Seas"],
    ),
    "sw999": (
        "Silver Wolf Lv.999",
        ["Lies Dance on the Breeze", "Before the Tutorial Mission Starts"],
        ["Genius of Brilliant Stars", "Punklorde Stage Zero"],
    ),
    "theherta": (
        "The Herta",
        ["Into the Unreachable Veil", "Today Is Another Peaceful Day"],
        [
            "Scholar Lost in Erudition",
            "Izumo Gensei and Takama Divine Realm",
        ],
    ),
    "tribbie": (
        "Tribbie",
        ["If Time Were a Flower", "Dance! Dance! Dance!"],
        ["Poet of Mourning Collapse", "Bone Collection's Serene Demesne"],
    ),
    "waveflair": (
        "Aventurine • Waveflair",
        ["Summer Rides the Surf", "Today's Good Luck"],
        ["Ever-Glorious Magical Girl", "Punklorde Stage Zero"],
    ),
    "welt": (
        "Welt",
        ["Lies Dance on the Breeze", "In the Name of the World"],
        ["Pioneer Diver of Dead Waters", "Izumo Gensei and Takama Divine Realm"],
    ),
    "yanqing": (
        "Yanqing",
        ["The Finale of a Lie", "Sleep Like the Dead"],
        ["Scholar Lost in Erudition", "Rutilant Arena"],
    ),
    "yaoguang": (
        "Yao Guang",
        ["When She Decided to See", "Elation Brimming With Blessings"],
        ["Diviner of Distant Reach", "Lushaka, the Sunken Seas"],
    ),
    "yunli": (
        "Yunli",
        ["Dance at Sunset", "On the Fall of an Aeon"],
        ["The Wind-Soaring Valorous", "Duran, Dynasty of Running Wolves"],
    ),
}


class MuseumGame(commands.Cog):

  def __init__(self, bot):
    self.bot = bot
    self.save_file = "museum_saves.json"

    self.gh_token = os.getenv("GITHUB_TOKEN")
    self.gh_repo = os.getenv("GITHUB_REPO", "chillchill1825-png/ASTRIX")
    self.gh_branch = os.getenv("GITHUB_BRANCH", "main")

    self.char_data = self._load_all_characters()
    self.artifact_pool = self._build_artifact_pool()
    self._weapons_cache = sorted(
        [
            (k, v)
            for k, v in self.artifact_pool.items()
            if v.get("type") == "Weapon"
        ],
        key=lambda x: (x[1].get("game", ""), x[0]),
    )
    self._sets_cache = sorted(
        [
            (k, v)
            for k, v in self.artifact_pool.items()
            if v.get("type") == "Gear Set"
        ],
        key=lambda x: (x[1].get("game", ""), x[0]),
    )
    print(
        f"[MuseumGame] Loaded {len(self.char_data)} characters and"
        f" {len(self.artifact_pool)} artifacts."
    )

  def _load_all_characters(self):
    all_chars = []
    seen_keys = set()
    game_folders = ["ae", "gi", "hsr", "wuwa", "zzz"]

    for folder in game_folders:
      if not os.path.exists(folder):
        continue

      for file_path in glob.glob(
          os.path.join(folder, "**", "*.json"), recursive=True
      ):
        try:
          with open(file_path, "r", encoding="utf-8") as f:
            content = json.load(f)
            items = content if isinstance(content, list) else [content]
            for item in items:
              if isinstance(item, dict) and item.get("name"):
                item.setdefault("game", folder)
                all_chars.append(item)
                seen_keys.add(f"{folder}:{item['name'].lower()}")
        except Exception as e:
          print(f"[MuseumGame] Skipped invalid JSON {file_path}: {e}")

      for img_path in glob.glob(
          os.path.join(folder, "**", "*.png"), recursive=True
      ):
        slug = os.path.splitext(os.path.basename(img_path))[0].lower()
        if slug in KNOWN_CHAR_DATA:
          char_name, weapons, sets = KNOWN_CHAR_DATA[slug]
        else:
          char_name = slug.replace("-", " ").title()
          weapons = [f"{char_name}'s Signature Armament"]
          sets = [f"{char_name}'s Protocol Gear"]

        key = f"{folder}:{char_name.lower()}"
        if key not in seen_keys:
          seen_keys.add(key)
          all_chars.append({
              "game": folder,
              "name": char_name,
              "weapons": weapons,
              "sets": sets,
          })

    return all_chars

  def _build_artifact_pool(self):
    pool = {}
    for char in self.char_data:
      game = str(char.get("game", "unknown")).upper()
      owner = str(char.get("name", "Unknown")).strip()

      for w in char.get("weapons", []):
        w_name = (
            str(w).strip()
            if not isinstance(w, dict)
            else str(w.get("name", "")).strip()
        )
        if not w_name:
          continue
        if w_name not in pool:
          pool[w_name] = {
              "name": w_name,
              "type": "Weapon",
              "game": game,
              "owners": [owner],
          }
        elif owner not in pool[w_name]["owners"]:
          pool[w_name]["owners"].append(owner)

      for s in char.get("sets", []):
        s_name = (
            str(s.get("name", "")).strip()
            if isinstance(s, dict)
            else str(s).strip()
        )
        if not s_name:
          continue
        if s_name not in pool:
          pool[s_name] = {
              "name": s_name,
              "type": "Gear Set",
              "game": game,
              "owners": [owner],
          }
        elif owner not in pool[s_name]["owners"]:
          pool[s_name]["owners"].append(owner)
    return pool

  def _load_saves(self):
    if not os.path.exists(self.save_file):
      return {}
    try:
      with open(self.save_file, "r", encoding="utf-8") as f:
        return json.load(f)
    except Exception:
      return {}

  async def _save_data(self, data: dict):
    with open(self.save_file, "w", encoding="utf-8") as f:
      json.dump(data, f, ensure_ascii=False, indent=2)

    if not self.gh_token or not self.gh_repo:
      return

    url = (
        f"https://api.github.com/repos/{self.gh_repo}/contents/{self.save_file}"
    )
    headers = {
        "Authorization": f"Bearer {self.gh_token}",
        "Accept": "application/vnd.github+json",
    }
    encoded_content = base64.b64encode(
        json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    ).decode("utf-8")

    try:
      async with aiohttp.ClientSession() as session:
        sha = None
        async with session.get(
            url, headers=headers, params={"ref": self.gh_branch}
        ) as resp:
          if resp.status == 200:
            res_json = await resp.json()
            sha = res_json.get("sha")

        payload = {
            "message": "Auto-sync museum save data",
            "content": encoded_content,
            "branch": self.gh_branch,
        }
        if sha:
          payload["sha"] = sha

        async with session.put(url, headers=headers, json=payload) as put_resp:
          if put_resp.status not in (200, 201):
            err_text = await put_resp.text()
            print(
                f"[MuseumGame] GitHub sync error ({put_resp.status}):"
                f" {err_text}"
            )
    except Exception as e:
      print(f"[MuseumGame] GitHub connection error: {e}")

  def _get_player(self, user_id: str, data: dict):
    if user_id not in data:
      data[user_id] = {
          "coins": 500,
          "museum_lv": 1,
          "dig_lv": 1,
          "dig_start": None,
          "started": False,
          "last_daily": None,
          "daily_streak": 0,
          "last_vote": None,
          "fragments": {},
          "completed": [],
          "displayed": [],
      }
    data[user_id].setdefault("started", False)
    data[user_id].setdefault("last_daily", None)
    data[user_id].setdefault("daily_streak", 0)
    data[user_id].setdefault("last_vote", None)
    data[user_id]["displayed"] = [
        i for i in data[user_id]["displayed"] if i in self.artifact_pool
    ]
    return data[user_id]

  def _grant_random_fragments(self, player: dict, count: int):
    all_items = list(self.artifact_pool.keys())
    if not all_items:
      return [], [], 0

    dropped_names = random.choices(all_items, k=count)
    newly_completed = []
    duplicate_coins = 0

    for item_name in dropped_names:
      if item_name in player["completed"]:
        duplicate_coins += 80
        continue

      player["fragments"][item_name] = player["fragments"].get(item_name, 0) + 1
      if player["fragments"][item_name] >= 3:
        del player["fragments"][item_name]
        player["completed"].append(item_name)
        newly_completed.append(item_name)

        max_slots = player["museum_lv"] + 2
        if len(player["displayed"]) < max_slots:
          player["displayed"].append(item_name)

    player["coins"] += duplicate_coins
    return dropped_names, newly_completed, duplicate_coins

  def _calculate_synergy(self, displayed_items: list) -> float:
    owner_counts = {}
    for item in displayed_items:
      info = self.artifact_pool.get(item)
      if info:
        for owner in info["owners"]:
          owner_counts[owner] = owner_counts.get(owner, 0) + 1

    bonus = 1.0
    for count in owner_counts.values():
      if count >= 2:
        bonus += 0.25 * (count - 1)
    return round(bonus, 2)

  # ==================== COMMAND 0: /start & a start ====================
  @commands.hybrid_command(
      name="start",
      description=(
          "Create your Museum profile, view beginner guide, and claim Starter"
          " Gift"
      ),
  )
  async def start_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    if player["started"]:
      return await ctx.send(
          f"👋 Welcome back, **{ctx.author.display_name}**! You have already"
          " claimed your Starter Gift.\nUse `a dig` (or `/dig`) to start an"
          " expedition, `a index` to browse items/inventory/balance, and `a"
          " museum` to manage displays!"
      )

    await ctx.defer()
    player["started"] = True
    player["coins"] += 1000
    dropped_names, newly_completed, _ = self._grant_random_fragments(player, 2)
    await self._save_data(data)

    frag_list = ", ".join(
        f"**{n}** `[{self.artifact_pool[n]['game']}]`" for n in dropped_names
    )

    embed = discord.Embed(
        title="🌱 Welcome to Multiverse Museum!",
        description=(
            f"Your curator profile is now active, **{ctx.author.display_name}**!"
            " Here is your **Starter Gift** and clear next steps:"
        ),
        color=discord.Color.green(),
    )
    embed.add_field(
        name="🎁 Starter Gift Claimed",
        value=(
            f"• **+1,000 Coins** (Current Balance: **{player['coins']:,}**)\n"
            f"• **2 Artifact Fragments:** {frag_list or 'None'}"
        ),
        inline=False,
    )
    embed.add_field(
        name="🚀 What to Do Next (use `/command` or `a command`)",
        value=(
            "1. `a dig` — Send your expedition team out (AFK up to 24h)\n"
            "2. `a claim` — Collect earned Coins and excavated fragments\n"
            "3. `a index` — Browse all obtainable items, **My Inventory**, and"
            " **My Balance**\n"
            "4. `a museum` — Check displays, upgrade levels, and auto-optimize"
            " Synergy\n"
            "5. `a daily` & `a vote` — Claim bonus Coins and fragments every"
            " 24h / 12h"
        ),
        inline=False,
    )
    embed.set_footer(
        text="Tip: Use 'a help' anytime for full guides or character build lookups."
    )
    await ctx.send(embed=embed)

  # ==================== COMMAND INDEX: /index & a index ====================
  @commands.hybrid_command(
      name="index",
      description=(
          "Browse all obtainable items, your inventory, and your balance"
      ),
  )
  async def item_index(self, ctx: commands.Context):
    view = ItemIndexView(
        self, str(ctx.author.id), section="overview", game_filter="ALL", page=0
    )
    await ctx.send(embed=view.build_embed(), view=view)

  # ==================== COMMAND 1: /dig & a dig ====================
  @commands.hybrid_command(
      name="dig",
      description="Send your expedition team to excavate artifacts (AFK)",
  )
  async def dig(self, ctx: commands.Context):
    if not self.artifact_pool:
      return await ctx.send(
          "❌ No character or artifact data found in the game folders!"
      )

    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    if player["dig_start"] is not None:
      start_dt = datetime.fromisoformat(player["dig_start"])
      hours = (datetime.now() - start_dt).total_seconds() / 3600
      return await ctx.send(
          f"⛏️ Your expedition team has already been digging for **{hours:.1f}"
          " hours**!\nUse `a claim` or `/claim` to collect your rewards"
          " before starting a new expedition."
      )

    player["dig_start"] = datetime.now().isoformat()
    await ctx.defer()
    await self._save_data(data)

    await ctx.send(
        "🧭 **Expedition Started!** Your excavation team (Lv."
        f" {player['dig_lv']}) is now excavating across the multiverse.\nYou"
        " can close Discord and return in **6–24 hours** with `a claim` (or"
        " `/claim`) to collect your loot!"
    )

  # ==================== COMMAND 2: /claim & a claim ====================
  @commands.hybrid_command(
      name="claim",
      description="Collect excavated artifact fragments and museum revenue",
  )
  async def claim(self, ctx: commands.Context):
    if not self.artifact_pool:
      return await ctx.send("❌ The artifact pool is currently empty!")

    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    if player["dig_start"] is None:
      return await ctx.send(
          "❌ You haven't sent out an expedition team yet! Use `a dig` or"
          " `/dig` first."
      )

    start_dt = datetime.fromisoformat(player["dig_start"])
    elapsed_hours = (datetime.now() - start_dt).total_seconds() / 3600
    capped_hours = min(elapsed_hours, 24.0)

    if capped_hours < 0.08:
      return await ctx.send(
          "⏳ Your team just departed less than 5 minutes ago. Check back later!"
      )

    await ctx.defer()

    synergy = self._calculate_synergy(player["displayed"])
    hourly_income = (50 + len(player["displayed"]) * 45) * synergy + player[
        "dig_lv"
    ] * 30
    earned_coins = int(hourly_income * capped_hours)
    player["coins"] += earned_coins

    num_drops = max(1, int((capped_hours / 2.0) * (1 + player["dig_lv"] * 0.25)))
    dropped_names, newly_completed, duplicate_coins = (
        self._grant_random_fragments(player, num_drops)
    )

    player["dig_start"] = None
    await self._save_data(data)

    embed = discord.Embed(
        title="🏛️ Museum Excavation Report",
        color=discord.Color.gold(),
    )
    embed.add_field(
        name="⏱️ Expedition Time",
        value=f"{capped_hours:.1f} hrs (Max 24h)",
        inline=True,
    )
    embed.add_field(
        name="💰 Revenue Earned",
        value=(
            f"+{earned_coins + duplicate_coins:,} Coins (Synergy: x{synergy})"
        ),
        inline=True,
    )

    drop_lines = [
        f"• **{n}** `[{self.artifact_pool[n]['game']}]`"
        for n in set(dropped_names)
    ]
    embed.add_field(
        name="📦 Fragments Discovered",
        value="\n".join(drop_lines[:12]) or "None",
        inline=False,
    )

    if newly_completed:
      comp_lines = [f"✨ **{n}**" for n in newly_completed]
      embed.add_field(
          name="🎉 Restoration Complete (3/3 Fragments)!",
          value="\n".join(comp_lines),
          inline=False,
      )

    embed.set_footer(
        text=(
            "Use 'a dig' for a new run | 'a index' for inventory & balance | 'a"
            " museum' to upgrade"
        )
    )
    await ctx.send(embed=embed)

  # ==================== COMMAND 3: /daily & a daily ====================
  @commands.hybrid_command(
      name="daily",
      description="Claim your daily check-in Coins and bonus artifact fragment",
  )
  async def daily(self, ctx: commands.Context):
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)
    now = datetime.now()

    if player["last_daily"]:
      last_dt = datetime.fromisoformat(player["last_daily"])
      diff = now - last_dt
      if diff < timedelta(hours=24):
        rem = timedelta(hours=24) - diff
        hours, remainder = divmod(int(rem.total_seconds()), 3600)
        minutes, _ = divmod(remainder, 60)
        return await ctx.send(
            "⏳ You have already claimed your daily reward! Come back in"
            f" **{hours}h {minutes}m**."
        )
      if diff <= timedelta(hours=48):
        player["daily_streak"] += 1
      else:
        player["daily_streak"] = 1
    else:
      player["daily_streak"] = 1

    await ctx.defer()

    streak_bonus = min(player["daily_streak"] - 1, 7) * 50
    base_reward = 350 + streak_bonus
    player["coins"] += base_reward
    player["last_daily"] = now.isoformat()

    dropped_names, newly_completed, dup_coins = self._grant_random_fragments(
        player, 1
    )
    await self._save_data(data)

    embed = discord.Embed(
        title="📅 Daily Check-In Reward",
        description=(
            f"🔥 **Current Streak:** {player['daily_streak']} day(s)\n"
            f"💰 **Coins Received:** +{base_reward + dup_coins:,} Coins"
            f" *(Base 350 + Streak {streak_bonus})*\n"
            f"📦 **Bonus Fragment:** **{dropped_names[0]}**"
            f" `[{self.artifact_pool[dropped_names[0]]['game']}]`"
        ),
        color=discord.Color.green(),
    )
    if newly_completed:
      embed.add_field(
          name="🎉 Restoration Complete!",
          value=f"✨ **{newly_completed[0]}** is now unlocked!",
          inline=False,
      )
    embed.set_footer(text="Keep your daily streak going for up to +350 bonus Coins!")
    await ctx.send(embed=embed)

  # ==================== COMMAND 4: /vote & a vote ====================
  @commands.hybrid_command(
      name="vote",
      description="Support ASTRIX by voting and claim a special Supply Crate",
  )
  async def vote(self, ctx: commands.Context):
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)
    now = datetime.now()

    view = discord.ui.View()
    view.add_item(
        discord.ui.Button(
            label="Vote for ASTRIX",
            style=discord.ButtonStyle.link,
            url=VOTE_URL,
            emoji="🗳️",
        )
    )

    if player["last_vote"]:
      last_dt = datetime.fromisoformat(player["last_vote"])
      diff = now - last_dt
      if diff < timedelta(hours=12):
        rem = timedelta(hours=12) - diff
        hours, remainder = divmod(int(rem.total_seconds()), 3600)
        minutes, _ = divmod(remainder, 60)
        return await ctx.send(
            "⏳ You already claimed your Vote Crate! Next vote available in"
            f" **{hours}h {minutes}m**.",
            view=view,
        )

    await ctx.defer()

    vote_coins = 500
    player["coins"] += vote_coins
    player["last_vote"] = now.isoformat()

    dropped_names, newly_completed, dup_coins = self._grant_random_fragments(
        player, 2
    )
    await self._save_data(data)

    drop_str = ", ".join(
        f"**{n}** `[{self.artifact_pool[n]['game']}]`" for n in dropped_names
    )
    embed = discord.Embed(
        title="🗳️ Thank You for Voting!",
        description=(
            f"💰 **Vote Reward:** +{vote_coins + dup_coins:,} Coins\n"
            f"🎁 **Supply Crate (2 Fragments):** {drop_str}"
        ),
        color=discord.Color.purple(),
    )
    if newly_completed:
      comp_lines = [f"✨ **{n}**" for n in newly_completed]
      embed.add_field(
          name="🎉 Restoration Complete!",
          value="\n".join(comp_lines),
          inline=False,
      )
    embed.set_footer(text="You can vote and claim again every 12 hours!")
    await ctx.send(embed=embed, view=view)

  # ==================== COMMAND 5: /museum & a museum ====================
  @commands.hybrid_command(
      name="museum",
      description="View your museum, upgrade facilities, and arrange displays",
  )
  async def museum(self, ctx: commands.Context):
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    max_slots = player["museum_lv"] + 2
    synergy = self._calculate_synergy(player["displayed"])

    status_text = "Resting (Use `a dig` or `/dig` to start an expedition)"
    if player["dig_start"]:
      hours = (
          datetime.now() - datetime.fromisoformat(player["dig_start"])
      ).total_seconds() / 3600
      status_text = f"Excavating for **{hours:.1f} hours**"

    embed = discord.Embed(
        title=f"🏛️ {ctx.author.display_name}'s Multiverse Museum",
        description=(
            f"💰 **Balance:** {player['coins']:,} Coins\n"
            f"🧭 **Status:** {status_text}\n"
            f"🏛️ **Museum Level:** Lv.{player['museum_lv']}"
            f" ({len(player['displayed'])}/{max_slots} Displays)\n"
            f"⛏️ **Excavation Level:** Lv.{player['dig_lv']}\n"
            f"✨ **Character Synergy Bonus:** x{synergy}"
        ),
        color=discord.Color.blurple(),
    )

    disp_lines = []
    for item in player["displayed"]:
      info = self.artifact_pool.get(item)
      if info:
        owners_str = ", ".join(info["owners"][:2])
        disp_lines.append(f"🔸 **{item}** `[{info['game']}]` — *{owners_str}*")

    embed.add_field(
        name="🖼️ Current Exhibition",
        value="\n".join(disp_lines) or "_No artifacts on display yet_",
        inline=False,
    )

    frag_lines = [
        f"• {k}: **{v}/3** fragments"
        for k, v in list(player["fragments"].items())[:5]
    ]
    if frag_lines:
      embed.add_field(
          name="🧩 Fragments in Restoration",
          value="\n".join(frag_lines),
          inline=False,
      )

    embed.add_field(
        name="📚 Multiverse Collection Progress",
        value=(
            f"Restored: **{len(player['completed'])} /"
            f" {len(self.artifact_pool)}** artifacts *(Browse all, Inventory &"
            " Balance via `a index`)*"
        ),
        inline=False,
    )

    view = MuseumControlView(self, uid)
    await ctx.send(embed=embed, view=view)

  # ==================== ADMIN / FOUNDER COMMANDS ====================
  @commands.hybrid_command(
      name="admin_give",
      description="[Founder] Grant Coins or a completed artifact to a user",
  )
  @commands.has_permissions(administrator=True)
  @app_commands.default_permissions(administrator=True)
  @app_commands.describe(
      user="Target user",
      coins="Amount of Coins to add (optional)",
      artifact="Exact artifact/weapon name to unlock (optional)",
  )
  async def admin_give(
      self,
      ctx: commands.Context,
      user: discord.Member,
      coins: int = 0,
      *,
      artifact: str = None,
  ):
    data = self._load_saves()
    uid = str(user.id)
    player = self._get_player(uid, data)
    logs = []

    if coins != 0:
      player["coins"] = max(0, player["coins"] + coins)
      logs.append(f"💰 **{coins:+,} Coins** (New balance: {player['coins']:,})")

    if artifact:
      matched = next(
          (
              k
              for k in self.artifact_pool
              if k.lower() == artifact.strip().lower()
          ),
          None,
      )
      if not matched:
        return await ctx.send(
            f"❌ Artifact `{artifact}` not found in database!"
        )
      if matched not in player["completed"]:
        player["completed"].append(matched)
        player["fragments"].pop(matched, None)
      logs.append(
          f"🏛️ Unlocked **{matched}** `[{self.artifact_pool[matched]['game']}]`"
      )

    if not logs:
      return await ctx.send("⚠️ Please specify `coins` or `artifact` to grant.")

    await ctx.defer()
    await self._save_data(data)
    await ctx.send(
        f"✅ **Founder Grant Applied to {user.mention}:**\n" + "\n".join(logs)
    )

  @commands.hybrid_command(
      name="admin_skip",
      description="[Founder] Instantly fast-forward your current expedition to 24h",
  )
  @commands.has_permissions(administrator=True)
  @app_commands.default_permissions(administrator=True)
  async def admin_skip(self, ctx: commands.Context):
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    if player["dig_start"] is None:
      return await ctx.send(
          "❌ You don't have an active expedition. Use `a dig` or `/dig` first!"
      )

    player["dig_start"] = (datetime.now() - timedelta(hours=24)).isoformat()

    await ctx.defer()
    await self._save_data(data)
    await ctx.send(
        "⏩ **Time Warp Complete!** Your expedition is now at **24.0 hours**."
        " Run `a claim` or `/claim` now!"
    )

  @commands.hybrid_command(
      name="admin_reset",
      description="[Founder] Reset a user's museum progress",
  )
  @commands.has_permissions(administrator=True)
  @app_commands.default_permissions(administrator=True)
  async def admin_reset(self, ctx: commands.Context, user: discord.Member):
    data = self._load_saves()
    uid = str(user.id)
    if uid in data:
      del data[uid]
      await ctx.defer()
      await self._save_data(data)
      await ctx.send(
          f"🗑️ Reset all museum data for **{user.display_name}**."
      )
    else:
      await ctx.send("ℹ️ That user has no saved data yet.")


class ItemIndexView(discord.ui.View):

  def __init__(
      self,
      cog: MuseumGame,
      uid: str,
      section: str = "overview",
      game_filter: str = "ALL",
      page: int = 0,
  ):
    super().__init__(timeout=180)
    self.cog = cog
    self.uid = uid
    self.section = (
        section  # "overview" | "weapons" | "sets" | "inventory" | "balance"
    )
    self.game_filter = game_filter  # "ALL" | "HSR" | "AE" | "GI" | "WUWA" | "ZZZ"
    self.page = page
    self.per_page = 15

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Please run `/index` or `a index` to open your own index!",
          ephemeral=True,
      )
      return False
    return True

  def _get_filtered_items(self) -> list:
    source = (
        self.cog._weapons_cache
        if self.section == "weapons"
        else self.cog._sets_cache
    )
    if self.game_filter == "ALL":
      return source
    return [
        (k, v)
        for k, v in source
        if v.get("game", "").upper() == self.game_filter
    ]

  def _format_cooldown(self, iso_str: str | None, hours_limit: int) -> str:
    if not iso_str:
      return "✅ Ready now"
    last_dt = datetime.fromisoformat(iso_str)
    diff = datetime.now() - last_dt
    limit_td = timedelta(hours=hours_limit)
    if diff >= limit_td:
      return "✅ Ready now"
    rem = limit_td - diff
    hrs, remainder = divmod(int(rem.total_seconds()), 3600)
    mins, _ = divmod(remainder, 60)
    return f"⏳ {hrs}h {mins}m left"

  def build_embed(self) -> discord.Embed:
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    total_all = len(self.cog.artifact_pool)
    total_w = len(self.cog._weapons_cache)
    total_s = len(self.cog._sets_cache)

    if self.section == "overview":
      embed = discord.Embed(
          title="📚 ASTRIX — Complete Obtainable Item Index",
          description=(
              "Browse **all obtainable items** across the game, or switch"
              " to **My Inventory** and **My Balance** below:\n\n"
              "• **⚔️ Weapons:** All obtainable signature weapons & armaments\n"
              "• **🛡️ Gear Sets:** All obtainable gear/relic sets & Synergy"
              " items\n"
              "• **🎒 My Inventory:** Fragments held (`x/3`), restored items &"
              " active displays\n"
              "• **💰 My Balance:** Coins, upgrades, Synergy multiplier &"
              " cooldowns"
          ),
          color=discord.Color.blurple(),
      )
      embed.add_field(
          name="📦 All Obtainable Items Pool",
          value=(
              f"• **Total Items:** **{total_all}** (`{total_w}` Weapons •"
              f" `{total_s}` Gear Sets)\n"
              f"• **Your Balance:** **{player['coins']:,} Coins** | **Unlocked:"
              f" {len(player['completed'])}/{total_all}**"
          ),
          inline=False,
      )
      embed.add_field(
          name="🎁 How You Can Obtain Items (All Sources)",
          value=(
              "• **AFK Expedition (`a dig` -> `a claim`):** Excavates random"
              " fragments over time (up to 24h) + Coins.\n"
              "• **Daily & Vote (`a daily` / `a vote`):** Grants bonus"
              " fragments + Coins on cooldown.\n"
              "• **3/3 Fragment Restoration:** Reaching **3/3** fragments of"
              " any item automatically unlocks it.\n"
              "• **Duplicate Fragments:** Extra fragments for already unlocked"
              " items convert to **+80 Coins**."
          ),
          inline=False,
      )
      embed.set_footer(
          text=(
              "Use buttons below to view Weapons, Gear Sets, My Inventory, or"
              " My Balance."
          )
      )
      return embed

    if self.section in ("weapons", "sets"):
      is_weapon = self.section == "weapons"
      items = self._get_filtered_items()
      total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
      self.page = max(0, min(self.page, total_pages - 1))

      start_idx = self.page * self.per_page
      page_items = items[start_idx : start_idx + self.per_page]

      title = (
          f"⚔️ Weapons Index [{self.game_filter}]"
          if is_weapon
          else f"🛡️ Gear Sets Index [{self.game_filter}]"
      )
      color = discord.Color.gold() if is_weapon else discord.Color.teal()

      embed = discord.Embed(
          title=title,
          description=(
              f"Showing **{len(items)}** obtainable"
              f" {'weapons' if is_weapon else 'gear sets'} • Filter:"
              f" **`{self.game_filter}`** • Page **`{self.page + 1}/{total_pages}`**\n"
              "*(Obtainable via `a dig` + `a claim`, `a daily`, `a vote` —"
              " **3/3** fragments unlocks automatically)*"
          ),
          color=color,
      )

      if not page_items:
        embed.add_field(
            name="📭 No Items in This Filter",
            value="No items match this category/game filter yet.",
            inline=False,
        )
      else:
        lines = []
        for name, info in page_items:
          game = info.get("game", "?")
          owners = ", ".join(info.get("owners", [])[:2]) or "Unknown"
          if name in player["completed"]:
            status = "✅ Unlocked"
          else:
            frag = player["fragments"].get(name, 0)
            status = f"🧩 {frag}/3"
          lines.append(f"• **{name}** `[{game}]` — *{owners}* • `{status}`")
        embed.add_field(
            name=f"📜 Items ({start_idx + 1}–{start_idx + len(page_items)} of"
            f" {len(items)})",
            value="\n".join(lines),
            inline=False,
        )

      embed.set_footer(
          text=(
              "Use 'a dig' -> 'a claim' to collect fragments | 'a museum' to"
              " display & boost Synergy"
          )
      )
      return embed

    if self.section == "inventory":
      embed = discord.Embed(
          title="🎒 My Inventory",
          description=(
              "Everything you currently hold in your curator bag and"
              " exhibition."
          ),
          color=discord.Color.green(),
      )

      frag_lines = [
          f"• **{k}** `[{self.cog.artifact_pool.get(k, {}).get('game', '?')}]`:"
          f" **{v}/3**"
          for k, v in list(player["fragments"].items())[:15]
      ]
      embed.add_field(
          name=f"🧩 Fragments in Bag ({len(player['fragments'])} types)",
          value=(
              "\n".join(frag_lines)
              or "_No fragments held yet. Use `a dig` then `a claim`!_"
          ),
          inline=False,
      )

      comp_lines = [
          f"• **{k}** `[{self.cog.artifact_pool.get(k, {}).get('game', '?')}]`"
          for k in player["completed"][-15:]
      ]
      embed.add_field(
          name=f"🏛️ Restored / Unlocked ({len(player['completed'])} / {total_all})",
          value="\n".join(comp_lines) or "_No items unlocked yet._",
          inline=False,
      )

      disp_lines = [
          f"🔸 **{k}** `[{self.cog.artifact_pool.get(k, {}).get('game', '?')}]`"
          for k in player["displayed"]
      ]
      embed.add_field(
          name=(
              f"🖼️ Currently Displayed ({len(player['displayed'])} /"
              f" {player['museum_lv'] + 2} slots)"
          ),
          value="\n".join(disp_lines) or "_None displayed yet._",
          inline=False,
      )
      return embed

    # section == "balance"
    synergy = self.cog._calculate_synergy(player["displayed"])
    max_slots = player["museum_lv"] + 2
    next_museum_cost = player["museum_lv"] * 600
    next_dig_cost = player["dig_lv"] * 500
    hourly_est = int(
        (50 + len(player["displayed"]) * 45) * synergy
        + player["dig_lv"] * 30
    )

    if player["dig_start"] is None:
      dig_status = "💤 Idle (Run `a dig` to start)"
    else:
      hrs = (
          datetime.now() - datetime.fromisoformat(player["dig_start"])
      ).total_seconds() / 3600
      dig_status = f"⛏️ Digging for **{min(hrs, 24.0):.1f}h / 24.0h**"

    embed = discord.Embed(
        title="💰 My Balance & Museum Stats",
        description=(
            "Your current currency, facility levels, income rate, and claim"
            " cooldowns."
        ),
        color=discord.Color.gold(),
    )
    embed.add_field(
        name="💵 Wallet & Rates",
        value=(
            f"• **Coins Balance:** **{player['coins']:,} Coins**\n"
            f"• **Estimated Rate:** **~{hourly_est:,} Coins/hr** (Synergy:"
            f" **x{synergy}**)\n"
            f"• **Daily Streak:** **{player['daily_streak']}** day(s)"
        ),
        inline=False,
    )
    embed.add_field(
        name="🏛️ Facilities & Upgrades",
        value=(
            f"• **Museum Level:** **Lv.{player['museum_lv']}**"
            f" ({len(player['displayed'])}/{max_slots} slots) — Next upgrade:"
            f" **{next_museum_cost:,} Coins**\n"
            f"• **Excavation Level:** **Lv.{player['dig_lv']}** — Next"
            f" upgrade: **{next_dig_cost:,} Coins**"
        ),
        inline=False,
    )
    embed.add_field(
        name="⏱️ Expedition & Cooldowns",
        value=(
            f"• **Expedition:** {dig_status}\n"
            "• **Daily (`a daily`):**"
            f" {self._format_cooldown(player['last_daily'], 24)}\n"
            "• **Vote (`a vote`):**"
            f" {self._format_cooldown(player['last_vote'], 12)}"
        ),
        inline=False,
    )
    return embed

  @discord.ui.button(
      label="Overview", style=discord.ButtonStyle.secondary, emoji="📚", row=0
  )
  async def overview_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.section = "overview"
    self.page = 0
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Weapons", style=discord.ButtonStyle.primary, emoji="⚔️", row=0
  )
  async def weapons_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.section = "weapons"
    self.page = 0
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Gear Sets", style=discord.ButtonStyle.primary, emoji="🛡️", row=0
  )
  async def sets_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.section = "sets"
    self.page = 0
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="My Inventory", style=discord.ButtonStyle.success, emoji="🎒", row=0
  )
  async def inventory_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.section = "inventory"
    self.page = 0
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="My Balance", style=discord.ButtonStyle.success, emoji="💰", row=0
  )
  async def balance_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    self.section = "balance"
    self.page = 0
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Prev Page", style=discord.ButtonStyle.secondary, emoji="◀️", row=1
  )
  async def prev_page_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    if self.section in ("weapons", "sets"):
      self.page = max(0, self.page - 1)
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Next Page", style=discord.ButtonStyle.secondary, emoji="▶️", row=1
  )
  async def next_page_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    if self.section in ("weapons", "sets"):
      items = self._get_filtered_items()
      total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
      self.page = min(total_pages - 1, self.page + 1)
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(
      label="Game: ALL", style=discord.ButtonStyle.secondary, emoji="🌐", row=1
  )
  async def cycle_game_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    order = ["ALL", "HSR", "AE", "GI", "WUWA", "ZZZ"]
    idx = (order.index(self.game_filter) + 1) % len(order)
    self.game_filter = order[idx]
    self.page = 0
    button.label = f"Game: {self.game_filter}"
    if self.section not in ("weapons", "sets"):
      self.section = "weapons"
    await interaction.response.edit_message(embed=self.build_embed(), view=self)


class MuseumControlView(discord.ui.View):

  def __init__(self, cog: MuseumGame, uid: str):
    super().__init__(timeout=90)
    self.cog = cog
    self.uid = uid

  @discord.ui.button(
      label="Upgrade Museum (+1 Slot)",
      style=discord.ButtonStyle.primary,
      emoji="🏛️",
  )
  async def upgrade_museum(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ This is not your museum!", ephemeral=True
      )
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    cost = player["museum_lv"] * 600

    if player["coins"] < cost:
      return await interaction.response.send_message(
          f"❌ You need **{cost:,} Coins** to upgrade your Museum!",
          ephemeral=True,
      )

    player["coins"] -= cost
    player["museum_lv"] += 1
    await interaction.response.defer(ephemeral=True)
    await self.cog._save_data(data)
    await interaction.followup.send(
        f"🎉 Upgraded **Museum to Lv.{player['museum_lv']}** (+1 display slot"
        " unlocked)!",
        ephemeral=True,
    )

  @discord.ui.button(
      label="Upgrade Team (+Drop Rate)",
      style=discord.ButtonStyle.success,
      emoji="⛏️",
  )
  async def upgrade_dig(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ This is not your museum!", ephemeral=True
      )
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    cost = player["dig_lv"] * 500

    if player["coins"] < cost:
      return await interaction.response.send_message(
          f"❌ You need **{cost:,} Coins** to upgrade your Excavation Team!",
          ephemeral=True,
      )

    player["coins"] -= cost
    player["dig_lv"] += 1
    await interaction.response.defer(ephemeral=True)
    await self.cog._save_data(data)
    await interaction.followup.send(
        f"⛏️ Upgraded **Excavation Team to Lv.{player['dig_lv']}**!",
        ephemeral=True,
    )

  @discord.ui.button(
      label="Auto-Optimize Displays",
      style=discord.ButtonStyle.secondary,
      emoji="✨",
  )
  async def auto_optimize(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ This is not your museum!", ephemeral=True
      )
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)

    if not player["completed"]:
      return await interaction.response.send_message(
          "❌ You haven't restored any artifacts yet!", ephemeral=True
      )

    max_slots = player["museum_lv"] + 2
    owner_freq = {}
    for item in player["completed"]:
      info = self.cog.artifact_pool.get(item)
      if info:
        for o in info["owners"]:
          owner_freq[o] = owner_freq.get(o, 0) + 1

    def item_score(item_name):
      info = self.cog.artifact_pool.get(item_name)
      if not info:
        return 0
      return max([owner_freq.get(o, 0) for o in info["owners"]] or [0])

    sorted_items = sorted(player["completed"], key=item_score, reverse=True)
    player["displayed"] = sorted_items[:max_slots]
    new_synergy = self.cog._calculate_synergy(player["displayed"])

    await interaction.response.defer(ephemeral=True)
    await self.cog._save_data(data)
    await interaction.followup.send(
        "✨ Displays auto-optimized for maximum character synergy! Your new"
        f" multiplier is **x{new_synergy}**.",
        ephemeral=True,
    )


async def setup(bot):
  await bot.add_cog(MuseumGame(bot))
