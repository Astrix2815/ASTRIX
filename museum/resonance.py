"""ASTRIX Astral Resonance: curated pairings plus current external build guides.

The local catalog is intentionally conservative: a character without a
reviewed ASTRIX weapon/gear pairing receives a direct guide link instead of a
made-up signature, equipment set, ranking or combat bonus.
"""
from __future__ import annotations

from museum.catalog import KNOWN_CHAR_DATA, GAME_BY_SLUG, norm_key
from museum.build_guides import resolve_build_guide, list_game_guides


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
    if matches:
        matches.sort(key=lambda item: len(str(item[1][0])))
        if len(str(matches[0][1][0])) < len(str(matches[1][1][0])):
            return matches[0]
    return None


def character_matches(query: str) -> list[str]:
    q = norm_key(query)
    return sorted({
        str(record[0])
        for slug, record in KNOWN_CHAR_DATA.items()
        if q and (q in norm_key(slug) or q in norm_key(str(record[0])))
    })


def get_character_record(query: str):
    return _match_character(query)


def get_recommendations(query: str):
    match = _match_character(query)
    if not match:
        guide = resolve_build_guide(query)
        if not guide:
            return None
        return {
            "slug": norm_key(guide["name"]),
            "name": guide["name"],
            "game": guide["game"],
            "signature": None,
            "alternatives": [],
            "curios": [],
            "lore": (
                "No ASTRIX-curated weapon and gear pairing has been reviewed "
                "for this character yet. Use the linked current build guide."
            ),
            "curated": False,
            **guide,
        }

    slug, record = match
    name, weapons, curios, lore = record
    game = GAME_BY_SLUG.get(slug, "HSR")
    guide = resolve_build_guide(name, preferred_game=game)
    if not guide:
        guide = resolve_build_guide(slug, preferred_game=game)
    return {
        "slug": slug,
        "name": name,
        "game": game,
        "signature": weapons[0] if weapons else None,
        "alternatives": list(weapons[1:]),
        "curios": list(curios),
        "lore": lore,
        "curated": True,
        **(guide or {}),
    }


def _equipment_label(game: str) -> str:
    return {
        "HSR": "Suggested Relics / Planar Ornaments",
        "GI": "Suggested Artifact Sets",
        "WUWA": "Suggested Echo Sets",
        "ZZZ": "Suggested Drive Discs",
        "AE": "Suggested Gear Sets",
    }.get(game, "Suggested Equipment")


def build_database_embed(discord):
    sources = list_game_guides()
    lines = []
    for item in sources:
        lines.append(
            f"**{item['name']}** · **{item['character_count']}** indexed "
            f"characters\n[Open build database]({item['index_url']}) "
            f"· Source update: {item['updated']}"
        )
    embed = discord.Embed(
        title="✧ ASTRIX Build Database",
        description=(
            "Browse character builds across all five supported games. "
            "Use `a build <character>` to open a character-specific guide. "
            "If a local pairing has not been verified, ASTRIX links the "
            "source guide instead of guessing."
        ),
        color=discord.Color.from_rgb(155, 123, 255),
    )
    local_counts: dict[str, int] = {}
    for slug in KNOWN_CHAR_DATA:
        local_game = GAME_BY_SLUG.get(slug, "HSR")
        local_counts[local_game] = local_counts.get(local_game, 0) + 1
    local_total = sum(local_counts.values())
    local_summary = " · ".join(
        f"{game}: {local_counts.get(game, 0)}"
        for game in ("HSR", "GI", "WUWA", "ZZZ", "AE")
    )
    embed.add_field(
        name="Build Guide Archives",
        value="\n\n".join(lines),
        inline=False,
    )
    embed.add_field(
        name="ASTRIX Local Pairing Coverage",
        value=(
            f"**{local_total}** manually curated character pairings "
            f"({local_summary}). The other indexed characters open their "
            "current source guide; ASTRIX does not fill missing data with guesses."
        ),
        inline=False,
    )
    embed.set_footer(
        text="External guides are maintained by their respective theorycrafting teams."
    )
    return embed


def build_recommendation_embed(discord, query: str, pool: dict | None = None):
    data = get_recommendations(query)
    if not data:
        return None

    game = data["game"]
    game_name = data.get("game_name", game)
    embed = discord.Embed(
        title=f"✦ {data['name']} — Armament Guide",
        description=f"**{game_name}** · {data['lore']}",
        color=discord.Color.from_rgb(155, 123, 255),
    )

    if data.get("signature"):
        signature = data["signature"]
        meta = (pool or {}).get(signature, {})
        rarity = meta.get("rarity", "Signature / Primary")
        embed.add_field(
            name="✦ ASTRIX Signature / Primary",
            value=(
                f"**{signature}**\n{rarity} · Curated ASTRIX starting point. "
                "Check the linked current guide for patch changes."
            ),
            inline=False,
        )
    else:
        embed.add_field(
            name="◈ ASTRIX Curated Pairing",
            value=(
                "Not yet verified in the local ASTRIX database. "
                "No signature weapon or equipment set has been guessed."
            ),
            inline=False,
        )

    if data.get("alternatives"):
        lines = []
        for index, weapon in enumerate(data["alternatives"], 1):
            meta = (pool or {}).get(weapon, {})
            rarity = meta.get("rarity", "Alternative")
            lines.append(f"**{index}. {weapon}**\n{rarity} · Curated alternative")
        embed.add_field(
            name="◈ Alternative Armaments",
            value="\n\n".join(lines),
            inline=False,
        )

    if data.get("curios"):
        embed.add_field(
            name=f"⌘ {_equipment_label(game)}",
            value="\n".join(f"• {item}" for item in data["curios"]),
            inline=False,
        )

    guide_url = data.get("guide_url")
    if guide_url:
        source = data.get("source", "Build Guide")
        updated = data.get("source_updated")
        update_text = f" · Source updated: {updated}" if updated else ""
        equipment = data.get("equipment", "weapons and equipment")
        embed.add_field(
            name="↗ Current Full Build Guide",
            value=(
                f"[Open {source} — {data.get('name', query)}]({guide_url})"
                f"{update_text}\nIncludes current {equipment.lower()}, "
                "build notes and team recommendations where available."
            ),
            inline=False,
        )
    elif data.get("index_url"):
        embed.add_field(
            name="↗ Game Build Archive",
            value=f"[Open character guides]({data['index_url']})",
            inline=False,
        )

    embed.set_footer(
        text="ASTRIX Resonance · Curated data is not a live damage simulation or ranking."
    )
    return embed


def owned_recommendations(
    owned_names: list[str],
    owned_characters: list[str] | None = None,
):
    owned = {norm_key(item) for item in owned_names}
    owned_char_keys = (
        {norm_key(item) for item in owned_characters}
        if owned_characters is not None
        else None
    )
    results = []
    for slug, record in KNOWN_CHAR_DATA.items():
        name, weapons, _, _ = record
        if not weapons:
            continue
        if owned_char_keys is not None and norm_key(name) not in owned_char_keys:
            continue
        signature = norm_key(weapons[0])
        alternatives = [weapon for weapon in weapons[1:] if norm_key(weapon) in owned]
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
