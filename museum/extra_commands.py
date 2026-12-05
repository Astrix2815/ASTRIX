import discord
from discord.ext import commands


class ExtraMuseumCommands(commands.Cog):

  def __init__(self, bot: commands.Bot):
    self.bot = bot

  def _get_museum(self):
    return self.bot.get_cog("MuseumGame")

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
    await ctx.send(
        f"📌 **{ctx.author.display_name} Quick Stats**\n"
        f"• Museum: **Lv.{player.get('museum_lv', 1)}** | Dig:"
        f" **Lv.{player.get('dig_lv', 1)}**\n"
        f"• Completed: **{len(player.get('completed', []))}** | Stones:"
        f" 🪨{stones.get('rough', 0)} / 💎{stones.get('astral', 0)} /"
        f" 🌟{stones.get('primordial', 0)}\n"
        f"• Shop Buffs/Passes Owned: **{len(owned)}**"
    )


async def setup(bot: commands.Bot):
  await bot.add_cog(ExtraMuseumCommands(bot))
