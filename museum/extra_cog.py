import re
import discord
from discord.ext import commands
from museum.views import TeamView


class ExtraMuseumCommands(commands.Cog):

  def __init__(self, bot: commands.Bot):
    self.bot = bot

  def _get_museum(self):
    return self.bot.get_cog("MuseumGame")

  def _normalize_slug(self, text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").strip().lower())

  def _find_character_slug(self, cog, query: str) -> str | None:
    q_slug = self._normalize_slug(query)
    if not q_slug:
      return None

    chars = getattr(cog, "char_data", None) or []
    for c in chars:
      if not isinstance(c, dict) or not c.get("name"):
        continue
      c_slug = c.get("slug") or self._normalize_slug(str(c["name"]))
      if c_slug == q_slug:
        return c_slug
    for c in chars:
      if not isinstance(c, dict) or not c.get("name"):
        continue
      c_slug = c.get("slug") or self._normalize_slug(str(c["name"]))
      if q_slug in c_slug:
        return c_slug
    return q_slug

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
    team = [x for x in (player.get("team") or []) if x]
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

    slug = self._find_character_slug(cog, character_name)
    if not slug:
      return await ctx.send("❌ Invalid character name.")

    data = cog._load_saves()
    uid = str(ctx.author.id)
    player = cog._get_player(uid, data)
    team = [x for x in (player.get("team") or []) if x][:4]
    while len(team) < 4:
      team.append(None)

    team[slot - 1] = slug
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
        content=f"✅ Updated **Slot {slot}** to **`{slug}`**.",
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

    c_slug = self._find_character_slug(cog, c_part)
    if not c_slug:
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

    player.setdefault("equipped_armaments", {})[c_slug] = arm_name
    await cog._save_data(data)

    view = TeamView(
        cog,
        ctx.author.id,
        player,
        display_name=ctx.author.display_name,
    )
    embed, files = view.build_payload()
    await ctx.send(
        content=f"⚔️ Equipped **{arm_name}** onto **`{c_slug}`**.",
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

    c_slug = self._find_character_slug(cog, character_name)
    data = cog._load_saves()
    player = cog._get_player(str(ctx.author.id), data)
    eq = player.get("equipped_armaments") or {}
    removed = eq.pop(c_slug, None) or eq.pop(
        self._normalize_slug(character_name), None
    )
    await cog._save_data(data)
    if removed:
      return await ctx.send(
          f"🔓 Unequipped **{removed}** from **`{c_slug or character_name}`**."
      )
    return await ctx.send(
        f"ℹ️ No armament equipped on **`{c_slug or character_name}`**."
    )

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
