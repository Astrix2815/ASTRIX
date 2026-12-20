"""Confidence-scored offline language understanding for ASTRIX.

The parser is intentionally deterministic and dependency-free. It combines
conservative phrase matching, repository-backed entity aliases, typo handling,
and short-context reference resolution. It does not pretend to be an LLM.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from difflib import SequenceMatcher
import re
from typing import Iterable


@dataclass(frozen=True)
class Understanding:
    normalized: str
    query_text: str
    intents: tuple[str, ...]
    confidence: float
    game: str | None = None
    character: str | None = None
    item: str | None = None
    is_follow_up: bool = False
    corrected_terms: tuple[str, ...] = ()
    ambiguous_entity: bool = False
    entity_confidence: float = 0.0
    requires_clarification: bool = False
    candidate_games: tuple[str, ...] = ()
    ambiguous_character: str | None = None
    explicit_game: bool = False


_GAME_ALIASES = {
    "hsr": ("honkai: star rail", "honkai star rail", "star rail", "starrail", "hsr"),
    "genshin": ("genshin impact", "genshin"),
    "wuwa": ("wuthering waves", "wuthering", "wuwa"),
    "zzz": ("zenless zone zero", "zenless zone", "zenless", "zzz"),
    "endfield": ("arknights: endfield", "arknights endfield", "endfield"),
}

_INTENT_PHRASES = {
    "help": ("what can you do", "what do you do", "help me", "help", "commands", "lệnh", "giúp", "trợ giúp", "使い方", "怎么用", "사용법", "मदद"),
    "geode": ("geode", "geode stone", "primordial relic core", "astral geode", "rough geode", "crack", "đập đá", "mở đá", "晶石", "クラック", "균열"),
    "pull": ("supply crate", "pull", "summon", "gacha", "pity", "soft pity", "hard pity", "quay", "抽卡", "뽑기", "ガチャ"),
    "ability": ("passive", "ability", "skill", "what does", "what can", "special effect", "nội tại", "kỹ năng", "năng lực", "tác dụng", "キャラクターの能力"),
    "build": ("build", "best build", "team comp", "team composition", "artifact", "relic", "light cone", "lightcone", "w-engine", "weapon guide", "echo", "trang bị", "vũ khí", "vu khi", "đội hình", "di vật", "equipo", "composición de equipo", "artefactos", "arma", "équipe", "composition d'équipe", "artefacts", "arme", "teamzusammenstellung", "artefakte", "waffe", "配装", "ビルド", "빌드"),
    "roster": ("character list", "list characters", "character roster", "roster", "how many characters", "danh sách nhân vật", "có những nhân vật", "キャラクター一覧", "角色列表", "캐릭터 목록"),
    "character": ("character", "characters", "this character", "that character", "talk about this character", "nhân vật", "nhan vat", "キャラクターについて", "角色", "캐릭터"),
    "design": ("design", "visual design", "appearance", "outfit", "costume", "visuals", "look", "thiết kế", "thiet ke", "tạo hình", "tao hinh", "ngoại hình", "diseño", "apariencia", "atuendo", "vestuario", "apparence", "tenue", "visuel", "aussehen", "kleidung", "erscheinungsbild", "外見", "デザイン", "设计", "디자인", "डिज़ाइन", "डिजाइन"),
    "personality": ("personality", "character traits", "temperament", "tính cách", "tinh cach", "personalidad", "carácter", "caracter", "personnalité", "caractère", "charakter", "persönlichkeit", "性格", "个性", "성격", "व्यक्तित्व"),
    "story": ("story", "lore", "backstory", "plot", "cốt truyện", "cot truyen", "lore nhân vật", "historia", "trasfondo", "histoire", "passé", "hintergrundgeschichte", "geschichte", "物語", "剧情", "스토리", "कहानी"),
    "gameplay": ("gameplay", "playstyle", "play style", "combat", "cách chơi", "cach choi", "lối chơi", "loi choi", "jugabilidad", "estilo de juego", "combate", "style de jeu", "kampf", "spielweise", "戦闘", "玩法", "플레이 스타일", "गेमप्ले", "खेलने का तरीका"),
    "voice": ("voice", "voice acting", "voice actor", "voicelines", "voice lines", "vocal performance", "lồng tiếng", "giọng nói", "giọng nhân vật", "voz", "actuación de voz", "doublage", "voix", "synchronisation", "stimme", "synchronsprecher", "配音", "声優", "ボイス", "성우", "목소리", "आवाज़", "आवाज"),
    "daily": ("daily", "daily reward", "daily quest", "quest", "nhiệm vụ", "điểm danh", "hằng ngày", "hàng ngày"),
    "expedition": ("expedition", "excavation", "dig", "cooldown", "recovery", "thám hiểm", "đào", "hồi phục"),
    "currency": ("astral shard", "astral shards", "shard", "shards", "coin balance", "currency", "tiền tệ", "số dư", "mảnh thiên"),
    "shop": ("shop", "store", "pass", "buff", "consumable", "cửa hàng", "mua vật phẩm"),
    "team": ("team", "team slot", "lineup", "đội hình", "synergy", "đồng đội", "combination"),
    "unlock": ("unlock", "collection", "restoration", "fragment progress", "mở khóa", "sưu tập", "bộ sưu tập", "復元", "收藏"),
    "index": ("index", "codex", "catalog", "database", "danh mục", "tra cứu", "図鑑"),
    "profile": ("profile", "curator profile", "player profile", "hồ sơ", "thông tin người chơi"),
    "phone": ("phone mode", "mobile mode", "phone", "mobile", "điện thoại", "スマホ"),
    "live": ("current banner", "current banners", "banner now", "banner hiện tại", "latest patch", "patch notes", "tier list", "current meta", "meta hiện tại", "event schedule", "lịch event", "lịch sự kiện"),
    "achievement": ("achievement", "achievements", "milestone", "thành tựu", "danh hiệu"),
    "social_greet": ("hello", "hi", "hey", "yo", "chào", "xin chào", "こんにちは", "你好", "안녕", "नमस्ते"),
    "social_thanks": ("thanks", "thank you", "thx", "ty", "cảm ơn", "cam on", "ありがとう", "谢谢", "고마워"),
    "social_bye": ("bye", "goodbye", "see you", "tạm biệt", "hẹn gặp lại", "またね", "再见", "잘 가"),
}

_FOLLOW_UP_PHRASES = (
    "what about", "how about", "and what about", "that one", "this one",
    "this weapon", "this item", "this character", "their", "her", "his",
    "them", "it", "that", "this", "they",
    "cái đó", "cái này", "này", "vũ khí này", "vật phẩm này",
    "nhân vật này", "nó", "nhân vật đó", "còn cái", "còn về", "vậy còn",
    "thế còn", "tiếp theo", "còn nó", "その", "それ", "この", "この武器",
    "那个", "这个", "它", "그거", "이 무기", "그 캐릭터", "이 캐릭터",
)

_INTENT_ANCHORS = {
    "help": "help",
    "geode": "geode",
    "pull": "pull",
    "ability": "passive",
    "build": "build",
    "roster": "roster",
    "character": "character",
    "design": "design",
    "personality": "personality",
    "story": "story",
    "gameplay": "gameplay",
    "voice": "voice",
    "daily": "daily",
    "expedition": "expedition",
    "currency": "astral shards",
    "shop": "shop",
    "team": "team",
    "unlock": "unlock",
    "index": "index",
    "profile": "profile",
    "phone": "phone mode",
    "live": "current banner",
    "achievement": "achievement",
}

_ITEM_ALIASES = {
    "rough": ("rough geode", "rough geode stone", "đá rough"),
    "astral": ("astral geode", "astral geode stone", "đá astral"),
    "primordial": ("primordial", "primordial relic core", "relic core", "lõi primordial"),
}


@lru_cache(maxsize=4096)
def _compile_phrase_pattern(phrase: str) -> re.Pattern[str]:
    """Cache fixed word-boundary regexes used by the offline NLU parser."""
    return re.compile(
        r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])"
    )


def _has_phrase(text: str, phrase: str) -> bool:
    phrase = phrase.casefold().strip()
    if not phrase:
        return False
    if phrase.isascii() and all(char.isalnum() or char.isspace() or char in "-:'" for char in phrase):
        return bool(_compile_phrase_pattern(phrase).search(text))
    return phrase in text


def _match_intents(text: str) -> tuple[tuple[str, ...], float]:
    scores: dict[str, float] = {}
    for intent, phrases in _INTENT_PHRASES.items():
        best = 0.0
        hits = 0
        for phrase in phrases:
            if _has_phrase(text, phrase):
                hits += 1
                # Longer phrases are more discriminative than one-word triggers.
                best = max(best, min(0.99, 0.68 + 0.055 * min(len(phrase.split()), 5)))
        if hits:
            scores[intent] = min(1.0, best + 0.035 * (hits - 1))
    ordered = tuple(sorted(scores, key=lambda key: scores[key], reverse=True))
    return ordered, (scores[ordered[0]] if ordered else 0.0)


def _resolve_game(text: str) -> str | None:
    for game, aliases in _GAME_ALIASES.items():
        if any(_has_phrase(text, alias) for alias in aliases):
            return game
    return None


@lru_cache(maxsize=1)
def _known_characters() -> list[tuple[str, str | None]]:
    found: dict[tuple[str, str | None], None] = {}
    try:
        from museum.build_guides import GUIDE_ROSTERS
        for game_code, names in GUIDE_ROSTERS.items():
            mapped_game = {
                "HSR": "hsr", "GI": "genshin", "WUWA": "wuwa",
                "ZZZ": "zzz", "AE": "endfield",
            }.get(str(game_code).upper())
            for name in names:
                if isinstance(name, str) and name.strip():
                    found[(name.strip(), mapped_game)] = None
    except (ImportError, AttributeError, TypeError):
        pass
    try:
        from museum.abilities import DISPLAY_NAMES
        roster_owners: dict[str, set[str]] = {}
        for roster_name, roster_game in found:
            if roster_game:
                roster_owners.setdefault(roster_name.casefold(), set()).add(roster_game)
        for name in DISPLAY_NAMES.values():
            if isinstance(name, str) and name.strip():
                owners = roster_owners.get(name.strip().casefold(), set())
                if len(owners) == 1:
                    found[(name.strip(), next(iter(owners)))] = None
                else:
                    found[(name.strip(), None)] = None
    except (ImportError, AttributeError, TypeError):
        pass
    return sorted(found, key=lambda pair: len(pair[0]), reverse=True)


def _resolve_character(
    text: str, game: str | None
) -> tuple[str | None, str | None, bool, tuple[str, ...], str | None]:
    matches: list[tuple[str, str | None]] = []
    for name, source_game in _known_characters():
        if source_game and game and source_game != game:
            continue
        if _has_phrase(text, name.casefold()):
            matches.append((name, source_game))

    if matches:
        if game:
            game_matches = [item for item in matches if item[1] == game]
            conflicting_matches = [item for item in matches if item[1] and item[1] != game]
            if game_matches:
                matches = game_matches
            elif conflicting_matches:
                candidate_games = tuple(sorted({
                    source_game for _, source_game in conflicting_matches if source_game
                }))
                names = {name for name, _ in conflicting_matches}
                return None, game, True, candidate_games, next(iter(names)) if len(names) == 1 else None
        longest = len(matches[0][0])
        best = [item for item in matches if len(item[0]) == longest]
        names = {name.casefold() for name, _ in best}
        if len(names) == 1:
            name = best[0][0]
            source_games = {source_game for _, source_game in best if source_game}
            if game:
                return name, game, False, (), None
            if len(source_games) == 1:
                return name, next(iter(source_games)), False, (), None
            if not source_games:
                return name, None, False, (), None
        # A same-name character appearing in multiple game rosters is ambiguous.
        candidate_games = tuple(sorted({
            source_game for _, source_game in best if source_game
        }))
        return None, game, True, candidate_games, best[0][0] if len(names) == 1 else None

    # Fuzzy recovery is limited to known single-token character names and a
    # high similarity threshold. It must never rewrite ordinary prose.
    tokens = re.findall(r"[a-z][a-z0-9'-]{4,}", text)
    known: dict[str, tuple[str, str | None]] = {}
    for name, source_game in _known_characters():
        if " " not in name and "-" not in name:
            if not source_game or not game or source_game == game:
                known[name.casefold()] = (name, source_game)
    best_candidate = None
    best_score = 0.0
    second_score = 0.0
    for token in tokens:
        for alias, value in known.items():
            score = SequenceMatcher(None, token, alias).ratio()
            if score > best_score:
                second_score = best_score
                best_score = score
                best_candidate = value
            elif score > second_score:
                second_score = score
    if best_candidate and best_score >= 0.84 and best_score - second_score >= 0.035:
        name, source_game = best_candidate
        return name, (source_game or game), False, (), None
    return None, game, False, (), None


def _resolve_item(text: str) -> str | None:
    for key, aliases in _ITEM_ALIASES.items():
        if any(_has_phrase(text, alias) for alias in aliases):
            return key
    try:
        from museum.config import GEODE_STONES, SHOP_ITEMS
        for key, stone in GEODE_STONES.items():
            name = str(stone.get("name", "")).casefold()
            if name and _has_phrase(text, name):
                return key
        # Shop entities use a namespace so they cannot be confused with Geodes.
        # Prefer descriptive multi-word names; short generic IDs are too noisy.
        for key, item in SHOP_ITEMS.items():
            aliases = (str(key).replace("_", " ").casefold(),
                       str(item.get("name", "")).casefold())
            if any(len(alias) >= 5 and _has_phrase(text, alias) for alias in aliases if alias):
                return f"shop:{key}"
    except (ImportError, AttributeError, TypeError):
        pass
    return None


def _is_follow_up(text: str, has_previous: bool) -> bool:
    if not has_previous:
        return False
    if any(_has_phrase(text, phrase) for phrase in _FOLLOW_UP_PHRASES):
        return True
    # Very short fragments ("price?", "and pity?") are common in chat.
    return len(re.findall(r"\w+", text)) <= 3


def _previous_focus(previous_text: str, language: str) -> Understanding:
    """Parse the prior user turn without recursively carrying older context."""
    return understand_message(previous_text, language, previous_text=None, channel_game=None)


def find_previous_context(history: Iterable, language: str = "en", channel_game: str | None = None) -> str | None:
    """Find the newest useful topic while preserving a character's concrete identity.

    A generic message such as "I want to talk about this character" is a valid
    topic, but should not hide a character name mentioned one or two turns earlier.
    Social filler is skipped and only the bounded recent tail is inspected.
    """
    character_topic = None
    for entry in reversed(list(history)[-8:]):
        prior_text = entry[1] if isinstance(entry, (tuple, list)) and len(entry) > 1 else str(entry or "")
        if not prior_text:
            continue
        prior = understand_message(prior_text, language, channel_game=channel_game)
        if character_topic is not None:
            if prior.character:
                return prior_text
            # Once a generic character thread is found, do not fall back to an
            # unrelated older topic (e.g. a Geode discussion).
            continue
        domain_intents = set(prior.intents) - {
            "social_greet", "social_thanks", "social_bye"
        }
        if prior.character or prior.item:
            return prior_text
        if "character" in domain_intents:
            character_topic = prior_text
            continue
        if domain_intents:
            return prior_text
    return character_topic

def understand_message(
    text: str,
    language: str = "en",
    previous_text: str | None = None,
    channel_game: str | None = None,
) -> Understanding:
    """Parse intents and repository entities, optionally resolving a short follow-up."""
    from museum.community_nlu import normalize_message

    normalized = normalize_message(str(text or ""), language)
    intents, confidence = _match_intents(normalized)
    game = _resolve_game(normalized) or channel_game
    character, game, ambiguous, candidate_games, ambiguous_character = _resolve_character(
        normalized, game
    )
    item = _resolve_item(normalized)
    explicit_game = _resolve_game(normalized)
    follow_up = _is_follow_up(str(text or ""), bool(previous_text))
    # A short game-name answer may resolve a pending same-name character
    # clarification; it is not a new topic in that specific state.
    resolves_pending_game = False
    if follow_up and explicit_game and previous_text:
        prior_for_resolution = _previous_focus(previous_text, language)
        resolves_pending_game = bool(
            prior_for_resolution.ambiguous_entity
            and prior_for_resolution.ambiguous_character
            and explicit_game in prior_for_resolution.candidate_games
        )
    # A short but complete new request (e.g. "Build Kafka") starts a new
    # topic; do not attach entities from an unrelated previous turn.
    if (
        follow_up
        and not resolves_pending_game
        and len(re.findall(r"\w+", str(text or ""))) <= 3
        and (character is not None or item is not None or explicit_game is not None)
    ):
        follow_up = False
    corrected: list[str] = []
    query_text = normalized

    if follow_up and previous_text:
        prior = _previous_focus(previous_text, language)
        # Never mix entities from two different topics. A newly named
        # character/item takes precedence over entities from the prior turn.
        if character is None and item is None:
            # Preserve uncertainty when the previous turn named multiple entities.
            if prior.ambiguous_entity:
                # A short game-name reply resolves an earlier same-name
                # character ambiguity when it selects one of the known games.
                if (
                    explicit_game
                    and prior.ambiguous_character
                    and explicit_game in prior.candidate_games
                ):
                    character = prior.ambiguous_character
                    game = explicit_game
                    ambiguous = False
                    corrected.append(character)
                    query_text += " " + character
                else:
                    ambiguous = True
            if prior.character:
                character = prior.character
                query_text += " " + prior.character
                corrected.append(prior.character)
            if prior.item:
                item = prior.item
                if prior.item.startswith("shop:"):
                    query_text += " " + prior.item.split(":", 1)[1]
                else:
                    query_text += " " + prior.item + " geode"
                corrected.append(prior.item)
        if game is None and prior.game:
            game = prior.game
        if not intents and prior.intents:
            intents = prior.intents[:1]
            anchor = _INTENT_ANCHORS.get(intents[0])
            if anchor:
                query_text += " " + anchor

    if character and not _has_phrase(query_text, character.casefold()):
        query_text += " " + character
    if item:
        item_token = item.split(":", 1)[1] if item.startswith("shop:") else item
        if not _has_phrase(query_text, item_token):
            query_text += " " + item_token
    # Confidence is deliberately split: intent confidence does not imply that
    # an entity was identified. Channel context is weaker than an explicit name.
    if ambiguous:
        entity_confidence = 0.25
    elif character:
        entity_confidence = 0.98 if _has_phrase(normalized, character.casefold()) else 0.86
    elif item:
        entity_confidence = 0.96
    elif explicit_game:
        entity_confidence = 0.98
    elif game:
        entity_confidence = 0.65
    else:
        entity_confidence = 0.0
    # Keep the channel's game as context only; explicit game names always win.
    return Understanding(
        normalized=normalized,
        query_text=re.sub(r"\s+", " ", query_text).strip(),
        intents=tuple(intents),
        confidence=confidence,
        game=game,
        character=character,
        item=item,
        is_follow_up=follow_up,
        corrected_terms=tuple(corrected),
        ambiguous_entity=ambiguous,
        entity_confidence=entity_confidence,
        requires_clarification=ambiguous,
        candidate_games=candidate_games,
        ambiguous_character=ambiguous_character,
        explicit_game=bool(explicit_game),
    )
