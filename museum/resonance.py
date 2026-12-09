"""Curated character-to-armament recommendations for ASTRIX.

The first weapon in each KNOWN_CHAR_DATA record is the curated signature/
primary recommendation; remaining entries are alternatives. This is a
collection guide, not a simulation of in-game damage or combat stats.
"""
from __future__ import annotations

import re

from museum.catalog import KNOWN_CHAR_DATA, GAME_BY_SLUG, norm_key


def _match_character(query: str):
    q = norm_key(query)
    if not q:
        return None
    exact = []
    partial = []
    for slug, record in KNOWN_CHAR_DATA.items():
        name = str(record[0])
        keys = {norm_key(slug), norm_key(name)}
        if q in keys:
            exact.append((slug, record))
        elif any(q in key or key in q for key in keys if key):
            partial.append((slug, record))
    matches = exact or partial
    if len(matches) == 1:
        return matches[0]
    # Prefer the shortest unambiguous display-name match.
    if matches:
        matches.sort(key=lambda item: len(str(item[1][0])))
        if len(matches) == 1 or len(str(matches[0][1][0])) < len(str(matches[1][1][0])):
            return matches[0]
    return None


def character_matches(query: str) -> list[str]:
    q = norm_key(query)
    return sorted(
        {str(record[0]) for slug, record in KNOWN_CHAR_DATA.items()
         if q and (q in norm_key(slug) or q in norm_key(str(record[0])))}
    )


def get_character_record(query: str):
    return _match_character(query)


def get_recommendations(query: str):
    match = _match_character(query)
    if not match:
        return None
    slug, record = match
    name, weapons, curios, lore = record
    return {
        "slug": slug,
        "name": name,
        "game": GAME_BY_SLUG.get(slug, "HSR"),
        "signature": weapons[0] if weapons else None,
        "alternatives": list(weapons[1:]),
        "curios": list(curios),
        "lore": lore,
    }


def build_recommendation_embed(discord, query: str, pool: dict | None = None):
    data = get_recommendations(query)
    if not data:
        return None
    game = data["game"]
    embed = discord.Embed(
        title=f"✦ {data['name']} — Armament Guide",
        description=f"**{game}** · {data['lore']}",
        color=discord.Color.from_rgb(155, 123, 255),
    )
    if data["signature"]:
        sig = data["signature"]
        meta = (pool or {}).get(sig, {})
        rarity = meta.get("rarity", "Signature")
        embed.add_field(
            name="✦ Signature / Primary",
            value=f"**{sig}**\n{rarity} · Best starting point in ASTRIX's curated data.",
            inline=False,
        )
    if data["alternatives"]:
        lines = []
        for i, weapon in enumerate(data["alternatives"], 1):
            meta = (pool or {}).get(weapon, {})
            rarity = meta.get("rarity", "Alternative")
            lines.append(f"**{i}. {weapon}**\n{rarity} · Alternative recommendation")
        embed.add_field(name="◈ Alternative Armaments", value="\n\n".join(lines), inline=False)
    if data["curios"]:
        embed.add_field(name="⌘ Suggested Curios", value="\n".join(f"• {x}" for x in data["curios"]), inline=False)
    embed.set_footer(text="ASTRIX Resonance · Recommendations are curated, not live damage rankings.")
    return embed


def owned_recommendations(owned_names: list[str]):
    owned = {norm_key(x) for x in owned_names}
    results = []
    for slug, record in KNOWN_CHAR_DATA.items():
        name, weapons, _, _ = record
        if not weapons:
            continue
        signature = norm_key(weapons[0])
        alternatives = [w for w in weapons[1:] if norm_key(w) in owned]
        has_signature = signature in owned
        if has_signature or alternatives:
            results.append({
                "name": name,
                "signature": weapons[0],
                "has_signature": has_signature,
                "owned_alternatives": alternatives,
                "game": GAME_BY_SLUG.get(slug, "HSR"),
            })
    return results
