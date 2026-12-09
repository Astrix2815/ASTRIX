"""ASTRIX Astral Resonance: curated pairings plus current external build guides.

The local catalog is intentionally conservative: a character without a
reviewed ASTRIX weapon/gear pairing receives multiple source-specific
lookup links instead of a made-up signature, gear set, ranking or combat bonus.
"""
from __future__ import annotations

from museum.catalog import KNOWN_CHAR_DATA, GAME_BY_SLUG, norm_key
from museum.build_guides import (
    resolve_build_guide,
    make_build_guide_lookup,
    get_all_build_records,
    list_game_guides,
)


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
                "for this character yet. Use the source-specific build searches."
            ),
            "curated": False,
            **guide,
        }

    slug, record = match
    name, weapons, curios, lore = record
    game = GAME_BY_SLUG.get(slug, "HSR")
    guide = make_build_guide_lookup(name, game)
    if not guide:
        guide = resolve_build_guide(name, preferred_game=game)
    if not guide:
        # ASTRIX-only alternate forms still receive a named lookup card across
        # the correct game's sources, but are never passed off as canonical.
        guide = make_build_guide_lookup(name, game)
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
        source_links = " · ".join(
            f"[{source['name']}]({source['index_url']})"
            for source in item.get("sources", [])
        )
        lines.append(
            f"**{item['name']}** · **{item['character_count']}** indexed names/forms"
            f"\n{source_links}"
        )
    embed = discord.Embed(
        title="✧ ASTRIX Build Database",
        description=(
            "Search the full ASTRIX build index across all five supported games. "
            "Use `a build <character>` for a character-specific card with links "
            "to multiple independent build databases. If a source does not publish "
            "a guide for an ASTRIX-only form, its name is searched at each source "
            "instead of borrowing another character's build."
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
            "source-specific searches; ASTRIX does not fill missing data with guesses."
        ),
        inline=False,
    )
    indexed_records = get_all_build_records()
    embed.add_field(
        name="Indexed Character / Form Entries",
        value=(
            f"**{len(indexed_records)}** entries · "
            "Every entry has source-specific lookup links. "
            "Counts include alternate ASTRIX forms and are not a claim that "
            "every form is a separate playable character."
        ),
        inline=False,
    )
    embed.set_footer(
        text="Research links only · Verify patch/version and team context before investing."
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

    source_rows = [
        f"[{source['name']}]({source['url']})"
        for source in data.get("sources", [])
    ]
    if source_rows:
        embed.add_field(
            name=f"↗ Cross-check this build · {len(source_rows)} sources",
            value=(
                " · ".join(source_rows)
                + "\nThese are source-specific searches for this exact character name. "
                  "A search result is not treated as a confirmed build unless the source "
                  "has published one."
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
