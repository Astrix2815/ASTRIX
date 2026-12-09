"""ASTRIX Museum Armament recommendations backed by the local catalog."""
from __future__ import annotations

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
    """Return only locally curated Museum pairings; never invent external data."""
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
        "curated": True,
    }


def _equipment_label(game: str) -> str:
    return {
        "HSR": "Suggested Relics / Planar Ornaments",
        "GI": "Suggested Artifact Sets",
        "WUWA": "Suggested Echo Sets",
        "ZZZ": "Suggested Drive Discs",
        "AE": "Suggested Gear Sets",
    }.get(game, "Suggested Equipment")


def build_recommendation_embed(discord, query: str, pool: dict | None = None):
    data = get_recommendations(query)
    if not data:
        return None

    game = data["game"]
    game_name = data.get("game_name", game)
    embed = discord.Embed(
        title=f"✦ {data['name']} — Museum Armament Pairing",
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
                f"**{signature}**\n{rarity} · Curated ASTRIX Armament for this character."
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

    embed.set_footer(
        text="ASTRIX Museum · Recommendations use the local curated catalog; no combat stats are invented."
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
