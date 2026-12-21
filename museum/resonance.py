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


def _astrix_play_pattern(profile: dict) -> dict:
    role = str(profile.get("role", "")).lower()
    focus = set(profile.get("focus", ()))
    if "healing" in focus or "healer" in role:
        loop = "Stabilize the team → restore resources → refresh sustain before the next pressure window."
        skill_order = "Healing / Support Skill → Core Passive → Ultimate → Basic Attack"
    elif "shield" in focus or "defensive" in role or "mitigation" in role:
        loop = "Establish protection → absorb the enemy burst → convert the safe window into a counter or team push."
        skill_order = "Protection Skill → Core Passive → Counter / Ultimate → Basic Attack"
    elif "dot" in focus or "detonator" in role:
        loop = "Apply damage-over-time → build stacks → detonate or amplify → refresh before uptime falls."
        skill_order = "Application Skill → Detonation / Ultimate → Core Passive → Basic Attack"
    elif "break" in focus or "break" in role:
        loop = "Prepare the break window → trigger break → cash out the burst → rebuild the next window."
        skill_order = "Break Setup → Burst Skill → Ultimate → Basic Attack"
    elif "summon" in focus or "summon" in role:
        loop = "Deploy summon → build resonance stacks → synchronize the summon with the team's burst window."
        skill_order = "Summon Skill → Stack Builder → Ultimate / Finisher → Refresh"
    elif "debuff" in focus or "enabler" in role or "anomaly" in focus or "reaction" in focus:
        loop = "Apply the setup effect → trigger the reaction / status → let the carry cash out → reapply."
        skill_order = "Setup / Debuff Skill → Trigger → Core Passive → Ultimate"
    elif "support" in role or "amplifier" in role:
        loop = "Apply team amplification → refresh it before the carry window → use spare actions to feed resources."
        skill_order = "Core Passive → Team Skill → Ultimate → Basic Attack"
    else:
        loop = "Build resources → enter the damage window → use the finisher → reset and repeat."
        skill_order = "Core Passive → Main Damage Skill → Ultimate → Basic Attack"

    synergy = []
    if "team_amp" in focus:
        synergy.append("Pair with a primary carry to convert amplification into burst.")
    if "debuff" in focus or "defense_shred" in focus:
        synergy.append("Pair with a finisher that benefits from enemy vulnerability.")
    if "break" in focus or "super_break" in focus:
        synergy.append("Pair with a break-focused damage dealer or a break-window extender.")
    if "dot" in focus:
        synergy.append("Pair with a DoT applier or detonator to maintain layered pressure.")
    if "shield" in focus or "team_sustain" in focus:
        synergy.append("Pair with a high-risk carry that benefits from safe field time.")
    if "reaction" in focus or "anomaly" in focus:
        synergy.append("Pair with a reliable setup partner that triggers the same status / reaction loop.")
    if "follow_up" in focus or "coordinated_attack" in focus:
        synergy.append("Pair with allies that generate frequent coordinated actions.")
    if "summon" in focus:
        synergy.append("Pair with summon buffers or units that generate extra summon triggers.")
    if "elation" in focus or "combo" in focus:
        synergy.append("Pair with combo enablers and resource generators.")
    if not synergy:
        synergy.append("Pair with one setup/support unit and one complementary damage or utility role.")

    return {
        "combat_loop": loop,
        "skill_priority": skill_order,
        "team_synergy": synergy[:3],
        "equipment_affinity": (
            "Choose set effects that reinforce "
            + " / ".join(str(tag).replace("_", " ") for tag in profile.get("focus", ()))
            + " while preserving rotation uptime; do not sacrifice the character's core stat priorities."
        ),
    }


def _legacy_catalog_build_data(profile: dict) -> dict | None:
    """Return source-catalogued Light Cones / Relics for this exact game + character.

    This bridges the older KNOWN_CHAR_DATA archive into the newer Build UI
    without converting source-game references into ASTRIX fit scores.
    """
    try:
        from museum.catalog import GAME_BY_SLUG, KNOWN_CHAR_DATA
    except Exception:
        return None

    def key(value: str) -> str:
        return "".join(
            ch for ch in str(value or "").casefold()
            if ch.isalnum()
        )

    target_name = key(profile.get("name"))
    target_slug = key(profile.get("slug"))
    target_game = str(profile.get("game") or "").upper()
    for slug, record in KNOWN_CHAR_DATA.items():
        if not isinstance(record, (tuple, list)) or len(record) < 3:
            continue
        record_game = str(GAME_BY_SLUG.get(slug, "HSR")).upper()
        if record_game != target_game:
            continue
        # Some legacy entries use a display alias (e.g. Hoshimi Miyabi)
        # while the roster uses a short canonical name (Miyabi). Match both
        # within the already-verified game namespace.
        if key(slug) == target_slug or key(record[0]) == target_name:
            return {
                "name": str(record[0]),
                "weapons": tuple(str(item) for item in (record[1] or ()) if str(item).strip()),
                "equipment_sets": tuple(str(item) for item in (record[2] or ()) if str(item).strip()),
                "description": str(record[3] or "") if len(record) > 3 else "",
            }
    return None


def get_recommendations(query: str):
    profile = get_character_profile(query)
    if not profile:
        return None
    catalog_data = _legacy_catalog_build_data(profile)
    character_key = f"{profile['game']} {profile['name']}"
    ranked = rank_compatible_weapons(character_key)
    signature = next(
        (item for item in ranked if item.get("is_signature")), None
    )
    primary = ranked[0] if ranked and signature is None else None
    alternatives = (
        [item for item in ranked if not item.get("is_signature")][:5]
        if signature else ranked[1:6]
    )
    source = GAME_GUIDE_SOURCES.get(profile["game"], {})
    play_pattern = _astrix_play_pattern(profile)
    legacy_equipment = catalog_data.get("equipment_sets", ()) if catalog_data else ()
    legacy_weapons = catalog_data.get("weapons", ()) if catalog_data else ()
    return {
        **profile,
        **play_pattern,
        "signature": signature,
        "primary": primary,
        "alternatives": alternatives,
        "ranked_weapons": ranked,
        "curated": profile.get("status") == "astrix_curated",
        "weapon_family_verified": bool(profile.get("weapon_class")),
        "game_name": source.get("name", profile["game"]),
        "reference_url": source.get("index_url"),
        "bonds": active_character_bonds(character_key),
        # Older character records already contain source-game weapon/set names.
        # Surface them as references only; never convert them into scored fits.
        "catalog_reference_weapons": legacy_weapons,
        "catalog_description": catalog_data.get("description", "") if catalog_data else "",
        # Optional structured Build fields prefer the newer curated profile,
        # then reuse the existing legacy catalogue rather than dropping it.
        "build_schema_version": 2,
        "equipment_sets": profile.get("equipment_sets") or legacy_equipment,
        "main_stats": profile.get("main_stats") or {},
        "substat_priority": profile.get("substat_priority") or profile.get("stat_priority") or (),
        "recommended_team": profile.get("recommended_team") or (),
        "alternative_teams": profile.get("alternative_teams") or (),
        "situational_recommendations": profile.get("situational_recommendations") or (),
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


def build_recommendation_embed(discord, query: str, pool: dict | None = None, language: str = "en"):
    data = get_recommendations(query)
    if not data:
        return None
    game = data["game"]
    from museum.i18n import ui_text
    embed = discord.Embed(
        title=ui_text(language, "✦ {name} — Astral Resonance").format(name=data["name"]),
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
                name="✦ Curated Signature Candidate",
                value=(
                    f"**{signature['name']}** · **{signature['score']}/100**\n"
                    f"{signature['reason']}\n"
                    f"*{_score_breakdown(signature)}*\n"
                    + f"Special Bond: **{data.get('bond', 'Perfect Synchronization')}**"
                ),
                inline=False,
            )
        elif data.get("primary"):
            primary = data["primary"]
            embed.add_field(
                name="✦ ASTRIX Primary Fit · Not a Signature",
                value=(
                    f"**{primary['name']}** · **{primary['score']}/100**\n"
                    f"{primary['reason']}\n"
                    f"*{_score_breakdown(primary)}*\n"
                    "No curated Signature is recorded for this character. This is the highest-ranked ASTRIX option within the verified weapon family.\n"
                    f"Special Bond: **{data.get('bond', 'Perfect Synchronization')}**"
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
                name="Stat Priority",
                value=" → ".join(data["stat_priority"]),
                inline=False,
            )
        if data.get("focus"):
            embed.add_field(
                name="ASTRIX Gameplay Focus",
                value=" · ".join(data["focus"]).replace("_", " ").title(),
                inline=False,
            )
        if data.get("combat_loop"):
            embed.add_field(
                name="ASTRIX Combat Loop",
                value=data["combat_loop"],
                inline=False,
            )
        if data.get("skill_priority"):
            embed.add_field(
                name="Skill Priority",
                value=data["skill_priority"],
                inline=True,
            )
        if data.get("equipment_affinity"):
            embed.add_field(
                name="Equipment Affinity",
                value=data["equipment_affinity"],
                inline=True,
            )
        if data.get("team_synergy"):
            embed.add_field(
                name="Team Synergy",
                value="\n".join(f"• {line}" for line in data["team_synergy"]),
                inline=False,
            )
    bond_lines = []
    for bond in data.get("bonds", []):
        if bond["type"] in {"cross_game_candidate", "cross_game_catalog"}:
            style = " · Playful" if bond.get("bond_style") == "playful" else ""
            bond_lines.append(
                f"**{bond['name']}** · Partner: {bond['partner']}{style}\n"
                f"{bond['theme']}\n✧ {bond['effect']} · ASTRIX collection Bond only"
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
    from museum.i18n import localize_embed
    return localize_embed(embed, language)


def owned_recommendations(
    owned_names: list[str],
    owned_characters: list[str] | None = None,
):
    return recommend_from_inventory(owned_names, owned_characters)


def resonance_database_status() -> dict:
    return get_directory_stats()
