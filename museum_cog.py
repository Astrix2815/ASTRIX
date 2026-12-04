import base64
from datetime import datetime
import glob
import json
import os
import random
import aiohttp
import discord
from discord import app_commands
from discord.ext import commands


class MuseumGame(commands.Cog):

  def __init__(self, bot):
    self.bot = bot
    self.save_file = "museum_saves.json"

    # GitHub sync configuration from Render Environment Variables
    self.gh_token = os.getenv("GITHUB_TOKEN")
    self.gh_repo = os.getenv(
        "GITHUB_REPO", "chillchill1825-png/ASTRIX"
    )
    self.gh_branch = os.getenv("GITHUB_BRANCH", "main")

    # Scan all character JSON files across the 5 game folders
    self.char_data = self._load_all_characters()
    self.artifact_pool = self._build_artifact_pool()
    print(
        f"[MuseumGame] Loaded {len(self.char_data)} characters and"
        f" {len(self.artifact_pool)} artifacts."
    )

  def _load_all_characters(self):
    """Automatically scan all .json files inside ae, gi, hsr, wuwa, zzz folders."""
    all_chars = []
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
            if isinstance(content, list):
              for item in content:
                if isinstance(item, dict):
                  item.setdefault("game", folder)
                  all_chars.append(item)
            elif isinstance(content, dict):
              content.setdefault("game", folder)
              all_chars.append(content)
        except Exception as e:
          print(f"[MuseumGame] Skipped invalid file {file_path}: {e}")
    return all_chars

  def _build_artifact_pool(self):
    """Extract all weapons and gear/relic sets from JSON to build the artifact pool."""
    pool = {}
    for char in self.char_data:
      game = str(char.get("game", "unknown")).upper()
      owner = str(char.get("name", "Unknown")).strip()

      # Read weapons list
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

      # Read sets list (supports {"name": "...", "pieces": 4} or string)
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
    """Save locally and push to GitHub so progress persists across Render restarts."""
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
            print(f"[MuseumGame] GitHub sync error ({put_resp.status}): {err_text}")
    except Exception as e:
      print(f"[MuseumGame] GitHub connection error: {e}")

  def _get_player(self, user_id: str, data: dict):
    if user_id not in data:
      data[user_id] = {
          "coins": 500,
          "museum_lv": 1,  # Max display slots = museum_lv + 2
          "dig_lv": 1,     # Increases fragment drop rate per hour
          "dig_start": None,
          "fragments": {},
          "completed": [],
          "displayed": [],
      }
    # Keep only valid items currently present in the artifact pool
    data[user_id]["displayed"] = [
        i for i in data[user_id]["displayed"] if i in self.artifact_pool
    ]
    return data[user_id]

  def _calculate_synergy(self, displayed_items: list) -> float:
    """Grants x1.25+ bonus if 2 or more artifacts belonging to the same character are displayed."""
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

  # ==================== COMMAND 1: /dig ====================
  @app_commands.command(
      name="dig",
      description="Send your expedition team to excavate artifacts (AFK)",
  )
  async def dig(self, interaction: discord.Interaction):
    if not self.artifact_pool:
      return await interaction.response.send_message(
          "❌ No character data found in the game folders!",
          ephemeral=True,
      )

    data = self._load_saves()
    uid = str(interaction.user.id)
    player = self._get_player(uid, data)

    if player["dig_start"] is not None:
      start_dt = datetime.fromisoformat(player["dig_start"])
      hours = (datetime.now() - start_dt).total_seconds() / 3600
      return await interaction.response.send_message(
          f"⛏️ Your expedition team has already been digging for **{hours:.1f}"
          " hours**!\nUse `/claim` to collect your rewards before starting a"
          " new expedition.",
          ephemeral=True,
      )

    player["dig_start"] = datetime.now().isoformat()
    await interaction.response.defer()
    await self._save_data(data)

    await interaction.followup.send(
        "🧭 **Expedition Started!** Your excavation team (Lv."
        f" {player['dig_lv']}) has set off across the multiverse.\nFeel free to"
        " close Discord and come back in **6–24 hours** with `/claim` to"
        " collect your loot!"
    )

  # ==================== COMMAND 2: /claim ====================
  @app_commands.command(
      name="claim",
      description="Collect excavated artifact fragments and museum revenue",
  )
  async def claim(self, interaction: discord.Interaction):
    if not self.artifact_pool:
      return await interaction.response.send_message(
          "❌ The artifact pool is currently empty!", ephemeral=True
      )

    data = self._load_saves()
    uid = str(interaction.user.id)
    player = self._get_player(uid, data)

    if player["dig_start"] is None:
      return await interaction.response.send_message(
          "❌ You haven't sent out an expedition team yet! Use `/dig` first.",
          ephemeral=True,
      )

    start_dt = datetime.fromisoformat(player["dig_start"])
    elapsed_hours = (datetime.now() - start_dt).total_seconds() / 3600
    capped_hours = min(elapsed_hours, 24.0)

    if capped_hours < 0.08:  # Minimum ~5 minutes
      return await interaction.response.send_message(
          "⏳ Your team just departed less than 5 minutes ago. Check back"
          " later!",
          ephemeral=True,
      )

    await interaction.response.defer()

    # 1. Calculate museum ticket revenue + expedition coins
    synergy = self._calculate_synergy(player["displayed"])
    hourly_income = (50 + len(player["displayed"]) * 45) * synergy + player[
        "dig_lv"
    ] * 30
    earned_coins = int(hourly_income * capped_hours)
    player["coins"] += earned_coins

    # 2. Calculate dropped artifact fragments
    num_drops = max(1, int((capped_hours / 2.0) * (1 + player["dig_lv"] * 0.25)))
    all_items = list(self.artifact_pool.keys())
    dropped_names = random.choices(all_items, k=num_drops)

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
        text="Use /dig to start a new run | /museum to upgrade & arrange"
        " displays"
    )
    await interaction.followup.send(embed=embed)

  # ==================== COMMAND 3: /museum ====================
  @app_commands.command(
      name="museum",
      description="View your museum, upgrade facilities, and arrange displays",
  )
  async def museum(self, interaction: discord.Interaction):
    data = self._load_saves()
    uid = str(interaction.user.id)
    player = self._get_player(uid, data)

    max_slots = player["museum_lv"] + 2
    synergy = self._calculate_synergy(player["displayed"])

    status_text = "Resting (Use `/dig` to start an expedition)"
    if player["dig_start"]:
      hours = (
          datetime.now() - datetime.fromisoformat(player["dig_start"])
      ).total_seconds() / 3600
      status_text = f"Excavating for **{hours:.1f} hours**"

    embed = discord.Embed(
        title=f"🏛️ {interaction.user.display_name}'s Multiverse Museum",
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
            f" {len(self.artifact_pool)}** artifacts"
        ),
        inline=False,
    )

    view = MuseumControlView(self, uid)
    await interaction.response.send_message(embed=embed, view=view)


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
