import os
import threading
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask

# 1. Cấu hình Web Server giữ bot sống trên Render / UptimeRobot
app = Flask(__name__)

@app.route("/")
def home():
    return "ASTRIX Bot is Online 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

# 2. Cấu hình Bot Discord (Hỗ trợ "/" và prefix chữ "a" / "a ")
GITHUB_RAW_BASE = "https://raw.githubusercontent.com/chillchill1825-png/ASTRIX/main"

intents = discord.Intents.default()
intents.message_content = True  # Bắt buộc bật trên Discord Developer Portal

bot = commands.Bot(
    command_prefix=["a ", "A ", "a", "A"],  # Nhận cả "abuild" lẫn "a build"
    intents=intents,
    case_insensitive=True
)

def create_build_embed(character: str) -> discord.Embed:
    clean_name = character.strip().lower().replace(" ", "-")
    image_url = f"{GITHUB_RAW_BASE}/{clean_name}.png"
    
    embed = discord.Embed(
        title=f"📊 Hướng dẫn Build: {character.title()}",
        color=discord.Color.red()
    )
    embed.set_image(url=image_url)
    embed.set_footer(text="ASTRIX Game Database")
    return embed

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Đã đăng nhập thành công: {bot.user} (Online 24/7)")

# Lệnh Slash: /build <tên_nhân_vật>
@bot.tree.command(name="build", description="Tra cứu thẻ hướng dẫn build nhân vật")
@app_commands.describe(character="Tên file ảnh nhân vật (viết thường, không dấu)")
async def build_slash(interaction: discord.Interaction, character: str):
    embed = create_build_embed(character)
    await interaction.response.send_message(embed=embed)

# Lệnh Prefix: abuild <tên_nhân_vật> hoặc a build <tên_nhân_vật>
@bot.command(name="build")
async def build_prefix(ctx: commands.Context, *, character: str):
    embed = create_build_embed(character)
    await ctx.send(embed=embed)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    bot.run(os.environ["DISCORD_TOKEN"])
