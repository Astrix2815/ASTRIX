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

GAME_INFO = {
    "gi": {"name": "Genshin Impact", "color": discord.Color.gold()},
    "hsr": {"name": "Honkai: Star Rail", "color": discord.Color.blue()},
    "wuwa": {"name": "Wuthering Waves", "color": discord.Color.teal()},
    "zzz": {"name": "Zenless Zone Zero", "color": discord.Color.orange()},
    "ae": {"name": "Arknights: Endfield", "color": discord.Color.light_grey()},
}

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(
    command_prefix=["a ", "A ", "a", "A"],
    intents=intents,
    case_insensitive=True
)

def create_game_embed(game_code: str, character: str) -> discord.Embed:
    clean_name = character.strip().lower().replace(" ", "-")
    image_url = f"{GITHUB_RAW_BASE}/{game_code}/{clean_name}.png"
    info = GAME_INFO[game_code]
    
    embed = discord.Embed(
        title=f"📊 [{info['name']}] Hướng dẫn Build: {character.title()}",
        color=info["color"]
    )
    embed.set_image(url=image_url)
    embed.set_footer(text=f"ASTRIX Database • {info['name']}")
    return embed

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Đã đăng nhập thành công: {bot.user} (Online 24/7)")

# --- SLASH COMMANDS (/gi, /hsr, /wuwa, /zzz, /ae) ---
@bot.tree.command(name="gi", description="Tra cứu build nhân vật Genshin Impact")
@app_commands.describe(character="Tên nhân vật Genshin Impact (vd: hutao, furina)")
async def gi_slash(interaction: discord.Interaction, character: str):
    await interaction.response.send_message(embed=create_game_embed("gi", character))

@bot.tree.command(name="hsr", description="Tra cứu build nhân vật Honkai: Star Rail")
@app_commands.describe(character="Tên nhân vật Honkai: Star Rail (vd: firefly, acheron)")
async def hsr_slash(interaction: discord.Interaction, character: str):
    await interaction.response.send_message(embed=create_game_embed("hsr", character))

@bot.tree.command(name="wuwa", description="Tra cứu build nhân vật Wuthering Waves")
@app_commands.describe(character="Tên nhân vật Wuthering Waves (vd: jinshi, camellya)")
async def wuwa_slash(interaction: discord.Interaction, character: str):
    await interaction.response.send_message(embed=create_game_embed("wuwa", character))

@bot.tree.command(name="zzz", description="Tra cứu build nhân vật Zenless Zone Zero")
@app_commands.describe(character="Tên nhân vật Zenless Zone Zero (vd: miyabi, ellen)")
async def zzz_slash(interaction: discord.Interaction, character: str):
    await interaction.response.send_message(embed=create_game_embed("zzz", character))

@bot.tree.command(name="ae", description="Tra cứu build nhân vật Arknights: Endfield")
@app_commands.describe(character="Tên nhân vật Arknights: Endfield (vd: perlica, chen)")
async def ae_slash(interaction: discord.Interaction, character: str):
    await interaction.response.send_message(embed=create_game_embed("ae", character))

# --- PREFIX COMMANDS (agi, ahsr, awuwa, azzz, aae) ---
@bot.command(name="gi")
async def gi_prefix(ctx: commands.Context, *, character: str):
    await ctx.send(embed=create_game_embed("gi", character))

@bot.command(name="hsr")
async def hsr_prefix(ctx: commands.Context, *, character: str):
    await ctx.send(embed=create_game_embed("hsr", character))

@bot.command(name="wuwa")
async def wuwa_prefix(ctx: commands.Context, *, character: str):
    await ctx.send(embed=create_game_embed("wuwa", character))

@bot.command(name="zzz")
async def zzz_prefix(ctx: commands.Context, *, character: str):
    await ctx.send(embed=create_game_embed("zzz", character))

@bot.command(name="ae")
async def ae_prefix(ctx: commands.Context, *, character: str):
    await ctx.send(embed=create_game_embed("ae", character))

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    bot.run(os.environ["DISCORD_TOKEN"])
