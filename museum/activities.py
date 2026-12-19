"""Astral Activities: skill-based daily minigames with non-spendable score."""
from __future__ import annotations

import random
import asyncio
import io
import secrets
import unicodedata
import hashlib
import json
import time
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
from museum.phone_mode import is_phone_mode, set_phone_mode
from museum.ui_policy import disable_view, defer_interaction, interaction_is_done
from museum.activities_telemetry import record_activity_event, telemetry_summary
from museum.community_timezone import get_timezone
async def _disable_activity_view_on_timeout(view):
    """Disable expired activity controls and update the visible message."""
    disable_view(view)
    message = getattr(view, "message", None)
    if message is not None:
        try:
            await message.edit(view=view)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            pass


from museum.player_progression import (
    EXPLORER_ROLE_NAMES, LEGACY_EXPLORER_ROLE_ID, MAIN_ROLE_LADDER,
    evaluate_player_roles, is_opt_in_membership_role, progression_sync_target_ids,
)

DAILY_CAP = 400
ARCADE_CHECKPOINT_MAX_AGE_SECONDS = 24 * 60 * 60
# Stable for this Python process, different after a bot restart. This prevents
# duplicate Resume clicks from creating multiple live Discord views for one run.
ARCADE_RESUME_PROCESS_ID = secrets.token_hex(16)


def _arcade_checkpoint_is_live(value, now=None):
    if not isinstance(value, dict):
        return False
    try:
        if int(value.get("version", 0)) != 1:
            return False
        updated_at = float(value.get("updated_at", 0))
    except (TypeError, ValueError, OverflowError):
        return False
    current = time.time() if now is None else float(now)
    return 0 <= current - updated_at < ARCADE_CHECKPOINT_MAX_AGE_SECONDS


def _arcade_checkpoint_can_resume(checkpoint, process_id, now=None):
    """A live checkpoint is resumable only when no view owns it in this process."""
    token = str(process_id or "")
    return bool(
        token
        and _arcade_checkpoint_is_live(checkpoint, now=now)
        and checkpoint.get("resume_process_id") != token
    )


def _claim_arcade_resume(checkpoint, process_id, now=None):
    """Atomically claim a live checkpoint for one view in this bot process.

    Call while holding the player's save lock. A new process can claim a run
    left behind by a crashed process, but duplicate clicks in one process cannot.
    """
    token = str(process_id or "")
    if not _arcade_checkpoint_can_resume(checkpoint, token, now=now):
        return False
    checkpoint["resume_process_id"] = token
    return True


def _release_arcade_resume(checkpoint, process_id, run_id):
    """Release only the matching process's lease for the same active run."""
    if not isinstance(checkpoint, dict):
        return False
    if (
        checkpoint.get("resume_process_id") != str(process_id or "")
        or checkpoint.get("run_id") != str(run_id or "")
    ):
        return False
    checkpoint.pop("resume_process_id", None)
    return True


REWARDS = {"memory": 50, "cipher": 50, "expedition": 50, "raid": 50}
DIFFICULTY_MULTIPLIERS = {"easy": 0.50, "medium": 0.75, "hard": 1.00, "impossible": 2.00, "initiate": 0.50, "adept": 0.75, "expert": 1.00, "master": 1.25, "nightmare": 1.50}


def _difficulty_reward(key, difficulty):
    """Difficulty scales AP within each game's existing hard-tier ceiling."""
    cap = int(REWARDS[key])
    tier = str(difficulty or "adept").lower()
    return max(0, int(cap * DIFFICULTY_MULTIPLIERS.get(tier, 0.75) + 0.5))


def _difficulty_options(answer, options, difficulty, language="en"):
    """Apply answer pressure without inventing visibly fake distractors."""
    answer = str(answer)
    valid = list(dict.fromkeys(str(item) for item in options))
    if answer not in valid:
        valid.insert(0, answer)
    wanted = {"easy": 3, "initiate": 3, "medium": 4, "adept": 4, "hard": 5, "expert": 4, "master": 4, "nightmare": 4, "impossible": 4}.get(str(difficulty).lower(), 4)
    # Four-sector games have a natural four-choice ceiling. Their hard tier
    # comes from more complex evidence, never from a "fake" fifth answer.
    count = min(wanted, len(valid))
    result = [answer, *(item for item in valid if item != answer)][:count]
    random.shuffle(result)
    return result
LABELS = {
    "memory": "Astral Paradox",
    "cipher": "Astral Cipher",
    "expedition": "Geode: Fracture Protocol",
    "raid": "Astral Raid",
}


async def _is_progression_owner(ctx):
    """Allow the bot/application owner or the owner/admin of this guild.

    Role reconciliation is scoped to the current guild, so its owner and
    administrators are trusted operators here. Keep application-owner checks
    for bot-wide administration and DMs.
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


def _today(player=None, data=None, guild_id=None, now=None):
    """Return the player's local calendar date, falling back to guild timezone/UTC."""
    player = player if isinstance(player, dict) else {}
    timezone_name = player.get("timezone")
    if not timezone_name and guild_id is not None and isinstance(data, dict):
        guild_zones = data.get("_guild_timezones")
        if isinstance(guild_zones, dict):
            timezone_name = guild_zones.get(str(guild_id))
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(get_timezone(timezone_name)).date().isoformat()


def _week():
    now = datetime.now(timezone.utc)
    return f"{now.isocalendar().year}-W{now.isocalendar().week:02d}"


def _interaction_message_is_ephemeral(interaction):
    """Return whether a component was opened from an ephemeral source message."""
    flags = getattr(getattr(interaction, "message", None), "flags", None)
    return bool(getattr(flags, "ephemeral", False))


async def _defer_component(interaction, *, update_source=False):
    """Use the shared acknowledgement policy before any slow activity work."""
    await defer_interaction(
        interaction,
        ephemeral=not update_source,
        thinking=True if not update_source else False,
        update_source=update_source,
    )


def _transaction_label(language, raw_item):
    raw = str(raw_item or "Unknown")
    if raw in COSMETIC_CATALOG:
        return ui_text(language, COSMETIC_CATALOG[raw]["name"])
    resource_labels = {
        "coins": "Coins", "shards": "Astral Shards",
        "rough": "Rough Geode", "astral": "Astral Geode",
        "mythic_fragments": "Mythic Fragments",
    }
    if raw in resource_labels:
        return ui_text(language, resource_labels[raw])
    if raw.endswith(" fragment"):
        return raw[:-9] + " " + ui_text(language, "Fragments")
    return raw


def _tr(language, template, **values):
    return ui_text(language, template).format(**values)


def _cosmetic_owned(player, item_id, item):
    if item.get("seasonal"):
        active_season = season_for_week(_week())
        seasonal = player.get("astral_arcade_seasonal_cosmetics")
        return isinstance(seasonal, dict) and item_id in (seasonal.get(active_season) or [])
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
        equipped = owned and (
            player.get(f"astral_arcade_seasonal_equipped_{item.get('kind')}") == item_id if item.get("seasonal")
            else player.get("astral_arcade_equipped_frame") == item_id if item.get("kind") == "frame"
            else player.get("astral_arcade_primary_badge") == item_id if item.get("kind") == "badge"
            else player.get("equipped_title") == item.get("value") if item.get("kind") == "title"
            else False
        )
        season_record = player.get("astral_activity_season")
        active_season = season_for_week(_week())
        season_score = (
            int(season_record.get("points", 0) or 0)
            if isinstance(season_record, dict) and season_record.get("season") == active_season else 0
        )
        season_gate = int(item.get("season_score_required", 0) or 0)
        status = (
            ui_text(language, "EQUIPPED") if equipped else
            ui_text(language, "OWNED") if owned else
            f"{ui_text(language, 'LOCKED')} · {season_gate:,} {ui_text(language, 'Season Score')}"
            if item.get("seasonal") and season_score < season_gate else
            f"{item['cost']} AP"
        )
        action = f"a arcade cosmetic_equip {item_id}" if owned else f"a arcade cosmetic_buy {item_id}"
        embed = discord.Embed(
            title=f"{item.get('icon', '✨')} {ui_text(language, item['name'])}",
            description=f"**{ui_text(language, item.get('rarity', 'Rare'))}** · {ui_text(language, item.get('category', 'Cosmetics'))}"
                        + (f" · {ui_text(language, 'Active season only')}" if item.get('seasonal') else "")
                        + f"\n**{status}**\n{action}",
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
    return _activity_text(language, LABELS[key])



_ACTIVITY_EXTRA_COPY = {
    "Open ASTRAL ARCADE and play multi-encounter challenges": {
        "vi": "Mở ASTRAL ARCADE và tham gia các thử thách nhiều màn.",
        "ja": "ASTRAL ARCADEを開き、複数エンカウントのチャレンジをプレイします。",
        "zh-CN": "打开 ASTRAL ARCADE，挑战多轮关卡。",
        "hi": "ASTRAL ARCADE खोलें और कई चरणों वाली चुनौतियाँ खेलें।",
        "ko": "ASTRAL ARCADE를 열고 여러 조우로 구성된 도전에 참여하세요.",
    },
    "Astral Paradox": {
        "vi": "Nghịch Lý Tinh Tú", "ja": "星間パラドックス",
        "zh-CN": "星际悖论", "hi": "एस्ट्रल पैराडॉक्स", "ko": "아스트랄 패러독스",
    },
    "Astral Cipher": {
        "vi": "Mật Mã Tinh Tú", "ja": "星界暗号",
        "zh-CN": "星际密码", "hi": "एस्ट्रल सिफर", "ko": "아스트랄 암호",
    },
    "Astral Raid": {
        "vi": "Đột Kích Tinh Tú", "ja": "星界レイド",
        "zh-CN": "星际突袭", "hi": "एस्ट्रल रेड", "ko": "아스트랄 레이드",
    },
    "Geode: Fracture Protocol": {
        "vi": "Geode: Giao Thức Rạn Nứt", "ja": "ジオード：破砕プロトコル",
        "zh-CN": "晶石：裂变协议", "hi": "जियोड: फ्रैक्चर प्रोटोकॉल", "ko": "지오드: 프랙처 프로토콜",
    },
    "Initiate": {
        "vi": "Nhập Môn", "ja": "入門", "zh-CN": "入门", "hi": "प्रारंभिक", "ko": "입문",
    },
    "Adept": {
        "vi": "Thuần Thục", "ja": "熟練", "zh-CN": "熟练", "hi": "कुशल", "ko": "숙련",
    },
    "Expert": {
        "vi": "Chuyên Gia", "ja": "エキスパート", "zh-CN": "专家", "hi": "विशेषज्ञ", "ko": "전문가",
    },
    "Master": {
        "vi": "Bậc Thầy", "ja": "マスター", "zh-CN": "大师", "hi": "मास्टर", "ko": "마스터",
    },
    "Nightmare": {
        "vi": "Ác Mộng", "ja": "悪夢", "zh-CN": "噩梦", "hi": "दुःस्वप्न", "ko": "악몽",
    },
    "Impossible": {
        "vi": "Bất khả thi", "ja": "不可能", "zh-CN": "不可能",
        "hi": "असंभव", "ko": "불가능",
    },
    "Initiate: 50% AP. Adept: 75% AP. Expert: 100% AP. Master: 125% AP. Nightmare: 150% AP. Impossible: 200% AP. Daily cap: 400 AP.": {
        "vi": "Nhập Môn: 50% AP. Thuần Thục: 75% AP. Chuyên Gia: 100%. Bậc Thầy: 125%. Ác Mộng: 150%. Bất Khả Thi: 200%. Giới hạn ngày: 400 AP.",
        "ja": "入門：AP 50%。熟練：75%。エキスパート：100%。マスター：125%。悪夢：150%。不可能：200%。1日の上限は400 APです。",
        "zh-CN": "入门：50% AP。熟练：75%。专家：100%。大师：125%。噩梦：150%。不可能：200%。每日上限：400 AP。",
        "hi": "प्रारंभिक: 50% AP। कुशल: 75%। विशेषज्ञ: 100%। मास्टर: 125%। दुःस्वप्न: 150%। असंभव: 200%। दैनिक सीमा: 400 AP।",
        "ko": "입문: AP 50%. 숙련: 75%. 전문가: 100%. 마스터: 125%. 악몽: 150%. 불가능: 200%. 일일 한도: 400 AP.",
    },
    "Enter Answer": {
        "vi": "Nhập đáp án", "ja": "答えを入力", "zh-CN": "输入答案",
        "hi": "उत्तर दर्ज करें", "ko": "정답 입력",
    },
    "Submit your exact answer": {
        "vi": "Nhập chính xác đáp án", "ja": "正確な答えを入力",
        "zh-CN": "输入准确答案", "hi": "सटीक उत्तर दर्ज करें",
        "ko": "정확한 답 입력",
    },
    "Type your answer here": {
        "vi": "Nhập đáp án tại đây", "ja": "ここに答えを入力",
        "zh-CN": "在此输入答案", "hi": "यहाँ अपना उत्तर लिखें",
        "ko": "여기에 정답 입력",
    },
    "Impossible mode disables hints and requires a rigorous written proof on applicable puzzles.": {
        "vi": "Chế độ Bất khả thi loại bỏ toàn bộ gợi ý trắc nghiệm. Hãy tự nhập đáp án chính xác.",
        "ja": "不可能モードでは選択肢のヒントがありません。正確な答えを入力してください。",
        "zh-CN": "不可能模式移除所有选择题提示，请直接输入准确答案。",
        "hi": "असंभव मोड में बहुविकल्पीय संकेत नहीं हैं। सटीक उत्तर स्वयं दर्ज करें।",
        "ko": "불가능 모드에서는 객관식 힌트가 없습니다. 정답을 직접 입력하세요。",
    },
}

_ACTIVITY_EXTRA_COPY["Choose one of four games, then select one of six difficulty levels"] = {
    "vi": "Chọn một trong bốn trò chơi, sau đó chọn một trong sáu cấp độ khó.",
    "ja": "4つのゲームから選び、6段階の難易度から選択してください。",
    "zh-CN": "从四款游戏中选择一款，再从六个难度等级中选择。",
    "hi": "चार गेम में से एक चुनें, फिर छह कठिनाई स्तरों में से चुनें।",
    "ko": "4개 게임 중 하나를 선택한 뒤 6개 난이도 중 하나를 선택하세요.",
}


_ACTIVITY_EXTRA_COPY["Initiate: 50% AP. Adept: 75% AP. Expert: 100% AP. Master: 125% AP. Nightmare: 150% AP. Impossible: 200% AP. Daily cap: 400 AP."] = {
    "vi": "Nhập Môn: 50% AP. Thuần Thục: 75%. Chuyên Gia: 100%. Bậc Thầy: 125%. Ác Mộng: 150%. Bất Khả Thi: 200%. Giới hạn ngày: 400 AP.",
    "ja": "入門：AP 50%。熟練：75%。エキスパート：100%。マスター：125%。悪夢：150%。不可能：200%。1日の上限は400 APです。",
    "zh-CN": "入门：50% AP。熟练：75%。专家：100%。大师：125%。噩梦：150%。不可能：200%。每日上限：400 AP。",
    "hi": "प्रारंभिक: 50% AP। कुशल: 75%। विशेषज्ञ: 100%। मास्टर: 125%। दुःस्वप्न: 150%। असंभव: 200%। दैनिक सीमा: 400 AP।",
    "ko": "입문: AP 50%. 숙련: 75%. 전문가: 100%. 마스터: 125%. 악몽: 150%. 불가능: 200%. 일일 한도: 400 AP.",
}

_ACTIVITY_EXTRA_COPY["Impossible mode disables hints and requires a rigorous written proof on applicable puzzles."] = {
    "vi": "Cấp Bất Khả Thi tắt toàn bộ gợi ý và yêu cầu bài chứng minh chặt chẽ bằng văn bản ở những câu phù hợp.",
    "ja": "不可能難易度ではヒントが無効になり、対象パズルでは厳密な文章による証明が必要です。",
    "zh-CN": "不可能难度会禁用提示，并要求对适用谜题提交严谨的书面证明。",
    "hi": "असंभव कठिनाई में संकेत बंद रहते हैं और संबंधित पहेलियों के लिए कठोर लिखित प्रमाण देना आवश्यक है।",
    "ko": "불가능 난이도에서는 힌트가 비활성화되며 해당 퍼즐은 엄밀한 서면 증명을 요구합니다.",
}


def _activity_text(language, phrase):
    locale = normalize_language(language)
    return _ACTIVITY_EXTRA_COPY.get(phrase, {}).get(locale, phrase)


def _normalize_activity_answer(value):
    """Normalize harmless casing/spacing differences without accepting near-misses."""
    text = unicodedata.normalize("NFKC", str(value or "")).strip().casefold()
    text = text.replace("->", "→").replace("➜", "→")
    text = " ".join(text.split())
    text = text.replace(" → ", "→").replace("→ ", "→").replace(" →", "→")
    return text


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


def _memory_options(answer, mode, symbols, count=5):
    """Build a requested number of distinct, plausible recall answers."""
    answer = str(answer)
    count = max(2, int(count))
    choices = {answer}
    if mode in {"sequence", "reverse", "path"}:
        target = answer.split(" → ")
        variants = []
        for index, current in enumerate(target):
            for replacement in symbols:
                if str(replacement) == current:
                    continue
                candidate = target.copy()
                candidate[index] = str(replacement)
                variants.append(" → ".join(candidate))
        variants = list(dict.fromkeys(variants))
        random.shuffle(variants)
        choices.update(variants[:count - 1])
    elif mode == "grid":
        try:
            target = int(answer)
        except (TypeError, ValueError):
            target = 1
        pool = [str(value) for value in range(1, max(2, len(symbols) + 1)) if value != target]
        # Grid distractors must be other cell numbers, never unrelated glyphs.
        if target > len(pool) + 1:
            pool = [str(value) for value in range(1, target + 1) if value != target]
        random.shuffle(pool)
        choices.update(pool[:count - 1])
    elif mode in {"position", "shift", "match"}:
        pool = list(dict.fromkeys(str(item) for item in symbols if str(item) != answer))
        random.shuffle(pool)
        choices.update(pool[:count - 1])
    else:
        pool = [str(n) for n in range(1, 12) if str(n) != answer]
        random.shuffle(pool)
        choices.update(pool[:count - 1])
    result = list(choices)
    random.shuffle(result)
    return result



_CIPHER_ADVANCED_COPY = {
    "en": {
        "affine": "A=0, B=1, ... Z=25. A cipher transforms each letter with E(x)=(a×x+b) mod 26. Given a={a}, b={b}, decode: {encoded}.",
        "affine_explanation": "Use the modular inverse of {a} to reverse the mapping, then remove offset {b}. The plaintext is {answer}.",
        "modular": "A signal passes through two locked gates in order: y=({a}×x+{b}) mod {m}, then z=({c}×y+{d}) mod {m}. The final signal is z={z}. Recover the original x.",
        "modular_explanation": "Reverse the second gate first, then the first. The original signal is {answer}.",
    },
    "vi": {
        "affine": "Quy ước A=0, B=1, ... Z=25. Mật mã biến đổi từng chữ bằng E(x)=(a×x+b) mod 26. Với a={a}, b={b}, hãy giải mã: {encoded}.",
        "affine_explanation": "Dùng nghịch đảo modulo của {a} để đảo phép biến đổi, sau đó bỏ độ lệch {b}. Bản rõ là {answer}.",
        "modular": "Tín hiệu đi qua hai cổng theo thứ tự: y=({a}×x+{b}) mod {m}, sau đó z=({c}×y+{d}) mod {m}. Tín hiệu cuối là z={z}. Hãy tìm x ban đầu.",
        "modular_explanation": "Đảo ngược cổng thứ hai trước, rồi đến cổng thứ nhất. Tín hiệu ban đầu là {answer}.",
    },
    "ja": {
        "affine": "A=0, B=1, ... Z=25 とする。暗号は E(x)=(a×x+b) mod 26 で各文字を変換する。a={a}, b={b} のとき、{encoded} を解読せよ。",
        "affine_explanation": "{a} のモジュラ逆数で変換を戻し、オフセット {b} を取り除く。平文は {answer}。",
        "modular": "信号は2つのゲートを順に通る：y=({a}×x+{b}) mod {m}、次に z=({c}×y+{d}) mod {m}。最終信号は z={z}。元の x を求めよ。",
        "modular_explanation": "まず2番目のゲートを逆変換し、次に1番目を逆変換する。元の信号は {answer}。",
    },
    "zh-CN": {
        "affine": "设 A=0、B=1……Z=25。密码按 E(x)=(a×x+b) mod 26 转换每个字母。已知 a={a}、b={b}，解码：{encoded}。",
        "affine_explanation": "使用 {a} 的模逆元撤销变换，再去除偏移量 {b}。明文为 {answer}。",
        "modular": "信号依次通过两道闸门：y=({a}×x+{b}) mod {m}，然后 z=({c}×y+{d}) mod {m}。最终信号为 z={z}。求原始 x。",
        "modular_explanation": "先逆转第二道闸门，再逆转第一道。原始信号为 {answer}。",
    },
    "hi": {
        "affine": "A=0, B=1, ... Z=25 मानें। सिफर हर अक्षर को E(x)=(a×x+b) mod 26 से बदलता है। a={a}, b={b} होने पर {encoded} को डिकोड करें।",
        "affine_explanation": "परिवर्तन को उलटने के लिए {a} का मॉड्यूलर व्युत्क्रम लें, फिर {b} ऑफ़सेट हटाएँ। मूल पाठ {answer} है।",
        "modular": "संकेत क्रम से दो द्वारों से गुजरता है: y=({a}×x+{b}) mod {m}, फिर z=({c}×y+{d}) mod {m}। अंतिम संकेत z={z} है। मूल x ज्ञात करें।",
        "modular_explanation": "पहले दूसरे द्वार को उलटें, फिर पहले को। मूल संकेत {answer} है।",
    },
    "ko": {
        "affine": "A=0, B=1, ... Z=25로 둔다. 암호는 각 문자를 E(x)=(a×x+b) mod 26으로 변환한다. a={a}, b={b}일 때 {encoded}를 해독하라.",
        "affine_explanation": "{a}의 모듈러 역원으로 변환을 되돌린 뒤 오프셋 {b}를 제거한다. 평문은 {answer}이다.",
        "modular": "신호는 두 관문을 순서대로 통과한다: y=({a}×x+{b}) mod {m}, 다음 z=({c}×y+{d}) mod {m}. 최종 신호는 z={z}이다. 원래 x를 구하라.",
        "modular_explanation": "두 번째 관문을 먼저 역연산한 뒤 첫 번째 관문을 역연산한다. 원래 신호는 {answer}이다.",
    },
}


_CIPHER_VIGENERE_COPY = {
    "en": ("Decrypt {ciphertext} using the repeating key {key}. A=0 through Z=25; subtract each key letter modulo 26.", "Subtract the repeating key shifts from the ciphertext. The plaintext is {answer}."),
    "vi": ("Giải mã {ciphertext} bằng khóa lặp {key}. Quy ước A=0 đến Z=25; trừ độ dịch của từng chữ khóa theo modulo 26.", "Trừ lần lượt độ dịch của khóa lặp khỏi bản mã. Bản rõ là {answer}."),
    "ja": ("反復鍵 {key} を使って {ciphertext} を解読せよ。A=0～Z=25 とし、各鍵文字の値を26で割った余りで減算する。", "鍵のシフトを繰り返し減算する。平文は {answer}。"),
    "zh-CN": ("使用重复密钥 {key} 解密 {ciphertext}。规定 A=0 到 Z=25；按模26逐位减去密钥字母的数值。", "依次减去重复密钥的位移量。明文是 {answer}。"),
    "hi": ("दोहराई जाने वाली कुंजी {key} से {ciphertext} को डिक्रिप्ट करें। A=0 से Z=25; हर कुंजी अक्षर का मान modulo 26 घटाएँ।", "दोहराई गई कुंजी के शिफ्ट घटाएँ। मूल पाठ {answer} है।"),
    "ko": ("반복 키 {key}를 사용해 {ciphertext}를 해독하라. A=0부터 Z=25이며 각 키 문자의 값을 mod 26으로 뺀다.", "반복 키의 이동값을 차례로 뺀다. 평문은 {answer}이다."),
}


def _generate_cipher_challenge_raw(language, difficulty=None):
    """Generate a cipher puzzle whose numeric complexity follows the selected tier."""
    tier_name = str(difficulty or random.choice(("easy", "medium", "hard"))).lower()
    mode_pools = {
        "easy": ("equation", "sequence", "binary", "caesar"),
        "medium": ("equation", "sequence", "binary", "caesar", "affine"),
        "hard": ("equation", "sequence", "binary", "caesar", "affine", "modular", "vigenere"),
        "impossible": ("equation", "sequence", "binary", "caesar", "affine", "modular", "vigenere"),
    }
    mode = random.choice(mode_pools.get(tier_name, mode_pools["medium"]))
    tiers = {"easy": "I", "medium": "II", "hard": "III", "impossible": "IV"}
    tier = tiers.get(tier_name, "II")

    if mode == "equation":
        upper = {"I": 12, "II": 34, "III": 48, "IV": 90}[tier]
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
        start = random.randint(2, 12 if tier == "I" else 36 if tier == "II" else 60 if tier == "III" else 120)
        step = random.randint(2, 6 if tier == "I" else 14 if tier == "II" else 18 if tier == "III" else 35)
        length = random.randint(3, 4 if tier == "I" else 7 if tier == "II" else 9 if tier == "III" else 12)
        if tier in {"III", "IV"} and random.choice((True, False)):
            acceleration = random.randint(2, 5 if tier == "III" else 11)
            differences = [step + acceleration * index for index in range(length)]
            values = [start]
            for difference in differences[:-1]:
                values.append(values[-1] + difference)
            answer = values[-1] + differences[-1]
            rule = _tr(language, "The difference increases by {step} each time.", step=acceleration)
        elif random.choice((True, False)):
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
    elif mode == "affine":
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        multipliers = (3, 5, 7, 9, 11, 15, 17, 19, 21, 23, 25)
        a = random.choice(multipliers)
        b = random.randint(1, 25)
        words = ("ORBIT", "NOVA", "COMET", "ASTRA", "LUNAR", "ECHOES", "QUASAR")
        word = random.choice(words if tier in {"I", "II"} else ("QUASAR", "NEBULAE", "STELLAR", "PULSAR"))
        encoded = "".join(alphabet[(a * alphabet.index(char) + b) % 26] for char in word)
        locale = normalize_language(language)
        template = _CIPHER_ADVANCED_COPY.get(locale, _CIPHER_ADVANCED_COPY["en"])["affine"]
        prompt = template.format(a=a, b=b, encoded=encoded)
        answer = word
        explanation = _CIPHER_ADVANCED_COPY.get(locale, _CIPHER_ADVANCED_COPY["en"])["affine_explanation"].format(
            answer=answer, a=a, b=b,
        )
        options = [answer]
        for index in range(len(word)):
            for replacement in alphabet:
                if replacement == word[index]:
                    continue
                candidate = word[:index] + replacement + word[index + 1:]
                if candidate not in options:
                    options.append(candidate)
        random.shuffle(options)
        options = options[:5]
    elif mode == "vigenere":
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        words = (
            ("NEBULA", "STELLAR", "PULSAR", "QUASAR", "ORBITAL", "GALAXY")
            if tier == "III"
            else ("SUPERNOVA", "CONSTELLATION", "INTERSTELLAR", "ASTROPHYSICS", "COSMOLOGICAL", "GALACTICCORE")
        )
        word = random.choice(words)
        key_length = random.randint(3, 4) if tier == "III" else random.randint(4, 6)
        key = "".join(random.choice(alphabet) for _ in range(key_length))
        encoded = "".join(
            alphabet[(alphabet.index(char) + alphabet.index(key[index % key_length])) % 26]
            for index, char in enumerate(word)
        )
        locale = normalize_language(language)
        prompt_template, explanation_template = _CIPHER_VIGENERE_COPY.get(
            locale, _CIPHER_VIGENERE_COPY["en"],
        )
        prompt = prompt_template.format(ciphertext=encoded, key=key)
        answer = word
        explanation = explanation_template.format(answer=answer)
        options = [answer]
        for index in range(len(word)):
            for replacement in alphabet:
                if replacement == word[index]:
                    continue
                candidate = word[:index] + replacement + word[index + 1:]
                if candidate not in options:
                    options.append(candidate)
        random.shuffle(options)
        options = options[:5]
    elif mode == "modular":
        modulus = random.choice((29, 31, 37) if tier == "III" else (97, 101, 103))
        a, c = random.choice((2, 3, 5, 7, 11, 13, 17, 19)), random.choice((2, 3, 5, 7, 11, 13, 17, 19))
        b, d = random.randint(1, modulus - 1), random.randint(1, modulus - 1)
        answer = random.randint(0, modulus - 1)
        intermediate = (a * answer + b) % modulus
        final_signal = (c * intermediate + d) % modulus
        locale = normalize_language(language)
        template = _CIPHER_ADVANCED_COPY.get(locale, _CIPHER_ADVANCED_COPY["en"])["modular"]
        prompt = template.format(a=a, b=b, c=c, d=d, m=modulus, z=final_signal)
        explanation = _CIPHER_ADVANCED_COPY.get(locale, _CIPHER_ADVANCED_COPY["en"])["modular_explanation"].format(
            answer=answer,
        )
        options = list(dict.fromkeys(
            (answer, (answer + 1) % modulus, (answer - 1) % modulus,
             (answer + 2) % modulus, (answer - 2) % modulus)
        ))
    elif mode == "binary":
        bits = random.randint(5, 6 if tier == "I" else 10 if tier == "II" else 13 if tier == "III" else 18)
        answer = random.randint(2 ** (bits - 1), (2 ** bits) - 1)
        binary = format(answer, f"0{bits}b")
        prompt = _tr(language, "Convert the binary rune {binary} into a decimal number.", binary=binary)
        explanation = _tr(language, "Binary {binary} equals decimal {answer}.", binary=binary, answer=answer)
        options = [answer, answer - 1, answer + 1, answer + 2, answer - 2]
    else:
        words = ("NOVA", "LUNA", "ORBIT", "STAR", "ECHO", "COMET", "ASTRA")
        word = random.choice(words)
        shift = random.randint(1, 5 if tier == "I" else 15 if tier == "II" else 22 if tier == "III" else 25)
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
            for offset in range(1, 26):
                candidate = list(word)
                candidate[index] = alphabet[(alphabet.index(candidate[index]) + offset) % 26]
                candidate = "".join(candidate)
                if candidate not in options:
                    options.append(candidate)

    unique = list(dict.fromkeys(str(value) for value in options))
    if str(answer) not in unique:
        unique.insert(0, str(answer))
    while len(unique) < 5:
        candidate = f"{answer}{len(unique)}" if mode == "caesar" else str(int(answer) + len(unique) + 2)
        if candidate not in unique:
            unique.append(candidate)
    options = unique[:5]
    random.shuffle(options)
    return prompt, str(answer), options, explanation




_EXPEDITION_HARD_COPY = {
    "en": (
        "Your scanner reports four sectors: {scan}. The entry protocol allows only a stable sector with pressure at or below {threshold}%. Which sector is safe?",
        "The {sector} sector is stable and its pressure is within the {threshold}% safety limit.",
    ),
    "vi": (
        "Máy quét báo cáo bốn khu vực: {scan}. Quy trình chỉ cho phép vào khu vực ổn định có áp suất không quá {threshold}%. Khu vực nào an toàn?",
        "Khu vực {sector} ổn định và áp suất nằm trong giới hạn an toàn {threshold}%.",
    ),
    "ja": (
        "スキャナーの4区域の測定値：{scan}。進入できるのは圧力が{threshold}%以下の安定区域のみ。安全な区域は？",
        "{sector}区域は安定しており、圧力は安全基準の{threshold}%以内です。",
    ),
    "zh-CN": (
        "扫描器报告四个区域：{scan}。只有稳定且压力不超过{threshold}%的区域可以进入。哪个区域安全？",
        "{sector}区域状态稳定，压力在{threshold}%的安全阈值以内。",
    ),
    "hi": (
        "स्कैनर के चार क्षेत्रों की रीडिंग: {scan}। केवल स्थिर और {threshold}% या उससे कम दबाव वाला क्षेत्र सुरक्षित है। कौन-सा क्षेत्र सुरक्षित है?",
        "{sector} क्षेत्र स्थिर है और उसका दबाव {threshold}% की सुरक्षित सीमा में है।",
    ),
    "ko": (
        "스캐너의 네 구역 판독값: {scan}. 안정 상태이며 압력이 {threshold}% 이하인 구역만 진입할 수 있습니다. 안전한 구역은?",
        "{sector} 구역은 안정 상태이며 압력이 안전 한도 {threshold}% 이내입니다.",
    ),
    "es": (
        "El escáner informa de cuatro sectores: {scan}. Solo se puede entrar en un sector estable con presión igual o inferior al {threshold}%. ¿Cuál es seguro?",
        "El sector {sector} está estable y su presión se encuentra dentro del límite seguro del {threshold}%.",
    ),
    "fr": (
        "Le scanner indique quatre secteurs : {scan}. Seul un secteur stable avec une pression inférieure ou égale à {threshold}% est accessible. Lequel est sûr ?",
        "Le secteur {sector} est stable et sa pression respecte la limite de sécurité de {threshold}%.",
    ),
    "de": (
        "Der Scanner meldet vier Sektoren: {scan}. Nur ein stabiler Sektor mit höchstens {threshold}% Druck darf betreten werden. Welcher ist sicher?",
        "Sektor {sector} ist stabil und sein Druck liegt innerhalb des Sicherheitslimits von {threshold}%.",
    ),
}


_EXPEDITION_ROUTE_TERMS = {
    "en": {"route": "Route", "stable": "stable", "unstable": "unstable", "fuel": "fuel", "total": "total"},
    "vi": {"route": "Tuyến", "stable": "ổn định", "unstable": "bất ổn", "fuel": "nhiên liệu", "total": "tổng"},
    "ja": {"route": "航路", "stable": "安定", "unstable": "不安定", "fuel": "燃料", "total": "合計"},
    "zh-CN": {"route": "路线", "stable": "稳定", "unstable": "不稳定", "fuel": "燃料", "total": "总计"},
    "hi": {"route": "मार्ग", "stable": "स्थिर", "unstable": "अस्थिर", "fuel": "ईंधन", "total": "कुल"},
    "ko": {"route": "경로", "stable": "안정", "unstable": "불안정", "fuel": "연료", "total": "합계"},
}


_EXPEDITION_ROUTE_COPY = {
    "en": "Choose the only route where BOTH segments are stable, each pressure reading is at or below {pressure_limit}%, and combined fuel use is at or below {fuel_limit}.\n{scan}",
    "vi": "Chọn tuyến đường duy nhất thỏa mãn TẤT CẢ: cả HAI chặng đều ổn định, áp suất mỗi chặng không vượt {pressure_limit}%, và tổng nhiên liệu không vượt {fuel_limit}.\n{scan}",
    "ja": "唯一の安全な航路を選べ。2区間とも安定し、各区間の圧力が{pressure_limit}%以下、合計燃料が{fuel_limit}以下であること。\n{scan}",
    "zh-CN": "选择唯一符合全部条件的路线：两个区段都稳定，每段压力不超过{pressure_limit}%，总燃料消耗不超过{fuel_limit}。\n{scan}",
    "hi": "एकमात्र मार्ग चुनें जिसमें दोनों खंड स्थिर हों, प्रत्येक का दबाव {pressure_limit}% या उससे कम हो, और कुल ईंधन {fuel_limit} से अधिक न हो।\n{scan}",
    "ko": "유일하게 안전한 경로를 선택하라. 두 구간 모두 안정 상태이고, 각 구간 압력은 {pressure_limit}% 이하이며, 총 연료는 {fuel_limit} 이하여야 한다.\n{scan}",
}


def _generate_expedition_challenge_raw(language, difficulty="medium"):
    """Generate scanner encounters with multi-constraint route planning at higher tiers."""
    difficulty = str(difficulty or "medium").lower()
    sectors = ("North", "East", "South", "West")
    mode = random.choice(
        ("hazard_scan", "resonance", "echo_map", "relic_trace", "route_plan")
        if difficulty in {"hard", "impossible"} else
        ("hazard_scan", "resonance", "echo_map", "relic_trace")
    )
    answer = random.choice(sectors)

    if mode == "route_plan":
        locale = normalize_language(language)
        pressure_limit = random.randint(30, 36) if difficulty == "hard" else random.randint(18, 24)
        fuel_limit = random.randint(12, 16) if difficulty == "hard" else random.randint(8, 11)
        words = _EXPEDITION_ROUTE_TERMS.get(locale, _EXPEDITION_ROUTE_TERMS["en"])
        route_names = tuple(f"{words['route']} {letter}" for letter in "ABCD")
        route_pairs = [("North", "East"), ("East", "South"), ("South", "West"), ("West", "North")]
        safe_index = random.randrange(4)
        records = []
        for index, (first, second) in enumerate(route_pairs):
            if index == safe_index:
                p1 = random.randint(max(1, pressure_limit - 8), pressure_limit)
                p2 = random.randint(max(1, pressure_limit - 8), pressure_limit)
                f1 = random.randint(2, max(2, fuel_limit // 2))
                f2 = random.randint(2, max(2, fuel_limit - f1))
                while f1 + f2 > fuel_limit:
                    f2 = max(1, f2 - 1)
                states = ("stable", "stable")
            else:
                failure = random.choice(("hazard", "pressure", "fuel"))
                states = ("unstable", "stable") if failure == "hazard" else ("stable", "stable")
                p1 = random.randint(pressure_limit + 1, pressure_limit + 15) if failure == "pressure" else random.randint(5, pressure_limit)
                p2 = random.randint(5, pressure_limit)
                f1 = random.randint(fuel_limit + 1, fuel_limit + 5) if failure == "fuel" else random.randint(2, max(2, fuel_limit // 2))
                f2 = random.randint(2, 5)
            total_fuel = f1 + f2
            records.append(
                f"{route_names[index]} ({_tr(language, first)} → {_tr(language, second)}): "
                f"{words[states[0]]}, {p1}% / {f1} {words['fuel']}; "
                f"{words[states[1]]}, {p2}% / {f2} {words['fuel']}; "
                f"{words['total']} {total_fuel}"
            )
        answer = route_names[safe_index]
        scan = "\n".join(records)
        template = _EXPEDITION_ROUTE_COPY.get(locale, _EXPEDITION_ROUTE_COPY["en"])
        prompt = template.format(pressure_limit=pressure_limit, fuel_limit=fuel_limit, scan=scan)
        explanation = {
            "en": "{route} is the only route satisfying both stability checks, both pressure limits and the combined fuel budget.",
            "vi": "{route} là tuyến duy nhất đáp ứng cả hai điều kiện ổn định, giới hạn áp suất và ngân sách nhiên liệu.",
            "ja": "{route}だけが、2区間の安定性・圧力制限・合計燃料の条件をすべて満たす。",
            "zh-CN": "{route}是唯一同时满足两段稳定性、压力限制和总燃料预算的路线。",
            "hi": "{route} ही एकमात्र मार्ग है जो दोनों स्थिरता जाँच, दबाव सीमा और कुल ईंधन बजट पूरा करता है।",
            "ko": "{route}만이 두 구간의 안정성, 압력 제한, 총 연료 예산을 모두 충족한다.",
        }.get(locale, "{route} is the only route satisfying both stability checks, both pressure limits and the combined fuel budget.").format(route=answer)
        route_options = list(route_names)
    elif mode == "hazard_scan":
        if difficulty in {"medium", "hard", "impossible"}:
            threshold = (random.randint(45, 55) if difficulty == "medium" else
                         random.randint(25, 35) if difficulty == "hard" else
                         random.randint(12, 22))
            hazards = {sector: random.choice(("unstable", "toxic", "blocked", "stable")) for sector in sectors}
            hazards[answer] = "stable"
            pressure = {
                sector: (
                    random.randint(5, threshold)
                    if sector == answer
                    else random.randint(threshold + 1, 90) if hazards[sector] == "stable"
                    else random.randint(5, 90)
                )
                for sector in sectors
            }
            scan = " | ".join(
                f"{_tr(language, sector)}: {_tr(language, hazards[sector])} / {pressure[sector]}%"
                for sector in sectors
            )
            locale = normalize_language(language)
            prompt_template, explanation_template = _EXPEDITION_HARD_COPY.get(
                locale, _EXPEDITION_HARD_COPY["en"]
            )
            prompt = prompt_template.format(scan=scan, threshold=threshold)
            explanation = explanation_template.format(
                sector=_tr(language, answer), threshold=threshold,
            )
        else:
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
        target = random.randint(*{"easy": (2, 8), "medium": (24, 90), "hard": (120, 260), "impossible": (700, 1800)}.get(difficulty, (24, 90)))
        if difficulty == "impossible":
            # Impossible keeps the same target scale but moves every decoy
            # within three points, making the correct reading much harder to spot.
            decoy_offsets = [-3, -2, -1, 1, 2, 3]
        elif difficulty == "hard":
            decoy_offsets = list(range(-9, 10))
        elif difficulty == "medium":
            decoy_offsets = [*range(-22, -9), *range(10, 23)]
        else:
            decoy_offsets = list(range(1, max(10, target + 5)))
        readings = {}
        for sector in sectors:
            offset = random.choice([n for n in decoy_offsets if n != 0])
            readings[sector] = max(1, target + offset)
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
            signal=" | ".join(random.sample(
                ("A7-19", "C2-44", "M8-03", "R5-21"),
                {"easy": 1, "medium": 2, "hard": 3, "impossible": 4}.get(difficulty, 2),
            )) + " | " + scan,
            clue=clues[answer],
        )
        explanation = _tr(
            language, "The {sector} beacon carries the matching trail marker: {clue}.",
            sector=_tr(language, answer), clue=clues[answer],
        )

    else:  # relic_trace
        symbols = ("✦", "◆", "☾", "◇")
        trace_length = {"easy": 3, "medium": 7, "hard": 9, "impossible": 14}.get(difficulty, 7)
        traces = {}
        for sector in sectors:
            trace = []
            for _ in range(trace_length):
                choices = [symbol for symbol in symbols if not trace or symbol != trace[-1]]
                trace.append(random.choice(choices))
            traces[sector] = trace
        # Every decoy has no adjacent duplicates. Hide the single matching
        # pair at a variable position so longer tiers require scanning the full
        # trace instead of spotting the same opening pattern every time.
        pair_index = random.randint(0, trace_length - 2)
        pair_candidates = [
            symbol for symbol in symbols
            if (pair_index == 0 or traces[answer][pair_index - 1] != symbol)
            and (pair_index + 2 >= trace_length or traces[answer][pair_index + 2] != symbol)
        ]
        pair = random.choice(pair_candidates or symbols)
        traces[answer][pair_index:pair_index + 2] = [pair, pair]
        scan = " | ".join(
            f"{_tr(language, sector)}: {' '.join(traces[sector])}" for sector in sectors
        )
        prompt = _tr(
            language,
            "The relic's signature is two identical adjacent symbols. Trace readings — {scan}. Which sector contains the matching signature?",
            scan=scan,
        )
        explanation = _tr(
            language, "The {sector} trace contains adjacent matching relic symbols ({symbol}).",
            sector=_tr(language, answer), symbol=pair,
        )

    options = route_options if mode == "route_plan" else list(sectors)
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


# Localized ranked Weakpoint instructions for the higher tactical tiers.
_RAID_WEAKPOINT_RANK_COPY = {
    "en": (
        "The Rift Warden exposes multiple sectors. Integrity readings: {scan}. Strike the exposed sector with the lowest integrity.",
        "The {sector} sector has the lowest integrity among exposed targets.",
    ),
    "vi": (
        "Hộ Vệ Khe Nứt để lộ nhiều khu vực. Chỉ số giáp: {scan}. Hãy tấn công khu vực đang lộ điểm yếu có độ bền giáp thấp nhất.",
        "Khu vực {sector} có độ bền giáp thấp nhất trong số các mục tiêu đang lộ điểm yếu.",
    ),
    "ja": (
        "裂け目の守護者が複数の区域を露出させた。装甲耐久値：{scan}。露出した区域のうち、耐久値が最も低い場所を攻撃せよ。",
        "{sector}区域は露出した標的の中で装甲耐久値が最も低い。",
    ),
    "zh-CN": (
        "裂隙守卫暴露了多个区域。装甲完整度读数：{scan}。攻击暴露区域中装甲完整度最低的区域。",
        "{sector}区域是暴露目标中装甲完整度最低的区域。",
    ),
    "hi": (
        "रिफ्ट रक्षक ने कई क्षेत्र खोल दिए हैं। कवच अखंडता रीडिंग: {scan}। खुले क्षेत्रों में सबसे कम कवच अखंडता वाले क्षेत्र पर हमला करें।",
        "{sector} क्षेत्र खुले लक्ष्यों में सबसे कम कवच अखंडता वाला क्षेत्र है।",
    ),
    "ko": (
        "균열 수호자가 여러 구역을 노출했다. 장갑 내구도 판독값: {scan}. 노출된 구역 중 장갑 내구도가 가장 낮은 곳을 공격하라.",
        "{sector} 구역은 노출된 표적 중 장갑 내구도가 가장 낮다.",
    ),
}

_RAID_PHASE_SHIFT_EXPLANATION = {
    "en": "The final shield order places {sector} in slot {slot}; phase {phase} resolves to that slot after all transformations.",
    "vi": "Thứ tự khiên cuối cùng đặt {sector} ở vị trí {slot}; pha {phase} tương ứng vị trí đó sau toàn bộ biến đổi.",
    "ja": "最終シールド順では{sector}区域が{slot}番目にある。すべての変換後、フェーズ{phase}はその位置に対応する。",
    "zh-CN": "最终护盾顺序中，{sector}位于第{slot}位；完成全部变换后，第{phase}阶段对应此位置。",
    "hi": "अंतिम ढाल क्रम में {sector} स्थान {slot} पर है; सभी बदलावों के बाद चरण {phase} इसी स्थान से मेल खाता है।",
    "ko": "최종 보호막 순서에서 {sector} 구역은 {slot}번째에 있다. 모든 변환 후 {phase}단계는 해당 위치에 해당한다.",
}


_RAID_PHASE_SHIFT_COPY = {
    "en": "The Warden's initial shield order is {cycle}. Apply these changes IN ORDER: {operations}. After all changes, which sector is unshielded at phase {phase}? The order repeats every four phases.",
    "vi": "Thứ tự khiên ban đầu của Hộ Vệ là {cycle}. Áp dụng các thay đổi THEO ĐÚNG THỨ TỰ: {operations}. Sau tất cả thay đổi, khu vực nào mất khiên ở pha {phase}? Chu kỳ lặp lại sau mỗi bốn pha.",
    "ja": "守護者の初期シールド順は {cycle}。次の変更を記載順に適用せよ：{operations}。すべて適用した後、フェーズ{phase}で無防備な区域は？順序は4フェーズごとに繰り返す。",
    "zh-CN": "守卫的初始护盾顺序为{cycle}。请按顺序应用以下变化：{operations}。全部应用后，第{phase}阶段哪个区域没有护盾？顺序每四阶段循环一次。",
    "hi": "रक्षक का प्रारंभिक ढाल क्रम {cycle} है। इन बदलावों को दिए गए क्रम में लागू करें: {operations}। सभी बदलावों के बाद चरण {phase} में कौन-सा क्षेत्र असुरक्षित है? क्रम हर चार चरण में दोहरता है।",
    "ko": "수호자의 초기 보호막 순서는 {cycle}이다. 다음 변경을 순서대로 적용하라: {operations}. 모든 변경 후 {phase}단계에서 보호막이 없는 구역은? 순서는 네 단계마다 반복된다.",
}


_RAID_SECTORS = {
    "en": ("North", "East", "South", "West"),
    "vi": ("Bắc", "Đông", "Nam", "Tây"),
    "ja": ("北", "東", "南", "西"),
    "zh-CN": ("北", "东", "南", "西"),
    "hi": ("उत्तर", "पूर्व", "दक्षिण", "पश्चिम"),
    "ko": ("북쪽", "동쪽", "남쪽", "서쪽"),
}


def _generate_raid_challenge_raw(language, difficulty="medium"):
    """Generate a tactical encounter scaled to the selected difficulty."""
    difficulty = str(difficulty or "medium").lower()
    language = normalize_language(language)
    locale = language if language in _RAID_COPY else "en"
    sectors = _RAID_SECTORS[locale]
    mode, prompt_template, explanation_template = random.choice(_RAID_COPY[locale]["modes"])
    if difficulty in {"hard", "impossible"} and random.random() < 0.55:
        mode = "phase_shift"
    answer = random.choice(sectors)

    if mode == "weakpoint":
        status = {"en": ("Armored", "Guarded", "Exposed"), "vi": ("Có giáp", "Được bảo vệ", "Lộ điểm yếu"), "ja": ("装甲", "防御中", "露出"), "zh-CN": ("装甲", "防护中", "暴露"), "hi": ("बख़्तरबंद", "सुरक्षित", "खुला"), "ko": ("장갑", "방어 중", "노출")}[locale]
        if difficulty == "easy":
            readings = {sector: random.choice(status[:2]) for sector in sectors}
            readings[answer] = status[2]
            scan = " | ".join(f"{sector}: {readings[sector]}" for sector in sectors)
            values = {"scan": scan, "sector": answer}
        else:
            # More sectors are viable targets at each tier. Higher tiers use
            # increasingly close integrity values, so players must compare the
            # scanner data instead of simply spotting the word "Exposed".
            exposed_count = {"medium": 2, "hard": 3, "impossible": 4}.get(difficulty, 2)
            integrity_range = {
                "medium": (35, 70), "hard": (10, 30), "impossible": (1, 12),
            }.get(difficulty, (35, 70))
            exposed = random.sample(list(sectors), exposed_count)
            integrity_values = random.sample(
                range(integrity_range[0], integrity_range[1] + 1), exposed_count,
            )
            integrity_by_sector = dict(zip(exposed, integrity_values))
            answer = min(integrity_by_sector, key=integrity_by_sector.get)
            readings = {
                sector: (
                    f"{status[2]} / {integrity_by_sector[sector]}%"
                    if sector in integrity_by_sector else random.choice(status[:2])
                )
                for sector in sectors
            }
            scan = " | ".join(f"{sector}: {readings[sector]}" for sector in sectors)
            prompt_template, explanation_template = _RAID_WEAKPOINT_RANK_COPY[locale]
            values = {"scan": scan, "sector": answer}
    elif mode == "shield":
        cycle = list(sectors)
        random.shuffle(cycle)
        phase = random.randint(1, {"easy": 4, "medium": 10, "hard": 16, "impossible": 28}.get(difficulty, 10))
        answer = cycle[(phase - 1) % len(cycle)]
        displayed_cycle = _repeat_cycle_to_phase(cycle, phase)
        values = {"cycle": " → ".join(displayed_cycle), "phase": phase, "sector": answer}
    elif mode == "phase_shift":
        initial = list(sectors)
        random.shuffle(initial)
        current = initial.copy()
        operation_count = 2 if difficulty == "hard" else 4
        operations = []
        for _ in range(operation_count):
            if random.choice(("rotate", "swap")) == "rotate":
                shift = random.choice((1, 2, 3))
                current = current[shift:] + current[:shift]
                if locale == "vi":
                    description = f"xoay trái {shift} vị trí"
                elif locale == "ja":
                    description = f"左へ{shift}位置回転"
                elif locale == "zh-CN":
                    description = f"向左轮换{shift}位"
                elif locale == "hi":
                    description = f"{shift} स्थान बाईं ओर घुमाएँ"
                elif locale == "ko":
                    description = f"왼쪽으로 {shift}칸 회전"
                else:
                    description = f"rotate left {shift} position(s)"
            else:
                first, second = random.sample(range(4), 2)
                current[first], current[second] = current[second], current[first]
                if locale == "vi":
                    description = f"đổi chỗ vị trí {first + 1} và {second + 1}"
                elif locale == "ja":
                    description = f"{first + 1}番目と{second + 1}番目を交換"
                elif locale == "zh-CN":
                    description = f"交换第{first + 1}位和第{second + 1}位"
                elif locale == "hi":
                    description = f"स्थान {first + 1} और {second + 1} को बदलें"
                elif locale == "ko":
                    description = f"{first + 1}번과 {second + 1}번 위치 교환"
                else:
                    description = f"swap positions {first + 1} and {second + 1}"
            operations.append(description)
        phase = random.randint(5, 16 if difficulty == "hard" else 28)
        answer = current[(phase - 1) % len(current)]
        template = _RAID_PHASE_SHIFT_COPY.get(locale, _RAID_PHASE_SHIFT_COPY["en"])
        values = {
            "cycle": " → ".join(initial),
            "operations": "; ".join(operations),
            "phase": phase,
        }
        prompt = template.format(**values)
        explanation = _RAID_PHASE_SHIFT_EXPLANATION.get(
            locale, _RAID_PHASE_SHIFT_EXPLANATION["en"],
        ).format(
            sector=answer, slot=(phase - 1) % 4 + 1, phase=phase,
        )
        options = list(sectors)
        random.shuffle(options)
        return prompt, answer, options, explanation
    elif mode == "power":
        target = random.randint(*{"easy": (8, 20), "medium": (35, 90), "hard": (120, 260), "impossible": (700, 1800)}.get(difficulty, (35, 90)))
        if difficulty == "impossible":
            offsets = [-2, -1, 1, 2]
            decoys = random.sample(offsets, len(sectors) - 1)
            readings = {
                sector: max(1, target + offset)
                for sector, offset in zip((sector for sector in sectors if sector != answer), decoys)
            }
        elif difficulty == "hard":
            offsets = [-3, -2, -1, 1, 2, 3]
            decoys = random.sample(offsets, len(sectors) - 1)
            readings = {
                sector: max(1, target + offset)
                for sector, offset in zip((sector for sector in sectors if sector != answer), decoys)
            }
        elif difficulty == "medium":
            offsets = [-14, -11, -8, -5, 5, 8, 11, 14]
            decoys = random.sample(offsets, len(sectors) - 1)
            readings = {
                sector: max(1, target + offset)
                for sector, offset in zip((sector for sector in sectors if sector != answer), decoys)
            }
        else:
            readings = {sector: random.choice([n for n in range(8, max(35, target + 12)) if n != target]) for sector in sectors}
        readings[answer] = target
        scan = " | ".join(f"{sector}: {readings[sector]}" for sector in sectors)
        values = {"target": target, "scan": scan, "sector": answer}
    else:
        marker_pool = ("✦", "◆", "☾", "◇", "⌘", "⬟", "✧", "✪")
        markers = marker_pool[:{"easy": 3, "medium": 4, "hard": 6, "impossible": 8}.get(difficulty, 4)]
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


_MEMORY_NBACK_COPY = {
    "en": (
        "Track this {n}-back signal stream: {sequence}",
        "How many times does the current symbol exactly match the symbol {n} positions earlier? Ignore nearer repeats.",
        "There are {count} exact {n}-back matches in the stream.",
    ),
    "vi": (
        "Theo dõi chuỗi tín hiệu {n}-back này: {sequence}",
        "Có bao nhiêu lần ký hiệu hiện tại trùng khớp chính xác với ký hiệu cách trước {n} vị trí? Bỏ qua các lần lặp gần hơn.",
        "Chuỗi có {count} lần khớp chính xác theo quy tắc {n}-back.",
    ),
    "ja": (
        "この{n}-back信号列を追跡せよ：{sequence}",
        "現在の記号がちょうど{n}つ前の記号と一致する回数はいくつ？それより近い位置の繰り返しは無視すること。",
        "この列には正確な{n}-back一致が{count}回ある。",
    ),
    "zh-CN": (
        "追踪这组{n}-back信号序列：{sequence}",
        "当前符号与恰好前面第{n}个位置的符号完全相同的情况有几次？忽略距离更近的重复。",
        "序列中共有{count}次精确的{n}-back匹配。",
    ),
    "hi": (
        "इस {n}-back संकेत क्रम को ट्रैक करें: {sequence}",
        "वर्तमान चिह्न ठीक {n} स्थान पहले के चिह्न से कितनी बार मेल खाता है? उससे पास की पुनरावृत्तियों को अनदेखा करें।",
        "इस क्रम में {count} सटीक {n}-back मिलान हैं।",
    ),
    "ko": (
        "이 {n}-back 신호 흐름을 추적하라: {sequence}",
        "현재 기호가 정확히 {n}칸 앞의 기호와 일치하는 횟수는? 더 가까운 반복은 무시하라.",
        "이 흐름에는 정확한 {n}-back 일치가 {count}회 있다.",
    ),
}


def _generate_memory_challenge_raw(language, difficulty="medium"):
    """Generate one of eight memory mechanics with tier-scaled recall load."""
    difficulty = str(difficulty or "medium").lower()
    sequence_lengths = {"easy": (4, 5), "medium": (10, 12), "hard": (14, 17), "impossible": (20, 26)}.get(difficulty, (6, 8))
    echo_lengths = {"easy": (4, 5), "medium": (10, 12), "hard": (14, 17), "impossible": (20, 26)}.get(difficulty, (6, 8))
    match_sizes = {"easy": 4, "medium": 7, "hard": 8, "impossible": 10}.get(difficulty, 5)
    shift_sizes = {"easy": 3, "medium": 6, "hard": 7, "impossible": 9}.get(difficulty, 4)
    motif_sizes = {"easy": 2, "medium": 5, "hard": 6, "impossible": 8}.get(difficulty, 3)
    path_lengths = {"easy": (3, 4), "medium": (9, 11), "hard": (14, 17), "impossible": (22, 28)}.get(difficulty, (5, 6))
    grid_sizes = {"easy": 3, "medium": 5, "hard": 7, "impossible": 9}.get(difficulty, 4)
    nback_lengths = {"easy": 5, "medium": 10, "hard": 13, "impossible": 18}.get(difficulty, 6)
    symbol_sets = [
        ["✦", "◆", "☾", "✧", "●", "⬟", "✪", "✹", "✵", "✷", "✸", "✺"],
        ["α", "β", "γ", "δ", "ε", "ζ", "η", "θ", "ι", "κ", "λ", "μ"],
        ["♈", "♉", "♊", "♋", "♌", "♍", "♎", "♏", "♐", "♑", "♒", "♓"],
    ]
    symbols = random.choice(symbol_sets)
    mode = random.choice((
        "sequence", "grid", "match", "shift",
        "echo", "nback", "pattern", "path",
    ))

    if mode == "sequence":  # Stellar Sequence
        length = random.randint(*sequence_lengths)
        sequence = [random.choice(symbols[:min(len(symbols), 5 + (1 if difficulty == "medium" else 2 if difficulty == "hard" else 5 if difficulty == "impossible" else 0))]) for _ in range(length)]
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
        cell_count = grid_sizes * grid_sizes
        answer = str(random.randint(1, cell_count))
        # Pair each cell number with a unique glyph so the target is not conveyed
        # by color alone and players can locate it reliably on any display.
        grid = [
            f"✦{cell:02d}" if cell == int(answer) else f"□{cell:02d}"
            for cell in range(1, cell_count + 1)
        ]
        rows = ["  ".join(grid[i:i + grid_sizes]) for i in range(0, cell_count, grid_sizes)]
        reveal = _tr(language, "Memorize the highlighted square in this {size}×{size} grid:\n{grid}",
                     size=grid_sizes, grid="\n".join(rows))
        question = _tr(language, "Which numbered square was highlighted?") + " " + " / ".join(map(str, range(1, cell_count + 1)))
        explanation = _tr(language, "Square {answer} was highlighted.", answer=answer)
        option_mode, option_symbols = "grid", list(map(str, range(1, cell_count + 1)))

    elif mode == "match":  # Relic Match
        pair_symbols = symbols[:match_sizes]
        answer = random.choice(pair_symbols)
        cards = pair_symbols + [answer]
        random.shuffle(cards)
        reveal = _tr(language, "Memorize these shuffled relic pairs: {cards}", cards="  ".join(cards))
        question = _tr(language, "Which symbol formed a matching pair?")
        explanation = _tr(language, "The matching pair was {answer}.", answer=answer)
        # Keep five plausible answer candidates even in Easy: the displayed
        # matched pair remains compact, but unused symbols are valid distractors.
        option_mode, option_symbols = "match", symbols[:max(match_sizes, 5)]

    elif mode == "shift":  # Reality Shift
        board_pool = symbols[:min(len(symbols), max(5, shift_sizes + 1))]
        board = random.sample(board_pool, min(shift_sizes, len(board_pool)))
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
        option_mode, option_symbols = "shift", symbols

    elif mode == "echo":  # Echo Recall: position, reverse or frequency
        length = random.randint(*echo_lengths)
        symbol_count = {"easy": 4, "medium": 6, "hard": 8, "impossible": 10}.get(difficulty, 6)
        sequence = [random.choice(symbols[:symbol_count]) for _ in range(length)]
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

    elif mode == "nback":  # Chrono Echo — continuous n-back updating with near-repeat lures
        n_value = {"easy": 2, "medium": 2, "hard": 3, "impossible": 4}.get(difficulty, 2)
        length = {"easy": 8, "medium": 12, "hard": 16, "impossible": 20}.get(difficulty, 12)
        match_count = {"easy": 1, "medium": 2, "hard": 3, "impossible": 4}.get(difficulty, 2)
        symbol_count = {"easy": 4, "medium": 6, "hard": 8, "impossible": 10}.get(difficulty, 6)
        sequence = [random.choice(symbols[:symbol_count]) for _ in range(length)]
        match_positions = set(random.sample(range(n_value, length), match_count))
        for index in range(n_value, length):
            target = sequence[index - n_value]
            if index in match_positions:
                sequence[index] = target
            else:
                lure = sequence[index - 1] if index > 0 and sequence[index - 1] != target else None
                alternatives = [item for item in symbols[:symbol_count] if item != target]
                sequence[index] = lure if lure is not None and random.random() < 0.5 else random.choice(alternatives)
        answer = str(sum(
            sequence[index] == sequence[index - n_value]
            for index in range(n_value, length)
        ))
        locale = normalize_language(language)
        reveal_template, question_template, explanation_template = _MEMORY_NBACK_COPY.get(
            locale, _MEMORY_NBACK_COPY["en"],
        )
        sequence_text = "  ".join(sequence)
        reveal = reveal_template.format(n=n_value, sequence=sequence_text)
        question = question_template.format(n=n_value)
        explanation = explanation_template.format(n=n_value, count=answer)
        option_mode, option_symbols = "count", symbols

    elif mode == "pattern":  # Pattern Forge
        motif_pool = symbols[:min(len(symbols), max(5, motif_sizes + 1))]
        motif = random.sample(motif_pool, min(motif_sizes, len(motif_pool)))
        sequence = motif + motif + motif[:-1]
        answer = motif[-1]
        reveal = _tr(language, "Memorize the repeating pattern: {sequence}",
                     sequence="  ".join(sequence))
        question = _tr(language, "Which symbol completes the repeating pattern?")
        explanation = _tr(language, "The pattern continues with {answer}.", answer=answer)
        option_mode, option_symbols = "position", symbols

    else:  # Nebula Path
        directions = ["↑", "→", "↓", "←"]
        length = random.randint(*path_lengths)
        route = [random.choice(directions) for _ in range(length)]
        answer = " → ".join(route)
        reveal = _tr(language, "Memorize the scout's nebula route: {route}", route="  ".join(route))
        question = _tr(language, "Which route did the scout travel in order?")
        explanation = _tr(language, "The route was {answer}.", answer=answer)
        option_mode, option_symbols = "path", directions

    options = _memory_options(answer, option_mode, option_symbols, count=5)
    return reveal, question, answer, options, explanation


class CosmeticShopView(discord.ui.View):
    """Private Discord-native cosmetic shop with a live, confirmed purchase flow."""

    CATEGORY_KEYS = (
        ("all", "All Items"),
        ("Profile Frames", "Profile Frames"),
        ("Badges", "Badges"),
        ("Player Titles", "Player Titles"),
        ("Seasonal Cosmetics", "Seasonal Cosmetics"),
    )

    def __init__(self, cog, owner_id, language, player=None, phone_mode=False):
        super().__init__(timeout=3600)
        self.cog = cog
        self.owner_id = int(owner_id)
        self.language = language
        self.player = dict(player) if isinstance(player, dict) else {}
        self.phone_mode = bool(phone_mode)
        self.category = "all"
        self.selected_item_id = None
        self.confirming = False
        self.processing = False
        self.message = None
        self.notice = None
        self._build_controls()

    def _active_season_score(self, player=None):
        player = self.player if player is None else player
        active_season = season_for_week(_week())
        season_record = player.get("astral_activity_season")
        if isinstance(season_record, dict) and season_record.get("season") == active_season:
            try:
                return max(0, int(season_record.get("points", 0) or 0))
            except (TypeError, ValueError, OverflowError):
                return 0
        return 0

    def _item_state(self, item_id=None, player=None):
        item_id = item_id or self.selected_item_id
        item = COSMETIC_CATALOG.get(item_id) if item_id else None
        player = self.player if player is None else player
        if item is None:
            return None

        owned = _cosmetic_owned(player, item_id, item)
        kind = item.get("kind")
        equipped = bool(owned and (
            player.get(f"astral_arcade_seasonal_equipped_{kind}") == item_id
            if item.get("seasonal")
            else player.get("astral_arcade_equipped_frame") == item_id
            if kind == "frame"
            else player.get("astral_arcade_primary_badge") == item_id
            if kind == "badge"
            else player.get("equipped_title") == item.get("value")
            if kind == "title"
            else False
        ))
        try:
            balance = max(0, int(player.get("astral_activity_spendable_ap", 0) or 0))
        except (TypeError, ValueError, OverflowError):
            balance = 0
        season_score = self._active_season_score(player)
        season_gate = max(0, int(item.get("season_score_required", 0) or 0))
        season_locked = bool(item.get("seasonal") and season_score < season_gate)
        can_buy = not owned and not season_locked and balance >= int(item.get("cost", 0))
        can_equip = owned and not equipped
        return {
            "id": item_id,
            "item": item,
            "owned": owned,
            "equipped": equipped,
            "balance": balance,
            "weekly_ap_remaining": weekly_ap_remaining(player, _week()),
            "season_score": season_score,
            "season_gate": season_gate,
            "season_locked": season_locked,
            "can_buy": can_buy,
            "can_equip": can_equip,
        }

    def _category_items(self):
        return [
            (item_id, item)
            for item_id, item in COSMETIC_CATALOG.items()
            if self.category == "all" or item.get("category") == self.category
        ]

    def _build_controls(self):
        self.clear_items()
        categories = [
            discord.SelectOption(
                label=ui_text(self.language, label)[:100],
                value=value,
                default=value == self.category,
            )
            for value, label in self.CATEGORY_KEYS
            if value == "all" or any(item.get("category") == value for item in COSMETIC_CATALOG.values())
        ]
        category_select = discord.ui.Select(
            placeholder=ui_text(self.language, "Select a category"),
            min_values=1, max_values=1, options=categories, row=0,
            custom_id="arcade:shop:category",
        )
        category_select.callback = self._select_category
        self.add_item(category_select)

        item_options = [
            discord.SelectOption(
                label=ui_text(self.language, item.get("name", item_id))[:100],
                value=item_id,
                description=f"{ui_text(self.language, item.get('rarity', 'Rare'))} · {int(item.get('cost', 0))} AP"[:100],
                default=item_id == self.selected_item_id,
                emoji=item.get("icon"),
            )
            for item_id, item in self._category_items()
        ]
        if item_options:
            item_select = discord.ui.Select(
                placeholder=ui_text(self.language, "Select a cosmetic"),
                min_values=1, max_values=1, options=item_options, row=1,
                custom_id="arcade:shop:item",
            )
            item_select.callback = self._select_item
            self.add_item(item_select)

        if self.confirming and self.selected_item_id:
            confirm = discord.ui.Button(
                label=ui_text(self.language, "Confirm Purchase"),
                style=discord.ButtonStyle.success,
                row=2,
                disabled=self.processing,
                custom_id="arcade:shop:confirm",
            )
            confirm.callback = self._confirm_purchase
            self.add_item(confirm)

            cancel = discord.ui.Button(
                label=ui_text(self.language, "Cancel"),
                style=discord.ButtonStyle.secondary,
                row=3 if self.phone_mode else 2,
                disabled=self.processing,
                custom_id="arcade:shop:cancel",
            )
            cancel.callback = self._cancel_purchase
            self.add_item(cancel)

            back = discord.ui.Button(
                label=ui_text(self.language, "Back to Arcade"),
                style=discord.ButtonStyle.secondary,
                row=4 if self.phone_mode else 3,
                disabled=self.processing,
                custom_id="arcade:shop:back",
            )
            back.callback = self._back_to_hub
            self.add_item(back)
        else:
            state = self._item_state()
            purchase = discord.ui.Button(
                label=ui_text(self.language, "Purchase"),
                style=discord.ButtonStyle.primary,
                row=2,
                disabled=self.processing or state is None or not state["can_buy"],
                custom_id="arcade:shop:purchase",
            )
            purchase.callback = self._request_purchase
            self.add_item(purchase)

            equip = discord.ui.Button(
                label=ui_text(self.language, "Equip"),
                style=discord.ButtonStyle.success,
                row=3 if self.phone_mode else 2,
                disabled=self.processing or state is None or not state["can_equip"],
                custom_id="arcade:shop:equip",
            )
            equip.callback = self._equip_selected
            self.add_item(equip)

            back = discord.ui.Button(
                label=ui_text(self.language, "Back to Arcade"),
                style=discord.ButtonStyle.secondary,
                row=4 if self.phone_mode else 2,
                disabled=self.processing,
                custom_id="arcade:shop:back",
            )
            back.callback = self._back_to_hub
            self.add_item(back)

        localize_view(self, self.language)

    def build_embed(self):
        balance = max(0, int(self.player.get("astral_activity_spendable_ap", 0) or 0))
        if self.selected_item_id is None:
            available = len(COSMETIC_CATALOG)
            weekly_remaining = weekly_ap_remaining(self.player, _week())
            description = (
                f"{ui_text(self.language, 'Choose a category and an item to inspect its details.')}\n\n"
                f"**{ui_text(self.language, 'Spendable AP')}:** {balance:,}\n"
                f"**{ui_text(self.language, 'Resource Exchange AP Remaining')}:** "
                f"{weekly_remaining:,} / {WEEKLY_RESOURCE_AP_CAP:,}\n"
                f"{ui_text(self.language, 'Cosmetic purchases do not consume the weekly resource AP cap.')}\n"
                f"**{ui_text(self.language, 'Cosmetics available')}:** {available}"
            )
            history = self.player.get("astral_activity_transactions")
            if isinstance(history, list) and history:
                recent = []
                for entry in reversed(history[-3:]):
                    if not isinstance(entry, dict):
                        continue
                    recent.append(_tr(
                        self.language, "• {item} ×{amount} · {spent} AP · {date}",
                        item=_transaction_label(self.language, entry.get("item")),
                        amount=entry.get("amount", 0),
                        spent=entry.get("ap_spent", 0),
                        date=str(entry.get("at", ""))[:10],
                    ))
                if recent:
                    description += f"\n\n**{ui_text(self.language, 'Recent transactions')}**\n" + "\n".join(recent)
            if self.notice:
                description += f"\n\n{self.notice}"
            return discord.Embed(
                title=ui_text(self.language, "✦ ASTRAL ARCADE · COSMETIC EXCHANGE"),
                description=description,
                color=discord.Color.from_rgb(35, 29, 69),
            )

        state = self._item_state()
        if state is None:
            self.selected_item_id = None
            return self.build_embed()
        item = state["item"]
        item_description = str(item.get("description") or "").strip()
        lines = []
        if item_description:
            lines.extend((ui_text(self.language, item_description), ""))
        lines.extend([
            f"**{ui_text(self.language, item.get('rarity', 'Rare'))}** · {ui_text(self.language, item.get('category', 'Cosmetics'))}",
            f"**{ui_text(self.language, 'Price')}:** {int(item.get('cost', 0)):,} AP",
            f"**{ui_text(self.language, 'Spendable AP')}:** {state['balance']:,} AP",
            f"**{ui_text(self.language, 'Resource Exchange AP Remaining')}:** {state['weekly_ap_remaining']:,} / {WEEKLY_RESOURCE_AP_CAP:,}",
            ui_text(self.language, "Cosmetic purchases do not consume the weekly resource AP cap."),
            f"**{ui_text(self.language, 'Ownership')}:** {ui_text(self.language, 'OWNED' if state['owned'] else 'Not Owned')}",
            f"**{ui_text(self.language, 'Equipment')}:** {ui_text(self.language, 'EQUIPPED' if state['equipped'] else 'Not Equipped')}",
        ])
        if item.get("seasonal"):
            lines.extend((
                f"**{ui_text(self.language, 'Season Score')}:** {state['season_score']:,} / {state['season_gate']:,}",
                f"**{ui_text(self.language, 'Availability')}:** {ui_text(self.language, 'Active season only')}",
            ))

        if self.confirming:
            lines.extend((
                "",
                f"**{ui_text(self.language, 'Confirm this purchase?')}**",
                _tr(
                    self.language,
                    "This will spend {cost} AP. Your balance will be checked again before payment.",
                    cost=int(item.get("cost", 0)),
                ),
            ))
        elif state["owned"] and not str(self.notice or "").startswith("Purchased "):
            lines.extend(("", ui_text(self.language, "You already own this cosmetic.")))
        elif state["season_locked"]:
            lines.extend(("", _tr(
                self.language,
                "This seasonal cosmetic requires {required} Season Score. Your current score is {score}.",
                required=state["season_gate"], score=state["season_score"],
            )))
        elif state["balance"] < int(item.get("cost", 0)):
            lines.extend(("", _tr(
                self.language,
                "Not enough spendable AP: need {cost}, have {balance}. Lifetime AP is leaderboard-only.",
                cost=int(item.get("cost", 0)), balance=state["balance"],
            )))
        elif state["can_buy"]:
            lines.extend(("", ui_text(self.language, "Available for purchase.")))
        if self.notice:
            lines.extend(("", self.notice))

        embed = discord.Embed(
            title=f"{item.get('icon', '✨')} {ui_text(self.language, item.get('name', self.selected_item_id))}",
            description="\n".join(lines)[:3900],
            color=discord.Color.from_rgb(35, 29, 69),
        )
        image_path = item.get("image")
        if image_path:
            image_url = "https://raw.githubusercontent.com/Astrix2815/ASTRIX/main/" + str(image_path).replace(" ", "%20")
            embed.set_thumbnail(url=image_url)
        return embed

    async def _authorized(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return False
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                ui_text(self.language, "This activity menu belongs to another player."),
                ephemeral=True,
            )
            return False
        return True

    async def _select_category(self, interaction):
        if not await self._authorized(interaction):
            return
        if self.processing:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."),
                ephemeral=True,
            )
        self.category = interaction.data.get("values", ["all"])[0]
        self.selected_item_id = None
        self.confirming = False
        self.notice = None
        self._build_controls()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def _select_item(self, interaction):
        if not await self._authorized(interaction):
            return
        if self.processing:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."),
                ephemeral=True,
            )
        value = interaction.data.get("values", [None])[0]
        if value not in COSMETIC_CATALOG or (
            self.category != "all"
            and COSMETIC_CATALOG[value].get("category") != self.category
        ):
            return await interaction.response.send_message(
                ui_text(self.language, "Unknown cosmetic item. Check a arcade cosmetics."),
                ephemeral=True,
            )
        self.selected_item_id = value
        self.confirming = False
        self.notice = None
        self._build_controls()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def _request_purchase(self, interaction):
        if not await self._authorized(interaction):
            return
        if self.processing:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."),
                ephemeral=True,
            )
        state = self._item_state()
        if state is None or not state["can_buy"]:
            self.notice = ui_text(self.language, "This cosmetic is not currently available for purchase.")
            self._build_controls()
            return await interaction.response.edit_message(embed=self.build_embed(), view=self)
        self.confirming = True
        self.notice = None
        self._build_controls()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def _cancel_purchase(self, interaction):
        if not await self._authorized(interaction):
            return
        if self.processing:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."),
                ephemeral=True,
            )
        self.confirming = False
        self.notice = ui_text(self.language, "Purchase cancelled. No AP was spent.")
        self._build_controls()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def _refresh_live_player(self, uid):
        game = self.cog._game()
        if game is None:
            raise RuntimeError("The Museum save service is unavailable")
        async with game._user_lock(uid):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(uid), data)
            snapshot = dict(player)
        self.player = snapshot
        return snapshot

    async def _confirm_purchase(self, interaction):
        if not await self._authorized(interaction):
            return
        if self.processing:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."),
                ephemeral=True,
            )
        if not self.confirming or not self.selected_item_id:
            return await interaction.response.send_message(
                ui_text(self.language, "Select a cosmetic before confirming a purchase."),
                ephemeral=True,
            )
        self.processing = True
        await _defer_component(interaction, update_source=True)
        game = self.cog._game()
        result = {"ok": False, "reason": "save_unavailable"}
        try:
            if game is not None:
                async with game._user_lock(self.owner_id):
                    data = await asyncio.to_thread(game._load_saves)
                    player = game._get_player(str(self.owner_id), data)
                    before_state = json.dumps(
                        player, sort_keys=True, ensure_ascii=False, default=str,
                    )
                    result = purchase_cosmetic(player, self.selected_item_id, _week())
                    after_state = json.dumps(
                        player, sort_keys=True, ensure_ascii=False, default=str,
                    )
                    # A rejected seasonal action may still expire a loan and
                    # restore the previously equipped permanent cosmetic.
                    if result.get("ok") or after_state != before_state:
                        await game._save_data(data)
                    self.player = dict(player)
            if result.get("ok"):
                self.notice = _tr(
                    self.language,
                    "Purchased {item} for {cost} AP. Spendable AP: {balance}.",
                    item=ui_text(self.language, result["name"]),
                    cost=result["cost"],
                    balance=result["balance"],
                )
            elif result.get("reason") in {"already_owned", "insufficient_ap", "season_rank_required"}:
                # build_embed() already renders the refreshed live status and
                # the precise reason; do not duplicate the same message below it.
                self.notice = None
            else:
                self.notice = ui_text(
                    self.language,
                    "The purchase could not be confirmed. Check your balance and ownership before trying again.",
                )
        except Exception as exc:
            print(f"[ASTRIX] cosmetic purchase failed: {type(exc).__name__}: {exc}", flush=True)
            self.notice = ui_text(
                self.language,
                "The purchase could not be confirmed. Check your balance and ownership before trying again.",
            )
        finally:
            self.processing = False
            self.confirming = False
            self._build_controls()
            await interaction.edit_original_response(embed=self.build_embed(), view=self)

    async def _equip_selected(self, interaction):
        if not await self._authorized(interaction):
            return
        if self.processing:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."),
                ephemeral=True,
            )
        if not self.selected_item_id:
            return await interaction.response.send_message(
                ui_text(self.language, "Select a cosmetic before choosing an action."),
                ephemeral=True,
            )
        self.processing = True
        await _defer_component(interaction, update_source=True)
        game = self.cog._game()
        try:
            result = {"ok": False, "reason": "save_unavailable"}
            if game is not None:
                async with game._user_lock(self.owner_id):
                    data = await asyncio.to_thread(game._load_saves)
                    player = game._get_player(str(self.owner_id), data)
                    before_state = json.dumps(
                        player, sort_keys=True, ensure_ascii=False, default=str,
                    )
                    result = equip_cosmetic(player, self.selected_item_id)
                    after_state = json.dumps(
                        player, sort_keys=True, ensure_ascii=False, default=str,
                    )
                    if result.get("ok") or after_state != before_state:
                        await game._save_data(data)
                    self.player = dict(player)
            if result.get("ok"):
                self.notice = _tr(
                    self.language,
                    "Equipped {item}. Open a profile to preview your cosmetic identity.",
                    item=ui_text(self.language, result["name"]),
                )
            elif result.get("reason") == "not_owned":
                self.notice = ui_text(self.language, "You do not own that cosmetic yet.")
            else:
                self.notice = ui_text(self.language, "Unknown cosmetic item. Check a arcade cosmetics.")
        except Exception as exc:
            print(f"[ASTRIX] cosmetic equip failed: {type(exc).__name__}: {exc}", flush=True)
            self.notice = ui_text(self.language, "The cosmetic could not be equipped. Your saved equipment was not changed.")
        finally:
            self.processing = False
            self._build_controls()
            await interaction.edit_original_response(embed=self.build_embed(), view=self)

    async def _back_to_hub(self, interaction):
        if not await self._authorized(interaction):
            return
        if self.processing:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."),
                ephemeral=True,
            )
        self.stop()
        await self.cog.open_hub(interaction, edit=True)

    async def on_timeout(self):
        self.stop()
        disable_view(self)
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass


class ActivitiesHub(discord.ui.View):
    def __init__(self, cog, owner_id, language, phone_mode=False, resume_available=False):
        super().__init__(timeout=3600)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.phone_mode = bool(phone_mode)
        self.resume_available = bool(resume_available)
        self.message = None
        self.transitioning = False
        self._layout_toggle_processing = False
        game_buttons = (
            ("memory", "✨", discord.ButtonStyle.primary),
            ("expedition", "🧭", discord.ButtonStyle.success),
            ("cipher", "🔐", discord.ButtonStyle.primary),
            ("raid", "⚔", discord.ButtonStyle.danger),
        )
        for index, (key, emoji, style) in enumerate(game_buttons):
            button = discord.ui.Button(
                label=_activity_label(language, key)[:80],
                emoji=emoji,
                style=style,
                row=(index // 2) if self.phone_mode else 0,
                custom_id=f"arcade:hub:{key}",
            )
            button.callback = self._callback(key)
            self.add_item(button)
        menu_options = [discord.SelectOption(label=ui_text(language, label)[:100], value=key, emoji=emoji)
                        for key, label, emoji in (
                            ("layout", "Phone / PC Layout", "📱"), ("statistics", "Statistics", "📊"),
                            ("exchange", "Resource Exchange", "💱"), ("cosmetics", "Cosmetics", "✨"),
                            ("season", "Season Rewards", "🏅"), ("achievements", "Achievements", "🏆"), ("history", "History", "📜"))]
        menu_select = discord.ui.Select(placeholder=ui_text(language, "More options"),
                                        min_values=1, max_values=1, options=menu_options, row=2 if self.phone_mode else 1)
        menu_select.callback = self._select_menu
        self.add_item(menu_select)
        if self.resume_available:
            resume = discord.ui.Button(
                label=ui_text(language, "Resume Session"),
                style=discord.ButtonStyle.success,
                row=3 if self.phone_mode else 2,
            )
            resume.callback = self._resume
            self.add_item(resume)
        localize_view(self, language)

    async def _resume(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                ui_text(self.language, "This activity menu belongs to another player."),
                ephemeral=True,
            )
        if self.transitioning:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."),
                ephemeral=True,
            )
        self.transitioning = True
        self.stop()
        await self.cog.resume_session(interaction)

    async def _select_game(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                ui_text(self.language, "This activity menu belongs to another player."), ephemeral=True)
        key = interaction.data.get("values", [None])[0]
        if key in LABELS:
            if self.transitioning:
                return await interaction.response.send_message(
                    ui_text(self.language, "This action is already being processed."), ephemeral=True
                )
            self.transitioning = True
            self.stop()
            await self.cog.open_intro(interaction, key)

    async def _select_menu(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                ui_text(self.language, "This activity menu belongs to another player."), ephemeral=True)
        key = interaction.data.get("values", [None])[0]
        if key in {"layout", "statistics", "exchange", "cosmetics", "season", "achievements", "history"}:
            await self._menu_callback(key)(interaction)

    def _menu_callback(self, key):
        async def callback(interaction):
            if not await self.cog._interaction_allowed(interaction):
                return
            if interaction.user.id != self.owner_id:
                return await interaction.response.send_message(
                    ui_text(self.language, "This activity menu belongs to another player."),
                    ephemeral=True,
                )
            if key == "layout":
                if self._layout_toggle_processing:
                    return await interaction.response.send_message(
                        ui_text(self.language, "Your layout preference is already being updated."),
                        ephemeral=True,
                    )
                self._layout_toggle_processing = True
                try:
                    await _defer_component(interaction, update_source=True)
                    game = self.cog._game()
                    async with game._user_lock(interaction.user.id):
                        data = await asyncio.to_thread(game._load_saves)
                        saved = game._get_player(str(interaction.user.id), data)
                        current = is_phone_mode(saved)
                        set_phone_mode(saved, not current)
                        await game._save_data(data)
                    # Re-render the actual hub after the preference is persisted.
                    self.stop()
                    await self.cog.open_hub(interaction, edit=True)
                finally:
                    self._layout_toggle_processing = False
                return
            await _defer_component(
                interaction, update_source=_interaction_message_is_ephemeral(interaction),
            )
            _, player = await self.cog._load_player(interaction.user.id)
            visual = None
            if key == "statistics":
                stats_by_game = player.get("arcade_game_stats")
                if not isinstance(stats_by_game, dict):
                    stats_by_game = {}
                lines = []
                for game_key in LABELS:
                    stats = stats_by_game.get(game_key)
                    if not isinstance(stats, dict):
                        stats = {}
                    plays = max(0, int(stats.get("plays", 0) or 0))
                    wins = max(0, int(stats.get("wins", 0) or 0))
                    points = max(0, int(stats.get("points", 0) or 0))
                    lines.append(
                        f"**{_activity_label(self.language, game_key)}** — "
                        f"{ui_text(self.language, 'Plays')}: {plays} · "
                        f"{ui_text(self.language, 'Wins')}: {wins} · "
                        f"{ui_text(self.language, 'AP Earned')}: {points}"
                    )
                lifetime = max(0, int(player.get("astral_activity_points", 0) or 0))
                spendable = max(0, int(player.get("astral_activity_spendable_ap", 0) or 0))
                embed = discord.Embed(
                    title=ui_text(self.language, "✦ PERSONAL ARCADE STATISTICS"),
                    description=(
                        f"{ui_text(self.language, 'Lifetime AP')}: **{lifetime:,}** · "
                        f"{ui_text(self.language, 'Spendable AP')}: **{spendable:,}**\n\n"
                        + "\n".join(lines)
                    ),
                    color=discord.Color.from_rgb(35, 29, 69),
                )
                phone_mode = is_phone_mode(player)
                visual = await self.cog._activity_file_async(
                    "statistics", "ALL", "PERSONAL RECORD", "Personal Statistics",
                    ui_text(self.language, "Private player record"),
                    "\n".join(lines),
                    f"Lifetime AP: {lifetime:,} · Spendable AP: {spendable:,}",
                    [f"{lifetime:,} LIFETIME AP", f"{spendable:,} SPENDABLE AP"],
                    phone_mode, self.language,
                )
            elif key == "achievements":
                unlocked = {
                    value for value in (player.get("achievements") or [])
                    if isinstance(value, str) and value.startswith("arcade_")
                }
                game_names = {
                    "memory": "Paradox", "expedition": "Fracture",
                    "cipher": "Cipher", "raid": "Raid",
                }
                tier_names = {
                    "first": "First Clear", "veteran": "Veteran",
                    "master": "Master", "legend": "Legend",
                }
                general_names = {
                    "arcade_all_four": "All Four Games",
                    "arcade_50_wins": "50 Total Wins",
                    "arcade_100_wins": "100 Total Wins",
                    "arcade_250_wins": "250 Total Wins",
                    "arcade_1000_ap": "1,000 Lifetime AP",
                    "arcade_10000_ap": "10,000 Lifetime AP",
                    "arcade_25000_ap": "25,000 Lifetime AP",
                }
                labels = []
                for achievement in sorted(unlocked):
                    if achievement in general_names:
                        labels.append(ui_text(self.language, general_names[achievement]))
                        continue
                    parts = achievement.removeprefix("arcade_").rsplit("_", 1)
                    if len(parts) == 2 and parts[0] in game_names and parts[1] in tier_names:
                        labels.append(
                            f"{ui_text(self.language, game_names[parts[0]])} · "
                            f"{ui_text(self.language, tier_names[parts[1]])}"
                        )
                lines = [f"✦ {label}" for label in labels]
                if not lines:
                    lines = [ui_text(self.language, "No Arcade achievements unlocked yet. Complete games and climb the season ladder.")]
                embed = discord.Embed(
                    title=ui_text(self.language, "✦ ASTRAL ARCADE · ACHIEVEMENTS"),
                    description=(
                        f"**{len(unlocked)} / 23 {ui_text(self.language, 'Achievements Unlocked')}**\n\n"
                        + "\n".join(lines)
                    ),
                    color=discord.Color.from_rgb(35, 29, 69),
                )
            elif key == "exchange":
                remaining = weekly_ap_remaining(player, _week())
                embed = discord.Embed(
                    title=ui_text(self.language, "✦ RESOURCE EXCHANGE"),
                    description=(
                        f"{ui_text(self.language, 'Spendable AP')}: **{int(player.get('astral_activity_spendable_ap', 0)):,}**\n"
                        f"{ui_text(self.language, 'Mythic Fragments')}: **{int(player.get('mythic_fragments', 0) or 0):,}**\n"
                        f"{ui_text(self.language, 'Weekly resource budget')}: **{WEEKLY_RESOURCE_AP_CAP - remaining}/{WEEKLY_RESOURCE_AP_CAP} AP used**\n\n"
                        + ui_text(self.language, "Coins — 10 AP → 100 Coins (10,000 Coins/week)") + "\n"
                        + ui_text(self.language, "Target Fragment — 60 AP each (6/week)") + "\n"
                        + ui_text(self.language, "Astral Shard — 80 AP (3/week)") + "\n"
                        + ui_text(self.language, "Rough Geode — 70 AP (6/week)") + "\n"
                         + ui_text(self.language, "Astral Geode — 180 AP (3/week)") + "\n"
                        + ui_text(self.language, "Mythic Fragment — 250 AP (1/week)") + "\n\n"
                        + ui_text(self.language, "Examples: a arcade exchange coins 5 · a arcade exchange fragments 1 Kafka")
                    ),
                    color=discord.Color.from_rgb(35, 29, 69),
                )
            elif key == "cosmetics":
                view = CosmeticShopView(
                    self.cog, self.owner_id, self.language,
                    player=player, phone_mode=is_phone_mode(player),
                )
                await interaction.edit_original_response(
                    embed=view.build_embed(), view=view, attachments=[],
                )
                try:
                    view.message = await interaction.original_response()
                except (discord.NotFound, discord.HTTPException, AttributeError):
                    pass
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
                        f"• **{milestone['points']} Season Score** — {ui_text(self.language, milestone['value'])} · {status}"
                    )
                embed = discord.Embed(
                    title=ui_text(self.language, "✦ ASTRAL ARCADE SEASON"),
                    description=(
                        f"**{season_id}** · {ui_text(self.language, 'Season Score')}: {points} · {ui_text(self.language, 'AP earned')}: {int(season.get('ap_earned', 0) or 0)}\n\n"
                        + "\n".join(lines)
                        + "\n\n" + ui_text(self.language, "Use a arcade season claim to collect reached milestones.")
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
            if visual is not None:
                embed.description = None  # The banner already contains this screen's prompt and details.
                embed.set_image(url="attachment://astral_arcade.png")
            await interaction.edit_original_response(
                embed=embed, attachments=[visual] if visual is not None else [],
            )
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
            await self.cog.open_intro(interaction, key)
        return callback

    async def on_error(self, interaction, error, item):
        message = ui_text(
            self.language,
            "This Arcade screen hit an error. Please return to the hub and try again.",
        )
        try:
            if interaction_is_done(interaction):
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        except discord.HTTPException:
            pass

    async def on_timeout(self):
        await _disable_activity_view_on_timeout(self)

class ActivityIntroView(discord.ui.View):
    """Game briefing screen before difficulty selection."""
    def __init__(self, cog, owner_id, language, key, phone_mode=False):
        super().__init__(timeout=3600)
        self.cog, self.owner_id, self.language, self.key = cog, int(owner_id), language, key
        self.phone_mode = bool(phone_mode)
        self.message = None
        self.transitioning = False
        start = discord.ui.Button(
            label=ui_text(language, "Choose Difficulty"),
            style=discord.ButtonStyle.primary, row=0,
        )
        start.callback = self._start
        back = discord.ui.Button(
            label=ui_text(language, "Back to Hub"),
            style=discord.ButtonStyle.secondary,
            row=1 if self.phone_mode else 0,
        )
        back.callback = self._back
        self.add_item(start)
        self.add_item(back)
        localize_view(self, language)

    async def _start(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(ui_text(self.language, "This activity menu belongs to another player."), ephemeral=True)
        if self.transitioning:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."), ephemeral=True
            )
        self.transitioning = True
        self.stop()
        await self.cog.open_difficulty(interaction, self.key)

    async def _back(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(ui_text(self.language, "This activity menu belongs to another player."), ephemeral=True)
        if self.transitioning:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."), ephemeral=True
            )
        self.transitioning = True
        self.stop()
        await self.cog.open_hub(interaction)

    async def on_error(self, interaction, error, item):
        message = ui_text(
            self.language,
            "This Arcade screen hit an error. Please return to the hub and try again.",
        )
        try:
            if interaction_is_done(interaction):
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        except discord.HTTPException:
            pass

    async def on_timeout(self):
        await _disable_activity_view_on_timeout(self)

class ActivityDifficultyView(discord.ui.View):
    """Private six-tier difficulty selector shown before each run."""

    def __init__(self, cog, owner_id, language, key, reward_eligible=True, phone_mode=False):
        super().__init__(timeout=3600)
        self.cog, self.owner_id, self.language, self.key = cog, int(owner_id), language, key
        self.reward_eligible = bool(reward_eligible)
        self.phone_mode = bool(phone_mode)
        self.message = None
        self.transitioning = False
        options = []
        for difficulty, label, emoji in (
            ("initiate", "Initiate", "🟢"), ("adept", "Adept", "🔵"),
            ("expert", "Expert", "🟣"), ("master", "Master", "🟠"),
            ("nightmare", "Nightmare", "🔴"), ("impossible", "Impossible", "⚫"),
        ):
            amount = _difficulty_reward(key, difficulty) if self.reward_eligible else 0
            options.append(discord.SelectOption(label=f"{_activity_text(language, label)} · {amount} AP"[:100],
                                                value=difficulty, emoji=emoji))
        selector = discord.ui.Select(placeholder=ui_text(language, "Choose Difficulty"),
                                     min_values=1, max_values=1, options=options, row=0)
        selector.callback = self._select_difficulty
        self.add_item(selector)
        back = discord.ui.Button(label=ui_text(language, "Back to Hub"),
                                 style=discord.ButtonStyle.secondary, row=1)
        back.callback = self._back
        self.add_item(back)
        localize_view(self, language)

    async def _select_difficulty(self, interaction):
        selected = interaction.data.get("values", [None])[0]
        if selected in {"initiate", "adept", "expert", "master", "nightmare", "impossible"}:
            await self._choose(selected)(interaction)

    def _choose(self, difficulty):
        async def callback(interaction):
            if not await self.cog._interaction_allowed(interaction):
                return
            if interaction.user.id != self.owner_id:
                return await interaction.response.send_message(
                    ui_text(self.language, "This activity menu belongs to another player."), ephemeral=True
                )
            if self.transitioning:
                return await interaction.response.send_message(
                    ui_text(self.language, "This action is already being processed."), ephemeral=True
                )
            self.transitioning = True
            self.stop()
            await self.cog.open_game(interaction, self.key, difficulty=difficulty)
        return callback

    async def _back(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                ui_text(self.language, "This activity menu belongs to another player."), ephemeral=True
            )
        if self.transitioning:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."), ephemeral=True
            )
        self.transitioning = True
        self.stop()
        await self.cog.open_hub(interaction)

    async def on_error(self, interaction, error, item):
        try:
            await self.cog.record_activity_error(self.owner_id, self.key)
        except Exception:
            pass
        message = ui_text(
            self.language,
            "This Arcade screen hit an error. Please return to the hub and try again.",
        )
        try:
            if interaction_is_done(interaction):
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        except discord.HTTPException:
            pass

    async def on_timeout(self):
        await _disable_activity_view_on_timeout(self)

class ActivityAnswerModal(discord.ui.Modal):
    """Exact-answer entry for Impossible mode; no answer choices are exposed."""

    def __init__(self, parent):
        super().__init__(
            title=_activity_text(parent.language, "Submit your exact answer"),
            timeout=900,
            custom_id=f"astrix:activity:v1:{parent.run_id}",
        )
        self.parent = parent
        self.run_id = parent.run_id
        self.answer_input = discord.ui.TextInput(
            placeholder=_activity_text(parent.language, "Type your answer here"),
            required=True, max_length=2000, style=discord.TextStyle.short,
        )
        self.add_item(discord.ui.Label(
            text=_activity_text(parent.language, "Enter Answer"),
            component=self.answer_input,
        ))

    async def on_submit(self, interaction):
        if self.run_id != self.parent.run_id or self.parent.finished:
            return await interaction.response.send_message(
                ui_text(self.parent.language, "This challenge has already ended."),
                ephemeral=True,
            )
        await defer_interaction(interaction, update_source=True)
        await self.parent._resolve_answer(
            interaction, str(self.answer_input.value),
            modal_submit=True, run_id=self.run_id,
        )

    async def on_error(self, interaction, error):
        try:
            await self.parent.cog.record_activity_error(self.parent.owner_id, self.parent.key)
        except Exception:
            pass
        try:
            await interaction.followup.send(
                ui_text(self.parent.language, "This activity hit an error. Your reward eligibility is unchanged; return to the hub and try again."),
                ephemeral=True,
            )
        except discord.HTTPException:
            pass

class ActivityGameView(discord.ui.View):
    def __init__(self, cog, owner_id, language, key, answer, options, reward, explanation,
                 reward_eligible=True, difficulty="medium", phone_mode=False):
        super().__init__(timeout=3600)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.key, self.answer, self.reward = key, str(answer), int(reward)
        self.reward_eligible = bool(reward_eligible)
        self.difficulty, self.phone_mode = str(difficulty), bool(phone_mode)
        self.explanation, self.finished = explanation, False
        self.message = None
        self.run_id = secrets.token_hex(8)
        self._resolving = False
        self.options = [str(option) for option in options]
        if self.difficulty == "impossible":
            enter = discord.ui.Button(
                label=_activity_text(language, "Enter Answer"),
                style=discord.ButtonStyle.danger, row=0,
            )
            enter.callback = self._enter_answer
            self.add_item(enter)
        else:
            selector = discord.ui.Select(
                placeholder=ui_text(language, "Choose your answer"),
                min_values=1, max_values=1,
                options=[discord.SelectOption(label=ui_text(language, option)[:100], value=option)
                         for option in self.options], row=0)
            selector.callback = self._select_answer
            self.add_item(selector)
        back = discord.ui.Button(label=ui_text(language, "Back to Hub"),
                                 style=discord.ButtonStyle.secondary, row=1)
        back.callback = self._back_to_hub
        self.add_item(back)
        localize_view(self, language)

    async def _select_answer(self, interaction):
        choice = interaction.data.get("values", [None])[0]
        if choice in self.options:
            await self._choose(choice)(interaction)

    async def _back_to_hub(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge belongs to another player."), ephemeral=True
            )
        if self.finished:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge has already ended."), ephemeral=True
            )
        self.finished = True
        self.stop()
        await defer_interaction(interaction, update_source=True)
        if hasattr(self.cog, "record_activity_abandon"):
            await self.cog.record_activity_abandon(self.owner_id, self.key)
        await self.cog.open_hub(interaction)

    async def _enter_answer(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge belongs to another player."), ephemeral=True
            )
        if self.finished:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge has already ended."), ephemeral=True
            )
        # Discord does not notify the bot when a user dismisses a modal.
        # Every click may therefore open a fresh form without a stale modal flag.
        await interaction.response.send_modal(ActivityAnswerModal(self))

    async def _resolve_answer(self, interaction, choice, modal_submit=False, run_id=None):
        # Claim synchronously before the first await so duplicate submissions
        # cannot both reach the scoring path.
        if self._resolving:
            if modal_submit:
                try:
                    await interaction.followup.send(
                        ui_text(self.language, "This action is already being processed."),
                        ephemeral=True,
                    )
                except discord.HTTPException:
                    pass
            return
        self._resolving = True
        if run_id is not None and run_id != self.run_id:
            self._resolving = False
            return
        if self.finished:
            self._resolving = False
            return
        if not await self.cog._interaction_allowed(interaction):
            self._resolving = False
            return
        if interaction.user.id != self.owner_id:
            self._resolving = False
            if not modal_submit:
                return await interaction.response.send_message(
                    ui_text(self.language, "This challenge belongs to another player."), ephemeral=True
                )
            return
        self.finished = True
        self.stop()
        if not modal_submit:
            await _defer_component(interaction, update_source=True)
        for item in self.children:
            item.disabled = True
        correct = _normalize_activity_answer(choice) == _normalize_activity_answer(self.answer)
        if self.reward_eligible:
            score = self.reward if correct else 0
            result = await self.cog.record_result(
                interaction.user.id, self.key, score, correct,
                guild_id=getattr(interaction, "guild_id", None),
            )
        else:
            if hasattr(self.cog, "record_practice_result"):
                await self.cog.record_practice_result(interaction.user.id, self.key, correct)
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
        result_view = ActivityResultView(
            self.cog, self.owner_id, self.language, self.key,
            self.difficulty, self.phone_mode,
        )
        visual = None
        if hasattr(self.cog, "_activity_file"):
            visual = await self.cog._activity_file_async(
                f"results_{self.key}", self.difficulty.upper(),
                "PRACTICE COMPLETE" if not self.reward_eligible else "RESULT",
                ui_text(self.language, "Challenge Cleared" if correct else "Challenge Complete"),
                ui_text(self.language, "Private challenge · Only you can see this"),
                self.explanation, result,
                [self.difficulty.upper(), "NO AP" if not self.reward_eligible else "SCORE RECORDED"],
                self.phone_mode, self.language,
            )
        if visual is not None:
            embed.description = None  # The banner already contains this screen's prompt and details.
            embed.set_image(url="attachment://astral_arcade.png")
        if modal_submit and self.message is not None:
            result_view.message = await self.message.edit(
                embed=embed, view=result_view,
                attachments=[visual] if visual is not None else [],
            )
        else:
            await interaction.edit_original_response(
                embed=embed, view=result_view, attachments=[visual] if visual is not None else [],
            )
            try:
                result_view.message = await interaction.original_response()
            except (discord.NotFound, discord.HTTPException, AttributeError):
                pass

    def _choose(self, choice):
        async def callback(interaction):
            await self._resolve_answer(interaction, choice)
        return callback

    async def on_error(self, interaction, error, item):
        try:
            await self.cog.record_activity_error(self.owner_id, self.key)
        except Exception:
            pass
        message = ui_text(
            self.language,
            "This activity hit an error. Your reward eligibility is unchanged; return to the hub and try again.",
        )
        try:
            if interaction_is_done(interaction):
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        except discord.HTTPException:
            pass

    async def on_timeout(self):
        was_active = not self.finished
        self.finished = True
        self.stop()
        if was_active and hasattr(self.cog, "record_activity_timeout"):
            try:
                await self.cog.record_activity_timeout(self.owner_id, self.key)
            except Exception:
                pass
        await _disable_activity_view_on_timeout(self)

class ActivityResultView(discord.ui.View):
    """Post-run actions: repeat only as Practice or return to the private Hub."""

    def __init__(self, cog, owner_id, language, key, difficulty, phone_mode=False):
        super().__init__(timeout=3600)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.key, self.difficulty = key, difficulty
        self.phone_mode = bool(phone_mode)
        self.message = None
        self.transitioning = False
        again = discord.ui.Button(
            label=ui_text(language, "Practice Again"),
            style=discord.ButtonStyle.primary, row=0,
        )
        again.callback = self._practice
        self.add_item(again)
        hub = discord.ui.Button(
            label=ui_text(language, "Back to Hub"),
            style=discord.ButtonStyle.secondary,
            row=1 if self.phone_mode else 0,
        )
        hub.callback = self._hub
        self.add_item(hub)
        localize_view(self, language)

    async def _practice(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge belongs to another player."), ephemeral=True
            )
        if self.transitioning:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."), ephemeral=True
            )
        self.transitioning = True
        self.stop()
        await defer_interaction(interaction, update_source=True)
        if hasattr(self.cog, "record_activity_replay"):
            await self.cog.record_activity_replay(self.owner_id, self.key, self.difficulty, self.phone_mode)
        await self.cog.open_game(interaction, self.key, self.difficulty, force_practice=True)

    async def _hub(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge belongs to another player."), ephemeral=True
            )
        if self.transitioning:
            return await interaction.response.send_message(
                ui_text(self.language, "This action is already being processed."), ephemeral=True
            )
        self.transitioning = True
        self.stop()
        await self.cog.open_hub(interaction)

    async def on_error(self, interaction, error, item):
        try:
            await self.cog.record_activity_error(self.owner_id, self.key)
        except Exception:
            pass
        message = ui_text(
            self.language,
            "This activity hit an error. Your reward eligibility is unchanged; return to the hub and try again.",
        )
        try:
            if interaction_is_done(interaction):
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        except discord.HTTPException:
            pass

    async def on_timeout(self):
        await _disable_activity_view_on_timeout(self)

class RaidAnswerModal(discord.ui.Modal):
    """Exact tactical target entry for Impossible Raid encounters."""

    def __init__(self, parent):
        self.parent = parent
        self.run_id = parent.run_id
        self.turn_index = parent.turn_index
        super().__init__(
            title=_activity_text(parent.language, "Submit your exact answer"),
            timeout=900,
            custom_id=f"astrix:raid:v1:{self.run_id}:{self.turn_index}",
        )
        self.answer_input = discord.ui.TextInput(
            placeholder=_activity_text(parent.language, "Type your answer here"),
            required=True, max_length=100, style=discord.TextStyle.short,
        )
        self.add_item(discord.ui.Label(
            text=_activity_text(parent.language, "Enter Answer"),
            component=self.answer_input,
        ))

    async def on_submit(self, interaction):
        if (
            self.run_id != self.parent.run_id
            or self.turn_index != self.parent.turn_index
            or self.parent.finished
        ):
            return await interaction.response.send_message(
                ui_text(self.parent.language, "This challenge has already ended."),
                ephemeral=True,
            )
        await defer_interaction(interaction, update_source=True)
        await self.parent._resolve_target(
            interaction, str(self.answer_input.value), modal_submit=True,
            expected_turn=self.turn_index, run_id=self.run_id,
        )

    async def on_error(self, interaction, error):
        try:
            await self.parent.cog.record_activity_error(self.parent.owner_id, 'raid')
        except Exception:
            pass
        try:
            await interaction.followup.send(
                ui_text(self.parent.language, "This activity hit an error. Your reward eligibility is unchanged; return to the hub and try again."),
                ephemeral=True,
            )
        except discord.HTTPException:
            pass

class RaidBattleView(discord.ui.View):
    """Three-turn solo Raid. A single final result is persisted after turn three."""

    def __init__(self, cog, owner_id, language, encounters, reward=20, reward_eligible=True,
                 difficulty="medium", phone_mode=False):
        super().__init__(timeout=3600)
        self.cog = cog
        self.owner_id = int(owner_id)
        self.language = language
        self.encounters = list(encounters)
        self.reward = int(reward)
        self.reward_eligible = bool(reward_eligible)
        self.difficulty = str(difficulty)
        self.phone_mode = bool(phone_mode)
        self.turn_index = 0
        self.correct_count = 0
        self.round_results = []
        self.finished = False
        self._resolving = False
        self.message = None
        self.run_id = secrets.token_hex(8)
        self._build_buttons()

    def _build_buttons(self):
        self.clear_items()
        _, _, options, _ = self.encounters[self.turn_index]
        self.options = [str(option) for option in options]
        if self.difficulty == "impossible":
            enter = discord.ui.Button(
                label=_activity_text(self.language, "Enter Answer"),
                style=discord.ButtonStyle.danger, row=0,
            )
            enter.callback = self._enter_target
            self.add_item(enter)
        else:
            selector = discord.ui.Select(
                placeholder=ui_text(self.language, "Choose your target"),
                min_values=1, max_values=1,
                options=[discord.SelectOption(label=ui_text(self.language, option)[:100], value=option)
                         for option in self.options], row=0)
            selector.callback = self._select_target
            self.add_item(selector)
        back = discord.ui.Button(label=ui_text(self.language, "Back to Hub"),
                                 style=discord.ButtonStyle.secondary, row=1)
        back.callback = self._back_to_hub
        self.add_item(back)
        localize_view(self, self.language)

    async def _select_target(self, interaction):
        choice = interaction.data.get("values", [None])[0]
        if choice in self.options:
            await self._choose(choice)(interaction)

    async def _back_to_hub(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge belongs to another player."), ephemeral=True
            )
        if self.finished or self._resolving:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge is already being processed."), ephemeral=True
            )
        self.finished = True
        self.stop()
        await defer_interaction(interaction, update_source=True)
        if hasattr(self.cog, "record_activity_abandon"):
            await self.cog.record_activity_abandon(self.owner_id, "raid")
        await self.cog.open_hub(interaction)

    def _screen(self):
        prompt, _, _, _ = self.encounters[self.turn_index]
        turn = self.turn_index + 1
        embed = discord.Embed(
            title=_activity_title(self.language, "raid"),
            description=(
                _activity_banner(self.language, "raid", not self.reward_eligible)
                + "\n\n"
                + _tr(self.language, "Turn {turn}/3", turn=turn)
                + "\n"
                + prompt
            ),
            color=_ACTIVITY_COLORS["raid"],
        )
        embed.set_footer(text=_activity_footer(self.language, not self.reward_eligible))
        visual = None
        if hasattr(self.cog, "_activity_file"):
            visual = self.cog._activity_file(
                "raid", self.difficulty.upper(),
                "PRACTICE" if not self.reward_eligible else f"TURN {turn}/3",
                _activity_label(self.language, "raid"),
                ui_text(self.language, "Private solo encounter · Only you can see this"),
                prompt, ui_text(self.language, "Private challenge · Only you can see this"),
                [self.difficulty.upper(), f"TURN {turn}/3",
                 "NO AP" if not self.reward_eligible else f"UP TO {self.reward} AP"],
                self.phone_mode, self.language,
            )
        if visual is not None:
            embed.description = None  # The banner already contains this screen's prompt and details.
            embed.set_image(url="attachment://astral_arcade.png")
        return embed, visual

    async def start(self, interaction):
        # open_game acknowledges the component before loading player data or
        # rendering artwork. Edit that deferred ephemeral response instead of
        # attempting a second initial response after Discord's 3-second limit.
        embed, visual = await asyncio.to_thread(self._screen)
        await interaction.edit_original_response(
            embed=embed, view=self, attachments=[visual] if visual is not None else [],
        )
        try:
            self.message = await interaction.original_response()
        except (discord.NotFound, discord.HTTPException, AttributeError):
            pass

    async def _enter_target(self, interaction):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge belongs to another player."), ephemeral=True
            )
        if self.finished:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge has already ended."), ephemeral=True
            )
        # Dismissed Discord modals have no callback; always allow reopening.
        await interaction.response.send_modal(RaidAnswerModal(self))

    async def _resolve_target(
        self, interaction, choice, modal_submit=False, expected_turn=None, run_id=None,
    ):
        if (
            (run_id is not None and run_id != self.run_id)
            or (expected_turn is not None and expected_turn != self.turn_index)
            or self.finished
        ):
            if modal_submit:
                try:
                    await interaction.followup.send(
                        ui_text(self.language, "This challenge has already ended."),
                        ephemeral=True,
                    )
                except discord.HTTPException:
                    pass
            return
        # Claim the turn synchronously before the first await. Discord may
        # deliver duplicate submissions before the updated screen is visible.
        if self._resolving:
            if not modal_submit and not interaction_is_done(interaction):
                await interaction.response.send_message(
                    ui_text(self.language, "This action is already being processed."),
                    ephemeral=True,
                )
            return
        self._resolving = True
        try:
            await self._resolve_target_once(interaction, choice, modal_submit=modal_submit)
        finally:
            # Unlock after the next turn is published; keep the final run locked.
            self._resolving = self.finished

    async def _resolve_target_once(self, interaction, choice, modal_submit=False):
        if not await self.cog._interaction_allowed(interaction):
            return
        if interaction.user.id != self.owner_id or self.finished:
            return
        if not modal_submit:
            await defer_interaction(interaction, update_source=True)
        prompt, answer, _, explanation = self.encounters[self.turn_index]
        correct = _normalize_activity_answer(choice) == _normalize_activity_answer(answer)
        self.correct_count += int(correct)
        self.round_results.append((correct, explanation))
        self.turn_index += 1
        if self.turn_index < len(self.encounters):
            self._build_buttons()
            embed, visual = await asyncio.to_thread(self._screen)
            kwargs = {"embed": embed, "view": self}
            if visual is not None:
                kwargs["attachments"] = [visual]
            if modal_submit and self.message is not None:
                self.message = await self.message.edit(**kwargs)
            else:
                await interaction.edit_original_response(**kwargs)
            return

        self.finished = True
        self.stop()
        for item in self.children:
            item.disabled = True
        if self.reward_eligible:
            if self.difficulty in {"hard", "impossible"}:
                score = self.reward if self.correct_count == 3 else 0
            else:
                score = max(5, round(self.reward * max(0.25, self.correct_count / 3)))
            result = await self.cog.record_result(
                interaction.user.id, "raid", score, self.correct_count == 3
            )
        else:
            score = 0
            if hasattr(self.cog, "record_practice_result"):
                await self.cog.record_practice_result(
                    interaction.user.id, "raid", self.correct_count == 3,
                )
            result = ui_text(
                self.language,
                "Practice run complete — no Astral Points, Coins or resources were awarded. Your daily reward eligibility is unchanged.",
            )
        detail = "\n".join(
            f"{_tr(self.language, 'Turn {turn}/3', turn=index + 1)} — "
            f"{ui_text(self.language, 'Correct!' if won else 'Not quite!')} "
            f"{ui_text(self.language, explanation)}"
            for index, (won, explanation) in enumerate(self.round_results)
        )
        summary = _tr(
            self.language,
            "Raid complete: {correct}/3 tactical decisions correct. {result}",
            correct=self.correct_count, result=result,
        )
        embed = discord.Embed(
            title=ui_text(self.language, "✦ RAID COMPLETE"),
            description=detail + "\n\n" + summary,
            color=discord.Color.from_rgb(52, 211, 153) if self.correct_count == 3
            else discord.Color.from_rgb(91, 96, 130),
        )
        embed.set_footer(text=_activity_footer(self.language, not self.reward_eligible))
        result_view = ActivityResultView(
            self.cog, self.owner_id, self.language, "raid",
            self.difficulty, self.phone_mode,
        )
        visual = None
        if hasattr(self.cog, "_activity_file"):
            visual = await asyncio.to_thread(
                self.cog._activity_file,
                f"results_{self.key}", self.difficulty.upper(),
                "PRACTICE COMPLETE" if not self.reward_eligible else "RAID COMPLETE",
                ui_text(self.language, "✦ RAID COMPLETE"),
                ui_text(self.language, "Private solo encounter · Only you can see this"),
                detail, summary,
                [f"{self.correct_count}/3 CORRECT",
                 "NO AP" if not self.reward_eligible else f"{score} AP"],
                self.phone_mode, self.language,
            )
        if visual is not None:
            embed.description = None  # The banner already contains this screen's prompt and details.
            embed.set_image(url="attachment://astral_arcade.png")
        kwargs = {"embed": embed, "view": result_view,
                  "attachments": [visual] if visual is not None else []}
        if modal_submit and self.message is not None:
            result_view.message = await self.message.edit(**kwargs)
        else:
            await interaction.edit_original_response(**kwargs)
            try:
                result_view.message = await interaction.original_response()
            except (discord.NotFound, discord.HTTPException, AttributeError):
                pass

    def _choose(self, choice):
        async def callback(interaction):
            await self._resolve_target(interaction, choice)
        return callback

    async def on_error(self, interaction, error, item):
        try:
            await self.cog.record_activity_error(self.owner_id, 'raid')
        except Exception:
            pass
        message = ui_text(
            self.language,
            "This activity hit an error. Your reward eligibility is unchanged; return to the hub and try again.",
        )
        try:
            if interaction_is_done(interaction):
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        except discord.HTTPException:
            pass

    async def on_timeout(self):
        was_active = not self.finished
        self.finished = True
        self.stop()
        if was_active and hasattr(self.cog, "record_activity_timeout"):
            try:
                await self.cog.record_activity_timeout(self.owner_id, "raid")
            except Exception:
                pass
        await _disable_activity_view_on_timeout(self)


# Shared validation boundary for all four Activities. The generators remain
# intentionally lightweight; every generated payload must pass this contract
# before it can reach a Discord view or scoring callback.
_ACTIVITY_DIFFICULTIES = frozenset({"easy", "medium", "hard", "impossible", "initiate", "adept", "expert", "master", "nightmare"})


def _repeat_cycle_to_phase(cycle, phase):
    cycle = list(cycle)
    phase = max(0, int(phase))
    if not cycle or phase == 0:
        return []
    repeats = (phase + len(cycle) - 1) // len(cycle)
    return (cycle * repeats)[:phase]


def _activity_fingerprint(game, difficulty, prompt, answer, options):
    payload = {
        "game": str(game),
        "difficulty": str(difficulty).lower(),
        "prompt": str(prompt),
        "answer": _normalize_activity_answer(answer),
        "options": sorted(_normalize_activity_answer(item) for item in options),
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _validate_activity_payload(game, payload, difficulty):
    expected_size = 5 if game == "memory" else 4
    if not isinstance(payload, (tuple, list)) or len(payload) != expected_size:
        raise ValueError(f"{game}: invalid generator tuple")
    if game == "memory":
        reveal, question, answer, options, explanation = payload
        prompt = f"{reveal}\n{question}"
    else:
        prompt, answer, options, explanation = payload
    if not all(str(value or "").strip() for value in (prompt, answer, explanation)):
        raise ValueError(f"{game}: prompt, answer and explanation are required")
    if not isinstance(options, (tuple, list)):
        raise ValueError(f"{game}: options must be a sequence")
    answer_text = str(answer).strip()
    answer_key = _normalize_activity_answer(answer_text)
    clean_options = []
    seen = set()
    for option in options:
        value = str(option).strip()
        key = _normalize_activity_answer(value)
        if value and key not in seen:
            seen.add(key)
            clean_options.append(value)
    if answer_key not in seen:
        clean_options.insert(0, answer_text)
        seen.add(answer_key)
    if len(clean_options) < 2:
        raise ValueError(f"{game}: at least two distinct choices are required")
    if sum(_normalize_activity_answer(item) == answer_key for item in clean_options) != 1:
        raise ValueError(f"{game}: answer must occur exactly once")
    # A fixed upper bound protects Discord Select limits and malformed data.
    if len(clean_options) > 25:
        clean_options = clean_options[:25]
        if not any(_normalize_activity_answer(item) == answer_key for item in clean_options):
            clean_options[-1] = answer_text
    if game == "memory":
        return str(reveal), str(question), answer_text, clean_options, str(explanation)
    return str(prompt), answer_text, clean_options, str(explanation)


def _generate_valid_activity(game, generator, language, difficulty):
    tier = str(difficulty or "medium").lower()
    if tier not in _ACTIVITY_DIFFICULTIES:
        tier = "medium"
    last_error = None
    for _ in range(8):
        payload = generator(language, tier)
        try:
            return _validate_activity_payload(game, payload, tier)
        except (TypeError, ValueError) as exc:
            last_error = exc
    raise RuntimeError(f"{game} generator failed validation after 8 attempts") from last_error


def _make_memory_challenge(language, difficulty="medium"):
    return _generate_valid_activity(
        "memory", _generate_memory_challenge_raw, language, difficulty,
    )


def _make_cipher_challenge(language, difficulty=None):
    return _generate_valid_activity(
        "cipher", _generate_cipher_challenge_raw, language, difficulty,
    )


def _make_expedition_challenge(language, difficulty="medium"):
    return _generate_valid_activity(
        "expedition", _generate_expedition_challenge_raw, language, difficulty,
    )


def _make_raid_challenge(language, difficulty="medium"):
    return _generate_valid_activity(
        "raid", _generate_raid_challenge_raw, language, difficulty,
    )


class MemoryReadyView(discord.ui.View):
    def __init__(self, cog, owner_id, language, question, answer, options, explanation,
                 reward_eligible=True, difficulty="medium", reward=30, phone_mode=False):
        super().__init__(timeout=3600)
        self.cog, self.owner_id, self.language = cog, int(owner_id), language
        self.reward_eligible = bool(reward_eligible)
        self.difficulty, self.phone_mode = str(difficulty), bool(phone_mode)
        self.reward = int(reward)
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
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge belongs to another player."), ephemeral=True
            )
        if self.finished:
            return await interaction.response.send_message(
                ui_text(self.language, "This challenge has already ended."), ephemeral=True
            )
        self.finished = True
        self.stop()
        await defer_interaction(interaction, update_source=True)
        if hasattr(self.cog, "record_activity_abandon"):
            await self.cog.record_activity_abandon(self.owner_id, "memory")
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
        self.stop()
        await defer_interaction(interaction, update_source=True)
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
        visual = None
        if hasattr(self.cog, "_activity_file"):
            visual = await self.cog._activity_file_async(
                "memory", self.difficulty.upper(), "ANSWER PHASE",
                _activity_label(self.language, "memory"),
                ui_text(self.language, "Private challenge · Only you can see this"),
                self.question, ui_text(self.language, "Private challenge · Only you can see this"),
                [self.difficulty.upper(), "NO AP" if not self.reward_eligible else f"UP TO {REWARDS['memory']} AP"],
                self.phone_mode, self.language,
            )
        if visual is not None:
            embed.description = None  # The banner already contains this screen's prompt and details.
            embed.set_image(url="attachment://astral_arcade.png")
        await interaction.edit_original_response(
            embed=embed, view=view, attachments=[visual] if visual is not None else [],
        )
        try:
            view.message = await interaction.original_response()
        except (discord.NotFound, discord.HTTPException):
            pass

    async def on_error(self, interaction, error, item):
        try:
            await self.cog.record_activity_error(self.owner_id, 'memory')
        except Exception:
            pass
        message = ui_text(
            self.language,
            "This activity hit an error. Your reward eligibility is unchanged; return to the hub and try again.",
        )
        try:
            if interaction_is_done(interaction):
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        except discord.HTTPException:
            pass

    async def on_timeout(self):
        was_active = not self.finished
        self.finished = True
        self.stop()
        if was_active and hasattr(self.cog, "record_activity_timeout"):
            try:
                await self.cog.record_activity_timeout(self.owner_id, "memory")
            except Exception:
                pass
        await _disable_activity_view_on_timeout(self)

class AstralActivities(commands.Cog):
    """Four daily skill games with Dig-safe leaderboard rewards."""

    def __init__(self, bot):
        self.bot = bot
        self._progression_reconcile_started = False
        # A checkpoint's process lease says which process last saved it; this
        # registry tells us whether that process still has a live Discord View
        # that can be safely handed back to the player's hub.
        self._active_arcade_views = {}
        self._arcade_resume_transfers = set()

    def register_arcade_view(self, view):
        self._active_arcade_views[int(view.owner_id)] = view

    def release_arcade_view(self, view):
        owner_id = int(getattr(view, "owner_id", 0))
        if self._active_arcade_views.get(owner_id) is view:
            self._active_arcade_views.pop(owner_id, None)

    def _active_arcade_view(self, owner_id, run_id=None):
        view = self._active_arcade_views.get(int(owner_id))
        if view is None:
            return None
        finished = getattr(view, "is_finished", None)
        if (
            bool(getattr(view, "finished", False))
            or (callable(finished) and finished())
        ):
            self.release_arcade_view(view)
            return None
        if run_id is not None and str(getattr(view, "run_id", "")) != str(run_id):
            self.release_arcade_view(view)
            return None
        return view

    def _arcade_resume_available(self, owner_id, checkpoint):
        if not _arcade_checkpoint_is_live(checkpoint):
            return False
        return bool(
            _arcade_checkpoint_can_resume(checkpoint, ARCADE_RESUME_PROCESS_ID)
            or self._active_arcade_view(owner_id, checkpoint.get("run_id")) is not None
        )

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
    # These two families are true rank ladders: exactly one rank per family.
    _TIERED_AUXILIARY_ROLE_NAMES = (
        "Restorer", "Archivist", "Historian", "Golden Seeker",
        "Grand Curator", "Astral Collector", "Mythic Chosen", "Astral Sovereign",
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
        # Keep every managed role family visually distinguishable. Main-tier
        # colors are canonical in player_progression.MAIN_ROLE_LADDER.
        family_colors = {
            "Restorer": 0x16A085, "Archivist": 0x2980B9,
            "Historian": 0x27AE60, "Golden Seeker": 0x3498DB,
            "Grand Curator": 0x1ABC9C, "Astral Collector": 0x2ECC71,
            "Mythic Chosen": 0xE84393, "Astral Sovereign": 0xC0392B,
            "Trailblazer": 0x9B59B6, "Geode Breaker": 0xD35400,
            "Expedition Specialist": 0x00A8CC, "Arcade Challenger": 0x34495E,
            "Cipher Master": 0x6C5CE7, "Memory Keeper": 0x20BF6B,
            "Raid Conqueror": 0x0984E3,
            "Arcade Champion": 0xD4AC0D, "Seasonal Champion": 0xF39C12,
            "Museum Curator": 0xB9770E, "Founder": 0x7F8C8D,
            "Supporter": 0xA04000,
        }
        auxiliary = [
            (0, f"ASTRIX • {name}", family_colors[name])
            for name in (
                *self._COLLECTION_ROLE_NAMES, *self._ACHIEVEMENT_ROLE_NAMES,
                *self._ACTIVITY_ROLE_NAMES, *self._SPECIAL_ROLE_NAMES,
            )
        ]
        return list(self._PROGRESSION_ROLE_TIERS) + auxiliary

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

    async def _sync_progression_role(self, member, player=None, roles_ready=False):
        """Sync one member; callers doing a bulk audit can prepare roles once."""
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
        if not roles_ready:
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
        current_main = [
            role for role in member.roles
            if role.name in managed_main or role.name in legacy_main
        ]
        # Explorer is a member-selected membership role, not a managed rank.
        # Preserve it when already held, but never remove it during rank cleanup.
        remove_main = [
            role for role in current_main
            if role.id != main_role.id
            and not is_opt_in_membership_role(role.id, role.name)
        ]
        earned_auxiliary = (
            result["collection"] | result["achievement"] |
            result["activity"] | result["special"]
        )
        earned_names = {f"ASTRIX • {name}" for name in earned_auxiliary}
        tiered_names = {f"ASTRIX • {name}" for name in self._TIERED_AUXILIARY_ROLE_NAMES}
        # Remove every obsolete rank in each tiered family, including ranks
        # earned under old cumulative logic. Independent game badges/honors
        # remain stackable and are not touched by this cleanup.
        remove_auxiliary = [
            role for role in member.roles
            if role.name in tiered_names and role.name not in earned_names
        ]
        add_roles = [roles_by_name[name] for name in earned_names
                     if name in roles_by_name and roles_by_name[name] not in member.roles]
        # Explorer is an opt-in membership role, not a progression baseline.
        # Keep it if the member already has it, but never restore it from gameplay
        # or a progression sync after the member opts out.
        has_explorer = any(
            role.id == LEGACY_EXPLORER_ROLE_ID for role in member.roles
        )
        newcomer_role = next(
            (role for role in member.guild.roles
             if is_opt_in_membership_role(role.id, role.name)
             and role.id != LEGACY_EXPLORER_ROLE_ID),
            None,
        )
        add_membership = (
            [newcomer_role]
            if has_explorer and newcomer_role is not None and newcomer_role not in member.roles
            else []
        )
        add_main = (
            [main_role]
            if (
                main_role not in member.roles
                and (
                    not is_opt_in_membership_role(main_role.id, main_role.name)
                    or (main_role.id != LEGACY_EXPLORER_ROLE_ID and has_explorer)
                )
            )
            else []
        )
        add_main.extend(role for role in add_membership if role not in add_main)
        changed = (
            bool(add_main) or bool(remove_main) or
            bool(remove_auxiliary) or bool(add_roles)
        )
        try:
            if add_main:
                await member.add_roles(
                    *add_main,
                    reason="Grant current ASTRIX progression tier",
                )
            if remove_main:
                await member.remove_roles(*remove_main, reason="Replace previous main progression tier")
            if remove_auxiliary:
                await member.remove_roles(
                    *remove_auxiliary,
                    reason="Replace obsolete lower ASTRIX collection/achievement rank",
                )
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
    async def on_ready(self):
        """One-time backfill limited to existing Explorer role holders."""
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
            member_map = {str(member.id): member for member in guild.members}
            member_role_ids = {
                uid: [role.id for role in member.roles]
                for uid, member in member_map.items()
            }
            explorer_role_ids = {
                role.id for role in guild.roles if role.name in EXPLORER_ROLE_NAMES
            }
            target_ids = progression_sync_target_ids(member_role_ids, explorer_role_ids)
            for uid in target_ids:
                member = member_map.get(uid)
                if member is None:
                    continue
                player = data.get(uid)
                if not isinstance(player, dict):
                    player = {}
                guild_checked += 1
                status = await self._sync_progression_role(member, player=player, roles_ready=True)
                # Protected legacy Explorer role: keep it permanently.
                # Its ID is used only to include its holders in the audit.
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
                f"members_checked={guild_checked}, synced={guild_synced}, "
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

    @commands.hybrid_command(name="progression_sync", aliases=["progression-sync"], description="Audit and reconcile progression roles in this server", hidden=True)
    async def progression_sync_cmd(self, ctx):
        """Owner-only Explorer-cohort audit; prepare roles once, then reconcile holders."""
        # Acknowledge slash interactions before the player-preference lookup can
        # touch the save backend; Discord's initial response window is short.
        if getattr(ctx, "interaction", None) is not None:
            if not interaction_is_done(ctx.interaction):
                await defer_interaction(ctx.interaction, ephemeral=True, thinking=True)

        try:
            language = await self._language(ctx.author.id)
        except Exception:
            language = "en"

        if not await _is_progression_owner(ctx):
            guild = getattr(ctx, "guild", None)
            author = getattr(ctx, "author", None)
            permissions = getattr(author, "guild_permissions", None)
            print(
                "[ASTRIX] progression_sync access denied: "
                f"user_id={getattr(author, 'id', None)}, "
                f"guild_id={getattr(guild, 'id', None)}, "
                f"guild_owner_id={getattr(guild, 'owner_id', None)}, "
                f"administrator={getattr(permissions, 'administrator', False)}.",
                flush=True,
            )
            return await ctx.send(ui_text(
                language,
                "Access denied: this command requires the server owner, a server administrator, or the ASTRIX bot/application owner."
            ))

        if ctx.guild is None:
            return await ctx.send(ui_text(language, "Run this command inside the ASTRIX server."))
        game = self._game()
        if game is None:
            return await ctx.send(ui_text(language, "The Museum systems are still loading."))
        bot_member = ctx.guild.me
        if bot_member is None or not bot_member.guild_permissions.manage_roles:
            return await ctx.send(ui_text(language, "I need Manage Roles permission before synchronizing roles."))

        progress_message = await ctx.send(ui_text(language, "Preparing ASTRIX progression roles…"))
        print(
            "[ASTRIX] progression_sync invoked: "
            f"user_id={getattr(ctx.author, 'id', None)}, "
            f"guild_id={getattr(ctx.guild, 'id', None)}.",
            flush=True,
        )
        setup_status = await self._ensure_progression_roles(ctx.guild)
        print(f"[ASTRIX] progression_sync role preparation result: {setup_status}.", flush=True)
        if setup_status != "ready":
            explanations = {
                "missing_manage_roles": ui_text(language, "The bot needs Manage Roles."),
                "missing_role_permission": ui_text(language, "I cannot create/edit roles. Check Manage Roles."),
                "role_hierarchy_blocked": ui_text(language, "Move the ASTRIX bot role above every ASTRIX managed role."),
                "role_creation_failed": ui_text(language, "Discord rejected role creation. Check hierarchy and role limits."),
                "role_color_update_failed": ui_text(language, "Discord rejected a role color update."),
                "role_order_warning": ui_text(language, "Roles exist but main-tier ordering failed; check hierarchy."),
            }
            return await progress_message.edit(
                content=ui_text(language, "Could not prepare roles: {reason}").format(
                    reason=explanations.get(setup_status, setup_status)
                )
            )

        try:
            data = await asyncio.wait_for(asyncio.to_thread(game._load_saves), timeout=30)
            if not isinstance(data, dict):
                return await progress_message.edit(
                    content=ui_text(language, "Player save data is unavailable or invalid.")
                )
            # Only request a full member chunk when the cache is incomplete.
            if not getattr(ctx.guild, "chunked", True):
                await asyncio.wait_for(ctx.guild.chunk(cache=True), timeout=30)
        except asyncio.TimeoutError:
            return await progress_message.edit(
                content=ui_text(
                    language,
                    "Progression sync timed out while loading saves or members. Check the save backend and Server Members Intent, then retry."
                )
            )
        except Exception as exc:
            print(
                f"[ASTRIX] progression_sync save/member load failed: {type(exc).__name__}: {exc}",
                flush=True,
            )
            return await progress_message.edit(
                content=ui_text(
                    language,
                    "Could not load player saves or server members ({error_type}). Check production logs."
                ).format(error_type=type(exc).__name__)
            )

        members = {str(member.id): member for member in ctx.guild.members}
        member_role_ids = {
            uid: [role.id for role in member.roles]
            for uid, member in members.items()
        }
        # The manual migration is deliberately restricted to members holding
        # the current/legacy Explorer role; other ranks and saved users are untouched.
        explorer_role_ids = {
            role.id for role in ctx.guild.roles if role.name in EXPLORER_ROLE_NAMES
        }
        target_ids = progression_sync_target_ids(member_role_ids, explorer_role_ids)
        targets = [
            (uid, members[uid], data.get(uid) if isinstance(data.get(uid), dict) else {})
            for uid in target_ids if uid in members
        ]
        checked = synced = already = failed = 0
        failures = {}
        print(
            f"[ASTRIX] progression_sync legacy-role migration starting: "
            f"explorer_holders_to_check={len(targets)}, cached_members={len(members)}.",
            flush=True,
        )
        await progress_message.edit(
            content=ui_text(
                language,
                "Synchronizing progression roles… **{checked}/{total}** players checked."
            ).format(checked=0, total=len(targets))
        )

        for uid, member, player in targets:
            checked += 1
            # Critical: role provisioning/color/order happens ONCE above.
            # Repeating it for every member made the old command unnecessarily
            # slow and could trigger repeated Discord role-edit operations.
            status = await self._sync_progression_role(
                member, player=player, roles_ready=True,
            )
            # Protected legacy Explorer role: keep it permanently.
            # Its ID is used only to include its holders in the audit.
            if status == "synced":
                synced += 1
            elif status == "already_synced":
                already += 1
            else:
                failed += 1
                failures[status] = failures.get(status, 0) + 1
            if checked % 20 == 0:
                await progress_message.edit(
                    content=ui_text(
                        language,
                        "Synchronizing progression roles… **{checked}/{total}** players checked."
                    ).format(checked=checked, total=len(targets))
                )
            await asyncio.sleep(0.08)

        failure_text = ", ".join(f"{key}: {value}" for key, value in sorted(failures.items())) or "none"
        summary = ui_text(
            language,
            "**ASTRIX Player Progression repair complete.**\n"
            "Explorer role holders checked: **{checked}**\n"
            "Roles reconciled: **{synced}** • Already correct: **{already}**\n"
            "Failures: **{failed}** ({failure_text})"
        ).format(
            checked=checked, synced=synced, already=already,
            failed=failed, failure_text=failure_text,
        )
        await progress_message.edit(content=summary)
        print(
            f"[ASTRIX] progression_sync complete: checked={checked}, synced={synced}, "
            f"already={already}, failed={failed}, failures={failure_text}.",
            flush=True,
        )

    @progression_sync_cmd.error
    async def progression_sync_error(self, ctx, error):
        try:
            language = await self._language(ctx.author.id)
        except Exception:
            language = "en"
        if isinstance(error, commands.CheckFailure):
            return await ctx.send(ui_text(
                language,
                "This recovery command is restricted to the ASTRIX bot/application owner, or this server owner/administrator."
            ))
        original = getattr(error, "original", error)
        print(f"[ASTRIX] progression_sync failed: {type(original).__name__}: {original}", flush=True)
        await ctx.send(ui_text(
            language,
            "Progression sync failed: {error_type}. Check production logs."
        ).format(error_type=type(original).__name__))

    @commands.command(name="progression_role", hidden=True)
    @commands.check(_is_progression_owner)
    async def progression_role_cmd(self, ctx, member: discord.Member, action: str, *, role_name: str):
        """Owner-only manual management for permanent special honor roles."""
        try:
            language = await self._language(ctx.author.id)
        except Exception:
            language = "en"
        if ctx.guild is None:
            return await ctx.send(ui_text(language, "Run this command inside the ASTRIX server."))
        action = action.strip().lower()
        role_name = role_name.strip()
        allowed = set(self._SPECIAL_ROLE_NAMES)
        if action not in {"add", "remove"} or role_name not in allowed:
            return await ctx.send(ui_text(
                language,
                "Usage: `a progression_role @member <add|remove> <special role>`. Allowed: {allowed}"
            ).format(allowed=", ".join(sorted(allowed))))
        role = discord.utils.get(ctx.guild.roles, name=f"ASTRIX • {role_name}")
        if role is None:
            status = await self._ensure_progression_roles(ctx.guild)
            if status != "ready":
                return await ctx.send(ui_text(
                    language, "Could not prepare special roles: {status}"
                ).format(status=status))
            role = discord.utils.get(ctx.guild.roles, name=f"ASTRIX • {role_name}")
        if role is None:
            return await ctx.send(ui_text(language, "That special role does not exist."))
        try:
            if action == "add":
                if role not in member.roles:
                    await member.add_roles(role, reason="ASTRIX owner-awarded special honor")
                message = ui_text(
                    language, "Granted **{role_name}** to {mention}."
                ).format(role_name=role.name, mention=member.mention)
            else:
                if role in member.roles:
                    await member.remove_roles(role, reason="ASTRIX owner revoked special honor")
                message = ui_text(
                    language, "Removed **{role_name}** from {mention}."
                ).format(role_name=role.name, mention=member.mention)
            await ctx.send(message, allowed_mentions=discord.AllowedMentions.none())
        except discord.Forbidden:
            await ctx.send(ui_text(
                language, "I cannot manage that role. Move the bot role above it and check Manage Roles."
            ))
        except discord.HTTPException as exc:
            await ctx.send(ui_text(
                language, "Discord rejected the role change: {error_type}."
            ).format(error_type=type(exc).__name__))

    @progression_role_cmd.error
    async def progression_role_error(self, ctx, error):
        try:
            language = await self._language(ctx.author.id)
        except Exception:
            language = "en"
        if isinstance(error, commands.CheckFailure):
            return await ctx.send(ui_text(
                language,
                "This role management command is restricted to the ASTRIX bot/application owner."
            ))
        await ctx.send(ui_text(
            language, "Usage: `a progression_role @member <add|remove> <special role>`."
        ))

    async def _interaction_allowed(self, interaction):
        # Prefix entry points post the owner-locked Arcade UI in the invoking
        # server channel. Every activity view verifies its original owner_id.
        if getattr(interaction, "guild", None) is None:
            return True
        if is_allowed_gameplay_channel(interaction.channel):
            return True
        # Acknowledge before loading the player's locale from storage. A slow
        # save backend must never consume Discord's 3-second interaction window.
        await defer_interaction(interaction, ephemeral=True, thinking=True)
        language = await self._language(interaction.user.id)
        await interaction.followup.send(
            ui_text(language,
                    "🎮 Gameplay commands are only available in the designated ASTRIX game categories."),
            ephemeral=True,
        )
        return False

    async def cog_check(self, ctx):
        # Owner maintenance commands are not gameplay and must work outside
        # the two gameplay categories. Each admin command still verifies ownership.
        command = getattr(ctx, "command", None)
        qualified = str(
            getattr(command, "qualified_name", None)
            or getattr(command, "name", "")
        )
        if qualified in {"progression_sync", "progression_role"}:
            return True
        if qualified.startswith("activities admin") and await _is_progression_owner(ctx):
            return True
        if is_allowed_gameplay_channel(ctx.channel):
            return True
        interaction = getattr(ctx, "interaction", None)
        if interaction is not None and not interaction_is_done(interaction):
            await defer_interaction(interaction, ephemeral=True, thinking=True)
        language = await self._language(ctx.author.id)
        message = ui_text(
            language,
            "🎮 Gameplay commands are only available in the designated ASTRIX game categories.",
        )
        if interaction is not None:
            await interaction.followup.send(message, ephemeral=True)
        else:
            await ctx.send(message)
        return False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if is_allowed_gameplay_channel(interaction.channel):
            return True
        # Reject out-of-category commands only after an immediate ACK; locale
        # retrieval can involve storage I/O and must happen after defer.
        await defer_interaction(interaction, ephemeral=True, thinking=True)
        language = await self._language(interaction.user.id)
        message = ui_text(
            language,
            "🎮 Gameplay commands are only available in the designated ASTRIX game categories.",
        )
        await interaction.followup.send(message, ephemeral=True)
        return False

    def _game(self):
        return self.bot.get_cog("MuseumGame")

    async def _load_player(self, uid):
        import asyncio
        game = self._game()
        data = await asyncio.to_thread(game._load_saves)
        return data, game._get_player(str(uid), data)

    async def save_arcade_checkpoint(self, view):
        """Persist a resumable Arcade run after each meaningful state transition."""
        game = self._game()
        if game is None:
            raise RuntimeError("Arcade save service is unavailable")
        checkpoint = view.to_checkpoint()
        checkpoint["updated_at"] = time.time()
        checkpoint["resume_process_id"] = ARCADE_RESUME_PROCESS_ID
        async with game._user_lock(view.owner_id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(view.owner_id), data)
            current = player.get("astral_arcade_active_session")
            if (
                _arcade_checkpoint_is_live(current)
                and current.get("run_id") != checkpoint.get("run_id")
            ):
                raise RuntimeError("Another Arcade run is already active for this player")
            if int(checkpoint.get("owner_id", -1)) != int(view.owner_id):
                raise RuntimeError("Arcade checkpoint owner mismatch")
            player["astral_arcade_active_session"] = checkpoint
            player.pop("astral_arcade_starting_session", None)
            await game._save_data(data)

    async def clear_arcade_checkpoint(self, uid):
        """Clear the current run checkpoint without touching rewards or history."""
        game = self._game()
        if game is None:
            return False
        async with game._user_lock(uid):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(uid), data)
            existed = player.pop("astral_arcade_active_session", None) is not None
            starting = player.pop("astral_arcade_starting_session", None) is not None
            if existed or starting:
                await game._save_data(data)
            return existed or starting

    async def release_arcade_resume_claim(self, view):
        """Release a live-view claim when Discord expires its controls."""
        return await self._release_arcade_resume_claim_for_user(
            view.owner_id, view.run_id,
        )

    async def _release_arcade_resume_claim_for_user(self, owner_id, run_id):
        game = self._game()
        if game is None:
            return False
        async with game._user_lock(owner_id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(owner_id), data)
            checkpoint = player.get("astral_arcade_active_session")
            released = _release_arcade_resume(
                checkpoint, ARCADE_RESUME_PROCESS_ID, run_id,
            )
            if released:
                await game._save_data(data)
            return released

    async def _language(self, uid):
        game = self._game()
        if game is None:
            return "en"
        _, player = await self._load_player(uid)
        return normalize_language(player.get("language", "en"))

    async def _record(self, uid, guild_id=None):
        data, player = await self._load_player(uid)
        today = _today(player, data, guild_id)
        value = player.get("astral_activities")
        if not isinstance(value, dict) or value.get("date") != today:
            value = {"date": today, "played": [], "points": 0, "wins": 0}
        snapshot = dict(value)
        snapshot["spendable_ap"] = max(0, int(player.get("astral_activity_spendable_ap", 0) or 0))
        snapshot["lifetime_ap"] = max(0, int(player.get("astral_activity_points", 0) or 0))
        snapshot["weekly_ap_remaining"] = weekly_ap_remaining(player, _week())
        return snapshot

    def _activity_file(self, game, difficulty, mode, title, subtitle, prompt, detail, metrics, phone_mode, language):
        """Render the current PC/Phone Arcade screen as a Discord image attachment."""
        try:
            from museum.stitch_renderers import render_activity_banner
            image = render_activity_banner(
                game, difficulty=difficulty, mode=mode, title=title, subtitle=subtitle,
                prompt=prompt, detail=detail, metrics=metrics, phone_mode=phone_mode,
                _locale=language,
            )
            stream = io.BytesIO()
            image.save(stream, format="PNG")
            stream.seek(0)
            return discord.File(stream, filename="astral_arcade.png")
        except Exception as exc:
            print(f"[ASTRIX] activity banner fallback: {type(exc).__name__}: {exc}", flush=True)
            return None

    async def _activity_file_async(self, game, difficulty, mode, title, subtitle, prompt, detail, metrics, phone_mode, language):
        """Render Arcade banners outside the event loop."""
        return await asyncio.to_thread(
            self._activity_file, game, difficulty, mode, title, subtitle,
            prompt, detail, metrics, phone_mode, language,
        )

    async def open_hub(self, interaction, edit=False):
        if not await self._interaction_allowed(interaction):
            return
        await _defer_component(
            interaction,
            update_source=bool(edit) or _interaction_message_is_ephemeral(interaction),
        )
        language = await self._language(interaction.user.id)
        record = await self._record(interaction.user.id, getattr(interaction, "guild_id", None))
        _, player = await self._load_player(interaction.user.id)
        phone_mode = is_phone_mode(player)
        resume_available = self._arcade_resume_available(
            interaction.user.id, player.get("astral_arcade_active_session"),
        )
        played = set(record.get("played", []))
        remaining = max(0, DAILY_CAP - int(record.get("points", 0)))
        embed = discord.Embed(
            title=ui_text(language, "✦  A S T R A L   A R C A D E  ✦"),
            description=(
                f"**{ui_text(language, 'Private Ephemeral Session · Solo Mode')}**\n"
                + _tr(language, "Today's score: {points}/{cap} Astral Points. Available challenges: {available}.",
                      points=record.get("points", 0), cap=DAILY_CAP,
                      available=", ".join(_activity_label(language, key) for key in LABELS if key not in played)
                      or ui_text(language, "All daily challenges completed"))
                + f"\n\n{ui_text(language, 'DAILY AP BALANCE')}: {remaining}/{DAILY_CAP}"
                + f"\n{ui_text(language, 'LIFETIME AP')}: {int(record.get('lifetime_ap', 0)):,}"
                + f"\n{ui_text(language, 'SPENDABLE AP')}: {int(record.get('spendable_ap', 0)):,}"
            ),
            color=discord.Color.from_rgb(16, 17, 27),
        )
        embed.set_footer(text=_activity_footer(language, not any(key not in played for key in LABELS) or remaining <= 0))
        visual = await self._activity_file_async(
            "hub", "ALL", "ARCADE HUB", "Astral Arcade",
            ui_text(language, "Personal challenge · Only the player who opened this panel can use its controls."),
            _activity_text(language, "Choose one of four games, then select one of six difficulty tiers.") + "\n" + _activity_text(language, "Impossible mode removes multiple-choice hints. Enter the exact answer."),
            ui_text(language, "One scored attempt per game each day. Practice remains unlimited after rewards are claimed."),
            [f"{remaining}/{DAILY_CAP} AP", f"{len(played)}/4 CLEARED"], phone_mode, language,
        )
        view = ActivitiesHub(
            self, interaction.user.id, language, phone_mode=phone_mode,
            resume_available=resume_available,
        )
        if visual is not None:
            embed.description = None  # The banner already contains this screen's prompt and details.
            embed.set_image(url="attachment://astral_arcade.png")
        await interaction.edit_original_response(
            embed=embed, view=view, attachments=[visual] if visual is not None else [],
        )
        try:
            view.message = await interaction.original_response()
        except (discord.NotFound, discord.HTTPException, AttributeError):
            pass

    async def resume_session(self, interaction):
        """Restore a saved run, or transfer its live in-process View to this hub."""
        if not await self._interaction_allowed(interaction):
            return
        await _defer_component(
            interaction, update_source=_interaction_message_is_ephemeral(interaction),
        )
        game = self._game()
        if game is None:
            return await interaction.edit_original_response(
                content=ui_text("en", "The Museum systems are still loading. Please try again."),
                embed=None, view=None, attachments=[],
            )

        owner_id = int(interaction.user.id)
        checkpoint = None
        expired_key = None
        expired = False
        already_open = False
        transfer_claimed = False
        active_view_to_detach = None
        view = None

        async with game._user_lock(owner_id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(owner_id), data)
            stored = player.get("astral_arcade_active_session")
            if (
                _arcade_checkpoint_is_live(stored)
                and int(stored.get("owner_id", -1)) == owner_id
            ):
                run_id = str(stored.get("run_id") or "")
                active_view = self._active_arcade_view(owner_id, run_id)
                if owner_id in self._arcade_resume_transfers:
                    already_open = True
                elif active_view is not None:
                    # Never snapshot halfway through a button callback or answer
                    # submission: its latest state may not yet be checkpointed.
                    if (
                        bool(getattr(active_view, "_resolving", False))
                        or bool(getattr(active_view, "_astrix_interaction_processing", False))
                    ):
                        already_open = True
                    else:
                        self._arcade_resume_transfers.add(owner_id)
                        transfer_claimed = True
                        active_view_to_detach = active_view
                        checkpoint = dict(stored)
                elif _claim_arcade_resume(stored, ARCADE_RESUME_PROCESS_ID):
                    checkpoint = dict(stored)
                    await game._save_data(data)
                else:
                    already_open = True
            elif stored is not None:
                expired = True
                expired_key = str(stored.get("record_key", "")) if isinstance(stored, dict) else None
                player.pop("astral_arcade_active_session", None)
                await game._save_data(data)
            language = normalize_language(player.get("language", "en"))
            phone_mode = is_phone_mode(player)

        if already_open:
            return await interaction.edit_original_response(
                content=ui_text(
                    language,
                    "Your Arcade run is already open or another Resume action is in progress. "
                    "Wait for that action to finish, then use the newest Arcade panel.",
                ),
                embed=None, view=None, attachments=[],
            )
        if expired:
            if expired_key in LABELS:
                await self.record_activity_timeout(owner_id, expired_key)
            return await interaction.edit_original_response(
                content=ui_text(language, "Your previous Arcade session expired. Start a new challenge from the hub."),
                embed=None, view=None, attachments=[],
            )
        if checkpoint is None:
            return await interaction.edit_original_response(
                content=ui_text(language, "There is no active Arcade session to resume. Start a new challenge from the hub."),
                embed=None, view=None, attachments=[],
            )

        try:
            if active_view_to_detach is not None:
                active_view_to_detach.finished = True
                active_view_to_detach.stop()
                disable_view(active_view_to_detach)
                old_message = getattr(active_view_to_detach, "message", None)
                if old_message is not None:
                    try:
                        await old_message.edit(view=None)
                    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                        pass
                self.release_arcade_view(active_view_to_detach)

            from museum.arcade_discord import ArcadeSessionView
            view = ArcadeSessionView.from_checkpoint(self, checkpoint)
            # Puzzle state is restored from the durable checkpoint; presentation
            # follows the player's current language and saved Phone/PC setting.
            view.language = language
            view.phone_mode = phone_mode
            view._build_controls()
            record_key = str(checkpoint.get("record_key") or checkpoint.get("game") or "")
            session_checkpoint = checkpoint.get("session")
            checkpoint_difficulty = checkpoint.get("difficulty")
            if not checkpoint_difficulty and isinstance(session_checkpoint, dict):
                checkpoint_difficulty = session_checkpoint.get("difficulty")
            await view.start(interaction)
            if record_key in LABELS and not view.finished:
                await self._record_activity_event(
                    owner_id, "resumed", record_key,
                    difficulty=checkpoint_difficulty or "adept",
                    phone_mode=phone_mode,
                    reward_eligible=bool(checkpoint.get("reward_eligible", False)),
                )
        except Exception as exc:
            # Keep the last durable progress. A rendering/Discord API failure
            # must not silently delete the player's challenge or reward state.
            if view is not None:
                self.release_arcade_view(view)
            try:
                await self._release_arcade_resume_claim_for_user(
                    owner_id, str(checkpoint.get("run_id") or ""),
                )
            except Exception:
                pass
            print(
                f"[ASTRIX] Arcade resume failed: {type(exc).__name__}: {exc}",
                flush=True,
            )
            await interaction.edit_original_response(
                content=ui_text(
                    language,
                    "The saved Arcade session could not be displayed. Your progress was preserved; "
                    "return to the hub and try Resume again.",
                ),
                embed=None, view=None, attachments=[],
            )
        finally:
            if transfer_claimed:
                self._arcade_resume_transfers.discard(owner_id)

    async def open_intro(self, interaction, key):
        if not await self._interaction_allowed(interaction):
            return
        await _defer_component(
            interaction, update_source=_interaction_message_is_ephemeral(interaction),
        )
        language = await self._language(interaction.user.id)
        _, player = await self._load_player(interaction.user.id)
        phone_mode = is_phone_mode(player)
        record = await self._record(interaction.user.id, getattr(interaction, "guild_id", None))
        eligible = _reward_eligible(record, key)
        title = _activity_label(language, key)
        briefings = {
            "memory": ui_text(language, "Reconstruct the event order from verified temporal constraints, then identify the single contradictory record."),
            "cipher": ui_text(language, "Recover the repeating key, reverse the Vigenere layer, undo the Caesar shift, and verify the checksum."),
            "expedition": ui_text(language, "Audit crystal loads, isolate the overloaded link, connect every stable link, and align the misdirected node."),
            "raid": ui_text(language, "Read each Warden telegraph: defend against CHARGE, interrupt CHANNEL, and strike during GUARD."),
        }
        detail = ui_text(language, "One scored attempt per game each day. Practice remains unlimited after rewards are claimed.")
        status = ui_text(language, "SCORE RUN") if eligible else ui_text(language, "PRACTICE MODE · NO REWARDS")
        embed = discord.Embed(
            title=ui_text(language, "Game Briefing") + f" · {title}",
            description=briefings.get(key, title) + "\n\n" + detail,
            color=_ACTIVITY_COLORS.get(key, discord.Color.blurple()),
        )
        embed.set_footer(text=_activity_footer(language, not eligible))
        visual = await self._activity_file_async(
            f"intro_{key}", "BRIEFING", status, title,
            ui_text(language, "Private challenge · Only you can see this"),
            briefings.get(key, title), detail,
            [status, f"{REWARDS[key]} AP MAX"], phone_mode, language,
        )
        if visual is not None:
            embed.description = None  # The banner already contains this screen's prompt and details.
            embed.set_image(url="attachment://astral_arcade.png")
        view = ActivityIntroView(
            self, interaction.user.id, language, key, phone_mode=phone_mode,
        )
        await interaction.edit_original_response(
            embed=embed, view=view, attachments=[visual] if visual is not None else [],
        )
        try:
            view.message = await interaction.original_response()
        except (discord.NotFound, discord.HTTPException, AttributeError):
            pass

    async def open_difficulty(self, interaction, key):
        if not await self._interaction_allowed(interaction):
            return
        await _defer_component(
            interaction, update_source=_interaction_message_is_ephemeral(interaction),
        )
        language = await self._language(interaction.user.id)
        _, player = await self._load_player(interaction.user.id)
        phone_mode = is_phone_mode(player)
        record = await self._record(interaction.user.id, getattr(interaction, "guild_id", None))
        reward_eligible = _reward_eligible(record, key)
        title = _activity_label(language, key)
        tier_lines = []
        for tier in ("initiate", "adept", "expert", "master", "nightmare", "impossible"):
            amount = _difficulty_reward(key, tier) if reward_eligible else 0
            percent = int(DIFFICULTY_MULTIPLIERS[tier] * 100)
            tier_lines.append(f"**{_activity_text(language, tier.title()) if tier == 'impossible' else ui_text(language, tier.title())}** · {percent}% · **{amount} AP**")
        status = ui_text(language, "SCORE RUN") if reward_eligible else ui_text(language, "PRACTICE MODE · NO REWARDS")
        detail = "\n".join(tier_lines)
        embed = discord.Embed(
            title=ui_text(language, "Choose Your Difficulty"),
            description=(
                f"**{title}** · {status}\n\n" + detail + "\n\n"
                + ui_text(language, "The selected tier changes both challenge complexity and AP payout.") + "\n" + _activity_text(language, "Impossible mode removes multiple-choice hints. Enter the exact answer.")
            ),
            color=_ACTIVITY_COLORS.get(key, discord.Color.blurple()),
        )
        visual = await self._activity_file_async(
            "difficulty", "SELECT", status, title,
            ui_text(language, "Private challenge · Only you can see this"),
            detail,
            _activity_text(language, "Initiate: 50% AP. Adept: 75% AP. Expert: 100% AP. Master: 125% AP. Nightmare: 150% AP. Impossible: 200% AP. Daily cap: 400 AP."),
            [f"{REWARDS[key]} AP MAX", "50% / 75% / 100%"], phone_mode, language,
        )
        if visual is not None:
            embed.description = None  # The banner already contains this screen's prompt and details.
            embed.set_image(url="attachment://astral_arcade.png")
        view = ActivityDifficultyView(
            self, interaction.user.id, language, key, reward_eligible, phone_mode=phone_mode,
        )
        await interaction.edit_original_response(
            embed=embed, view=view, attachments=[visual] if visual is not None else [],
        )
        try:
            view.message = await interaction.original_response()
        except (discord.NotFound, discord.HTTPException, AttributeError):
            pass

    async def _build_unique_arcade_session(
        self, uid, game_id, difficulty, language, record_key,
        phone_mode, reward_eligible,
    ):
        """Build and persist question history and start telemetry in one save."""
        import asyncio
        from museum.arcade_session import (
            build_session, legacy_question_fingerprint, question_fingerprint,
        )

        game = self._game()
        if game is None:
            raise RuntimeError("Arcade data service is unavailable")
        async with game._user_lock(uid):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(uid), data)
            active_checkpoint = player.get("astral_arcade_active_session")
            if _arcade_checkpoint_is_live(active_checkpoint):
                raise RuntimeError("An Arcade run is already active for this player")
            if active_checkpoint is not None:
                player.pop("astral_arcade_active_session", None)
            starting = player.get("astral_arcade_starting_session")
            try:
                starting_age = time.time() - float(starting.get("started_at", 0))
            except (AttributeError, TypeError, ValueError, OverflowError):
                starting_age = 999999
            if 0 <= starting_age < 120:
                raise RuntimeError("An Arcade run is already being initialized for this player")
            player["astral_arcade_starting_session"] = {
                "started_at": time.time(),
                "record_key": record_key,
            }
            history = player.get("arcade_question_history_v1")
            if not isinstance(history, list):
                history = []
            session_seed = secrets.token_hex(16)
            session = await asyncio.to_thread(
                build_session, game_id, difficulty, session_seed,
                language=language, seen_fingerprints=history,
            )
            fingerprints = [
                fingerprint
                for item in session.encounters
                for fingerprint in (
                    question_fingerprint(item),
                    legacy_question_fingerprint(item),
                )
            ]
            # Keep both v2 fingerprints and legacy digests so anti-repeat
            # remains compatible with player histories written before choices
            # were included in the question identity.
            player["arcade_question_history_v1"] = list(
                dict.fromkeys([*history, *fingerprints])
            )[-100000:]
            record_activity_event(
                player, "started", record_key, difficulty=difficulty,
                phone_mode=phone_mode, reward_eligible=reward_eligible,
            )
            await game._save_data(data)
        return session

    async def open_game(self, interaction, key, difficulty="adept", force_practice=False):
        """Start a validated multi-encounter Arcade session."""
        if not await self._interaction_allowed(interaction):
            return
        game = self._game()
        if game is None:
            return await interaction.response.send_message(
                "The Museum systems are still loading. Please try again.", ephemeral=True
            )
        await _defer_component(
            interaction, update_source=_interaction_message_is_ephemeral(interaction),
        )
        language = await self._language(interaction.user.id)
        _, player = await self._load_player(interaction.user.id)
        active_checkpoint = player.get("astral_arcade_active_session")
        if _arcade_checkpoint_is_live(active_checkpoint):
            return await interaction.followup.send(
                ui_text(
                    language,
                    "You already have an active Arcade run. Resume it from the hub before starting another challenge.",
                ),
                ephemeral=True,
            )
        if active_checkpoint is not None:
            await self.clear_arcade_checkpoint(interaction.user.id)
            if isinstance(active_checkpoint, dict) and active_checkpoint.get("record_key") in LABELS:
                await self.record_activity_timeout(interaction.user.id, active_checkpoint["record_key"])
        phone_mode = is_phone_mode(player)
        difficulty = str(difficulty or "adept").lower()
        aliases = {"easy": "initiate", "medium": "adept", "hard": "expert"}
        difficulty = aliases.get(difficulty, difficulty)
        if difficulty not in {"initiate", "adept", "expert", "master", "nightmare", "impossible"}:
            difficulty = "adept"

        record = await self._record(interaction.user.id, getattr(interaction, "guild_id", None))
        reward_eligible = _reward_eligible(record, key) and not force_practice
        reward = _difficulty_reward(key, difficulty)
        game_id = {"memory": "paradox", "expedition": "fracture"}.get(key, key)

        view = None
        try:
            from museum.arcade_discord import ArcadeSessionView

            session = await self._build_unique_arcade_session(
                interaction.user.id, game_id, difficulty, language,
                key, phone_mode, reward_eligible,
            )
            view = ArcadeSessionView(
                self,
                interaction.user.id,
                language,
                key,
                session,
                reward=reward,
                reward_eligible=reward_eligible,
                phone_mode=phone_mode,
            )
            await view.start(interaction)
        except Exception as exc:
            if "already active" in str(exc).lower() or "already being initialized" in str(exc).lower():
                return await interaction.followup.send(
                    ui_text(language, "You already have an active Arcade run. Resume it from the hub before starting another challenge."),
                    ephemeral=True,
                )
            if view is not None:
                self.release_arcade_view(view)
                try:
                    await self.release_arcade_resume_claim(view)
                except Exception:
                    pass
            try:
                await self.record_activity_error(interaction.user.id, key)
            except Exception:
                pass
            print(
                f"[ASTRIX] Arcade session start failed ({key}/{difficulty}): "
                f"{type(exc).__name__}: {exc}",
                flush=True,
            )
            message = ui_text(
                language,
                "This Arcade session could not be initialized. Your reward eligibility is unchanged; return to the hub and try again.",
            )
            try:
                await interaction.edit_original_response(
                    content=message, embed=None, view=None, attachments=[],
                )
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

    async def _record_activity_event(self, uid, event, key, **values):
        """Best-effort telemetry must never block a playable Activity transition."""
        game = self._game()
        if game is None:
            return 0
        try:
            async with game._user_lock(uid):
                data = await asyncio.to_thread(game._load_saves)
                player = game._get_player(str(uid), data)
                duration = record_activity_event(player, event, key, **values)
                if event in {"abandoned", "timeout", "error"}:
                    player.pop("astral_arcade_active_session", None)
                    player.pop("astral_arcade_starting_session", None)
                await game._save_data(data)
            return duration
        except Exception:
            return 0

    async def record_activity_start(self, uid, key, difficulty, phone_mode, reward_eligible):
        return await self._record_activity_event(
            uid, "started", key, difficulty=difficulty, phone_mode=phone_mode,
            reward_eligible=reward_eligible,
        )

    async def record_activity_replay(self, uid, key, difficulty, phone_mode):
        return await self._record_activity_event(
            uid, "replay", key, difficulty=difficulty, phone_mode=phone_mode,
        )

    async def record_activity_abandon(self, uid, key):
        return await self._record_activity_event(uid, "abandoned", key)

    async def record_activity_timeout(self, uid, key):
        return await self._record_activity_event(uid, "timeout", key)

    async def record_activity_error(self, uid, key):
        return await self._record_activity_event(uid, "error", key)

    async def record_practice_result(self, uid, key, correct):
        result = await self._record_activity_event(
            uid, "completed", key, success=correct, score=0, reward=0,
        )
        await self.clear_arcade_checkpoint(uid)
        return result

    async def record_result(self, uid, key, score, correct, guild_id=None, season_points=None):
        import asyncio
        game = self._game()
        async with game._user_lock(uid):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(uid), data)
            language = normalize_language(player.get("language", "en"))
            today = _today(player, data, guild_id)
            record = player.get("astral_activities")
            if not isinstance(record, dict) or record.get("date") != today:
                record = {"date": today, "played": [], "points": 0, "wins": 0}
                player["astral_activities"] = record
            if key in record.setdefault("played", []):
                player.pop("astral_arcade_active_session", None)
                await game._save_data(data)
                return "Today's reward for this game has already been claimed."
            awarded = min(max(0, int(score)), max(0, DAILY_CAP - int(record.get("points", 0))))
            # Astral Activities are a leaderboard side activity, not a farming route.
            coin_awarded = 0
            record["played"].append(key)
            record["points"] = int(record.get("points", 0)) + awarded
            record["wins"] = int(record.get("wins", 0)) + int(correct)
            record_arcade_result(player, key, awarded, correct, season_points=season_points)
            week = player.get("astral_activity_week")
            if not isinstance(week, dict) or week.get("week") != _week():
                week = {"week": _week(), "points": 0}
                player["astral_activity_week"] = week
            week["points"] = int(week.get("points", 0)) + awarded
            try:
                record_activity_event(
                    player, "completed", key, reward_eligible=True,
                    success=correct, score=awarded, reward=awarded,
                )
            except Exception:
                pass
            # Reward credit and checkpoint removal share one save transaction.
            # A process crash after this save cannot replay an already-paid run.
            player.pop("astral_arcade_active_session", None)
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
        name="arcade", aliases=["ar"],
        description="Open ASTRAL ARCADE and play multi-encounter challenges", invoke_without_command=True,
    )
    async def activities(self, ctx):
        # Slash invocations must be acknowledged before any player-save lookup.
        # Prefix invocations have no interaction token and continue normally.
        interaction = getattr(ctx, "interaction", None)
        if interaction is not None and not interaction_is_done(interaction):
            await defer_interaction(interaction, ephemeral=True, thinking=True)

        language = await self._language(ctx.author.id)
        if self._game() is None:
            message = ui_text(language, "The Museum systems are still loading. Please try again.")
            if interaction is not None:
                if interaction_is_done(interaction):
                    return await interaction.followup.send(message, ephemeral=True)
                return await interaction.response.send_message(message, ephemeral=True)
            return await ctx.send(message)

        record = await self._record(ctx.author.id, getattr(ctx.guild, "id", None))
        played = set(record.get("played", []))
        available = [key for key in LABELS if key not in played]
        remaining = max(0, DAILY_CAP - int(record.get("points", 0)))
        practice_only = not available or remaining <= 0
        _, player = await self._load_player(ctx.author.id)
        phone_mode = is_phone_mode(player)

        # Match Index: let the banner carry the visual hierarchy; keep the
        # embed itself short, scannable and free of repeated rule paragraphs.
        embed = discord.Embed(
            title=ui_text(language, "✦  ASTRAL ARCADE  ✦"),
            description=_activity_text(
                language, "Choose one of four games, then select Easy, Medium, Hard or Impossible"
            ),
            color=discord.Color.from_rgb(35, 29, 69),
        )
        embed.add_field(
            name=ui_text(language, "DAILY AP"),
            value=f"**{int(record.get('points', 0))}/{DAILY_CAP} AP**",
            inline=True,
        )
        embed.add_field(
            name=ui_text(language, "SPENDABLE AP"),
            value=f"**{int(record.get('spendable_ap', 0)):,}**",
            inline=True,
        )
        embed.add_field(
            name=ui_text(language, "LIFETIME AP"),
            value=f"**{int(record.get('lifetime_ap', 0)):,}**",
            inline=True,
        )
        status_lines = []
        for key in LABELS:
            label = _activity_label(language, key)
            status = ui_text(language, "PRACTICE MODE") if key in played or remaining <= 0 else ui_text(language, "Available")
            status_lines.append(f"{_ACTIVITY_GLYPHS[key]} **{label}** · {status}")
        embed.add_field(
            name=ui_text(language, "GAMES"),
            value="\n".join(status_lines),
            inline=False,
        )
        embed.set_footer(text=_activity_footer(language, practice_only))

        visual = await self._activity_file_async(
            "hub", "ALL", "ARCADE HUB", "Astral Arcade",
            ui_text(language, "Choose a challenge"),
            ui_text(language, "4 GAMES · 4 DIFFICULTIES"),
            ui_text(language, "One scored attempt per game daily · unlimited practice"),
            [f"{int(record.get('points', 0))}/{DAILY_CAP} AP",
             f"{len(available)}/4 RUNS LEFT"],
            phone_mode, language,
        )
        view = ActivitiesHub(
            self, ctx.author.id, language, phone_mode=phone_mode,
            resume_available=self._arcade_resume_available(
                ctx.author.id, player.get("astral_arcade_active_session"),
            ),
        )
        if visual is not None:
            embed.description = None  # The banner already contains this screen's prompt and details.
            embed.set_image(url="attachment://astral_arcade.png")

        if interaction is not None:
            await interaction.edit_original_response(
                embed=embed, view=view, attachments=[visual] if visual is not None else [],
            )
            return

        # Prefix commands post the Arcade hub in the channel where the
        # command was invoked. The view remains owner-locked, so other members
        # can see the panel but cannot control this player's session.
        if visual is not None:
            view.message = await ctx.send(embed=embed, view=view, file=visual)
        else:
            view.message = await ctx.send(embed=embed, view=view)

    @activities.group(name="admin", invoke_without_command=True, hidden=True)
    async def activities_admin(self, ctx):
        """Owner-only mini-game diagnostics and recovery."""
        language = await self._language(ctx.author.id)
        if not await _is_progression_owner(ctx):
            return await ctx.send(ui_text(language, "Owner only."))
        game = self._game()
        if game is None:
            return await ctx.send(ui_text(language, "Mini-game diagnostics unavailable: MuseumGame is not loaded."))
        data = await asyncio.to_thread(game._load_saves)
        players = [p for uid, p in data.items() if not str(uid).startswith("_") and isinstance(p, dict)]
        guild_id = getattr(ctx.guild, "id", None)
        daily = [
            row for player in players
            for row in [player.get("astral_activities", {})]
            if isinstance(row, dict) and row.get("date") == _today(player, data, guild_id)
        ]
        today = _today({}, data, guild_id)
        played = sum(len(set(row.get("played", [])) & set(LABELS)) for row in daily)
        daily_ap = sum(max(0, int(row.get("points", 0) or 0)) for row in daily)
        game_counts = {
            key: sum(key in set(row.get("played", [])) for row in daily)
            for key in LABELS
        }
        embed = discord.Embed(
            title=ui_text(language, "ASTRIX · Mini-Game Operations"),
            description=ui_text(
                language,
                "UTC day: **{date}**\nRegistered player records: **{players}**",
            ).format(date=today, players=f"{len(players):,}"),
            color=discord.Color.from_rgb(155, 123, 255),
        )
        embed.add_field(
            name=ui_text(language, "Today's activity"),
            value=ui_text(
                language,
                "Players with a daily record: **{daily}**\n"
                "Score-eligible games completed: **{played}/{possible}**\n"
                "AP awarded today: **{ap}/{cap}**",
            ).format(
                daily=f"{len(daily):,}",
                played=f"{played:,}",
                possible=f"{len(daily) * len(LABELS):,}",
                ap=f"{daily_ap:,}",
                cap=f"{len(daily) * DAILY_CAP:,}",
            ),
            inline=False,
        )
        reward_line = " · ".join(
            f"{_activity_label(language, key)}: {REWARDS[key]} AP max"
            for key in LABELS
        )
        difficulty_line = ui_text(
            language,
            "Initiate 50% · Adept 75% · Expert 100% · Master 125% · Nightmare 150% · Impossible 200%",
        )
        embed.add_field(
            name=ui_text(language, "Configured limits"),
            value=ui_text(
                language,
                "Daily cap: **{cap} AP/player**\n{rewards}\nDifficulty: {difficulty}",
            ).format(cap=DAILY_CAP, rewards=reward_line, difficulty=difficulty_line),
            inline=False,
        )
        embed.add_field(
            name=ui_text(language, "Daily game breakdown"),
            value="\n".join(
                ui_text(language, "{game}: **{count}** scored plays").format(
                    game=_activity_label(language, key),
                    count=game_counts[key],
                )
                for key in LABELS
            ),
            inline=False,
        )
        embed.add_field(
            name=ui_text(language, "Owner commands"),
            value=(
                "a arcade admin player @user · "
                "a arcade admin reset @user [game|all] · "
                "a arcade admin preview [game] [difficulty] · "
                "a arcade admin telemetry [game|all]"
            ),
            inline=False,
        )
        await ctx.send(embed=embed)

    @activities_admin.command(name="telemetry")
    async def activities_admin_telemetry(self, ctx, game_key: str = "all"):
        """Inspect aggregate completion, abandonment, replay, duration and device metrics."""
        language = await self._language(ctx.author.id)
        if not await _is_progression_owner(ctx):
            return await ctx.send(ui_text(language, "Owner only."))
        if self._game() is None:
            return await ctx.send(ui_text(language, "Mini-game telemetry unavailable: MuseumGame is not loaded."))
        key = str(game_key or "all").strip().lower()
        if key not in {"all", *LABELS.keys()}:
            return await ctx.send(ui_text(language, "Invalid game. Use memory, cipher, expedition, raid or all."))
        data = await asyncio.to_thread(self._game()._load_saves)
        players = [
            player for uid, player in data.items()
            if not str(uid).startswith("_") and isinstance(player, dict)
        ]
        summary = telemetry_summary(players)
        selected = LABELS if key == "all" else {key: LABELS[key]}
        lines = []
        totals = {"starts": 0, "completed": 0, "scored_completed": 0,
                  "practice_completed": 0, "abandoned": 0, "timeouts": 0,
                  "replays": 0, "successes": 0, "errors": 0,
                  "score_total": 0, "reward_total": 0,
                  "duration_ms_total": 0, "phone_starts": 0, "pc_starts": 0}
        for game_name, label in selected.items():
            stats = summary[game_name]
            for field in totals:
                totals[field] += stats[field]
            starts = stats["starts"]
            completed = stats["completed"]
            completion_rate = completed / starts * 100 if starts else 0.0
            abandon_rate = stats["abandoned"] / starts * 100 if starts else 0.0
            replay_rate = stats["replays"] / completed * 100 if completed else 0.0
            error_rate = stats["errors"] / starts * 100 if starts else 0.0
            average_seconds = stats["duration_ms_total"] / completed / 1000 if completed else 0.0
            phone_share = stats["phone_starts"] / max(1, stats["phone_starts"] + stats["pc_starts"]) * 100
            scored = stats["scored_completed"]
            average_score = stats["score_total"] / scored if scored else 0.0
            average_reward = stats["reward_total"] / scored if scored else 0.0
            samples = sorted(stats["score_samples"])
            score_p50 = samples[len(samples) // 2] if samples else 0
            score_range = (
                ui_text(language, "Score p50 {median} · range {minimum}–{maximum}").format(
                    median=score_p50, minimum=samples[0], maximum=samples[-1],
                )
                if samples else ui_text(language, "Score distribution: no scored samples")
            )
            tier_stats = stats["difficulty_stats"]
            tier_parts = []
            for tier in ("easy", "medium", "hard", "impossible"):
                tier_data = tier_stats[tier]
                tier_starts = tier_data["starts"]
                tier_completed = tier_data["completed"]
                tier_win_rate = tier_data["successes"] / tier_completed * 100 if tier_completed else 0.0
                tier_average_seconds = (
                    tier_data["duration_ms_total"] / tier_completed / 1000
                    if tier_completed else 0.0
                )
                tier_name = {
                    "easy": "Initiate", "medium": "Adept",
                    "hard": "Expert", "impossible": "Impossible",
                }[tier]
                tier_parts.append(ui_text(
                    language,
                    "{tier} {completed}/{started} · win {win_rate}% · {seconds}s",
                ).format(
                    tier=ui_text(language, tier_name),
                    completed=tier_completed,
                    started=tier_starts,
                    win_rate=f"{tier_win_rate:.0f}",
                    seconds=f"{tier_average_seconds:.1f}",
                ))
            tier_line = " / ".join(tier_parts)
            lines.append(
                ui_text(
                    language,
                    "{game} — {completed}/{starts} completed ({completion_rate}%) · "
                    "{scored} scored / {practice} practice · {abandoned} abandoned ({abandon_rate}%) / "
                    "{timeouts} timeouts · {replays} replays ({replay_rate}%)",
                ).format(
                    game=_activity_label(language, game_name),
                    completed=completed,
                    starts=starts,
                    completion_rate=f"{completion_rate:.1f}",
                    scored=scored,
                    practice=stats["practice_completed"],
                    abandoned=stats["abandoned"],
                    abandon_rate=f"{abandon_rate:.1f}",
                    timeouts=stats["timeouts"],
                    replays=stats["replays"],
                    replay_rate=f"{replay_rate:.1f}",
                )
                + "\\n"
                + ui_text(
                    language,
                    "Avg {average_seconds}s · Avg score {average_score} · Avg AP {average_reward} · Errors {errors} ({error_rate}%) · Phone {phone_share}%",
                ).format(
                    average_seconds=f"{average_seconds:.1f}",
                    average_score=f"{average_score:.1f}",
                    average_reward=f"{average_reward:.1f}",
                    errors=stats["errors"],
                    error_rate=f"{error_rate:.1f}",
                    phone_share=f"{phone_share:.1f}",
                )
                + "\\n" + score_range
                + "\\n" + ui_text(
                    language,
                    "Difficulty calibration (completed/started · win rate · avg time): {tier_line}",
                ).format(tier_line=tier_line)
            )
        total_rate = totals["completed"] / totals["starts"] * 100 if totals["starts"] else 0.0
        total_avg = totals["duration_ms_total"] / totals["completed"] / 1000 if totals["completed"] else 0.0
        embed = discord.Embed(
            title=ui_text(language, "✦  A S T R A L   A R C A D E  ✦"),
            description=(
                ui_text(
                    language,
                    "Aggregate player-save metrics · {starts} starts · {completed} completed · {rate}% completion · {seconds}s average session",
                ).format(
                    starts=f"{totals['starts']:,}",
                    completed=f"{totals['completed']:,}",
                    rate=f"{total_rate:.1f}",
                    seconds=f"{total_avg:.1f}",
                )
                + "\\n\\n" + "\\n\\n".join(lines)
            )[:4000],
            color=discord.Color.from_rgb(155, 123, 255),
        )
        embed.set_footer(text=ui_text(language, "Bounded event history · no answers, message content, channel or guild identifiers stored."))
        await ctx.send(embed=embed)

    @activities_admin.command(name="player")
    async def activities_admin_player(self, ctx, member: discord.User):
        """Inspect one player's Arcade score, attempts, wallet and achievements."""
        language = await self._language(ctx.author.id)
        if not await _is_progression_owner(ctx):
            return await ctx.send(ui_text(language, "Owner only."))
        if self._game() is None:
            return await ctx.send(ui_text(language, "Mini-game diagnostics unavailable: MuseumGame is not loaded."))
        data, player = await self._load_player(member.id)
        today = _today(player, data, getattr(ctx.guild, "id", None))
        daily = player.get("astral_activities")
        if not isinstance(daily, dict) or daily.get("date") != today:
            daily = {"date": today, "played": [], "points": 0, "wins": 0}
        weekly = player.get("astral_activity_week")
        weekly_points = int(weekly.get("points", 0) or 0) if isinstance(weekly, dict) and weekly.get("week") == _week() else 0
        played_today = set(daily.get("played", []))
        game_stats = player.get("arcade_game_stats") if isinstance(player.get("arcade_game_stats"), dict) else {}
        game_lines = []
        for key in LABELS:
            stats = game_stats.get(key) if isinstance(game_stats.get(key), dict) else {}
            game_lines.append(
                ui_text(
                    language,
                    "**{game}:** {availability} today · {wins}/{plays} wins · {points} lifetime AP",
                ).format(
                    game=_activity_label(language, key),
                    availability=ui_text(language, "Used" if key in played_today else "Available"),
                    wins=int(stats.get("wins", 0) or 0),
                    plays=int(stats.get("plays", 0) or 0),
                    points=int(stats.get("points", 0) or 0),
                )
            )
        achievements = [
            value for value in player.get("achievements", [])
            if isinstance(value, str) and value.startswith("arcade_")
        ]
        embed = discord.Embed(
            title=ui_text(language, "Mini-game record · {member}").format(member=member),
            color=discord.Color.from_rgb(155, 123, 255),
        )
        embed.add_field(
            name=ui_text(language, "Daily record (local timezone)"),
            value=ui_text(
                language,
                "Date: **{date}**\nAP: **{points}/{cap}**\nCorrect answers: **{wins}**\n{game_lines}",
            ).format(
                date=today,
                points=int(daily.get("points", 0) or 0),
                cap=DAILY_CAP,
                wins=int(daily.get("wins", 0) or 0),
                game_lines="\n".join(game_lines),
            ),
            inline=False,
        )
        embed.add_field(
            name=ui_text(language, "Long-term progression"),
            value=ui_text(
                language,
                "Lifetime AP: **{lifetime}**\n"
                "Spendable AP: **{spendable}**\n"
                "This week's AP: **{weekly}**\n"
                "Arcade achievements: **{achievements}**",
            ).format(
                lifetime=f"{int(player.get('astral_activity_points', 0) or 0):,}",
                spendable=f"{int(player.get('astral_activity_spendable_ap', 0) or 0):,}",
                weekly=f"{weekly_points:,}",
                achievements=len(achievements),
            ),
            inline=False,
        )
        await ctx.send(embed=embed)

    @activities_admin.command(name="reset")
    async def activities_admin_reset(self, ctx, member: discord.User, game_key: str = "all"):
        """Reset daily eligibility; lifetime and weekly leaderboard scores remain intact."""
        language = await self._language(ctx.author.id)
        if not await _is_progression_owner(ctx):
            return await ctx.send(ui_text(language, "Owner only."))
        key = str(game_key or "all").strip().lower()
        if key not in {"all", *LABELS.keys()}:
            return await ctx.send(ui_text(language, "Invalid game. Use memory, cipher, expedition, raid, or all."))
        game = self._game()
        if game is None:
            return await ctx.send(ui_text(language, "Mini-game reset unavailable: MuseumGame is not loaded."))
        async with game._user_lock(member.id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(member.id), data)
            today = _today(player, data, getattr(ctx.guild, "id", None))
            daily = player.get("astral_activities")
            if not isinstance(daily, dict) or daily.get("date") != today:
                daily = {"date": today, "played": [], "points": 0, "wins": 0}
            if key == "all":
                daily["played"] = []
            else:
                daily["played"] = [item for item in daily.get("played", []) if item != key]
            player["astral_activities"] = daily
            await game._save_data(data)
        scope = (
            ui_text(language, "daily eligibility for all games")
            if key == "all"
            else ui_text(language, "{game} eligibility").format(game=_activity_label(language, key))
        )
        await ctx.send(
            ui_text(
                language,
                "Reset {scope} for {mention}. Lifetime AP, spendable AP and weekly leaderboard scores were not changed.",
            ).format(scope=scope, mention=member.mention),
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @activities_admin.command(name="preview")
    async def activities_admin_preview(self, ctx, game_key: str, difficulty: str = "medium"):
        """Preview the same generated encounter and answer rubric used by live Arcade."""
        language = await self._language(ctx.author.id)
        if not await _is_progression_owner(ctx):
            return await ctx.send(ui_text(language, "Owner only."))
        key = str(game_key or "").strip().lower()
        tier = str(difficulty or "medium").strip().lower()
        if key not in LABELS:
            return await ctx.send(ui_text(language, "Invalid game. Use memory, cipher, expedition, or raid."))
        aliases = {"easy": "initiate", "medium": "adept", "hard": "expert"}
        tier = aliases.get(tier, tier)
        if tier not in {"initiate", "adept", "expert", "master", "nightmare", "impossible"}:
            return await ctx.send(ui_text(language, "Invalid difficulty. Use initiate, adept, expert, master, nightmare or impossible."))

        from museum.arcade_session import QUESTION_TYPE_CATALOG, build_session
        from museum.build_i18n import build_text
        game_id = {"memory": "paradox", "expedition": "fracture"}.get(key, key)
        session = build_session(
            game_id,
            tier,
            f"admin-preview-{secrets.token_hex(12)}",
        )
        encounter = session.current
        if encounter is None:
            return await ctx.send(ui_text(language, "The generated Arcade preview is empty."))

        def compact(value, limit=1000):
            text = str(value or "")
            return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"

        display_game = _activity_label(language, key)
        display_tier = ui_text(language, tier.title())
        embed = discord.Embed(
            title=ui_text(
                language, "Preview · {game} · {difficulty}"
            ).format(game=display_game, difficulty=display_tier),
            description=compact(build_text(language, encounter.prompt), 4096),
            color=discord.Color.from_rgb(85, 200, 232),
        )

        first_line = encounter.metadata.get("required_first_line") or encounter.answer
        proof_required = bool(encounter.metadata.get("requires_explanation"))
        proof_min = encounter.metadata.get("minimum_explanation_words")
        proof_max = encounter.metadata.get("max_explanation_words")
        question_type = encounter.metadata.get("question_type", "logical_reasoning")
        type_label = ui_text(
            language,
            QUESTION_TYPE_CATALOG.get(question_type, {"label": str(question_type)})["label"],
        )
        supporting_types = [
            ui_text(language, QUESTION_TYPE_CATALOG[item]["label"])
            for item in encounter.metadata.get("question_type_tags", ())
            if item in QUESTION_TYPE_CATALOG and item != question_type
        ]
        rubric = [
            ui_text(language, "Question type: {type_label}").format(type_label=type_label),
            ui_text(language, "Supporting skills: {skills}").format(
                skills=", ".join(supporting_types) or "—"
            ),
            ui_text(language, "Expected first line: {answer}").format(
                answer=compact(first_line, 300)
            ),
            ui_text(language, "Proof required: {required}").format(
                required=ui_text(language, "Yes" if proof_required else "No")
            ),
        ]
        if proof_min is not None:
            rubric.append(ui_text(
                language,
                "Proof length: {minimum}–{maximum} (certificate lines excluded)",
            ).format(
                minimum=proof_min,
                maximum=proof_max or ui_text(language, "unlimited"),
            ))
        if tier == "impossible":
            rubric.append(ui_text(
                language, "Proof contract: v{version}"
            ).format(version=session.answer_contract_version))
        if key == "fracture":
            evidence = encounter.metadata.get("required_evidence", ())
            if evidence:
                rubric.append(ui_text(
                    language,
                    "Required numeric evidence: load {load} · global {global_load} · local BUS CAP {bus_cap}",
                ).format(load=evidence[0], global_load=evidence[1], bus_cap=evidence[2]))
            rubric.append(ui_text(
                language, "Link count: {count}"
            ).format(count=len(encounter.metadata.get("loads", ()))))
        elif key == "cipher":
            rubric.append(ui_text(
                language, "Key: {key} · Caesar shift: {shift}"
            ).format(
                key=encounter.metadata.get("key"),
                shift=encounter.metadata.get("caesar_shift"),
            ))
            rubric.append(ui_text(
                language, "Intermediate: {intermediate}"
            ).format(intermediate=encounter.metadata.get("intermediate")))
        elif key == "raid":
            solution = encounter.metadata.get("solution", {})
            doctrine = " · ".join(
                f"{intent} → {solution.get(intent, '?')}"
                for intent in ("CHARGE", "GUARD", "CHANNEL")
            )
            rubric.append(ui_text(
                language, "Doctrine map: {doctrine}"
            ).format(doctrine=doctrine))
            if encounter.metadata.get("encoded_protocol") is not None:
                rubric.append(ui_text(
                    language, "Encoded protocol: {protocol}"
                ).format(protocol=encounter.metadata["encoded_protocol"]))
        elif key == "memory":
            rubric.append(ui_text(
                language, "Verified causal path: {path}"
            ).format(
                path=" > ".join(encounter.metadata.get("proof_path", ())) or ui_text(language, "see prompt")
            ))

        embed.add_field(
            name=ui_text(language, "Answer contract / scoring rubric"),
            value=compact("\n".join(rubric), 1024),
            inline=False,
        )
        embed.add_field(
            name=ui_text(language, "Generator explanation"),
            value=compact(build_text(language, encounter.explanation), 1024),
            inline=False,
        )
        embed.set_footer(
            text=ui_text(
                language,
                "Live Arcade generator · Preview only · no attempt, AP, Coins or player data changed.",
            )
        )
        await ctx.send(embed=embed)

    @activities.command(name="exchange", aliases=["exch"], description="Exchange spendable AP for limited weekly resources")
    async def activities_exchange(self, ctx, resource: str, amount: int = 1, *, target: str = ""):
        """Exchange AP for resources; fragments are targeted to one collection entry."""
        game = self._game()
        if game is None:
            return await ctx.send(ui_text(await self._language(ctx.author.id), "The Museum systems are still loading. Please try again."))
        language = await self._language(ctx.author.id)
        aliases = {
            "coin": "coins", "coins": "coins",
            "fragment": "fragments", "fragments": "fragments", "frag": "fragments",
            "shard": "shards", "shards": "shards",
            "geode": "rough", "rough": "rough", "rough_geode": "rough",
            "astral": "astral", "astral_geode": "astral",
            "mythic": "mythic_fragments", "mythic_fragment": "mythic_fragments", "mythic_fragments": "mythic_fragments",
        }
        resource_key = aliases.get(str(resource or "").strip().lower(), "")
        if resource_key not in {"coins", "fragments", "shards", "rough", "astral", "mythic_fragments"}:
            return await ctx.send(ui_text(language, "Choose coins, fragments, shards, rough, astral or mythic."))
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
                "mythic_fragments": "Mythic Fragments",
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
            return await ctx.send(ui_text(await self._language(ctx.author.id), "The Museum systems are still loading. Please try again."))
        language = await self._language(ctx.author.id)
        _, player = await self._load_player(ctx.author.id)
        view = CosmeticShopView(
            self, ctx.author.id, language,
            player=player, phone_mode=is_phone_mode(player),
        )
        if getattr(ctx, "interaction", None) is not None:
            message = await ctx.send(embed=view.build_embed(), view=view, ephemeral=True)
        else:
            try:
                message = await ctx.author.send(embed=view.build_embed(), view=view)
                await ctx.send(ui_text(
                    language,
                    "The private cosmetic shop was sent to your DMs.",
                ), delete_after=10)
            except discord.Forbidden:
                return await ctx.send(ui_text(
                    language,
                    "Open the cosmetic shop with the slash command so your balance and collection stay private.",
                ))
        view.message = message

    @activities.command(name="cosmetic_buy", description="Purchase an Astral Arcade cosmetic")
    async def activities_cosmetic_buy(self, ctx, item_id: str):
        game = self._game()
        if game is None:
            return await ctx.send(ui_text(await self._language(ctx.author.id), "The Museum systems are still loading. Please try again."))
        language = await self._language(ctx.author.id)
        item_id = str(item_id or "").strip().lower()
        async with game._user_lock(ctx.author.id):
            data = await asyncio.to_thread(game._load_saves)
            player = game._get_player(str(ctx.author.id), data)
            result = purchase_cosmetic(player, item_id, _week())
            if result.get("ok"):
                await game._save_data(data)
        if not result.get("ok"):
            reason = result.get("reason")
            if reason == "already_owned":
                return await ctx.send(ui_text(language, "You already own this cosmetic."))
            if reason == "insufficient_ap":
                return await ctx.send(_tr(
                    language, "Not enough spendable AP: need {cost}, have {balance}. Lifetime AP is leaderboard-only.",
                    cost=result.get("cost"), balance=result.get("balance"),
                ))
            if reason == "season_rank_required":
                return await ctx.send(_tr(
                    language, "This seasonal cosmetic requires {required} Season Score. Your current score is {score}.",
                    required=result.get("required"), score=result.get("score"),
                ))
            return await ctx.send(ui_text(language, "Unknown cosmetic item. Check a arcade cosmetics."))
        await ctx.send(_tr(
            language, "Purchased {item} for {cost} AP. Spendable AP: {balance}.",
            item=ui_text(language, result["name"]), cost=result["cost"], balance=result["balance"],
        ))

    @activities.command(name="cosmetic_equip", description="Equip an owned AP frame, badge or title")
    async def activities_cosmetic_equip(self, ctx, item_id: str):
        game = self._game()
        if game is None:
            return await ctx.send(ui_text(await self._language(ctx.author.id), "The Museum systems are still loading. Please try again."))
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
            return await ctx.send(ui_text(language, "Unknown cosmetic item. Check a arcade cosmetics."))
        await ctx.send(_tr(
            language, "Equipped {item}. Open a profile to preview your cosmetic identity.",
            item=ui_text(language, result["name"]),
        ))

    @activities.command(name="cosmetic_unequip", description="Unequip an AP frame, badge or cosmetic title")
    async def activities_cosmetic_unequip(self, ctx, kind: str):
        game = self._game()
        if game is None:
            return await ctx.send(ui_text(await self._language(ctx.author.id), "The Museum systems are still loading. Please try again."))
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
            return await ctx.send(ui_text(await self._language(ctx.author.id), "The Museum systems are still loading. Please try again."))
        language = await self._language(ctx.author.id)
        if str(action).strip().lower() == "top":
            data = await asyncio.to_thread(game._load_saves)
            season_id = season_for_week(_week())
            rows = []
            for uid, player in data.items():
                if str(uid).startswith("_") or not isinstance(player, dict):
                    continue
                season_record = player.get("astral_activity_season")
                if isinstance(season_record, dict) and season_record.get("season") == season_id:
                    score = max(0, int(season_record.get("points", 0) or 0))
                    if score:
                        rows.append((score, str(uid)))
            rows.sort(reverse=True)
            lines = [f"**{rank}.** <@{uid}> — **{score:,} Season Score**"
                     for rank, (score, uid) in enumerate(rows[:10], 1)]
            embed = discord.Embed(
                title=ui_text(language, "✦ ASTRAL ARCADE · SEASON RANKING"),
                description=(f"**{season_id}**\n\n" + "\n".join(lines)
                             if lines else f"**{season_id}**\n\nNo ranked runs yet."),
                color=discord.Color.from_rgb(35, 29, 69),
            )
            return await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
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
            await self._sync_roles_for_user(ctx.author.id)
            lines = [f"• {ui_text(language, item['value'])} — {item['points']} {ui_text(language, 'Season Score milestone')} ({item.get('season', 'Season')})" for item in rewards]
            return await ctx.send(_tr(language, "Season rewards claimed for {season}:\n{rewards}", season=season_id, rewards="\n".join(lines)))
        claimed = set(season.get("claimed") or [])
        lines = []
        for milestone in SEASON_MILESTONES:
            done = milestone["id"] in claimed
            ready = points >= milestone["points"] and not done
            status = ui_text(language, "CLAIMED") if done else (ui_text(language, "READY TO CLAIM") if ready else ui_text(language, "LOCKED"))
            lines.append(f"• **{milestone['points']} Season Score** — {ui_text(language, milestone['value'])} ({ui_text(language, milestone['kind'])}) · {status}")
        embed = discord.Embed(
            title=ui_text(language, "✦ ASTRAL ARCADE SEASON"),
            description=_tr(language, "Season {season} · Season Score: {points} · AP earned: {ap_earned}.\n\n{rewards}\n\nUse a arcade season claim to collect reached milestones. Use a arcade season top to view the ranking.", season=season_id, points=points, ap_earned=int(season.get("ap_earned", 0) or 0), rewards="\n".join(lines)),
            color=discord.Color.from_rgb(35, 29, 69),
        )
        await ctx.send(embed=embed)

    @activities.command(name="history", description="View recent Astral Arcade exchanges and purchases")
    async def activities_history(self, ctx):
        game = self._game()
        if game is None:
            return await ctx.send(ui_text(await self._language(ctx.author.id), "The Museum systems are still loading. Please try again."))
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
            return await ctx.send(ui_text(await self._language(ctx.author.id), "The Museum systems are still loading. Please try again."))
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
        language = await self._language(ctx.author.id)
        lines = [f"**{i}.** <@{uid}> — **{score:,} AP**" for i, (score, uid) in enumerate(rows[:10], 1)]
        embed = discord.Embed(
            title=ui_text(language, "✦ Astral Activities — Weekly Constellation"),
            description="\n".join(lines) if lines else ui_text(language, "No scores this week yet. Be the first explorer!"),
            color=discord.Color.blurple(),
        )
        await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @activities.command(name="top", description="View the Astral Activities leaderboard")
    async def activities_top(self, ctx):
        import asyncio
        game = self._game()
        if game is None:
            return await ctx.send(ui_text(await self._language(ctx.author.id), "The Museum systems are still loading. Please try again."))
        data = await asyncio.to_thread(game._load_saves)
        rows = []
        for uid, player in data.items():
            if str(uid).startswith("_") or not isinstance(player, dict):
                continue
            total = int(player.get("astral_activity_points", 0))
            if total > 0:
                rows.append((total, str(uid)))
        rows.sort(reverse=True)
        language = await self._language(ctx.author.id)
        lines = [f"**{i}.** <@{uid}> — **{score:,} AP**" for i, (score, uid) in enumerate(rows[:10], 1)]
        embed = discord.Embed(
            title=ui_text(language, "✦ Astral Activities — Hall of Explorers"),
            description="\n".join(lines) if lines else ui_text(language, "No scores yet. Be the first explorer!"),
            color=discord.Color.blurple(),
        )
        await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())


async def setup(bot):
    await bot.add_cog(AstralActivities(bot))
