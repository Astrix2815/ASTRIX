"""Source-aware pairing and team-compatibility research for the ASTRIX Museum.

The 386-entry directory is an index, not a claim that every form has been
individually verified. Only entries in PAIRING_RESEARCH contain current,
character-specific cross-checked recommendations; legacy catalog pairings
remain available but are labelled separately. Never fill missing fields by
guessing or by inheriting a base character's build onto a variant.
"""
from __future__ import annotations

from copy import deepcopy

from museum.build_guides import (
    GUIDE_ROSTERS,
    make_build_guide_lookup,
    resolve_build_guide,
)
from museum.catalog import GAME_BY_SLUG, KNOWN_CHAR_DATA


RESEARCH_CHECKED = "2026-12-09"

# Patch snapshots are metadata for the references checked on this date. They
# are not promises that every third-party guide has already updated.
GAME_VERSION_SNAPSHOTS = {
    "HSR": {"version": "4.7", "checked": RESEARCH_CHECKED},
    "GI": {"version": "7.2", "checked": RESEARCH_CHECKED},
    "WUWA": {"version": "3.8", "checked": RESEARCH_CHECKED},
    "ZZZ": {"version": "3.3", "checked": RESEARCH_CHECKED},
    "AE": {"version": "1.7", "checked": RESEARCH_CHECKED},
}


# Only entries with explicit character-level evidence are placed here.
# Teams are labelled as recommended compositions or observed sample runs;
# observed usage is not presented as a universal best-team guarantee.
PAIRING_RESEARCH = {
    "silverwolflv999": {
        "game": "HSR",
        "version": "4.7",
        "reviewed": "2026-12-09",
        "role": "Elation carry / on-field damage dealer",
        "weapons": [
            "Welcome to the Cosmic City",
            "Summer Rides the Surf",
            "Today's Good Luck",
            "A Little Getaway",
            "Mushy Shroomy's Adventures",
        ],
        "gear_sets": [
            "Ever-Glorious Magical Girl",
            "Diviner of Distant Reach",
            "Punklorde Stage Zero",
        ],
        "main_stats": [
            "Body: CRIT Rate or CRIT DMG",
            "Feet: SPD",
            "Sphere: HP% or DEF%",
            "Rope: HP% or DEF%",
        ],
        "substats": ["SPD", "CRIT Rate", "CRIT DMG"],
        "teams": [
            {
                "label": "Elation core",
                "members": ["Silver Wolf LV.999", "Yao Guang", "Sparxie", "Lingsha"],
                "kind": "recommended",
            },
            {
                "label": "Elation alternative",
                "members": ["Silver Wolf LV.999", "Aeon ★ Aha", "Yao Guang", "Pearl"],
                "kind": "recommended",
            },
        ],
        "team_synergy": [
            "Yao Guang is the key partner for generating the Punchline / Hidden MMR resources that accelerate the transformation cycle.",
            "The Zone rewards allies spending Skill Points, so prefer partners whose rotations can spend SP without starving the team.",
            "Sparxie or Aeon ★ Aha can fill the second Elation-support slot; keep a sustain such as Lingsha or Pearl.",
        ],
        "buff_compatibility": [
            "Prioritise Punchline generation and reliable Skill Point expenditure inside the Zone.",
            "The signature's Speed support helps reach the build's Speed breakpoint; don't treat its value as a generic damage-only stat stick.",
        ],
        "evidence": [
            {"name": "GachaFans — character build and teams", "url": "https://gachafans.com/hsr/characters/silver-wolf-lv-999", "updated": "2026-12-05"},
            {"name": "HSR Build — character build", "url": "https://www.hsr-build.com/characters/silver-wolf-lv999/build", "updated": "2026-11-08"},
            {"name": "HSR Build — team compositions", "url": "https://www.hsr-build.com/best-teams/silver-wolf-lv999", "updated": "2026-11-08"},
        ],
        "research_note": "Two current version 4.7 build references agree on the signature, primary relic and Speed-focused stat plan. Team recommendations vary by support/sustain slot, so alternatives are shown separately.",
    },
    "furina": {
        "game": "GI",
        "version": "7.2",
        "reviewed": "2026-12-09",
        "role": "Off-field Hydro damage dealer / team buffer",
        "weapons": [
            "Splendor of Tranquil Waters",
            "Key of Khaj-Nisut",
            "Primordial Jade Cutter",
            "Favonius Sword",
        ],
        "gear_sets": ["Golden Troupe"],
        "main_stats": [
            "Sands: HP% or Energy Recharge",
            "Goblet: HP%",
            "Circlet: CRIT Rate or CRIT DMG",
        ],
        "substats": ["Energy Recharge to team requirement", "CRIT Rate", "CRIT DMG", "HP%"],
        "teams": [
            {
                "label": "Fanfare support template",
                "members": ["Furina", "On-field damage dealer", "Team-wide healer", "Flex / reaction support"],
                "kind": "role_template",
            },
        ],
        "team_synergy": [
            "Fanfare scales from party HP changes during her Burst; a healer who can restore the whole party helps build stacks reliably.",
            "Her off-field Hydro application and team damage bonus fit carries that can use sustained Hydro reactions or general damage amplification.",
        ],
        "buff_compatibility": [
            "Do not omit a reliable healer: the Salon members drain active-character HP and Fanfare benefits from party HP gain/loss.",
            "Energy Recharge needs change with the number of Hydro teammates and the team's rotation; don't use one fixed ER target for every team.",
        ],
        "evidence": [
            {"name": "GachaFans — Furina build and teams", "url": "https://gachafans.com/genshin/guides/furina-build-and-teams", "updated": "2026-12-05"},
            {"name": "KeqingMains — Genshin theorycrafting and guide updates", "url": "https://keqingmains.com/", "updated": "2026-11-29"},
        ],
        "research_note": "Version 7.2 guidance confirms Golden Troupe and the HP-change / Fanfare interaction. The recommended weapon order is account- and ER-dependent; use Favonius when team energy is the constraint.",
    },
    "camellya": {
        "game": "WUWA",
        "version": "3.8",
        "reviewed": "2026-12-09",
        "role": "Havoc on-field Main DPS",
        "weapons": [
            "Red Spring",
            "Emerald of Genesis",
            "Blazing Brilliance",
            "Somnoire Anchor",
        ],
        "gear_sets": ["Havoc Eclipse", "Lingering Tunes"],
        "main_echo": "Nightmare: Crownless",
        "main_stats": [
            "4-cost: CRIT Rate or CRIT DMG",
            "3-cost: Havoc DMG Bonus",
            "3-cost: ATK% (or Havoc DMG where account stats justify it)",
            "1-cost: ATK%",
        ],
        "substats": ["Energy Regen until rotation requirement", "CRIT Rate", "CRIT DMG", "ATK%", "Basic Attack DMG"],
        "teams": [
            {
                "label": "Camellya hypercarry",
                "members": ["Camellya", "Sanhua", "Shorekeeper"],
                "kind": "recommended",
            },
            {
                "label": "Alternative sustain",
                "members": ["Camellya", "Sanhua", "Verina"],
                "kind": "recommended",
            },
        ],
        "team_synergy": [
            "Camellya occupies most field time; pair her with a quick off-field / short-field-time damage support rather than a second competing carry.",
            "Sanhua and Shorekeeper provide a widely listed hypercarry shell; Verina is a sustain alternative.",
        ],
        "buff_compatibility": [
            "Prioritise Basic Attack and Havoc damage support that fits Camellya's on-field rotation.",
            "Use the Red Spring passive in a rotation that spends Concerto as intended; a weapon's passive value is not identical across all sword users.",
        ],
        "evidence": [
            {"name": "WuWa Build — Camellya build and teams", "url": "https://www.wuwabuild.com/resonators/camellya/build", "updated": "2026-11-12"},
            {"name": "U7Buy — Camellya version 3.8 build overview", "url": "https://www.u7buy.com/blog/wuwa-camellya-build-guide/", "updated": "2026-11-11"},
        ],
        "research_note": "The version 3.8 references agree on Red Spring, Havoc Eclipse and Nightmare: Crownless. A different guide's alternative weapon ranking is not merged into the primary list unless the same option is independently supported.",
    },
    "theshorekeeper": {
        "game": "WUWA",
        "version": "3.8",
        "reviewed": "2026-12-09",
        "role": "Spectro healer / team support",
        "weapons": ["Stellar Symphony", "Variation"],
        "gear_sets": ["Rejuvenating Glow"],
        "main_echo": "Fallacy of No Return",
        "main_stats": ["Prioritise Energy Regen to the team's rotation target", "HP% / defensive stats as survivability requires"],
        "substats": ["Energy Regen", "HP%", "survivability"],
        "teams": [
            {
                "label": "Sustain and dual-Intro shell",
                "members": ["Main DPS", "Sub-DPS", "Shorekeeper"],
                "kind": "role_template",
            },
        ],
        "team_synergy": [
            "Stellarealm rewards two teammate Intro activations: the first grants CRIT Rate and the second CRIT DMG before Shorekeeper returns.",
            "Plan the swap order so two allies receive the Intro buffs before recalling Shorekeeper.",
        ],
        "buff_compatibility": [
            "Stellar Symphony adds team ATK after her Skill; Variation can be a strong accessible alternative with useful Energy / Concerto utility.",
            "Her CRIT support is timing-sensitive: prematurely returning to Shorekeeper can waste the second Intro buff.",
        ],
        "evidence": [
            {"name": "WuWa Build — Shorekeeper build and teams", "url": "https://www.wuwabuild.com/resonators/shorekeeper/build", "updated": "2026-11-12"},
            {"name": "Pity.gg — Shorekeeper rotation and buff timing", "url": "https://pity.gg/wuthering-waves/characters/shorekeeper/guide", "updated": "2026-11-16"},
        ],
        "research_note": "Version 3.8 sources agree on Stellar Symphony and Rejuvenating Glow. The team benefit depends on completing the two Intro sequence; the source's suggested ATK/CRIT values depend on build and rotation.",
    },
    "miyabi": {
        "game": "ZZZ",
        "version": "3.3",
        "reviewed": "2026-12-09",
        "role": "Frostbite Anomaly Main DPS",
        "weapons": [
            "Hailstorm Shrine",
            "Ode of Resurrected Wings",
            "Fusion Compiler",
            "Electro-Lip Gloss",
            "Weeping Gemini",
        ],
        "gear_sets": ["Branch & Blade Song", "Puffer Electro"],
        "main_stats": ["Disc 4: CRIT Rate", "Disc 5: PEN Ratio", "Disc 6: ATK%"],
        "substats": ["CRIT Rate", "CRIT DMG", "ATK%", "Anomaly Proficiency / PEN as secondary needs"],
        "teams": [
            {
                "label": "Observed high-score sample",
                "members": ["Miyabi", "Nangong Yu", "Yuzuha"],
                "kind": "observed_run",
            },
            {
                "label": "Observed Anomaly alternative",
                "members": ["Miyabi", "Yanagi", "Yuzuha"],
                "kind": "observed_run",
            },
        ],
        "team_synergy": [
            "The current ZZZ Analytics run records show Miyabi being paired with another Anomaly agent and a Support; the teammates listed are observed clear data, not a guarantee of universal best performance.",
        ],
        "buff_compatibility": [
            "Miyabi's build must balance CRIT and Anomaly team contribution; choose teammates that support her Frostbite/Anomaly cycle rather than stacking a competing on-field carry.",
            "The run sample's W-Engine and Drive Disc combinations are tied to the recorded clear and its investment level.",
        ],
        "evidence": [
            {"name": "ZZZ Analytics — Miyabi current run data", "url": "https://zzz.analytics.moe/wiki/agents/miyabi/", "updated": "2026-12-09"},
            {"name": "ZZZ Analytics — live tier and run database", "url": "https://zzz.analytics.moe/tier-list", "updated": "2026-12-09"},
        ],
        "research_note": "This is a live run-data snapshot. Hailstorm Shrine and Branch & Blade Song appear in the reference run; Puffer Electro is the observed 2-piece set. Treat partner ranking as sample size dependent.",
    },
    "astrayao": {
        "game": "ZZZ",
        "version": "3.3",
        "reviewed": "2026-12-09",
        "role": "Ether Support",
        "weapons": ["Kaboom the Cannon", "Elegant Vanity"],
        "gear_sets": ["Moonlight Lullaby", "Hormone Punk"],
        "main_stats": ["Disc 4: ATK%", "Disc 5: ATK%", "Disc 6: Energy Regen"],
        "substats": ["ATK%", "flat ATK", "Anomaly Proficiency when the team benefits"],
        "teams": [
            {
                "label": "Observed Support pairings",
                "members": ["Astra Yao", "Cissia", "Norma"],
                "kind": "observed_run",
            },
            {
                "label": "Observed Support pairings",
                "members": ["Astra Yao", "Seed", "Cissia"],
                "kind": "observed_run",
            },
        ],
        "team_synergy": [
            "Astra Yao's Idyllic Cadenza buffs squad DMG and CRIT DMG; her Core Passive also has extra follow-up value with Attack, Anomaly or Rupture teammates.",
            "Frequent Quick Assist / switch interactions help use her Chord and Tremolo support loop.",
        ],
        "buff_compatibility": [
            "Prefer a squad with a main damage dealer from Attack, Anomaly or Rupture and a rotation that can trigger Quick Assists.",
            "Build enough Energy Regen to maintain the Support state; the run database's main-stat pattern is ATK% / ATK% / Energy Regen.",
        ],
        "evidence": [
            {"name": "ZZZ Analytics — Astra Yao kit and run data", "url": "https://zzz.analytics.moe/wiki/agents/astra-yao", "updated": "2026-12-09"},
        ],
        "research_note": "Team partners are taken from community run frequency, not a claim that one fixed lineup is best for every game mode.",
    },
    "phoenix": {
        "game": "ZZZ",
        "version": "3.3",
        "reviewed": "2026-12-09",
        "role": "Fire Anomaly damage dealer",
        "weapons": ["Plume of Rebirth", "Weeping Gemini", "Electro-Lip Gloss", "Roaring Ride"],
        "gear_sets": ["Freedom Blues", "Phaethon's Melody"],
        "teams": [
            {
                "label": "Most common recent sample",
                "members": ["Phoenix", "Velina", "Remielle"],
                "kind": "observed_run",
            },
            {
                "label": "Alternative recent sample",
                "members": ["Phoenix", "Yuzuha", "Remielle"],
                "kind": "observed_run",
            },
        ],
        "team_synergy": [
            "The December 9 run snapshot most often pairs Phoenix with Remielle and Velina; the recorded sample size is shown by the source and can change with new runs.",
        ],
        "buff_compatibility": [
            "Freedom Blues supports Anomaly-focused play; build and team conclusions are based on recorded Deadly Assault runs, not a controlled universal simulation.",
        ],
        "evidence": [
            {"name": "ZZZ Analytics — Phoenix run data", "url": "https://zzz.analytics.moe/wiki/agents/phoenix/", "updated": "2026-12-09"},
            {"name": "ZZZ Analytics — December 9 tier snapshot", "url": "https://zzz.analytics.moe/tier-list", "updated": "2026-12-09"},
        ],
        "research_note": "The source reported 37 Phoenix / Velina / Remielle runs in the current tier snapshot; do not interpret the peak DPS ranking as a global character tier outside that mode.",
    },
    "laevatain": {
        "game": "AE",
        "version": "1.7",
        "reviewed": "2026-12-09",
        "role": "Heat Striker Main DPS",
        "weapons": ["Forgeborn Scathe", "Umbral Torch", "White Night Nova", "Wave Tide"],
        "gear_sets": ["Hot Work"],
        "main_stats": ["Prioritise Intellect and ATK scaling; check the current weapon's secondary stats and squad needs."],
        "substats": ["ATK%", "Intellect", "Heat damage / relevant skill output"],
        "teams": [
            {
                "label": "Recommended operator shell",
                "members": ["Laevatain", "Wulfgard", "Akekuri", "Gilberta"],
                "kind": "recommended",
            },
        ],
        "team_synergy": [
            "Hot Work gains its Heat damage window after Combustion and its Nature damage window after Corrosion; the squad should apply the matching effect before the damage window.",
            "Wulfgard, Akekuri and Gilberta are listed as partners for Laevatain in the current build guide.",
        ],
        "buff_compatibility": [
            "The signature provides Heat and Basic Attack value during her Ultimate window; align the burst rotation with the weapon passive.",
            "Do not rank alternative weapons from raw base stats alone: passive trigger and Laevatain's ATK-scaling kit determine the fit.",
        ],
        "evidence": [
            {"name": "Endfield Build — Laevatain build and teams", "url": "https://enfieldbuild.com/characters/laevatain/build", "updated": "2026-11-11"},
            {"name": "Endfield Build — current builds database", "url": "https://www.enfieldbuild.com/builds", "updated": "2026-11-30"},
        ],
        "research_note": "The version 1.7 build reference explicitly identifies Forgeborn Scathe and Hot Work. Gear effects require the full three-piece condition; a fourth off-set piece is possible.",
    },
    "arcane": {
        "game": "AE",
        "version": "1.7",
        "reviewed": "2026-12-09",
        "role": "Nature Corrosion Main DPS",
        "weapons": ["Type 42"],
        "gear_sets": ["Hot Work"],
        "teams": [
            {
                "label": "Corrosion team",
                "members": ["Arcane", "Tangtang", "Xaihi", "Akekuri"],
                "kind": "recommended",
            },
        ],
        "team_synergy": [
            "Arcane is the Corrosion trigger; Tangtang supplies Cryo infliction to build the team's control/reaction sequence.",
            "Xaihi fills the Supporter slot for amplification and HP treatment, while Akekuri provides SP economy.",
        ],
        "buff_compatibility": [
            "Keep the Corrosion trigger and Cryo infliction roles distinct; Xaihi's support and Akekuri's SP generation enable Arcane's main damage loop.",
            "The listed team is a composition guide, not a claim that every stage requires this exact four-operator lineup.",
        ],
        "evidence": [
            {"name": "GachaFans — Endfield builds and teams", "url": "https://gachafans.com/endfield/builds", "updated": "2026-12-09"},
            {"name": "Endfield Build — best teams", "url": "https://enfieldbuild.com/best-teams", "updated": "2026-11-11"},
        ],
        "research_note": "The team role sequence comes from the version 1.7 Corrosion lineup; the weapon / set are shown by the GachaFans current build index.",
    },
}


def _key(value: object) -> str:
    import re
    import unicodedata

    raw = unicodedata.normalize("NFKD", str(value or ""))
    raw = "".join(ch for ch in raw if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", raw.casefold())


_VARIANT_SLUGS = {
    "silverwolflv999": "sw999",
    "aventurinewaveflair": "waveflair",
    "robinsummeretto": "robinsummer",
    "himekonova": "himekonova",
    "danhengimbibitorlunae": "danhengil",
    "danhengpermansorterrae": "danhengpt",
    "mortenaxblade": "mblade",
}

_CATALOG_BY_NAME = {
    _key(record[0]): (slug, record)
    for slug, record in KNOWN_CHAR_DATA.items()
}
_CATALOG_BY_SLUG = {_key(slug): (slug, record) for slug, record in KNOWN_CHAR_DATA.items()}


def _catalog_match(name: str, game: str | None = None):
    query_key = _key(name)
    alias_slug = _VARIANT_SLUGS.get(query_key)
    if alias_slug:
        entry = _CATALOG_BY_SLUG.get(_key(alias_slug))
        if entry and (not game or GAME_BY_SLUG.get(entry[0], "HSR") == game):
            return entry

    entry = _CATALOG_BY_NAME.get(query_key) or _CATALOG_BY_SLUG.get(query_key)
    if entry and (not game or GAME_BY_SLUG.get(entry[0], "HSR") == game):
        return entry
    return None


def get_pairing_record(query: str, preferred_game: str | None = None) -> dict | None:
    """Return one character/form record with honest evidence status."""
    guide = resolve_build_guide(query, preferred_game=preferred_game)
    if not guide:
        return None

    game = str(guide["game"]).upper()
    name = guide["name"]
    catalog_entry = _catalog_match(name, game)
    research_key = _key(name)
    research = PAIRING_RESEARCH.get(research_key)
    if not research:
        research = PAIRING_RESEARCH.get(_key(query))
    if research and research.get("game") != game:
        research = None

    if catalog_entry:
        slug, catalog = catalog_entry
        catalog_name, catalog_weapons, catalog_sets, lore = catalog
    else:
        slug, catalog_name, catalog_weapons, catalog_sets, lore = (
            _key(name), name, [], [], ""
        )

    if research:
        weapons = list(research.get("weapons") or catalog_weapons)
        gear_sets = list(research.get("gear_sets") or catalog_sets)
        status = "research_cross_checked"
    elif catalog_entry:
        weapons = list(catalog_weapons)
        gear_sets = list(catalog_sets)
        status = "astrix_curated"
    else:
        weapons = []
        gear_sets = []
        status = "source_indexed"

    return {
        "slug": slug,
        "name": name,
        "game": game,
        "game_name": guide.get("game_name", game),
        "status": status,
        "research_status": status,
        "version": (research or {}).get("version", GAME_VERSION_SNAPSHOTS[game]["version"]),
        "reviewed": (research or {}).get("reviewed"),
        "catalog_curated": bool(catalog_entry),
        "research_backed": bool(research),
        "signature": weapons[0] if weapons else None,
        "weapons": weapons,
        "alternatives": weapons[1:],
        "curios": gear_sets,
        "gear_sets": gear_sets,
        "lore": lore,
        "role": (research or {}).get("role"),
        "main_stats": list((research or {}).get("main_stats") or []),
        "substats": list((research or {}).get("substats") or []),
        "main_echo": (research or {}).get("main_echo"),
        "teams": deepcopy((research or {}).get("teams") or []),
        "team_synergy": list((research or {}).get("team_synergy") or []),
        "buff_compatibility": list((research or {}).get("buff_compatibility") or []),
        "research_note": (research or {}).get("research_note"),
        "evidence": deepcopy((research or {}).get("evidence") or []),
        **guide,
    }


def get_all_pairing_records() -> list[dict]:
    """Return all supported indexed forms (386 currently), including review status."""
    records = []
    for game, names in GUIDE_ROSTERS.items():
        for name in names:
            record = get_pairing_record(name, preferred_game=game)
            if record:
                records.append(record)
    return records


def get_research_coverage() -> dict:
    records = get_all_pairing_records()
    return {
        "total": len(records),
        "by_game": {
            game: {
                "total": sum(1 for record in records if record["game"] == game),
                "research_cross_checked": sum(
                    1 for record in records
                    if record["game"] == game and record["status"] == "research_cross_checked"
                ),
                "astrix_curated": sum(
                    1 for record in records
                    if record["game"] == game and record["status"] == "astrix_curated"
                ),
                "source_indexed": sum(
                    1 for record in records
                    if record["game"] == game and record["status"] == "source_indexed"
                ),
            }
            for game in GUIDE_ROSTERS
        },
    }
