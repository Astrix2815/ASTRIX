import os
import threading
import discord
from discord import app_commands
from flask import Flask

app = Flask(__name__)

@app.route("/")
def home():
    return "ASTRIX Bot is Online 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 7860))
    app.run(host="0.0.0.0", port=port)

class AstrixBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.tree.sync()

bot = AstrixBot()

GITHUB_RAW_BASE = "https://raw.githubusercontent.com/chillchill1825-png/ASTRIX/main"

@bot.event
async def on_ready():
    print(f"Đã đăng nhập thành công: {bot.user} (Online 24/7)")

@bot.tree.command(name="build", description="Tra cứu thẻ chỉ số & hướng dẫn build nhân vật")
@app_commands.describe(nhan_vat="Nhập tên nhân vật viết liền không dấu (vd: hutao, firefly)")
async def build(interaction: discord.Interaction, nhan_vat: str):
    slug = nhan_vat.strip().lower().replace(" ", "")
    image_url = f"{GITHUB_RAW_BASE}/{slug}.png"

    embed = discord.Embed(
        title=f"📊 Hướng dẫn Build: {nhan_vat.title()}",
        color=0xE63946
    )
    embed.set_image(url=image_url)
    embed.set_footer(text="ASTRIX Game Database")

    await interaction.response.send_message(embed=embed)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    bot.run(os.environ["DISCORD_TOKEN"])
