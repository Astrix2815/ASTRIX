"""Command-facing adapters for the ASTRIX-native Astral Resonance engine.

External build sites are linked only as reference material. Weapon rankings,
compatibility scores, roles and equipment priorities come from ASTRIX's own
resonance database, not source-game tier lists.
"""
from __future__ import annotations

from museum.astral_resonance import (
    CHARACTER_DIRECTORY,
    get_character_profile,
    rank_compatible_weapons,
    recommend_from_inventory,
    active_character_bonds,
    get_directory_stats,
)
from museum.build_guides import GAME_GUIDE_SOURCES


def character_matches(query: str) -> list[str]:
    raw = str(query or "").strip().lower()
    if not raw:
        return []
    matches = [
        item for item in CHARACTER_DIRECTORY.values()
        if raw in item["name"].lower()
    ]
    by_name = {}
    for item in matches:
        by_name.setdefault(item["name"].lower(), []).append(item)
    suggestions = []
    for group in by_name.values():
        if len(group) > 1:
            suggestions.extend(f"{item['game']} {item['name']}" for item in group)
        else:
            suggestions.append(group[0]["name"])
    return sorted(set(suggestions))


def get_recommendations(query: str):
    profile = get_character_profile(query)
    if not profile:
        return None
    ranked = rank_compatible_weapons(profile["name"])
    signature = next(
        (item for item in ranked if item.get("is_signature")), None
    )
    primary = ranked[0] if ranked and signature is None else None
    alternatives = (
        [item for item in ranked if not item.get("is_signature")][:5]
        if signature else ranked[1:6]
    )
    source = GAME_GUIDE_SOURCES.get(profile["game"], {})
    return {
        **profile,
        "signature": signature,
        "primary": primary,
        "alternatives": alternatives,
        "ranked_weapons": ranked,
        "curated": profile.get("status") == "astrix_curated",
        "game_name": source.get("name", profile["game"]),
        "reference_url": source.get("index_url"),
        "bonds": active_character_bonds(profile["name"]),
    }


def _score_breakdown(item: dict) -> str:
    components = item.get("components", {})
    labels = (
        ("stat_fit", "Stats"),
        ("passive_fit", "Effect"),
        ("condition_uptime", "Uptime"),
        ("role_fit", "Role"),
        ("flexibility", "Flex"),
    )
    return " · ".join(
        f"{label} {components.get(key, 0)}"
        for key, label in labels
    )


def _equipment_label(game: str) -> str:
    return {
        "HSR": "ASTRIX Focus Modules / Relic Affinity",
        "GI": "ASTRIX Artifact Affinity",
        "WUWA": "ASTRIX Echo Affinity",
        "ZZZ": "ASTRIX Drive Affinity",
        "AE": "ASTRIX Gear Affinity",
    }.get(game, "ASTRIX Equipment Affinity")


def build_recommendation_embed(discord, query: str, pool: dict | None = None):
    data = get_recommendations(query)
    if not data:
        return None
    game = data["game"]
    embed = discord.Embed(
        title=f"✦ {data['name']} — Astral Resonance",
        description=(
            f"**{data.get('game_name', game)}** · **{data.get('role', 'Unassigned Role')}**\n"
            "ASTRIX-native weapon fit. External game guides are references only."
        ),
        color=discord.Color.from_rgb(155, 123, 255),
    )
    if not data.get("weapon_class"):
        embed.add_field(
            name="Weapon compatibility",
            value=(
                "This character is in the 386-character directory, but its legal "
                "weapon family has not been verified yet. ASTRIX will not show "
                "a guessed or potentially incompatible weapon."
            ),
            inline=False,
        )
        embed.add_field(
            name="Research status",
            value="Weapon family pending · no fabricated Signature, alternatives or score.",
            inline=False,
        )
    else:
        embed.add_field(
            name="Weapon family lock",
            value=f"**{data['weapon_class']}** · only this family can be recommended.",
            inline=True,
        )
        embed.add_field(
            name="ASTRIX role",
            value=f"**{data.get('role', 'Flexible')}**",
            inline=True,
        )
        signature = data.get("signature")
        if signature:
            embed.add_field(
                name="✦ Signature Weapon",
                value=(
                    f"**{signature['name']}** · **{signature['score']}/100**\n"
                    f"{signature['reason']}\n"
                    f"*{_score_breakdown(signature)}*\n"
                    f"Special Bond: **{data.get('bond', 'Perfect Synchronization')}**"
                ),
                inline=False,
            )
        elif data.get("primary"):
            primary = data["primary"]
            embed.add_field(
                name="✦ ASTRIX Primary Recommendation",
                value=(
                    f"**{primary['name']}** · **{primary['score']}/100**\n"
                    f"{primary['reason']}\n"
                    f"*{_score_breakdown(primary)}*\n"
                    "No Signature has been assigned; this is a flexible ASTRIX pick."
                ),
                inline=False,
            )
        else:
            embed.add_field(
                name="✦ Weapon Recommendation",
                value="No compatible weapon is indexed for this family yet.",
                inline=False,
            )
        alternatives = data.get("alternatives", [])
        if alternatives:
            lines = [
                f"**{index}. {item['name']}** · **{item['score']}/100** · {item['tier']}\n"
                f"{item['reason']}\n*{_score_breakdown(item)}*"
                for index, item in enumerate(alternatives, 1)
            ]
            embed.add_field(
                name="◈ Best Alternatives · ASTRIX ranking",
                value="\n\n".join(lines),
                inline=False,
            )
        if data.get("stat_priority"):
            embed.add_field(
                name=_equipment_label(game),
                value="**Priority:** " + " → ".join(data["stat_priority"]),
                inline=False,
            )
        if data.get("focus"):
            embed.add_field(
                name="ASTRIX Gameplay Focus",
                value=" · ".join(data["focus"]).replace("_", " ").title(),
                inline=False,
            )
    bond_lines = []
    for bond in data.get("bonds", []):
        if bond["type"] == "cross_game_candidate":
            bond_lines.append(
                f"**{bond['name']}** · Partner: {bond['partner']}\n"
                f"{bond['theme']}\n✧ {bond['effect']} · Collection only"
            )
    if bond_lines:
        embed.add_field(
            name="✧ Cross-Game Bond Discoveries",
            value="\n\n".join(bond_lines),
            inline=False,
        )
    if data.get("reference_url"):
        embed.add_field(
            name="↗ External reference · not the ASTRIX ranking",
            value=f"[Open {data.get('game_name', game)} reference]({data['reference_url']})",
            inline=False,
        )
    embed.set_footer(
        text="ASTRIX Resonance · Scores are ASTRIX design values, not source-game DPS simulations."
    )
    return embed


def owned_recommendations(
    owned_names: list[str],
    owned_characters: list[str] | None = None,
):
    return recommend_from_inventory(owned_names, owned_characters)


def resonance_database_status() -> dict:
    return get_directory_stats()
