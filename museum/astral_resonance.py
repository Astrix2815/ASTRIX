"""ASTRIX-native Astral Resonance database and weapon-fit engine.

This module deliberately owns ASTRIX's recommendations and scoring. External
game data is used only to verify a character's legal weapon family and to
cross-check the underlying item identity; source-game build rankings/stats are
not imported as ASTRIX scores.
"""
from __future__ import annotations

import re
import unicodedata
from copy import deepcopy

from museum.build_guides import GUIDE_ROSTERS

RESONANCE_VERSION = "1.2.0"
SCORE_WEIGHTS = {
    "stat_fit": 0.25,
    "passive_fit": 0.30,
    "condition_uptime": 0.20,
    "role_fit": 0.15,
    "flexibility": 0.10,
}

# Weapon families are game-specific compatibility locks. A candidate from a
# different family is rejected before scoring; there is no score penalty path.
GAME_WEAPON_FAMILIES = {
    "HSR": ("Destruction", "Hunt", "Erudition", "Harmony", "Nihility",
            "Preservation", "Abundance", "Remembrance", "Elation"),
    "GI": ("Sword", "Claymore", "Polearm", "Bow", "Catalyst"),
    "WUWA": ("Sword", "Broadblade", "Gauntlets", "Pistols", "Rectifier"),
    "ZZZ": ("Attack", "Stun", "Anomaly", "Support", "Defense", "Rupture", "Armorer"),
    "AE": ("Sword", "Greatsword", "Polearm", "Handcannon", "Arts Unit"),
}

# These are ASTRIX design profiles. They are not copies of game tier lists.
# weapon_class is the only source-game constraint; roles, focus and scoring
# rationale are authored for the ASTRIX Museum economy.
ASTRAL_CHARACTER_PROFILES = {
    "acheron": {
        "game": "HSR", "weapon_class": "Nihility", "role": "Burst Carry",
        "focus": ("burst", "debuff", "crit", "finisher"),
        "stat_priority": ("Burst Power", "Critical", "Debuff Strength", "Consistency"),
        "signature": "Along the Passing Shore",
        "alternatives": ("Good Night and Sleep Well", "Incessant Rain",
                         "Before the Tutorial Mission Starts", "Resolution Shines As Pearls of Sweat",
                         "Eyes of the Prey"),
        "signature_note": "Peak finisher profile; accelerates the ASTRIX burst loop.",
        "bond": "Perfect Synchronization",
    },
    "aglaea": {
        "game": "HSR", "weapon_class": "Remembrance", "role": "Summon Carry",
        "focus": ("summon", "speed", "multi_hit", "crit"),
        "stat_priority": ("Summon Output", "Speed", "Critical", "Uptime"),
        "signature": "Time Woven Into Gold",
        "alternatives": ("Sweat Now, Cry Less", "Victory In a Blink",
                         "Memory's Curtain Never Falls"),
        "signature_note": "Raises the tempo and output of the summon-focused playstyle.",
        "bond": "Thread of the First Dawn",
    },
    "aha": {
        "game": "HSR", "weapon_class": "Elation", "role": "Chaos / Combo Carry",
        "focus": ("elation", "combo", "random", "team_trigger"),
        "stat_priority": ("Elation Output", "Combo Frequency", "Team Trigger Rate"),
        "signature": 'Upon the First Echo of "Aha"',
        "alternatives": ("Mushy Shroomy's Adventures", "Elation Brimming With Blessings",
                         "Today's Good Luck"),
        "signature_note": "Amplifies the ASTRIX combo-and-surprise identity.",
        "bond": "A Laugh Beyond Worlds",
    },
    "anaxa": {
        "game": "HSR", "weapon_class": "Erudition", "role": "Debuff / AoE Carry",
        "focus": ("weakness", "debuff", "aoe", "skill"),
        "stat_priority": ("Debuff Coverage", "Skill Output", "Energy", "Critical"),
        "signature": "Life Should Be Cast to Flames",
        "alternatives": ("Eternal Calculus", "Today Is Another Peaceful Day",
                         "Before Dawn"),
        "signature_note": "Rewards broad debuff coverage and repeated area skills.",
        "bond": "The Scholar's Equation",
    },
    "archer": {
        "game": "HSR", "weapon_class": "Hunt", "role": "Single-Target Carry",
        "focus": ("skill", "single_target", "sp_economy", "burst"),
        "stat_priority": ("Skill Output", "Critical", "Resource Efficiency"),
        "signature": "The Hell Where Ideals Burn",
        "alternatives": ("The Finale of a Lie", "Cruising in the Stellar Sea",
                         "Sailing Towards a Second Life"),
        "signature_note": "Built around repeated high-value single-target actions.",
        "bond": "Unlimited Resonance Works",
    },
    "argenti": {
        "game": "HSR", "weapon_class": "Erudition", "role": "Wave Clear Carry",
        "focus": ("aoe", "ultimate", "energy", "multi_wave"),
        "stat_priority": ("Ultimate Output", "Energy Flow", "Critical"),
        "signature": "An Instant Before A Gaze",
        "alternatives": ("Today Is Another Peaceful Day", "Eternal Calculus",
                         "Night on the Milky Way"),
        "signature_note": "Supports repeated wide-area finishers.",
        "bond": "Ode of a Thousand Stars",
    },
    "ashveil": {
        "game": "HSR", "weapon_class": "Hunt", "role": "Follow-Up Carry",
        "focus": ("follow_up", "lightning", "crit", "single_target"),
        "stat_priority": ("Follow-Up Output", "Critical", "Action Frequency"),
        "signature": "The Finale of a Lie",
        "alternatives": ("Baptism of Pure Thought", "Cruising in the Stellar Sea"),
        "signature_note": "Rewards rapid follow-up execution chains.",
        "bond": "The Last Thunderclap",
    },
    "aventurine": {
        "game": "HSR", "weapon_class": "Preservation", "role": "Shield Support",
        "focus": ("shield", "defense", "follow_up", "team_sustain"),
        "stat_priority": ("Shield Strength", "Defense", "Team Stability"),
        "signature": "Inherently Unjust Destiny",
        "alternatives": ("Moment of Victory", "Day One of My New Life",
                         "Texture of Memories"),
        "signature_note": "Turns protection and counterattacks into a reliable team loop.",
        "bond": "Fortune's Aegis",
    },
    "blackswan": {
        "game": "HSR", "weapon_class": "Nihility", "role": "Damage-over-Time Enabler",
        "focus": ("dot", "debuff", "stack", "team_amp"),
        "stat_priority": ("Effect Hit", "DoT Output", "Speed", "Energy"),
        "signature": "Reforged Remembrance",
        "alternatives": ("Eyes of the Prey", "Good Night and Sleep Well",
                         "Before the Tutorial Mission Starts"),
        "signature_note": "Strengthens persistent damage and debuff layering.",
        "bond": "A Thousand Hidden Pages",
    },
    "blade": {
        "game": "HSR", "weapon_class": "Destruction", "role": "HP-Scaling Carry",
        "focus": ("hp", "counter", "sustain", "aoe"),
        "stat_priority": ("HP", "Critical", "Counter Frequency"),
        "signature": "The Unreachable Side",
        "alternatives": ("Flame of Blood, Blaze My Path", "A Secret Vow"),
        "signature_note": "Supports the risk-and-recovery combat rhythm.",
        "bond": "Unbroken Edge",
    },
    "boothill": {
        "game": "HSR", "weapon_class": "Hunt", "role": "Break Duelist",
        "focus": ("break", "single_target", "duel", "finisher"),
        "stat_priority": ("Break Output", "Speed", "Duel Uptime"),
        "signature": "Sailing Towards a Second Life",
        "alternatives": ("Shadowed by Night", "Cruising in the Stellar Sea"),
        "signature_note": "Improves focused target takedowns and break windows.",
        "bond": "A Bounty Never Missed",
    },
    "bronya": {
        "game": "HSR", "weapon_class": "Harmony", "role": "Action Support",
        "focus": ("team_amp", "action_advance", "crit", "tempo"),
        "stat_priority": ("Team Amplification", "Speed Tuning", "Energy"),
        "signature": "But the Battle Isn't Over",
        "alternatives": ("Past and Future", "Dance! Dance! Dance!",
                         "Memories of the Past"),
        "signature_note": "Converts team tempo into a stronger carry window.",
        "bond": "Commander's Overture",
    },
    "castorice": {
        "game": "HSR", "weapon_class": "Remembrance", "role": "Summon Burst Carry",
        "focus": ("hp", "summon", "burst", "aoe"),
        "stat_priority": ("HP", "Summon Output", "Burst Timing"),
        "signature": "Make Farewells More Beautiful",
        "alternatives": ("Sweat Now, Cry Less", "Victory In a Blink"),
        "signature_note": "Raises summon pressure and high-impact burst windows.",
        "bond": "The River Remembers",
    },
    "cerydra": {
        "game": "HSR", "weapon_class": "Harmony", "role": "Skill Amplifier",
        "focus": ("team_amp", "skill", "action_advance", "resource"),
        "stat_priority": ("Team Amplification", "Energy", "Skill Frequency"),
        "signature": "Epoch Etched in Golden Blood",
        "alternatives": ("Dance! Dance! Dance!", "Past and Future"),
        "signature_note": "Improves the team's repeated skill sequence.",
        "bond": "Crown of the Strategist",
    },
    "cipher": {
        "game": "HSR", "weapon_class": "Nihility", "role": "Stored-Damage Debuffer",
        "focus": ("debuff", "stored_damage", "team_amp", "burst"),
        "stat_priority": ("Debuff Uptime", "Stored Output", "Energy"),
        "signature": "Lies Dance on the Breeze",
        "alternatives": ("Resolution Shines As Pearls of Sweat", "Eyes of the Prey"),
        "signature_note": "Rewards team damage setup and timed release.",
        "bond": "The Hidden Ledger",
    },
    "cyrene": {
        "game": "HSR", "weapon_class": "Remembrance", "role": "Team Support",
        "focus": ("team_amp", "summon", "energy", "healing"),
        "stat_priority": ("Team Amplification", "Energy", "Uptime"),
        "signature": "This Love, Forever",
        "alternatives": ("Victory In a Blink", "Memory's Curtain Never Falls"),
        "signature_note": "Improves support uptime and multi-character coordination.",
        "bond": "Memory's Promise",
    },
    "danhengil": {
        "game": "HSR", "weapon_class": "Destruction", "role": "Skill-Point Carry",
        "focus": ("skill", "sp_economy", "burst", "single_target"),
        "stat_priority": ("Skill Output", "Critical", "Resource Efficiency"),
        "signature": "Brighter Than the Sun",
        "alternatives": ("On the Fall of an Aeon", "A Secret Vow"),
        "signature_note": "Supports enhanced skill chains without starving the team.",
        "bond": "Azure Dragon's Resolve",
    },
    "feixiao": {
        "game": "HSR", "weapon_class": "Hunt", "role": "Follow-Up Carry",
        "focus": ("follow_up", "ultimate", "speed", "single_target"),
        "stat_priority": ("Follow-Up Output", "Critical", "Action Frequency"),
        "signature": "I Venture Forth to Hunt",
        "alternatives": ("Cruising in the Stellar Sea", "Sailing Towards a Second Life"),
        "signature_note": "Rewards frequent allied actions and fast finisher cycles.",
        "bond": "The Falcon's Oath",
    },
    "firefly": {
        "game": "HSR", "weapon_class": "Destruction", "role": "Break Carry",
        "focus": ("break", "super_break", "speed", "finisher"),
        "stat_priority": ("Break Output", "Speed", "Break Window Uptime"),
        "signature": "Whereabouts Should Dreams Rest",
        "alternatives": ("On the Fall of an Aeon", "Flame of Blood, Blaze My Path"),
        "signature_note": "Focuses the ASTRIX build on reliable break windows.",
        "bond": "Complete Combustion",
    },
    "fugue": {
        "game": "HSR", "weapon_class": "Nihility", "role": "Break Enabler",
        "focus": ("break", "debuff", "team_amp", "super_break"),
        "stat_priority": ("Break Support", "Debuff Uptime", "Energy"),
        "signature": "Long Road Leads Home",
        "alternatives": ("Resolution Shines As Pearls of Sweat", "Before the Tutorial Mission Starts"),
        "signature_note": "Makes break setups more consistent for the whole squad.",
        "bond": "Foxfire Relay",
    },
    "fuxuan": {
        "game": "HSR", "weapon_class": "Preservation", "role": "Damage Mitigation",
        "focus": ("damage_share", "crit", "team_sustain", "defense"),
        "stat_priority": ("HP", "Damage Mitigation", "Team Stability"),
        "signature": "She Already Shut Her Eyes",
        "alternatives": ("Texture of Memories", "Day One of My New Life"),
        "signature_note": "Turns defensive coverage into team-wide consistency.",
        "bond": "Diviner's Sanctuary",
    },
    "himeko": {
        "game": "HSR", "weapon_class": "Erudition", "role": "Break / Follow-Up Carry",
        "focus": ("aoe", "follow_up", "break", "multi_wave"),
        "stat_priority": ("Follow-Up Output", "Critical", "Break Frequency"),
        "signature": "Night on the Milky Way",
        "alternatives": ("Before Dawn", "Today Is Another Peaceful Day"),
        "signature_note": "Rewards repeated wave clears and break-triggered attacks.",
        "bond": "Astral Express Salute",
    },
    "hyacine": {
        "game": "HSR", "weapon_class": "Remembrance", "role": "Healing Support",
        "focus": ("healing", "hp", "summon", "team_sustain"),
        "stat_priority": ("Healing Output", "HP", "Uptime"),
        "signature": "Long May Rainbows Adorn the Sky",
        "alternatives": ("Memory's Curtain Never Falls", "Victory In a Blink"),
        "signature_note": "Balances sustain with persistent summon support.",
        "bond": "Little Ica's Shelter",
    },
    "jingyuan": {
        "game": "HSR", "weapon_class": "Erudition", "role": "Follow-Up Carry",
        "focus": ("follow_up", "lightning", "crit", "action_advance"),
        "stat_priority": ("Follow-Up Output", "Critical", "Action Timing"),
        "signature": "Before Dawn",
        "alternatives": ("Today Is Another Peaceful Day", "Eternal Calculus"),
        "signature_note": "Raises the payoff of coordinated follow-up strikes.",
        "bond": "Lightning-Lord's Decree",
    },
    "silverwolf": {
        "game": "HSR", "weapon_class": "Nihility", "role": "Debuff / Utility Support",
        "focus": ("debuff", "defense_shred", "team_amp", "weakness"),
        "stat_priority": ("Debuff Uptime", "Energy", "Team Utility"),
        "signature": "Incessant Rain",
        "alternatives": ("Before the Tutorial Mission Starts", "Resolution Shines As Pearls of Sweat",
                         "Eyes of the Prey"),
        "signature_note": "Rewards consistent debuff application and team setup.",
        "bond": "Punklorde Protocol",
    },
    "sw999": {
        "game": "HSR", "weapon_class": "Elation", "role": "Elation Combo Support",
        "focus": ("elation", "combo", "team_trigger", "resource"),
        "stat_priority": ("Elation Output", "Team Trigger Rate", "Resource Flow"),
        "signature": "Welcome to the Cosmic City",
        "alternatives": (
            "Today's Good Luck", "Mushy Shroomy's Adventures",
            "A Little Getaway", "Upon the First Echo of \"Aha\"",
            "Admin Overflow Override",
        ),
        "signature_note": "Silver Wolf Lv.999's official in-game Signature Light Cone; the ASTRIX score remains a compatibility model, not a source-game DPS simulation.",
        "bond": "Root Access: Perfect Synchronization",
    },
    "sunday": {
        "game": "HSR", "weapon_class": "Harmony", "role": "Turn-Tempo Support",
        "focus": ("action_advance", "team_amp", "summon", "energy"),
        "stat_priority": ("Team Amplification", "Energy", "Speed Tuning"),
        "signature": "A Grounded Ascent",
        "alternatives": ("But the Battle Isn't Over", "Past and Future", "Dance! Dance! Dance!"),
        "signature_note": "Supports tempo control and stronger carry turns.",
        "bond": "Choir of the Last Dawn",
    },
    "sparkle": {
        "game": "HSR", "weapon_class": "Harmony", "role": "Skill-Point Support",
        "focus": ("sp_economy", "crit", "action_advance", "team_amp"),
        "stat_priority": ("Critical Support", "Skill-Point Flow", "Speed"),
        "signature": "Earthly Escapade",
        "alternatives": ("Dance! Dance! Dance!", "Past and Future", "Carve the Moon, Weave the Clouds"),
        "signature_note": "Turns resource headroom into more flexible carry turns.",
        "bond": "The Masked Encore",
    },
    "ruanmei": {
        "game": "HSR", "weapon_class": "Harmony", "role": "Break / Team Amplifier",
        "focus": ("break", "team_amp", "uptime", "debuff"),
        "stat_priority": ("Break Support", "Energy", "Buff Uptime"),
        "signature": "Past Self in Mirror",
        "alternatives": ("Memories of the Past", "Meshing Cogs", "Dance! Dance! Dance!"),
        "signature_note": "Raises team efficiency and keeps amplification online.",
        "bond": "Resonant Refrain",
    },
    "kafka": {
        "game": "HSR", "weapon_class": "Nihility", "role": "DoT Detonator",
        "focus": ("dot", "detonate", "speed", "team_amp"),
        "stat_priority": ("DoT Output", "Speed", "Detonation Frequency"),
        "signature": "Patience Is All You Need",
        "alternatives": ("Why Does the Ocean Sing", "Good Night and Sleep Well"),
        "signature_note": "Keeps damage-over-time pressure flowing between turns.",
        "bond": "Strings of Fate",
    },
    "miyabi": {
        "game": "ZZZ", "weapon_class": "Anomaly", "role": "Anomaly Burst Carry",
        "focus": ("anomaly", "ice", "burst", "team_trigger"),
        "stat_priority": ("Anomaly Output", "Critical", "Anomaly Build Speed"),
        "signature": "Hailstorm Shrine",
        "alternatives": ("Fusion Compiler", "Timeweaver", "Weeping Gemini"),
        "signature_note": "Accelerates anomaly setup and controlled burst release.",
        "bond": "Frostfall Synchrony",
    },
    "furina": {
        "game": "GI", "weapon_class": "Sword", "role": "HP-Swing Support",
        "focus": ("hp", "team_amp", "off_field", "energy"),
        "stat_priority": ("HP", "Energy", "Team Amplification"),
        "signature": "Splendor of Tranquil Waters",
        "alternatives": ("Fleuve Cendre Ferryman", "Festering Desire", "Favonius Sword"),
        "signature_note": "Links HP changes to sustained team amplification.",
        "bond": "Tidebound Encore",
    },
    "raiden": {
        "game": "GI", "weapon_class": "Polearm", "role": "Energy Burst Carry",
        "focus": ("energy", "burst", "team_amp", "electro"),
        "stat_priority": ("Energy", "Burst Output", "Critical"),
        "signature": "Engulfing Lightning",
        "alternatives": ("The Catch", "Skyward Spine", "Wavebreaker's Fin"),
        "signature_note": "Converts energy investment into a stronger burst cycle.",
        "bond": "Unbroken Thunder",
    },
    "nahida": {
        "game": "GI", "weapon_class": "Catalyst", "role": "Reaction Enabler",
        "focus": ("reaction", "team_amp", "elemental_mastery", "off_field"),
        "stat_priority": ("Reaction Mastery", "Team Amplification", "Uptime"),
        "signature": "A Thousand Floating Dreams",
        "alternatives": ("Sacrificial Fragments", "The Widsith", "Mappa Mare"),
        "signature_note": "Improves reaction consistency and team-wide setup.",
        "bond": "Dreamseed Network",
    },
    "zhongli": {
        "game": "GI", "weapon_class": "Polearm", "role": "Shield / Debuff Support",
        "focus": ("shield", "defense", "debuff", "team_sustain"),
        "stat_priority": ("Shield Strength", "HP", "Debuff Uptime"),
        "signature": "Vortex Vanquisher",
        "alternatives": ("Black Tassel", "Favonius Lance", "The Catch"),
        "signature_note": "Turns defensive uptime into stable team pressure.",
        "bond": "Jade Mountain Ward",
    },
    "arlecchino": {
        "game": "GI", "weapon_class": "Polearm", "role": "Field Carry",
        "focus": ("basic_attack", "burst", "crit", "fire"),
        "stat_priority": ("Critical", "Attack", "Field Time Output"),
        "signature": "Crimson Moon's Semblance",
        "alternatives": ("White Tassel", "Deathmatch", "Staff of Homa"),
        "signature_note": "Rewards sustained on-field pressure and clean finishers.",
        "bond": "Crimson Oath",
    },
    "mavuika": {
        "game": "GI", "weapon_class": "Claymore", "role": "Burst / Field Carry",
        "focus": ("burst", "fire", "basic_attack", "team_trigger"),
        "stat_priority": ("Critical", "Attack", "Burst Readiness"),
        "signature": "A Thousand Blazing Suns",
        "alternatives": ("Serpent Spine", "Beacon of the Reed Sea", "Wolf's Gravestone"),
        "signature_note": "Supports high-impact burst and sustained field windows.",
        "bond": "Sunfire Circuit",
    },
    "neuvillette": {
        "game": "GI", "weapon_class": "Catalyst", "role": "Charged Carry",
        "focus": ("charged_attack", "hp", "water", "sustain"),
        "stat_priority": ("HP", "Critical", "Charged Output"),
        "signature": "Tome of the Eternal Flow",
        "alternatives": ("Prototype Amber", "Sacrificial Jade", "The Widsith"),
        "signature_note": "Supports charged output while smoothing resource flow.",
        "bond": "Tidal Verdict",
    },
    "camellya": {
        "game": "WUWA", "weapon_class": "Sword", "role": "Basic Attack Carry",
        "focus": ("basic_attack", "havoc", "field_time", "crit"),
        "stat_priority": ("Critical", "Basic Attack Output", "Havoc Bonus"),
        "signature": "Red Spring",
        "alternatives": ("Emerald of Genesis", "Commando of Conviction", "Lunar Cutter"),
        "signature_note": "Optimizes sustained basic-attack windows.",
        "bond": "Blooming Havoc",
    },
    "shorekeeper": {
        "game": "WUWA", "weapon_class": "Rectifier", "role": "Team Sustain Support",
        "focus": ("healing", "team_amp", "energy", "crit_support"),
        "stat_priority": ("Energy", "Healing", "Team Amplification"),
        "signature": "Stellar Symphony",
        "alternatives": ("Variation", "Rectifier of Voyager", "Comet Flare"),
        "signature_note": "Improves team uptime while keeping support actions reliable.",
        "bond": "Shoreline Constellation",
    },
    "changli": {
        "game": "WUWA", "weapon_class": "Sword", "role": "Skill Burst Carry",
        "focus": ("skill", "fusion", "burst", "quick_swap"),
        "stat_priority": ("Skill Output", "Critical", "Swap Efficiency"),
        "signature": "Blazing Brilliance",
        "alternatives": ("Emerald of Genesis", "Commando of Conviction"),
        "signature_note": "Rewards skill-heavy quick-swap rotations.",
        "bond": "Flame's Refrain",
    },
    "carlotta": {
        "game": "WUWA", "weapon_class": "Pistols", "role": "Skill Burst Carry",
        "focus": ("skill", "glacio", "burst", "crit"),
        "stat_priority": ("Skill Output", "Critical", "Energy"),
        "signature": "The Last Dance",
        "alternatives": ("Static Mist", "Pistols of Voyager", "Undying Flame"),
        "signature_note": "Focuses the build on high-value skill bursts.",
        "bond": "Last Waltz",
    },
    "jinhsi": {
        "game": "WUWA", "weapon_class": "Broadblade", "role": "Coordinated Burst Carry",
        "focus": ("coordinated_attack", "skill", "spectro", "burst"),
        "stat_priority": ("Skill Output", "Coordinated Output", "Critical"),
        "signature": "Ages of Harvest",
        "alternatives": ("Lustrous Razor", "Autumntrace", "Broadblade of Voyager"),
        "signature_note": "Rewards coordinated damage and skill conversion windows.",
        "bond": "Celestial Convergence",
    },
    "ellen": {
        "game": "ZZZ", "weapon_class": "Attack", "role": "Critical Field Carry",
        "focus": ("ice", "basic_attack", "crit", "field_time"),
        "stat_priority": ("Critical", "Attack", "Ice Output"),
        "signature": "Deep Sea Visitor",
        "alternatives": ("The Brimstone", "Starlight Engine", "Cannon Rotor"),
        "signature_note": "Supports repeatable field damage and critical consistency.",
        "bond": "Frostbite Rush",
    },
    "caesar": {
        "game": "ZZZ", "weapon_class": "Defense", "role": "Shield / Team Support",
        "focus": ("shield", "team_amp", "interrupt", "team_sustain"),
        "stat_priority": ("Impact", "Shield Uptime", "Team Amplification"),
        "signature": "Tusks of Fury",
        "alternatives": ("Original Transmorpher", "Spring Embrace", "Bunny Band"),
        "signature_note": "Improves team protection and safe offensive windows.",
        "bond": "Calydon Bastion",
    },
    "astra": {
        "game": "ZZZ", "weapon_class": "Support", "role": "Team Amplifier",
        "focus": ("team_amp", "energy", "quick_assist", "off_field"),
        "stat_priority": ("Energy", "Team Amplification", "Uptime"),
        "signature": "Elegant Vanity",
        "alternatives": ("Weeping Cradle", "Kaboom the Cannon", "Slice of Time"),
        "signature_note": "Keeps team-wide amplification available with low field time.",
        "bond": "Lyra's Overture",
    },
    "laevatain": {
        "game": "AE", "weapon_class": "Sword", "role": "Heat Burst Carry",
        "focus": ("heat", "basic_attack", "burst", "ultimate"),
        "stat_priority": ("Heat Output", "Basic Attack Output", "Ultimate Readiness"),
        "signature": "Forgeborn Scathe",
        "alternatives": ("Umbral Torch", "White Night Nova", "Wave Tide", "Fortmaker"),
        "signature_note": "A sword built around Heat pressure and the post-Ultimate attack window.",
        "bond": "Ashen Crown",
    },
    "endministrator": {
        "game": "AE", "weapon_class": "Sword", "role": "Physical Setup / Carry",
        "focus": ("physical", "crush", "vulnerability", "team_combo"),
        "stat_priority": ("Physical Output", "Combo Frequency", "Team Setup"),
        "signature": "Grand Vision",
        "alternatives": (
            "Eminent Repute", "Sundering Steel", "Rapid Ascent",
            "Contingent Measure", "Originium Protocol Armament",
        ),
        "signature_note": "Endministrator's official signature Sword; its ASTRIX score is a fit model, not a source-game damage simulation.",
        "bond": "Origin's Mandate",
    },
    "perlica": {
        "game": "AE", "weapon_class": "Arts Unit", "role": "Arts Support",
        "focus": ("arts", "team_amp", "energy", "reaction"),
        "stat_priority": ("Arts Output", "Team Amplification", "Energy"),
        "signature": None,
        "primary_fit": "Stanza of Memorials",
        "signature_mode": "astrix_generated",
        "alternatives": (
            "Detonation Unit", "Wild Wanderer", "Oblivion",
            "Type 42: Solemn Phalanx", "Endfield Logistics Armament",
        ),
        "primary_fit_note": "ASTRIX Primary Fit for Perlica's support role, selected from real Arts Unit weapons; not a source-game Signature.",
        "bond": "Logistics of Light",
    },
}

# Version 7.3 Genshin build profiles. These recommendations are sourced from
# current character guides; ASTRIX weapon-fit scores remain separate from game DPS rankings.
ASTRAL_CHARACTER_PROFILES.update({
    "robin": {
        "game": "HSR", "weapon_class": "Harmony",
        "role": "Concert Team Support",
        "focus": ("team_amp", "action_advance", "energy", "coordinated_attack"),
        "stat_priority": ("Team Amplification", "Energy", "Uptime"),
        "signature": "Flowing Nightglow",
        "alternatives": ("For Tomorrow's Journey", "But the Battle Isn't Over", "Past and Future"),
        "signature_note": "Catalogued Robin signature Light Cone; supports the team-wide Concerto and coordinated-hit play pattern.",
        "equipment_sets": (
            "Musketeer of Wild Wheat",
            "Lushaka, the Sunken Seas",
        ),
        "bond": "A Song Beyond the Stars",
    },
    "robinsummer": {
        "game": "HSR", "weapon_class": "Remembrance",
        "role": "Summer Remembrance Support",
        "focus": ("summon", "team_amp", "energy", "action_advance", "coordinated_attack"),
        "stat_priority": ("Energy", "Team Amplification", "Ultimate Uptime"),
        "signature": "Rise and Sing",
        "alternatives": ("Long May Rainbows Adorn the Sky", "Memory's Curtain Never Falls", "Victory In a Blink"),
        "signature_note": "Robin Summeretto's separate Remembrance signature entry from the ASTRIX character catalogue.",
        "equipment_sets": (
            "World-Remaking Deliverer",
            "Amphoreus, The Eternal Land",
        ),
        "situational_recommendations": (
            "Keep Summer Songbirds active and prioritize Energy / Ultimate uptime for team support.",
            "Use the Remembrance weapon family only; do not share Robin's Harmony Light Cone recommendations.",
        ),
        "bond": "Summer Songbirds",
    },
    "anastasya": {
        "game": "GI", "weapon_class": "Bow",
        "role": "Cryo Main DPS / Off-field Stellar Glimmer Support",
        "focus": ("cryo", "stellar_conduct", "stellar_swirl", "team_amp", "off_field", "crit"),
        "stat_priority": ("CRIT Rate / CRIT DMG", "ATK%", "Energy Recharge to rotation requirement", "Elemental Mastery"),
        "signature": "Silverdawn",
        "alternatives": ("Breezeborne Refrain", "Elegy for the End", "Polar Star", "The First Great Magic", "Skyward Harp", "Aqua Simulacra", "Thundering Pulse", "Jade Vista", "Favonius Warbow"),
        "signature_note": "Silverdawn is her signature and strong for personal damage; Breezeborne Refrain and Elegy for the End can provide stronger team-wide support value in support teams.",
        "bond": "Crown of the Pale Star",
        "equipment_sets": (
            "4pc Disenchantment in Deep Shadow — Stellar-Conduct personal damage",
            "4pc Epochal Advent — Cryo / Stellar Glimmer damage alternative",
            "4pc Heart of the Furnace — off-field Stellar Glimmer team support",
            "4pc Tenacity of the Millelith — ATK support when no teammate already holds it",
        ),
        "main_stats": {"Sands": "ATK% (or ER% if needed)", "Goblet": "ATK%", "Circlet": "CRIT Rate / CRIT DMG"},
        "substat_priority": ("CRIT Rate / CRIT DMG", "ATK%", "Energy Recharge to rotation requirement", "Elemental Mastery"),
        "recommended_team": ("Anastasya", "Danica", "Yae Miko", "Odette"),
        "alternative_teams": (
            ("Mitya", "Anastasya", "Danica", "Odette"),
            ("Sandrone", "Anastasya", "Danica", "Odette"),
        ),
        "situational_recommendations": (
            "Hold Skill / Honor for on-field DPS; Tap Skill / Love for off-field support.",
            "Use ATK% / ATK% / CRIT for the on-field baseline; adjust Energy Recharge to the team rotation.",
        ),
    },
    "danica": {
        "game": "GI", "weapon_class": "Claymore",
        "role": "Electro Stellar-Conduct Support / Shielder",
        "focus": ("electro", "stellar_conduct", "team_amp", "shield", "debuff", "off_field"),
        "stat_priority": ("Energy Recharge to rotation requirement", "ATK%", "Flat ATK", "CRIT Rate if using Favonius"),
        "signature": "Torrents of Spring",
        "alternatives": ("Favonius Greatsword", "Ultimate Overlord's Mega Magic Sword", "Blazing Lionfang", "A Thousand Blazing Suns", "Blade of Atonement", "Wolf's Gravestone", "Skyward Pride"),
        "signature_note": "Torrents of Spring is her signature claymore and eases the ATK requirement; Favonius Greatsword is a strong choice when the team needs Energy.",
        "bond": "Winter Palace Royal Guard",
        "equipment_sets": (
            "4pc Tenacity of the Millelith — default off-field ATK and Shield Strength support",
            "4pc Heart of the Furnace — use when no teammate already provides its non-stacking team bonus",
            "4pc Noblesse Oblige — fallback team ATK buff",
            "4pc Disenchantment in Deep Shadow — on-field Cleaner damage option, mainly with investment",
        ),
        "main_stats": {"Sands": "ATK% or ER%", "Goblet": "ATK%", "Circlet": "ATK% (support) / CRIT (on-field)"},
        "substat_priority": ("Energy Recharge to rotation requirement", "ATK%", "Flat ATK", "CRIT Rate if using Favonius"),
        "recommended_team": ("Anastasya", "Danica", "Yae Miko", "Odette"),
        "alternative_teams": (
            ("Sandrone", "Danica", "Yae Miko", "Odette"),
            ("Wriothesley", "Danica", "Fischl", "Odette"),
        ),
        "situational_recommendations": (
            "Royal Guard support is the default role: maintain Storm Anchor, shield the team, and refresh Burst ATK buff.",
            "Use ATK% / ATK% / ATK% for support; switch Sands to ER% when Burst cannot be maintained.",
            "Do not stack multiple copies of Heart of the Furnace's non-stacking team-wide bonus.",
        ),
    },
})

PROFILE_NAME_ALIASES = {
    "aha": "Aha",
    "miyabi": "Miyabi",
    "shorekeeper": "The Shorekeeper",
    "ellen": "Ellen",
    "fugue": "Tingyun Fugue",
    "astra": "Astra Yao",
    "raiden": "Raiden Shogun",
    "danhengil": "Dan Heng Imbibitor Lunae",
    "robinsummer": "Robin Summeretto",
    "robin": "Robin",
    "sw999": "Silver Wolf Lv 999",
}

# Build the complete directory from the maintained roster index.
# A character without a verified weapon family remains searchable but is never
# offered an incompatible weapon. Add a profile here only after class checking.
def _norm(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _slug(value: str) -> str:
    return _norm(value)


CHARACTER_DIRECTORY = {}
for _game, _names in GUIDE_ROSTERS.items():
    for _name in _names:
        _slug_name = _slug(_name)
        CHARACTER_DIRECTORY[f"{_game}:{_slug_name}"] = {
            "slug": _slug_name, "name": _name, "game": _game,
            "weapon_class": None, "status": "weapon_family_pending",
        }
for _slug_key, _profile in ASTRAL_CHARACTER_PROFILES.items():
    _profile = deepcopy(_profile)
    _canonical_name = PROFILE_NAME_ALIASES.get(_slug_key, _slug_key)
    _canonical_slug = _slug(_canonical_name)
    _game = _profile["game"]
    _directory_key = f"{_game}:{_canonical_slug}"
    _profile["slug"] = _canonical_slug
    _profile["status"] = "astrix_curated"
    _profile.setdefault("signature_mode", "curated")
    _profile["sources"] = {
        "HSR": "https://www.prydwen.gg/star-rail/characters",
        "GI": "https://keqingmains.com/",
        "WUWA": "https://www.prydwen.gg/wuthering-waves/characters",
        "ZZZ": "https://www.prydwen.gg/zenless/characters",
        "AE": "https://www.enfieldbuild.com/builds",
    }.get(_game)
    _base = CHARACTER_DIRECTORY.get(_directory_key, {
        "slug": _canonical_slug, "name": _canonical_name, "game": _game
    })
    CHARACTER_DIRECTORY[_directory_key] = {**_base, **_profile}


def get_character_profile(query: str) -> dict | None:
    raw = str(query or "").strip()
    if not raw:
        return None
    game = None
    lowered = raw.lower()
    prefixes = {
        "hsr": "HSR", "star rail": "HSR", "gi": "GI",
        "genshin": "GI", "genshin impact": "GI",
        "wuwa": "WUWA", "wuthering waves": "WUWA",
        "zzz": "ZZZ", "zenless": "ZZZ", "zenless zone zero": "ZZZ",
        "ae": "AE", "endfield": "AE", "arknights endfield": "AE",
    }
    for prefix, code in sorted(prefixes.items(), key=lambda item: len(item[0]), reverse=True):
        if lowered.startswith(prefix + " "):
            game = code
            raw = raw[len(prefix):].strip()
            break
    key = _norm(raw)
    alias_name = PROFILE_NAME_ALIASES.get(key)
    if alias_name:
        key = _norm(alias_name)
    matches = [
        item for item in CHARACTER_DIRECTORY.values()
        if (not game or item["game"] == game)
        and _norm(item["name"]) == key
    ]
    if not matches:
        matches = [
            item for item in CHARACTER_DIRECTORY.values()
            if (not game or item["game"] == game)
            and key
            and (key in _norm(item["name"]) or _norm(item["name"]) in key)
        ]
    if len(matches) != 1:
        return None
    return deepcopy(matches[0])



# HSR character Path is the Light Cone compatibility lock. The index below
# was checked against a current character-path reference; unresolved variants
# deliberately remain blocked until their Path is confirmed.
HSR_WEAPON_CLASS_INDEX = {
    "Acheron": "Nihility", "Aglaea": "Remembrance", "Aha": "Elation",
    "March 7th Evernight": "Remembrance",
    "Anaxa": "Erudition", "Archer": "Hunt", "Argenti": "Erudition",
    "Arlan": "Destruction", "Ashveil": "Hunt", "Asta": "Harmony",
    "Aventurine": "Preservation", "Aventurine Waveflair": "Elation",
    "Bailu": "Abundance", "Black Swan": "Nihility", "Blade": "Destruction",
    "Boothill": "Hunt", "Bronya": "Harmony", "Castorice": "Remembrance",
    "Cerydra": "Harmony", "Cipher": "Nihility", "Clara": "Destruction",
    "Cyrene": "Remembrance", "Dan Heng": "Hunt",
    "Dan Heng Imbibitor Lunae": "Destruction",
    "Dan Heng Permansor Terrae": "Preservation", "Dr Ratio": "Hunt",
    "Evanescia": "Elation", "Feixiao": "Hunt", "Firefly": "Destruction",
    "Fu Xuan": "Preservation", "Gallagher": "Abundance",
    "Gepard": "Preservation", "Gilgamesh": "Destruction",
    "Guinaifen": "Nihility", "Hanya": "Harmony", "Herta": "Erudition",
    "Himeko": "Erudition", "Himeko Nova": "Erudition", "Hook": "Destruction",
    "Huohuo": "Abundance", "Hyacine": "Remembrance", "Hysilens": "Nihility",
    "Jade": "Erudition", "Jiaoqiu": "Nihility", "Jing Yuan": "Erudition",
    "Jingliu": "Destruction", "Kafka": "Nihility", "Lingsha": "Abundance",
    "Luka": "Nihility", "Luocha": "Abundance", "Lynx": "Abundance",
    "March 7th": "Preservation", "March 7th The Hunt": "Hunt",
    "Misha": "Destruction", "Mortenax Blade": "Nihility", "Moze": "Hunt",
    "Mydei": "Destruction", "Natasha": "Abundance", "Pearl": "Elation",
    "Pela": "Nihility", "Phainon": "Destruction", "Qingque": "Erudition",
    "Rappa": "Erudition", "Rin Tohsaka": "Erudition", "Robin": "Harmony",
    "Robin Summeretto": "Remembrance", "Ruan Mei": "Harmony",
    "Saber": "Destruction", "Sampo": "Nihility", "Seele": "Hunt",
    "Serval": "Erudition", "Silver Wolf": "Nihility",
    "Silver Wolf Lv 999": "Elation", "Sparkle": "Harmony",
    "Sparxie": "Elation", "Sunday": "Harmony", "Sushang": "Hunt",
    "The Dahlia": "Nihility", "The Herta": "Erudition",
    "Tingyun": "Harmony", "Tingyun Fugue": "Nihility",
    "Topaz and Numby": "Hunt", "Trailblazer Destruction": "Destruction",
    "Trailblazer Elation": "Elation", "Trailblazer Harmony": "Harmony",
    "Trailblazer Preservation": "Preservation",
    "Trailblazer Remembrance": "Remembrance", "Tribbie": "Harmony",
    "Welt": "Nihility", "Xueyi": "Destruction", "Yanqing": "Hunt",
    "Yao Guang": "Elation", "Yukong": "Harmony", "Yunli": "Destruction",
}
HSR_CLASS_DEFAULTS = {
    "Destruction": ("Carry", ("burst", "single_target", "aoe"), ("Burst Output", "Critical", "Uptime")),
    "Hunt": ("Precision Carry", ("single_target", "crit", "finisher"), ("Critical", "Single-Target Output", "Speed")),
    "Erudition": ("Area Carry", ("aoe", "multi_target", "ultimate"), ("Area Output", "Critical", "Energy")),
    "Harmony": ("Team Support", ("team_amp", "tempo", "energy"), ("Team Amplification", "Energy", "Uptime")),
    "Nihility": ("Debuff Specialist", ("debuff", "dot", "team_amp"), ("Debuff Uptime", "Effect Hit", "Energy")),
    "Preservation": ("Defensive Support", ("shield", "defense", "team_sustain"), ("Shield Strength", "Defense", "Uptime")),
    "Abundance": ("Healing Support", ("healing", "hp", "team_sustain"), ("Healing Output", "HP", "Energy")),
    "Remembrance": ("Summon Specialist", ("summon", "team_amp", "burst"), ("Summon Output", "Energy", "Uptime")),
    "Elation": ("Combo Specialist", ("elation", "combo", "team_trigger"), ("Elation Output", "Combo Frequency", "Team Trigger Rate")),
}
for _item in CHARACTER_DIRECTORY.values():
    if _item["game"] == "HSR" and _item["name"] in HSR_WEAPON_CLASS_INDEX:
        _family = HSR_WEAPON_CLASS_INDEX[_item["name"]]
        _role, _focus, _priority = HSR_CLASS_DEFAULTS[_family]
        _item["weapon_class"] = _family
        if _item.get("status") != "astrix_curated":
            _item.update({
                "role": _role, "focus": _focus, "stat_priority": _priority,
                "status": "weapon_family_verified",
            })

GI_WEAPON_CLASS_INDEX = {
    "Aino": "Claymore", "Albedo": "Sword", "Alhaitham": "Sword",
    "Aloy": "Bow", "Alyosha": "Polearm", "Amber": "Bow",
    "Arataki Itto": "Claymore", "Arlecchino": "Polearm",
    "Baizhu": "Catalyst", "Barbara": "Catalyst", "Beidou": "Claymore",
    "Bennett": "Sword", "Candace": "Polearm", "Charlotte": "Catalyst",
    "Chasca": "Bow",
}
GI_WEAPON_CLASS_INDEX.update({
    "Chevreuse": "Polearm", "Chiori": "Sword", "Chongyun": "Claymore",
    "Citlali": "Catalyst", "Clorinde": "Sword", "Collei": "Bow",
    "Cyno": "Polearm", "Dehya": "Claymore", "Diluc": "Claymore",
    "Diona": "Bow", "Dori": "Claymore", "Durin": "Sword",
    "Emilie": "Polearm", "Escoffier": "Polearm", "Eula": "Claymore",
    "Faruzan": "Bow", "Fischl": "Bow", "Flins": "Polearm",
    "Freminet": "Claymore", "Gaming": "Claymore", "Ganyu": "Bow",
    "Gorou": "Bow", "Hu Tao": "Polearm", "Iansan": "Polearm",
    "Jean": "Sword", "Kachina": "Polearm", "Kaedehara Kazuha": "Sword",
    "Kaeya": "Sword", "Kamisato Ayaka": "Sword", "Kamisato Ayato": "Sword",
    "Kaveh": "Claymore", "Keqing": "Sword", "Kinich": "Claymore",
    "Kirara": "Sword", "Klee": "Catalyst", "Kujou Sara": "Bow",
    "Kuki Shinobu": "Sword", "Lan Yan": "Catalyst", "Lauma": "Catalyst",
    "Layla": "Sword", "Lisa": "Catalyst", "Lynette": "Sword",
    "Lyney": "Bow", "Mika": "Polearm", "Mona": "Catalyst",
    "Mualani": "Catalyst", "Navia": "Claymore", "Nilou": "Sword",
    "Ningguang": "Catalyst", "Noelle": "Claymore", "Ororon": "Bow",
    "Qiqi": "Sword", "Razor": "Claymore", "Rosaria": "Polearm",
    "Sangonomiya Kokomi": "Catalyst", "Sayu": "Claymore", "Sethos": "Bow",
    "Shenhe": "Polearm", "Shikanoin Heizou": "Catalyst",
    "Sigewinne": "Bow", "Skirk": "Sword", "Sucrose": "Catalyst",
    "Tartaglia": "Bow", "Thoma": "Polearm", "Tighnari": "Bow",
    "Varka": "Claymore", "Wriothesley": "Catalyst", "Xianyun": "Catalyst",
    "Xilonen": "Sword", "Xingqiu": "Sword", "Xinyan": "Claymore",
    "Yae Miko": "Catalyst", "Yanfei": "Catalyst", "Yaoyao": "Polearm",
    "Yelan": "Bow", "Yoimiya": "Bow", "Yun Jin": "Polearm",
    "Zibai": "Sword", "Ifa": "Catalyst", "Ineffa": "Polearm",
    "Columbina": "Catalyst", "Dahlia": "Sword", "Illuga": "Polearm",
    "Linnea": "Bow", "Lohen": "Polearm", "Mitya": "Catalyst",
    "Nicole": "Catalyst", "Odette": "Sword", "Prune": "Catalyst",
    "Sandrone": "Claymore", "Valeriy": "Sword", "Vesna": "Sword",
    "Vodyanitsa": "Catalyst",
    "Jahoda": "Bow", "Nefer": "Catalyst", "Varesa": "Catalyst",
    "Venti": "Bow", "Wanderer": "Catalyst", "Xiangling": "Polearm",
    "Xiao": "Polearm", "Yumemizuki Mizuki": "Catalyst",
    "Anastasya": "Bow", "Danica": "Claymore",
    "Traveler Anemo": "Sword", "Traveler Cryo": "Sword",
    "Traveler Dendro": "Sword", "Traveler Electro": "Sword",
    "Traveler Geo": "Sword", "Traveler Hydro": "Sword",
    "Traveler Pyro": "Sword",
})
GI_CLASS_DEFAULTS = {
    "Sword": ("Flexible Duelist", ("skill", "crit", "field_time"), ("Critical", "Skill Output", "Uptime")),
    "Claymore": ("Heavy Striker", ("heavy_attack", "burst", "break"), ("Attack", "Burst Output", "Break")),
    "Polearm": ("Rapid Striker", ("burst", "skill", "field_time"), ("Critical", "Attack", "Energy")),
    "Bow": ("Precision Carry", ("ranged", "crit", "finisher"), ("Critical", "Attack", "Precision")),
    "Catalyst": ("Elemental Specialist", ("reaction", "elemental_mastery", "team_amp"), ("Reaction Mastery", "Elemental Output", "Uptime")),
}
for _item in CHARACTER_DIRECTORY.values():
    if _item["game"] == "GI" and _item["name"] in GI_WEAPON_CLASS_INDEX:
        _family = GI_WEAPON_CLASS_INDEX[_item["name"]]
        _item["weapon_class"] = _family
        if _item.get("status") != "astrix_curated":
            _role, _focus, _priority = GI_CLASS_DEFAULTS[_family]
            _item.update({
                "role": _role, "focus": _focus, "stat_priority": _priority,
                "status": "weapon_family_verified",
            })

WUWA_WEAPON_CLASS_INDEX = {
    "Aalto": "Pistols", "Augusta": "Broadblade", "Baizhi": "Rectifier",
    "Brant": "Pistols", "Calcharo": "Broadblade", "Camellya": "Sword",
    "Cantarella": "Rectifier", "Carlotta": "Pistols", "Cartethyia": "Sword",
    "Changli": "Sword", "Chixia": "Pistols", "Ciaccona": "Pistols",
    "Danjin": "Sword", "Encore": "Rectifier", "Jianxin": "Gauntlets",
    "Jinhsi": "Broadblade", "Jiyan": "Broadblade", "Lingyang": "Gauntlets",
    "Lumi": "Broadblade", "Aemeath": "Sword", "Buling": "Rectifier",
    "Chisa": "Broadblade", "Denia": "Rectifier", "Galbrena": "Pistols",
    "Hiyuki": "Sword", "Hsin": "Rectifier", "Iuno": "Gauntlets",
    "Jingran": "Broadblade", "Lily": "Pistols", "Lucilla": "Rectifier",
    "Lucy": "Pistols", "Lupa": "Broadblade", "Luuk Herssen": "Gauntlets",
    "Lynae": "Pistols", "Mornye": "Broadblade", "Qingxiao": "Sword",
    "Rebecca": "Pistols", "Sigrika": "Gauntlets", "Suisui": "Rectifier",
    "Suoming": "Sword", "Yangyang Xuanling": "Sword",
    "Mortefi": "Pistols", "Phoebe": "Rectifier", "Phrolova": "Rectifier",
    "Qiuyuan": "Sword", "Roccia": "Gauntlets", "Rover Aero": "Sword",
    "Rover Electro": "Sword", "Rover Havoc": "Sword",
    "Rover Spectro": "Sword", "Sanhua": "Sword", "Taoqi": "Broadblade",
    "The Shorekeeper": "Rectifier", "Verina": "Rectifier",
    "Xiangli Yao": "Gauntlets", "Yangyang": "Sword", "Yinlin": "Rectifier",
    "Youhu": "Gauntlets", "Yuanwu": "Gauntlets", "Zani": "Gauntlets",
    "Zhezhi": "Rectifier",
}
WUWA_CLASS_DEFAULTS = {
    "Sword": ("Quick-Swap Duelist", ("skill", "crit", "quick_swap"), ("Critical", "Skill Output", "Swap Efficiency")),
    "Broadblade": ("Heavy Burst Carry", ("heavy_attack", "burst", "skill"), ("Critical", "Heavy Output", "Energy")),
    "Gauntlets": ("Combo Striker", ("basic_attack", "combo", "crit"), ("Critical", "Combo Output", "Attack")),
    "Pistols": ("Ranged Precision Carry", ("ranged", "crit", "skill"), ("Critical", "Attack", "Skill Output")),
    "Rectifier": ("Resonance Support / Carry", ("team_amp", "energy", "skill"), ("Energy", "Team Amplification", "Skill Output")),
}
for _item in CHARACTER_DIRECTORY.values():
    if _item["game"] == "WUWA" and _item["name"] in WUWA_WEAPON_CLASS_INDEX:
        _family = WUWA_WEAPON_CLASS_INDEX[_item["name"]]
        _role, _focus, _priority = WUWA_CLASS_DEFAULTS[_family]
        _item["weapon_class"] = _family
        if _item.get("status") != "astrix_curated":
            _item.update({
                "role": _role, "focus": _focus, "stat_priority": _priority,
                "status": "weapon_family_verified",
            })

AE_WEAPON_CLASS_INDEX = {
    "Akekuri": "Sword", "Alesh": "Sword", "Antal": "Arts Unit",
    "Arcane": "Arts Unit", "Arclight": "Sword", "Ardelia": "Arts Unit",
    "Argent Flow": "Sword", "Avywenna": "Polearm", "Camille": "Polearm",
    "Catcher": "Greatsword", "Chen Qianyu": "Sword", "Da Pan": "Greatsword",
    "Ember": "Greatsword", "Endministrator": "Sword", "Estella": "Polearm",
    "Fluorite": "Handcannon", "Gilberta": "Arts Unit", "Kay": "Polearm",
    "Laevatain": "Sword", "Last Rite": "Greatsword", "Lifeng": "Polearm",
    "Liino": "Polearm", "Mi Fu": "Greatsword", "Mimino": "Handcannon",
    "Perlica": "Arts Unit", "Pogranichnik": "Sword", "Purrchena": "Sword",
    "Rossi": "Sword", "Si": "Greatsword", "Snowshine": "Greatsword",
    "Tangtang": "Handcannon", "Typhoeus": "Arts Unit", "Wulfgard": "Handcannon",
    "Xaihi": "Arts Unit", "Yvonne": "Handcannon", "Zhuang Fangyi": "Arts Unit",
}
AE_CLASS_DEFAULTS = {
    "Sword": ("Flexible Guard", ("physical", "skill", "team_combo"), ("Attack", "Skill Output", "Team Utility")),
    "Greatsword": ("Heavy Striker / Defender", ("heavy_attack", "stagger", "burst"), ("Strength", "Stagger", "Burst")),
    "Polearm": ("Skill Enabler", ("skill", "combo", "energy"), ("Skill Output", "Energy", "Attack")),
    "Handcannon": ("Ranged Arts Enabler", ("arts", "reaction", "ranged"), ("Arts Intensity", "Attack", "Reaction Uptime")),
    "Arts Unit": ("Arts / Team Support", ("arts", "team_amp", "energy"), ("Intellect", "Arts Intensity", "Team Amplification")),
}
for _item in CHARACTER_DIRECTORY.values():
    if _item["game"] == "AE" and _item["name"] in AE_WEAPON_CLASS_INDEX:
        _family = AE_WEAPON_CLASS_INDEX[_item["name"]]
        _role, _focus, _priority = AE_CLASS_DEFAULTS[_family]
        _item["weapon_class"] = _family
        if _item.get("status") != "astrix_curated":
            _item.update({
                "role": _role, "focus": _focus, "stat_priority": _priority,
                "status": "weapon_family_verified",
            })

ZZZ_WEAPON_CLASS_INDEX = {
    "Alice": "Anomaly", "Anby": "Stun", "Anby Soldier 0": "Attack",
    "Anton": "Attack", "Aria": "Anomaly", "Banyue": "Rupture",
    "Ben": "Defense", "Billy": "Attack", "Billy Starlight": "Attack", "Burnice": "Anomaly",
    "Cissia": "Attack", "Claret": "Armorer", "Corin": "Attack",
    "Dialyn": "Stun", "Evelyn": "Attack", "Grace": "Anomaly",
    "Harumasa": "Attack", "Hugo": "Attack", "Jane Doe": "Anomaly",
    "Ju Fufu": "Stun", "Koleda": "Stun", "Lighter": "Stun",
    "Lucia": "Support", "Lucy": "Support", "Lycaon": "Stun",
    "Manato": "Rupture", "Miyabi": "Anomaly", "Nangong Yu": "Stun",
    "Nekomata": "Attack", "Nicole": "Support",
    "Orphie and Magus": "Attack", "Pan Yinhu": "Defense",
    "Phoenix": "Anomaly", "Piper": "Anomaly", "Promeia": "Anomaly",
    "Pulchra": "Stun", "Pyrois": "Attack", "Qingyi": "Stun",
    "Remielle": "Anomaly", "Rina": "Support", "Roxy": "Stun",
    "Seed": "Attack", "Seth": "Defense", "Severian": "Attack",
    "Sigrid": "Attack", "Soldier 11": "Attack", "Soukaku": "Support",
    "Norma": "Stun", "Sunbringer": "Armorer", "Sunna": "Support",
    "Trigger": "Stun", "Velina": "Anomaly", "Vivian": "Anomaly",
    "Yanagi": "Anomaly",
    "Ye Shunguang": "Attack", "Yidhari": "Rupture", "Yixuan": "Rupture",
    "Yuzuha": "Support", "Zhao": "Defense", "Zhu Yuan": "Attack",
}
ZZZ_CLASS_DEFAULTS = {
    "Attack": ("Field Carry", ("attack", "crit", "field_time"), ("Critical", "Attack", "Uptime")),
    "Stun": ("Stun Enabler", ("impact", "daze", "team_amp"), ("Impact", "Daze Uptime", "Energy")),
    "Anomaly": ("Anomaly Enabler", ("anomaly", "status", "burst"), ("Anomaly Output", "Anomaly Build", "Uptime")),
    "Support": ("Team Support", ("team_amp", "energy", "off_field"), ("Energy", "Team Amplification", "Uptime")),
    "Defense": ("Defensive Support", ("shield", "defense", "team_sustain"), ("Defense", "Shield Uptime", "Team Utility")),
    "Rupture": ("Rupture Carry", ("rupture", "burst", "finisher"), ("Rupture Output", "Critical", "Burst")),
    "Armorer": ("Armored Support", ("armor", "team_sustain", "team_amp"), ("Armor", "Team Amplification", "Uptime")),
}
for _item in CHARACTER_DIRECTORY.values():
    if _item["game"] == "ZZZ" and _item["name"] in ZZZ_WEAPON_CLASS_INDEX:
        _family = ZZZ_WEAPON_CLASS_INDEX[_item["name"]]
        _role, _focus, _priority = ZZZ_CLASS_DEFAULTS[_family]
        _item["weapon_class"] = _family
        if _item.get("status") != "astrix_curated":
            _item.update({
                "role": _role, "focus": _focus, "stat_priority": _priority,
                "status": "weapon_family_verified",
            })

# ASTRIX-native weapon traits. Stat/effect tags and trigger uptime are our
# own scoring inputs; original-game numbers are never copied into this model.
ASTRAL_WEAPON_TRAITS = {
    "goodnightandsleepwell": {"tags": ("burst", "debuff", "crit", "finisher"), "stat_tags": ("burst", "crit", "damage"), "uptime": 82, "flexibility": 85, "role": "Burst Carry"},
    "incessantrain": {"tags": ("debuff", "defense_shred", "crit", "burst"), "stat_tags": ("debuff", "crit", "burst"), "uptime": 86, "flexibility": 88, "role": "Burst Carry"},
    "beforethetutorialmissionstarts": {"tags": ("debuff", "energy", "uptime", "burst"), "stat_tags": ("energy", "debuff", "burst"), "uptime": 92, "flexibility": 90, "role": "Burst Carry"},
    "resolutionshinesaspearlsofsweat": {"tags": ("debuff", "defense_shred", "team_amp", "burst"), "stat_tags": ("debuff", "burst"), "uptime": 88, "flexibility": 90, "role": "Burst Carry"},
    "eyesoftheprey": {"tags": ("debuff", "dot", "crit", "burst"), "stat_tags": ("debuff", "crit"), "uptime": 90, "flexibility": 90, "role": "Burst Carry"},
    "onthefallofanaeon": {"tags": ("attack", "burst", "break"), "stat_tags": ("attack", "break"), "uptime": 88, "flexibility": 91, "role": "Carry"},
    "thecatch": {"tags": ("burst", "energy", "crit"), "stat_tags": ("energy", "crit"), "uptime": 94, "flexibility": 92, "role": "Energy Burst Carry"},
    "fleuvecendreferryman": {"tags": ("energy", "skill", "uptime"), "stat_tags": ("energy", "hp"), "uptime": 94, "flexibility": 90, "role": "HP-Swing Support"},
    "sacrificialfragments": {"tags": ("reaction", "skill", "mastery"), "stat_tags": ("mastery", "skill"), "uptime": 88, "flexibility": 86, "role": "Reaction Enabler"},
    "blacktassel": {"tags": ("shield", "hp", "defense"), "stat_tags": ("hp", "defense"), "uptime": 100, "flexibility": 90, "role": "Shield / Debuff Support"},
    "whitetassel": {"tags": ("basic_attack", "crit", "field_time"), "stat_tags": ("crit", "attack"), "uptime": 100, "flexibility": 82, "role": "Field Carry"},
    "serpentspine": {"tags": ("crit", "field_time", "damage"), "stat_tags": ("crit", "damage"), "uptime": 82, "flexibility": 88, "role": "Burst / Field Carry"},
    "prototypeamber": {"tags": ("hp", "energy", "healing"), "stat_tags": ("hp", "energy"), "uptime": 96, "flexibility": 92, "role": "Charged Carry"},
    "emeraldofgenesis": {"tags": ("crit", "energy", "skill"), "stat_tags": ("crit", "energy"), "uptime": 94, "flexibility": 92, "role": "Basic Attack Carry"},
    "commandoofconviction": {"tags": ("attack", "skill", "field_time"), "stat_tags": ("attack", "skill"), "uptime": 88, "flexibility": 84, "role": "Skill Burst Carry"},
    "staticmist": {"tags": ("crit", "team_amp", "energy"), "stat_tags": ("crit", "energy"), "uptime": 90, "flexibility": 88, "role": "Skill Burst Carry"},
    "variation": {"tags": ("energy", "healing", "team_amp"), "stat_tags": ("energy", "healing"), "uptime": 96, "flexibility": 92, "role": "Team Sustain Support"},
    "thebrimstone": {"tags": ("attack", "basic_attack", "burst"), "stat_tags": ("attack", "crit"), "uptime": 88, "flexibility": 88, "role": "Critical Field Carry"},
    "starlightengine": {"tags": ("attack", "quick_assist", "field_time"), "stat_tags": ("attack", "crit"), "uptime": 82, "flexibility": 90, "role": "Critical Field Carry"},
    "weepingcradle": {"tags": ("team_amp", "energy", "off_field"), "stat_tags": ("energy", "team_amp"), "uptime": 96, "flexibility": 94, "role": "Team Amplifier"},
    "kaboomthecannon": {"tags": ("team_amp", "energy", "support"), "stat_tags": ("energy", "team_amp"), "uptime": 90, "flexibility": 92, "role": "Team Amplifier"},
    "tusksoffury": {"tags": ("shield", "team_amp", "interrupt"), "stat_tags": ("impact", "defense"), "uptime": 90, "flexibility": 86, "role": "Shield / Team Support"},
    "bunnyband": {"tags": ("shield", "hp", "team_sustain"), "stat_tags": ("hp", "defense"), "uptime": 94, "flexibility": 90, "role": "Shield / Team Support"},
    "khravengger": {"tags": ("heat", "burst", "skill"), "stat_tags": ("attack", "heat"), "uptime": 82, "flexibility": 88, "role": "Heat Burst Carry"},
    "sunderedprince": {"tags": ("physical", "burst", "defense"), "stat_tags": ("attack", "defense"), "uptime": 86, "flexibility": 90, "role": "Physical Setup / Carry"},
    "detonationunit": {"tags": ("arts", "reaction", "team_amp"), "stat_tags": ("intellect", "arts"), "uptime": 88, "flexibility": 86, "role": "Arts Support"},
    "type42solemnphalanx": {"tags": ("arts", "team_amp", "energy"), "stat_tags": ("intellect", "energy"), "uptime": 90, "flexibility": 88, "role": "Arts Support"},
    "todayisanotherpeacefulday": {"tags": ("ultimate", "energy", "burst"), "stat_tags": ("energy", "burst"), "uptime": 100, "flexibility": 92, "role": "Area Carry"},
    "beforedawn": {"tags": ("follow_up", "skill", "crit"), "stat_tags": ("crit", "skill"), "uptime": 88, "flexibility": 88, "role": "Area Carry"},
    "nightonthemilkyway": {"tags": ("aoe", "break", "multi_wave"), "stat_tags": ("attack", "break"), "uptime": 82, "flexibility": 90, "role": "Area Carry"},
    "geniusesrepose": {"tags": ("crit", "attack", "multi_target"), "stat_tags": ("crit", "attack"), "uptime": 76, "flexibility": 86, "role": "Area Carry"},
    "dancedancedance": {"tags": ("team_amp", "tempo", "action_advance"), "stat_tags": ("energy", "tempo"), "uptime": 90, "flexibility": 96, "role": "Team Support"},
    "memoriesofthepast": {"tags": ("break", "energy", "team_amp"), "stat_tags": ("break", "energy"), "uptime": 90, "flexibility": 92, "role": "Team Support"},
    "meshingcogs": {"tags": ("energy", "uptime", "tempo"), "stat_tags": ("energy", "uptime"), "uptime": 100, "flexibility": 98, "role": "Team Support"},
    "pastandfuture": {"tags": ("team_amp", "single_target", "tempo"), "stat_tags": ("team_amp", "attack"), "uptime": 82, "flexibility": 88, "role": "Team Support"},
    "cruisinginthestellarsea": {"tags": ("single_target", "crit", "finisher"), "stat_tags": ("crit", "attack"), "uptime": 86, "flexibility": 92, "role": "Precision Carry"},
    "swordplay": {"tags": ("single_target", "crit", "stack"), "stat_tags": ("attack", "crit"), "uptime": 86, "flexibility": 82, "role": "Precision Carry"},
    "inthenight": {"tags": ("basic_attack", "crit", "speed"), "stat_tags": ("crit", "speed"), "uptime": 88, "flexibility": 88, "role": "Precision Carry"},
    "sleeplikethedead": {"tags": ("crit", "burst", "single_target"), "stat_tags": ("crit", "burst"), "uptime": 78, "flexibility": 86, "role": "Precision Carry"},
    "onlysilenceremains": {"tags": ("single_target", "crit", "attack"), "stat_tags": ("crit", "attack"), "uptime": 80, "flexibility": 84, "role": "Precision Carry"},
    "asecretvow": {"tags": ("burst", "damage", "hp"), "stat_tags": ("attack", "damage"), "uptime": 80, "flexibility": 86, "role": "Carry"},
    "theunreachableside": {"tags": ("crit", "hp", "counter"), "stat_tags": ("crit", "hp"), "uptime": 90, "flexibility": 82, "role": "HP-Scaling Carry"},
    "flameofbloodblazemypath": {"tags": ("hp", "burst", "counter"), "stat_tags": ("hp", "crit"), "uptime": 82, "flexibility": 84, "role": "HP-Scaling Carry"},
    "themoleswelcomeyou": {"tags": ("attack", "skill", "basic_attack"), "stat_tags": ("attack", "skill"), "uptime": 84, "flexibility": 88, "role": "Carry"},
    "echoesofthecoffin": {"tags": ("healing", "energy", "team_amp"), "stat_tags": ("attack", "energy"), "uptime": 86, "flexibility": 88, "role": "Healing Support"},
    "nightoffright": {"tags": ("healing", "energy", "team_sustain"), "stat_tags": ("healing", "energy"), "uptime": 92, "flexibility": 90, "role": "Healing Support"},
    "sharedfeeling": {"tags": ("healing", "energy", "team_sustain"), "stat_tags": ("healing", "energy"), "uptime": 96, "flexibility": 92, "role": "Healing Support"},
    "quidproquo": {"tags": ("energy", "team_amp", "resource"), "stat_tags": ("energy", "resource"), "uptime": 90, "flexibility": 96, "role": "Healing Support"},
    "whatisreal": {"tags": ("healing", "break", "sustain"), "stat_tags": ("break", "healing"), "uptime": 82, "flexibility": 86, "role": "Healing Support"},
    "momentofvictory": {"tags": ("shield", "defense", "aggro"), "stat_tags": ("defense", "shield"), "uptime": 94, "flexibility": 86, "role": "Defensive Support"},
    "dayoneofmynewlife": {"tags": ("shield", "team_sustain", "defense"), "stat_tags": ("defense", "team_sustain"), "uptime": 100, "flexibility": 92, "role": "Defensive Support"},
    "landauschoice": {"tags": ("shield", "defense", "aggro"), "stat_tags": ("defense", "hp"), "uptime": 90, "flexibility": 86, "role": "Defensive Support"},
    "forgebornscathe": {"tags": ("heat", "basic_attack", "burst", "ultimate"), "stat_tags": ("intellect", "heat", "attack"), "uptime": 94, "flexibility": 80, "role": "Heat Burst Carry"},
    "umbraltorch": {"tags": ("heat", "reaction", "burst", "skill"), "stat_tags": ("intellect", "heat"), "uptime": 84, "flexibility": 88, "role": "Heat Burst Carry"},
    "whitenightnova": {"tags": ("arts", "reaction", "team_amp"), "stat_tags": ("arts", "intellect"), "uptime": 78, "flexibility": 90, "role": "Arts / Team Support"},
    "wavetide": {"tags": ("combo", "attack", "skill"), "stat_tags": ("attack", "intellect"), "uptime": 88, "flexibility": 92, "role": "Heat Burst Carry"},
    "fortmaker": {"tags": ("energy", "ultimate", "resource"), "stat_tags": ("intellect", "energy"), "uptime": 96, "flexibility": 90, "role": "Heat Burst Carry"},
}

def _weapon_traits(name: str, kind: str, character: dict) -> dict:
    explicit = ASTRAL_WEAPON_TRAITS.get(_norm(name))
    if explicit:
        return dict(explicit)
    if kind == "signature":
        return {
            "tags": tuple(character["focus"]),
            "stat_tags": tuple(character["focus"]),
            "uptime": 92,
            "flexibility": 78,
            "role": character["role"],
        }
    # Unknown alternatives receive a neutral class-compatible profile, never
    # a source-game stat claim. The score remains lower until hand-reviewed.
    family_defaults = HSR_CLASS_DEFAULTS.get(character["weapon_class"], None)
    return {
        "tags": tuple(family_defaults[1]) if family_defaults else tuple(character["focus"][:2]),
        "stat_tags": tuple(family_defaults[1]) if family_defaults else tuple(character["focus"][:2]),
        "uptime": 72,
        "flexibility": 88,
        "role": family_defaults[0] if family_defaults else "Flexible",
    }


# ASTRIX weapon records are separated from source-game build data.
WEAPON_DIRECTORY = {}
for _char in ASTRAL_CHARACTER_PROFILES.values():
    _items = [(_char["signature"], "signature")]
    _items.extend((name, "alternative") for name in _char["alternatives"])
    for _name, _kind in _items:
        _key = _norm(_name)
        if _key:
            WEAPON_DIRECTORY.setdefault(_key, {
                "name": _name, "game": _char["game"],
                "weapon_class": _char["weapon_class"], "kind": _kind,
                **_weapon_traits(_name, _kind, _char),
            })

_EXTRA_GI_WEAPONS = {
    "Sword": ("Aquila Favonia", "Amenoma Kageuchi", "Favonius Sword",
              "Sacrificial Sword", "The Flute"),
    "Claymore": ("Wolf's Gravestone", "Serpent Spine", "Favonius Greatsword",
                 "Whiteblind", "Prototype Archaic"),
    "Polearm": ("Engulfing Lightning", "The Catch", "Favonius Lance",
                "Deathmatch", "Black Tassel"),
    "Bow": ("Aqua Simulacra", "Favonius Warbow", "The Stringless",
            "Sacrificial Bow", "Slingshot"),
    "Catalyst": ("A Thousand Floating Dreams", "Prototype Amber", "The Widsith",
                 "Sacrificial Fragments", "Favonius Codex"),
}
for _family, _names in _EXTRA_GI_WEAPONS.items():
    for _name in _names:
        WEAPON_DIRECTORY.setdefault(_norm(_name), {
            "name": _name, "game": "GI", "weapon_class": _family,
            "kind": "compatible",
            "tags": tuple(GI_CLASS_DEFAULTS[_family][1][:2]),
            "stat_tags": tuple(GI_CLASS_DEFAULTS[_family][1][:2]),
            "uptime": 78, "flexibility": 90,
            "role": GI_CLASS_DEFAULTS[_family][0],
        })

_EXTRA_WUWA_WEAPONS = {
    "Sword": ("Emerald of Genesis", "Blazing Brilliance", "Red Spring",
              "Commando of Conviction", "Lumingloss"),
    "Broadblade": ("Ages of Harvest", "Lustrous Razor", "Verdant Summit",
                   "Autumntrace", "Discord"),
    "Gauntlets": ("Abyss Surges", "Verity's Handle", "Amity Accord",
                  "Gauntlets of Voyager"),
    "Pistols": ("Static Mist", "The Last Dance", "Undying Flame",
                "Thunderbolt", "Pistols of Voyager"),
    "Rectifier": ("Stellar Symphony", "Rime-Draped Sprouts", "Stringmaster",
                  "Cosmic Ripples", "Rectifier of Voyager"),
}
for _family, _names in _EXTRA_WUWA_WEAPONS.items():
    for _name in _names:
        WEAPON_DIRECTORY.setdefault(_norm(_name), {
            "name": _name, "game": "WUWA", "weapon_class": _family,
            "kind": "compatible",
            "tags": tuple(WUWA_CLASS_DEFAULTS[_family][1][:2]),
            "stat_tags": tuple(WUWA_CLASS_DEFAULTS[_family][1][:2]),
            "uptime": 78, "flexibility": 90,
            "role": WUWA_CLASS_DEFAULTS[_family][0],
        })

_EXTRA_ZZZ_WEAPONS = {
    "Attack": ("The Brimstone", "Starlight Engine", "Cannon Rotor",
               "Street Superstar", "Marcato Desire"),
    "Stun": ("Hellfire Gears", "Steam Oven", "The Restrained",
             "Six Shooter", "Precious Fossilized Core"),
    "Anomaly": ("Fusion Compiler", "Weeping Gemini", "Electro-Lip Gloss",
                "Rainforest Gourmet", "Roaring Ride"),
    "Support": ("Weeping Cradle", "Kaboom the Cannon", "Slice of Time",
                "Bashful Demon", "Reverb Mark III"),
    "Defense": ("Bunny Band", "Original Transmorpher", "Spring Embrace",
                "Big Cylinder", "Tusks of Fury"),
    "Rupture": ("Qingming Birdcage", "Severed Innocence"),
}
for _family, _names in _EXTRA_ZZZ_WEAPONS.items():
    for _name in _names:
        WEAPON_DIRECTORY.setdefault(_norm(_name), {
            "name": _name, "game": "ZZZ", "weapon_class": _family,
            "kind": "compatible",
            "tags": tuple(ZZZ_CLASS_DEFAULTS[_family][1][:2]),
            "stat_tags": tuple(ZZZ_CLASS_DEFAULTS[_family][1][:2]),
            "uptime": 78, "flexibility": 90,
            "role": ZZZ_CLASS_DEFAULTS[_family][0],
        })

_EXTRA_AE_WEAPONS = {
    "Sword": ("Forgeborn Scathe", "Umbral Torch", "White Night Nova",
              "Wave Tide", "Fortmaker", "Thermite Cutter", "Eminent Repute",
              "Grand Vision", "Never Rest", "Chimeric Justice"),
    "Greatsword": ("Khravengger", "Sundered Prince", "Thunderberge",
                   "Former Finery", "Exemplar", "Industry 0.1", "Quencher"),
    "Polearm": ("JET", "Valiant", "Mountain Bearer", "Cohesive Traction",
                "Pathfinder's Beacon", "Aggeloslayer", "Opero 77"),
    "Handcannon": ("Wedge", "Clannibal", "Artzy Tyrannical", "Hypernova Auto",
                   "Long Road", "Peco 5", "Navigator"),
    "Arts Unit": ("Detonation Unit", "Type 42: Solemn Phalanx", "Oblivion",
                  "Stanza of Memorials", "Chivalric Virtues",
                  "Dreams of the Starry Beach", "Opus: Etch Figure"),
}
for _family, _names in _EXTRA_AE_WEAPONS.items():
    for _name in _names:
        WEAPON_DIRECTORY.setdefault(_norm(_name), {
            "name": _name, "game": "AE", "weapon_class": _family,
            "kind": "compatible",
            "tags": tuple(AE_CLASS_DEFAULTS[_family][1][:2]),
            "stat_tags": tuple(AE_CLASS_DEFAULTS[_family][1][:2]),
            "uptime": 78, "flexibility": 90,
            "role": AE_CLASS_DEFAULTS[_family][0],
        })

_EXTRA_HSR_WEAPONS = {
    "Abundance": ("Echoes of the Coffin", "Night of Fright", "Shared Feeling",
                  "Quid Pro Quo", "What Is Real?"),
    "Preservation": ("Moment of Victory", "Day One of My New Life",
                     "Texture of Memories", "Landau's Choice", "Concert for Two"),
    "Harmony": ("Dance! Dance! Dance!", "Memories of the Past",
                "Meshing Cogs", "Past and Future", "Carve the Moon, Weave the Clouds"),
    "Hunt": ("Cruising in the Stellar Sea", "Swordplay", "In the Night",
             "Sleep Like the Dead", "Only Silence Remains"),
    "Erudition": ("Eternal Calculus", "Today Is Another Peaceful Day",
                  "Before Dawn", "Night on the Milky Way", "Geniuses' Repose"),
    "Nihility": ("Eyes of the Prey", "Before the Tutorial Mission Starts",
                 "Resolution Shines As Pearls of Sweat", "Good Night and Sleep Well",
                 "Incessant Rain"),
    "Destruction": ("On the Fall of an Aeon", "A Secret Vow",
                    "The Unreachable Side", "Flame of Blood, Blaze My Path",
                    "The Moles Welcome You"),
    "Remembrance": ("Memory's Curtain Never Falls", "Victory In a Blink",
                    "Time Woven Into Gold", "Make Farewells More Beautiful"),
    "Elation": ("Mushy Shroomy's Adventures", 'Upon the First Echo of "Aha"',
                "Elation Brimming With Blessings", "Today's Good Luck"),
}
for _family, _names in _EXTRA_HSR_WEAPONS.items():
    for _name in _names:
        WEAPON_DIRECTORY.setdefault(_norm(_name), {
            "name": _name, "game": "HSR", "weapon_class": _family,
            "kind": "compatible", "tags": tuple(HSR_CLASS_DEFAULTS[_family][1]),
            "stat_tags": tuple(HSR_CLASS_DEFAULTS[_family][1]),
            "uptime": 78, "flexibility": 90,
            "role": HSR_CLASS_DEFAULTS[_family][0],
        })


def _score_candidate(profile: dict, weapon: dict) -> dict:
    # Only explicitly curated records are labelled as Signatures. Generated
    # family-fit choices remain ASTRIX Primary Fits, not source-game claims.
    is_signature = (
        profile.get("signature_mode") != "astrix_generated"
        and bool(profile.get("signature"))
        and _norm(weapon["name"]) == _norm(profile.get("signature", ""))
    )
    is_primary_fit = (
        profile.get("signature_mode") == "astrix_generated"
        and bool(profile.get("primary_fit"))
        and _norm(weapon["name"]) == _norm(profile.get("primary_fit", ""))
    )
    is_alt = _norm(weapon["name"]) in {
        _norm(item) for item in profile.get("alternatives", ())
    }
    focus = set(profile.get("focus", ()))
    stat_tags = set(weapon.get("stat_tags", weapon.get("tags", ())))
    effect_tags = set(weapon.get("tags", ()))
    stat_overlap = len(focus & stat_tags) / len(focus) if focus else 0.0
    effect_overlap = len(focus & effect_tags) / len(focus) if focus else 0.0
    stat_fit = round(50 + 50 * stat_overlap)
    passive_fit = round(45 + 55 * effect_overlap)
    uptime = int(weapon.get("uptime", 72))
    role_fit = 100 if weapon.get("role") == profile.get("role") else 68
    flexibility = int(weapon.get("flexibility", 82))
    components = {
        "stat_fit": stat_fit,
        "passive_fit": passive_fit,
        "condition_uptime": uptime,
        "role_fit": role_fit,
        "flexibility": flexibility,
    }
    raw_score = round(sum(
        components[key] * SCORE_WEIGHTS[key] for key in SCORE_WEIGHTS
    ))

    # Curated Signature guarantee: when a character has a verified Signature
    # in the legal weapon directory, it must rank strictly above every other
    # compatible weapon. Keep the underlying ASTRIX fit score for transparency;
    # apply only a narrow ranking ceiling to non-Signature candidates.
    signature_name = profile.get("signature")
    signature_record = WEAPON_DIRECTORY.get(_norm(signature_name)) if signature_name else None
    has_verified_signature = bool(
        signature_record
        and signature_record.get("game") == profile.get("game")
        and signature_record.get("weapon_class") == profile.get("weapon_class")
    )
    score = 100 if is_signature else (
        min(raw_score, 99) if has_verified_signature else raw_score
    )
    if is_signature:
        tier = "Curated Signature"
        reason = profile.get("signature_note", "Curated Signature candidate for this character.")
    elif is_primary_fit:
        tier = "ASTRIX Primary Fit"
        reason = profile.get("primary_fit_note", "Top ASTRIX-scored option within the verified weapon family; not a source-game Signature.")
    elif is_alt:
        tier = "Strong Alternative"
        reason = "ASTRIX-scored alternative; a strong option without requiring Signature."
    else:
        tier = "Compatible"
        reason = "Correct weapon family; scored by ASTRIX stat/effect fit, trigger uptime and role flexibility."
    return {
        "name": weapon["name"], "score": score, "raw_score": raw_score,
        "tier": tier, "reason": reason, "components": components,
        "is_signature": is_signature, "is_primary_fit": is_primary_fit,
        "is_alternative": is_alt,
        "weapon_class": weapon["weapon_class"], "game": weapon["game"],
        "weapon_tags": tuple(weapon.get("tags", ())),
    }


# Assign an ASTRIX Primary Fit when no curated Signature exists. Do not
# write this generated recommendation into the Signature field.
for _profile in CHARACTER_DIRECTORY.values():
    if (
        not _profile.get("weapon_class")
        or _profile.get("signature")
        or _profile.get("primary_fit")
    ):
        continue
    _pool = [
        _weapon for _weapon in WEAPON_DIRECTORY.values()
        if _weapon["game"] == _profile["game"]
        and _weapon["weapon_class"] == _profile["weapon_class"]
    ]
    if not _pool:
        continue
    _ranked = sorted(
        ((_score_candidate(_profile, _weapon), _weapon) for _weapon in _pool),
        key=lambda pair: (pair[0]["score"], pair[1]["name"].lower()),
        reverse=True,
    )
    _profile["primary_fit"] = _ranked[0][1]["name"]
    _profile["alternatives"] = [
        pair[1]["name"] for pair in _ranked[1:6]
    ]
    _profile["bond"] = f"{_profile['name']} · Perfect Synchronization"
    _profile["primary_fit_note"] = (
        "ASTRIX-scored primary recommendation selected only from the "
        "character's verified legal weapon family. This is not a source-game "
        "Signature and does not replace a researched Signature entry."
    )
    _profile["signature_mode"] = "astrix_generated"


def rank_compatible_weapons(character: str, candidates: list[str] | None = None) -> list[dict]:
    profile = get_character_profile(character)
    if not profile or not profile.get("weapon_class"):
        return []
    pool = []
    if candidates is None:
        pool = [
            weapon for weapon in WEAPON_DIRECTORY.values()
            if weapon["game"] == profile["game"]
        ]
    else:
        for name in candidates:
            item = WEAPON_DIRECTORY.get(_norm(name))
            if item:
                pool.append(item)
    compatible = [
        item for item in pool
        if item["game"] == profile["game"]
        and item["weapon_class"] == profile["weapon_class"]
    ]
    ranked = [_score_candidate(profile, item) for item in compatible]
    return sorted(
        ranked,
        key=lambda item: (item["is_signature"], item["is_primary_fit"], item["score"]),
        reverse=True,
    )


def evaluate_weapon(character: str, weapon_name: str) -> dict:
    profile = get_character_profile(character)
    weapon = WEAPON_DIRECTORY.get(_norm(weapon_name))
    if not profile or not profile.get("weapon_class"):
        return {"compatible": False, "status": "character_weapon_family_unverified"}
    if not weapon:
        return {"compatible": False, "status": "weapon_type_unverified"}
    if weapon["game"] != profile["game"] or weapon["weapon_class"] != profile["weapon_class"]:
        return {
            "compatible": False, "status": "incompatible",
            "character_class": profile["weapon_class"],
            "weapon_class": weapon["weapon_class"],
        }
    ranked = _score_candidate(profile, weapon)
    return {"compatible": True, "status": "compatible", **ranked}


def recommend_from_inventory(
    owned_weapons: list[str], owned_characters: list[str] | None = None
) -> list[dict]:
    owned = {_norm(name): name for name in owned_weapons or []}
    char_keys = {_norm(name) for name in owned_characters or []}
    results = []
    for profile in CHARACTER_DIRECTORY.values():
        if not profile.get("weapon_class"):
            continue
        qualified_name = f"{profile['game']} {profile['name']}"
        if owned_characters is not None and not (
            _norm(profile["name"]) in char_keys
            or _norm(qualified_name) in char_keys
        ):
            continue
        candidates = [name for name in owned.values() if _norm(name) in WEAPON_DIRECTORY]
        ranked_owned = rank_compatible_weapons(qualified_name, candidates)
        best_owned = ranked_owned[0] if ranked_owned else None
        best_catalog = rank_compatible_weapons(qualified_name)
        results.append({
            "name": profile["name"], "game": profile["game"],
            "weapon": best_owned["name"] if best_owned else None,
            "score": best_owned["score"] if best_owned else None,
            "tier": best_owned["tier"] if best_owned else "Missing",
            "is_signature": bool(best_owned and best_owned["is_signature"]),
            "is_primary_fit": bool(best_owned and best_owned["is_primary_fit"]),
            "weapon_class": profile["weapon_class"],
            "reason": best_owned["reason"] if best_owned else "No owned weapon of the correct family was found.",
            "missing": best_owned is None,
            "suggested_next": best_catalog[0]["name"] if best_catalog else None,
        })
    return sorted(
        results,
        key=lambda item: (
            item["missing"],
            -(item["score"] or 0),
            item["name"].lower(),
        ),
    )


CROSS_GAME_BOND_CANDIDATES = (
    {
        "id": "stormbound_blades", "name": "Stormbound Blades",
        "members": (("HSR", "Acheron"), ("GI", "Raiden Shogun")),
        "theme": "Lightning-aligned warriors and decisive burst timing.",
        "effect": "Violet storm arcs connect both character displays.",
    },
    {
        "id": "eternal_aftershock", "name": "Eternal Aftershock",
        "members": (("HSR", "Kafka"), ("ZZZ", "Burnice")),
        "theme": "Persistent damage pressure and controlled detonations.",
        "effect": "A pulsing ember-and-static trail links the pair.",
    },
    {
        "id": "unbroken_aegis", "name": "Unbroken Aegis",
        "members": (("HSR", "Aventurine"), ("GI", "Zhongli")),
        "theme": "Layered protection and defensive control.",
        "effect": "A layered golden barrier frames both characters.",
    },
    {
        "id": "celestial_chorus", "name": "Celestial Chorus",
        "members": (("HSR", "Sunday"), ("ZZZ", "Astra Yao")),
        "theme": "Celestial performance, rhythm and team tempo.",
        "effect": "A constellation-like music staff pulses between the portraits.",
    },
    {
        "id": "keepers_of_memory", "name": "Keepers of Memory",
        "members": (("HSR", "Cyrene"), ("WUWA", "The Shorekeeper")),
        "theme": "Memory, preservation and guardianship across worlds.",
        "effect": "A soft memory-ribbon circles the pair's display frames.",
    },
    {
        "id": "ghost_protocol", "name": "Ghost Protocol",
        "members": (("HSR", "Silver Wolf"), ("ZZZ", "Nicole")),
        "theme": "Trickery, infiltration and clever resource manipulation.",
        "effect": "A holographic glitch-link flickers between the portraits.",
    },
    {
        "id": "infinite_research", "name": "Infinite Research",
        "members": (("HSR", "Ruan Mei"), ("GI", "Nahida")),
        "theme": "Curiosity, research and understanding of living systems.",
        "effect": "A luminous data-flower unfolds around the two portraits.",
    },
)


def active_character_bonds(character: str) -> list[dict]:
    profile = get_character_profile(character)
    if not profile:
        return []
    bonds = []
    if profile.get("bond"):
        generated = profile.get("signature_mode") == "astrix_generated"
        bonds.append({
            "name": profile["bond"],
            "type": "primary_fit" if generated else "signature",
            "effect": (
                "ASTRIX Primary Fit bond: a collection-only frame glow and Resonance milestone; not a source-game Signature."
                if generated else
                "Curated Signature bond: unlocks the Perfect Synchronization display, a unique frame glow and Resonance collection milestone."
            ),
            "combat_effect": False,
        })
    for bond in CROSS_GAME_BOND_CANDIDATES:
        for game, member in bond["members"]:
            if profile["game"] == game and _norm(profile["name"]) == _norm(member):
                partner = next(
                    f"{other_game} {other_name}"
                    for other_game, other_name in bond["members"]
                    if (other_game, other_name) != (game, member)
                )
                bonds.append({
                    "name": bond["name"],
                    "type": "cross_game_candidate",
                    "partner": partner,
                    "theme": bond["theme"],
                    "effect": bond["effect"],
                    "combat_effect": False,
                })

    # Surface the full curated ASTRIX multiverse catalog for every roster
    # character, including entries that do not yet have a weapon/build profile.
    try:
        from museum.buff_research import CROSS_GAME_BONDS
        known_names = {entry.get("name") for entry in bonds}
        profile_key = _norm(profile["name"])
        for bond in CROSS_GAME_BONDS:
            members = tuple(bond.get("members", ()))
            games = tuple(bond.get("games", ()))
            for index, member in enumerate(members):
                if index >= len(games):
                    continue
                if games[index] != profile["game"] or _norm(member) != profile_key:
                    continue
                partner_index = 1 - index
                partner_slug = members[partner_index]
                partner_game = games[partner_index]
                partner_profile = get_character_profile(
                    f"{partner_game} {partner_slug}"
                ) or {}
                if bond["name"] in known_names:
                    continue
                bonds.append({
                    "name": bond["name"],
                    "type": "cross_game_catalog",
                    "partner": (
                        f"{partner_game} {partner_profile.get('name', partner_slug)}"
                    ),
                    "theme": bond["shared_theme"],
                    "effect": bond["special_effect"],
                    "bond_style": bond.get("bond_style", "serious"),
                    "origin": bond.get("origin", "ASTRIX original multiverse pairing"),
                    "combat_effect": False,
                })
                known_names.add(bond["name"])
    except Exception:
        pass

    # Surface procedural collection Bonds with curated characters in other games.
    try:
        from museum.buff_research import get_active_cross_game_bonds
        source_slug = next(
            (
                slug for slug, candidate in ASTRAL_CHARACTER_PROFILES.items()
                if candidate["game"] == profile["game"]
                and _norm(PROFILE_NAME_ALIASES.get(slug, slug)) == _norm(profile["name"])
            ),
            None,
        )
        if source_slug:
            for other_slug, other in ASTRAL_CHARACTER_PROFILES.items():
                if other_slug == source_slug or other["game"] == profile["game"]:
                    continue
                discovered = [
                    item for item in get_active_cross_game_bonds([source_slug, other_slug])
                    if item.get("discovered")
                ]
                for item in discovered:
                    other_profile = get_character_profile(
                        f"{other['game']} {other_slug}"
                    ) or {}
                    bonds.append({
                        "name": item["name"],
                        "type": "cross_game_candidate",
                        "partner": f"{other['game']} {other_profile.get('name', other_slug)}",
                        "theme": item["shared_theme"],
                        "effect": item["special_effect"],
                        "combat_effect": False,
                        "discovered": True,
                    })
                    if sum(1 for entry in bonds if entry.get("discovered")) >= 5:
                        return bonds
    except Exception:
        pass
    return bonds


def claim_signature_bond(player: dict, character: str, weapon: str) -> dict:
    """Grant one collection Resonance EXP reward per unique character/signature."""
    if not isinstance(player, dict):
        return {"awarded": False, "amount": 0, "total": 0}
    bonds = player.setdefault("resonance_bonds", [])
    key = f"{_norm(character)}:{_norm(weapon)}"
    current = int(player.get("resonance_exp") or 0)
    if key in bonds:
        return {"awarded": False, "amount": 0, "total": current}
    fit = evaluate_weapon(character, weapon)
    if not fit.get("compatible") or not (
        fit.get("is_signature") or fit.get("is_primary_fit")
    ):
        return {"awarded": False, "amount": 0, "total": current}
    bonds.append(key)
    player["resonance_exp"] = current + 100
    return {
        "awarded": True, "amount": 100, "total": current + 100,
        "bond_type": "signature" if fit.get("is_signature") else "primary_fit",
    }


def get_directory_stats() -> dict:
    games = {}
    verified_by_game = {}
    for item in CHARACTER_DIRECTORY.values():
        game = item["game"]
        games[game] = games.get(game, 0) + 1
        if item.get("weapon_class"):
            verified_by_game[game] = verified_by_game.get(game, 0) + 1
    curated = sum(1 for item in CHARACTER_DIRECTORY.values()
                  if item.get("status") == "astrix_curated")
    verified = sum(verified_by_game.values())
    signature_assigned = sum(1 for item in CHARACTER_DIRECTORY.values()
                             if item.get("signature") and item.get("signature_mode") != "astrix_generated")
    primary_fit_assigned = sum(1 for item in CHARACTER_DIRECTORY.values()
                               if item.get("primary_fit"))
    from museum.buff_research import CROSS_GAME_BONDS
    return {
        "total": len(CHARACTER_DIRECTORY),
        "cross_game_bonds": len(CROSS_GAME_BONDS),
        "cross_game_bond_target": max(1, len(CHARACTER_DIRECTORY) // 10),
        "curated": curated,
        "signature_assigned": signature_assigned,
        "primary_fit_assigned": primary_fit_assigned,
        "weapon_family_verified": verified,
        "weapon_family_pending": len(CHARACTER_DIRECTORY) - verified,
        "by_game": games,
        "verified_by_game": verified_by_game,
        "version": RESONANCE_VERSION,
    }
