"""Astral Activities: skill-based daily minigames with non-spendable score."""
from __future__ import annotations

import random
import asyncio
from datetime import datetime, timezone

import discord
from discord.ext import commands

from museum.config import SHARD_CURRENCY, is_allowed_gameplay_channel
from museum.arcade_progression import (
    COSMETIC_CATALOG, SEASON_MILESTONES, WEEKLY_RESOURCE_AP_CAP,
    claim_season_rewards, equip_cosmetic, exchange_ap, purchase_cosmetic, record_arcade_result, unequip_cosmetic,
    season_for_week, weekly_ap_remaining,
)
from museum.i18n import localize_view, normalize_language, ui_text
from museum.player_progression import MAIN_ROLE_LADDER, evaluate_player_roles

DAILY_CAP = 100
REWARDS = {"memory": 30, "cipher": 30, "expedition": 20, "raid": 20}
LABELS = {
    "memory": "Constellation Memory",
    "cipher": "Astral Cipher",
    "expedition": "Geode Expedition",
    "raid": "Astral Raid",
}


async def _is_progression_owner(ctx):
    """Allow the bot/application owner or the owning/admin account of this guild.

    Progression reconciliation changes roles only in the current guild. The
    guild owner and administrators are therefore trusted operators for this
    server; ordinary members and non-owner application team members remain
    excluded.
    """
    guild = getattr(ctx, "guild", None)
    author = getattr(ctx, "author", None)
    if guild is not None and author is not None:
        if getattr(guild, "owner_id", None) == getattr(author, "id", None):
            return True
        if getattr(getattr(author, "guild_permissions", None), "administrator", False):
            return True
    try:
        if await ctx.bot.is_owner(ctx.author):
            return True
    except Exception:
        pass
    try:
        application = await ctx.bot.application_info()
    except (discord.Forbidden, discord.HTTPException, AttributeError):
        return False
    owner = getattr(application, "owner", None)
    if owner is not None and getattr(owner, "id", None) == ctx.author.id:
        return True
    team = getattr(application, "team", None)
    return team is not None and getattr(team, "owner_id", None) == ctx.author.id


def _today():
    return datetime.now(timezone.utc).date().isoformat()


def _week():
    now = datetime.now(timezone.utc)
    return f"{now.isocalendar().year}-W{now.isocalendar().week:02d}"


def _transaction_label(language, raw_item):
    raw = str(raw_item or "Unknown")
    if raw in COSMETIC_CATALOG:
        return ui_text(language, COSMETIC_CATALOG[raw]["name"])
    resource_labels = {
        "coins": "Coins", "shards": "Astral Shards",
        "rough": "Rough Geode", "astral": "Astral Geode",
    }
    if raw in resource_labels:
        return ui_text(language, resource_labels[raw])
    if raw.endswith(" fragment"):
        return raw[:-9] + " " + ui_text(language, "Fragments")
    return raw


def _tr(language, template, **values):
    return ui_text(language, template).format(**values)


def _cosmetic_owned(player, item_id, item):
    kind = item.get("kind")
    if kind == "item":
        return item_id in (player.get("owned_items") or [])
    if kind == "frame":
        return item.get("value") in (player.get("astral_arcade_frames") or []) or item_id in (player.get("owned_items") or [])
    if kind == "badge":
        return item.get("value") in (player.get("astral_arcade_badges") or [])
    if kind == "title":
        return item.get("value") in (player.get("astral_arcade_titles") or [])
    return False


def _cosmetic_gallery_embeds(player, language):
    embeds = []
    for item_id, item in COSMETIC_CATALOG.items():
        owned = _cosmetic_owned(player, item_id, item)
        equipped = (
            player.get("astral_arcade_equipped_frame") == item_id if item.get("kind") == "frame"
            else player.get("astral_arcade_primary_badge") == item_id if item.get("kind") == "badge"
            else player.get("equipped_title") == item.get("value") if item.get("kind") == "title"
            else False
        )
        status = ui_text(language, "EQUIPPED") if equipped else ui_text(language, "OWNED") if owned else f"{item['cost']} AP"
        action = f"a activities cosmetic_equip {item_id}" if owned else f"a activities cosmetic_buy {item_id}"
        embed = discord.Embed(
            title=f"{item.get('icon', '✨')} {ui_text(language, item['name'])}",
            description=f"**{ui_text(language, item.get('rarity', 'Rare'))}** · {ui_text(language, item.get('category', 'Cosmetics'))}\n**{status}**\n`{action}`",
            color=discord.Color.from_rgb(35, 29, 69),
        )
        image_path = item.get("image")
        if image_path:
            image_url = "https://raw.githubusercontent.com/Astrix2815/ASTRIX/main/" + str(image_path).replace(" ", "%20")
            embed.set_thumbnail(url=image_url)
        embeds.append(embed)
    return embeds

def _activity_label(language, key):
    if key == "raid":
        return _RAID_COPY.get(normalize_language(language), _RAID_COPY["en"])["label"]
    return ui_text(language, LABELS[key])


def _activity_coin_reward(key, correct):
    """Astral Activities award leaderboard points only, never farmable currency."""
    return 0


def _reward_eligible(record, key):
    """Return whether this game can still score today; never blocks practice."""
    played = record.get("played", []) if isinstance(record, dict) else []
    points = int(record.get("points", 0)) if isinstance(record, dict) else 0
    return key not in played and points < DAILY_CAP


_ACTIVITY_GLYPHS = {
    "memory": "✦",
    "cipher": "⌘",
    "expedition": "◇",
    "raid": "⚔",
}
_ACTIVITY_COLORS = {
    "memory": discord.Color.from_rgb(119, 91, 214),
    "cipher": discord.Color.from_rgb(61, 125, 190),
    "expedition": discord.Color.from_rgb(48, 151, 145),
    "raid": discord.Color.from_rgb(180, 91, 73),
}


def _activity_title(language, key):
    glyph = _ACTIVITY_GLYPHS.get(key, "✦")
    return f"{glyph}  {_activity_label(language, key).upper()}  {glyph}"


_ACTIVITY_ART = {
    "memory": "✦  ·  ✧  ·  ✦  ·  ✧  ·  ✦",
    "cipher": "⌘ ᚱ ᚨ ᚾ ᛞ ᛟ ᛗ ᚷ  ⌘",
    "expedition": "◇  ◈  ◆  ◈  ◇  ◈  ◆  ◈  ◇",
    "raid": "⚔ ═══════╬═══════ ⚔",
}


def _activity_banner(language, key, practice=False):
    """Distinct text-art identity for each minigame; safe in Discord embeds."""
    glyph = _ACTIVITY_GLYPHS.get(key, "✦")
    art = _ACTIVITY_ART.get(key, _ACTIVITY_ART["memory"])
    label = _activity_label(language, key).upper()
    mode = ui_text(language, "Practice Mode") if practice else ui_text(language, "SCORE RUN")
    return (
        f"{art}\n"
        f"╭─────── {label} ───────╮\n"
        f"│     {mode.upper()}     │\n"
        f"╰──────── {glyph} ────────╯"
    )


def _activity_footer(language, practice=False):
    mode = ui_text(language, "Practice Mode") if practice else ui_text(language, "SCORE RUN")
    status = "NO REWARDS" if practice else "DIG-SAFE REWARDS"
    return f"✦ ASTRAL ARCADE  ·  {mode.upper()}  ·  {ui_text(language, status)}"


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
    # Three hidden difficulty bands make repeat runs feel different without
    # changing the reward contract or requiring new UI controls.
    mode = random.choice(("equation", "sequence", "binary", "caesar"))
    tier = random.choice(("I", "II", "III"))

    if mode == "equation":
        upper = {"I": 12, "II": 18, "III": 26}[tier]
        sun, diamond = random.randint(3, upper), random.randint(2, max(9, upper - 2))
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
        start = random.randint(2, 12 if tier == "I" else 20 if tier == "II" else 35)
        step = random.randint(2, 6 if tier == "I" else 9 if tier == "II" else 13)
        length = random.randint(3, 4 if tier == "I" else 5)
        if random.choice((True, False)):
            values = [start + step * index for index in range(length)]
            answer = values[-1] + step
            rule = _tr(language, "Each step increases by {step}.", step=step)
        else:
            values = [start * (2 ** index) for index in range(length)]
            answer = values[-1] * 2
            rule = _tr(language, "Each value doubles.")
        prompt = _tr(
            language, "Complete the encrypted sequence: {sequence}, ?",
            sequence=" → ".join(map(str, values)),
        )
        explanation = _tr(language, "The next value is {answer}. {rule}", answer=answer, rule=rule)
        options = [answer, answer + step, max(1, answer - step), answer + step * 2, answer + 1]
    elif mode == "binary":
        bits = random.randint(5, 6 if tier == "I" else 7 if tier == "II" else 8)
        answer = random.randint(2 ** (bits - 1), (2 ** bits) - 1)
        binary = format(answer, f"0{bits}b")
        prompt = _tr(language, "Convert the binary rune {binary} into a decimal number.", binary=binary)
        explanation = _tr(language, "Binary {binary} equals decimal {answer}.", binary=binary, answer=answer)
        options = [answer, answer - 1, answer + 1, answer + 2, answer - 2]
    else:
        words = ("NOVA", "LUNA", "ORBIT", "STAR", "ECHO", "COMET", "ASTRA")
        word = random.choice(words)
        shift = random.randint(1, 5 if tier == "I" else 9 if tier == "II" else 13)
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
        target = random.randint(2, 8 if random.choice((True, False)) else 16)
        ceiling = max(10, target + 5)
        readings = {sector: random.choice([n for n in range(1, ceiling + 1) if n != target]) for sector in sectors}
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
        # Show the complete clue map as part of the beacon packet. Previously
        # only the answer's clue was shown, so the player had no fair way to infer
        # which sector carried it.
        scan_order = list(sectors)
        random.shuffle(scan_order)
        scan = " | ".join(f"{_tr(language, sector)}: {clues[sector]}" for sector in scan_order)
        prompt = _tr(
            language,
            "A scout beacon sends the code '{signal}'. The field journal says the correct trail is marked by {clue}. Which sector should you follow?",
            signal=f"{random.choice(('A7-19', 'C2-44', 'M8-03', 'R5-21'))} | {scan}",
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



_RAID_COPY = {
    "en": {
        "label": "Astral Raid",
        "modes": (
            ("weakpoint", "The Rift Warden exposes one weak sector: {scan}. Which sector should the squad strike?", "The {sector} sector is exposed; striking there breaks the Warden's guard."),
            ("shield", "The Warden cycles its shields in this order: {cycle}. Which sector is vulnerable during phase {phase}?", "During phase {phase}, the {sector} sector is unshielded."),
            ("power", "Route exactly {target} units of energy. Sector capacities: {scan}. Which sector has the matching conduit?", "The {sector} conduit carries exactly {target} units."),
            ("intercept", "Intercept the Warden's signal. The decoded marker is {marker}; sector markers: {scan}. Which sector matches?", "The {sector} sector carries marker {marker}."),
        ),
    },
    "vi": {
        "label": "Đột Kích Tinh Tú",
        "modes": (
            ("weakpoint", "Hộ Vệ Khe Nứt để lộ một điểm yếu: {scan}. Đội nên tấn công khu vực nào?", "Khu vực {sector} đang lộ điểm yếu; tấn công tại đó sẽ phá vỡ phòng thủ."),
            ("shield", "Hộ Vệ luân chuyển khiên theo thứ tự: {cycle}. Khu vực nào mất khiên ở pha {phase}?", "Ở pha {phase}, khu vực {sector} không có khiên."),
            ("power", "Điều hướng chính xác {target} đơn vị năng lượng. Công suất các khu vực: {scan}. Đường dẫn nào khớp?", "Đường dẫn tại {sector} mang đúng {target} đơn vị năng lượng."),
            ("intercept", "Đánh chặn tín hiệu của Hộ Vệ. Ký hiệu giải mã là {marker}; ký hiệu từng khu vực: {scan}. Khu vực nào khớp?", "Khu vực {sector} mang ký hiệu {marker}."),
        ),
    },
    "ja": {
        "label": "星界レイド",
        "modes": (
            ("weakpoint", "裂け目の守護者に弱点が現れた：{scan}。どの区域を攻撃すべき？", "{sector}区域が露出している。そこを攻撃すれば守りを崩せる。"),
            ("shield", "守護者のシールド順序：{cycle}。フェーズ{phase}で無防備な区域は？", "フェーズ{phase}では{sector}区域のシールドが解除される。"),
            ("power", "{target}ユニットちょうどのエネルギーを送ろう。区域容量：{scan}。一致する導管は？", "{sector}の導管はちょうど{target}ユニットを運ぶ。"),
            ("intercept", "守護者の信号を傍受。解読マーカーは{marker}。区域マーカー：{scan}。一致する区域は？", "{sector}区域のマーカーは{marker}。"),
        ),
    },
    "zh-CN": {
        "label": "星界突袭",
        "modes": (
            ("weakpoint", "裂隙守卫露出了一个弱点区域：{scan}。小队应该攻击哪里？", "{sector}区域正处于暴露状态，攻击那里即可击破守卫的防御。"),
            ("shield", "守卫的护盾循环顺序：{cycle}。第{phase}阶段哪个区域没有护盾？", "第{phase}阶段，{sector}区域没有护盾。"),
            ("power", "精确输送{target}单位能量。各区域容量：{scan}。哪个通道符合要求？", "{sector}通道恰好承载{target}单位能量。"),
            ("intercept", "拦截守卫信号。解码标记为{marker}；各区域标记：{scan}。哪个区域匹配？", "{sector}区域的标记是{marker}。"),
        ),
    },
    "hi": {
        "label": "एस्ट्रल रेड",
        "modes": (
            ("weakpoint", "रिफ्ट रक्षक का एक कमजोर क्षेत्र खुला है: {scan}। दस्ते को किस क्षेत्र पर हमला करना चाहिए?", "{sector} क्षेत्र खुला है; वहीं हमला करने से रक्षक की ढाल टूटेगी।"),
            ("shield", "रक्षक की ढाल का क्रम: {cycle}। चरण {phase} में कौन-सा क्षेत्र असुरक्षित है?", "चरण {phase} में {sector} क्षेत्र की ढाल बंद है।"),
            ("power", "ठीक {target} ऊर्जा इकाइयाँ भेजें। क्षेत्रों की क्षमता: {scan}। कौन-सा मार्ग मेल खाता है?", "{sector} मार्ग में ठीक {target} ऊर्जा इकाइयाँ हैं।"),
            ("intercept", "रक्षक का संकेत पकड़ें। डिकोड किया गया चिह्न {marker} है; क्षेत्र चिह्न: {scan}। कौन-सा क्षेत्र मेल खाता है?", "{sector} क्षेत्र पर {marker} चिह्न है।"),
        ),
    },
    "ko": {
        "label": "성계 레이드",
        "modes": (
            ("weakpoint", "균열 수호자의 약점 구역이 드러났다: {scan}. 어느 구역을 공격해야 할까?", "{sector} 구역이 노출되어 있다. 그곳을 공격하면 수호자의 방어를 무너뜨릴 수 있다."),
            ("shield", "수호자의 보호막 순서: {cycle}. {phase}단계에서 보호막이 없는 구역은?", "{phase}단계에서는 {sector} 구역의 보호막이 꺼진다."),
            ("power", "정확히 {target} 에너지 유닛을 보내라. 구역별 용량: {scan}. 어느 통로가 일치할까?", "{sector} 통로는 정확히 {target} 유닛을 운반한다."),
            ("intercept", "수호자의 신호를 가로채라. 해독 표식은 {marker}; 구역별 표식: {scan}. 어느 구역이 일치할까?", "{sector} 구역의 표식은 {marker}이다."),
        ),
    },
}
_RAID_SECTORS = {
    "en": ("North", "East", "South", "West"),
    "vi": ("Bắc", "Đông", "Nam", "Tây"),
    "ja": ("北", "東", "南", "西"),
    "zh-CN": ("北", "东", "南", "西"),
    "hi": ("उत्तर", "पूर्व", "दक्षिण", "पश्चिम"),
    "ko": ("북쪽", "동쪽", "남쪽", "서쪽"),
}


def _make_raid_challenge(language):
    """Generate a four-choice tactical encounter for Astral Raid."""
    language = normalize_language(language)
    locale = language if language in _RAID_COPY else "en"
    sectors = _RAID_SECTORS[locale]
    mode, prompt_template, explanation_template = random.choice(_RAID_COPY[locale]["modes"])
    answer = random.choice(sectors)

    if mode == "weakpoint":
        status = {"en": ("Armored", "Guarded", "Exposed"), "vi": ("Có giáp", "Được bảo vệ", "Lộ điểm yếu"), "ja": ("装甲", "防御中", "露出"), "zh-CN": ("装甲", "防护中", "暴露"), "hi": ("बख़्तरबंद", "सुरक्षित", "खुला"), "ko": ("장갑", "방어 중", "노출")}[locale]
        readings = {sector: random.choice(status[:2]) for sector in sectors}
        readings[answer] = status[2]
        scan = " | ".join(f"{sector}: {readings[sector]}" for sector in sectors)
        values = {"scan": scan, "sector": answer}
    elif mode == "shield":
        cycle = list(sectors)
        random.shuffle(cycle)
        phase = random.randint(1, 4)
        answer = cycle[phase - 1]
        values = {"cycle": " → ".join(cycle), "phase": phase, "sector": answer}
    elif mode == "power":
        target = random.randint(12, 30 if random.choice((True, False)) else 50)
        readings = {sector: random.choice([n for n in range(8, max(35, target + 12)) if n != target]) for sector in sectors}
        readings[answer] = target
        scan = " | ".join(f"{sector}: {readings[sector]}" for sector in sectors)
        values = {"target": target, "scan": scan, "sector": answer}
    else:
        markers = ("✦", "◆", "☾", "◇", "⌘", "⬟")
        marker = random.choice(markers)
        readings = {sector: random.choice([item for item in markers if item != marker]) for sector in sectors}
        readings[answer] = marker
        scan = " | ".join(f"{sector}: {readings[sector]}" for sector in sectors)
        values = {"marker": marker, "scan": scan, "sector": answer}

    prompt = prompt_template.format(**values)
    explanation = explanation_template.format(**values)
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
        length = random.randint(4, 7) + random.choice((0, 1, 2))
        sequence = [random.choice(symbols[:5]) for _ in range(length)]
        answer = " → ".join(sequence)
        reveal = _tr(language, "Memorize the stellar sequence ({count} symbols): {sequence}",
                     count=length, sequence="  ".join(sequence))
        question = _tr(language, "Which sequence matches the exact order you memorized?")
        explanation = _tr(language, "The correct sequence was {answer}.", answer=answer)
        option_mode = "sequence"
        option_symbols = symbols

    elif mode == "grid":  # Astral Grid
        # One target square only: multiple highlighted cells made the old
        # question ambiguous because several answers were technically correct.
        answer = str(random.randint(1, 9))
        grid = ["🟪" if cell == int(answer) else "⬛" for cell in range(1, 10)]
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
        length = random.randint(5, 7) + random.choice((0, 1, 2))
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
        for key, emoji in (("memory", "✨"), ("cipher", "🔐"), ("expedition", "🧭"), ("raid", "⚔️")):
            button = discord.ui.Button(
                label=_activity_label(language, key), emoji=emoji,
                style=discord.ButtonStyle.primary,
            )
            button.callback = self._callback(key)
            self.add_item(button)
        for key, label, emoji in (
            ("exchange", "Resource Exchange", "💱"),
            ("cosmetics", "Cosmetics", "✨"),
            ("season", "Season Rewards", "🏅"),
            ("history", "History", "📜"),
        ):
            button = discord.ui.Button(
                label=ui_text(language, label), emoji=emoji,
                style=discord.ButtonStyle.secondary,
            )
            button.callback = self._menu_callback(key)
            self.add_item(button)
        localize_view(self, language)

    def _menu_callback(self, key):
        async def callback(interaction):
            if not await self.cog._interaction_allowed(interaction):
                return
            if interaction.user.id != self.owner_id:
                return await interaction.response.send_message(
                    ui_text(self.language, "This activity menu belongs to another player."),
                    ephemeral=True,
                )
            _, player = await self.cog._load_player(interaction.user.id)
            if key == "exchange":
                remaining = weekly_ap_remaining(player, _week())
                embed = discord.Embed(
                    title=ui_text(self.language, "✦ RESOURCE EXCHANGE"),
                    description=(
                        f"{ui_text(self.language, 'Spendable AP')}: **{int(player.get('astral_activity_spendable_ap', 0)):,}**\n"
                        f"{ui_text(self.language, 'Weekly resource budget')}: **{WEEKLY_RESOURCE_AP_CAP - remaining}/{WEEKLY_RESOURCE_AP_CAP} AP used**\n\n"
                        + ui_text(self.language, "Coins — 10 AP → 100 Coins (2,000 Coins/week)") + "\n"
                        + ui_text(self.language, "Target Fragment — 50 AP each (2/week)") + "\n"
                        + ui_text(self.language, "Astral Shard — 100 AP (1/week)") + "\n"
                        + ui_text(self.language, "Rough Geode — 60 AP (1/week)") + "\n"
                        + ui_text(self.language, "Astral Geode — 180 AP (1/week)") + "\n\n"
                        + ui_text(self.language, "Examples: a activities exchange coins 5 · a activities exchange fragments 1 Kafka")
                    ),
                    color=discord.Color.from_rgb(35, 29, 69),
                )
            elif key == "cosmetics":
                embeds = _cosmetic_gallery_embeds(player, self.language)
                for embed in embeds:
                    embed.set_footer(text=ui_text(self.language, "Cosmetics do not use the weekly resource AP budget."))
                await interaction.response.send_message(embeds=embeds[:10], ephemeral=True)
                if len(embeds) > 10:
                    await interaction.followup.send(embeds=embeds[10:], ephemeral=True)
                return
            elif key == "season":
                season_id = season_for_week(_week())
                season = player.get("astral_activity_season")
                if not isinstance(season, dict):
                    season = {}
                points = int(season.get("points", 0) or 0) if season.get("season") == season_id else 0
                claimed = set(season.get("claimed") or []) if season.get("season") == season_id else set()
                lines = []
                for milestone in SEASON_MILESTONES:
                    status = (
                        ui_text(self.language, "CLAIMED") if milestone["id"] in claimed
                        else ui_text(self.language, "READY TO CLAIM") if points >= milestone["points"]
                        else ui_text(self.language, "LOCKED")
                    )
                    lines.append(
                        f"• **{milestone['points']} AP** — {ui_text(self.language, milestone['value'])} · {status}"
                    )
                embed = discord.Embed(
                    title=ui_text(self.language, "✦ ASTRAL ARCADE SEASON"),
                    description=(
                        f"**{season_id}** · {ui_text(self.language, 'AP earned this season')}: {points}\n\n"
                        + "\n".join(lines)
                        + "\n\n" + ui_text(self.language, "Use a activities season claim to collect reached milestones.")
                    ),
                    color=discord.Color.from_rgb(35, 29, 69),
                )
            else:
                history = player.get("astral_activity_transactions")
                if not isinstance(history, list):
                    history = []
                lines = [
                    f"• {_transaction_label(self.language, item.get('item'))} ×{item.get('amount', 0)} · "
                    f"{item.get('ap_spent', 0)} AP · {str(item.get('at', ''))[:10]}"
                    for item in reversed(history[-10:]) if isinstance(item, dict)
                ]
                embed = discord.Embed(
                    title=ui_text(self.language, "✦ ASTRAL EXCHANGE / PURCHASE HISTORY"),
                    description="\n".join(lines) or ui_text(self.language, "No Astral Arcade transactions yet."),
                    color=discord.Color.from_rgb(35, 29, 69),
                )
            await interaction.response.send_message(embed=embed, ephemeral=True)
        return callback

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
    def __init__(self, cog, owner_id, language, key, answer, options, reward, explanation,
                 reward_eligible=True):
        super().__init__(timeout=90)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.key, self.answer, self.reward = key, str(answer), int(reward)
        self.reward_eligible = bool(reward_eligible)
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
            if self.reward_eligible:
                score = self.reward if correct else max(5, self.reward // 4)
                result = await self.cog.record_result(interaction.user.id, self.key, score, correct)
            else:
                result = (
                    "Practice run complete — no Astral Points, Coins or resources were awarded. "
                    "Your daily reward eligibility is unchanged."
                )
            embed = discord.Embed(
                title=(
                    f"{'✦' if correct else '◇'}  "
                    + ui_text(self.language, "Correct!" if correct else "Not quite!")
                ),
                description=(
                    ui_text(self.language, self.explanation)
                    + "\n\n"
                    + ui_text(self.language, result)
                ),
                color=(
                    _ACTIVITY_COLORS[self.key] if correct
                    else discord.Color.from_rgb(91, 96, 130)
                ),
            )
            embed.set_footer(text=_activity_footer(self.language, not self.reward_eligible))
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
    def __init__(self, cog, owner_id, language, question, answer, options, explanation,
                 reward_eligible=True):
        super().__init__(timeout=45)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.reward_eligible = bool(reward_eligible)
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
            reward_eligible=self.reward_eligible,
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
    """Four daily skill games with Dig-safe leaderboard rewards."""

    def __init__(self, bot):
        self.bot = bot
        self._progression_reconcile_started = False

    _PROGRESSION_ROLE_TIERS = MAIN_ROLE_LADDER
    _COLLECTION_ROLE_NAMES = (
        "Restorer", "Archivist", "Historian", "Golden Seeker",
        "Grand Curator", "Astral Collector",
    )
    _ACHIEVEMENT_ROLE_NAMES = (
        "Mythic Chosen", "Astral Sovereign", "Trailblazer", "Geode Breaker",
    )
    _ACTIVITY_ROLE_NAMES = (
        "Expedition Specialist", "Arcade Challenger", "Cipher Master",
        "Memory Keeper", "Raid Conqueror",
    )
    _LEGACY_MAIN_ROLE_NAMES = tuple(
        f"ASTRIX • Lv.{level:02d} — {label}" for level, label in (
            (5, "Wayfinder"), (10, "Explorer"), (20, "Pathfinder"),
            (35, "Curator"), (50, "Luminary"), (75, "Ascendant"), (100, "Paragon"),
        )
    )
    _SPECIAL_ROLE_NAMES = (
        "Arcade Champion", "Seasonal Champion", "Museum Curator",
        "Founder", "Supporter",
    )

    def _managed_role_specs(self):
        return (
            list(self._PROGRESSION_ROLE_TIERS)
            + [(0, f"ASTRIX • {name}", 0x55C8E8) for name in self._COLLECTION_ROLE_NAMES]
            + [(0, f"ASTRIX • {name}", 0xC06BDB) for name in self._ACHIEVEMENT_ROLE_NAMES]
            + [(0, f"ASTRIX • {name}", 0x9B7BFF) for name in self._ACTIVITY_ROLE_NAMES]
            + [(0, f"ASTRIX • {name}", 0xE6A04B) for name in self._SPECIAL_ROLE_NAMES]
        )

    async def _ensure_progression_roles(self, guild):
        """Provision independent role families and order only the main ladder."""
        bot_member = guild.me
        if bot_member is None or not bot_member.guild_permissions.manage_roles:
            return "missing_manage_roles"
        roles_by_name = {role.name: role for role in guild.roles}
        specs = self._managed_role_specs()
        for _, name, color in specs:
            role = roles_by_name.get(name)
            if role is None:
                try:
                    role = await guild.create_role(
                        name=name, colour=discord.Colour(color),
                        reason="Create ASTRIX progression and achievement roles",
                    )
                    roles_by_name[name] = role
                except discord.Forbidden:
                    return "missing_role_permission"
                except discord.HTTPException:
                    return "role_creation_failed"
            elif role.colour.value != color:
                try:
                    await role.edit(colour=discord.Colour(color),
                                    reason="Enforce ASTRIX role palette")
                except discord.Forbidden:
                    return "missing_role_permission"
                except discord.HTTPException:
                    return "role_color_update_failed"
        ordered = [roles_by_name[name] for _, name, _ in self._PROGRESSION_ROLE_TIERS]
        if any(role >= bot_member.top_role for role in roles_by_name.values()
               if role.name in {item[1] for item in specs}):
            return "role_hierarchy_blocked"
        try:
            top_position = bot_member.top_role.position
            base_position = max(1, top_position - len(ordered))
            if any(role.position != base_position + index for index, role in enumerate(ordered)):
                await guild.edit_role_positions(
                    positions={role: base_position + index for index, role in enumerate(ordered)},
                    reason="Order ASTRIX main progression ladder",
                )
        except (AttributeError, discord.Forbidden, discord.HTTPException):
            return "role_order_warning"
        return "ready"

    async def _sync_progression_role(self, member, player=None):
        """Sync the exclusive main tier; add earned achievement/activity roles permanently."""
        if not isinstance(member, discord.Member) or member.guild is None:
            return "invalid_member"
        game = self._game()
        if game is None:
            return "museum_unavailable"
        try:
            if player is None:
                player = await asyncio.to_thread(game._load_player_snapshot, str(member.id))
            result = evaluate_player_roles(player)
        except (TypeError, ValueError, AttributeError):
            return "invalid_player_data"
        setup_status = await self._ensure_progression_roles(member.guild)
        if setup_status != "ready":
            return setup_status
        roles_by_name = {role.name: role for role in member.guild.roles}
        main_name = result["main"]
        main_role = roles_by_name.get(main_name)
        if main_role is None:
            return "role_missing"
        managed_main = {item[1] for item in self._PROGRESSION_ROLE_TIERS}
        legacy_main = set(self._LEGACY_MAIN_ROLE_NAMES)
        current_main = [role for role in member.roles if role.name in managed_main or role.name in legacy_main]
        remove_main = [role for role in current_main if role.id != main_role.id]
        earned_names = {
            f"ASTRIX • {name}" for name in result["collection"] | result["achievement"] | result["activity"] | result["special"]
        }
        add_roles = [roles_by_name[name] for name in earned_names
                     if name in roles_by_name and roles_by_name[name] not in member.roles]
        changed = main_role not in member.roles or bool(remove_main) or bool(add_roles)
        try:
            if main_role not in member.roles:
                await member.add_roles(main_role, reason="ASTRIX multidimensional progression")
            if remove_main:
                await member.remove_roles(*remove_main, reason="Replace previous main progression tier")
            if add_roles:
                await member.add_roles(*add_roles, reason="ASTRIX earned collection/activity achievement")
        except discord.Forbidden:
            return "missing_role_permission"
        except discord.HTTPException:
            return "discord_api_error"
        return "synced" if changed else "already_synced"

    @commands.Cog.listener()
    async def on_command_completion(self, ctx):
        if (getattr(ctx, "cog", None) is self._game()
                and isinstance(getattr(ctx, "author", None), discord.Member)):
            await self._sync_progression_role(ctx.author)

    @commands.Cog.listener()
    async def on_app_command_completion(self, interaction, command):
        if (getattr(command, "binding", None) is self._game()
                and isinstance(getattr(interaction, "user", None), discord.Member)):
            await self._sync_progression_role(interaction.user)

    @commands.Cog.listener()
    async def on_member_join(self, member):
        await self._sync_progression_role(member)

    @commands.Cog.listener()
    async def on_ready(self):
        """One-time backfill of all saved players already present in the guild."""
        if self._progression_reconcile_started:
            return
        self._progression_reconcile_started = True
        game = self._game()
        if game is None:
            self._progression_reconcile_started = False
            print("[ASTRIX] Progression backfill skipped: Museum cog is unavailable.", flush=True)
            return
        try:
            data = await asyncio.to_thread(game._load_saves)
        except Exception as exc:
            self._progression_reconcile_started = False
            print(
                f"[ASTRIX] Progression backfill could not load player saves: "
                f"{type(exc).__name__}: {exc}",
                flush=True,
            )
            return
        total_saved = sum(isinstance(player, dict) for player in data.values())
        total_checked = 0
        total_synced = 0
        total_unchanged = 0
        total_failed = 0
        for guild in self.bot.guilds:
            setup_status = await self._ensure_progression_roles(guild)
            if setup_status != "ready":
                total_failed += 1
                print(f"[ASTRIX] Progression role setup for guild {guild.id}: {setup_status}", flush=True)
                continue
            try:
                await guild.chunk(cache=True)
            except (discord.Forbidden, discord.HTTPException) as exc:
                print(
                    f"[ASTRIX] Progression member cache incomplete for guild {guild.id}: "
                    f"{type(exc).__name__}",
                    flush=True,
                )
            guild_checked = 0
            guild_synced = 0
            guild_unchanged = 0
            guild_failed = 0
            for member in guild.members:
                player = data.get(str(member.id))
                if not isinstance(player, dict):
                    continue
                guild_checked += 1
                status = await self._sync_progression_role(member, player=player)
                if status == "synced":
                    guild_synced += 1
                elif status == "already_synced":
                    guild_unchanged += 1
                else:
                    guild_failed += 1
                    print(
                        f"[ASTRIX] Progression sync failed for member {member.id} "
                        f"in guild {guild.id}: {status}",
                        flush=True,
                    )
                await asyncio.sleep(0.15)
            total_checked += guild_checked
            total_synced += guild_synced
            total_unchanged += guild_unchanged
            total_failed += guild_failed
            print(
                f"[ASTRIX] Progression backfill guild {guild.id}: "
                f"saved_members_checked={guild_checked}, synced={guild_synced}, "
                f"already_correct={guild_unchanged}, failures={guild_failed}.",
                flush=True,
            )
        print(
            f"[ASTRIX] Progression backfill complete: saved_records={total_saved}, "
            f"members_checked={total_checked}, synced={total_synced}, "
            f"already_correct={total_unchanged}, failures={total_failed}, "
            f"guilds={len(self.bot.guilds)}.",
            flush=True,
        )

    @commands.command(name="progression_sync", hidden=True)
    @commands.check(_is_progression_owner)
    async def progression_sync_cmd(self, ctx):
        """Owner-only full audit and reconciliation of progression roles."""
        if ctx.guild is None:
            return await ctx.send("Run this command inside the ASTRIX server.")
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading.")
        bot_member = ctx.guild.me
        if bot_member is None or not bot_member.guild_permissions.manage_roles:
            return await ctx.send("I need Manage Roles permission before synchronizing roles.")
        setup_status = await self._ensure_progression_roles(ctx.guild)
        if setup_status != "ready":
            explanations = {
                "missing_role_permission": "I cannot create/edit roles. Check Manage Roles.",
                "role_hierarchy_blocked": "Move the ASTRIX bot role above every ASTRIX managed role.",
                "role_creation_failed": "Discord rejected role creation. Check hierarchy and role limits.",
                "role_color_update_failed": "Discord rejected a role color update.",
                "role_order_warning": "Roles exist but main-tier ordering failed; check hierarchy.",
            }
            return await ctx.send("Could not prepare roles: " + explanations.get(setup_status, setup_status))
        try:
            data = await asyncio.to_thread(game._load_saves)
            await ctx.guild.chunk(cache=True)
        except (discord.Forbidden, discord.HTTPException) as exc:
            return await ctx.send(f"Could not load server members ({type(exc).__name__}). Check Server Members Intent.")
        if not isinstance(data, dict):
            return await ctx.send("Player save data is unavailable or invalid.")
        saved_ids = {str(uid) for uid, p in data.items() if isinstance(p, dict)}
        members = {str(m.id): m for m in ctx.guild.members}
        checked = synced = already = failed = 0
        failures = {}
        for uid, member in members.items():
            player = data.get(uid)
            if not isinstance(player, dict):
                continue
            checked += 1
            status = await self._sync_progression_role(member, player=player)
            if status == "synced":
                synced += 1
            elif status == "already_synced":
                already += 1
            else:
                failed += 1
                failures[status] = failures.get(status, 0) + 1
            await asyncio.sleep(0.15)
        missing = len(saved_ids - set(members))
        failure_text = ", ".join(f"{k}: {v}" for k, v in sorted(failures.items())) or "none"
        await ctx.send(
            "**ASTRIX Player Progression audit complete.**\n"
            f"Saved members checked: **{checked}**\n"
            f"Roles reconciled: **{synced}** • Already correct: **{already}**\n"
            f"Saved players not currently in this server: **{missing}**\n"
            f"Failures: **{failed}** ({failure_text})"
        )

    @progression_sync_cmd.error
    async def progression_sync_error(self, ctx, error):
        if isinstance(error, commands.CheckFailure):
            return await ctx.send("This recovery command is restricted to the ASTRIX bot/application owner.")
        original = getattr(error, "original", error)
        print(f"[ASTRIX] progression_sync failed: {type(original).__name__}: {original}", flush=True)
        await ctx.send(f"Progression sync failed: {type(original).__name__}. Check production logs.")

    @commands.command(name="progression_role", hidden=True)
    @commands.check(_is_progression_owner)
    async def progression_role_cmd(self, ctx, member: discord.Member, action: str, *, role_name: str):
        """Owner-only manual management for permanent special honor roles."""
        if ctx.guild is None:
            return await ctx.send("Run this command inside the ASTRIX server.")
        action = action.strip().lower()
        role_name = role_name.strip()
        allowed = set(self._SPECIAL_ROLE_NAMES)
        if action not in {"add", "remove"} or role_name not in allowed:
            return await ctx.send(
                "Usage: `a progression_role @member <add|remove> <special role>`. "
                "Allowed: " + ", ".join(sorted(allowed))
            )
        role = discord.utils.get(ctx.guild.roles, name=f"ASTRIX • {role_name}")
        if role is None:
            status = await self._ensure_progression_roles(ctx.guild)
            if status != "ready":
                return await ctx.send(f"Could not prepare special roles: {status}")
            role = discord.utils.get(ctx.guild.roles, name=f"ASTRIX • {role_name}")
        if role is None:
            return await ctx.send("That special role does not exist.")
        try:
            if action == "add":
                if role not in member.roles:
                    await member.add_roles(role, reason="ASTRIX owner-awarded special honor")
                message = f"Granted **{role.name}** to {member.mention}."
            else:
                if role in member.roles:
                    await member.remove_roles(role, reason="ASTRIX owner revoked special honor")
                message = f"Removed **{role.name}** from {member.mention}."
            await ctx.send(message, allowed_mentions=discord.AllowedMentions.none())
        except discord.Forbidden:
            await ctx.send("I cannot manage that role. Move the bot role above it and check Manage Roles.")
        except discord.HTTPException as exc:
            await ctx.send(f"Discord rejected the role change: {type(exc).__name__}.")

    @progression_role_cmd.error
    async def progression_role_error(self, ctx, error):
        if isinstance(error, commands.CheckFailure):
            return await ctx.send("This role management command is restricted to the ASTRIX bot/application owner.")
        await ctx.send("Usage: `a progression_role @member <add|remove> <special role>`.")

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
        # Owner maintenance commands are not gameplay and must work outside
        # the two gameplay categories. The command's is_owner check remains
        # the authorization boundary.
        if getattr(getattr(ctx, "command", None), "name", None) in {"progression_sync", "progression_role"}:
            return True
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
        _, player = await self._load_player(uid)
        value = player.get("astral_activities")
        if not isinstance(value, dict) or value.get("date") != _today():
            value = {"date": _today(), "played": [], "points": 0, "wins": 0}
        snapshot = dict(value)
        snapshot["spendable_ap"] = max(0, int(player.get("astral_activity_spendable_ap", 0) or 0))
        snapshot["lifetime_ap"] = max(0, int(player.get("astral_activity_points", 0) or 0))
        snapshot["weekly_ap_remaining"] = weekly_ap_remaining(player, _week())
        return snapshot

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
        # A completed daily reward or a full daily cap switches this run to
        # practice mode; it must never lock the game itself.
        reward_eligible = _reward_eligible(record, key)
        if key == "memory":
            reveal, question, answer, options, explanation = _make_memory_challenge(language)
            embed = discord.Embed(
                title=_activity_title(language, key),
                description=_activity_banner(language, key, not reward_eligible) + f"\n\n{reveal}",
                color=_ACTIVITY_COLORS[key],
            )
            embed.set_footer(text=_activity_footer(language, not reward_eligible))
            view = MemoryReadyView(
                self, interaction.user.id, language,
                question, answer, options, explanation,
                reward_eligible=reward_eligible,
            )
            await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
            try:
                view.message = await interaction.original_response()
            except (discord.NotFound, discord.HTTPException):
                pass
            return
        elif key == "cipher":
            prompt, answer, options, explanation = _make_cipher_challenge(language)
        elif key == "expedition":
            prompt, answer, options, explanation = _make_expedition_challenge(language)
        else:
            prompt, answer, options, explanation = _make_raid_challenge(language)
        embed = discord.Embed(
            title=_activity_title(language, key),
            description=(
                _activity_banner(language, key, not reward_eligible)
                + "\n\n"
                + (prompt if key == "raid" else ui_text(language, prompt))
            ),
            color=_ACTIVITY_COLORS[key],
        )
        embed.set_footer(text=_activity_footer(language, not reward_eligible))
        view = ActivityGameView(
            self, interaction.user.id, language, key, answer, options,
            REWARDS[key], explanation, reward_eligible=reward_eligible,
        )
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
        try:
            view.message = await interaction.original_response()
        except (discord.NotFound, discord.HTTPException):
            pass

    async def _sync_roles_for_user(self, uid):
        game = self._game()
        if game is None:
            return
        try:
            player = await asyncio.to_thread(game._load_player_snapshot, str(uid))
        except Exception:
            return
        for guild in self.bot.guilds:
            member = guild.get_member(int(uid))
            if member is not None:
                await self._sync_progression_role(member, player=player)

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
            # Astral Activities are a leaderboard side activity, not a farming route.
            coin_awarded = 0
            record["played"].append(key)
            record["points"] = int(record.get("points", 0)) + awarded
            record["wins"] = int(record.get("wins", 0)) + int(correct)
            record_arcade_result(player, key, awarded, correct)
            week = player.get("astral_activity_week")
            if not isinstance(week, dict) or week.get("week") != _week():
                week = {"week": _week(), "points": 0}
                player["astral_activity_week"] = week
            week["points"] = int(week.get("points", 0)) + awarded
            await game._save_data(data)
        await self._sync_roles_for_user(uid)
        result_template = (
            "Challenge cleared: +{awarded} Astral Points. Daily total: {total}/{cap}. "
            "Lifetime AP remains on the leaderboard; Spendable AP can be exchanged for limited resources and cosmetics."
            if correct else
            "Challenge completed: +{awarded} Astral Points. Daily total: {total}/{cap}. "
            "Lifetime AP remains on the leaderboard; Spendable AP can be exchanged for limited resources and cosmetics."
        )
        return _tr(
            language, result_template, awarded=awarded,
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
        available = [_activity_label(language, k) for k in LABELS if k not in played]
        remaining = max(0, DAILY_CAP - int(record.get("points", 0)))
        practice_only = not available or remaining <= 0
        embed = discord.Embed(
            title=ui_text(language, "✦  A S T R A L   A R C A D E  ✦"),
            description=(
                f"╭─────────── ✧ ───────────╮\n"
                f"       **{ui_text(language, 'HALL OF CHALLENGES')}**\n"
                f"╰─────────── ✧ ───────────╯\n\n"
                + _tr(language, "Today's score: {points}/{cap} Astral Points. Available challenges: {available}.",
                    points=record.get("points", 0), cap=DAILY_CAP,
                    available=", ".join(available) if available else ui_text(language, "All daily challenges completed"))
                + f"\n\n✦ **DAILY AP BALANCE**  ·  {remaining}/{DAILY_CAP} remaining"
                + f"\n💠 **{ui_text(language, 'SPENDABLE AP')}**  ·  {int(record.get('spendable_ap', 0)):,}"
                + f"\n🏆 **{ui_text(language, 'LIFETIME AP')}**  ·  {int(record.get('lifetime_ap', 0)):,}"
                + f"\n🔒 **{ui_text(language, 'WEEKLY RESOURCE BUDGET')}**  ·  {int(record.get('weekly_ap_remaining', WEEKLY_RESOURCE_AP_CAP))}/{WEEKLY_RESOURCE_AP_CAP} AP"
            ),
            color=discord.Color.from_rgb(35, 29, 69),
        )
        embed.add_field(
            name=f"✧  {ui_text(language, 'FAIR-PLAY PROTOCOL')}",
            value=ui_text(language,
                "One reward-eligible attempt per game each day. Daily cap: 100 Astral Points. "
                "AP is earned separately from Dig resources and can be exchanged for limited Coins, target Fragments, Shards and Geode Stones. "
                "Resource exchange has a shared weekly AP budget; Dig remains the primary farming route. "
                "After rewards are claimed, every challenge remains playable in Practice Mode with zero rewards."
            ),
            inline=False,
        )
        embed.add_field(
            name=f"⌁  {ui_text(language, 'ARCADE ACCESS')}",
            value=(
                "✦ Constellation Memory  ·  8 mechanics\n"
                "⌘ Astral Cipher  ·  4 puzzle formats\n"
                "◇ Geode Expedition  ·  4 scanner encounters\n"
                "⚔ Astral Raid  ·  4 tactical encounters"
            ),
            inline=False,
        )
        embed.set_footer(text=_activity_footer(language, practice_only))
        await ctx.send(embed=embed, view=ActivitiesHub(self, ctx.author.id, language))


    @activities.command(name="exchange", description="Exchange spendable AP for limited weekly resources")
    async def activities_exchange(self, ctx, resource: str, amount: int = 1, *, target: str = ""):
        """Exchange AP for resources; fragments are targeted to one collection entry."""
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading. Please try again.")
        language = await self._language(ctx.author.id)
        aliases = {
            "coin": "coins", "coins": "coins",
            "fragment": "fragments", "fragments": "fragments", "frag": "fragments",
            "shard": "shards", "shards": "shards",
            "geode": "rough", "rough": "rough", "rough_geode": "rough",
            "astral": "astral", "astral_geode": "astral",
        }
        resource_key = aliases.get(str(resource or "").strip().lower(), "")
        if resource_key not in {"coins", "fragments", "shards", "rough", "astral"}:
            return await ctx.send(ui_text(language, "Choose coins, fragments, shards, rough or astral."))
        amount = max(1, min(100, int(amount)))
        target_name = None
        required = 9999
        if resource_key == "fragments":
            if not str(target or "").strip():
                return await ctx.send(ui_text(language, "Specify the exact character or Armament name for its Fragment exchange."))
            target_name = next(
                (name for name in game.artifact_pool if str(name).casefold() == target.strip().casefold()),
                None,
            )
            if target_name is None:
                return await ctx.send(ui_text(language, "That collection entry was not found. Use its exact Index name."))
            data_preview = await asyncio.to_thread(game._load_saves)
            player_preview = game._get_player(str(ctx.author.id), data_preview)
            if game._is_completed_item(player_preview, target_name):
                return await ctx.send(ui_text(language, "You have already restored that entry; AP cannot buy duplicate Fragments."))
            from museum.catalog import required_fragments_for_entry
            required = required_fragments_for_entry(target_name, game.artifact_pool.get(target_name, {}))

        async with game._user_lock(ctx.author.id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(ctx.author.id), data)
            result = exchange_ap(
                player, resource_key, amount, _week(),
                SHARD_CURRENCY.get("key", "astral_shards"),
                target=target_name, fragment_required=required,
            )
            if not result.get("ok"):
                reason = result.get("reason")
                if reason == "weekly_cap":
                    return await ctx.send(_tr(
                        language, "Weekly {resource} exchange cap reached ({cap}).",
                        resource=resource_key, cap=result.get("cap"),
                    ))
                if reason == "weekly_ap_cap":
                    return await ctx.send(_tr(
                        language, "Weekly resource AP budget reached ({used}/{cap}).",
                        used=result.get("used_ap"), cap=result.get("cap_ap"),
                    ))
                if reason == "insufficient_ap":
                    return await ctx.send(_tr(
                        language,
                        "Not enough spendable AP: need {cost}, have {balance}. Lifetime AP is leaderboard-only.",
                        cost=result.get("cost"), balance=result.get("balance"),
                    ))
                if reason in {"already_owned", "fragment_complete"}:
                    return await ctx.send(ui_text(language, "You have already restored that entry; AP cannot buy duplicate Fragments."))
                return await ctx.send(ui_text(language, "That AP exchange is unavailable."))
            if result.get("completed"):
                game._auto_curate_displays(player)
                game._evaluate_achievements(player)
            await game._save_data(data)

        resource_label = (
            f"{target_name} {ui_text(language, 'Fragments')}"
            if resource_key == "fragments" else
            ui_text(language, {
                "coins": "Coins", "shards": "Astral Shards",
                "rough": "Rough Geode", "astral": "Astral Geode",
            }[resource_key])
        )
        completion = ui_text(language, " · Collection entry restored!") if result.get("completed") else ""
        await ctx.send(_tr(
            language,
            "Exchanged {cost} AP for {reward} {resource}. Spendable AP: {balance}. Weekly resource AP: {spent}/{cap}.{completion}",
            cost=result["cost"], reward=result["reward"], resource=resource_label,
            balance=result["balance"], spent=result["weekly_ap_spent"],
            cap=WEEKLY_RESOURCE_AP_CAP, completion=completion,
        ))

    @activities.command(name="cosmetics", description="Browse Astral Arcade cosmetics and artwork")
    async def activities_cosmetics(self, ctx):
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading. Please try again.")
        language = await self._language(ctx.author.id)
        _, player = await self._load_player(ctx.author.id)
        embeds = _cosmetic_gallery_embeds(player, language)
        for embed in embeds:
            embed.set_footer(text=ui_text(language, "Permanent cosmetics · use a activities cosmetic_equip <item> to equip owned items."))
        await ctx.send(embeds=embeds[:10])
        if len(embeds) > 10:
            await ctx.send(embeds=embeds[10:])

    @activities.command(name="cosmetic_buy", description="Purchase an Astral Arcade cosmetic")
    async def activities_cosmetic_buy(self, ctx, item_id: str):
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading. Please try again.")
        language = await self._language(ctx.author.id)
        item_id = str(item_id or "").strip().lower()
        async with game._user_lock(ctx.author.id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(ctx.author.id), data)
            result = purchase_cosmetic(player, item_id, _week())
            if result.get("ok"):
                await game._save_data(data)
        if not result.get("ok"):
            if result.get("reason") == "already_owned":
                return await ctx.send(ui_text(language, "You already own this cosmetic."))
            if result.get("reason") == "insufficient_ap":
                return await ctx.send(_tr(
                    language, "Not enough spendable AP: need {cost}, have {balance}. Lifetime AP is leaderboard-only.",
                    cost=result.get("cost"), balance=result.get("balance"),
                ))
            return await ctx.send(ui_text(language, "Unknown cosmetic item. Check a activities cosmetics."))
        await ctx.send(_tr(
            language, "Purchased {item} for {cost} AP. Spendable AP: {balance}.",
            item=ui_text(language, result["name"]), cost=result["cost"], balance=result["balance"],
        ))

    @activities.command(name="cosmetic_equip", description="Equip an owned AP frame, badge or title")
    async def activities_cosmetic_equip(self, ctx, item_id: str):
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading. Please try again.")
        language = await self._language(ctx.author.id)
        item_id = str(item_id or "").strip().lower()
        async with game._user_lock(ctx.author.id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(ctx.author.id), data)
            result = equip_cosmetic(player, item_id)
            if result.get("ok"):
                await game._save_data(data)
        if not result.get("ok"):
            if result.get("reason") == "not_owned":
                return await ctx.send(ui_text(language, "You do not own that cosmetic yet."))
            return await ctx.send(ui_text(language, "Unknown cosmetic item. Check a activities cosmetics."))
        await ctx.send(_tr(
            language, "Equipped {item}. Open a profile to preview your cosmetic identity.",
            item=ui_text(language, result["name"]),
        ))

    @activities.command(name="cosmetic_unequip", description="Unequip an AP frame, badge or cosmetic title")
    async def activities_cosmetic_unequip(self, ctx, kind: str):
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading. Please try again.")
        language = await self._language(ctx.author.id)
        async with game._user_lock(ctx.author.id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(ctx.author.id), data)
            result = unequip_cosmetic(player, kind)
            if result.get("ok"):
                await game._save_data(data)
        if not result.get("ok"):
            return await ctx.send(ui_text(language, "Choose frame, badge or title."))
        await ctx.send(_tr(language, "Unequipped {kind}.", kind=kind.title()))
    @activities.command(name="season", description="View or claim four-week Astral Arcade season rewards")
    async def activities_season(self, ctx, action: str = "status"):
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading. Please try again.")
        language = await self._language(ctx.author.id)
        async with game._user_lock(ctx.author.id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(ctx.author.id), data)
            season_id = season_for_week(_week())
            season = player.get("astral_activity_season")
            if not isinstance(season, dict) or season.get("season") != season_id:
                season = {"season": season_id, "points": 0, "claimed": []}
            points = max(0, int(season.get("points", 0) or 0))
            if str(action).lower() == "claim":
                rewards = claim_season_rewards(player)
                if rewards:
                    await game._save_data(data)
            else:
                rewards = []
        if str(action).lower() == "claim":
            if not rewards:
                return await ctx.send(ui_text(language, "No new seasonal rewards are ready to claim."))
            lines = [f"• {ui_text(language, item['value'])} — {item['points']} {ui_text(language, 'AP milestone')} ({item.get('season', 'Season')})" for item in rewards]
            return await ctx.send(_tr(language, "Season rewards claimed for {season}:\n{rewards}", season=season_id, rewards="\n".join(lines)))
        claimed = set(season.get("claimed") or [])
        lines = []
        for milestone in SEASON_MILESTONES:
            done = milestone["id"] in claimed
            ready = points >= milestone["points"] and not done
            status = ui_text(language, "CLAIMED") if done else (ui_text(language, "READY TO CLAIM") if ready else ui_text(language, "LOCKED"))
            lines.append(f"• **{milestone['points']} AP** — {ui_text(language, milestone['value'])} ({ui_text(language, milestone['kind'])}) · {status}")
        embed = discord.Embed(
            title=ui_text(language, "✦ ASTRAL ARCADE SEASON"),
            description=_tr(language, "Season {season} · Earned {points} AP this season.\n\n{rewards}\n\nUse a activities season claim to collect reached milestones.", season=season_id, points=points, rewards="\n".join(lines)),
            color=discord.Color.from_rgb(35, 29, 69),
        )
        await ctx.send(embed=embed)

    @activities.command(name="history", description="View recent Astral Arcade exchanges and purchases")
    async def activities_history(self, ctx):
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading. Please try again.")
        language = await self._language(ctx.author.id)
        _, player = await self._load_player(ctx.author.id)
        history = player.get("astral_activity_transactions")
        if not isinstance(history, list) or not history:
            return await ctx.send(ui_text(language, "No Astral Arcade transactions yet."))
        lines = []
        for item in reversed(history[-10:]):
            if not isinstance(item, dict):
                continue
            lines.append(_tr(
                language, "• {item} ×{amount} · {spent} AP · {date}",
                item=_transaction_label(language, item.get("item")), amount=item.get("amount", 0),
                spent=item.get("ap_spent", 0), date=str(item.get("at", ""))[:10],
            ))
        embed = discord.Embed(
            title=ui_text(language, "✦ ASTRAL EXCHANGE / PURCHASE HISTORY"),
            description="\n".join(lines)[:4000] or ui_text(language, "No Astral Arcade transactions yet."),
            color=discord.Color.from_rgb(35, 29, 69),
        )
        await ctx.send(embed=embed)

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
