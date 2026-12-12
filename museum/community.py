"""Community utilities for ASTRIX: local mention assistant and Game Museum setup.

The assistant is deliberately deterministic and offline: it uses channel context,
short in-memory conversation history and reviewed command knowledge. It does not
call an external model or require an API key.
"""
from __future__ import annotations

import re
import time
from collections import defaultdict, deque

import discord
from discord.ext import commands


GAME_ROLES = {
    "hsr": ("Honkai: Star Rail", discord.Colour.from_rgb(190, 145, 255)),
    "genshin": ("Genshin Impact", discord.Colour.from_rgb(104, 190, 125)),
    "wuwa": ("Wuthering Waves", discord.Colour.from_rgb(75, 170, 220)),
    "zzz": ("Zenless Zone Zero", discord.Colour.from_rgb(240, 170, 75)),
    "endfield": ("Arknights: Endfield", discord.Colour.from_rgb(190, 200, 215)),
}
MUSEUM_CHANNELS = (
    ("giveaways", "Giveaways and community rewards"),
    ("codes", "Redeem codes and code expiry notices"),
    ("leaks", "Game leaks and spoiler discussion"),
    ("announcements", "Official ASTRIX and game announcements"),
    ("game-roles", "Choose the game roles you want"),
)


def _role_changes(selected: set[str], owned: set[str], action: str):
    """Return only explicitly requested role additions/removals."""
    selected = selected & set(GAME_ROLES)
    if action == "add":
        return selected - owned, set()
    if action == "remove":
        return set(), selected & owned
    raise ValueError("action must be add or remove")


class GameRoleSelect(discord.ui.Select):
    def __init__(self, action: str):
        self.action = action
        options = [
            discord.SelectOption(label=label, value=key, description=f"{'Add' if action == 'add' else 'Remove'} {label}")
            for key, (label, _) in GAME_ROLES.items()
        ]
        super().__init__(
            placeholder="Add game roles…" if action == "add" else "Remove game roles…",
            min_values=1,
            max_values=len(options),
            options=options,
            custom_id=f"astrix:game-roles:{action}",
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.guild is None:
            return await interaction.response.send_message("Use this menu inside the server.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        owned_names = {role.name for role in interaction.user.roles}
        owned = {key for key, (label, _) in GAME_ROLES.items() if label in owned_names}
        to_add, to_remove = _role_changes(set(self.values), owned, self.action)
        changed = []
        try:
            for key in to_add:
                label = GAME_ROLES[key][0]
                role = discord.utils.get(interaction.guild.roles, name=label)
                if role is not None:
                    await interaction.user.add_roles(role, reason="ASTRIX game role preference")
                    changed.append(f"+ {label}")
            for key in to_remove:
                label = GAME_ROLES[key][0]
                role = discord.utils.get(interaction.guild.roles, name=label)
                if role is not None:
                    await interaction.user.remove_roles(role, reason="ASTRIX game role preference")
                    changed.append(f"- {label}")
        except discord.Forbidden:
            return await interaction.followup.send(
                "I cannot manage these roles. Move the ASTRIX bot role above the game roles and grant Manage Roles.",
                ephemeral=True,
            )
        summary = "\n".join(changed) if changed else "No role changes were needed."
        await interaction.followup.send(summary, ephemeral=True)

class GameRoleView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(GameRoleSelect("add"))
        self.add_item(GameRoleSelect("remove"))


class LocalContextAssistant:
    """Small reviewed intent router; no external inference or network calls."""

    MAX_HISTORY = 8
    COOLDOWN = 10.0

    def __init__(self):
        self.history = defaultdict(lambda: deque(maxlen=self.MAX_HISTORY))
        self.last_reply = {}

    @staticmethod
    def _clean(text: str) -> str:
        text = re.sub(r"<@!?\d+>", " ", text or "")
        return " ".join(text.split()).strip(" ,.!?")

    @staticmethod
    def _game_context(channel) -> str | None:
        try:
            from museum.build_data import BUILD_CHANNELS
            direct = BUILD_CHANNELS.get(int(getattr(channel, "id", 0) or 0))
            parent = BUILD_CHANNELS.get(int(getattr(channel, "parent_id", 0) or 0))
            assigned = direct or parent
            if assigned:
                return {"HSR": "hsr", "GI": "genshin", "WUWA": "wuwa", "ZZZ": "zzz", "AE": "endfield"}.get(assigned)
        except (ImportError, TypeError, ValueError):
            pass
        name = str(getattr(channel, "name", "") or "").lower()
        mapping = {
            "hsr": ("hsr", "star-rail", "starrail"),
            "genshin": ("genshin", "genshin-impact"),
            "wuwa": ("wuwa", "wuthering"),
            "zzz": ("zzz", "zenless"),
            "endfield": ("endfield", "arknights"),
        }
        for game, hints in mapping.items():
            if any(hint in name for hint in hints):
                return game
        return None

    @staticmethod
    def _answer(text: str, game: str | None, history: deque) -> str:
        q = text.lower()
        prior = " ".join(item[1] for item in list(history)[-3:]).lower()
        combined = f"{prior} {q}"
        follow_up = any(token in q for token in (
            "it", "that", "this", "they", "them", "there", "what about",
            "and then", "còn cái đó", "cái đó", "nó", "nhân vật đó",
            "vậy còn", "thế còn", "tiếp", "why", "sao lại",
        ))
        if follow_up and history:
            if any(word in combined for word in ("crack", "geode", "đập đá", "mở đá")):
                return "Nếu bạn đang hỏi tiếp về Crack: hãy chọn loại Geode trong lệnh geode, sau đó mở crack. Bạn muốn hỏi cách chọn đá, kết quả nhận được hay giao diện?"
            if any(word in combined for word in ("pull", "summon", "roll", "quay")):
                return "Nếu bạn đang hỏi tiếp về Pull: kết quả phụ thuộc số lượt, loại tiền và pity hiện tại. Bạn muốn hỏi chi phí, pity hay cách đọc kết quả?"
            if any(word in combined for word in ("build", "artifact", "relic", "weapon", "armament")):
                return f"Mình đang theo ngữ cảnh Build{(' ' + game.upper()) if game else ''}. Bạn đang hỏi tiếp về nhân vật vừa nhắc hay muốn chuyển sang nhân vật khác?"
            if any(word in combined for word in ("unlock", "collection", "sưu tập", "mở khóa")):
                return "Mình đang theo ngữ cảnh Collection/Unlock. Bạn muốn hỏi về mảnh, trạng thái đã mở khóa hay cách xem chi tiết?"
        if any(word in q for word in ("what can you do", "help", "commands", "lệnh", "giúp")):
            return (
                "Mình có thể hướng dẫn các hệ thống ASTRIX như Index, Unlock, Profile, "
                "Pull, Crack, Geode, Dig, Team và Build Archive. Bạn muốn tìm hiểu phần nào?"
            )
        if any(word in q for word in ("crack", "geode", "đập đá", "mở đá")):
            return (
                "Crack dùng Geode Stones để nhận Curios và phần thưởng. Mở `a geode` "
                "để xem/chọn loại đá, sau đó dùng `a crack` để mở giao diện crack. "
                "Kết quả và vật phẩm nhận được sẽ hiển thị trong giao diện."
            )
        if any(word in q for word in ("pull", "summon", "roll", "quay")):
            return (
                "Supply Crates dùng Coins hoặc Astral Shards. Bạn có thể dùng "
                "`a pull 10 coins` hoặc `a pull 10 shards`. Mở Help Center nếu cần "
                "xem hướng dẫn tương tác."
            )
        if any(word in q for word in ("unlock", "collection", "sưu tập", "mở khóa")):
            return "Dùng `a unlock` để xem bộ sưu tập cá nhân, các mục đã phục hồi và tiến độ mảnh."
        if any(word in q for word in ("index", "catalog", "codex", "danh mục")):
            return "Dùng `a index` để tra cứu Characters, Armaments, Curios và Geodes trong Multiverse Codex."
        if any(word in q for word in ("phone mode", "mobile", "điện thoại")):
            return "Phone Mode giữ giao diện embed và nút tương tác nhưng rút gọn bố cục, giảm cuộn. Dùng `a phone` để xem cài đặt."
        if any(word in q for word in ("build", "artifact", "relic", "đội hình", "weapon")):
            if game:
                return f"Bạn đang ở khu vực {game.upper()}. Dùng lệnh Build Archive của game này để tra cứu nhân vật; ví dụ `a { {'hsr':'hsr','genshin':'gi','wuwa':'wuwa','zzz':'zzz','endfield':'ae'}.get(game,'build') }`."
            return "Bạn có thể dùng `a build` để mở Build Archive hoặc `a team` để quản lý đội hình. Nếu hỏi build nhân vật, hãy cho mình tên game và nhân vật."
        if any(word in q for word in ("daily", "quest", "nhiệm vụ", "điểm danh")):
            return "Dùng `a daily` để nhận thưởng hằng ngày và `a quest` để xem nhiệm vụ cùng phần thưởng."
        if any(word in q for word in ("balance", "coin", "shard", "tiền", "đá")):
            return "Dùng `a balance` hoặc `a inventory` để kiểm tra tài nguyên đang sở hữu."
        if any(word in q for word in ("hi", "hello", "xin chào", "chào", "hey")):
            return "Chào bạn! Bạn đang khám phá ASTRIX hay cần mình hướng dẫn một hệ thống cụ thể?"
        if any(word in q for word in ("why", "sao", "tại sao", "vì sao", "how", "làm sao", "thế nào")):
            return (
                "Mình chưa đủ dữ kiện để trả lời chắc chắn. Bạn cho mình biết đang nói về "
                "lệnh, vật phẩm hay nhân vật nào nhé? Mình sẽ dựa vào ngữ cảnh vừa trao đổi."
            )
        if game:
            return (
                f"Mình hiểu bạn đang hỏi trong ngữ cảnh {game.upper()}, nhưng chưa nhận diện "
                "được chủ đề cụ thể. Bạn có thể nêu tên nhân vật, build hoặc tính năng ASTRIX "
                "đang cần hỗ trợ không?"
            )
        return (
            "Mình đã nhận được câu hỏi, nhưng chưa có câu trả lời đã xác minh cho chủ đề này. "
            "Bạn nói rõ hơn một chút nhé — mình sẽ tránh đoán sai."
        )

    def respond(self, message: discord.Message) -> str | None:
        now = time.monotonic()
        key = (message.guild.id if message.guild else 0, message.channel.id, message.author.id)
        if now - self.last_reply.get(key, 0) < self.COOLDOWN:
            return None
        clean = self._clean(message.content)
        if not clean:
            return "Mình đây! Bạn muốn hỏi điều gì về ASTRIX?"
        history = self.history[key]
        game = self._game_context(message.channel)
        answer = self._answer(clean, game, history)
        history.append((message.author.id, clean))
        self.last_reply[key] = now
        return answer


class CommunityCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.assistant = LocalContextAssistant()

    async def cog_load(self):
        self.bot.add_view(GameRoleView())

    @commands.group(name="community", invoke_without_command=True)
    @commands.guild_only()
    async def community(self, ctx):
        await ctx.send(
            "**ASTRIX Game Museum**\n"
            "`a community setup` — create the Game Museum channels and game roles.\n"
            "`a community roles` — post the self-assign role menu."
        )

    @community.command(name="setup")
    @commands.has_guild_permissions(manage_guild=True, manage_channels=True, manage_roles=True)
    async def community_setup(self, ctx):
        guild = ctx.guild
        category = discord.utils.get(guild.categories, name="GAME MUSEUM")
        if category is None:
            category = await guild.create_category("GAME MUSEUM", reason="Create ASTRIX Game Museum")
        created = []
        for name, topic in MUSEUM_CHANNELS:
            channel = discord.utils.get(category.text_channels, name=name)
            if channel is None:
                channel = await guild.create_text_channel(name, category=category, topic=topic)
                created.append(f"#{name}")
        roles = []
        for key, (label, colour) in GAME_ROLES.items():
            role = discord.utils.get(guild.roles, name=label)
            if role is None:
                role = await guild.create_role(name=label, colour=colour, mentionable=False, reason="ASTRIX game self-roles")
                roles.append(label)
        role_channel = discord.utils.get(category.text_channels, name="game-roles")
        if role_channel:
            await role_channel.send(
                embed=discord.Embed(
                    title="✦ Choose Your Game Realms",
                    description="Use Add to subscribe to game updates and Remove to leave a game's role. Your other game roles are kept.",
                    colour=discord.Colour.from_rgb(155, 123, 255),
                ),
                view=GameRoleView(),
            )
        await ctx.send(
            "Game Museum setup complete.\n"
            f"Channels created: {', '.join(created) if created else 'none (already existed)'}\n"
            f"Roles created: {', '.join(roles) if roles else 'none (already existed)'}\n"
            "The role menu is posted in #game-roles."
        )

    @community.command(name="roles")
    @commands.has_guild_permissions(manage_guild=True)
    async def community_roles(self, ctx):
        channel = discord.utils.get(ctx.guild.text_channels, name="game-roles")
        if channel is None:
            return await ctx.send("Run `a community setup` first.")
        await channel.send(
            embed=discord.Embed(
                title="✦ Choose Your Game Realms",
                description="Select every game you want updates for. You can change your choices at any time.",
                colour=discord.Colour.from_rgb(155, 123, 255),
            ),
            view=GameRoleView(),
        )
        await ctx.send("Game role menu posted in #game-roles.", delete_after=8)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or self.bot.user is None:
            return
        if self.bot.user not in message.mentions:
            return
        # Commands and explicit prefix invocations belong to the command router.
        content = message.content or ""
        if re.match(r"^\s*(?:<@!?\d+>\s*)?a\s+", content, re.I):
            return
        answer = self.assistant.respond(message)
        if answer:
            try:
                await message.reply(
                    answer,
                    mention_author=False,
                    allowed_mentions=discord.AllowedMentions.none(),
                )
            except (discord.Forbidden, discord.HTTPException):
                pass


async def setup(bot):
    await bot.add_cog(CommunityCog(bot))
