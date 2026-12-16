"""Low-resource lexical retrieval over authoritative ASTRIX repository data.

This is the first RAG retrieval layer: source-backed documents, Unicode-aware
BM25 ranking, exact phrase boosts and metadata filtering. It has no external
service, embedding model, database migration or runtime model download.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import math
import re
import unicodedata
from functools import lru_cache
from typing import Iterable, Mapping

from museum.community_nlu import detect_language, normalize_message

_SUPPORTED_RETRIEVAL_LOCALES = ("en", "vi", "ja", "zh-CN", "ko", "hi", "es", "fr", "de")

# Conservative concept normalization bridges common factual intents across
# supported languages. These are query expansions, not translations of facts.
_CONCEPT_ALIASES = {
    "price": {
        "price", "cost", "costs", "precio", "cuesta", "prix", "combien",
        "preis", "kostet", "gia", "giá", "いくら", "値段", "価格", "价格",
        "多少钱", "가격", "얼마", "कीमत", "कितना",
    },
    "probability": {
        "probability", "chance", "odds", "rate", "probabilidad", "probabilité",
        "wahrscheinlichkeit", "確率", "概率", "확률", "संभावना", "ti le",
    },
    "character": {
        "character", "characters", "personaje", "personnage", "charakter",
        "キャラ", "キャラクター", "角色", "캐릭터", "किरदार", "nhan vat",
    },
    "effect": {
        "effect", "effects", "does", "function", "funciona", "fonctionne",
        "wirkt", "効果", "作用", "效果", "효과", "ताकत", "tac dung",
    },
}
_CONCEPT_LOOKUP = {
    alias: concept for concept, aliases in _CONCEPT_ALIASES.items()
    for alias in aliases
}


@dataclass(frozen=True)
class KnowledgeDocument:
    id: str
    title: str
    content: str
    source: str
    kind: str
    game: str | None = None
    aliases: tuple[str, ...] = ()
    updated_at: str | None = None


@lru_cache(maxsize=4096)
def _normalization_views(value: str, language: str) -> tuple[str, ...]:
    """Memoize the multilingual normalization views shared by token and phrase search."""
    raw = unicodedata.normalize("NFKC", str(value or "")).casefold()
    detected = detect_language(raw, fallback=language)
    locales = tuple(dict.fromkeys((detected, language, *_SUPPORTED_RETRIEVAL_LOCALES)))
    return tuple(normalize_message(raw, locale).casefold() for locale in locales)


def _tokens_uncached(value: str, language: str = "en") -> list[str]:
    """Tokenize mixed-language input without assuming the UI locale is its language.

    Merge bounded normalization views for the detected language, saved UI locale
    and supported locales. Deduplication prevents aliases from inflating BM25
    term frequency when a player code-switches within one short query.
    """
    raw = unicodedata.normalize("NFKC", str(value or "")).casefold()
    stop_words = {
        "what", "is", "are", "the", "a", "an", "my", "your", "i", "you",
        "how", "do", "does", "can", "could", "would", "should", "please",
        "tell", "me", "about", "and", "or", "of", "to", "for", "in", "on",
        "cua", "la", "gi", "nao", "bao", "nhieu", "nhu", "the", "ve",
        "que", "como", "cuando", "donde", "por", "para", "con", "una",
        "un", "les", "des", "est", "sont", "pour", "avec", "comment",
        "was", "wie", "und", "der", "die", "das", "mit", "ein", "eine",
    }
    result: list[str] = []
    seen: set[str] = set()
    for normalized in _normalization_views(raw, language):
        tokens = re.findall(r"[^\W_]+", normalized, flags=re.UNICODE)
        for token in tokens:
            if len(token) > 1 and token not in stop_words and token not in seen:
                seen.add(token)
                result.append(token)
            # Preserve character-level retrieval for scripts that commonly omit
            # spaces between words (Japanese/Chinese); short runs stay bounded.
            if re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", token):
                for index in range(max(0, len(token) - 1)):
                    gram = token[index:index + 2]
                    if gram not in seen:
                        seen.add(gram)
                        result.append(gram)
    # Add one canonical concept token when a clear cross-language alias occurs.
    # Expansion is deduplicated and does not replace the user's original terms.
    for token in tuple(result):
        concept = _CONCEPT_LOOKUP.get(token)
        if concept and concept not in seen:
            seen.add(concept)
            result.append(concept)
    return result


@lru_cache(maxsize=4096)
def _token_cache(value: str, language: str) -> tuple[str, ...]:
    """Cache immutable query tokens for repeated short community questions."""
    return tuple(_tokens_uncached(value, language))


def _tokens(value: str, language: str = "en") -> list[str]:
    """Return a fresh list backed by a bounded immutable token cache."""
    return list(_token_cache(str(value or ""), language))


def build_knowledge_corpus(
    command_catalog: Iterable[Mapping[str, str]] = (),
) -> tuple[KnowledgeDocument, ...]:
    """Build a small source registry from live repository-owned configuration."""
    from museum.config import (
        ACHIEVEMENTS,
        DAILY_QUESTS,
        GEODE_STONES,
        PULL_CONFIG,
        SHARD_CURRENCY,
        SHOP_ITEMS,
        TIER_CONFIG,
    )
    from museum.build_guides import GAME_GUIDE_SOURCES, GUIDE_ROSTERS

    docs: list[KnowledgeDocument] = []
    docs.append(KnowledgeDocument(
        id="astrix:pull-system",
        title="ASTRIX Supply Crate pull system",
        content=(
            "Supply Crates use Coins or Astral Shards. "
            + " ".join(
                f"{currency}: single {rules['single']}, ten-pull {rules['ten']}, "
                f"fifty-pull {rules['fifty']}; tier weights "
                + ", ".join(f"{tier} {weight}%" for tier, weight in rules["tier_weights"].items())
                + "; pity caps "
                + ", ".join(f"{tier} {cap}" for tier, cap in rules["pity_caps"].items())
                + (f"; soft pity {rules['soft_pity']}" if rules.get("soft_pity") else "")
                for currency, rules in PULL_CONFIG.items()
            )
        ),
        source="museum/config.py:PULL_CONFIG",
        kind="game_rule",
        aliases=("pull", "supply crate", "gacha", "summon", "quay", "抽卡", "뽑기"),
    ))
    docs.append(KnowledgeDocument(
        id="astrix:rarity-tiers",
        title="ASTRIX rarity tiers",
        content="Rarity tiers: " + "; ".join(
            f"{name}: weight {value['weight']}%, value bonus {value['value_bonus']}"
            for name, value in TIER_CONFIG.items()
        ),
        source="museum/config.py:TIER_CONFIG",
        kind="game_rule",
        aliases=("rarity", "tier", "common", "rare", "epic", "legendary", "mythic", "độ hiếm"),
    ))
    docs.append(KnowledgeDocument(
        id="astrix:astral-shards",
        title="Astral Shards",
        content=(
            f"Astral Shards: excavation drop chance {SHARD_CURRENCY['dig_drop_chance']}; "
            f"excavation drop {SHARD_CURRENCY['dig_min']}-{SHARD_CURRENCY['dig_max']}; "
            f"Geode drop chance {SHARD_CURRENCY['geode_drop_chance']}; "
            f"Geode drop {SHARD_CURRENCY['geode_min']}-{SHARD_CURRENCY['geode_max']}."
        ),
        source="museum/config.py:SHARD_CURRENCY",
        kind="currency",
        aliases=("shards", "mảnh thiên thạch", "mảnh", "currency", "tiền tệ"),
    ))
    for key, stone in GEODE_STONES.items():
        docs.append(KnowledgeDocument(
            id=f"astrix:geode:{key}",
            title=str(stone.get("name", key)),
            content=(
                f"{stone.get('name', key)} costs {int(stone.get('cost', 0)):,} Coins; "
                f"minimum rarity {stone.get('min_tier')}; "
                f"full item unlock chance {stone.get('full_item_chance')}; "
                f"bonus fragments {stone.get('bonus_fragments')}; "
                f"event only {stone.get('event_only')}. {stone.get('desc', '')}"
            ),
            source=f"museum/config.py:GEODE_STONES.{key}",
            kind="geode",
            aliases=(
                (key, "geode", "geode stone", "crack", "đá", "mở đá", "đập đá")
                + (
                    "アストラルジオード", "아스트랄 지오드", "星界晶石",
                    "एस्ट्रल जियोड", "geoda astral", "piedra geoda astral",
                    "géode astrale", "Astral-Geode",
                ) if key == "astral" else
                (key, "geode", "geode stone", "crack", "đá", "mở đá", "đập đá")
            ),
        ))
    for key, item in SHOP_ITEMS.items():
        docs.append(KnowledgeDocument(
            id=f"astrix:shop:{key}",
            title=str(item.get("name", key)),
            content=(
                f"{item.get('name', key)} costs {int(item.get('cost', 0)):,} "
                f"{item.get('currency', 'Coins')}; category {item.get('category')}; "
                f"toggleable {item.get('toggleable')}; consumable {item.get('consumable')}. "
                f"{item.get('desc', '')}"
            ),
            source=f"museum/config.py:SHOP_ITEMS.{key}",
            kind="shop_item",
            aliases=(key.replace("_", " "), str(item.get("category", "")), "shop", "store", "cửa hàng"),
        ))
    for quest in DAILY_QUESTS:
        docs.append(KnowledgeDocument(
            id=f"astrix:daily-quest:{quest.get('id')}",
            title=str(quest.get("name", quest.get("id", "Daily Quest"))),
            content=(
                f"{quest.get('desc', '')} Target {quest.get('target')}; "
                f"reward {quest.get('reward_coins')} Coins and "
                f"{quest.get('reward_shards')} Astral Shards."
            ),
            source=f"museum/config.py:DAILY_QUESTS.{quest.get('id')}",
            kind="quest",
            aliases=("daily", "quest", "mission", "nhiệm vụ", "điểm danh"),
        ))
    for achievement in ACHIEVEMENTS:
        if not isinstance(achievement, Mapping):
            continue
        achievement_id = str(achievement.get("id", "unknown"))
        docs.append(KnowledgeDocument(
            id=f"astrix:achievement:{achievement_id}",
            title=str(achievement.get("title", achievement_id)),
            content=(
                f"{achievement.get('desc', '')} Requirement {achievement.get('requirement', '')}; "
                f"reward {achievement.get('reward', '')}."
            ),
            source=f"museum/config.py:ACHIEVEMENTS.{achievement_id}",
            kind="achievement",
            aliases=("achievement", "milestone", "thành tựu", "danh hiệu"),
        ))
    for game_code, source in GAME_GUIDE_SOURCES.items():
        game = {
            "HSR": "hsr", "GI": "genshin", "WUWA": "wuwa",
            "ZZZ": "zzz", "AE": "endfield",
        }.get(game_code)
        names = GUIDE_ROSTERS.get(game_code, ())
        docs.append(KnowledgeDocument(
            id=f"game-guide:{game_code.lower()}",
            title=f"{source.get('name', game_code)} character build archive",
            content=(
                f"Game {source.get('name', game_code)} uses {source.get('source')} as a guide source. "
                f"Equipment categories: {source.get('equipment')}. "
                f"Roster contains {len(names)} indexed names: {', '.join(names[:40])}. "
                f"Guide updated {source.get('updated')}. Index: {source.get('index_url')}."
            ),
            source="museum/build_guides.py:GAME_GUIDE_SOURCES",
            kind="build_guide",
            game=game,
            aliases=(game_code, str(source.get("name", "")), "build archive", "character guide"),
            updated_at=str(source.get("updated") or "").strip() or None,
        ))
    for row in command_catalog or ():
        name = str(row.get("name", "")).strip()
        if not name:
            continue
        aliases = tuple(
            str(row.get("aliases", "")).split()
        )
        docs.append(KnowledgeDocument(
            id=f"command:{name}",
            title=f"ASTRIX command a {name}",
            content=(
                f"Command syntax: a {name} {row.get('signature', '')}. "
                f"Description: {row.get('description', '')}. "
                f"Category: {row.get('category', '')}."
            ),
            source=f"runtime command catalogue:a {name}",
            kind="command",
            aliases=aliases + ("command", "lệnh", "コマンド", "命令", "명령어"),
        ))
    return tuple(docs)


@lru_cache(maxsize=18)
def _document_index(
    language: str,
    documents: tuple[KnowledgeDocument, ...],
) -> tuple[tuple[int, ...], float, tuple[dict[str, int], ...], dict[str, int]]:
    """Cache immutable-corpus token statistics per language and corpus version."""
    tokenized = tuple(
        _tokens(doc.title + " " + doc.content + " " + " ".join(doc.aliases), language)
        for doc in documents
    )
    lengths = tuple(len(tokens) for tokens in tokenized)
    avgdl = (sum(lengths) / len(lengths)) if lengths else 0.0
    frequencies = tuple(dict(Counter(tokens)) for tokens in tokenized)
    document_frequency: Counter[str] = Counter()
    for counter in frequencies:
        document_frequency.update(counter.keys())
    return lengths, avgdl, frequencies, dict(document_frequency)


def retrieval_cache_stats() -> dict[str, int]:
    """Expose bounded index-cache counters without revealing query contents."""
    info = _document_index.cache_info()
    normalized = _normalization_views.cache_info()
    tokens = _token_cache.cache_info()
    queries = _retrieve_repository_documents_cached.cache_info()
    return {
        "hits": info.hits, "misses": info.misses,
        "size": info.currsize, "max_size": info.maxsize,
        "normalization_hits": normalized.hits,
        "normalization_misses": normalized.misses,
        "normalization_size": normalized.currsize,
        "token_hits": tokens.hits,
        "token_misses": tokens.misses,
        "token_size": tokens.currsize,
        "query_hits": queries.hits,
        "query_misses": queries.misses,
        "query_size": queries.currsize,
    }


def clear_retrieval_cache() -> None:
    """Clear cached token statistics, primarily for deterministic tests."""
    _document_index.cache_clear()
    _normalization_views.cache_clear()
    _token_cache.cache_clear()
    _retrieve_repository_documents_cached.cache_clear()


def _bm25(
    query_tokens: list[str],
    documents: list[KnowledgeDocument],
    language: str,
    query_text: str = "",
) -> list[tuple[float, KnowledgeDocument]]:
    corpus = tuple(documents)
    # Preserve short, meaningful phrases from every normalization view. This
    # lets "astral geode cost bao nhieu" match the authoritative compound
    # entity rather than unrelated documents that merely mention "astral".
    phrase_candidates: set[str] = set()
    for normalized_query in _normalization_views(query_text, language):
        words = re.findall(r"[^\W_]+", normalized_query, flags=re.UNICODE)
        for width in (2, 3):
            for index in range(max(0, len(words) - width + 1)):
                phrase = " ".join(words[index:index + width])
                if phrase.strip():
                    phrase_candidates.add(phrase)
    lengths, avgdl, frequencies, document_frequency = _document_index(language, corpus)
    count = len(corpus)
    query_counts = Counter(query_tokens)
    scored = []
    for index, doc in enumerate(corpus):
        score = 0.0
        dl = lengths[index]
        matched_terms = 0
        frequency = frequencies[index]
        for token, qf in query_counts.items():
            tf = frequency.get(token, 0)
            if not tf:
                continue
            matched_terms += 1
            df = document_frequency[token]
            idf = math.log(1.0 + (count - df + 0.5) / (df + 0.5))
            denominator = tf + 1.2 * (1.0 - 0.75 + 0.75 * dl / max(avgdl, 1.0))
            score += idf * (tf * 2.2 / denominator) * min(qf, 2)
        normalized_query = " ".join(query_tokens)
        title_and_aliases = (doc.title + " " + " ".join(doc.aliases)).casefold()
        if len(normalized_query) >= 4 and normalized_query in title_and_aliases:
            score += 4.0
        if any(phrase in title_and_aliases for phrase in phrase_candidates):
            score += 8.0
        if score > 0 and (matched_terms >= 2 or score >= 4.0):
            scored.append((score, doc))
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored


@lru_cache(maxsize=2048)
def _retrieve_repository_documents_cached(
    raw: str,
    language: str,
    game: str | None,
    catalog_key: tuple[tuple[tuple[str, str], ...], ...],
    limit: int,
    min_score: float,
) -> tuple[tuple[float, KnowledgeDocument], ...]:
    """Cache source-ranked repository results by query, locale, game and live command catalogue."""
    tokens = _tokens(raw, language)
    if not tokens:
        return ()
    catalog = tuple(dict(row) for row in catalog_key)
    docs = list(build_knowledge_corpus(catalog))
    if game:
        docs = [doc for doc in docs if doc.game is None or doc.game == game]
    ranked = _bm25(tokens, docs, language, raw)
    if not ranked or ranked[0][0] < min_score:
        return ()
    threshold = max(min_score, ranked[0][0] * 0.60)
    return tuple(
        (score, doc)
        for score, doc in ranked
        if score >= threshold
    )[:max(1, min(limit, 6))]


def retrieve_repository_documents(
    query: str,
    language: str = "en",
    game: str | None = None,
    command_catalog: Iterable[Mapping[str, str]] = (),
    *,
    limit: int = 4,
    min_score: float = 0.55,
) -> list[tuple[float, KnowledgeDocument]]:
    """Return ranked, source-labelled documents for evaluation or grounding."""
    raw = str(query or "").strip()
    if not raw:
        return []
    catalog_key = tuple(
        tuple(sorted((str(key), str(value)) for key, value in row.items()))
        for row in (command_catalog or ())
        if isinstance(row, Mapping)
    )
    return list(_retrieve_repository_documents_cached(
        raw, language, game, catalog_key, limit, min_score
    ))


def retrieve_repository_context(
    query: str,
    language: str = "en",
    game: str | None = None,
    command_catalog: Iterable[Mapping[str, str]] = (),
    *,
    limit: int = 4,
    min_score: float = 0.55,
) -> str | None:
    """Return a compact set of source-backed facts when lexical evidence is strong."""
    selected = retrieve_repository_documents(
        query,
        language,
        game,
        command_catalog,
        limit=limit,
        min_score=min_score,
    )
    blocks = []
    from museum.community_source_reliability import assess_source
    for score, doc in selected:
        provenance = assess_source(doc.id, doc.kind, doc.source, doc.updated_at)
        blocks.append(
            f"[{doc.id}] {doc.title}\n"
            f"Facts: {doc.content[:1300]}\n"
            f"Source: {doc.source}\n"
            f"[SOURCE META] id={provenance.source_id} kind={provenance.kind} "
            f"authority={provenance.authority_score:.2f} freshness={provenance.freshness} "
            f"updated={provenance.updated_at or 'unknown'} "
            f"group={provenance.independence_group}"
        )
    return "\n\n".join(blocks)[:5200] if blocks else None
