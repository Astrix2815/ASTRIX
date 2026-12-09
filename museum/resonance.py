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
    list_game_guides,
)
from museum.pairings import get_pairing_record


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
    if not q:
        return []
    from museum.pairings import get_all_pairing_records

    return sorted({
        str(record["name"])
        for record in get_all_pairing_records()
        if q in norm_key(str(record["name"]))
    })


def get_character_record(query: str):
    return _match_character(query)


def get_recommendations(query: str):
    """Resolve the complete Museum pairing record without guessing missing data."""
    data = get_pairing_record(query)
    if not data:
        return None
    return {
        **data,
        "curated": bool(data.get("catalog_curated") or data.get("research_backed")),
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
    version = data.get("version") or "current"
    reviewed = data.get("reviewed")
    embed = discord.Embed(
        title=f"✦ {data['name']} — Armament & Team Guide",
        description=f"**{game_name} · v{version}**\n{data.get('lore') or 'Character build and compatibility reference.'}",
        color=discord.Color.from_rgb(155, 123, 255),
    )

    if data.get("signature"):
        signature = data["signature"]
        meta = (pool or {}).get(signature, {})
        rarity = meta.get("rarity", "Signature / Primary")
        provenance = (
            "Cross-checked research"
            if data.get("research_backed")
            else "Existing ASTRIX catalog pairing"
        )
        embed.add_field(
            name="✦ Primary Armament",
            value=f"**{signature}**\n{rarity} · {provenance}",
            inline=False,
        )
    else:
        embed.add_field(
            name="◈ Pairing status",
            value=(
                "This name/form is indexed, but no character-specific armament "
                "pairing has been verified in ASTRIX. No signature or gear is guessed."
            ),
            inline=False,
        )

    if data.get("alternatives"):
        lines = []
        for index, weapon in enumerate(data["alternatives"], 1):
            meta = (pool or {}).get(weapon, {})
            rarity = meta.get("rarity", "Alternative")
            lines.append(f"**{index}. {weapon}** · {rarity}")
        embed.add_field(
            name="◈ Alternative Armaments",
            value="\n".join(lines)[:1024],
            inline=False,
        )

    if data.get("gear_sets") or data.get("curios"):
        sets = data.get("gear_sets") or data.get("curios") or []
        embed.add_field(
            name=f"⌘ {_equipment_label(game)}",
            value="\n".join(f"• {item}" for item in sets)[:1024],
            inline=False,
        )

    if data.get("role"):
        embed.add_field(name="Combat role", value=str(data["role"])[:1024], inline=True)

    stats = []
    if data.get("main_stats"):
        stats.append("**Main stats**\n" + "\n".join(f"• {item}" for item in data["main_stats"]))
    if data.get("substats"):
        stats.append("**Substats**\n" + " › ".join(data["substats"]))
    if stats:
        embed.add_field(name="Build priorities", value="\n\n".join(stats)[:1024], inline=False)

    teams = data.get("teams") or []
    if teams:
        team_lines = []
        for team in teams[:4]:
            members = team.get("members") or []
            kind = team.get("kind", "reference")
            label = team.get("label", "Team")
            team_lines.append(f"**{label}** ({kind.replace('_', ' ')})\n" + " · ".join(members))
        embed.add_field(
            name="Team compositions",
            value="\n\n".join(team_lines)[:1024],
            inline=False,
        )

    if data.get("team_synergy"):
        embed.add_field(
            name="Team synergy",
            value="\n".join(f"• {line}" for line in data["team_synergy"])[:1024],
            inline=False,
        )

    if data.get("buff_compatibility"):
        embed.add_field(
            name="Buff / passive compatibility",
            value="\n".join(f"• {line}" for line in data["buff_compatibility"])[:1024],
            inline=False,
        )

    if data.get("research_note"):
        embed.add_field(
            name="Research note",
            value=str(data["research_note"])[:1024],
            inline=False,
        )

    source_rows = [
        f"[{source['name']}]({source['url']})"
        for source in data.get("sources", [])[:5]
    ]
    if source_rows:
        embed.add_field(
            name=f"↗ Build directories · {len(source_rows)}",
            value=(
                " · ".join(source_rows)
                + "\nThese open source-specific searches; a search result is not treated as a verified build."
            )[:1024],
            inline=False,
        )

    evidence_rows = [
        f"[{source['name']}]({source['url']})"
        for source in data.get("evidence", [])[:4]
    ]
    if evidence_rows:
        embed.add_field(
            name="Research references",
            value=(" · ".join(evidence_rows) + f"\nChecked: {reviewed or 'not individually reviewed'}")[:1024],
            inline=False,
        )
    elif data.get("status") == "astrix_curated":
        embed.add_field(
            name="Research status",
            value="Existing ASTRIX catalog entry. This is not marked as a fresh, multi-source review.",
            inline=False,
        )

    embed.set_footer(
        text="ASTRIX Pairing Research · Observed teams are evidence samples, not universal DPS guarantees."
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
    from museum.pairings import get_all_pairing_records

    results = []
    seen = set()
    for record in get_all_pairing_records():
        name = record["name"]
        slug = record["slug"]
        weapons = record.get("weapons") or []
        if not weapons:
            continue
        if owned_char_keys is not None and not (
            norm_key(name) in owned_char_keys or norm_key(slug) in owned_char_keys
        ):
            continue
        signature = norm_key(weapons[0])
        alternatives = [weapon for weapon in weapons[1:] if norm_key(weapon) in owned]
        has_signature = signature in owned
        if has_signature or alternatives:
            key = norm_key(name)
            if key in seen:
                continue
            seen.add(key)
            results.append({
                "name": name,
                "signature": weapons[0],
                "has_signature": has_signature,
                "owned_alternatives": alternatives,
                "game": record["game"],
                "research_status": record["status"],
            })
    return results
