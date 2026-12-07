import asyncio
import json
import os
import re
import time
import unicodedata
from urllib.parse import unquote
from aiohttp import web
import discord
from discord.ext import commands

# ===================== CONFIG =====================
TOKEN = os.getenv("DISCORD_TOKEN") or os.getenv("BOT_TOKEN")
PREFIX = os.getenv("BOT_PREFIX", "a ")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
GUILD_ID = int(os.getenv("GUILD_ID", "0"))
STATUS_TEXT = os.getenv("BOT_STATUS", "a help • ASTRIX")
CHARACTER_DATA_FILE = os.getenv("CHARACTER_DATA_FILE", "characters_data.json")
TEAM_DATA_FILE = os.getenv("TEAM_DATA_FILE", "teams_data.json")
MUSEUM_EXTENSION = os.getenv("MUSEUM_EXTENSION", "museum.cog")
MUSEUM_EXTRA_EXTENSION = os.getenv(
    "MUSEUM_EXTRA_EXTENSION", "museum.extra_cog"
)
# ==================================================

INTENTS = discord.Intents.default()
INTENTS.message_content = True
INTENTS.members = True

bot = commands.Bot(
    command_prefix=commands.when_mentioned_or(PREFIX, "A "),
    intents=INTENTS,
    help_command=None,
    case_insensitive=True,
)
bot.owner_id = OWNER_ID if OWNER_ID else None

GAME_FOLDERS = {
    "hsr": "HSR",
    "honkai": "HSR",
    "starrail": "HSR",
    "honkaistarrail": "HSR",
    "wuwa": "Wuthering Waves",
    "wuthering": "Wuthering Waves",
    "wutheringwaves": "Wuthering Waves",
    "gi": "Genshin Impact",
    "genshin": "Genshin Impact",
    "genshinimpact": "Genshin Impact",
    "zzz": "Zenless Zone Zero",
    "zenless": "Zenless Zone Zero",
    "zenlesszonezero": "Zenless Zone Zero",
    "aether": "Aether Gazer",
    "aethergazer": "Aether Gazer",
    "ag": "Aether Gazer",
}

GAME_DISPLAY = {
    "hsr": "Honkai: Star Rail",
    "wuwa": "Wuthering Waves",
    "gi": "Genshin Impact",
    "zzz": "Zenless Zone Zero",
    "aether": "Aether Gazer",
}

GAME_ALIASES = {
    "hsr": "hsr",
    "honkai": "hsr",
    "starrail": "hsr",
    "honkaistarrail": "hsr",
    "wuwa": "wuwa",
    "wuthering": "wuwa",
    "wutheringwaves": "wuwa",
    "gi": "gi",
    "genshin": "gi",
    "genshinimpact": "gi",
    "zzz": "zzz",
    "zenless": "zzz",
    "zenlesszonezero": "zzz",
    "aether": "aether",
    "aethergazer": "aether",
    "ag": "aether",
}

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
_FILE_CACHE: dict[str, tuple[float, list[str]]] = {}
_FILE_CACHE_TTL = 30.0


def normalize_name(text: str) -> str:
  text = unicodedata.normalize("NFKD", text or "")
  text = "".join(ch for ch in text if not unicodedata.combining(ch))
  text = text.lower()
  text = re.sub(r"[^a-z0-9]+", "", text)
  return text


def load_json_file(path: str, default):
  if not path or not os.path.exists(path):
    return default
  try:
    with open(path, "r", encoding="utf-8") as f:
      data = json.load(f)
      return data if isinstance(data, type(default)) else default
  except Exception as e:
    print(f"[JSON Load Error] {path}: {e}")
    return default


def save_json_file(path: str, data):
  try:
    with open(path, "w", encoding="utf-8") as f:
      json.dump(data, f, ensure_ascii=False, indent=2)
  except Exception as e:
    print(f"[JSON Save Error] {path}: {e}")


CHARACTER_DB: dict[str, dict] = load_json_file(CHARACTER_DATA_FILE, {})
TEAM_DB: dict[str, list[dict]] = load_json_file(TEAM_DATA_FILE, {})


def _find_character_record(game_key: str, query: str) -> dict | None:
  game_entries = CHARACTER_DB.get(game_key)
  if not isinstance(game_entries, dict):
    return None

  q_norm = normalize_name(query)
  if not q_norm:
    return None

  for key, val in game_entries.items():
    if not isinstance(val, dict):
      continue
    candidates = [key, val.get("name", ""), *(val.get("aliases") or [])]
    if any(normalize_name(c) == q_norm for c in candidates if c):
      merged = dict(val)
      merged.setdefault("name", key)
      return merged

  for key, val in game_entries.items():
    if not isinstance(val, dict):
      continue
    candidates = [key, val.get("name", ""), *(val.get("aliases") or [])]
    if any(
        q_norm in normalize_name(c) or normalize_name(c) in q_norm
        for c in candidates
        if c
    ):
      merged = dict(val)
      merged.setdefault("name", key)
      return merged

  return None


def _build_character_build_embed(
    game_key: str, char_name: str, record: dict | None, image_filename: str | None
) -> discord.Embed:
  title_name = (
      record.get("name")
      if record and record.get("name")
      else char_name.title()
  )
  game_label = GAME_DISPLAY.get(game_key, game_key.upper())
  embed = discord.Embed(
      title=f"{title_name} — {game_label} Build",
      color=discord.Color.blurple(),
  )

  if record:
    role = record.get("role") or record.get("path") or record.get("element")
    rarity = record.get("rarity")
    meta_parts = []
    if rarity:
      meta_parts.append(f"**Rarity:** {rarity}")
    if role:
      meta_parts.append(f"**Role / Path:** {role}")
    if meta_parts:
      embed.description = " • ".join(meta_parts)

    weapons = record.get("weapons") or record.get("best_weapons") or []
    if isinstance(weapons, list) and weapons:
      embed.add_field(
          name="Best Weapons / Light Cones",
          value="\n".join(f"• {w}" for w in weapons[:5]),
          inline=False,
      )

    sets_info = record.get("sets") or record.get("relics") or []
    if isinstance(sets_info, list) and sets_info:
      embed.add_field(
          name="Sets / Relics / Echoes",
          value="\n".join(f"• {s}" for s in sets_info[:5]),
          inline=False,
      )

    stats = record.get("stats") or record.get("main_stats") or {}
    if isinstance(stats, dict) and stats:
      stat_lines = [f"• **{k}:** {v}" for k, v in list(stats.items())[:8]]
      embed.add_field(
          name="Target Stats / Main Stats",
          value="\n".join(stat_lines),
          inline=False,
      )
    elif isinstance(stats, list) and stats:
      embed.add_field(
          name="Target Stats / Main Stats",
          value="\n".join(f"• {s}" for s in stats[:8]),
          inline=False,
      )

    notes = record.get("notes") or record.get("rotation") or record.get("tip")
    if notes:
      embed.add_field(name="Notes", value=str(notes)[:1024], inline=False)
  else:
    embed.description = (
        f"Showing build card for **{title_name}** (`{CHARACTER_DATA_FILE}`"
        " has no custom stat entry yet)."
    )

  if image_filename:
    embed.set_image(url=f"attachment://{image_filename}")

  return embed


def _build_team_embed(game_key: str, teams: list[dict]) -> discord.Embed:
  game_label = GAME_DISPLAY.get(game_key, game_key.upper())
  embed = discord.Embed(
      title=f"{game_label} — Team Compositions",
      color=discord.Color.teal(),
  )
  if not teams:
    embed.description = (
        f"No saved teams for **{game_label}** yet. Use `a team add {game_key}"
        " <Team Name> | <Char 1, Char 2, ...>` to add one."
    )
    return embed

  for idx, t in enumerate(teams[:10], start=1):
    name = t.get("name") or f"Team {idx}"
    members = t.get("members") or []
    note = t.get("note") or ""
    val = ", ".join(members) if members else "No members listed"
    if note:
      val += f"\n*{note}*"
    embed.add_field(name=f"{idx}. {name}", value=val, inline=False)
  return embed


def get_base_dir() -> str:
  return os.path.dirname(os.path.abspath(__file__))


def _get_game_files(game_key: str) -> list[str]:
  folder_name = GAME_FOLDERS.get(game_key)
  if not folder_name:
    return []
  base_dir = get_base_dir()
  target_dir = os.path.join(base_dir, folder_name)
  if not os.path.isdir(target_dir):
    return []

  now = time.monotonic()
  cached = _FILE_CACHE.get(target_dir)
  if cached and (now - cached[0]) < _FILE_CACHE_TTL:
    return cached[1]

  found: list[str] = []
  for root, _, files in os.walk(target_dir):
    for fn in files:
      ext = os.path.splitext(fn)[1].lower()
      if ext in IMAGE_EXTS:
        found.append(os.path.join(root, fn))
  found.sort(key=lambda p: os.path.basename(p).lower())
  _FILE_CACHE[target_dir] = (now, found)
  return found


def find_character_image(game_key: str, query: str) -> str | None:
  files = _get_game_files(game_key)
  if not files:
    return None

  q_norm = normalize_name(query)
  if not q_norm:
    return None

  for path in files:
    stem = os.path.splitext(os.path.basename(path))[0]
    if normalize_name(stem) == q_norm:
      return path

  for path in files:
    stem = os.path.splitext(os.path.basename(path))[0]
    if q_norm in normalize_name(stem):
      return path

  return None


def list_characters(game_key: str) -> list[str]:
  files = _get_game_files(game_key)
  names: list[str] = []
  seen: set[str] = set()
  for path in files:
    stem = os.path.splitext(os.path.basename(path))[0]
    clean = re.sub(r"[_-]+", " ", stem).strip()
    key = normalize_name(clean)
    if key and key not in seen:
      seen.add(key)
      names.append(clean)
  return names


async def handle_game_lookup(
    ctx: commands.Context, game_key: str, query: str | None
):
  if not query or not query.strip():
    chars = list_characters(game_key)
    label = GAME_DISPLAY.get(game_key, game_key.upper())
    if not chars:
      folder = GAME_FOLDERS.get(game_key, game_key)
      await ctx.send(
          f"No character images found in folder `{folder}/` for **{label}**."
      )
      return

    preview = ", ".join(chars[:40])
    extra = f"\n...and {len(chars) - 40} more." if len(chars) > 40 else ""
    await ctx.send(
        f"**{label} Roster ({len(chars)}):**\n{preview}{extra}\n\nUse"
        f" `{PREFIX}{game_key} <character name>` to view a build."
    )
    return

  record = _find_character_record(game_key, query)
  lookup_term = record["name"] if record and record.get("name") else query
  img_path = find_character_image(game_key, lookup_term) or find_character_image(
      game_key, query
  )

  if not img_path and not record:
    await ctx.send(
        f"Could not find character or build data for **`{query}`** in"
        f" **{GAME_DISPLAY.get(game_key, game_key.upper())}**."
    )
    return

  discord_file = None
  filename = None
  if img_path and os.path.exists(img_path):
    filename = os.path.basename(img_path)
    discord_file = discord.File(img_path, filename=filename)

  embed = _build_character_build_embed(game_key, query, record, filename)
  if discord_file:
    await ctx.send(embed=embed, file=discord_file)
  else:
    await ctx.send(embed=embed)


def is_owner_user(user: discord.abc.User) -> bool:
  if OWNER_ID and user.id == OWNER_ID:
    return True
  return False


class OwnerSecretModal(discord.ui.Modal, title="Owner Secret Console"):
  command_input = discord.ui.TextInput(
      label="Secret Command",
      placeholder=(
          "e.g. status | sync | reload | setstatus <text> | addteam <game>"
          " <name> | <c1,c2>"
      ),
      style=discord.TextStyle.paragraph,
      required=True,
      max_length=500,
  )

  def __init__(self, target_user_id: int):
    super().__init__()
    self.target_user_id = target_user_id

  async def on_submit(self, interaction: discord.Interaction):
    if interaction.user.id != self.target_user_id or not is_owner_user(
        interaction.user
    ):
      await interaction.response.send_message(
          "Unauthorized.", ephemeral=True
      )
      return

    raw = self.command_input.value.strip()
    low = raw.lower()

    if low == "status":
      guild_count = len(bot.guilds)
      latency_ms = round(bot.latency * 1000)
      await interaction.response.send_message(
          f"Guilds: **{guild_count}** | Latency: **{latency_ms}ms** | Prefix:"
          f" `{PREFIX}`",
          ephemeral=True,
      )
      return

    if low == "sync":
      await interaction.response.defer(ephemeral=True)
      try:
        if GUILD_ID:
          guild_obj = discord.Object(id=GUILD_ID)
          bot.tree.copy_global_to(guild=guild_obj)
          synced = await bot.tree.sync(guild=guild_obj)
          await interaction.followup.send(
              f"Synced **{len(synced)}** slash commands to guild `{GUILD_ID}`.",
              ephemeral=True,
          )
        else:
          synced = await bot.tree.sync()
          await interaction.followup.send(
              f"Synced **{len(synced)}** global slash commands.",
              ephemeral=True,
          )
      except Exception as e:
        await interaction.followup.send(f"Sync failed: `{e}`", ephemeral=True)
      return

    if low == "reload":
      await interaction.response.defer(ephemeral=True)
      global CHARACTER_DB, TEAM_DB
      CHARACTER_DB = load_json_file(CHARACTER_DATA_FILE, {})
      TEAM_DB = load_json_file(TEAM_DATA_FILE, {})
      _FILE_CACHE.clear()
      msg = (
          f"Reloaded `{CHARACTER_DATA_FILE}`"
          f" ({sum(len(v) for v in CHARACTER_DB.values() if isinstance(v, dict))}"
          f" entries) & `{TEAM_DATA_FILE}`."
      )
      if MUSEUM_EXTENSION:
        try:
          await bot.reload_extension(MUSEUM_EXTENSION)
          msg += f"\nReloaded extension `{MUSEUM_EXTENSION}`."
        except commands.ExtensionNotLoaded:
          try:
            await bot.load_extension(MUSEUM_EXTENSION)
            msg += f"\nLoaded extension `{MUSEUM_EXTENSION}`."
          except Exception as e:
            msg += f"\nFailed loading `{MUSEUM_EXTENSION}`: `{e}`"
        except Exception as e:
          msg += f"\nFailed reloading `{MUSEUM_EXTENSION}`: `{e}`"
      if MUSEUM_EXTRA_EXTENSION:
        try:
          await bot.reload_extension(MUSEUM_EXTRA_EXTENSION)
          msg += f"\nReloaded extension `{MUSEUM_EXTRA_EXTENSION}`."
        except commands.ExtensionNotLoaded:
          try:
            await bot.load_extension(MUSEUM_EXTRA_EXTENSION)
            msg += f"\nLoaded extension `{MUSEUM_EXTRA_EXTENSION}`."
          except Exception as e:
            msg += f"\nFailed loading `{MUSEUM_EXTRA_EXTENSION}`: `{e}`"
        except Exception as e:
          msg += f"\nFailed reloading `{MUSEUM_EXTRA_EXTENSION}`: `{e}`"
      await interaction.followup.send(msg, ephemeral=True)
      return

    if low.startswith("setstatus "):
      new_status = raw[10:].strip()
      if new_status:
        await bot.change_presence(activity=discord.Game(name=new_status))
        await interaction.response.send_message(
            f"Updated status to **{new_status}**.", ephemeral=True
        )
      else:
        await interaction.response.send_message(
            "Status text cannot be empty.", ephemeral=True
        )
      return

    if low.startswith("addteam "):
      payload = raw[8:].strip()
      if "|" not in payload or " " not in payload:
        await interaction.response.send_message(
            "Format: `addteam <game> <Team Name> | <Char 1, Char 2, ...>`",
            ephemeral=True,
        )
        return
      first_space = payload.find(" ")
      g_token = GAME_ALIASES.get(normalize_name(payload[:first_space]))
      rest = payload[first_space + 1 :].strip()
      if not g_token or "|" not in rest:
        await interaction.response.send_message(
            "Invalid game or missing `|` separator.", ephemeral=True
        )
        return
      t_name, members_raw = [x.strip() for x in rest.split("|", 1)]
      members = [m.strip() for m in members_raw.split(",") if m.strip()]
      TEAM_DB.setdefault(g_token, []).append(
          {"name": t_name, "members": members}
      )
      save_json_file(TEAM_DATA_FILE, TEAM_DB)
      await interaction.response.send_message(
          f"Added team **{t_name}** to **{GAME_DISPLAY[g_token]}**.",
          ephemeral=True,
      )
      return

    await interaction.response.send_message(
        f"Unknown secret command: `{raw}`", ephemeral=True
    )


class OwnerSecretView(discord.ui.View):

  def __init__(self, owner_user_id: int):
    super().__init__(timeout=120)
    self.owner_user_id = owner_user_id

  async def interaction_check(self, interaction: discord.Interaction) -> bool:
    if interaction.user.id != self.owner_user_id or not is_owner_user(
        interaction.user
    ):
      await interaction.response.send_message(
          "This panel is restricted to the bot owner.", ephemeral=True
      )
      return False
    return True

  @discord.ui.button(
      label="Open Console", style=discord.ButtonStyle.danger, emoji="🔐"
  )
  async def open_console(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(
        OwnerSecretModal(self.owner_user_id)
    )

  @discord.ui.button(
      label="Reload Data & Cog",
      style=discord.ButtonStyle.secondary,
      emoji="🔄",
  )
  async def reload_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.defer(ephemeral=True)
    global CHARACTER_DB, TEAM_DB
    CHARACTER_DB = load_json_file(CHARACTER_DATA_FILE, {})
    TEAM_DB = load_json_file(TEAM_DATA_FILE, {})
    _FILE_CACHE.clear()
    msg = (
        f"Reloaded `{CHARACTER_DATA_FILE}` and `{TEAM_DATA_FILE}`."
    )
    if MUSEUM_EXTENSION:
      try:
        await bot.reload_extension(MUSEUM_EXTENSION)
        msg += f"\nReloaded `{MUSEUM_EXTENSION}`."
      except commands.ExtensionNotLoaded:
        try:
          await bot.load_extension(MUSEUM_EXTENSION)
          msg += f"\nLoaded `{MUSEUM_EXTENSION}`."
        except Exception as e:
          msg += f"\nExtension load error: `{e}`"
      except Exception as e:
        msg += f"\nExtension reload error: `{e}`"
    if MUSEUM_EXTRA_EXTENSION:
      try:
        await bot.reload_extension(MUSEUM_EXTRA_EXTENSION)
        msg += f"\nReloaded `{MUSEUM_EXTRA_EXTENSION}`."
      except commands.ExtensionNotLoaded:
        try:
          await bot.load_extension(MUSEUM_EXTRA_EXTENSION)
          msg += f"\nLoaded `{MUSEUM_EXTRA_EXTENSION}`."
        except Exception as e:
          msg += f"\nExtension load error: `{e}`"
      except Exception as e:
        msg += f"\nExtension reload error: `{e}`"
    await interaction.followup.send(msg, ephemeral=True)


def build_main_help_embed() -> discord.Embed:
  embed = discord.Embed(
      title="ASTRIX — Command Guide",
      description=(
          f"Use prefix `{PREFIX}` (case-insensitive) or slash commands `/`. "
          "Select a category below to inspect commands."
      ),
      color=discord.Color.gold(),
  )
  embed.add_field(
      name="Character Builds & Rosters",
      value=(
          f"`{PREFIX}hsr [char]` • `{PREFIX}wuwa [char]` • `{PREFIX}gi"
          f" [char]` • `{PREFIX}zzz [char]` • `{PREFIX}aether [char]`"
      ),
      inline=False,
  )
  embed.add_field(
      name="Teams & Guides",
      value=(
          f"`{PREFIX}teams <game>` • `{PREFIX}teamadd <game> <name> |"
          f" <c1,c2,...>` • `{PREFIX}help`"
      ),
      inline=False,
  )
  return embed


def build_builds_help_embed() -> discord.Embed:
  embed = discord.Embed(
      title="Builds & Roster Commands",
      description=(
          "Look up character cards and build entries across supported games."
      ),
      color=discord.Color.blurple(),
  )
  for alias, label in GAME_DISPLAY.items():
    embed.add_field(
        name=label,
        value=(
            f"`{PREFIX}{alias}` (list roster) or `{PREFIX}{alias} <name>`"
            " (view build)"
        ),
        inline=False,
    )
  return embed


def build_teams_help_embed() -> discord.Embed:
  embed = discord.Embed(
      title="Team Commands",
      description="View or save team compositions per game.",
      color=discord.Color.teal(),
  )
  embed.add_field(
      name="View Teams",
      value=f"`{PREFIX}teams <hsr|wuwa|gi|zzz|aether>`",
      inline=False,
  )
  embed.add_field(
      name="Add a Team",
      value=(
          f"`{PREFIX}teamadd <game> <Team Name> | <Member 1, Member 2, ...>`"
      ),
      inline=False,
  )
  return embed


class HelpMenuView(discord.ui.View):

  def __init__(self, author_id: int):
    super().__init__(timeout=180)
    self.author_id = author_id

  async def interaction_check(self, interaction: discord.Interaction) -> bool:
    if interaction.user.id != self.author_id:
      await interaction.response.send_message(
          "Only the command author can use these help buttons.", ephemeral=True
      )
      return False
    return True

  @discord.ui.button(
      label="Overview", style=discord.ButtonStyle.primary, emoji="📖"
  )
  async def overview_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.edit_message(
        embed=build_main_help_embed(), view=self
    )

  @discord.ui.button(
      label="Builds", style=discord.ButtonStyle.secondary, emoji="⚔️"
  )
  async def builds_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.edit_message(
        embed=build_builds_help_embed(), view=self
    )

  @discord.ui.button(
      label="Teams", style=discord.ButtonStyle.secondary, emoji="🛡️"
  )
  async def teams_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.edit_message(
        embed=build_teams_help_embed(), view=self
    )


@bot.event
async def on_ready():
  print(f"[ASTRIX Online] Logged in as {bot.user} (ID: {bot.user.id})")
  if STATUS_TEXT:
    await bot.change_presence(activity=discord.Game(name=STATUS_TEXT))


@bot.hybrid_command(
    name="help", description="Show ASTRIX commands and usage guide"
)
async def help_cmd(ctx: commands.Context):
  view = HelpMenuView(ctx.author.id)
  await ctx.send(embed=build_main_help_embed(), view=view)


@bot.hybrid_command(
    name="hsr", description="Look up Honkai: Star Rail roster or character build"
)
async def hsr_cmd(ctx: commands.Context, *, character: str = None):
  await handle_game_lookup(ctx, "hsr", character)


@bot.hybrid_command(
    name="wuwa", description="Look up Wuthering Waves roster or character build"
)
async def wuwa_cmd(ctx: commands.Context, *, character: str = None):
  await handle_game_lookup(ctx, "wuwa", character)


@bot.hybrid_command(
    name="gi", description="Look up Genshin Impact roster or character build"
)
async def gi_cmd(ctx: commands.Context, *, character: str = None):
  await handle_game_lookup(ctx, "gi", character)


@bot.hybrid_command(
    name="zzz", description="Look up Zenless Zone Zero roster or character build"
)
async def zzz_cmd(ctx: commands.Context, *, character: str = None):
  await handle_game_lookup(ctx, "zzz", character)


@bot.hybrid_command(
    name="aether", description="Look up Aether Gazer roster or character build"
)
async def aether_cmd(ctx: commands.Context, *, character: str = None):
  await handle_game_lookup(ctx, "aether", character)


@bot.hybrid_command(name="teams", description="View saved teams for a game")
async def teams_cmd(ctx: commands.Context, game: str = "hsr"):
  g_key = GAME_ALIASES.get(normalize_name(game))
  if not g_key:
    await ctx.send(
        f"Unknown game `{game}`. Choose from: `hsr`, `wuwa`, `gi`, `zzz`,"
        " `aether`."
    )
    return
  teams = TEAM_DB.get(g_key, [])
  await ctx.send(embed=_build_team_embed(g_key, teams))


@bot.hybrid_command(name="teamadd", description="Save a team composition")
async def teamadd_cmd(ctx: commands.Context, game: str, *, spec: str):
  g_key = GAME_ALIASES.get(normalize_name(game))
  if not g_key:
    await ctx.send(
        f"Unknown game `{game}`. Choose from: `hsr`, `wuwa`, `gi`, `zzz`,"
        " `aether`."
    )
    return
  if "|" not in spec:
    await ctx.send(
        f"Format: `{PREFIX}teamadd <game> <Team Name> | <Char 1, Char 2,"
        " ...>`"
    )
    return
  name_part, members_part = [x.strip() for x in spec.split("|", 1)]
  members = [m.strip() for m in members_part.split(",") if m.strip()]
  if not name_part or not members:
    await ctx.send("Please provide both a team name and at least one member.")
    return

  TEAM_DB.setdefault(g_key, []).append({"name": name_part, "members": members})
  save_json_file(TEAM_DATA_FILE, TEAM_DB)
  await ctx.send(
      f"Saved team **{name_part}** ({', '.join(members)}) for"
      f" **{GAME_DISPLAY[g_key]}**."
  )


@bot.command(name="secret", hidden=True)
async def secret_cmd(ctx: commands.Context):
  if not is_owner_user(ctx.author):
    return
  view = OwnerSecretView(ctx.author.id)
  try:
    await ctx.author.send(
        "Owner Secret Controls — click a button to open the console or reload"
        " data.",
        view=view,
    )
    if ctx.guild:
      await ctx.message.delete()
  except discord.Forbidden:
    await ctx.send(
        "Owner Secret Controls:", view=view, ephemeral=True
        if hasattr(ctx, "ephemeral")
        else True
    )


async def _start_health_server():
  port = int(os.getenv("PORT", "10000"))
  app = web.Application()

  async def health(request):
    return web.Response(text="OK")

  app.router.add_get("/", health)
  app.router.add_get("/health", health)
  runner = web.AppRunner(app)
  await runner.setup()
  site = web.TCPSite(runner, "0.0.0.0", port)
  await site.start()
  print(f"[Health Server] Listening on 0.0.0.0:{port}")


async def main():
  if not TOKEN:
    raise RuntimeError(
        "Missing bot token. Set DISCORD_TOKEN or BOT_TOKEN environment variable."
    )
  await _start_health_server()
  async with bot:
    if MUSEUM_EXTENSION:
      try:
        await bot.load_extension(MUSEUM_EXTENSION)
        print(f"[Extension Loaded] {MUSEUM_EXTENSION}")
      except Exception as e:
        print(f"[Extension Load Error] {MUSEUM_EXTENSION}: {e}")
    if MUSEUM_EXTRA_EXTENSION:
      try:
        await bot.load_extension(MUSEUM_EXTRA_EXTENSION)
        print(f"[Extension Loaded] {MUSEUM_EXTRA_EXTENSION}")
      except Exception as e:
        print(f"[Extension Load Error] {MUSEUM_EXTRA_EXTENSION}: {e}")
    await bot.start(TOKEN)


if __name__ == "__main__":
  try:
    asyncio.run(main())
  except KeyboardInterrupt:
    pass
