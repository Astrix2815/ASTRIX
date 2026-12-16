"""Astral Activities: skill-based daily minigames with non-spendable score."""
from __future__ import annotations

import random
from datetime import datetime, timezone

import discord
from discord.ext import commands

from museum.config import is_allowed_gameplay_channel
from museum.i18n import localize_view, normalize_language, ui_text

DAILY_CAP = 100
REWARDS = {"memory": 35, "cipher": 35, "expedition": 30}
LABELS = {
    "memory": "Constellation Memory",
    "cipher": "Astral Cipher",
    "expedition": "Geode Expedition",
}


def _today():
    return datetime.now(timezone.utc).date().isoformat()


def _week():
    now = datetime.now(timezone.utc)
    return f"{now.isocalendar().year}-W{now.isocalendar().week:02d}"


def _tr(language, template, **values):
    return ui_text(language, template).format(**values)


def _activity_coin_reward(key, correct):
    """Keep legacy Memory-only Coin bonuses out of Cipher and Expedition."""
    return (200 if correct else 60) if key == "memory" else 0


def _memory_options(answer, mode, symbols):
    """Build four unique choices for each recall mechanic."""
    answer = str(answer)
    choices = {answer}
    if mode in {"sequence", "reverse", "path"}:
        target = answer.split(" → ")
        while len(choices) < 4:
            candidate = target.copy()
            index = random.randrange(len(candidate))
            alternatives = [item for item in symbols if item != candidate[index]]
            candidate[index] = random.choice(alternatives)
            choices.add(" → ".join(candidate))
    elif mode in {"position", "shift", "grid", "match"}:
        pool = [str(item) for item in symbols if str(item) != answer]
        while len(choices) < 4:
            choices.add(random.choice(pool))
    else:
        pool = [str(n) for n in range(1, 7) if str(n) != answer]
        while len(choices) < 4:
            choices.add(random.choice(pool))
    result = list(choices)
    random.shuffle(result)
    return result



def _make_cipher_challenge(language):
    """Generate a varied, deterministic-answer cipher puzzle with four choices."""
    mode = random.choice(("equation", "sequence", "binary", "caesar"))

    if mode == "equation":
        sun, diamond = random.randint(3, 12), random.randint(2, 9)
        answer = sun * 2 + diamond
        prompt = _tr(
            language,
            "Decode the rune equation: Sun = {sun}, Diamond = {diamond}. What is Sun × 2 + Diamond?",
            sun=sun, diamond=diamond,
        )
        explanation = _tr(language, "The decoded value is {answer}.", answer=answer)
        distractors = [sun + diamond, sun * 2 - diamond, sun * diamond + diamond]
        distractors.extend(answer + offset for offset in range(1, 8))
        options = [answer] + [value for value in distractors if value != answer]
    elif mode == "sequence":
        start = random.randint(2, 9)
        step = random.randint(2, 6)
        if random.choice((True, False)):
            values = [start + step * index for index in range(3)]
            answer = values[-1] + step
            rule = _tr(language, "Each step increases by {step}.", step=step)
        else:
            values = [start * (2 ** index) for index in range(3)]
            answer = values[-1] * 2
            rule = _tr(language, "Each value doubles.")
        prompt = _tr(
            language, "Complete the encrypted sequence: {sequence}, ?",
            sequence=" → ".join(map(str, values)),
        )
        explanation = _tr(language, "The next value is {answer}. {rule}", answer=answer, rule=rule)
        options = [answer, answer + step, max(1, answer - step), answer + step * 2, answer + 1]
    elif mode == "binary":
        answer = random.randint(10, 31)
        binary = format(answer, "05b")
        prompt = _tr(language, "Convert the binary rune {binary} into a decimal number.", binary=binary)
        explanation = _tr(language, "Binary {binary} equals decimal {answer}.", binary=binary, answer=answer)
        options = [answer, answer - 1, answer + 1, answer + 2, answer - 2]
    else:
        words = ("NOVA", "LUNA", "ORBIT", "STAR", "ECHO", "COMET", "ASTRA")
        word = random.choice(words)
        shift = random.randint(1, 5)
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        encoded = "".join(alphabet[(alphabet.index(char) + shift) % 26] for char in word)
        answer = word
        prompt = _tr(
            language,
            "A signal was shifted forward by {shift} letters. Decode: {encoded}",
            shift=shift, encoded=encoded,
        )
        explanation = _tr(language, "Shift each letter back by {shift}: {answer}.", shift=shift, answer=answer)
        options = [answer]
        for index in range(len(word)):
            for offset in (1, 2, 3):
                candidate = list(word)
                candidate[index] = alphabet[(alphabet.index(candidate[index]) + offset) % 26]
                candidate = "".join(candidate)
                if candidate not in options:
                    options.append(candidate)
                if len(options) == 4:
                    break
            if len(options) == 4:
                break

    unique = list(dict.fromkeys(str(value) for value in options))
    if str(answer) not in unique:
        unique.insert(0, str(answer))
    while len(unique) < 4:
        candidate = str(int(answer) + len(unique) + 2) if mode != "caesar" else f"{answer}X{len(unique)}"
        if candidate not in unique:
            unique.append(candidate)
    options = unique[:4]
    random.shuffle(options)
    return prompt, str(answer), options, explanation




def _make_expedition_challenge(language):
    """Generate one of four scanner-led Geode Expedition encounters."""
    sectors = ("North", "East", "South", "West")
    mode = random.choice(("hazard_scan", "resonance", "echo_map", "relic_trace"))
    answer = random.choice(sectors)

    if mode == "hazard_scan":
        hazards = {sector: random.choice(("unstable", "toxic", "blocked")) for sector in sectors}
        hazards[answer] = "stable"
        scan = " | ".join(
            f"{_tr(language, sector)}: {_tr(language, hazards[sector])}"
            for sector in sectors
        )
        prompt = _tr(
            language,
            "Your geode scanner reports four sectors: {scan}. Which sector is safe to enter?",
            scan=scan,
        )
        explanation = _tr(
            language, "The {sector} sector has a stable reading and is the safe route.",
            sector=_tr(language, answer),
        )

    elif mode == "resonance":
        target = random.randint(2, 8)
        readings = {sector: random.choice([n for n in range(1, 10) if n != target]) for sector in sectors}
        readings[answer] = target
        scan = " | ".join(f"{_tr(language, sector)}: {readings[sector]}" for sector in sectors)
        prompt = _tr(
            language,
            "The geode core resonates at frequency {target}. Scanner readings — {scan}. Which sector matches the core?",
            target=target, scan=scan,
        )
        explanation = _tr(
            language, "The {sector} sector matches the core frequency of {target}.",
            sector=_tr(language, answer), target=target,
        )

    elif mode == "echo_map":
        clues = {
            "North": _tr(language, "frost"),
            "East": _tr(language, "static"),
            "South": _tr(language, "whispers"),
            "West": _tr(language, "crystal chimes"),
        }
        prompt = _tr(
            language,
            "A scout beacon sends the code '{signal}'. The field journal says the correct trail is marked by {clue}. Which sector should you follow?",
            signal=random.choice(("A7-19", "C2-44", "M8-03", "R5-21")),
            clue=clues[answer],
        )
        explanation = _tr(
            language, "The {sector} beacon carries the matching trail marker: {clue}.",
            sector=_tr(language, answer), clue=clues[answer],
        )

    else:  # relic_trace
        symbols = ("✦", "◆", "☾", "◇")
        traces = {sector: random.sample(symbols, 3) for sector in sectors}
        pair = random.choice(symbols)
        traces[answer] = [pair, random.choice([s for s in symbols if s != pair]), pair]
        scan = " | ".join(
            f"{_tr(language, sector)}: {' '.join(traces[sector])}" for sector in sectors
        )
        prompt = _tr(
            language,
            "The relic's signature is a repeated symbol. Trace readings — {scan}. Which sector contains the matching signature?",
            scan=scan,
        )
        explanation = _tr(
            language, "The {sector} trace contains the repeated relic signature ({symbol}).",
            sector=_tr(language, answer), symbol=pair,
        )

    options = list(sectors)
    random.shuffle(options)
    return prompt, answer, options, explanation



def _make_memory_challenge(language):
    """Generate one of eight distinct memory-game mechanics."""
    symbol_sets = [
        ["✦", "◆", "☾", "✧", "●", "⬟"],
        ["α", "β", "γ", "δ", "ε", "ζ"],
        ["♈", "♉", "♊", "♋", "♌", "♍"],
    ]
    symbols = random.choice(symbol_sets)
    mode = random.choice((
        "sequence", "grid", "match", "shift",
        "echo", "nback", "pattern", "path",
    ))

    if mode == "sequence":  # Stellar Sequence
        length = random.randint(4, 7)
        sequence = [random.choice(symbols[:5]) for _ in range(length)]
        answer = " → ".join(sequence)
        reveal = _tr(language, "Memorize the stellar sequence ({count} symbols): {sequence}",
                     count=length, sequence="  ".join(sequence))
        question = _tr(language, "Which sequence matches the exact order you memorized?")
        explanation = _tr(language, "The correct sequence was {answer}.", answer=answer)
        option_mode = "sequence"
        option_symbols = symbols

    elif mode == "grid":  # Astral Grid
        cells = random.sample(range(1, 10), 4)
        answer = str(random.choice(cells))
        grid = ["🟪" if cell in cells else "⬛" for cell in range(1, 10)]
        rows = [" ".join(grid[i:i + 3]) for i in (0, 3, 6)]
        reveal = _tr(language, "Memorize the highlighted squares in this 3×3 grid:\n{grid}",
                     grid="\n".join(rows))
        question = _tr(language, "Which numbered square was highlighted?") + " " + " / ".join(map(str, range(1, 10)))
        explanation = _tr(language, "Square {answer} was highlighted.", answer=answer)
        option_mode, option_symbols = "grid", list(map(str, range(1, 10)))

    elif mode == "match":  # Relic Match
        pair_symbols = symbols[:5]
        answer = random.choice(pair_symbols)
        cards = pair_symbols + [answer]
        random.shuffle(cards)
        reveal = _tr(language, "Memorize these shuffled relic pairs: {cards}", cards="  ".join(cards))
        question = _tr(language, "Which symbol formed a matching pair?")
        explanation = _tr(language, "The matching pair was {answer}.", answer=answer)
        option_mode, option_symbols = "match", pair_symbols

    elif mode == "shift":  # Reality Shift
        board = random.sample(symbols[:5], 4)
        changed_index = random.randrange(len(board))
        answer = board[changed_index]
        replacement_symbol = random.choice([item for item in symbols if item not in board])
        changed = board.copy()
        changed[changed_index] = replacement_symbol
        reveal = _tr(language, "Memorize the first arrangement: {board}\nThen study the altered arrangement: {changed}",
                     board="  ".join(board), changed="  ".join(changed))
        question = _tr(language, "Which symbol disappeared in the reality shift?")
        explanation = _tr(language, "{answer} was replaced by {replacement}.",
                          answer=answer, replacement=replacement_symbol)
        option_mode, option_symbols = "shift", board

    elif mode == "echo":  # Echo Recall: position, reverse or frequency
        length = random.randint(5, 7)
        sequence = [random.choice(symbols[:5]) for _ in range(length)]
        echo_type = random.choice(("position", "reverse", "count"))
        if echo_type == "position":
            position = random.randint(1, length)
            answer = sequence[position - 1]
            question = _tr(language, "Which symbol appeared at position {position}?", position=position)
            explanation = _tr(language, "The symbol at position {position} was {answer}.",
                              position=position, answer=answer)
            option_mode = "position"
        elif echo_type == "reverse":
            answer = " → ".join(reversed(sequence))
            question = _tr(language, "Choose the sequence in the reverse order.")
            explanation = _tr(language, "Read backwards, the sequence was {answer}.", answer=answer)
            option_mode = "reverse"
        else:
            symbol = random.choice(sequence)
            answer = str(sequence.count(symbol))
            question = _tr(language, "How many times did {symbol} appear?", symbol=symbol)
            explanation = _tr(language, "The symbol {symbol} appeared {count} times.",
                              symbol=symbol, count=answer)
            option_mode = "count"
        reveal = _tr(language, "Memorize this echo ({count} symbols): {sequence}",
                     count=length, sequence="  ".join(sequence))
        option_symbols = symbols

    elif mode == "nback":  # Chrono Echo
        length = 6
        sequence = [random.choice(symbols[:5]) for _ in range(length)]
        answer = sequence[-3]
        reveal = _tr(language, "Watch this six-beat signal: {sequence}. Remember the symbol two beats before the final beat.",
                     sequence="  ".join(sequence))
        question = _tr(language, "Which symbol appeared two beats before the final beat?")
        explanation = _tr(language, "The two-back symbol was {answer}.", answer=answer)
        option_mode, option_symbols = "position", symbols

    elif mode == "pattern":  # Pattern Forge
        motif = random.sample(symbols[:5], 3)
        sequence = motif + motif + [motif[0], motif[1]]
        answer = motif[2]
        reveal = _tr(language, "Memorize the repeating pattern: {sequence}",
                     sequence="  ".join(sequence))
        question = _tr(language, "Which symbol completes the repeating pattern?")
        explanation = _tr(language, "The pattern continues with {answer}.", answer=answer)
        option_mode, option_symbols = "position", symbols

    else:  # Nebula Path
        directions = ["↑", "→", "↓", "←"]
        length = random.randint(4, 6)
        route = [random.choice(directions) for _ in range(length)]
        answer = " → ".join(route)
        reveal = _tr(language, "Memorize the scout's nebula route: {route}", route="  ".join(route))
        question = _tr(language, "Which route did the scout travel in order?")
        explanation = _tr(language, "The route was {answer}.", answer=answer)
        option_mode, option_symbols = "path", directions

    options = _memory_options(answer, option_mode, option_symbols)
    return reveal, question, answer, options, explanation


class ActivitiesHub(discord.ui.View):
    def __init__(self, cog, owner_id, language):
        super().__init__(timeout=300)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        for key, emoji in (("memory", "✨"), ("cipher", "🔐"), ("expedition", "🧭")):
            button = discord.ui.Button(
                label=ui_text(language, LABELS[key]), emoji=emoji,
                style=discord.ButtonStyle.primary,
            )
            button.callback = self._callback(key)
            self.add_item(button)
        localize_view(self, language)

    def _callback(self, key):
        async def callback(interaction):
            if not await self.cog._interaction_allowed(interaction):
                return
            if interaction.user.id != self.owner_id:
                return await interaction.response.send_message(
                    ui_text(self.language, "This activity menu belongs to another player."),
                    ephemeral=True,
                )
            await self.cog.open_game(interaction, key)
        return callback

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True


class ActivityGameView(discord.ui.View):
    def __init__(self, cog, owner_id, language, key, answer, options, reward, explanation):
        super().__init__(timeout=90)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.key, self.answer, self.reward = key, str(answer), int(reward)
        self.explanation, self.finished = explanation, False
        self.message = None
        for option in options:
            button = discord.ui.Button(
                label=ui_text(language, str(option))[:80],
                style=discord.ButtonStyle.secondary,
            )
            button.callback = self._choose(str(option))
            self.add_item(button)
        localize_view(self, language)

    def _choose(self, choice):
        async def callback(interaction):
            if not await self.cog._interaction_allowed(interaction):
                return
            if interaction.user.id != self.owner_id:
                return await interaction.response.send_message(
                    ui_text(self.language, "This challenge belongs to another player."),
                    ephemeral=True,
                )
            if self.finished:
                return await interaction.response.send_message(
                    ui_text(self.language, "This challenge has already ended."),
                    ephemeral=True,
                )
            self.finished = True
            for item in self.children:
                item.disabled = True
            correct = choice == self.answer
            score = self.reward if correct else max(5, self.reward // 4)
            result = await self.cog.record_result(interaction.user.id, self.key, score, correct)
            embed = discord.Embed(
                title=ui_text(self.language, "Correct!" if correct else "Not quite!"),
                description=ui_text(self.language, self.explanation + "\n" + result),
                color=discord.Color.gold() if correct else discord.Color.blurple(),
            )
            await interaction.response.edit_message(embed=embed, view=self)
        return callback

    async def on_timeout(self):
        self.finished = True
        for item in self.children:
            item.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass


class MemoryReadyView(discord.ui.View):
    def __init__(self, cog, owner_id, language, question, answer, options, explanation):
        super().__init__(timeout=45)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.question, self.answer = question, answer
        self.options, self.explanation = options, explanation
        self.finished = False
        self.message = None
        button = discord.ui.Button(label=ui_text(language, "I memorized it"), style=discord.ButtonStyle.success)
        button.callback = self._ready
        self.add_item(button)
        localize_view(self, language)

    async def _ready(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge belongs to another player."),
                ephemeral=True,
            )
        if self.finished:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge has already ended."), ephemeral=True
            )
        self.finished = True
        embed = discord.Embed(
            title=ui_text(self.language, LABELS["memory"]),
            description=self.question,
            color=discord.Color.blurple(),
        )
        view = ActivityGameView(
            self.cog, self.owner_id, self.language, "memory",
            self.answer, self.options, REWARDS["memory"], self.explanation,
        )
        await interaction.response.edit_message(embed=embed, view=view)
        try:
            view.message = await interaction.original_response()
        except (discord.NotFound, discord.HTTPException):
            pass

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass


class AstralActivities(commands.Cog):
    """Three daily skill games with Dig-safe leaderboard rewards."""

    def __init__(self, bot):
        self.bot = bot

    async def _interaction_allowed(self, interaction):
        if is_allowed_gameplay_channel(interaction.channel):
            return True
        language = await self._language(interaction.user.id)
        await interaction.response.send_message(
            ui_text(language,
                    "🎮 Gameplay commands are only available in the designated ASTRIX game categories."),
            ephemeral=True,
        )
        return False

    async def cog_check(self, ctx):
        if is_allowed_gameplay_channel(ctx.channel):
            return True
        language = await self._language(ctx.author.id)
        await ctx.send(ui_text(
            language,
            "🎮 Gameplay commands are only available in the designated ASTRIX game categories.",
        ))
        return False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if is_allowed_gameplay_channel(interaction.channel):
            return True
        language = await self._language(interaction.user.id)
        message = ui_text(
            language,
            "🎮 Gameplay commands are only available in the designated ASTRIX game categories.",
        )
        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)
        return False

    def _game(self):
        return self.bot.get_cog("MuseumGame")

    async def _load_player(self, uid):
        import asyncio
        game = self._game()
        data = await asyncio.to_thread(game._load_saves)
        return data, game._get_player(str(uid), data)

    async def _language(self, uid):
        game = self._game()
        if game is None:
            return "en"
        _, player = await self._load_player(uid)
        return normalize_language(player.get("language", "en"))

    async def _record(self, uid):
        game = self._game()
        _, player = await self._load_player(uid)
        value = player.get("astral_activities")
        if not isinstance(value, dict) or value.get("date") != _today():
            return {"date": _today(), "played": [], "points": 0, "wins": 0}
        return value

    async def open_game(self, interaction, key):
        # Defense in depth: every entry point must enforce the category allowlist.
        if not await self._interaction_allowed(interaction):
            return
        game = self._game()
        if game is None:
            return await interaction.response.send_message(
                "The Museum systems are still loading. Please try again.", ephemeral=True
            )
        language = await self._language(interaction.user.id)
        record = await self._record(interaction.user.id)
        if key in record.get("played", []):
            return await interaction.response.send_message(
                ui_text(language, "You have already claimed today's reward for this game. Come back tomorrow!"),
                ephemeral=True,
            )
        if key == "memory":
            reveal, question, answer, options, explanation = _make_memory_challenge(language)
            embed = discord.Embed(
                title=ui_text(language, LABELS[key]),
                description=reveal,
                color=discord.Color.blurple(),
            )
            view = MemoryReadyView(
                self, interaction.user.id, language,
                question, answer, options, explanation,
            )
            await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
            try:
                view.message = await interaction.original_response()
            except (discord.NotFound, discord.HTTPException):
                pass
            return
        elif key == "cipher":
            prompt, answer, options, explanation = _make_cipher_challenge(language)
        else:
            prompt, answer, options, explanation = _make_expedition_challenge(language)
        embed = discord.Embed(
            title=ui_text(language, LABELS[key]),
            description=ui_text(language, prompt),
            color=discord.Color.blurple(),
        )
        view = ActivityGameView(
            self, interaction.user.id, language, key, answer, options,
            REWARDS[key], explanation,
        )
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
        try:
            view.message = await interaction.original_response()
        except (discord.NotFound, discord.HTTPException):
            pass

    async def record_result(self, uid, key, score, correct):
        import asyncio
        game = self._game()
        async with game._user_lock(uid):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(uid), data)
            language = normalize_language(player.get("language", "en"))
            record = player.get("astral_activities")
            if not isinstance(record, dict) or record.get("date") != _today():
                record = {"date": _today(), "played": [], "points": 0, "wins": 0}
                player["astral_activities"] = record
            if key in record.setdefault("played", []):
                return "Today's reward for this game has already been claimed."
            awarded = min(max(0, int(score)), max(0, DAILY_CAP - int(record.get("points", 0))))
            coin_awarded = _activity_coin_reward(key, correct)
            record["played"].append(key)
            record["points"] = int(record.get("points", 0)) + awarded
            record["wins"] = int(record.get("wins", 0)) + int(correct)
            player["astral_activity_points"] = int(player.get("astral_activity_points", 0)) + awarded
            if coin_awarded:
                player["coins"] = int(player.get("coins", 0)) + coin_awarded
            week = player.get("astral_activity_week")
            if not isinstance(week, dict) or week.get("week") != _week():
                week = {"week": _week(), "points": 0}
                player["astral_activity_week"] = week
            week["points"] = int(week.get("points", 0)) + awarded
            await game._save_data(data)
        result_template = (
            "Challenge cleared: +{awarded} Astral Points and +{coins} Coins. Daily total: {total}/{cap}. "
            "Astral Points are leaderboard score. No Fragments, Shards or Geode Stones are awarded."
            if correct else
            "Challenge completed: +{awarded} Astral Points and +{coins} Coins. Daily total: {total}/{cap}. "
            "Astral Points are leaderboard score. No Fragments, Shards or Geode Stones are awarded."
        )
        return _tr(
            language, result_template, awarded=awarded, coins=coin_awarded,
            total=record["points"], cap=DAILY_CAP,
        )

    @commands.hybrid_group(
        name="activities", aliases=["activity", "mini"],
        description="Play skill-based Astral Activities", invoke_without_command=True,
    )
    async def activities(self, ctx):
        if self._game() is None:
            return await ctx.send("The Museum systems are still loading. Please try again.")
        language = await self._language(ctx.author.id)
        record = await self._record(ctx.author.id)
        played = set(record.get("played", []))
        available = [ui_text(language, LABELS[k]) for k in LABELS if k not in played]
        embed = discord.Embed(
            title=ui_text(language, "✦ ASTRAL ACTIVITIES"),
            description=ui_text(
                language,
                _tr(language, "Today's score: {points}/{cap} Astral Points. Available challenges: {available}.",
                    points=record.get("points", 0), cap=DAILY_CAP,
                    available=", ".join(available) if available else ui_text(language, "All daily challenges completed"))
            ),
            color=discord.Color.from_rgb(75, 65, 140),
        )
        embed.add_field(
            name=ui_text(language, "Fair-play reward rules"),
            value=ui_text(language,
                "One scored attempt per game each day. Daily cap: 100 Astral Points. "
                "Constellation Memory grants 200 Coins for a correct answer or 60 Coins otherwise. "
                "It grants no Fragments, Shards or Geode Stones; Astral Points are leaderboard score."
            ),
            inline=False,
        )
        await ctx.send(embed=embed, view=ActivitiesHub(self, ctx.author.id, language))

    @activities.command(name="weekly", description="View the weekly Astral Activities leaderboard")
    async def activities_weekly(self, ctx):
        import asyncio
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading. Please try again.")
        data = await asyncio.to_thread(game._load_saves)
        rows = []
        for uid, player in data.items():
            if str(uid).startswith("_") or not isinstance(player, dict):
                continue
            week = player.get("astral_activity_week")
            if isinstance(week, dict) and week.get("week") == _week():
                score = int(week.get("points", 0))
                if score > 0:
                    rows.append((score, str(uid)))
        rows.sort(reverse=True)
        lines = [f"**{i}.** <@{uid}> — **{score:,} AP**" for i, (score, uid) in enumerate(rows[:10], 1)]
        embed = discord.Embed(
            title="✦ Astral Activities — Weekly Constellation",
            description="\n".join(lines) if lines else "No scores this week yet. Be the first explorer!",
            color=discord.Color.blurple(),
        )
        await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @activities.command(name="top", description="View the Astral Activities leaderboard")
    async def activities_top(self, ctx):
        import asyncio
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading. Please try again.")
        data = await asyncio.to_thread(game._load_saves)
        rows = []
        for uid, player in data.items():
            if str(uid).startswith("_") or not isinstance(player, dict):
                continue
            total = int(player.get("astral_activity_points", 0))
            if total > 0:
                rows.append((total, str(uid)))
        rows.sort(reverse=True)
        lines = [f"**{i}.** <@{uid}> — **{score:,} AP**" for i, (score, uid) in enumerate(rows[:10], 1)]
        embed = discord.Embed(
            title="✦ Astral Activities — Hall of Explorers",
            description="\n".join(lines) if lines else "No scores yet. Be the first explorer!",
            color=discord.Color.blurple(),
        )
        await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())


async def setup(bot):
    await bot.add_cog(AstralActivities(bot))
