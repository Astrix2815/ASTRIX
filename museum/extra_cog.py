from datetime import datetime
from functools import lru_cache
import re
import discord
from discord.ext import commands
from museum.abilities import format_character_display_name
from museum.views import TeamView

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


@lru_cache(maxsize=2048)
def _norm_slug(text: str) -> str:
  return re.sub(r"[^a-z0-9]", "", (text or "").strip().lower())


class ExtraMuseumCommands(commands.Cog):

  def __init__(self, bot: commands.Bot):
    self.bot = bot

  def _get_museum(self):
    return self.bot.get_cog("MuseumGame")

  def _format_duration(self, seconds: float) -> str:
    sec = max(0, int(seconds))
    if sec <= 0:
      return "0s"
    days, rem = divmod(sec, 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    parts = []
    if days:
      parts.append(f"{days}d")
    if hours:
      parts.append(f"{hours}h")
    if mins:
      parts.append(f"{mins}m")
    if secs and not days:
      parts.append(f"{secs}s")
    return " ".join(parts) if parts else "0s"

  def _parse_remaining_from_value(
      self, raw_val, default_cooldown_sec: int = 0
  ) -> str | None:
    if raw_val is None or raw_val is False:
      return None

    now_dt = datetime.now()
    now_ts = now_dt.timestamp()

    if isinstance(raw_val, (int, float)):
      val = float(raw_val)
      if val <= 0:
        return None
      if val > 1_000_000_000:
        rem = val - now_ts
        return self._format_duration(rem) if rem > 0 else None
      if default_cooldown_sec > 0 and val > default_cooldown_sec:
        rem = val - now_ts
        return self._format_duration(rem) if rem > 0 else None
      return self._format_duration(val)

    if isinstance(raw_val, str):
      s = raw_val.strip()
      if not s:
        return None
      try:
        num = float(s)
        return self._parse_remaining_from_value(num, default_cooldown_sec)
      except ValueError:
        pass
      try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is not None:
          now_aware = datetime.now(dt.tzinfo)
          rem = (dt - now_aware).total_seconds()
        else:
          rem = (dt - now_dt).total_seconds()
        return self._format_duration(rem) if rem > 0 else None
      except ValueError:
        return s

    return None

  def _find_first_remaining(
      self,
      sources: list[dict],
      keys: list[str],
      default_cooldown_sec: int = 0,
  ) -> str | None:
    for src in sources:
      if not isinstance(src, dict):
        continue
      for k in keys:
        if k in src and src[k]:
          rem = self._parse_remaining_from_value(
              src[k], default_cooldown_sec=default_cooldown_sec
          )
          if rem:
            return rem
    return None

  def _build_cooldown_lines(
      self, cog, uid: str, player: dict, data: dict
  ) -> list[str]:
    lines: list[str] = []

    if hasattr(cog, "_get_active_event"):
      ev = cog._get_active_event(data)
      if ev:
        ev_name = ev.get("name", "Global Event")
        mult = ev.get("multiplier", 1.0)
        t_left = ev.get("time_left") or "?"
        lines.append(
            f"🎉 **Global Event:** `{ev_name}` (`x{mult}`) — `{t_left}` left"
        )
      else:
        lines.append("🎉 **Global Event:** *None active*")

    if hasattr(cog, "_get_fissure_cooldown_left"):
      cd_fissure = cog._get_fissure_cooldown_left(data)
      lines.append(
          f"🏮 **Fissure Beacon:** ⏳ `{cd_fissure}`"
          if cd_fissure
          else "🏮 **Fissure Beacon:** ✅ Ready"
      )
    else:
      fissure_rem = self._find_first_remaining(
          [data, player],
          ["_fissure_cooldown_until", "fissure_cooldown_until", "last_fissure"],
          default_cooldown_sec=6 * 3600,
      )
      lines.append(
          f"🏮 **Fissure Beacon:** ⏳ `{fissure_rem}`"
          if fissure_rem
          else "🏮 **Fissure Beacon:** ✅ Ready"
      )

    dig_rem = self._find_first_remaining(
        [player, data],
        [
            "_dig_rest_until",
            "dig_cooldown_until",
            "dig_until",
            "expedition_end",
            "expedition_until",
            "last_dig",
        ],
    )
    if dig_rem:
      lines.append(f"⛏️ **Excavation / Dig:** ⏳ `{dig_rem}`")
    elif player.get("active_dig") or player.get("digging"):
      lines.append("⛏️ **Excavation / Dig:** 🔄 In Progress")
    else:
      lines.append("⛏️ **Excavation / Dig:** ✅ Ready")

    daily_rem = self._find_first_remaining(
        [player, data],
        ["daily_cooldown_until", "daily_until", "last_daily"],
        default_cooldown_sec=24 * 3600,
    )
    lines.append(
        f"🎁 **Daily Reward:** ⏳ `{daily_rem}`"
        if daily_rem
        else "🎁 **Daily Reward:** ✅ Ready"
    )

    vote_rem = self._find_first_remaining(
        [player, data],
        ["vote_cooldown_until", "vote_until", "last_vote"],
        default_cooldown_sec=12 * 3600,
    )
    lines.append(
        f"🗳️ **Vote Reward:** ⏳ `{vote_rem}`"
        if vote_rem
        else "🗳️ **Vote Reward:** ✅ Ready"
    )

    cons = player.get("consumables") or {}
    if isinstance(cons, dict) and cons:
      active_cons = [f"`{k}: x{v}`" for k, v in cons.items() if int(v or 0) > 0]
      if active_cons:
        lines.append(f"🎒 **Consumables:** {', '.join(active_cons[:6])}")

    return lines

  def _resolve_character(self, cog, query: str) -> str | None:
    if hasattr(cog, "_find_pool_entry"):
      name, _ = cog._find_pool_entry(query, {"characters"})
      if name:
        return name

    raw_q = (query or "").strip()
    q_slug = _norm_slug(raw_q)
    if not q_slug:
      return None
    if q_slug in CHARACTER_ALIASES:
      return CHARACTER_ALIASES[q_slug]

    pool = getattr(cog, "artifact_pool", None) or {}
    for name, info in pool.items():
      if str((info or {}).get("section") or "").lower() != "characters":
        continue
      if name.lower() == raw_q.lower() or _norm_slug(name) == q_slug:
        return format_character_display_name(name)
    for name, info in pool.items():
      if str((info or {}).get("section") or "").lower() != "characters":
        continue
      if q_slug in _norm_slug(name) or raw_q.lower() in name.lower():
        return format_character_display_name(name)
    return None

  def _resolve_armament(self, cog, query: str) -> str | None:
    if hasattr(cog, "_find_pool_entry"):
      name, _ = cog._find_pool_entry(query, ARMAMENT_SECTIONS)
      if name:
        return name

    q = (query or "").strip().lower()
    if not q:
      return None
    q_norm = _norm_slug(q)
    pool = getattr(cog, "artifact_pool", None) or {}
    candidates = [
        name
        for name, info in pool.items()
        if str((info or {}).get("section") or "").lower() in ARMAMENT_SECTIONS
    ]
    for name in candidates:
      if name.lower() == q or _norm_slug(name) == q_norm:
        return name
    for name in candidates:
      if name.lower().startswith(q) or _norm_slug(name).startswith(q_norm):
        return name
    for name in candidates:
      if q in name.lower() or (q_norm and q_norm in _norm_slug(name)):
        return name
    return None

  def _is_unlocked(self, cog, player: dict, item_name: str) -> bool:
    if hasattr(cog, "_is_completed_item"):
      return cog._is_completed_item(player, item_name)
    target = _norm_slug(item_name)
    return any(
        isinstance(x, str) and _norm_slug(x) == target
        for x in (player.get("completed") or [])
    )

  @commands.hybrid_command(
      name="cooldowns",
      aliases=["cd", "events"],
      description="View active global events, cooldowns & consumables",
  )
  async def cooldowns_cmd(self, ctx: commands.Context):
    cog = self._get_museum()
    if not cog:
      return await ctx.send("❌ Museum module is not loaded yet.")

    data = cog._load_saves()
    uid = str(ctx.author.id)
    player = cog._get_player(uid, data)

    if hasattr(cog, "get_cooldowns_lines"):
      lines = cog.get_cooldowns_lines(uid, player, data)
    else:
      lines = self._build_cooldown_lines(cog, uid, player, data)

    embed = discord.Embed(
        title=f"⏱️ {ctx.author.display_name} — Cooldowns & Events",
        description="\n".join(lines) or "*No cooldown data found.*",
        color=discord.Color.teal(),
    )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="guide",
      aliases=["help"],
      description="Show the ASTRIX command guide and gameplay quick-start",
  )
  async def guide_cmd(self, ctx: commands.Context):
    embed = discord.Embed(
        title="✦ ASTRIX Field Guide",
        description=(
            "Use prefix **`a `** (example: `a index`) or the matching slash command. "
            "Start with `a start` once, then choose a module below."
        ),
        color=discord.Color.from_rgb(155, 123, 255),
    )
    embed.add_field(
        name="📚 Index & Collection",
        value=(
            "`a index [name]` — browse Characters, Armaments, Curios and Geodes\\n"
            "`a unlock` — your restored Characters/Armaments and fragments\\n"
            "`a progress` / `a inv` — restoration progress and inventory"
        ),
        inline=False,
    )
    embed.add_field(
        name="🏛️ Museum Exhibition",
        value=(
            "`a museum` — browse your exhibition\\n"
            "`a museum auto` — curate eligible exhibits\\n"
            "`a museum upgrade` / `a museum max` — add pedestal capacity\\n"
            "**Museum displays Curios + Armaments only. Characters never appear here.**"
        ),
        inline=False,
    )
    embed.add_field(
        name="⚔️ Team & Armament Equipment",
        value=(
            "`a team` — edit the four-character lineup with the selectors\\n"
            "`a team set <slot> <character>` — assign a character\\n"
            "`a equip <character> | <armament>` — equip a restored Armament\\n"
            "`a unequip <character>` — remove that character's Armament\\n"
            "Example: `a equip Firefly | Whereabouts Should Dreams Rest`"
        ),
        inline=False,
    )
    embed.add_field(
        name="🎲 Gameplay",
        value=(
            "`a pull 10` or `a pull 10 shards` — summon\\n"
            "`a dig` → `a claim` — expedition and rewards\\n"
            "`a daily` / `a q` / `a shop` / `a ach` — daily play, quests, shop and titles"
        ),
        inline=False,
    )
    embed.set_footer(text="ASTRIX • Multiverse Archive")
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="stats",
      description="View quick summary of your Museum, geodes & shop buffs",
  )
  async def stats_cmd(self, ctx: commands.Context):
    cog = self._get_museum()
    if not cog:
      return await ctx.send("❌ Museum module is not loaded yet.")
    data = cog._load_saves()
    player = cog._get_player(str(ctx.author.id), data)
    stones = player.get("stones", {})
    owned = player.get("owned_items", [])
    team = [
        format_character_display_name(x)
        for x in (player.get("team") or [])
        if x
    ]
    title = player.get("equipped_title") or "None"
    await ctx.send(
        f"📌 **{ctx.author.display_name} Quick Stats** *(Tip: use `a p` for full"
        f" profile)*\n"
        f"• Title: `{title}` • Museum: **Lv.{player.get('museum_lv', 1)}** |"
        f" Dig: **Lv.{player.get('dig_lv', 1)}**\n"
        f"• Completed: **{len(player.get('completed', []))}** | Team:"
        f" **{len(team)}/4** | Stones: 🪨{stones.get('rough', 0)} /"
        f" 💎{stones.get('astral', 0)} / 🌟{stones.get('primordial', 0)}\n"
        f"• Shop Buffs/Passes Owned: **{len(owned)}**"
    )

  @commands.hybrid_group(
      name="team",
      aliases=["party", "squad"],
      invoke_without_command=True,
      description=(
          "View or edit your 4-character horizontal team, abilities & armaments"
      ),
  )
  async def team_cmd(self, ctx: commands.Context):
    cog = self._get_museum()
    if not cog:
      return await ctx.send("❌ Museum module is not loaded yet.")
    await ctx.defer()
    cog._sync_character_registry()
    data = cog._load_saves()
    player = cog._get_player(str(ctx.author.id), data)
    view = TeamView(
        cog,
        ctx.author.id,
        player,
        display_name=ctx.author.display_name,
    )
    if hasattr(view, "build_payload_async"):
      embed, files = await view.build_payload_async(player=player)
    else:
      embed, files = view.build_payload(player=player)
    await ctx.send(embed=embed, files=files, view=view)

  @team_cmd.command(
      name="set",
      aliases=["add", "slot"],
      description="Assign a character to a team slot (1-4)",
  )
  async def team_set_cmd(
      self, ctx: commands.Context, slot: int, *, character_name: str
  ):
    cog = self._get_museum()
    if not cog:
      return await ctx.send("❌ Museum module is not loaded yet.")
    if slot < 1 or slot > 4:
      return await ctx.send("❌ Slot must be between **1** and **4**.")

    cog._sync_character_registry()
    char_disp = self._resolve_character(cog, character_name)
    if not char_disp:
      return await ctx.send(f"❌ Unknown character `{character_name}`.")

    data = cog._load_saves()
    player = cog._get_player(str(ctx.author.id), data)
    if not self._is_unlocked(cog, player, char_disp):
      return await ctx.send(
          f"❌ You haven't restored **{char_disp}** (`3/3`) yet!"
      )

    raw_team = player.get("team")
    team = [
        format_character_display_name(x.strip())
        if isinstance(x, str) and x.strip()
        else ""
        for x in (raw_team[:4] if isinstance(raw_team, list) else [])
    ]
    team.extend([""] * (4 - len(team)))

    duplicate_slot = (
        cog._is_duplicate_in_team(team, char_disp, exclude_idx=slot - 1)
        if hasattr(cog, "_is_duplicate_in_team")
        else None
    )
    if duplicate_slot is not None:
      return await ctx.send(
          f"❌ **{char_disp}** is already assigned to **Slot {duplicate_slot + 1}**."
      )

    team[slot - 1] = char_disp
    player["team"] = team
    await cog._save_data(data)
    await ctx.send(f"✅ Set **Slot {slot}** to **{char_disp}**!")

  async def _equip_armament_action(self, ctx: commands.Context, args: str):
    cog = self._get_museum()
    if not cog:
      return await ctx.send("❌ Museum module is not loaded yet.")
    raw = (args or "").strip()
    c_part = w_part = ""
    if "|" in raw:
      c_part, w_part = [part.strip() for part in raw.split("|", 1)]
    else:
      # Also accept `a equip Firefly Whereabouts Should Dreams Rest`: match
      # the longest known character prefix so multi-word names stay intact.
      pool = getattr(cog, "artifact_pool", {}) or {}
      character_names = [
          format_character_display_name(str(name))
          for name, info in pool.items()
          if str((info or {}).get("section") or "").strip().lower() == "characters"
      ] + list(CHARACTER_ALIASES.values())
      for candidate in sorted(set(character_names), key=len, reverse=True):
        if raw.casefold().startswith(candidate.casefold() + " "):
          c_part = candidate
          w_part = raw[len(candidate):].strip()
          break
    if not c_part or not w_part:
      return await ctx.send(
          "❌ Usage: `a equip <character> | <armament>` (example: "
          "`a equip Firefly | Whereabouts Should Dreams Rest`). You can also "
          "omit `|` when the character name is recognised."
      )

    cog._sync_character_registry()
    c_disp = self._resolve_character(cog, c_part)
    if not c_disp:
      return await ctx.send(f"❌ Unknown character `{c_part}`.")
    arm_name = self._resolve_armament(cog, w_part)
    if not arm_name:
      return await ctx.send(f"❌ Unknown Armament `{w_part}`.")

    async with cog._user_lock(ctx.author.id):
      data = cog._load_saves()
      player = cog._get_player(str(ctx.author.id), data)
      if not self._is_unlocked(cog, player, c_disp):
        return await ctx.send(
            f"❌ You haven't restored **{c_disp}** (`3/3`) yet!"
        )
      if not self._is_unlocked(cog, player, arm_name):
        return await ctx.send(
            f"❌ You haven't restored **{arm_name}** (`3/3`) yet!"
        )
      eq_map = player.setdefault("equipped_armaments", {})
      c_norm = _norm_slug(format_character_display_name(c_disp))
      for key in list(eq_map):
        if _norm_slug(format_character_display_name(str(key))) == c_norm:
          del eq_map[key]
      eq_map[c_disp] = arm_name
      await cog._save_data(data)
    await ctx.send(f"⚔️ Equipped **{arm_name}** onto **{c_disp}**!")

  @team_cmd.command(
      name="equip",
      aliases=["wep", "weapon", "arm"],
      description="Equip an unlocked Armament onto a character",
  )
  async def team_equip_cmd(self, ctx: commands.Context, *, args: str = ""):
    return await self._equip_armament_action(ctx, args)

  @commands.hybrid_command(
      name="equip",
      aliases=["equip_armament", "equip_weapon", "arm_equip"],
      description="Equip an unlocked Armament onto a restored character",
  )
  async def equip_cmd(self, ctx: commands.Context, *, args: str = ""):
    return await self._equip_armament_action(ctx, args)

  @commands.hybrid_command(
      name="unequip",
      aliases=["unequip_armament", "remove_wep"],
      description="Unequip an Armament from a character",
  )
  async def unequip_cmd(
      self, ctx: commands.Context, *, character_name: str = ""
  ):
    cog = self._get_museum()
    if not cog:
      return await ctx.send("❌ Museum module is not loaded yet.")
    if not character_name.strip():
      return await ctx.send("❌ Usage: `a unequip <character>`.")
    cog._sync_character_registry()
    c_disp = (
        self._resolve_character(cog, character_name)
        or format_character_display_name(character_name.strip())
    )
    c_norm = _norm_slug(format_character_display_name(c_disp))
    async with cog._user_lock(ctx.author.id):
      data = cog._load_saves()
      player = cog._get_player(str(ctx.author.id), data)
      eq = player.setdefault("equipped_armaments", {})
      removed = None
      for key in list(eq):
        if _norm_slug(format_character_display_name(str(key))) == c_norm:
          removed = eq.pop(key)
          break
      if removed:
        await cog._save_data(data)
    if removed:
      return await ctx.send(f"🔓 Unequipped **{removed}** from **{c_disp}**.")
    return await ctx.send(f"ℹ️ No Armament equipped on **{c_disp}**.")

  @team_cmd.command(
      name="unequip",
      aliases=["remove_wep"],
      description="Unequip an Armament from a character",
  )
  async def team_unequip_cmd(
      self, ctx: commands.Context, *, character_name: str = ""
  ):
    cog = self._get_museum()
    if not cog:
      return await ctx.send("❌ Museum module is not loaded yet.")
    if not character_name.strip():
      return await ctx.send("❌ Usage: `a team unequip <character>`.")

    cog._sync_character_registry()
    c_disp = (
        self._resolve_character(cog, character_name)
        or format_character_display_name(character_name.strip())
    )
    c_norm = _norm_slug(format_character_display_name(c_disp))
    data = cog._load_saves()
    player = cog._get_player(str(ctx.author.id), data)
    eq = player.get("equipped_armaments") or {}

    removed = None
    for k in [
        k for k in list(eq.keys())
        if _norm_slug(format_character_display_name(str(k))) == c_norm
    ]:
      removed = eq.pop(k)
      break

    await cog._save_data(data)
    if removed:
      return await ctx.send(
          f"🔓 Unequipped **{removed}** from **{c_disp}**."
      )
    return await ctx.send(f"ℹ️ No armament equipped on **{c_disp}**.")

  @team_cmd.command(
      name="clear",
      description="Clear all characters from your team",
  )
  async def team_clear_cmd(self, ctx: commands.Context):
    cog = self._get_museum()
    if not cog:
      return await ctx.send("❌ Museum module is not loaded yet.")
    data = cog._load_saves()
    player = cog._get_player(str(ctx.author.id), data)
    player["team"] = []
    player["equipped_armaments"] = {}
    await cog._save_data(data)
    await ctx.send("🗑️ Cleared your active team and equipped armaments!")


async def setup(bot: commands.Bot):
  await bot.add_cog(ExtraMuseumCommands(bot))
