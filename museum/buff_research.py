"""Research-backed translation of original-game team mechanics into ASTRIX Museum buffs.

The cited guides establish the source-game mechanics and team relationships.
The numeric rewards below are ASTRIX balance values, NOT copied game stats.
Only entries with an explicit source are activated as pair synergies.
"""
from __future__ import annotations

RESEARCH_VERSION = "2026-12-09"

RESEARCH_SOURCES = {
    "HSR": {
        "name": "Prydwen Star Rail",
        "url": "https://www.prydwen.gg/star-rail/characters",
        "mechanics": ("Path roles", "follow-up attacks", "Elation/Punchlines", "Break", "DoT", "Energy and Skill Point economy"),
    },
    "GI": {
        "name": "KeqingMains",
        "url": "https://keqingmains.com/",
        "mechanics": ("Elemental reactions", "RES shred", "team buffs", "energy funneling", "rotation uptime"),
    },
    "WUWA": {
        "name": "Prydwen Wuthering Waves",
        "url": "https://www.prydwen.gg/wuthering-waves/characters",
        "mechanics": ("Outro-to-Intro handoffs", "damage-type amplification", "coordinated attacks", "Echo set effects"),
    },
    "ZZZ": {
        "name": "Prydwen Zenless Zone Zero",
        "url": "https://www.prydwen.gg/zenless/characters",
        "mechanics": ("Anomaly and Disorder", "faction/role Additional Abilities", "Stun windows", "off-field application"),
    },
    "AE": {
        "name": "Endfield Hub",
        "url": "https://endfieldhub.org/tools/operator-builds",
        "mechanics": ("Arts Infliction and Reactions", "Combo triggers", "shared SP economy", "team-wide Link and Amp"),
    },
}

# How source-game mechanics are abstracted into ASTRIX's existing economy.
# This is a design translation, not a claim that the source games award Coins.
MECHANIC_TRANSLATIONS = {
    "damage_carry": {
        "museum_effect": "coin_mult",
        "reason": "A reliable primary damage plan represents faster expedition completion and higher Coin yield.",
    },
    "support_amplifier": {
        "museum_effect": "team_amp",
        "reason": "A source-game support that amplifies allies becomes an amplifier of the team's Museum passives.",
    },
    "reaction_or_disorder_enabler": {
        "museum_effect": "synergy_flat",
        "reason": "A team that consistently enables a reaction/Disorder loop earns a collection-wide synergy bonus.",
    },
    "resource_battery": {
        "museum_effect": "extra_drop",
        "reason": "Energy/SP generation and frequent combo access become a limited bonus expedition fragment.",
    },
    "debuffer_or_res_shred": {
        "museum_effect": "luck_mult",
        "reason": "Reliable vulnerability/debuff setup is abstracted as better appraisal and discovery odds.",
    },
    "signature_armament": {
        "museum_effect": "slot_loadout_bonus",
        "reason": "A signature is rewarded only when equipped by its intended character; alternatives remain viable at lower value.",
    },
}

# Every rule is gated on the complete listed roster being present. The source
# validates the original-game mechanic/team relationship; the small Museum
# reward is separately tuned for ASTRIX and is intentionally not source-game %.
PAIR_SYNERGIES = (
    {
        "id": "hsr_aha_silver_wolf_999",
        "name": "Elation Root Access",
        "game": "HSR",
        "members": ("aha", "sw999"),
        "description": "Aha's Punchline/Bliss conversion directly feeds Silver Wolf Lv.999's Hidden MMR engine.",
        "museum_effect": "Aha + Silver Wolf Lv.999",
        "buff": {"synergy_flat": 0.12, "luck_mult": 0.08},
        "source_url": "https://www.prydwen.gg/star-rail/characters/aha",
        "source_note": "Prydwen documents Aha's Elation Ascension buff converting Punchlines into Silver Wolf Lv.999 Hidden MMR.",
    },
    {
        "id": "hsr_clara_robin",
        "name": "Follow-Up Spotlight",
        "game": "HSR",
        "members": ("clara", "robin"),
        "description": "Robin's team buffs and Follow-Up amplification complement Clara's counter-based damage.",
        "museum_effect": "Clara + Robin",
        "buff": {"synergy_flat": 0.10, "coin_mult": 0.06},
        "source_url": "https://www.prydwen.gg/star-rail/characters/clara",
        "source_note": "Prydwen identifies Robin as a major Clara synergy through team buffs and Follow-Up Attack amplification.",
    },
    {
        "id": "gi_raiden_sara_kazuha_bennett",
        "name": "Shogun's Burst Formation",
        "game": "GI",
        "members": ("raiden", "kujousara", "kazuha", "bennett"),
        "description": "A coordinated Burst window combines Sara's ATK/Crit support, Kazuha's RES shred/DMG bonus, Bennett's ATK buff/healing, and Raiden's energy support.",
        "museum_effect": "Raiden + Sara + Kazuha + Bennett",
        "buff": {"synergy_flat": 0.12, "coin_mult": 0.08},
        "source_url": "https://keqingmains.com/misc/team-building/",
        "source_note": "KQM documents the Raiden-focused Bennett/Kazuha/Mona rotation and its layered buff uptime; KQM's Raiden guide documents Sara/Kazuha/Bennett support roles.",
    },
    {
        "id": "wuwa_camellya_roccia",
        "name": "Havoc Performance",
        "game": "WUWA",
        "members": ("camellya", "roccia"),
        "description": "Roccia's Outro amplifies Havoc and Basic Attack damage, matching Camellya's damage profile.",
        "museum_effect": "Camellya + Roccia",
        "buff": {"synergy_flat": 0.12, "luck_mult": 0.05},
        "source_url": "https://www.prydwen.gg/wuthering-waves/characters/roccia",
        "source_note": "Prydwen describes Roccia as Camellya's best-in-slot buffer because her Outro buffs match Camellya's Havoc/Basic Attack damage.",
    },
    {
        "id": "wuwa_jinhsi_zhezhi",
        "name": "Coordinated Resonance",
        "game": "WUWA",
        "members": ("jinhsi", "zhezhi"),
        "description": "Zhezhi's coordinated attacks and Skill DMG amplification support Jinhsi's damage plan.",
        "museum_effect": "Jinhsi + Zhezhi",
        "buff": {"synergy_flat": 0.10, "extra_drop": 1},
        "source_url": "https://www.prydwen.gg/wuthering-waves/characters/zhezhi",
        "source_note": "Prydwen identifies Zhezhi as Jinhsi's best partner through coordinated attacks and Skill DMG amplification.",
    },
    {
        "id": "zzz_miyabi_yanagi",
        "name": "Disorder Circuit",
        "game": "ZZZ",
        "members": ("miyabi", "yanagi"),
        "description": "Yanagi's Disorder amplification and Anomaly application enable Miyabi's Disorder/Frostburn loop.",
        "museum_effect": "Miyabi + Yanagi",
        "buff": {"synergy_flat": 0.10, "luck_mult": 0.08},
        "source_url": "https://www.prydwen.gg/zenless/characters/miyabi",
        "source_note": "Prydwen documents Yanagi as a natural Miyabi partner: shared faction/Additional Ability activation and frequent Disorder triggers.",
    },
    {
        "id": "ae_laevatain_wulfgard_akekuri_ardelia",
        "name": "Melt Queen Expedition",
        "game": "AE",
        "members": ("laevatain", "wulfgard", "akekuri", "ardelia"),
        "description": "Wulfgard supplies Heat stacks, Akekuri supports SP flow, and Ardelia sustains the Laevatain carry.",
        "museum_effect": "Laevatain + Wulfgard + Akekuri + Ardelia",
        "buff": {"coin_mult": 0.10, "extra_drop": 1},
        "source_url": "https://endfieldhub.org/tools/operator-builds",
        "source_note": "Endfield Hub lists this Melt Queen squad and explains Heat-stack setup, SP battery value, and healer coverage.",
    },
    {
        "id": "ae_laevatain_camille_wulfgard_ardelia",
        "name": "Sanguine Pyre Expedition",
        "game": "AE",
        "members": ("laevatain", "camille", "wulfgard", "ardelia"),
        "description": "Camille adds Heat Susceptibility, Weaken, SP refunds and Link while Wulfgard feeds Heat Infliction for Laevatain.",
        "museum_effect": "Laevatain + Camille + Wulfgard + Ardelia",
        "buff": {"coin_mult": 0.12, "synergy_flat": 0.08},
        "source_url": "https://endfieldhub.org/tools/operator-builds",
        "source_note": "Endfield Hub details the Sanguine Pyre team and Camille's Heat susceptibility, SP recovery and Link contribution.",
    },
    {
        "id": "ae_endministrator_physical_crush",
        "name": "Physical Crush Formation",
        "game": "AE",
        "members": ("endministrator", "chenqianyu", "pogranichnik", "lifeng"),
        "description": "A Physical team layers Vulnerability and Physical Susceptibility before spending stacks through Crush/Breach.",
        "museum_effect": "Endministrator + Chen Qianyu + Pogranichnik + Lifeng",
        "buff": {"synergy_flat": 0.12, "extra_drop": 1},
        "source_url": "https://endfieldhub.org/tools/operator-builds",
        "source_note": "Endfield Hub lists the Pure Physical team and describes the Vulnerability/Crush sequence.",
    },
)

# Pair bonuses are deliberately capped separately from character and Armament
# passives, so adding many matching rules cannot make a full team runaway.
PAIR_SYNERGY_CAPS = {
    "coin_mult": 0.25,
    "luck_mult": 0.20,
    "synergy_flat": 0.25,
    "extra_drop": 2,
}


def get_active_pair_synergies(team_keys: list[str]) -> list[dict]:
    """Return source-backed pair/team rules whose full member set is present."""
    present = set(team_keys or ())
    return [
        rule
        for rule in PAIR_SYNERGIES
        if set(rule["members"]).issubset(present)
    ]


# ASTRIX-only Cross-Game Bonds. These are collection/display discoveries, not
# claims that the source games share a canon team or combat interaction.
# No combat/economy buff is granted: the reward is a named visual Bond.
CROSS_GAME_BONDS = (
    {
        "id": "cross_stormbound_blades",
        "name": "Stormbound Blades",
        "members": ("acheron", "raiden"),
        "games": ("HSR", "GI"),
        "shared_theme": "Lightning-aligned sword users with burst-focused combat identities.",
        "special_effect": "A violet storm arc links the two character frames.",
        "effect_type": "collection_visual",
    },
    {
        "id": "cross_eternal_aftershock",
        "name": "Eternal Aftershock",
        "members": ("kafka", "burnice"),
        "games": ("HSR", "ZZZ"),
        "shared_theme": "Damage-over-time and persistent off-field pressure.",
        "special_effect": "A pulsing ember-and-static trail appears between the frames.",
        "effect_type": "collection_visual",
    },
    {
        "id": "cross_unbroken_aegis",
        "name": "Unbroken Aegis",
        "members": ("aventurine", "zhongli"),
        "games": ("HSR", "GI"),
        "shared_theme": "Team protection through durable shield-based support.",
        "special_effect": "A layered golden barrier frames the pair.",
        "effect_type": "collection_visual",
    },
    {
        "id": "cross_celestial_chorus",
        "name": "Celestial Chorus",
        "members": ("sunday", "astra"),
        "games": ("HSR", "ZZZ"),
        "shared_theme": "Celestial performance, rhythm and team tempo.",
        "special_effect": "A constellation music staff pulses between the portraits.",
        "effect_type": "collection_visual",
    },
    {
        "id": "cross_keepers_of_memory",
        "name": "Keepers of Memory",
        "members": ("cyrene", "shorekeeper"),
        "games": ("HSR", "WUWA"),
        "shared_theme": "Memory, preservation and guardianship across worlds.",
        "special_effect": "A luminous memory ribbon circles both frames.",
        "effect_type": "collection_visual",
    },
    {
        "id": "cross_ghost_protocol",
        "name": "Ghost Protocol",
        "members": ("silverwolf", "nicole"),
        "games": ("HSR", "ZZZ"),
        "shared_theme": "Infiltration, trickery and clever resource manipulation.",
        "special_effect": "A holographic glitch-link flickers between portraits.",
        "effect_type": "collection_visual",
    },
    {
        "id": "cross_infinite_research",
        "name": "Infinite Research",
        "members": ("ruanmei", "nahida"),
        "games": ("HSR", "GI"),
        "shared_theme": "Curiosity, research and understanding of living systems.",
        "special_effect": "A luminous data-flower unfolds around both portraits.",
        "effect_type": "collection_visual",
    },
)


def _norm_key(value: str) -> str:
    return "".join(ch for ch in str(value or "").lower() if ch.isalnum())


DYNAMIC_BOND_TRAITS = {
    "dot": ("Afterglow Covenant", "Persistent damage and timed detonations.", "An ember trail pulses between the two collection frames."),
    "shield": ("Aegis Constellation", "Protection, barriers and safe carry windows.", "A layered prism shield forms around the paired frames."),
    "summon": ("Twin Star Manifest", "Summons, companions and coordinated extra actions.", "Two spectral companions orbit the paired portraits."),
    "debuff": ("Nullspace Accord", "Debuffs, vulnerability and controlled enemy setup.", "A violet fracture-line links the character frames."),
    "break": ("Fracture Alliance", "Break windows, stagger and burst conversion.", "A crystalline fault-line flashes between the portraits."),
    "follow_up": ("Echo Circuit", "Follow-up attacks and coordinated action chains.", "A repeating afterimage loops between the frames."),
    "reaction": ("Prismatic Reaction", "Elemental reactions and status conversion.", "A rotating elemental prism appears around both portraits."),
    "elation": ("Laughing Beyond Worlds", "Unpredictable combos, Elation and surprise triggers.", "A playful constellation spark jumps between the frames."),
    "combo": ("Twin Crescendo", "Combo chains and repeated team triggers.", "Two synchronized starbursts pulse in sequence."),
    "healing": ("Lifeline Accord", "Recovery, sustain and resource restoration.", "A soft restorative halo connects both frames."),
    "lightning": ("Storm Convergence", "Lightning affinity and decisive burst timing.", "Violet storm arcs connect both portraits."),
    "fire": ("Kindled Worlds", "Fire affinity and escalating pressure.", "A warm solar flare circles the paired frames."),
    "ice": ("Frozen Equinox", "Ice affinity and controlled tempo.", "A crystalline frost ring surrounds both portraits."),
    "wind": ("Wandering Tempest", "Wind affinity, mobility and quick rotations.", "A flowing wind ribbon links the portraits."),
}
DYNAMIC_BOND_PRIORITY = (
    "dot", "summon", "shield", "debuff", "break", "follow_up",
    "reaction", "elation", "combo", "healing", "lightning", "fire", "ice", "wind",
)


def get_active_cross_game_bonds(team_keys: list[str]) -> list[dict]:
    """Return fixed and trait-discovered ASTRIX collection Bonds.

    Procedural discoveries require two curated characters from different games
    with a shared distinctive mechanic. They are deterministic, collection-only
    effects and never alter combat/economy stats.
    """
    present = {_norm_key(key) for key in (team_keys or ()) if key}
    active = [
        dict(bond) for bond in CROSS_GAME_BONDS
        if {_norm_key(member) for member in bond["members"]}.issubset(present)
    ]
    known_pairs = {
        frozenset(_norm_key(member) for member in bond["members"])
        for bond in active
    }
    try:
        from museum.astral_resonance import ASTRAL_CHARACTER_PROFILES
    except Exception:
        return active

    curated = [
        (slug, profile) for slug, profile in ASTRAL_CHARACTER_PROFILES.items()
        if _norm_key(slug) in present
    ]
    for index, (left_slug, left) in enumerate(curated):
        for right_slug, right in curated[index + 1:]:
            if left.get("game") == right.get("game"):
                continue
            pair = frozenset((_norm_key(left_slug), _norm_key(right_slug)))
            if pair in known_pairs:
                continue
            shared = set(left.get("focus", ())) & set(right.get("focus", ()))
            trait = next((key for key in DYNAMIC_BOND_PRIORITY if key in shared), None)
            if not trait:
                continue
            name, theme, effect = DYNAMIC_BOND_TRAITS[trait]
            active.append({
                "id": f"dynamic_{trait}_{'_'.join(sorted(pair))}",
                "name": name,
                "members": (left_slug, right_slug),
                "games": (left["game"], right["game"]),
                "shared_theme": theme,
                "special_effect": effect,
                "effect_type": "collection_visual",
                "discovered": True,
                "combat_effect": False,
            })
            known_pairs.add(pair)
            if len(active) >= 5:
                return active
    return active
