"""Deterministic selection logic for ASTRIX's Auto-Equip Best Armaments pass."""
from __future__ import annotations

import re
from collections.abc import Callable

ARMAMENT_SECTIONS = frozenset({
    "armaments",
    "weapons",
    "light cones",
    "lightcones",
    "w-engines",
    "wengines",
    "signature",
    "signatures",
})


def _key(value: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").casefold())


def _rarity_score(info: dict, tier_order: list[str] | tuple[str, ...]) -> int:
    rarity = str((info or {}).get("rarity") or "Common")
    try:
        return list(tier_order).index(rarity)
    except ValueError:
        return 0


def build_best_armament_loadout(
    unlocked_characters: list[str],
    unlocked_armaments: list[str],
    artifact_pool: dict[str, dict],
    recommendation_lookup: Callable[[str], dict | None],
    tier_order: list[str] | tuple[str, ...],
    current_equipped: dict[str, str] | None = None,
) -> dict[str, str]:
    """Choose one owned, same-game armament per character.

    Priority:
      1. ASTRIX-curated signature.
      2. ASTRIX-curated alternatives (higher owned rarity first, then catalog order).
      3. Owned armaments whose catalog owner list includes that character
         (highest rarity first).

    An armament is assigned to at most one character because the inventory
    contains one restored copy of each catalog entry. Unknown/mismatched game
    items are never used as cross-game fallbacks.
    """
    pool = artifact_pool if isinstance(artifact_pool, dict) else {}
    by_key: dict[str, tuple[str, dict]] = {}
    for name, info in pool.items():
        if isinstance(name, str) and isinstance(info, dict):
            by_key.setdefault(_key(name), (name, info))

    owned_arms: dict[str, tuple[str, dict]] = {}
    for raw_name in unlocked_armaments or []:
        entry = by_key.get(_key(raw_name))
        if not entry:
            continue
        name, info = entry
        if str(info.get("section") or "").strip().casefold() not in ARMAMENT_SECTIONS:
            continue
        owned_arms[_key(name)] = (name, info)

    char_records: dict[str, tuple[str, dict]] = {}
    for raw_name in unlocked_characters or []:
        entry = by_key.get(_key(raw_name))
        char_name, char_info = entry if entry else (str(raw_name), {})
        if _key(char_name):
            char_records.setdefault(_key(char_name), (char_name, char_info))

    current = current_equipped if isinstance(current_equipped, dict) else {}
    current_by_char = {
        _key(char): str(armament)
        for char, armament in current.items()
        if _key(char) and isinstance(armament, str) and armament.strip()
    }

    candidates_by_char: dict[str, list[tuple[int, int, int, str, str]]] = {}
    char_priority: dict[str, tuple[int, int, int, str]] = {}

    for char_key, (char_name, char_info) in char_records.items():
        game = str((char_info or {}).get("game") or "").strip().upper()
        rec = recommendation_lookup(char_name) if recommendation_lookup else None
        if not game and isinstance(rec, dict):
            game = str(rec.get("game") or "").strip().upper()

        candidates: dict[str, tuple[int, int, int, str, str]] = {}

        def add_candidate(
            query_name: str,
            source_priority: int,
            source_order: int = 0,
        ) -> None:
            item = owned_arms.get(_key(query_name))
            if not item:
                return
            item_name, item_info = item
            item_game = str(item_info.get("game") or "").strip().upper()
            if not game or not item_game or game != item_game:
                return
            item_key = _key(item_name)
            score = (
                source_priority,
                -_rarity_score(item_info, tier_order),
                source_order,
                item_key,
                item_name,
            )
            previous = candidates.get(item_key)
            if previous is None or score < previous:
                candidates[item_key] = score

        if isinstance(rec, dict) and str(rec.get("game") or "").upper() in ("", game):
            signature = rec.get("signature")
            if signature:
                add_candidate(str(signature), 0)
            for index, alternative in enumerate(rec.get("alternatives") or [], 1):
                add_candidate(str(alternative), 1, index)

        for item_name, item_info in owned_arms.values():
            owners = item_info.get("owners") or []
            owner_keys = {_key(owner) for owner in owners if owner}
            if char_key in owner_keys:
                add_candidate(item_name, 2)

        ranked = sorted(candidates.values())
        if ranked:
            candidates_by_char[char_key] = ranked
            best = ranked[0]
            char_rarity = _rarity_score(char_info, tier_order)
            char_priority[char_key] = (
                best[0],
                best[1],
                -char_rarity,
                char_key,
            )

    # Allocate curated pairings before preserving old non-curated equips.
    # This prevents a stale generic equip on one character from consuming a
    # signature weapon that another character should receive.
    result: dict[str, str] = {}
    reserved: set[str] = set()
    for char_key in sorted(char_priority, key=lambda item: char_priority[item]):
        char_name = char_records[char_key][0]
        for candidate in candidates_by_char[char_key]:
            item_key, item_name = candidate[3], candidate[4]
            if item_key in reserved:
                continue
            result[char_name] = item_name
            reserved.add(item_key)
            break

    # Keep valid existing equips only where no curated/catalogue candidate
    # could be assigned, and only if another character has not claimed them.
    for char_key, (char_name, char_info) in char_records.items():
        if char_name in result:
            continue
        old_name = current_by_char.get(char_key)
        old_item = owned_arms.get(_key(old_name)) if old_name else None
        if not old_item:
            continue
        item_name, item_info = old_item
        game = str((char_info or {}).get("game") or "").strip().upper()
        item_game = str(item_info.get("game") or "").strip().upper()
        if game and item_game and game == item_game and _key(item_name) not in reserved:
            result[char_name] = item_name
            reserved.add(_key(item_name))

    return result
