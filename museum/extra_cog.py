from datetime import datetime, timezone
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


class ExtraMuseumCommands(commands.Cog):

  def __init__(self, bot: commands.Bot):
    self.bot = bot

  def _get_museum(self):
    return self.bot.get_cog("MuseumGame")

  def _normalize_slug(self, text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").strip().lower())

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
      # Nếu là epoch timestamp (> 1e9)
      if val > 1_000_000_000:
        rem = val - now_ts
        return self._format_duration(rem) if rem > 0 else None
      # Nếu là thời điểm kết thúc theo giây hoặc duration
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

  def _build_cooldown_lines(self, cog, uid: str, player: dict, data: dict) -> list[str]:
    lines: list[str] = []

    # 1. Global Event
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

    # 2. Fissure Beacon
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

    # 3. Dig / Expedition
    dig_rem = self._find_first_remaining(
        [player, data],
        [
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

    # 4. Daily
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

    # 5. Vote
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

    # 6. Consumables / Buffs summary
    cons = player.get("consumables") or {}
    if isinstance(cons, dict) and cons:
      active_cons = [f"`{k}: x{v}`" for k, v in cons.items() if int(v or 0) > 0]
      if active_cons:
        lines.append(f"🎒 **Consumables:** {', '.join(active_cons[:6])}")

    return lines

  def _find_character_display_name(self, cog, query: str) -> str | None:
    raw_q = (query or "").strip()
    q_slug = self._normalize_slug(raw_q)
    if not q_slug:
      return None

    if q_slug in CHARACTER_ALIASES:
      return CHARACTER_ALIASES[q_slug]

    chars = getattr(cog, "char_data", None) or []
    for c in chars:
      if not isinstance(c, dict) or not c.get("name"):
        continue
      c_name = str(c["name"]).strip()
      c_slug = self._normalize_slug(c.get("slug") or c_name)
      if c_slug == q_slug or c_name.lower() == raw_q.lower():
        return format_character_display_name(c_name)

    pool = getattr(cog, "artifact_pool", None) or {}
    for name, info in pool.items():
      sec = str((info or {}).get("section") or "").lower()
      if sec != "characters":
        continue
      if name.lower() == raw_q.lower() or self._normalize_slug(name) == q_slug:
        return format_character_display_name(name)

    for c in chars:
      if not isinstance(c, dict) or not c.get("name"):
        continue
      c_name = str(c["name"]).strip()
      c_slug = self._normalize_slug(c.get("slug") or c_name)
      if q_slug in c_slug or raw_q.lower() in c_name.lower():
        return format_character_display_name(c_name)

    for name, info in pool.items():
      sec = str((info or {}).get("section") or "").lower()
      if sec != "characters":
        continue
      if q_slug in self._normalize_slug(name) or raw_q.lower() in name.lower():
        return format_character_display_name(name)

    return format_character_display_name(raw_q)

  def _find_pool_item_name(
      self, cog, query: str, allowed_sections: set[str] | None = None
  ) -> str | None:
    q = (query or "").strip().lower()
    if not q:
      return None
    q_norm = self._normalize_slug(q)
    pool = getattr(cog, "artifact_pool", None) or {}

    candidates = []
    for name, info in pool.items():
      sec = str((info or {}).get("section") or "").lower()
      if allowed_sections and sec not in allowed_sections:
        continue
      candidates.append(name)

    for name in candidates:
      if name.lower() == q or self._normalize_slug(name) == q_norm:
        return name
    for name in candidates:
      if name.lower().startswith(q) or self._normalize_slug(name).startswith(
          q_norm
      ):
        return name
    for name in candidates:
      if q in name.lower() or (
          q_norm and q_norm in self._normalize_slug(name)
      ):
        return name
    return None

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
      invoke_without_command=True,
      description=(
          "View or edit your 4-character horizontal team, abilities & armaments"
      ),
  )
  async def team_cmd(self, ctx: commands.Context):
    cog = self._get_museum()
    if not cog:
      return await ctx.send("❌ Museum module is not loaded yet.")
    data = cog._load_saves()
    player = cog._get_player(str(ctx.author.id), data)
    view = TeamView(
        cog,
        ctx.author.id,
        player,
        display_name=ctx.author.display_name,
    )
    embed, files = view.build_payload()
    await ctx.send(embed=embed, files=files, view=view)

  @team_cmd.command(
      name="set",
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

    char_disp = self._find_character_display_name(cog, character_name)
    if not char_disp:
      return await ctx.send("❌ Invalid character name.")

    data = cog._load_saves()
    uid = str(ctx.author.id)
    player = cog._get_player(uid, data)
    team = [
        format_character_display_name(x)
        for x in (player.get("team") or [])
        if x
    ][:4]
    while len(team) < 4:
      team.append(None)

    team[slot - 1] = char_disp
    player["team"] = [x for x in team if x][:4]
    await cog._save_data(data)

    view = TeamView(
        cog,
        ctx.author.id,
        player,
        display_name=ctx.author.display_name,
    )
    embed, files = view.build_payload()
    await ctx.send(
        content=f"✅ Updated **Slot {slot}** to **{char_disp}**.",
        embed=embed,
        files=files,
        view=view,
    )

  @team_cmd.command(
      name="equip",
      aliases=["wep", "weapon", "arm"],
      description="Equip an unlocked Armament onto a character",
  )
  async def team_equip_cmd(self, ctx: commands.Context, *, args: str = ""):
    cog = self._get_museum()
    if not cog:
      return await ctx.send("❌ Museum module is not loaded yet.")
    raw = (args or "").strip()
    if not raw or ("|" not in raw and len(raw.split()) < 2):
      return await ctx.send(
          "❌ Usage: `a team equip <character> | <armament>` (e.g. `a team"
          " equip Firefly | Whereabouts Should Dreams Rest`)."
      )
    if "|" in raw:
      c_part, w_part = [p.strip() for p in raw.split("|", 1)]
    else:
      parts = raw.split()
      c_part, w_part = parts[0], " ".join(parts[1:])

    c_disp = self._find_character_display_name(cog, c_part)
    if not c_disp:
      return await ctx.send(f"❌ Unknown character `{c_part}`.")

    arm_secs = {
        "armaments",
        "weapons",
        "light cones",
        "lightcones",
        "w-engines",
        "wengines",
        "signature",
        "signatures",
    }
    arm_name = self._find_pool_item_name(cog, w_part, arm_secs)
    if not arm_name:
      return await ctx.send(f"❌ Unknown armament `{w_part}`.")

    data = cog._load_saves()
    player = cog._get_player(str(ctx.author.id), data)
    completed_norms = {
        self._normalize_slug(x) for x in (player.get("completed") or [])
    }
    if self._normalize_slug(arm_name) not in completed_norms:
      return await ctx.send(
          f"❌ You haven't restored **{arm_name}** (`3/3`) yet!"
      )

    eq_map = player.setdefault("equipped_armaments", {})
    c_norm = self._normalize_slug(c_disp)
    for k in [k for k in eq_map if self._normalize_slug(k) == c_norm]:
      del eq_map[k]
    eq_map[c_disp] = arm_name
    await cog._save_data(data)

    view = TeamView(
        cog,
        ctx.author.id,
        player,
        display_name=ctx.author.display_name,
    )
    embed, files = view.build_payload()
    await ctx.send(
        content=f"⚔️ Equipped **{arm_name}** onto **{c_disp}**.",
        embed=embed,
        files=files,
        view=view,
    )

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

    c_disp = (
        self._find_character_display_name(cog, character_name)
        or character_name.strip()
    )
    c_norm = self._normalize_slug(c_disp)
    data = cog._load_saves()
    player = cog._get_player(str(ctx.author.id), data)
    eq = player.get("equipped_armaments") or {}

    removed = None
    for k in [k for k in list(eq.keys()) if self._normalize_slug(k) == c_norm]:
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
    await cog._save_data(data)
    await ctx.send("🗑️ Cleared your team slots.")


async def setup(bot: commands.Bot):
  await bot.add_cog(ExtraMuseumCommands(bot))
