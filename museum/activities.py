"""Astral Activities: skill-based daily minigames with non-spendable score."""
from __future__ import annotations

import random
import asyncio
import io
from datetime import datetime, timezone

import discord
from discord.ext import commands

from museum.config import SHARD_CURRENCY, is_allowed_gameplay_channel
from museum.arcade_progression import exchange_ap, record_arcade_result
from museum.i18n import localize_view, normalize_language, ui_text
from museum.stitch_renderers import render_activity_banner, to_png_bytes

DAILY_CAP = 100
REWARDS = {"memory": 30, "cipher": 30, "expedition": 20, "raid": 20}
DIFFICULTY_MULTIPLIERS = {"easy": 0.50, "medium": 0.75, "hard": 1.00}
_DIFFICULTY_COPY = {
    "en": ("Easy", "Medium", "Hard", "Select Difficulty"),
    "vi": ("Dễ", "Trung bình", "Khó", "Chọn độ khó"),
    "ja": ("簡単", "普通", "難しい", "難易度を選択"),
    "zh-CN": ("简单", "中等", "困难", "选择难度"),
    "hi": ("आसान", "मध्यम", "कठिन", "कठिनाई चुनें"),
    "ko": ("쉬움", "보통", "어려움", "난이도 선택"),
    "es": ("Fácil", "Medio", "Difícil", "Elegir dificultad"),
    "fr": ("Facile", "Moyen", "Difficile", "Choisir la difficulté"),
    "de": ("Leicht", "Mittel", "Schwer", "Schwierigkeit wählen"),
}


def _difficulty_name(language, difficulty):
    labels = _DIFFICULTY_COPY.get(normalize_language(language), _DIFFICULTY_COPY["en"])
    return labels[{"easy": 0, "medium": 1, "hard": 2}.get(str(difficulty).lower(), 1)]


def _difficulty_title(language):
    return _DIFFICULTY_COPY.get(normalize_language(language), _DIFFICULTY_COPY["en"])[3]


def _difficulty_reward(key, difficulty):
    """Return a whole-number reward tier without exceeding the game's AP cap."""
    cap = int(REWARDS[key])
    tier = str(difficulty or "medium").lower()
    if tier == "easy":
        return cap // 2
    if tier == "hard":
        return cap
    return (cap * 3 + 3) // 4  # 75%, rounded upward: 30 -> 23, 20 -> 15


def _difficulty_options(answer, options, difficulty, language="en"):
    """Apply selected choice pressure while retaining exactly one valid answer."""
    answer = str(answer)
    unique = list(dict.fromkeys(str(item) for item in options if str(item) != answer))
    count = {"easy": 3, "medium": 4, "hard": 5}.get(str(difficulty).lower(), 4)
    distractors = unique[:count - 1]
    decoy = ui_text(language, "No matching signal")
    while len(distractors) < count - 1:
        candidate = decoy if decoy != answer and decoy not in distractors else f"{decoy} {len(distractors) + 1}"
        distractors.append(candidate)
    result = [answer, *distractors]
    random.shuffle(result)
    return result

LABELS = {
    "memory": "Constellation Memory",
    "cipher": "Astral Cipher",
    "expedition": "Geode Expedition",
    "raid": "Astral Raid",
}


async def _is_progression_owner(ctx):
    """Accept the configured bot owner or the Discord application/team owner.

    discord.py treats an explicit Bot.owner_id as authoritative, so a stale
    OWNER_ID can otherwise reject the real application owner. Fall back to
    Discord application metadata without granting access to ordinary team
    members.
    """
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


class ActivityRecordResult(str):
    """Localized result text with the exact AP actually persisted."""

    def __new__(cls, message, awarded=0, total=0, recorded=False):
        instance = super().__new__(cls, str(message))
        instance.awarded = max(0, int(awarded))
        instance.total = max(0, int(total))
        instance.recorded = bool(recorded)
        return instance


def _tr(language, template, **values):
    return ui_text(language, template).format(**values)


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
    "memory": discord.Color.from_rgb(155, 123, 255),
    "cipher": discord.Color.from_rgb(85, 200, 232),
    "expedition": discord.Color.from_rgb(74, 156, 207),
    "raid": discord.Color.from_rgb(139, 114, 216),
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
        # The right-arrow glyph is itself a valid Nebula Path direction. Use
        # a distinct separator so token boundaries remain unambiguous.
        delimiter = " · " if mode == "path" else " → "
        target = answer.split(delimiter)
        while len(choices) < 4:
            candidate = target.copy()
            index = random.randrange(len(candidate))
            alternatives = [item for item in symbols if item != candidate[index]]
            candidate[index] = random.choice(alternatives)
            choices.add(delimiter.join(candidate))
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



def _make_cipher_challenge(language, difficulty="medium"):
    """Generate a varied, deterministic-answer cipher puzzle with four choices."""
    # Three hidden difficulty bands make repeat runs feel different without
    # changing the reward contract or requiring new UI controls.
    mode = random.choice(("equation", "sequence", "binary", "caesar"))
    tier = {"easy": "I", "medium": "II", "hard": "III"}.get(str(difficulty).lower(), "II")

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




def _make_expedition_challenge(language, difficulty="medium"):
    """Generate one of four scanner-led Geode Expedition encounters."""
    sectors = ("North", "East", "South", "West")
    mode = random.choice(("hazard_scan", "resonance", "echo_map", "relic_trace"))
    answer = random.choice(sectors)

    if mode == "hazard_scan":
        hazards = {sector: random.choice(("unstable", "toxic", "blocked")) for sector in sectors}
        hazards[answer] = "stable"
        scan = "\n".join(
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
        target_max = {"easy": 8, "medium": 16, "hard": 32}.get(str(difficulty).lower(), 16)
        target = random.randint(2, target_max)
        ceiling = max(10, target + 5)
        readings = {sector: random.choice([n for n in range(1, ceiling + 1) if n != target]) for sector in sectors}
        readings[answer] = target
        scan = "\n".join(f"{_tr(language, sector)}: {readings[sector]}" for sector in sectors)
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
        scan = "\n".join(f"{_tr(language, sector)}: {clues[sector]}" for sector in scan_order)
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
        symbols = ("✦", "◆", "☾", "◇", "⌘", "⬟")
        trace_length = {"easy": 3, "medium": 4, "hard": 5}.get(str(difficulty).lower(), 4)
        traces = {sector: random.sample(symbols, trace_length) for sector in sectors}
        pair = random.choice(symbols)
        other_symbols = random.sample([symbol for symbol in symbols if symbol != pair], trace_length - 2)
        traces[answer] = [pair, *other_symbols, pair]
        scan = "\n".join(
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
            ("weakpoint", "The Rift Warden exposes one weak sector: {scan}. Which sector should you strike?", "The {sector} sector is exposed; striking there breaks the Warden's guard."),
            ("shield", "The Warden cycles its shields in this order: {cycle}. Which sector is vulnerable during phase {phase}?", "During phase {phase}, the {sector} sector is unshielded."),
            ("power", "Route exactly {target} units of energy. Sector capacities: {scan}. Which sector has the matching conduit?", "The {sector} conduit carries exactly {target} units."),
            ("intercept", "Intercept the Warden's signal. The decoded marker is {marker}; sector markers: {scan}. Which sector matches?", "The {sector} sector carries marker {marker}."),
        ),
    },
    "vi": {
        "label": "Đột Kích Tinh Tú",
        "modes": (
            ("weakpoint", "Hộ Vệ Khe Nứt để lộ một điểm yếu: {scan}. Bạn nên tấn công khu vực nào?", "Khu vực {sector} đang lộ điểm yếu; tấn công tại đó sẽ phá vỡ phòng thủ."),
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
            ("weakpoint", "裂隙守卫露出了一个弱点区域：{scan}。你应该攻击哪个区域？", "{sector}区域正处于暴露状态，攻击那里即可击破守卫的防御。"),
            ("shield", "守卫的护盾循环顺序：{cycle}。第{phase}阶段哪个区域没有护盾？", "第{phase}阶段，{sector}区域没有护盾。"),
            ("power", "精确输送{target}单位能量。各区域容量：{scan}。哪个通道符合要求？", "{sector}通道恰好承载{target}单位能量。"),
            ("intercept", "拦截守卫信号。解码标记为{marker}；各区域标记：{scan}。哪个区域匹配？", "{sector}区域的标记是{marker}。"),
        ),
    },
    "hi": {
        "label": "एस्ट्रल रेड",
        "modes": (
            ("weakpoint", "रिफ्ट रक्षक का एक कमजोर क्षेत्र खुला है: {scan}। आपको किस क्षेत्र पर हमला करना चाहिए?", "{sector} क्षेत्र खुला है; वहीं हमला करने से रक्षक की ढाल टूटेगी।"),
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


def _make_raid_challenge(language, difficulty="medium"):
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
        scan = "\n".join(f"{sector}: {readings[sector]}" for sector in sectors)
        values = {"scan": scan, "sector": answer}
    elif mode == "shield":
        cycle_length = {"easy": 3, "medium": 4, "hard": 6}.get(str(difficulty).lower(), 4)
        cycle = random.choices(sectors, k=cycle_length)
        phase = random.randint(1, len(cycle))
        answer = cycle[phase - 1]
        values = {"cycle": " → ".join(cycle), "phase": phase, "sector": answer}
    elif mode == "power":
        target_max = {"easy": 24, "medium": 50, "hard": 80}.get(str(difficulty).lower(), 50)
        target = random.randint(8, target_max)
        readings = {sector: random.choice([n for n in range(8, max(35, target + 12)) if n != target]) for sector in sectors}
        readings[answer] = target
        scan = "\n".join(f"{sector}: {readings[sector]}" for sector in sectors)
        values = {"target": target, "scan": scan, "sector": answer}
    else:
        markers = ("✦", "◆", "☾", "◇", "⌘", "⬟")
        marker = random.choice(markers)
        readings = {sector: random.choice([item for item in markers if item != marker]) for sector in sectors}
        readings[answer] = marker
        scan = "\n".join(f"{sector}: {readings[sector]}" for sector in sectors)
        values = {"marker": marker, "scan": scan, "sector": answer}

    prompt = prompt_template.format(**values)
    explanation = explanation_template.format(**values)
    options = list(sectors)
    random.shuffle(options)
    return prompt, answer, options, explanation


def _make_memory_challenge(language, difficulty="medium"):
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
        length = random.randint(*{"easy": (4, 5), "medium": (6, 7), "hard": (8, 9)}.get(str(difficulty).lower(), (6, 7)))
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
        grid_size = {"easy": 3, "medium": 4, "hard": 5}.get(str(difficulty).lower(), 4)
        cell_count = grid_size * grid_size
        answer = str(random.randint(1, cell_count))
        grid = ["🟪" if cell == int(answer) else "⬛" for cell in range(1, cell_count + 1)]
        rows = [" ".join(grid[i:i + grid_size]) for i in range(0, cell_count, grid_size)]
        reveal = _tr(language, "Memorize the highlighted squares in this {size}×{size} grid:\n{grid}",
                     size=grid_size, grid="\n".join(rows))
        question = _tr(language, "Which numbered square was highlighted?") + " " + " / ".join(map(str, range(1, cell_count + 1)))
        explanation = _tr(language, "Square {answer} was highlighted.", answer=answer)
        option_mode, option_symbols = "grid", list(map(str, range(1, cell_count + 1)))

    elif mode == "match":  # Relic Match
        pair_symbols = symbols[:{"easy": 4, "medium": 5, "hard": 6}.get(str(difficulty).lower(), 5)]
        answer = random.choice(pair_symbols)
        cards = pair_symbols + [answer]
        random.shuffle(cards)
        reveal = _tr(language, "Memorize these shuffled relic pairs: {cards}", cards="  ".join(cards))
        question = _tr(language, "Which symbol formed a matching pair?")
        explanation = _tr(language, "The matching pair was {answer}.", answer=answer)
        option_mode, option_symbols = "match", pair_symbols

    elif mode == "shift":  # Reality Shift
        board = random.sample(symbols[:5], {"easy": 3, "medium": 4, "hard": 5}.get(str(difficulty).lower(), 4))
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
        length = random.randint(*{"easy": (5, 6), "medium": (7, 8), "hard": (9, 10)}.get(str(difficulty).lower(), (7, 8)))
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
        length = {"easy": 5, "medium": 6, "hard": 8}.get(str(difficulty).lower(), 6)
        sequence = [random.choice(symbols[:5]) for _ in range(length)]
        answer = sequence[-3]
        reveal = _tr(language, "Watch this signal: {sequence}. Remember the symbol two beats before the final beat.",
                     sequence="  ".join(sequence))
        question = _tr(language, "Which symbol appeared two beats before the final beat?")
        explanation = _tr(language, "The two-back symbol was {answer}.", answer=answer)
        option_mode, option_symbols = "position", symbols

    elif mode == "pattern":  # Pattern Forge
        motif = random.sample(symbols[:5], {"easy": 2, "medium": 3, "hard": 4}.get(str(difficulty).lower(), 3))
        sequence = motif + motif + [motif[0], motif[1]]
        answer = motif[2] if len(motif) > 2 else motif[0]
        reveal = _tr(language, "Memorize the repeating pattern: {sequence}",
                     sequence="  ".join(sequence))
        question = _tr(language, "Which symbol completes the repeating pattern?")
        explanation = _tr(language, "The pattern continues with {answer}.", answer=answer)
        option_mode, option_symbols = "position", symbols

    else:  # Nebula Path
        directions = ["↑", "→", "↓", "←"]
        length = random.randint(*{"easy": (3, 4), "medium": (5, 6), "hard": (7, 8)}.get(str(difficulty).lower(), (5, 6)))
        route = [random.choice(directions) for _ in range(length)]
        answer = " · ".join(route)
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
        stats_button = discord.ui.Button(label=ui_text(language, "Personal Statistics"), emoji="📊", style=discord.ButtonStyle.secondary, row=1)
        stats_button.callback = self._statistics
        self.add_item(stats_button)
        localize_view(self, language)

    async def _statistics(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(ui_text(self.language, "This activity menu belongs to another player."), ephemeral=True)
        await self.cog.send_statistics(interaction)

    def _callback(self, key):
        async def callback(interaction):
            if not await self.cog._interaction_allowed(interaction):
                return
            if interaction.user.id != self.owner_id:
                return await interaction.response.send_message(
                    ui_text(self.language, "This activity menu belongs to another player."),
                    ephemeral=True,
                )
            await self.cog.open_difficulty(interaction, key)
        return callback

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True


class ActivityDifficultyView(discord.ui.View):
    """Private Easy / Medium / Hard selector, matching the Stitch flow."""
    def __init__(self, cog, owner_id, language, key):
        super().__init__(timeout=120)
        self.cog, self.owner_id = cog, int(owner_id)
        self.language, self.key = language, key
        labels = _DIFFICULTY_COPY.get(normalize_language(language), _DIFFICULTY_COPY["en"])
        for difficulty, label, style in (
            ("easy", labels[0], discord.ButtonStyle.success),
            ("medium", labels[1], discord.ButtonStyle.primary),
            ("hard", labels[2], discord.ButtonStyle.danger),
        ):
            button = discord.ui.Button(label=label, style=style)
            button.callback = self._callback(difficulty)
            self.add_item(button)
        back = discord.ui.Button(label=ui_text(language, "Back to Hub"), style=discord.ButtonStyle.secondary, row=1)
        back.callback = self._back
        self.add_item(back)
        localize_view(self, language)

    def _callback(self, difficulty):
        async def callback(interaction):
            if not await self.cog._interaction_allowed(interaction):
                return
            if interaction.user.id != self.owner_id:
                return await interaction.response.send_message(ui_text(self.language, "This activity menu belongs to another player."), ephemeral=True)
            await self.cog.open_game(interaction, self.key, difficulty)
        return callback

    async def _back(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(ui_text(self.language, "This activity menu belongs to another player."), ephemeral=True)
        await self.cog.open_hub(interaction)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True


class ActivityGameView(discord.ui.View):
    def __init__(self, cog, owner_id, language, key, answer, options, reward, explanation,
                 reward_eligible=True, difficulty="medium", phone_mode=False):
        super().__init__(timeout=90)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.key, self.answer, self.reward = key, str(answer), int(reward)
        self.difficulty = str(difficulty or "medium").lower()
        self.phone_mode = bool(phone_mode)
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
        back = discord.ui.Button(label=ui_text(language, "Back to Hub"), style=discord.ButtonStyle.secondary, row=1)
        back.callback = self._back_to_hub
        self.add_item(back)
        localize_view(self, language)

    async def _back_to_hub(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(ui_text(self.language, "This challenge belongs to another player."), ephemeral=True)
        await self.cog.open_hub(interaction)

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
            await self.cog.finish_activity(
                interaction, self.key, self.difficulty, self.reward,
                self.explanation, correct, self.reward_eligible,
                self.phone_mode,
            )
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


class ActivityResultView(discord.ui.View):
    """Private post-run actions; Practice never re-enters the score path."""
    def __init__(self, cog, owner_id, language, key, difficulty, phone_mode=False):
        super().__init__(timeout=180)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.key, self.difficulty = key, difficulty
        self.phone_mode = bool(phone_mode)
        again = discord.ui.Button(label=ui_text(language, "Practice Again"), style=discord.ButtonStyle.primary)
        again.callback = self._practice
        self.add_item(again)
        hub = discord.ui.Button(label=ui_text(language, "Back to Hub"), style=discord.ButtonStyle.secondary)
        hub.callback = self._hub
        self.add_item(hub)
        localize_view(self, language)

    async def _practice(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(ui_text(self.language, "This challenge belongs to another player."), ephemeral=True)
        await self.cog.open_game(interaction, self.key, self.difficulty, force_practice=True)

    async def _hub(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(ui_text(self.language, "This challenge belongs to another player."), ephemeral=True)
        await self.cog.open_hub(interaction)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True


class ActivityCipherModal(discord.ui.Modal):
    """Free-text decoder input matching the Cipher Stitch screen."""
    def __init__(self, view):
        self.game_view = view
        super().__init__(title=ui_text(view.language, "Decode Transmission"), timeout=180)
        self.answer_input = discord.ui.TextInput(
            label=ui_text(view.language, "Decoded Answer"),
            placeholder=ui_text(view.language, "Enter the decoded value or phrase"),
            required=True,
            max_length=80,
        )
        self.add_item(self.answer_input)

    async def on_submit(self, interaction):
        view = self.game_view
        if not await view.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != view.owner_id:
            return await interaction.response.send_message(
                ui_text(view.language, "This challenge belongs to another player."),
                ephemeral=True,
            )
        if view.finished:
            return await interaction.response.send_message(
                ui_text(view.language, "This challenge has already ended."),
                ephemeral=True,
            )
        submitted = "".join(str(self.answer_input.value or "").split()).casefold()
        expected = "".join(str(view.answer or "").split()).casefold()
        view.finished = True
        await view.cog.finish_activity(
            interaction, "cipher", view.difficulty, view.reward,
            view.explanation, submitted == expected,
            view.reward_eligible, view.phone_mode,
        )


class ActivityCipherView(discord.ui.View):
    """One modal submission per private Cipher challenge."""
    def __init__(self, cog, owner_id, language, answer, reward, explanation,
                 reward_eligible, difficulty, phone_mode=False):
        super().__init__(timeout=180)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.answer, self.reward, self.explanation = str(answer), int(reward), explanation
        self.reward_eligible = bool(reward_eligible)
        self.difficulty, self.phone_mode = difficulty, bool(phone_mode)
        self.finished = False
        self.message = None
        button = discord.ui.Button(
            label=ui_text(language, "Decode Answer"),
            style=discord.ButtonStyle.primary,
            emoji="⌘",
        )
        button.callback = self._open_modal
        self.add_item(button)
        back = discord.ui.Button(label=ui_text(language, "Back to Hub"), style=discord.ButtonStyle.secondary, row=1)
        back.callback = self._back_to_hub
        self.add_item(back)
        localize_view(self, language)

    async def _back_to_hub(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(ui_text(self.language, "This challenge belongs to another player."), ephemeral=True)
        await self.cog.open_hub(interaction)

    async def _open_modal(self, interaction):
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
        await interaction.response.send_modal(ActivityCipherModal(self))

    async def on_timeout(self):
        self.finished = True
        for item in self.children:
            item.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass


class ActivityRaidView(discord.ui.View):
    """A solo, multi-turn encounter with a persistent tactical result log."""
    def __init__(self, cog, owner_id, language, encounters, reward,
                 reward_eligible, difficulty, phone_mode=False):
        super().__init__(timeout=240)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.encounters = list(encounters)
        self.reward, self.reward_eligible = int(reward), bool(reward_eligible)
        self.difficulty, self.phone_mode = difficulty, bool(phone_mode)
        self.round_index = 0
        self.correct_count = 0
        self.turn_log = []
        self.finished = False
        self.message = None
        self._set_choices()

    def _set_choices(self):
        self.clear_items()
        for option in self.encounters[self.round_index]["options"]:
            button = discord.ui.Button(
                label=ui_text(self.language, str(option))[:80],
                style=discord.ButtonStyle.secondary,
            )
            button.callback = self._choose(str(option))
            self.add_item(button)
        back = discord.ui.Button(label=ui_text(self.language, "Back to Hub"), style=discord.ButtonStyle.secondary, row=1)
        back.callback = self._back_to_hub
        self.add_item(back)
        localize_view(self, self.language)

    async def _back_to_hub(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(ui_text(self.language, "This challenge belongs to another player."), ephemeral=True)
        self.finished = True
        await self.cog.open_hub(interaction)

    def _embed(self):
        encounter = self.encounters[self.round_index]
        log = "\n".join(self.turn_log[-3:])
        embed = discord.Embed(
            title=_activity_title(self.language, "raid"),
            description=(
                f"**{ui_text(self.language, 'SOLO TACTICAL DECISION')} · {_difficulty_name(self.language, self.difficulty).upper()}**\n"
                f"**{ui_text(self.language, 'Turn')} {self.round_index + 1} / {len(self.encounters)}**\n\n"
                + encounter["prompt"]
                + (f"\n\n**{ui_text(self.language, 'Previous decisions')}**\n{log}" if log else "")
            ),
            color=_ACTIVITY_COLORS["raid"],
        )
        embed.set_footer(text=_activity_footer(self.language, not self.reward_eligible))
        return embed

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
            encounter = self.encounters[self.round_index]
            correct = choice == encounter["answer"]
            self.correct_count += int(correct)
            self.turn_log.append(
                f"{ui_text(self.language, 'Turn')} {self.round_index + 1}: {ui_text(self.language, 'SECURED' if correct else 'MISSED')} — {encounter['explanation']}"
            )
            self.round_index += 1
            if self.round_index >= len(self.encounters):
                self.finished = True
                score = max(5, (self.reward * self.correct_count + len(self.encounters) // 2) // len(self.encounters))
                summary = (
                    f"Mission review: **{self.correct_count}/{len(self.encounters)}** tactical decisions secured.\n"
                    + "\n".join(self.turn_log)
                )
                await self.cog.finish_activity(
                    interaction, "raid", self.difficulty, self.reward,
                    summary, self.correct_count == len(self.encounters),
                    self.reward_eligible, self.phone_mode,
                    score_override=score,
                )
                return
            self._set_choices()
            encounter = self.encounters[self.round_index]
            banner = render_activity_banner(
                "raid", _difficulty_name(self.language, self.difficulty).upper(),
                "SCORE RUN" if self.reward_eligible else "PRACTICE MODE",
                _activity_title(self.language, "raid"),
                f"{ui_text(self.language, 'Turn')} {self.round_index + 1} / {len(self.encounters)}",
                encounter["prompt"],
                "\n".join(self.turn_log[-2:]) or "Assess the encounter intelligence and choose a tactical response.",
                metrics=[f"{self.correct_count} {ui_text(self.language, 'SECURED')}", f"{self.round_index}/{len(self.encounters)} {ui_text(self.language, 'TURNS')}"],
                phone_mode=self.phone_mode,
                _locale=self.language,
            )
            file = discord.File(io.BytesIO(to_png_bytes(banner)), filename="astral_raid_turn.png")
            embed = self._embed()
            embed.set_image(url="attachment://astral_raid_turn.png")
            await interaction.response.edit_message(embed=embed, view=self, attachments=[file])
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
                 reward_eligible=True, difficulty="medium", reward=None, phone_mode=False):
        super().__init__(timeout=45)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.reward_eligible = bool(reward_eligible)
        self.difficulty = str(difficulty or "medium").lower()
        self.reward = int(reward if reward is not None else _difficulty_reward("memory", self.difficulty))
        self.phone_mode = bool(phone_mode)
        self.question, self.answer = question, answer
        self.options, self.explanation = options, explanation
        self.finished = False
        self.message = None
        button = discord.ui.Button(label=ui_text(language, "I memorized it"), style=discord.ButtonStyle.success)
        button.callback = self._ready
        self.add_item(button)
        back = discord.ui.Button(label=ui_text(language, "Back to Hub"), style=discord.ButtonStyle.secondary, row=1)
        back.callback = self._back_to_hub
        self.add_item(back)
        localize_view(self, language)

    async def _back_to_hub(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(ui_text(self.language, "This challenge belongs to another player."), ephemeral=True)
        self.finished = True
        await self.cog.open_hub(interaction)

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
            self.answer, self.options, self.reward, self.explanation,
            reward_eligible=self.reward_eligible, difficulty=self.difficulty,
            phone_mode=self.phone_mode,
        )
        banner = render_activity_banner(
            "memory", _difficulty_name(self.language, self.difficulty).upper(), ui_text(self.language, "ANSWER PHASE"),
            _activity_label(self.language, "memory"),
            ui_text(self.language, "The pattern is now hidden. Choose the matching answer."),
            self.question,
            ui_text(self.language, "The pattern is now hidden. Choose the matching answer."),
            metrics=[f"{self.reward if self.reward_eligible else 0} {ui_text(self.language, 'AP MAX')}", ui_text(self.language, "RECALL PHASE")],
            phone_mode=self.phone_mode,
            _locale=self.language,
        )
        file = discord.File(io.BytesIO(to_png_bytes(banner)), filename="astral_memory_answer.png")
        embed.set_image(url="attachment://astral_memory_answer.png")
        await interaction.response.edit_message(embed=embed, view=view, attachments=[file])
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

    _PROGRESSION_ROLE_TIERS = (
        (5, "ASTRIX • Lv.05 — Wayfinder", 0x778899),
        (10, "ASTRIX • Lv.10 — Explorer", 0x3498DB),
        (20, "ASTRIX • Lv.20 — Pathfinder", 0x2ECC71),
        (35, "ASTRIX • Lv.35 — Curator", 0x9B59B6),
        (50, "ASTRIX • Lv.50 — Luminary", 0xE67E22),
        (75, "ASTRIX • Lv.75 — Ascendant", 0xE84393),
        (100, "ASTRIX • Lv.100 — Paragon", 0xF1C40F),
    )

    async def _ensure_progression_roles(self, guild):
        """Create the complete progression role ladder and enforce its palette/order."""
        bot_member = guild.me
        if bot_member is None or not bot_member.guild_permissions.manage_roles:
            return "missing_manage_roles"
        roles_by_name = {role.name: role for role in guild.roles}
        for _, name, color in self._PROGRESSION_ROLE_TIERS:
            role = roles_by_name.get(name)
            if role is None:
                try:
                    role = await guild.create_role(
                        name=name,
                        colour=discord.Colour(color),
                        reason="Create ASTRIX progression role ladder",
                    )
                    roles_by_name[name] = role
                except discord.Forbidden:
                    return "missing_role_permission"
                except discord.HTTPException:
                    return "role_creation_failed"
            elif role.colour.value != color:
                try:
                    await role.edit(
                        colour=discord.Colour(color),
                        reason="Enforce ASTRIX progression role palette",
                    )
                except discord.Forbidden:
                    return "missing_role_permission"
                except discord.HTTPException:
                    return "role_color_update_failed"
        ordered = [roles_by_name[name] for _, name, _ in self._PROGRESSION_ROLE_TIERS]
        if any(role >= bot_member.top_role for role in ordered):
            return "role_hierarchy_blocked"
        try:
            top_position = bot_member.top_role.position
            base_position = max(1, top_position - len(ordered))
            if any(role.position != base_position + index for index, role in enumerate(ordered)):
                await guild.edit_role_positions(
                    positions={role: base_position + index for index, role in enumerate(ordered)},
                    reason="Order ASTRIX progression roles from lowest to highest level",
                )
        except (AttributeError, discord.Forbidden, discord.HTTPException):
            return "role_order_warning"
        return "ready"

    async def _sync_progression_role(self, member, player=None):
        """Assign only the highest earned tier after ensuring the full role ladder."""
        if not isinstance(member, discord.Member) or member.guild is None:
            return "invalid_member"
        guild = member.guild
        game = self._game()
        if game is None:
            return "museum_unavailable"
        try:
            if player is None:
                player = await asyncio.to_thread(game._load_player_snapshot, str(member.id))
            level = max(1, int(player.get("museum_lv", 1) or 1))
        except (TypeError, ValueError, AttributeError):
            return "invalid_player_data"
        setup_status = await self._ensure_progression_roles(guild)
        if setup_status != "ready":
            return setup_status
        eligible = [item for item in self._PROGRESSION_ROLE_TIERS if item[0] <= level]
        if not eligible:
            return "below_threshold"
        roles_by_name = {role.name: role for role in guild.roles}
        target = roles_by_name.get(eligible[-1][1])
        if target is None:
            return "role_missing"
        managed_names = {item[1] for item in self._PROGRESSION_ROLE_TIERS}
        current = [role for role in member.roles if role.name in managed_names]
        remove = [role for role in current if role.id != target.id]
        already_assigned = target in member.roles and not remove
        try:
            if target not in member.roles:
                await member.add_roles(target, reason="ASTRIX curator level progression")
            if remove:
                await member.remove_roles(*remove, reason="Replace lower ASTRIX progression role")
        except discord.Forbidden:
            return "missing_role_permission"
        except discord.HTTPException:
            return "discord_api_error"
        return "already_synced" if already_assigned else "synced"

    @commands.Cog.listener()
    async def on_command_completion(self, ctx):
        # Only MuseumGame commands can change Curator Level. Avoid a save read
        # and Discord role work after unrelated commands from other cogs.
        if (
            getattr(ctx, "cog", None) is self._game()
            and isinstance(getattr(ctx, "author", None), discord.Member)
        ):
            await self._sync_progression_role(ctx.author)

    @commands.Cog.listener()
    async def on_app_command_completion(self, interaction, command):
        if (
            getattr(command, "binding", None) is self._game()
            and isinstance(getattr(interaction, "user", None), discord.Member)
        ):
            await self._sync_progression_role(interaction.user)

    @commands.Cog.listener()
    async def on_member_join(self, member):
        await self._sync_progression_role(member)

    @commands.Cog.listener()
    async def on_ready(self):
        """One-time recovery pass for saved players already in the guild."""
        if self._progression_reconcile_started:
            return
        self._progression_reconcile_started = True
        game = self._game()
        if game is None:
            self._progression_reconcile_started = False
            return
        try:
            data = await asyncio.to_thread(game._load_saves)
        except Exception:
            self._progression_reconcile_started = False
            return
        for guild in self.bot.guilds:
            bot_member = guild.me
            if bot_member is None or not bot_member.guild_permissions.manage_roles:
                continue
            setup_status = await self._ensure_progression_roles(guild)
            if setup_status != "ready":
                print(f"[ASTRIX] Progression role setup for {guild.id}: {setup_status}", flush=True)
                continue
            try:
                await guild.chunk(cache=True)
            except (discord.Forbidden, discord.HTTPException):
                pass
            for member in guild.members:
                player = data.get(str(member.id))
                if not isinstance(player, dict):
                    continue
                try:
                    level = int(player.get("museum_lv", 1) or 1)
                except (TypeError, ValueError):
                    continue
                if level < self._PROGRESSION_ROLE_TIERS[0][0]:
                    continue
                await self._sync_progression_role(member, player=player)
                await asyncio.sleep(0.15)

    @commands.command(name="progression_sync", hidden=True)
    @commands.check(_is_progression_owner)
    async def progression_sync_cmd(self, ctx):
        """Owner recovery tool: reconcile saved players' level roles in this guild."""
        if ctx.guild is None:
            return await ctx.send("Run this command inside the ASTRIX server.")
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading.")
        bot_member = ctx.guild.me
        if bot_member is None or not bot_member.guild_permissions.manage_roles:
            return await ctx.send("I need Manage Roles permission before I can synchronize progression roles.")
        setup_status = await self._ensure_progression_roles(ctx.guild)
        if setup_status != "ready":
            explanations = {
                "missing_role_permission": "I cannot create or edit roles. Check Manage Roles permission.",
                "role_hierarchy_blocked": "Move the ASTRIX bot role above all progression roles in Server Settings > Roles.",
                "role_creation_failed": "Discord rejected role creation. Check the bot role hierarchy and server role limit.",
                "role_color_update_failed": "Discord rejected a progression role color update.",
                "role_order_warning": "Roles were created, but Discord did not allow me to order them. Check the bot role hierarchy.",
            }
            return await ctx.send(
                "Could not prepare the complete progression role ladder: "
                + explanations.get(setup_status, setup_status)
            )
        try:
            data = await asyncio.to_thread(game._load_saves)
            await ctx.guild.chunk(cache=True)
        except (discord.Forbidden, discord.HTTPException) as exc:
            return await ctx.send(
                f"Could not load the server member list ({type(exc).__name__}). "
                "Check the Server Members Intent and try again."
            )
        if not isinstance(data, dict):
            return await ctx.send("The player save data is unavailable or has an invalid format.")
        saved_ids = {str(uid) for uid, player in data.items() if isinstance(player, dict)}
        members_by_id = {str(member.id): member for member in ctx.guild.members}
        checked = synced = already = below = failed = 0
        failure_counts = {}
        for uid, member in members_by_id.items():
            player = data.get(uid)
            if not isinstance(player, dict):
                continue
            checked += 1
            status = await self._sync_progression_role(member, player=player)
            if status == "synced":
                synced += 1
            elif status == "already_synced":
                already += 1
            elif status == "below_threshold":
                below += 1
            else:
                failed += 1
                failure_counts[status] = failure_counts.get(status, 0) + 1
            await asyncio.sleep(0.15)
        missing_members = len(saved_ids - set(members_by_id))
        failure_detail = ", ".join(
            f"{reason}: {count}" for reason, count in sorted(failure_counts.items())
        ) or "none"
        await ctx.send(
            "**Progression role synchronization finished.**\n"
            f"Saved members checked: **{checked}**\n"
            f"Roles assigned/updated: **{synced}**\n"
            f"Already correct: **{already}**\n"
            f"Below first tier: **{below}**\n"
            f"Saved users not in the server cache: **{missing_members}**\n"
            f"Failures: **{failed}** ({failure_detail})"
        )

    @progression_sync_cmd.error
    async def progression_sync_error(self, ctx, error):
        if isinstance(error, commands.CheckFailure):
            return await ctx.send("This recovery command is restricted to the ASTRIX bot/application owner.")
        original = getattr(error, "original", error)
        print(f"[ASTRIX] progression_sync failed: {type(original).__name__}: {original}", flush=True)
        await ctx.send(f"Progression sync failed: {type(original).__name__}. Check the production logs.")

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
        # the two gameplay categories. Keep the authorization boundary local
        # to each command family rather than allowing all owner gameplay.
        command = getattr(ctx, "command", None)
        qualified_name = str(getattr(command, "qualified_name", "") or "")
        if qualified_name == "progression_sync":
            return True
        if qualified_name.startswith("activities admin") and await _is_progression_owner(ctx):
            return True
        if is_allowed_gameplay_channel(ctx.channel):
            return True
        language = await self._language(ctx.author.id)
        message = ui_text(
            language,
            "🎮 Gameplay commands are only available in the designated ASTRIX game categories.",
        )
        if getattr(ctx, "interaction", None) is not None:
            await ctx.send(message, ephemeral=True)
        else:
            await ctx.send(message)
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
        snapshot["phone_mode"] = bool(player.get("phone_mode"))
        return snapshot

    def _hub_banner(self, language, record):
        played = set(record.get("played", []))
        remaining = max(0, DAILY_CAP - int(record.get("points", 0)))
        return render_activity_banner(
            "hub", ui_text(language, "ALL GAMES"), ui_text(language, "PRIVATE SOLO SESSION"),
            "Astral Arcade", ui_text(language, "Four skill challenges · Only you can see this"),
            ui_text(language, "Select a game, then set the difficulty to begin your private challenge."),
            ui_text(language, "One score-eligible attempt per game each day; Practice Mode is unlimited and gives no rewards."),
            metrics=[f"{int(record.get('points', 0))}/100 {ui_text(language, 'AP TODAY')}", f"{len(played)}/4 {ui_text(language, 'CLEARED')}"],
            phone_mode=bool(record.get("phone_mode")),
            _locale=language,
        )

    async def open_hub(self, interaction):
        language = await self._language(interaction.user.id)
        record = await self._record(interaction.user.id)
        banner = self._hub_banner(language, record)
        file = discord.File(io.BytesIO(to_png_bytes(banner)), filename="astral_arcade.png")
        embed = self._hub_embed(language, record)
        embed.set_image(url="attachment://astral_arcade.png")
        await interaction.response.edit_message(
            embed=embed,
            view=ActivitiesHub(self, interaction.user.id, language),
            attachments=[file],
        )

    async def open_difficulty(self, interaction, key):
        if not await self._interaction_allowed(interaction):
            return
        language = await self._language(interaction.user.id)
        record = await self._record(interaction.user.id)
        eligible = _reward_eligible(record, key)
        lines = []
        for difficulty in ("easy", "medium", "hard"):
            amount = _difficulty_reward(key, difficulty) if eligible else 0
            percent = int(DIFFICULTY_MULTIPLIERS[difficulty] * 100)
            lines.append(f"**{_difficulty_name(language, difficulty)}** · {percent}% · **{amount} {ui_text(language, 'AP MAX')}**")
        status = ui_text(language, "SCORE RUN") if eligible else (
            f"{ui_text(language, 'PRACTICE MODE')} · {ui_text(language, 'NO REWARDS')}"
        )
        mode = status
        embed = discord.Embed(
            title=_difficulty_title(language),
            description=(
                f"**{_activity_label(language, key)}**\n{status}\n\n"
                + "\n".join(lines)
                + "\n\n"
                + ui_text(language, "Difficulty changes the challenge itself, not just the reward. Your session is private.")
            ),
            color=_ACTIVITY_COLORS[key],
        )
        embed.set_footer(text=_activity_footer(language, not eligible))
        banner = render_activity_banner(
            "difficulty", ui_text(language, "SELECT"), mode, _activity_label(language, key),
            ui_text(language, "Choose the difficulty for this private challenge"),
            "\n".join(lines),
            ui_text(language, "Difficulty changes the challenge itself, not just the reward. Your session is private."),
            metrics=[f"{ui_text(language, 'GAME CAP')} {REWARDS[key]} AP", "50% / 75% / 100%"],
            phone_mode=bool(record.get("phone_mode")),
            _locale=language,
        )
        file = discord.File(io.BytesIO(to_png_bytes(banner)), filename="astral_difficulty.png")
        embed.set_image(url="attachment://astral_difficulty.png")
        await interaction.response.send_message(
            embed=embed,
            view=ActivityDifficultyView(self, interaction.user.id, language, key),
            file=file,
            ephemeral=True,
        )

    async def send_statistics(self, interaction):
        game = self._game()
        language = await self._language(interaction.user.id)
        if game is None:
            return await interaction.response.send_message(
                ui_text(language, "The Museum systems are still loading. Please try again."),
                ephemeral=True,
            )
        _, player = await self._load_player(interaction.user.id)
        stats = player.get("arcade_game_stats") if isinstance(player.get("arcade_game_stats"), dict) else {}
        lines = []
        for key in LABELS:
            row = stats.get(key) if isinstance(stats.get(key), dict) else {}
            plays = max(0, int(row.get("plays", 0) or 0))
            wins = max(0, int(row.get("wins", 0) or 0))
            points = max(0, int(row.get("points", 0) or 0))
            rate = round(wins / plays * 100) if plays else 0
            lines.append(
                f"**{_activity_label(language, key)}** · {wins}/{plays} {ui_text(language, 'WINS')} · "
                f"{rate}% {ui_text(language, 'WIN RATE')} · {points} AP"
            )
        achievements = [
            value for value in player.get("achievements", [])
            if isinstance(value, str) and value.startswith("arcade_")
        ]
        embed = discord.Embed(
            title=f"✦ Astral Arcade · {ui_text(language, 'Personal Statistics')}",
            description="\n".join(lines),
            color=discord.Color.from_rgb(155, 123, 255),
        )
        embed.add_field(
            name=ui_text(language, "Lifetime AP"),
            value=f"{max(0, int(player.get('astral_activity_points', 0) or 0)):,}",
            inline=True,
        )
        embed.add_field(
            name=ui_text(language, "Spendable AP"),
            value=f"{max(0, int(player.get('astral_activity_spendable_ap', 0) or 0)):,}",
            inline=True,
        )
        embed.add_field(
            name=ui_text(language, "Arcade Achievements"),
            value=str(len(achievements)),
            inline=True,
        )
        embed.set_footer(text=ui_text(language, "Private player record · Spendable AP has weekly exchange limits; Dig remains the primary farming route."))
        phone_mode = bool(player.get("phone_mode"))
        banner = render_activity_banner(
            "statistics", ui_text(language, "LIFETIME"), ui_text(language, "PERSONAL RECORD"),
            f"Astral Arcade · {ui_text(language, 'Personal Statistics')}", ui_text(language, "Your progress across all four games."),
            "\n".join(lines),
            f"{ui_text(language, 'Lifetime AP')}: {max(0, int(player.get('astral_activity_points', 0) or 0)):,}. "
            f"{ui_text(language, 'Spendable AP')}: {max(0, int(player.get('astral_activity_spendable_ap', 0) or 0)):,}. "
            f"{ui_text(language, 'Arcade Achievements')}: {len(achievements)}.",
            metrics=[f"{len(achievements)} {ui_text(language, 'ACHIEVEMENTS')}", ui_text(language, "PERSONAL RECORD")],
            phone_mode=phone_mode,
            _locale=language,
        )
        file = discord.File(io.BytesIO(to_png_bytes(banner)), filename="astral_statistics.png")
        embed.set_image(url="attachment://astral_statistics.png")
        await interaction.response.send_message(embed=embed, file=file, ephemeral=True)

    def _hub_embed(self, language, record):
        played = set(record.get("played", []))
        available = [_activity_label(language, key) for key in LABELS if key not in played]
        remaining = max(0, DAILY_CAP - int(record.get("points", 0)))
        practice_only = not available or remaining <= 0
        embed = discord.Embed(
            title=ui_text(language, "✦  A S T R A L   A R C A D E  ✦"),
            description=(
                f"**{ui_text(language, 'Private Ephemeral Session · Solo Mode')}**\n"
                + _tr(
                    language,
                    "Today's score: {points}/{cap} Astral Points. Available challenges: {available}.",
                    points=record.get("points", 0),
                    cap=DAILY_CAP,
                    available=", ".join(available) if available else ui_text(language, "All daily challenges completed"),
                )
                + f"\n\n✦ **{ui_text(language, 'DAILY AP BALANCE')}** · {remaining}/{DAILY_CAP} {ui_text(language, 'remaining')}"
                + f"\n🏆 **{ui_text(language, 'LIFETIME AP')}** · {int(record.get('lifetime_ap', 0)):,}"
                + f"\n💠 **{ui_text(language, 'SPENDABLE AP')}** · {int(record.get('spendable_ap', 0)):,}"
            ),
            color=discord.Color.from_rgb(16, 17, 27),
        )
        embed.add_field(
            name=f"✧ {ui_text(language, 'FAIR-PLAY PROTOCOL')}",
            value=ui_text(
                language,
                "One score-eligible attempt per game each day. Daily cap: 100 AP. Games award both Lifetime AP and Spendable AP. Lifetime AP is permanent leaderboard score; Spendable AP can be exchanged within weekly limits. Mini-games do not directly drop resources. Dig remains the primary farming route. Practice Mode is unlimited and gives no AP.",
            ),
            inline=False,
        )
        for key in LABELS:
            status = ui_text(language, "PRACTICE") if key in played or remaining <= 0 else ui_text(language, "AVAILABLE")
            embed.add_field(
                name=_activity_label(language, key),
                value=f"{status} · {ui_text(language, 'up to')} {REWARDS[key]} AP",
                inline=True,
            )
        embed.set_footer(text=_activity_footer(language, practice_only))
        return embed

    async def open_game(self, interaction, key, difficulty="medium", force_practice=False):
        # Defense in depth: every entry point must enforce the category allowlist.
        if not await self._interaction_allowed(interaction):
            return
        game = self._game()
        language = await self._language(interaction.user.id)
        if game is None:
            return await interaction.response.send_message(
                ui_text(language, "The Museum systems are still loading. Please try again."),
                ephemeral=True,
            )
        record = await self._record(interaction.user.id)
        # A completed daily reward or a full daily cap switches this run to
        # practice mode; it must never lock the game itself.
        reward_eligible = _reward_eligible(record, key) and not force_practice
        difficulty = str(difficulty or "medium").lower()
        if difficulty not in DIFFICULTY_MULTIPLIERS:
            difficulty = "medium"
        reward = _difficulty_reward(key, difficulty)
        if key == "memory":
            reveal, question, answer, options, explanation = _make_memory_challenge(language, difficulty)
            options = _difficulty_options(answer, options, difficulty, language)
            embed = discord.Embed(
                title=_activity_title(language, key),
                description=_activity_banner(language, key, not reward_eligible) + f"\n\n{reveal}",
                color=_ACTIVITY_COLORS[key],
            )
            embed.set_footer(text=_activity_footer(language, not reward_eligible))
            banner = render_activity_banner(
                key, _difficulty_name(language, difficulty).upper(),
                "SCORE RUN" if reward_eligible else "PRACTICE MODE",
                _activity_label(language, key),
                ui_text(language, "Observe the pattern; it will be hidden before the recall question appears."),
                reveal,
                ui_text(language, "Observe the pattern; it will be hidden before the recall question appears."),
                metrics=[f"{reward if reward_eligible else 0} {ui_text(language, 'AP MAX')}", ui_text(language, "MEMORY PHASE")],
                phone_mode=bool(record.get("phone_mode")),
                _locale=language,
            )
            file = discord.File(io.BytesIO(to_png_bytes(banner)), filename="astral_memory.png")
            embed.set_image(url="attachment://astral_memory.png")
            view = MemoryReadyView(
                self, interaction.user.id, language,
                question, answer, options, explanation,
                reward_eligible=reward_eligible, difficulty=difficulty, reward=reward,
                phone_mode=bool(record.get("phone_mode")),
            )
            await interaction.response.edit_message(embed=embed, view=view, attachments=[file])
            try:
                view.message = await interaction.original_response()
            except (discord.NotFound, discord.HTTPException):
                pass
            return
        if key == "cipher":
            prompt, answer, options, explanation = _make_cipher_challenge(language, difficulty)
            view = ActivityCipherView(
                self, interaction.user.id, language, answer, reward,
                explanation, reward_eligible, difficulty,
                phone_mode=bool(record.get("phone_mode")),
            )
            detail = ui_text(language, "Enter the decoded value or phrase. Case and spaces do not matter.")
        elif key == "raid":
            encounters = []
            for _ in range(3):
                round_prompt, round_answer, round_options, round_explanation = _make_raid_challenge(language, difficulty)
                encounters.append({
                    "prompt": round_prompt,
                    "answer": round_answer,
                    "options": round_options,
                    "explanation": round_explanation,
                })
            prompt = encounters[0]["prompt"]
            explanation = ui_text(language, "Three-turn solo encounter. Each correct decision contributes to your final score.")
            view = ActivityRaidView(
                self, interaction.user.id, language, encounters, reward,
                reward_eligible, difficulty,
                phone_mode=bool(record.get("phone_mode")),
            )
            detail = ui_text(language, "Three-turn solo encounter. Each correct decision contributes to your final score.")
        else:
            prompt, answer, options, explanation = _make_expedition_challenge(language, difficulty)
            # Sector selection always represents the four actual scanner sectors;
            # difficulty changes the signal complexity, never the sector list.
            view = ActivityGameView(
                self, interaction.user.id, language, key, answer, options,
                reward, explanation, reward_eligible=reward_eligible, difficulty=difficulty,
                phone_mode=bool(record.get("phone_mode")),
            )
            detail = ui_text(language, "Compare the scanner clues and select the matching sector.")
        embed = discord.Embed(
            title=_activity_title(language, key),
            description=(
                _activity_banner(language, key, not reward_eligible)
                + "\n\n"
                + (f"**{ui_text(language, 'Turn')} 1 / 3**\n" if key == "raid" else "")
                + f"**{_difficulty_name(language, difficulty).upper()} · {reward if reward_eligible else 0} {ui_text(language, 'AP MAX')}**\n"
                + (prompt if key == "raid" else ui_text(language, prompt))
            ),
            color=_ACTIVITY_COLORS[key],
        )
        embed.set_footer(text=_activity_footer(language, not reward_eligible))
        banner = render_activity_banner(
            key, _difficulty_name(language, difficulty).upper(),
            "SCORE RUN" if reward_eligible else "PRACTICE MODE",
            _activity_label(language, key),
            ui_text(language, "Private challenge · Only you can see this"),
            prompt,
            detail,
            metrics=[f"{reward if reward_eligible else 0} {ui_text(language, 'AP MAX')}", ui_text(language, "ONE DAILY SCORE") if reward_eligible else ui_text(language, "NO REWARDS")],
            phone_mode=bool(record.get("phone_mode")),
            _locale=language,
        )
        file = discord.File(io.BytesIO(to_png_bytes(banner)), filename="astral_activity.png")
        embed.set_image(url="attachment://astral_activity.png")
        await interaction.response.edit_message(embed=embed, view=view, attachments=[file])
        try:
            view.message = await interaction.original_response()
        except (discord.NotFound, discord.HTTPException):
            pass

    async def finish_activity(self, interaction, key, difficulty, reward, explanation,
                              correct, reward_eligible, phone_mode=False,
                              score_override=None):
        if not await self._interaction_allowed(interaction):
            return
        if reward_eligible:
            score = int(score_override) if score_override is not None else (
                int(reward) if correct else max(5, int(reward) // 4)
            )
            score_result = await self.record_result(interaction.user.id, key, score, correct)
            result = str(score_result)
            awarded = int(getattr(score_result, "awarded", 0))
        else:
            result = (
                "Practice run complete — no Astral Points, Coins or resources were awarded. "
                "Your daily reward eligibility is unchanged."
            )
            awarded = 0
        language = await self._language(interaction.user.id)
        title = "Correct!" if correct else "Not quite!"
        embed = discord.Embed(
            title=f"{'✦' if correct else '◇'}  {ui_text(language, title)}",
            description=(
                ui_text(language, explanation)
                + "\n\n"
                + f"**{_difficulty_name(language, difficulty).upper()} · {awarded} AP AWARDED**\n"
                + ui_text(language, result)
            ),
            color=_ACTIVITY_COLORS[key] if correct else discord.Color.from_rgb(91, 96, 130),
        )
        embed.set_footer(text=_activity_footer(language, not reward_eligible))
        result_view = ActivityResultView(
            self, interaction.user.id, language, key, difficulty,
            phone_mode=phone_mode,
        )
        banner = render_activity_banner(
            "results", _difficulty_name(language, difficulty).upper(),
            ui_text(language, "SCORE RUN COMPLETE") if reward_eligible else ui_text(language, "PRACTICE COMPLETE"),
            ui_text(language, "Challenge Results"),
            "Correct answer" if correct else "Answer review",
            explanation, result,
            metrics=[f"{awarded} {ui_text(language, 'AP AWARDED')}", ui_text(language, "CORRECT") if correct else ui_text(language, "REVIEW")],
            phone_mode=phone_mode,
            _locale=language,
        )
        file = discord.File(io.BytesIO(to_png_bytes(banner)), filename="astral_result.png")
        embed.set_image(url="attachment://astral_result.png")
        await interaction.response.edit_message(
            embed=embed, view=result_view, attachments=[file]
        )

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
                message = ui_text(language, "Today's reward for this game has already been claimed.")
                return ActivityRecordResult(message, awarded=0, total=record.get("points", 0), recorded=False)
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
        result_template = (
            "Challenge cleared: +{awarded} AP. Daily total: {total}/{cap}."
            if correct else
            "Challenge completed: +{awarded} AP. Daily total: {total}/{cap}."
        )
        message = _tr(
            language, result_template, awarded=awarded,
            total=record["points"], cap=DAILY_CAP,
        )
        message += " " + ui_text(
            language,
            "Lifetime AP is permanent leaderboard score; Spendable AP can be exchanged within weekly limits. Mini-games do not directly drop resources; Dig remains the primary farming route.",
        )
        return ActivityRecordResult(
            message, awarded=awarded, total=record["points"], recorded=True
        )

    @commands.hybrid_group(
        name="activities", aliases=["activity", "mini"],
        description="Play skill-based Astral Activities", invoke_without_command=True,
    )
    async def activities(self, ctx):
        language = await self._language(ctx.author.id)
        if self._game() is None:
            message = ui_text(language, "The Museum systems are still loading. Please try again.")
            if getattr(ctx, "interaction", None) is not None:
                return await ctx.send(message, ephemeral=True)
            return await ctx.send(message)
        record = await self._record(ctx.author.id)
        embed = self._hub_embed(language, record)
        banner = self._hub_banner(language, record)
        file = discord.File(io.BytesIO(to_png_bytes(banner)), filename="astral_arcade.png")
        embed.set_image(url="attachment://astral_arcade.png")
        view = ActivitiesHub(self, ctx.author.id, language)
        if getattr(ctx, "interaction", None) is not None:
            await ctx.interaction.response.send_message(
                embed=embed, view=view, file=file, ephemeral=True
            )
        else:
            # A prefix command cannot create an ephemeral Discord response.
            # Do not publish a supposedly private Arcade hub in a public channel.
            await ctx.send(ui_text(
                language,
                "For a private Arcade session, use /activities. Prefix commands cannot open private Discord screens.",
            ))


    @activities.group(name="admin", invoke_without_command=True, hidden=True)
    async def activities_admin(self, ctx):
        """Owner-only mini-game diagnostics and recovery."""
        if not await _is_progression_owner(ctx):
            return await ctx.send("Owner only.")
        game = self._game()
        if game is None:
            return await ctx.send("Mini-game diagnostics unavailable: MuseumGame is not loaded.")
        data = await asyncio.to_thread(game._load_saves)
        players = [p for uid, p in data.items() if not str(uid).startswith("_") and isinstance(p, dict)]
        today = _today()
        daily = [p.get("astral_activities", {}) for p in players]
        daily = [row for row in daily if isinstance(row, dict) and row.get("date") == today]
        played = sum(len(set(row.get("played", [])) & set(LABELS)) for row in daily)
        daily_ap = sum(max(0, int(row.get("points", 0) or 0)) for row in daily)
        game_counts = {
            key: sum(key in set(row.get("played", [])) for row in daily)
            for key in LABELS
        }
        embed = discord.Embed(
            title="ASTRIX · Mini-Game Operations",
            description=f"UTC day: **{today}**\nRegistered player records: **{len(players):,}**",
            color=discord.Color.from_rgb(155, 123, 255),
        )
        embed.add_field(
            name="Today's activity",
            value=(
                f"Players with a daily record: **{len(daily):,}**\n"
                f"Score-eligible games completed: **{played:,}/{len(daily) * len(LABELS):,}**\n"
                f"AP awarded today: **{daily_ap:,}/{len(daily) * DAILY_CAP:,}**"
            ),
            inline=False,
        )
        embed.add_field(
            name="Configured limits",
            value=(
                f"Daily cap: **{DAILY_CAP} AP/player**\n"
                + " · ".join(
                    f"{LABELS[key]}: {REWARDS[key]} AP max"
                    for key in LABELS
                )
                + "\nDifficulty: Easy 50% · Medium 75% · Hard 100%"
            ),
            inline=False,
        )
        embed.add_field(
            name="Daily game breakdown",
            value="\n".join(f"{LABELS[key]}: **{game_counts[key]}** scored plays" for key in LABELS),
            inline=False,
        )
        embed.add_field(
            name="Owner commands",
            value=(
                "`a activities admin player @user` · "
                "`a activities admin reset @user [game|all]` · "
                "`a activities admin preview [game] [difficulty]`"
            ),
            inline=False,
        )
        await ctx.send(embed=embed)

    @activities_admin.command(name="player")
    async def activities_admin_player(self, ctx, member: discord.User):
        """Inspect one player's Arcade score, attempts, wallet and achievements."""
        if not await _is_progression_owner(ctx):
            return await ctx.send("Owner only.")
        if self._game() is None:
            return await ctx.send("Mini-game diagnostics unavailable: MuseumGame is not loaded.")
        _, player = await self._load_player(member.id)
        daily = player.get("astral_activities")
        if not isinstance(daily, dict) or daily.get("date") != _today():
            daily = {"date": _today(), "played": [], "points": 0, "wins": 0}
        weekly = player.get("astral_activity_week")
        weekly_points = int(weekly.get("points", 0) or 0) if isinstance(weekly, dict) and weekly.get("week") == _week() else 0
        played_today = set(daily.get("played", []))
        game_stats = player.get("arcade_game_stats") if isinstance(player.get("arcade_game_stats"), dict) else {}
        lines = []
        for key in LABELS:
            stats = game_stats.get(key) if isinstance(game_stats.get(key), dict) else {}
            lines.append(
                f"**{LABELS[key]}:** {'Used' if key in played_today else 'Available'} today · "
                f"{int(stats.get('wins', 0) or 0)}/{int(stats.get('plays', 0) or 0)} wins · "
                f"{int(stats.get('points', 0) or 0)} lifetime AP"
            )
        achievements = [
            value for value in player.get("achievements", [])
            if isinstance(value, str) and value.startswith("arcade_")
        ]
        embed = discord.Embed(title=f"Mini-game record · {member}", color=discord.Color.from_rgb(155, 123, 255))
        embed.add_field(
            name="Daily record (UTC)",
            value=(
                f"Date: **{_today()}**\nAP: **{int(daily.get('points', 0) or 0)}/{DAILY_CAP}**\n"
                f"Correct answers: **{int(daily.get('wins', 0) or 0)}**\n"
                + "\n".join(lines)
            ),
            inline=False,
        )
        embed.add_field(
            name="Long-term progression",
            value=(
                f"Lifetime AP: **{int(player.get('astral_activity_points', 0) or 0):,}**\n"
                f"Spendable AP: **{int(player.get('astral_activity_spendable_ap', 0) or 0):,}**\n"
                f"This week's AP: **{weekly_points:,}**\n"
                f"Arcade achievements: **{len(achievements)}**"
            ),
            inline=False,
        )
        await ctx.send(embed=embed)

    @activities_admin.command(name="reset")
    async def activities_admin_reset(self, ctx, member: discord.User, game_key: str = "all"):
        """Reset daily eligibility; lifetime and weekly leaderboard scores remain intact."""
        if not await _is_progression_owner(ctx):
            return await ctx.send("Owner only.")
        key = str(game_key or "all").strip().lower()
        if key not in {"all", *LABELS.keys()}:
            return await ctx.send("Invalid game. Use memory, cipher, expedition, raid, or all.")
        game = self._game()
        if game is None:
            return await ctx.send("Mini-game reset unavailable: MuseumGame is not loaded.")
        async with game._user_lock(member.id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(member.id), data)
            daily = player.get("astral_activities")
            if not isinstance(daily, dict) or daily.get("date") != _today():
                daily = {"date": _today(), "played": [], "points": 0, "wins": 0}
            if key == "all":
                daily = {"date": _today(), "played": [], "points": 0, "wins": 0}
            else:
                daily["played"] = [item for item in daily.get("played", []) if item != key]
            player["astral_activities"] = daily
            await game._save_data(data)
        scope = "all games (daily eligibility and daily AP counter)" if key == "all" else f"{LABELS[key]} eligibility"
        await ctx.send(
            f"Reset {scope} for {member.mention}. Lifetime AP, spendable AP and weekly leaderboard scores were not changed.",
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @activities_admin.command(name="preview")
    async def activities_admin_preview(self, ctx, game_key: str, difficulty: str = "medium"):
        """Generate a no-reward preview without consuming attempts or modifying player data."""
        if not await _is_progression_owner(ctx):
            return await ctx.send("Owner only.")
        key = str(game_key or "").strip().lower()
        tier = str(difficulty or "medium").strip().lower()
        if key not in LABELS:
            return await ctx.send("Invalid game. Use memory, cipher, expedition, or raid.")
        if tier not in DIFFICULTY_MULTIPLIERS:
            return await ctx.send("Invalid difficulty. Use easy, medium, or hard.")
        if key == "memory":
            reveal, question, answer, options, explanation = _make_memory_challenge("en", tier)
            prompt = f"{reveal}\n\n**Question:** {question}"
            rounds = [(prompt, answer, options, explanation)]
        elif key == "raid":
            rounds = [_make_raid_challenge("en", tier) for _ in range(3)]
        else:
            maker = {"cipher": _make_cipher_challenge, "expedition": _make_expedition_challenge}[key]
            rounds = [maker("en", tier)]
        embed = discord.Embed(
            title=f"Preview · {LABELS[key]} · {tier.title()}",
            description="\n\n".join(
                f"**Round {index + 1}**\n{item[0]}" for index, item in enumerate(rounds)
            ),
            color=discord.Color.from_rgb(85, 200, 232),
        )
        for index, item in enumerate(rounds):
            prompt, answer, options, explanation = item
            embed.add_field(
                name=f"Round {index + 1} · Owner answer",
                value=f"Answer: **{answer}**\nChoices: {' · '.join(options)}\n{explanation}",
                inline=False,
            )
        embed.set_footer(text="Preview only — no attempt, AP, Coins or player data changed.")
        await ctx.send(embed=embed)

    @activities.command(name="exchange", description="Exchange earned Astral Points for limited weekly supplies")
    async def activities_exchange(self, ctx, resource: str, amount: int = 1):
        """Exchange spendable AP; lifetime leaderboard points are never deducted."""
        game = self._game()
        if game is None:
            return await ctx.send("The Museum systems are still loading. Please try again.")
        language = await self._language(ctx.author.id)
        aliases = {"coin": "coins", "coins": "coins", "shard": "shards", "shards": "shards",
                   "geode": "rough", "rough": "rough", "rough_geode": "rough"}
        resource_key = aliases.get(str(resource or "").strip().lower(), "")
        if resource_key not in {"coins", "shards", "rough"}:
            return await ctx.send(ui_text(language, "Choose coins, shards, or rough."))
        amount = max(1, min(100, int(amount)))
        async with game._user_lock(ctx.author.id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(ctx.author.id), data)
            result = exchange_ap(
                player, resource_key, amount, _week(),
                SHARD_CURRENCY.get("key", "astral_shards"),
            )
            if not result.get("ok"):
                reason = result.get("reason")
                if reason == "weekly_cap":
                    return await ctx.send(_tr(
                        language, "Weekly {resource} exchange cap reached ({cap}).",
                        resource=resource_key, cap=result.get("cap"),
                    ))
                if reason == "insufficient_ap":
                    return await ctx.send(_tr(
                        language,
                        "Not enough spendable AP: need {cost}, have {balance}. Lifetime AP is leaderboard-only.",
                        cost=result.get("cost"), balance=result.get("balance"),
                    ))
                return await ctx.send("That AP exchange is unavailable.")
            await game._save_data(data)
        await ctx.send(_tr(
            language,
            "Exchanged {cost} AP for {reward} {resource}. Spendable AP: {balance}. Weekly cap used: {used}/{cap}.",
            cost=result["cost"], reward=result["reward"], resource=resource_key,
            balance=result["balance"], used=result["used"], cap=result["cap"],
        ))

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
