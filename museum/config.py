import os

VOTE_URL = os.getenv("BOT_VOTE_URL", "https://top.gg/")

TIER_ORDER = ["Common", "Uncommon", "Rare", "Epic", "Legendary", "Mythic"]

TIER_CONFIG = {
    "Common": {
        "weight": 28.0,
        "emoji": "⚪",
        "color": discord.Color.light_grey(),
        "value_bonus": 1.0,
        "lore": "Standard archival relic recovered from routine expeditions.",
    },
    "Uncommon": {
        "weight": 26.0,
        "emoji": "🟢",
        "color": discord.Color.green(),
        "value_bonus": 1.15,
        "lore": "Field-proven equipment favored by frontline specialists.",
    },
    "Rare": {
        "weight": 21.0,
        "emoji": "🔵",
        "color": discord.Color.blue(),
        "value_bonus": 1.35,
        "lore": "Distinguished combat artifact with notable tactical synergy.",
    },
    "Epic": {
        "weight": 14.0,
        "emoji": "🟣",
        "color": discord.Color.purple(),
        "value_bonus": 1.6,
        "lore": "High-demand signature gear wielded by fan-favorite heroes.",
    },
    "Legendary": {
        "weight": 7.5,
        "emoji": "🟡",
        "color": discord.Color.gold(),
        "value_bonus": 2.0,
        "lore": "Iconic meta-defining armament revered across the multiverse.",
    },
    "Mythic": {
        "weight": 3.5,
        "emoji": "🔴",
        "color": discord.Color.red(),
        "lore": (
            "Pinnacle relic belonging to the most beloved legends in the"
            " multiverse."
        ),
        "value_bonus": 2.5,
    },
}

GEODE_STONES = {
    "rough": {
        "id": "rough",
        "name": "Rough Geode Stone",
        "emoji": "🪨",
        "cost": 300,
        "event_only": False,
        "min_tier": "Rare",
        "full_item_chance": 0.12,
        "bonus_fragments": 1,
        "desc": (
            "Unrefined mineral nodule encrusted with ancient resonance. Yields"
            " Rare+ fragments (12% chance for an instant full 3/3 relic)."
        ),
    },
    "astral": {
        "id": "astral",
        "name": "Astral Geode Stone",
        "emoji": "💎",
        "cost": 900,
        "event_only": False,
        "min_tier": "Epic",
        "full_item_chance": 0.30,
        "bonus_fragments": 2,
        "desc": (
            "Crystalline star-stone humming with heroic memories. Guarantees"
            " Epic+ relics (30% chance to restore a complete 3/3 item)."
        ),
    },
    "primordial": {
        "id": "primordial",
        "name": "Primordial Relic Core",
        "emoji": "🌟",
        "cost": 2200,
        "event_only": True,
        "min_tier": "Legendary",
        "full_item_chance": 0.65,
        "bonus_fragments": 3,
        "desc": (
            "Event-exclusive Amber Core unearthed during Geode Fissure surges."
            " Guarantees Legendary/Mythic & 65% instant full 3/3 unlock!"
        ),
    },
}

SHOP_ITEMS = {
    "auto_upgrade": {
        "id": "auto_upgrade",
        "name": "Auto-Upgrade Pass",
        "category": "pass",
        "emoji": "⚙️",
        "cost": 2500,
        "toggleable": True,
        "desc": (
            "Automatically upgrades Museum & Excavation levels with spare Coins"
            " when claiming rewards. Toggle anytime with `a shop toggle"
            " auto_upgrade`."
        ),
    },
    "auto_curate": {
        "id": "auto_curate",
        "name": "Auto-Curate Pass",
        "category": "pass",
        "emoji": "🖼️",
        "cost": 1800,
        "toggleable": True,
        "desc": (
            "Automatically equips your highest-tier completed relics onto"
            " Museum display slots whenever new items are restored."
        ),
    },
    "afk_radar": {
        "id": "afk_radar",
        "name": "Deep-Space Radar Pass",
        "category": "pass",
        "emoji": "📡",
        "cost": 3200,
        "toggleable": False,
        "desc": (
            "Extends max AFK expedition cap from **24h to 36h** and boosts"
            " excavation Coin output by **+20%**."
        ),
    },
    "luck_charm": {
        "id": "luck_charm",
        "name": "Curator's Luck Charm",
        "category": "buff",
        "emoji": "🍀",
        "cost": 2800,
        "toggleable": False,
        "desc": (
            "Permanent charm granting **+15% Rare+ Drop Luck** and **+10%"
            " instant full 3/3 restoration chance** when cracking Geodes."
        ),
    },
    "vault_ledger": {
        "id": "vault_ledger",
        "name": "IPC Vault Ledger",
        "category": "buff",
        "emoji": "📒",
        "cost": 2600,
        "toggleable": False,
        "desc": (
            "Permanent ledger boosting **+20% Coin income** and granting"
            " **+150 Coins** per duplicate artifact."
        ),
    },
    "fissure_beacon": {
        "id": "fissure_beacon",
        "name": "Fissure Beacon",
        "category": "item",
        "emoji": "🏮",
        "cost": 3500,
        "consumable": True,
        "desc": (
            "Consumable beacon: triggers a **2h x2.0 Geode Fissure Event** in"
            " the current channel & unlocks `Primordial Relic Core`."
        ),
    },
    "celestial_frame": {
        "id": "celestial_frame",
        "name": "Astral Pedestal Frame",
        "category": "item",
        "emoji": "✨",
        "cost": 1500,
        "toggleable": True,
        "desc": (
            "Signature showcase frame for your Museum embed. Toggle with `a"
            " shop toggle celestial_frame`."
        ),
    },
}

AUTO_EVENT_NAMES = [
    "Astral Geode Fissure",
    "Stellaron Excavation Surge",
    "Amphoreus Relic Resonance",
    "Hollow Rift Treasure Tide",
    "Tacet Field Ancient Awakening",
]

ACHIEVEMENTS = [
    {
        "id": "novice_curator",
        "name": "First Steps",
        "title": "Apprentice Curator",
        "icon": "🌱",
        "desc": "Activate your Museum profile with `a start`.",
        "buff_type": "income",
        "buff_val": 0.05,
        "buff_text": "+5% Museum Coin Income",
        "reward_coins": 200,
    },
    {
        "id": "first_restoration",
        "name": "Relic Restorer",
        "title": "Relic Restorer",
        "icon": "🧩",
        "desc": "Restore and unlock at least 1 complete artifact (3/3).",
        "buff_type": "luck",
        "buff_val": 0.10,
        "buff_text": "+10% Rare+ Drop Luck",
        "reward_coins": 300,
    },
    {
        "id": "collector_10",
        "name": "Rising Gallery",
        "title": "Archival Collector",
        "icon": "🏛️",
        "desc": "Unlock 10 complete artifacts in your collection.",
        "buff_type": "income",
        "buff_val": 0.12,
        "buff_text": "+12% Museum Coin Income",
        "reward_coins": 800,
    },
    {
        "id": "collector_30",
        "name": "Grand Conservator",
        "title": "Grand Conservator",
        "icon": "👑",
        "desc": "Unlock 30 complete artifacts across the multiverse.",
        "buff_type": "luck",
        "buff_val": 0.25,
        "buff_text": "+25% Rare+ Drop Luck",
        "reward_coins": 2500,
    },
    {
        "id": "legendary_owner",
        "name": "Golden Armament",
        "title": "Legend Seeker",
        "icon": "🟡",
        "desc": "Restore at least 1 Legendary-tier artifact.",
        "buff_type": "luck",
        "buff_val": 0.15,
        "buff_text": "+15% Rare+ Drop Luck",
        "reward_coins": 1000,
    },
    {
        "id": "mythic_owner",
        "name": "Fool's Blessing",
        "title": "Mythic Chosen",
        "icon": "🔴",
        "desc": "Restore at least 1 Mythic-tier artifact.",
        "buff_type": "luck",
        "buff_val": 0.30,
        "buff_text": "+30% Rare+ Drop Luck",
        "reward_coins": 2000,
    },
    {
        "id": "mythic_5",
        "name": "Pantheon of Legends",
        "title": "Aeon's Favorite",
        "icon": "✨",
        "desc": "Restore 5 Mythic-tier artifacts.",
        "buff_type": "extra_drop",
        "buff_val": 1,
        "buff_text": "+1 Bonus Fragment per Expedition Claim",
        "reward_coins": 5000,
    },
    {
        "id": "synergy_master",
        "name": "Resonant Harmony",
        "title": "Synergy Tactician",
        "icon": "🔗",
        "desc": "Reach x1.50 or higher Character Synergy on your displays.",
        "buff_type": "income",
        "buff_val": 0.18,
        "buff_text": "+18% Museum Coin Income",
        "reward_coins": 1200,
    },
    {
        "id": "expedition_10",
        "name": "Seasoned Excavator",
        "title": "Trailblazing Delver",
        "icon": "⛏️",
        "desc": "Complete and claim 10 expeditions.",
        "buff_type": "extra_drop",
        "buff_val": 1,
        "buff_text": "+1 Bonus Fragment per Expedition Claim",
        "reward_coins": 1500,
    },
    {
        "id": "streak_7",
        "name": "Dedicated Keeper",
        "title": "Steadfast Keeper",
        "icon": "🔥",
        "desc": "Reach a 7-day Daily Check-In streak.",
        "buff_type": "luck",
        "buff_val": 0.20,
        "buff_text": "+20% Rare+ Drop Luck",
        "reward_coins": 1500,
    },
    {
        "id": "tycoon_10k",
        "name": "IPC Shareholder",
        "title": "Multiverse Tycoon",
        "icon": "💰",
        "desc": "Hold at least 10,000 Coins in your balance.",
        "buff_type": "income",
        "buff_val": 0.20,
        "buff_text": "+20% Museum Coin Income",
        "reward_coins": 2000,
    },
    {
        "id": "geode_breaker",
        "name": "Geode Appraiser",
        "title": "Relic Lapidary",
        "icon": "💎",
        "desc": "Crack open 10 Ancient Geode Stones using `a crack`.",
        "buff_type": "luck",
        "buff_val": 0.22,
        "buff_text": "+22% Rare+ Drop Luck",
        "reward_coins": 1800,
    },
]

ACHIEVEMENT_MAP = {a["id"]: a for a in ACHIEVEMENTS}
TITLE_TO_ACH = {a["title"]: a for a in ACHIEVEMENTS}
