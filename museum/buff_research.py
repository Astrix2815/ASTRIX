"""Research-backed translation of original-game team mechanics into ASTRIX Museum buffs.

The cited guides establish the source-game mechanics and team relationships.
The numeric rewards below are ASTRIX balance values, NOT copied game stats.
Only entries with an explicit source are activated as pair synergies.
"""
from __future__ import annotations

RESEARCH_VERSION = "2026-12-09"
BOND_RESEARCH_REFERENCES = (
    {
        "name": "HoYoverse — Honkai: Star Rail Version 3.7 announcement",
        "url": "https://www.hoyoverse.com/en-us/news/160640",
        "use": (
            "Official Currency Wars description: characters can activate Bond effects "
            "through shared combat types or factions. ASTRIX borrows the flexible "
            "multi-tag design principle, not the game's numeric effects."
        ),
    },
    {
        "name": "Star Rail Ties — sourced character relationship graph",
        "url": "https://ties.catforest.dev/en/starrail",
        "use": (
            "Cross-checking model for relationship categories: voice-line mentions, "
            "story connections, shared groups and direct relationships. This is an "
            "unofficial fan index; ASTRIX-original cross-universe pairings are labelled as such."
        ),
    },
    {
        "name": "HoYoWiki — Factions",
        "url": "https://wiki.hoyolab.com/pc/hsr/entry/967?crawler=Googlebot&lang=",
        "use": (
            "Faction alliances, rivalries and shared beliefs are useful examples "
            "of relationship types beyond simple same-team combat compatibility."
        ),
    },
)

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


# ASTRIX-only Cross-Game Bonds. These are Museum discoveries, not claims that
# the source games share a canon team or combat interaction. Active Bonds grant
# small, capped archaeology/economy perks; they never grant combat stats.
CROSS_GAME_BONDS = (
    {
        "id": "cross_stormbound_blades",
        "name": "Stormbound Blades",
        "members": ("acheron", "raidenshogun"),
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
        "members": ("sunday", "astrayao"),
        "games": ("HSR", "ZZZ"),
        "shared_theme": "Celestial performance, rhythm and team tempo.",
        "special_effect": "A constellation music staff pulses between the portraits.",
        "effect_type": "collection_visual",
    },
    {
        "id": "cross_keepers_of_memory",
        "name": "Keepers of Memory",
        "members": ("cyrene", "theshorekeeper"),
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


# ASTRIX-original cross-universe Bonds. Pairings are deliberately not limited to
# canon factions, worlds or even serious relationships: shared combat motifs,
# professions, visual motifs and light-hearted parallels are all valid.
# They are explicitly Museum discoveries, never claims of canon interaction.
# Their archaeology perks are derived from the shared theme and capped centrally.
def _cross_game_bond(bond_id, name, members, games, shared_theme, special_effect, style="serious", bond_type="ASTRIX THEME"):
    return {
        "id": bond_id,
        "name": name,
        "members": tuple(members),
        "games": tuple(games),
        "shared_theme": shared_theme,
        "special_effect": special_effect,
        "effect_type": "collection_visual",
        "bond_style": style,
        "origin": "ASTRIX original multiverse pairing",
        "bond_type": bond_type,
        "combat_effect": False,
    }


CROSS_GAME_BONDS = CROSS_GAME_BONDS + (
    _cross_game_bond("cross_tiny_demolition_committee", "Tiny Demolition Committee", ["hook","klee"], ["HSR","GI"], "Two pint-sized troublemakers with an impressive talent for turning a quiet afternoon into a crater. A playful size-and-explosives joke, not a canon relationship.", "A tiny warning sign flashes before a harmless cartoon explosion pops between the frames.", "playful"),
    _cross_game_bond("cross_gentle_guardian_protocol", "Gentle Guardian Protocol", ["clara","ben"], ["HSR","ZZZ"], "A gentle soul paired with a towering protector: one brings trust, the other brings the reassuring wall of safety.", "A warm mechanical shield unfolds around both portraits.", "serious"),
    _cross_game_bond("cross_stage_voltage", "Stage Voltage", ["serval","rina"], ["HSR","ZZZ"], "Musicians with electric flair: one rocks the stage, the other conducts a more eerie performance.", "A neon soundwave travels between the frames.", "playful"),
    _cross_game_bond("cross_streetlight_showtime", "Streetlight Showtime", ["guinaifen","lucy"], ["HSR","ZZZ"], "Street performers who know that a crowd, a little chaos and perfect timing can turn a street corner into a stage.", "A pair of spotlights sweep across the collection display.", "playful"),
    _cross_game_bond("cross_cybernetic_cowpokes", "Cybernetic Cowpokes", ["boothill","billy"], ["HSR","ZZZ"], "Two gun-slinging cyborg showmen who would turn a simple target practice session into a full action serial.", "A comic-book panel frame snaps around both portraits.", "playful"),
    _cross_game_bond("cross_dragonfield_commanders", "Dragonfield Commanders", ["danheng","jiyan"], ["HSR","WUWA"], "Quiet dragon-linked warriors whose strength is matched by a disciplined sense of duty.", "A spectral dragon coils around the paired frames.", "serious"),
    _cross_game_bond("cross_blade_and_blaze", "Blade and Blaze", ["jingliu","changli"], ["HSR","WUWA"], "Two formidable swordmasters whose styles contrast like winter frost and a controlled flame.", "An ice-crystal edge and a flame arc cross above the portraits.", "serious"),
    _cross_game_bond("cross_memory_snapshots", "Memory Snapshots", ["march7th","yangyang"], ["HSR","WUWA"], "Bright travellers tied to memories, discovery and the small moments worth keeping.", "A floating photo strip develops between the frames.", "serious"),
    _cross_game_bond("cross_off_duty_club", "The Off-Duty Club", ["qingque","encore"], ["HSR","WUWA"], "A professional at finding a break meets a playful soul who can turn any task into an adventure. Productivity is pending.", "A tiny 'On Break' placard swings between the portraits.", "playful"),
    _cross_game_bond("cross_procurement_duel", "Procurement Duel", ["asta","dori"], ["HSR","GI"], "A well-funded station manager and a famously resourceful merchant compare shopping lists. The budget may not survive.", "A receipt scroll unrolls across the display.", "playful"),
    _cross_game_bond("cross_receipts_and_debt", "Receipts & Debt", ["topazandnumby","dori"], ["HSR","GI"], "A debt-collection specialist and a merchant meet over ledgers, margins and a suspiciously long invoice.", "A golden ledger stamps both frames with 'PAID?'", "playful"),
    _cross_game_bond("cross_suspicious_prescriptions", "Suspicious Prescriptions", ["luocha","baizhu"], ["HSR","GI"], "Two travelling healers with merchant instincts and enough mystery to make every prescription feel like a side quest.", "A medicine cabinet opens with a soft jade glow.", "playful"),
    _cross_game_bond("cross_little_green_clinic", "Little Green Clinic", ["bailu","verina"], ["HSR","WUWA"], "Young healers whose gentle approach hides a remarkable amount of restorative power.", "A small garden of luminous leaves blooms between the portraits.", "serious"),
    _cross_game_bond("cross_general_staff_meeting", "General Staff Meeting", ["jingyuan","jiyan"], ["HSR","WUWA"], "Two composed commanders who understand that winning a battle starts long before the first strike.", "A tactical star map links both frames.", "serious"),
    _cross_game_bond("cross_celestial_commanders", "Celestial Commanders", ["feixiao","jinhsi"], ["HSR","WUWA"], "Leaders with decisive presence, strategic instincts and the burden of protecting their people.", "A radiant command seal forms above the pair.", "serious"),
    _cross_game_bond("cross_scammers_anonymous", "Scammers Anonymous", ["sampo","nicole"], ["HSR","ZZZ"], "Two hustlers who can turn a simple introduction into a negotiation. Neither should be allowed near the same wallet.", "A fake contract appears, then vanishes in a puff of glitter.", "playful"),
    _cross_game_bond("cross_worldwalker_dispatch", "Worldwalker Dispatch", ["welt","roveraero"], ["HSR","WUWA"], "Experienced and newly arrived travellers linked by journeys across unfamiliar worlds and the responsibility of moving forward.", "A star-gate opens behind both portraits.", "serious"),
    _cross_game_bond("cross_interstellar_idols", "Interstellar Idols", ["robin","astrayao"], ["HSR","ZZZ"], "Two celebrated singers whose performances can change the mood of an entire crowd.", "A constellation-shaped microphone glows between the frames.", "serious"),
    _cross_game_bond("cross_strings_across_stars", "Strings Across Stars", ["robin","ciaccona"], ["HSR","WUWA"], "A vocalist and a violinist: two different instruments, one shared language of music.", "Musical notes flow between the portraits like a ribbon.", "serious"),
    _cross_game_bond("cross_puppetmasters_strings", "Puppetmasters' Strings", ["kafka","yinlin"], ["HSR","WUWA"], "Two poised manipulators whose imagery and combat identities revolve around strings, control and making others move.", "Fine violet threads connect the two frames.", "serious"),
    _cross_game_bond("cross_archive_of_tides", "Archive of Tides", ["blackswan","theshorekeeper"], ["HSR","WUWA"], "Keepers of memories and echoes, each treating the past as something that can guide the future.", "A luminous memory tide washes across both portraits.", "serious"),
    _cross_game_bond("cross_bravado_and_bravery", "Bravado & Bravery", ["mydei","aratakiitto"], ["HSR","GI"], "Larger-than-life fighters who meet every challenge with confidence first and questions later.", "A bold comic-style impact burst appears behind the pair.", "playful"),
    _cross_game_bond("cross_ancient_sovereign_echo", "Ancient Sovereign Echo", ["castorice","neuvillette"], ["HSR","GI"], "Two figures carrying powers and responsibilities that feel older than the worlds around them.", "A dark water-and-starlight halo surrounds both frames.", "serious"),
    _cross_game_bond("cross_impossible_research_group", "The Impossible Research Group", ["anaxa","alhaitham"], ["HSR","GI"], "Analytical minds who would rather challenge a premise than accept an easy answer.", "Equations assemble into a shared geometric seal.", "serious"),
    _cross_game_bond("cross_poets_of_the_wind", "Poets of the Wind", ["argenti","venti"], ["HSR","GI"], "A knight devoted to beauty meets a bard who can turn almost anything into a song.", "Rose petals and wind-borne notes circle the pair.", "playful"),
    _cross_game_bond("cross_stagecraft_and_dreams", "Stagecraft & Dreams", ["misha","lyney"], ["HSR","GI"], "A dreamer and a magician whose worlds are built from wonder, performance and a little misdirection.", "A velvet curtain opens to reveal both portraits.", "serious"),
    _cross_game_bond("cross_interstellar_justice", "Interstellar Justice", ["hanya","zhuyuan"], ["HSR","ZZZ"], "Dedicated law enforcers from very different systems, united by duty and the paperwork that follows.", "A luminous case file locks into place between them.", "serious"),
    _cross_game_bond("cross_automaton_enforcement", "Automaton Enforcement Unit", ["xueyi","qingyi"], ["HSR","ZZZ"], "Artificial bodies, precise judgement and a shared question of what justice means beyond the machinery.", "A mechanical iris scans both portraits.", "serious"),
    _cross_game_bond("cross_finale_of_the_sea", "Finale of the Sea", ["hysilens","furina"], ["HSR","GI"], "A dramatic oceanic performer meets a theatrical icon: every entrance deserves a proper finale.", "A curtain of shimmering water rises behind the frames.", "playful"),
    _cross_game_bond("cross_comic_hero_union", "Comic Hero Union", ["rappa","billystarlight"], ["HSR","ZZZ"], "A self-styled ninja and a heroic robot share an enthusiasm for larger-than-life action scenes.", "A manga-style speedline bursts across the display.", "playful"),
    _cross_game_bond("cross_heatwave_duo", "Heatwave Duo", ["laevatain","burnice"], ["AE","ZZZ"], "Two fire-forward specialists whose idea of turning up the heat should come with a safety briefing.", "A molten-orange halo pulses between the portraits.", "playful"),
    _cross_game_bond("cross_garden_of_recovery", "Garden of Recovery", ["ardelia","verina"], ["AE","WUWA"], "Two restorative specialists who bring calm, care and a little green life to difficult expeditions.", "A small luminous greenhouse grows around the pair.", "serious"),
)

CROSS_GAME_BONDS = CROSS_GAME_BONDS + (
    _cross_game_bond(
        "same_hsr_black_swan_kafka_jiaoqiu_acheron", "Garden of Nihility",
        ["blackswan", "kafka", "jiaoqiu", "acheron"], ["HSR"] * 4,
        "Four architects of debuffs and damage-over-time pressure, turning every enemy weakness into a carefully timed finale.",
        "A violet memory garden blooms, then fractures into a storm of black feathers.",
    ),
    _cross_game_bond(
        "same_gi_raiden_sara_kazuha_bennett", "Shogun's Grand Formation",
        ["raidenshogun", "kujousara", "kaedeharakazuha", "bennett"], ["GI"] * 4,
        "A coordinated burst window built around Raiden's energy engine, Sara's attack support, Kazuha's elemental amplification and Bennett's field.",
        "A glowing Inazuman crest forms inside a circular burst sigil.",
    ),
    _cross_game_bond(
        "same_zzz_miyabi_yanagi_soukaku_astra", "Section 6 Dossier",
        ["miyabi", "yanagi", "soukaku", "harumasa"], ["ZZZ"] * 4,
        "A four-agent Section 6 archive file: sword discipline, Anomaly pressure, ice support and precise ranged follow-up.",
        "A neon city grid lights up beneath four synchronized signal rings.",
    ),
    _cross_game_bond(
        "same_wuwa_jinhsi_zhezhi_verina_yuanwu", "Sentinel's Resonance",
        ["jinhsi", "zhezhi", "verina", "yuanwu"], ["WUWA"] * 4,
        "A coordinated-attack formation that supports Jinhsi's Incandescence cycle with amplification, sustain and off-field hits.",
        "A radiant sentinel sigil pulses as four spectral echoes orbit it.",
    ),
    _cross_game_bond(
        "same_ae_laevatain_wulfgard_akekuri_ardelia", "Melt Queen Expedition",
        ["laevatain", "wulfgard", "akekuri", "ardelia"], ["AE"] * 4,
        "A complete Heat-focused expedition: Wulfgard builds Heat, Akekuri supports SP flow and Ardelia keeps the squad standing behind Laevatain.",
        "A molten expedition crest unfolds over a four-point tactical map.",
    ),
    _cross_game_bond(
        "multi_healers_five_worlds", "The Fivefold Lifeline",
        ["bailu", "baizhu", "verina", "rina", "ardelia"],
        ["HSR", "GI", "WUWA", "ZZZ", "AE"],
        "Five restorative specialists from five worlds share one mission: nobody gets left behind.",
        "Five colored streams converge into one protective constellation.",
    ),
    _cross_game_bond(
        "multi_commanders_five_worlds", "The Multiverse Command Table",
        ["jingyuan", "jean", "jiyan", "zhuyuan", "endministrator"],
        ["HSR", "GI", "WUWA", "ZZZ", "AE"],
        "Five decisive leaders and field commanders bring order, planning and responsibility to very different worlds.",
        "A five-point star map connects the commanders around a shared table.",
    ),
    _cross_game_bond(
        "multi_performers_four_worlds", "Curtain Call Across Worlds",
        ["robin", "furina", "ciaccona", "astrayao"],
        ["HSR", "GI", "WUWA", "ZZZ"],
        "A singer, a theatrical star, a violinist and an idol prove that every universe deserves a spectacular encore.",
        "A cosmic stage opens with a ribbon of notes and spotlights.",
        "playful",
    ),
    # Verified in-world organizations: these are canon faction/crew records.
    _cross_game_bond(
        "same_hsr_stellaron_hunters", "Stellaron Hunter Dossier",
        ["kafka", "silverwolf", "blade", "firefly"], ["HSR"] * 4,
        "Four known Stellaron Hunters bound by Elio's scripts: infiltration, pursuit, combat and the search for a future beyond predetermined fate.",
        "A sealed Stellaron file opens beneath a branching script of red stars.",, bond_type="CANON FACTION"
    ),
    _cross_game_bond(
        "same_hsr_astral_express", "Astral Express Crew",
        ["himeko", "welt", "march7th", "danheng"], ["HSR"] * 4,
        "The Express's core companions share the Trailblaze: Himeko's navigation, Welt's experience, March's curiosity and Dan Heng's steady watch.",
        "A silver rail of starlight carries four cabin lights across the archive.",, bond_type="CANON FACTION"
    ),
    _cross_game_bond(
        "same_gi_knights_favonius", "Knights of Favonius",
        ["jean", "amber", "lisa", "kaeya"], ["GI"] * 4,
        "Four Mondstadt knights serving the same institution through leadership, reconnaissance, knowledge and intelligence.",
        "The Knights' crest forms over a map of Mondstadt.",, bond_type="CANON FACTION"
    ),
    _cross_game_bond(
        "same_wuwa_black_shores", "Black Shores Network",
        ["theshorekeeper", "camellya", "aalto", "encore"], ["WUWA"] * 4,
        "Black Shores personnel linked by their work across the Tethys system: guardianship, field testing, intelligence and consultation.",
        "A Tethys-like data ocean illuminates four connected signal points.",, bond_type="CANON FACTION"
    ),
    _cross_game_bond(
        "same_zzz_cunning_hares", "Cunning Hares Case File",
        ["nicole", "anby", "billy", "nekomata"], ["ZZZ"] * 4,
        "A found-family odd-job agency whose members take Hollow commissions and rely on one another to see difficult jobs through.",
        "A New Eridu case board connects four agent dossiers with a single contract seal.",, bond_type="CANON FACTION"
    ),
    # Serious ASTRIX thematic Bonds: these are cross-world parallels, not canon ties.
    _cross_game_bond(
        "multi_research_minds_trio", "The Living Research Archive",
        ["ruanmei", "nahida", "alhaitham"], ["HSR", "GI", "GI"],
        "Three analytical minds who study life, knowledge and systems from radically different disciplines; their shared thread is rigorous inquiry, not a shared organization.",
        "A layered research diagram grows into a luminous three-point archive seal.",, bond_type="CROSS-WORLD THEME"
    ),
    _cross_game_bond(
        "multi_memory_guardians_trio", "Keepers of the Unwritten",
        ["march7th", "blackswan", "theshorekeeper"], ["HSR", "HSR", "WUWA"],
        "A memory-seeker, a Memokeeper and a guardian of the Tethys system meet around preservation, recovered identity and the weight of the past.",
        "Three memory fragments orbit a quiet central star.",, bond_type="CROSS-WORLD THEME"
    ),
    _cross_game_bond(
        "multi_justice_trio", "The Weight of the Law",
        ["hanya", "jean", "zhuyuan"], ["HSR", "GI", "ZZZ"],
        "Three public servants carry the burden of order in very different systems: adjudication, civic protection and Hollow-related law enforcement.",
        "Three jurisdiction seals align over a shared balance of light.",, bond_type="CROSS-WORLD THEME"
    ),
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


BOND_MEMBER_ALIASES = {
    "raiden": "raidenshogun",
    "kazuha": "kaedeharakazuha",
    "astra": "astrayao",
    "shorekeeper": "theshorekeeper",
}


def _archaeology_bond_buff(bond: dict) -> dict:
    """Translate a Bond's shared identity into small, non-combat Museum perks."""
    identity = " ".join((
        str(bond.get("name", "")),
        str(bond.get("shared_theme", "")),
    )).lower()
    style = bond.get("bond_style", "serious")

    if style == "playful" or any(
        word in identity for word in ("merchant", "scam", "hustle", "debt", "trickery", "procurement")
    ):
        # Risk-takers and resourceful troublemakers are good at finding value.
        return {"luck_mult": 0.025, "coin_mult": 0.015}
    if any(
        word in identity for word in ("memory", "research", "archive", "scholar", "knowledge", "story")
    ):
        # Researchers and keepers notice details others miss.
        return {"luck_mult": 0.02, "synergy_flat": 0.025}
    if any(
        word in identity for word in ("guardian", "aegis", "healer", "clinic", "recovery", "restorative", "protection")
    ):
        # Careful guardians preserve fragile finds and uncover sealed caches.
        return {"geode_chance": 0.025, "bonus_fragment_chance": 0.02}
    if any(
        word in identity for word in ("commander", "justice", "enforcement", "dispatch", "duty")
    ):
        # Organizers make expeditions more efficient and reliable.
        return {"coin_mult": 0.02, "geode_chance": 0.015}
    if any(
        word in identity for word in ("performer", "music", "stage", "showtime", "chorus")
    ):
        return {"luck_mult": 0.02, "bonus_fragment_chance": 0.02}
    # General multiverse discoveries give a modest exploration bonus.
    return {"luck_mult": 0.02, "bonus_fragment_chance": 0.015}


def _with_archaeology_effects(bonds: list[dict]) -> list[dict]:
    enriched = []
    for bond in bonds:
        item = dict(bond)
        item["archaeology_buff"] = _archaeology_bond_buff(item)
        item["combat_effect"] = False
        item["reward_type"] = "archaeology"
        enriched.append(item)
    return enriched


def get_active_cross_game_bonds(team_keys: list[str]) -> list[dict]:
    """Return active cross-game Bonds with collection and archaeology effects.

    Bonds are ASTRIX-original Museum discoveries. Their small, capped perks feed
    expedition luck, Coins, Geode chances, bonus Fragments and Museum Synergy.
    They never grant combat stats or claim source-game canon.
    """
    canonical = lambda value: BOND_MEMBER_ALIASES.get(_norm_key(value), _norm_key(value))
    present = {canonical(key) for key in (team_keys or ()) if key}
    active = [
        dict(bond) for bond in CROSS_GAME_BONDS
        if {canonical(member) for member in bond["members"]}.issubset(present)
    ]
    known_pairs = {
        frozenset(canonical(member) for member in bond["members"])
        for bond in active
    }
    try:
        from museum.astral_resonance import ASTRAL_CHARACTER_PROFILES
    except Exception:
        return _with_archaeology_effects(active)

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
                return _with_archaeology_effects(active)
    return _with_archaeology_effects(active)
