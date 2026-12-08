VOTE_URL = "https://top.gg/"

TIER_ORDER = ["Common", "Rare", "Epic", "Legendary", "Mythic"]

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
        # Coins: pity ep dung hang (Epic pity -> Epic, khong tang Legendary/Mythic).
        "pity_exact": True,
        "pity_caps": {"Epic": 10, "Legendary": 50, "Mythic": 100},
        # Soft pity: pull 80 = 3%, moi pull sau +3 diem % (pull 99 = 60%), pull 100 chac chan.
        "soft_pity": {"tier": "Mythic", "start": 80, "step": 3.0},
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
        "desc": "Excavate or crack geodes 3 times.",
        "target": 3,
        "reward_coins": 500,
        "reward_shards": 1,
    },
    {
        "id": "astral_pulls",
        "name": "Astral Pulls",
        "desc": "Perform 10 pulls in total.",
        "target": 10,
        "reward_coins": 600,
        "reward_shards": 1,
    },
    {
        "id": "museum_upgrade",
        "name": "Curator's Duty",
        "desc": "Upgrade your Museum 1 time.",
        "target": 1,
        "reward_coins": 300,
        "reward_shards": 0,
    },
    {
        "id": "restore_relic",
        "name": "Artifact Restoration",
        "desc": "Restore (complete) 1 relic.",
        "target": 1,
        "reward_coins": 400,
        "reward_shards": 0,
    },
    {
        "id": "multiverse_explorer",
        "name": "Multiverse Explorer",
        "desc": "Find relic fragments from 2 different games.",
        "target": 2,
        "reward_coins": 400,
        "reward_shards": 0,
    },
    {
        "id": "geode_crack",
        "name": "Geode Appraiser",
        "desc": "Crack 1 Geode.",
        "target": 1,
        "reward_coins": 300,
        "reward_shards": 0,
    },
    {
        "id": "museum_collector",
        "name": "Museum Collector",
        "desc": "Place a relic on a Museum pedestal.",
        "target": 1,
        "reward_coins": 300,
        "reward_shards": 0,
    },
]

GEODE_STONES = {
    "rough": {
        "name": "Rough Geode Stone",
        "emoji": "🪨",
        "cost": 600,
        "min_tier": "Rare",
        "full_item_chance": 0.25,
        "bonus_fragments": 1,
        "event_only": False,
        "desc": (
            "Guaranteed **Rare+** roll • **25%** full item unlock, else **+1**"
            " fragment."
        ),
    },
    "astral": {
        "name": "Astral Geode Stone",
        "emoji": "💎",
        "cost": 1800,
        "min_tier": "Epic",
        "full_item_chance": 0.45,
        "bonus_fragments": 2,
        "event_only": False,
        "desc": (
            "Guaranteed **Epic+** roll • **45%** full item unlock, else **+2**"
            " fragments."
        ),
    },
    "primordial": {
        "name": "Primordial Relic Core",
        "emoji": "🌟",
        "cost": 4500,
        "min_tier": "Legendary",
        "full_item_chance": 0.75,
        "bonus_fragments": 3,
        "event_only": True,
        "desc": (
            "**[Event Exclusive]** Guaranteed **Legendary+** roll • **75%**"
            " instant unlock!"
        ),
    },
}

# Moi item co "cost" tinh theo "currency" ("coins" mac dinh hoac "shards").
# Pass/nang cap vinh vien ban bang Astral Shards, vat pham tieu hao ban bang Coins.
SHOP_ITEMS = {
    "afk_radar": {
        "name": "AFK Expedition Radar",
        "emoji": "📡",
        "cost": 35,
        "currency": "shards",
        "category": "Pass",
        "toggleable": True,
        "consumable": False,
        "desc": (
            "Extends AFK expedition cap from **24h -> 36h** and boosts"
            " expedition Coin income by **+20%**."
        ),
    },
    "luck_charm": {
        "name": "Astral Luck Charm",
        "emoji": "🍀",
        "cost": 30,
        "currency": "shards",
        "category": "Buff",
        "toggleable": True,
        "consumable": False,
        "desc": (
            "Grants **+15%** higher Rare+ drop weight and **+10%** full-item"
            " Geode crack chance."
        ),
    },
    "vault_ledger": {
        "name": "Curator's Vault Ledger",
        "emoji": "📒",
        "cost": 40,
        "currency": "shards",
        "category": "Buff",
        "toggleable": True,
        "consumable": False,
        "desc": (
            "Boosts Museum passive income by **+20%** and increases duplicate"
            " Coin payouts."
        ),
    },
    "auto_curate": {
        "name": "Auto-Curate Pedestals",
        "emoji": "🖼️",
        "cost": 25,
        "currency": "shards",
        "category": "Automation",
        "toggleable": True,
        "consumable": False,
        "desc": (
            "Automatically slots your highest-rarity completed relics into"
            " Museum display slots."
        ),
    },
    "auto_upgrade": {
        "name": "Auto-Upgrade Engine",
        "emoji": "⚙️",
        "cost": 45,
        "currency": "shards",
        "category": "Automation",
        "toggleable": True,
        "consumable": False,
        "desc": (
            "Automatically upgrades Museum & Excavation levels when claiming"
            " expeditions if affordable."
        ),
    },
    "celestial_frame": {
        "name": "Celestial Display Frame",
        "emoji": "✨",
        "cost": 15,
        "currency": "shards",
        "category": "Cosmetic",
        "toggleable": True,
        "consumable": False,
        "desc": "Adds an **Astral Frame** theme & golden glow to your Museum.",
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
