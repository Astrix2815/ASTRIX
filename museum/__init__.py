from discord.ext import commands
from museum.cog import MuseumGame


async def setup(bot: commands.Bot):
  await bot.add_cog(MuseumGame(bot))
