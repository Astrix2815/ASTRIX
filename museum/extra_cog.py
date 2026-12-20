from datetime import datetime
import asyncio
from functools import lru_cache
import re
import discord
from discord.ext import commands
from museum.abilities import format_character_display_name
from museum.views import SectionedTeamView
from museum.phone_mode import PhoneTextPager
from museum.config import is_allowed_gameplay_channel
from museum.ui_policy import interaction_is_done
from museum.i18n import localize_embed, localize_view, normalize_language, ui_text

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

  async def interaction_check(self, interaction: discord.Interaction) -> bool:
    if is_allowed_gameplay_channel(interaction.channel):
      return True
    if not interaction_is_done(interaction):
      museum = self._get_museum()
      try:
        data = await asyncio.to_thread(museum._load_saves) if museum is not None else {}
        player = museum._get_player(str(interaction.user.id), data) if museum is not None else {}
        language = normalize_language(player.get("language"))
      except Exception:
        language = "en"
      await interaction.response.send_message(
          ui_text(language, "🎮 Gameplay commands are only available in the designated ASTRIX game categories."),
          ephemeral=True,
      )
    return False

  async def cog_check(self, ctx: commands.Context) -> bool:
    if is_allowed_gameplay_channel(ctx.channel):
      return True
    await self._send(
        ctx,
        self._get_museum(),
        "🎮 Gameplay commands are only available in the designated ASTRIX game categories.",
    )
    return False

  def __init__(self, bot: commands.Bot):
    self.bot = bot

  async def _send(self, ctx, cog, content=None, **kwargs):
    """Send auxiliary command feedback, falling back if localization fails."""
    if cog is not None and hasattr(cog, "_send_localized"):
      try:
        return await cog._send_localized(ctx, content, **kwargs)
      except Exception:
        import logging
        logging.getLogger(__name__).exception(
            "Localized response failed for auxiliary command %s",
            getattr(ctx, "command", None),
        )
    # A localization/embed-processing failure must never make a command silent,
    # but its fallback still respects the player's saved language.
    language = "en"
    if cog is not None:
      try:
        snapshot_loader = getattr(cog, "_load_player_snapshot", None)
        if callable(snapshot_loader):
          player = await asyncio.to_thread(snapshot_loader, str(ctx.author.id))
        else:
          data = await asyncio.to_thread(cog._load_saves)
          player = cog._get_player(str(ctx.author.id), data)
        language = normalize_language((player or {}).get("language"))
      except Exception as exc:
        import logging
        logging.getLogger(__name__).warning(
            "Auxiliary command locale fallback failed: %s", type(exc).__name__
        )
    if isinstance(content, str):
      content = ui_text(language, content)
    if kwargs.get("embed") is not None:
      kwargs["embed"] = localize_embed(kwargs["embed"], language)
    if kwargs.get("embeds") is not None:
      kwargs["embeds"] = [localize_embed(embed, language) for embed in kwargs["embeds"]]
    view = kwargs.get("view")
    if view is not None:
      view.language = language
      localize_view(view, language)
    return await ctx.send(content, **kwargs)

  def _get_museum(self):
    return self.bot.get_cog("MuseumGame")

  def _command_cooldown_lines(self, ctx: commands.Context) -> list[str]:
    """Show per-user Discord command rate limits for prefix and slash invocations."""
    from types import SimpleNamespace

    lines: list[str] = []
    seen: set[str] = set()
    # Hybrid slash invocations have no discord.Message. CooldownMapping only
    # needs the author/guild/channel attributes used by its BucketType key.
    message = getattr(ctx, "message", None) or SimpleNamespace(
        author=ctx.author,
        guild=ctx.guild,
        channel=ctx.channel,
    )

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
      except (AttributeError, TypeError, ValueError):
        # An unsupported bucket type should not break the whole dashboard.
        retry = 0.0

      interval = float(getattr(cooldown, "per", 0.0) or 0.0)
      rate = int(getattr(cooldown, "rate", 1) or 1)
      limit = f"{rate} use(s) / {interval:g}s" if interval else f"{rate} use(s)"
      status = (
          f"⏳ `{self._format_duration(retry)}` remaining"
          if retry > 0
          else f"✅ Ready ({limit})"
      )
      lines.append(f"• **{name.title()}:** {status}")
    return lines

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
      name="guide",
      aliases=["manual"],
      description="Show the ASTRIX command guide and gameplay quick-start",
  )
  async def guide_cmd(self, ctx: commands.Context):
    cog = self._get_museum()
    language = "en"
    player = {}
    if cog is not None:
      try:
        data = cog._load_saves()
        player = cog._get_player(str(ctx.author.id), data)
        language = normalize_language(player.get("language"))
      except Exception:
        language = "en"

    embed = discord.Embed(
        title=ui_text(language, "✦ ASTRIX Field Guide"),
        description=ui_text(
            language,
            "Use prefix **\`a \`** (for example, \`a index\`) or the matching slash command. Start with \`a start\`, then choose a module.",
        ),
        color=discord.Color.from_rgb(155, 123, 255),
    )
    embed.add_field(
        name=ui_text(language, "📚 Index & Collection"),
        value=ui_text(
            language,
            "\`a index\` — browse Characters, Armaments, Curios and Geodes\n"
            "\`a unlock\` — view your restored entries and fragments\n"
            "\`a profile\` — open your curator dashboard\n"
            "\`a inventory\` / \`a progress\` — inspect items and progress",
        ),
        inline=False,
    )
    embed.add_field(
        name=ui_text(language, "🏛️ Museum & Team"),
        value="\n".join((
            ui_text(language, "`a museum` — curate your restored ASTRIX Curios only"),
            ui_text(language, "`a team` — manage your character lineup"),
            ui_text(language, "`a team equip <character> | <armament>` — equip a restored Armament"),
            ui_text(language, "`a team unequip <character>` — remove its Armament"),
        )),
        inline=False,
    )
    embed.add_field(
        name=ui_text(language, "🎲 Gameplay & Rewards"),
        value=ui_text(
            language,
            "\`a pull [count] [coins|shards]\` — open Supply Crates\n"
            "\`a dig\` → \`a claim\` — start and claim an expedition\n"
            "\`a geode\` / \`a crack\` — buy, select and crack Rough, Astral or event-only Primordial stones\n"
            "\`a daily\`, \`a quest\`, \`a shop\`, \`a ach\`, \`a title\`",
        ),
        inline=False,
    )
    embed.add_field(
        name=ui_text(language, "⚙️ Help & Status"),
        value="\n".join((
            ui_text(language, "`a cooldown` — view cooldowns, events and command rate limits"),
            ui_text(language, "`a help` — browse the command list"),
            ui_text(language, "The Museum displays Curios only. Characters and Armaments are managed in Index, Unlock and Inventory."),
        )),
        inline=False,
    )
    embed.set_footer(text=ui_text(language, "ASTRIX • Explore the Multiverse Archive"))
    if player.get("phone_mode"):
      phone_view = PhoneTextPager(
          requester_id=ctx.author.id,
          title=ui_text(language, "ASTRIX — Field Guide"),
          description=ui_text(language, "Quick command reference. Use prefix a or the matching slash command."),
          entries=[
              ui_text(language, "Index & Collection — a index, a unlock, a profile, a inventory, a progress"),
              ui_text(language, "Museum & Team — a museum, a team, a team equip, a team unequip"),
              ui_text(language, "Gameplay & Rewards — a pull, a dig, a claim, a geode, a crack, a daily, a quest, a shop, a ach, a title"),
              ui_text(language, "Help & Status — a cooldown, a help, a phone, a language"),
          ],
          per_page=4,
          language=language,
      )
      message = await self._send(ctx, cog, embed=phone_view.build_embed(), view=phone_view)
      phone_view.message = message
      return message
    return await self._send(ctx, cog, embed=localize_embed(embed, language))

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
      return await self._send(ctx, cog, "❌ Museum module is not loaded yet.")
    if ctx.interaction and not interaction_is_done(ctx.interaction):
      await ctx.defer()
    cog._sync_character_registry()
    async with cog._user_lock(ctx.author.id):
      data = cog._load_saves()
      player = cog._get_player(str(ctx.author.id), data)
      logs = cog._auto_equip_best_armaments(player, team_only=True)
      await cog._save_data(data)
    view = SectionedTeamView(
        cog,
        ctx.author.id,
        player,
        display_name=ctx.author.display_name,
    )
    view.message = await self._send(ctx, cog, files=view.banner_files, view=view)
    if logs:
      await self._send(ctx, cog, "\n".join(logs), delete_after=20)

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
      return await self._send(ctx, cog, "❌ Museum module is not loaded yet.")
    if slot < 1 or slot > 4:
      return await self._send(ctx, cog, "❌ Slot must be between **1** and **4**.")

    cog._sync_character_registry()
    char_disp = self._resolve_character(cog, character_name)
    if not char_disp:
      return await self._send(ctx, cog, f"❌ Unknown character `{character_name}`.")

    error = None
    async with cog._user_lock(ctx.author.id):
      data = cog._load_saves()
      player = cog._get_player(str(ctx.author.id), data)
      if not self._is_unlocked(cog, player, char_disp):
        error = f"❌ You haven't restored **{char_disp}** (`3/3`) yet!"
      else:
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
          error = (
              f"❌ **{char_disp}** is already assigned to"
              f" **Slot {duplicate_slot + 1}**."
          )
        else:
          team[slot - 1] = char_disp
          player["team"] = team
          await cog._save_data(data)
    if error:
      return await self._send(ctx, cog, error)
    await self._send(ctx, cog, f"✅ Set **Slot {slot}** to **{char_disp}**!")

  @team_cmd.command(
      name="equip",
      aliases=["wep", "weapon", "arm"],
      description="Equip an unlocked Armament onto a character",
  )
  async def team_equip_cmd(self, ctx: commands.Context, *, args: str = ""):
    cog = self._get_museum()
    if not cog:
      return await self._send(ctx, cog, "❌ Museum module is not loaded yet.")
    raw = (args or "").strip()
    if not raw or ("|" not in raw and len(raw.split()) < 2):
      return await self._send(ctx, cog, 
          "❌ Usage: `a team equip <character> | <armament>` (e.g. `a team"
          " equip Firefly | Whereabouts Should Dreams Rest`)."
      )
    if "|" in raw:
      c_part, w_part = [p.strip() for p in raw.split("|", 1)]
    else:
      parts = raw.split()
      c_part, w_part = parts[0], " ".join(parts[1:])

    cog._sync_character_registry()
    c_disp = self._resolve_character(cog, c_part)
    if not c_disp:
      return await self._send(ctx, cog, f"❌ Unknown character `{c_part}`.")

    arm_name = self._resolve_armament(cog, w_part)
    if not arm_name:
      return await self._send(ctx, cog, f"❌ Unknown armament `{w_part}`.")

    error = None
    async with cog._user_lock(ctx.author.id):
      data = cog._load_saves()
      player = cog._get_player(str(ctx.author.id), data)
      if not self._is_unlocked(cog, player, c_disp):
        error = f"❌ You haven't restored **{c_disp}** (`3/3`) yet!"
      elif not self._is_unlocked(cog, player, arm_name):
        error = f"❌ You haven't restored **{arm_name}** (`3/3`) yet!"
      else:
        eq_map = player.setdefault("equipped_armaments", {})
        c_norm = _norm_slug(format_character_display_name(c_disp))
        for k in [
            k for k in eq_map
            if _norm_slug(format_character_display_name(str(k))) == c_norm
        ]:
          del eq_map[k]
        eq_map[c_disp] = arm_name
        await cog._save_data(data)
    if error:
      return await self._send(ctx, cog, error)
    await self._send(ctx, cog, f"⚔️ Equipped **{arm_name}** onto **{c_disp}**!")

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
      return await self._send(ctx, cog, "❌ Museum module is not loaded yet.")
    if not character_name.strip():
      return await self._send(ctx, cog, "❌ Usage: `a team unequip <character>`.")

    cog._sync_character_registry()
    c_disp = (
        self._resolve_character(cog, character_name)
        or format_character_display_name(character_name.strip())
    )
    c_norm = _norm_slug(format_character_display_name(c_disp))
    async with cog._user_lock(ctx.author.id):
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
      return await self._send(ctx, cog, 
          f"🔓 Unequipped **{removed}** from **{c_disp}**."
      )
    return await self._send(ctx, cog, f"ℹ️ No armament equipped on **{c_disp}**.")

  @team_cmd.command(
      name="clear",
      description="Clear all characters from your team",
  )
  async def team_clear_cmd(self, ctx: commands.Context):
    cog = self._get_museum()
    if not cog:
      return await self._send(ctx, cog, "❌ Museum module is not loaded yet.")
    async with cog._user_lock(ctx.author.id):
      data = cog._load_saves()
      player = cog._get_player(str(ctx.author.id), data)
      player["team"] = []
      player["equipped_armaments"] = {}
      await cog._save_data(data)
    await self._send(ctx, cog, "🗑️ Cleared your active team and equipped armaments!")


async def setup(bot: commands.Bot):
  await bot.add_cog(ExtraMuseumCommands(bot))
