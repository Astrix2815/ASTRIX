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
    """Choose each teammate's highest-scoring owned compatible armament."""
    pool = artifact_pool if isinstance(artifact_pool, dict) else {}
    by_key = {_key(name): (name, info) for name, info in pool.items()
              if isinstance(name, str) and isinstance(info, dict)}
    owned = {}
    for raw in unlocked_armaments or []:
        entry = by_key.get(_key(raw))
        if entry and str(entry[1].get("section") or "").strip().casefold() in ARMAMENT_SECTIONS:
            owned[_key(entry[0])] = entry
    chars = {}
    for raw in unlocked_characters or []:
        name, info = by_key.get(_key(raw), (str(raw), {}))
        if _key(name):
            chars.setdefault(_key(name), (name, info))
    ranked_by_char = {}
    for key, (char_name, char_info) in chars.items():
        rec = recommendation_lookup(char_name) if recommendation_lookup else None
        if not isinstance(rec, dict):
            continue
        game = str((char_info or {}).get("game") or rec.get("game") or "").upper()
        candidates = []
        for item in rec.get("ranked_weapons") or []:
            if not isinstance(item, dict):
                continue
            weapon = owned.get(_key(item.get("name", "")))
            if not weapon:
                continue
            owned_name, info = weapon
            if not game or str(info.get("game") or "").upper() != game:
                continue
            try:
                score = float(item.get("score"))
            except (TypeError, ValueError):
                continue
            candidates.append((score, _key(owned_name), owned_name))
        candidates.sort(key=lambda row: (-row[0], row[1]))
        if candidates:
            ranked_by_char[key] = candidates
    result = {}
    reserved = set()
    for key in sorted(ranked_by_char, key=lambda k: (-ranked_by_char[k][0][0], k)):
        for _, weapon_key, weapon_name in ranked_by_char[key]:
            if weapon_key not in reserved:
                result[chars[key][0]] = weapon_name
                reserved.add(weapon_key)
                break
    return result
