VOTE_URL = "https://top.gg/"

TIER_ORDER = ["Common", "Rare", "Epic", "Legendary", "Mythic"]
DIG_REST_HOURS = 12

TIER_CONFIG = {
    "Common": {"emoji": "⚪", "weight": 50.0, "value_bonus": 1.0},
    "Rare": {"emoji": "🔵", "weight": 26.0, "value_bonus": 1.4},
    "Epic": {"emoji": "🟣", "weight": 14.0, "value_bonus": 2.0},
    "Legendary": {"emoji": "🟡", "weight": 7.5, "value_bonus": 3.2},
    "Mythic": {"emoji": "🔴", "weight": 2.5, "value_bonus": 5.0},
}

SHARD_CURRENCY = {
    "key": "astral_shards",
    "name": "Astral Shards",
    "emoji": "💠",
    "dig_drop_chance": 0.14,
    "dig_min": 1,
    "dig_max": 2,
    "geode_drop_chance": 0.25,
    "geode_min": 1,
    "geode_max": 3,
}

PULL_CONFIG = {
    "coins": {
        "single": 500,
        "ten": 4500,  # giam 10% so voi mua le
        "fifty": 21000,  # giam ~16% so voi mua le
        "tier_weights": {
            "Common": 55.0,
            "Rare": 28.0,
            "Epic": 12.0,
            "Legendary": 4.0,
            "Mythic": 1.0,
        },
        "character_boost": 1.0,
        "armament_boost": 1.0,
        "pity_caps": {"Epic": 10, "Legendary": 50, "Mythic": 100},
        # Coins keep the Mythic base rate at 1%; only hard Mythic pity applies.
    },
    "shards": {
        "single": 6,
        "ten": 54,  # ~9x giá 1 pull
        "fifty": 260,  # ~13% off
        "tier_weights": {
            "Common": 42.0,
            "Rare": 27.0,
            "Epic": 17.5,
            "Legendary": 9.8,
            "Mythic": 3.7,
        },
        "character_boost": 1.25,
        "armament_boost": 1.25,
        "pity_caps": {"Epic": 10, "Legendary": 50, "Mythic": 100},
        # Soft pity: pull 80 = 3%, moi pull sau +3 diem % (pull 99 = 60%), pull 100 chac chan.
        "soft_pity": {"tier": "Mythic", "start": 80, "step": 3.0},
    },
}

DAILY_QUESTS = [
    {
        "id": "claim_expedition",
        "name": "Field Claim",
        "desc": "Claim expedition rewards 1 time.",
        "target": 1,
        "reward_coins": 400,
        "reward_shards": 1,
    },
    {
        "id": "dig_or_geode",
        "name": "Relic Excavation",
        "desc": "Make 2 excavation or geode-cracking actions.",
        "target": 2,
        "reward_coins": 500,
        "reward_shards": 1,
    },
    {
        "id": "astral_pulls",
        "name": "Astral Pull",
        "desc": "Perform 1 Supply Crate pull with Coins or Astral Shards.",
        "target": 1,
        "reward_coins": 300,
        "reward_shards": 1,
    },
]

WEEKLY_QUESTS = [
    {"id": "weekly_expeditions", "name": "Frontier Surveyor", "desc": "Claim 5 expeditions this week.", "target": 5, "reward_coins": 1_000, "reward_shards": 3},
    {"id": "weekly_excavation", "name": "Deep-Space Excavator", "desc": "Complete 10 excavation or Geode-cracking actions this week.", "target": 10, "reward_coins": 1_000, "reward_shards": 3},
    {"id": "weekly_supply", "name": "Supply Crate Regular", "desc": "Perform 5 Supply Crate pulls this week.", "target": 5, "reward_coins": 1_000, "reward_shards": 3},
]

GEODE_STONES = {
    "rough": {
        "name": "Rough Geode Stone",
        "emoji": "🪨",
        "cost": 1_000_000,
        "min_tier": "Rare",
        "full_character_chance": 0.40,
        "full_item_chance": 0.60,
        "bonus_fragments": 1,
        "event_only": False,
        "desc": (
            "Guaranteed **Rare+** roll • **40%** full Character unlock •"
            " **60%** other-entry unlock, else **+1** fragment."
        ),
    },
    "astral": {
        "name": "Astral Geode Stone",
        "emoji": "💎",
        "cost": 3_000_000,
        "min_tier": "Epic",
        "full_character_chance": 0.50,
        "full_item_chance": 0.60,
        "bonus_fragments": 2,
        "event_only": False,
        "desc": (
            "Guaranteed **Epic+** roll • **50%** full Character unlock •"
            " **60%** other-entry unlock, else **+2** fragments."
        ),
    },
    "primordial": {
        "name": "Primordial Relic Core",
        "emoji": "🌟",
        "cost": 5_000_000,
        "min_tier": "Legendary",
        "full_character_chance": 0.60,
        "full_item_chance": 0.60,
        "bonus_fragments": 3,
        "event_only": True,
        "desc": (
            "**[Event Exclusive]** Guaranteed **Legendary+** roll • **60%**"
            " full Character unlock • **60%** other-entry unlock, else **+3**"
            " fragments."
        ),
    },
}

SHOP_ITEMS = {
    "afk_radar": {
        "name": "AFK Expedition Radar",
        "emoji": "📡",
        "cost": 35,
        "category": "Pass",
        "toggleable": True,
        "consumable": False,
        "desc": (
            "Extends AFK expedition cap from **24h -> 36h** and boosts"
            " expedition Coin income by **+20%**."
        ),
        "currency": "shards",
    },
    "luck_charm": {
        "name": "Astral Luck Charm",
        "emoji": "🍀",
        "cost": 30,
        "category": "Buff",
        "toggleable": True,
        "consumable": False,
        "desc": (
            "Grants **+15%** higher Rare+ drop weight and **+10%** full-item"
            " Geode crack chance."
        ),
        "currency": "shards",
    },
    "vault_ledger": {
        "name": "Curator's Vault Ledger",
        "emoji": "📒",
        "cost": 40,
        "category": "Buff",
        "toggleable": True,
        "consumable": False,
        "desc": (
            "Boosts expedition Coin income by **+15%** and increases duplicate"
            " Coin payouts."
        ),
        "currency": "shards",
    },
    "auto_curate": {
        "name": "Auto-Curate Pedestals",
        "emoji": "🖼️",
        "cost": 25,
        "category": "Automation",
        "toggleable": True,
        "consumable": False,
        "desc": (
            "Automatically slots your highest-rarity restored Curios and"
            " Armaments into available Museum display slots."
        ),
        "currency": "shards",
    },
    "auto_upgrade": {
        "name": "Auto-Upgrade Engine",
        "emoji": "⚙️",
        "cost": 45,
        "category": "Automation",
        "toggleable": True,
        "consumable": False,
        "desc": (
            "Automatically spends available Coins on Museum and Excavation "
            "upgrades after supported reward, pull, Geode, daily and purchase actions."
        ),
        "currency": "shards",
    },
    "auto_equip_best": {
        "name": "Auto-Equip Best Armaments",
        "emoji": "⚔️",
        "cost": 60,
        "category": "Automation",
        "toggleable": True,
        "consumable": False,
        "desc": (
            "When you run `a team`, automatically equips your current team "
            "with the highest-scoring owned compatible Armaments using curated "
            "signature and alternative recommendations."
        ),
        "currency": "shards",
    },
    "celestial_frame": {
        "name": "Celestial Display Frame",
        "emoji": "✨",
        "cost": 15,
        "category": "Cosmetic",
        "toggleable": True,
        "consumable": False,
        "desc": "Adds a gilded Astral Frame to your Museum gallery artwork while enabled.",
        "currency": "shards",
    },
    "fissure_beacon": {
        "name": "Fissure Beacon",
        "emoji": "🏮",
        "cost": 12000,
        "category": "Consumable",
        "toggleable": False,
        "consumable": True,
        "desc": (
            "Consumable (`a shop use fissure_beacon`): Triggers a **2h x2.0"
            " Global Geode Event** (blocked while a Global Event is active;"
            " has cooldown)."
        ),
    },
}

ACHIEVEMENTS = [
    {"id": "arcade_memory_first", "name": "Mind of the Constellation", "title": "Star Rememberer", "desc": "Win your first Constellation Memory challenge.", "reward_coins": 0, "buff_type": "income", "buff_val": 0.0, "buff_text": "Cosmetic title"},
    {"id": "arcade_memory_veteran", "name": "Living Constellation", "title": "Memory Keeper", "desc": "Win 10 Constellation Memory challenges.", "reward_coins": 0, "buff_type": "income", "buff_val": 0.0, "buff_text": "Cosmetic title"},
    {"id": "arcade_cipher_first", "name": "Cipher Initiate", "title": "Rune Decoder", "desc": "Win your first Astral Cipher challenge.", "reward_coins": 0, "buff_type": "income", "buff_val": 0.0, "buff_text": "Cosmetic title"},
    {"id": "arcade_cipher_veteran", "name": "Cipher Savant", "title": "Codebreaker", "desc": "Win 10 Astral Cipher challenges.", "reward_coins": 0, "buff_type": "income", "buff_val": 0.0, "buff_text": "Cosmetic title"},
    {"id": "arcade_expedition_first", "name": "Geode Pathfinder", "title": "Deep Scanner", "desc": "Win your first Geode Expedition challenge.", "reward_coins": 0, "buff_type": "income", "buff_val": 0.0, "buff_text": "Cosmetic title"},
    {"id": "arcade_expedition_veteran", "name": "Core Cartographer", "title": "Geode Seeker", "desc": "Win 10 Geode Expedition challenges.", "reward_coins": 0, "buff_type": "income", "buff_val": 0.0, "buff_text": "Cosmetic title"},
    {"id": "arcade_raid_first", "name": "Rift Vanguard", "title": "Warden Breaker", "desc": "Win your first Astral Raid challenge.", "reward_coins": 0, "buff_type": "income", "buff_val": 0.0, "buff_text": "Cosmetic title"},
    {"id": "arcade_raid_veteran", "name": "Astral Tactician", "title": "Rift Tactician", "desc": "Win 10 Astral Raid challenges.", "reward_coins": 0, "buff_type": "income", "buff_val": 0.0, "buff_text": "Cosmetic title"},
    {"id": "arcade_all_four", "name": "Fourfold Challenger", "title": "Arcade Virtuoso", "desc": "Win at least once in all four Astral Arcade games.", "reward_coins": 0, "buff_type": "income", "buff_val": 0.0, "buff_text": "Cosmetic title"},
    {"id": "arcade_50_wins", "name": "Hall of Champions", "title": "Arcade Champion", "desc": "Win 50 Astral Arcade challenges in total.", "reward_coins": 0, "buff_type": "income", "buff_val": 0.0, "buff_text": "Cosmetic title"},
    {"id": "arcade_1000_ap", "name": "Astral High Scorer", "title": "AP Luminary", "desc": "Earn 1,000 lifetime Astral Points.", "reward_coins": 0, "buff_type": "income", "buff_val": 0.0, "buff_text": "Cosmetic title"},
    {
        "id": "novice_curator",
        "name": "Novice Curator",
        "title": "Curator",
        "desc": "Start your Multiverse Museum journey.",
        "reward_coins": 500,
        "buff_type": "income",
        "buff_val": 0.05,
        "buff_text": "+5% Coin Income",
    },
    {
        "id": "first_restoration",
        "name": "First Restoration",
        "title": "Restorer",
        "desc": "Complete your first relic or character entry.",
        "reward_coins": 800,
        "buff_type": "income",
        "buff_val": 0.08,
        "buff_text": "+8% Coin Income",
    },
    {
        "id": "collector_10",
        "name": "Seasoned Archivist",
        "title": "Archivist",
        "desc": "Unlock 10 completed entries in your collection.",
        "reward_coins": 1500,
        "buff_type": "luck",
        "buff_val": 0.10,
        "buff_text": "+10% Rare+ Luck",
    },
    {
        "id": "collector_30",
        "name": "Grand Historian",
        "title": "Historian",
        "desc": "Unlock 30 completed entries in your collection.",
        "reward_coins": 3500,
        "buff_type": "income",
        "buff_val": 0.15,
        "buff_text": "+15% Coin Income",
    },
    {
        "id": "legendary_owner",
        "name": "Golden Dawn",
        "title": "Golden Seeker",
        "desc": "Unlock at least 1 Legendary entry.",
        "reward_coins": 2000,
        "buff_type": "luck",
        "buff_val": 0.15,
        "buff_text": "+15% Rare+ Luck",
    },
    {
        "id": "mythic_owner",
        "name": "Touch of Myth",
        "title": "Mythic Chosen",
        "desc": "Unlock at least 1 Mythic entry.",
        "reward_coins": 4000,
        "buff_type": "luck",
        "buff_val": 0.25,
        "buff_text": "+25% Rare+ Luck",
    },
    {
        "id": "mythic_5",
        "name": "Pantheon of Myths",
        "title": "Astral Sovereign",
        "desc": "Unlock 5 Mythic entries.",
        "reward_coins": 10000,
        "buff_type": "extra_drop",
        "buff_val": 1,
        "buff_text": "+1 Extra Expedition Drop",
    },
    {
        "id": "synergy_master",
        "name": "Cross-World Harmony",
        "title": "Multiverse Weaver",
        "desc": "Display relics from at least 3 different games (x1.50 synergy).",
        "reward_coins": 2500,
        "buff_type": "income",
        "buff_val": 0.12,
        "buff_text": "+12% Coin Income",
    },
    {
        "id": "expedition_10",
        "name": "Relentless Pioneer",
        "title": "Trailblazer",
        "desc": "Claim 10 expeditions.",
        "reward_coins": 2000,
        "buff_type": "income",
        "buff_val": 0.10,
        "buff_text": "+10% Coin Income",
    },
    {
        "id": "streak_7",
        "name": "Week of Devotion",
        "title": "Dedicated",
        "desc": "Reach a 7-day daily check-in streak.",
        "reward_coins": 3000,
        "buff_type": "luck",
        "buff_val": 0.15,
        "buff_text": "+15% Rare+ Luck",
    },
    {
        "id": "tycoon_10k",
        "name": "Vault Tycoon",
        "title": "Tycoon",
        "desc": "Hold at least 10,000 Coins.",
        "reward_coins": 2500,
        "buff_type": "income",
        "buff_val": 0.10,
        "buff_text": "+10% Coin Income",
    },
    {
        "id": "geode_breaker",
        "name": "Master Geode Appraiser",
        "title": "Geode Breaker",
        "desc": "Crack open 10 Geode Stones.",
        "reward_coins": 2500,
        "buff_type": "luck",
        "buff_val": 0.20,
        "buff_text": "+20% Rare+ Luck",
    },
]

ACHIEVEMENT_MAP = {a["id"]: a for a in ACHIEVEMENTS}
TITLE_TO_ACH = {a["title"]: a for a in ACHIEVEMENTS}

AUTO_EVENT_NAMES = [
    "Astral Rift Alignment",
    "Ancient Geode Surge",
    "Chrono Relic Tide",
    "Starlight Excavation Rush",
]


# Gameplay is restricted to the two designated Discord categories.
GAMEPLAY_CATEGORY_IDS = frozenset({1582431406850834674, 1576850144614289548})


def is_allowed_gameplay_channel(channel) -> bool:
    """Return whether a channel (including a thread) belongs to a gameplay category."""
    category_id = getattr(channel, "category_id", None)
    if category_id is None:
        parent = getattr(channel, "parent", None)
        category_id = getattr(parent, "category_id", None)
    return category_id in GAMEPLAY_CATEGORY_IDS
