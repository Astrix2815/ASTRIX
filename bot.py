import discord
from discord.ext import commands
from discord import app_commands
import os
import asyncio
from aiohttp import web

TOKEN = os.getenv("DISCORD_TOKEN")
PORT = int(os.getenv("PORT", "8080"))


class AstrixBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents, help_command=None)

    async def setup_hook(self):
        # Load cog Museum
        if os.path.exists("museum_cog.py"):
            await self.load_extension("museum_cog")
            print("✅ Đã load museum_cog.py")

        # Đồng bộ Slash Commands
        await self.tree.sync()
        print("✅ Đã đồng bộ Slash Commands toàn cục!")

    async def on_ready(self):
        print(f"🚀 Bot {self.user} đã online!")
        await self.change_presence(
            activity=discord.Game(name="/museum help | Khảo Cổ Gacha")
        )


bot = AstrixBot()


@bot.tree.command(name="help", description="Xem danh sách các tính năng chính của bot Astrix")
async def global_help(interaction: discord.Interaction):
    embed = discord.Embed(
        title="✨ Trợ Giúp Bot Astrix",
        description=(
            "🏛️ **Mini-Game Bảo Tàng & Khảo Cổ Gacha:**\n"
            "• Dùng `/museum help` để xem toàn bộ lệnh đào mảnh, đập đá khảo cổ, sự kiện ngẫu nhiên và bảng xếp hạng.\n"
            "• Dùng `/museum index` để lật trang tra cứu danh mục cổ vật."
        ),
        color=discord.Color.blue()
    )
    await interaction.response.send_message(embed=embed)


# ==========================================
# WEB SERVER NHỎ GIỮ BOT SỐNG TRÊN RENDER + UPTIMEROBOT
# ==========================================
async def health_check(request):
    return web.Response(text="Astrix Bot is alive!", status=200)


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    print(f"🌐 Web server ping đang chạy tại cổng {PORT}")


async def main():
    if not TOKEN:
        raise ValueError("❌ Thiếu biến môi trường DISCORD_TOKEN!")
    await start_web_server()
    async with bot:
        await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
