import base64
from datetime import datetime, timedelta
import glob
import json
import os
import random
import re
import aiohttp
import discord
from discord.ext import commands, tasks

VOTE_URL = os.getenv("BOT_VOTE_URL", "https://top.gg/")

# ==================== TIER & POPULARITY CONFIGURATION ====================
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

# ==================== ARCHAEOLOGICAL GEODE STONES (GACHA) ====================
GEODE_STONES = {
    "rough": {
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

AUTO_EVENT_NAMES = [
    "Astral Geode Fissure",
    "Stellaron Excavation Surge",
    "Amphoreus Relic Resonance",
    "Hollow Rift Treasure Tide",
    "Tacet Field Ancient Awakening",
]

# ==================== ACHIEVEMENTS & TITLES (WITH REAL STAT BUFFS) ====================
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

POPULARITY_TIERS = {
    "Mythic": {
        "firefly",
        "kafka",
        "acheron",
        "castorice",
        "phainon",
        "cyrene",
        "sparkle",
        "robin",
        "robinsummer",
        "sunday",
        "danhengil",
        "danhengpt",
        "jingyuan",
        "feixiao",
        "theherta",
        "silverwolf",
        "sw999",
        "aha",
        "endministrator",
        "laevatain",
        "perlica",
        "gilberta",
        "yvonne",
        "furina",
        "hutao",
        "raiden",
        "zhongli",
        "nahida",
        "neuvillette",
        "arlecchino",
        "mavuika",
        "changli",
        "jinhsi",
        "camellya",
        "shorekeeper",
        "carlotta",
        "miyabi",
        "ellen",
        "zhuyuan",
        "janedoe",
        "caesar",
        "burnice",
        "astra",
    },
    "Legendary": {
        "aventurine",
        "waveflair",
        "blade",
        "mblade",
        "jingliu",
        "ruanmei",
        "blackswan",
        "huohuo",
        "boothill",
        "rappa",
        "fugue",
        "mydei",
        "tribbie",
        "anaxa",
        "cipher",
        "hyacine",
        "archer",
        "saber",
        "rin",
        "gilamesh",
        "yaoguang",
        "sparxie",
        "ashveil",
        "ember",
        "lastrite",
        "lifeng",
        "pogranichnik",
        "xaihi",
        "ardelia",
        "kazuha",
        "yelan",
        "navia",
        "clorinde",
        "xiao",
        "wanderer",
        "yinlin",
        "jiyan",
        "xiangliyao",
        "zhezhi",
        "qingyi",
        "lighter",
        "yanagi",
        "harumasa",
    },
    "Epic": {
        "bronya",
        "seele",
        "himeko",
        "himekonova",
        "fuxuan",
        "luocha",
        "argenti",
        "jade",
        "jiaoqiu-hsr",
        "jiaoqiu",
        "yunli",
        "lingsha",
        "aglaea",
        "cerydra",
        "hysilens",
        "evernight",
        "evan",
        "pearl",
        "akekuri",
        "avywenna",
        "chenqianyu",
        "snowshine",
        "wulfgard",
    },
    "Rare": {
        "welt",
        "clara",
        "gepard",
        "bailu",
        "remembrance",
        "harmony",
        "elation",
        "alesh",
        "arclight",
        "estella",
        "fluorite",
    },
    "Uncommon": {"antal", "catcher", "dapan"},
    "Common": {"yanqing"},
}

KNOWN_CHAR_DATA = {
    "acheron": (
        "Acheron",
        ["Along the Passing Shore", "Good Night and Sleep Well"],
        [
            "Pioneer Diver of Dead Waters",
            "Izumo Gensei and Takama Divine Realm",
        ],
        (
            "Self-Proclaimed Galaxy Ranger carrying a long odachi; slashes"
            " through Slashed Dream stacks to unleash overwhelming Nihility"
            " burst."
        ),
    ),
    "aglaea": (
        "Aglaea",
        ["Time Woven Into Gold", "Sweat Now, Cry Less"],
        ["Hero of Triumphant Song", "The Wondrous BananAmusement Park"],
        (
            "Chrysos Heir of Romance in Amphoreus who commands Garmentmaker in"
            " high-speed synchronized Remembrance assaults."
        ),
    ),
    "aha": (
        "Aeon ★ Aha",
        ['Upon the First Echo of "Aha"', "Mushy Shroomy's Adventures"],
        ["Dreamlit Actor", "God's Moment of Joy"],
        (
            "The Aeon of Elation incarnate, turning every battle into an"
            " unpredictable stage of Punchlines and Instant turns."
        ),
    ),
    "anaxa": (
        "Anaxa",
        ["Life Should Be Cast to Flames", "Eternal Calculus"],
        ["Scholar Lost in Erudition", "Rutilant Arena"],
        (
            "Grove of Epiphany scholar who implants every Weakness type onto"
            " foes and chains multi-target Erudition skills."
        ),
    ),
    "archer": (
        "Archer",
        ["The Hell Where Ideals Burn", "The Finale of a Lie"],
        ["Genius of Brilliant Stars", "Rutilant Arena"],
        (
            "Counter Guardian summoned from Unlimited Blade Works, converting"
            " surplus Skill Points into relentless single-target barrages."
        ),
    ),
    "argenti": (
        "Argenti",
        ["An Instant Before A Gaze", "Today Is Another Peaceful Day"],
        ["Scholar Lost in Erudition", "Sigonia, the Unclaimed Desolation"],
        (
            "Knight of Beauty who channels dual-stage Ultimate energy to sweep"
            " multi-wave Erudition encounters."
        ),
    ),
    "ashveil": (
        "Ashveil",
        ["The Finale of a Lie", "Baptism of Pure Thought"],
        ["The Ashblazing Grand Duke", "Duran, Dynasty of Running Wolves"],
        (
            "Lightning Hunt specialist who weaves rapid follow-up executions"
            " and stacks CRIT devastation."
        ),
    ),
    "aventurine": (
        "Aventurine",
        ["Inherently Unjust Destiny", "Moment of Victory"],
        ["Self-Enshrouded Recluse", "Broken Keel"],
        (
            "Senior Manager of the IPC Strategic Investment Department who"
            " blankets allies in stackable Fortified Wager shields."
        ),
    ),
    "blackswan": (
        "Black Swan",
        ["Reforged Remembrance", "Eyes of the Prey"],
        ["Prisoner in Deep Confinement", "Revelry by the Sea"],
        (
            "Memokeeper of the Garden of Recollection who weaves Arcana cards"
            " to erode enemies with stacking DoTs."
        ),
    ),
    "blade": (
        "Blade",
        ["Flame of Blood, Blaze My Path", "The Unreachable Side"],
        ["Longevous Disciple", "Bone Collection's Serene Demesne"],
        (
            "Immortal Stellaron Hunter who sacrifices his own HP to unleash"
            " sweeping Hellscape slashes and Shuhu's Gift counters."
        ),
    ),
    "boothill": (
        "Boothill",
        ["Sailing Towards A Second Life", "Shadowed by Night"],
        ["Iron Cavalry Against the Scourge", "Talia: Kingdom of Banditry"],
        (
            "Cyborg Galaxy Ranger who locks bosses into Standoff duels and"
            " detonates massive Physical Break damage."
        ),
    ),
    "bronya": (
        "Bronya",
        ["A Grounded Ascent", "But the Battle Isn't Over"],
        ["Sacerdos' Relived Ordeal", "Broken Keel"],
        (
            "Supreme Guardian of Belobog who grants immediate turn advancement,"
            " DMG boosts, and CRIT DMG buffs."
        ),
    ),
    "castorice": (
        "Castorice",
        ["Make Farewells More Beautiful", "Sweat Now, Cry Less"],
        ["Poet of Mourning Collapse", "Bone Collection's Serene Demesne"],
        (
            "Daughter of River Styx in Amphoreus who summons Netherwing Pollux"
            " to unleash HP-scaling Quantum breath."
        ),
    ),
    "cerydra": (
        "Cerydra",
        ["Epoch Etched in Golden Blood", "Dance! Dance! Dance!"],
        ["Sacerdos' Relived Ordeal", "Lushaka, the Sunken Seas"],
        (
            "Imperial strategist of Amphoreus whose Merit crown duplicates"
            " allied Skills and amplifies hypercarry bursts."
        ),
    ),
    "cipher": (
        "Cipher",
        ["Lies Dance on the Breeze", "Resolution Shines As Pearls of Sweat"],
        ["Pioneer Diver of Dead Waters", "Lushaka, the Sunken Seas"],
        (
            "Elusive Trickery Chrysos Heir who records team damage and"
            " unleashes stored True Damage in a flash."
        ),
    ),
    "cyrene": (
        "Cyrene",
        ["This Love, Forever", "Victory In a Blink"],
        ["World-Remaking Deliverer", "Amphoreus, The Eternal Land"],
        (
            "Embodiment of Amphoreus's memories who supercharges Chrysos Heirs"
            " and Remembrance teams with boundless support."
        ),
    ),
    "danhengil": (
        "Dan Heng • Imbibitor Lunae",
        ["Brighter Than the Sun", "On the Fall of an Aeon"],
        ["Scholar Lost in Erudition", "Rutilant Arena"],
        (
            "Vidyadhara High Elder of the Luofu who consumes up to 3 Skill"
            " Points per turn for Fulgurant Leap."
        ),
    ),
    "danhengpt": (
        "Dan Heng • Permansor Terrae",
        ["Though Worlds Apart", "Texture of Memories"],
        ["Self-Enshrouded Recluse", "Lushaka, the Sunken Seas"],
        (
            "Heir of Earth's Coreflame who fortifies allies with unyielding"
            " Preservation barriers and team-wide utility."
        ),
    ),
    "elation": (
        "Trailblazer (Elation)",
        ["When She Decided to See", "Tomorrow, Together"],
        ["Dreamlit Actor", "Punklorde Stage Zero"],
        (
            "The Trailblazer stepping onto the Path of Elation, fueling"
            " Punchlines and triggering ally Elation Skills."
        ),
    ),
    "evan": (
        "Evanescia",
        ["Until the Flowers Bloom Again", "Elation Brimming With Blessings"],
        ["Ever-Glorious Magical Girl", "Punklorde Stage Zero"],
        (
            "Physical Elation virtuoso who converts high Energy cycling into"
            " dazzling floral Elation finishers."
        ),
    ),
    "evernight": (
        "Evernight",
        ["To Evernight's Stars", "Memory's Curtain Never Falls"],
        ["World-Remaking Deliverer", "Bone Collection's Serene Demesne"],
        (
            "Enigmatic Ice Remembrance manifestation whose memosprite Evey"
            " amplifies HP-scaling Remembrance lineups."
        ),
    ),
    "feixiao": (
        "Feixiao",
        ["I Venture Forth to Hunt", "Cruising in the Stellar Sea"],
        ["The Wind-Soaring Valorous", "Duran, Dynasty of Running Wolves"],
        (
            "Merlin's Claw of the Xianzhou Yaoqing who converts every allied"
            " attack into Flying Aureus Ultimate strikes."
        ),
    ),
    "firefly": (
        "Firefly",
        ["Whereabouts Should Dreams Rest", "On the Fall of an Aeon"],
        ["Iron Cavalry Against the Scourge", "Forge of the Kalpagni Lantern"],
        (
            "Stellaron Hunter pilot of SAM who enters Complete Combustion to"
            " incinerate broken foes with Super Break."
        ),
    ),
    "fugue": (
        "Fugue",
        ["Long Road Leads Home", "Resolution Shines As Pearls of Sweat"],
        ["Iron Cavalry Against the Scourge", "Forge of the Kalpagni Lantern"],
        (
            "Reborn Foxian tactician who grants Exo-Toughness bars and enables"
            " universal Super Break triggers."
        ),
    ),
    "fuxuan": (
        "Fu Xuan",
        ["She Already Shut Her Eyes", "Texture of Memories"],
        ["Longevous Disciple", "Broken Keel"],
        (
            "Master Diviner of the Luofu Divination Commission who redirects"
            " team damage and boosts CRIT Rate via Matrix of Prescience."
        ),
    ),
    "gilamesh": (
        "Gilgamesh",
        ["I Am As You Behold", "A Thankless Coronation"],
        ["Scholar Lost in Erudition", "Inert Salsotto"],
        (
            "King of Heroes unleashing Gate of Babylon volleys and royal joint"
            " follow-up assaults."
        ),
    ),
    "harmony": (
        "Trailblazer (Harmony)",
        ["Past Self in Mirror", "Memories of the Past"],
        [
            "Watchmaker, Master of Dream Machinations",
            "Talia: Kingdom of Banditry",
        ],
        (
            "Clockie-accompanied Trailblazer whose Backup Dancer buff turns"
            " Weakness Breaks into explosive Super Break DMG."
        ),
    ),
    "himeko": (
        "Himeko",
        ["Before Dawn", "Night on the Milky Way"],
        ["The Ashblazing Grand Duke", "Sigonia, the Unclaimed Desolation"],
        (
            "Astral Express navigator who calls down orbital laser barrages"
            " whenever enemies suffer Weakness Break."
        ),
    ),
    "himekonova": (
        "Himeko • Nova",
        ["A Star That Lights the Night", "Into the Unreachable Veil"],
        ["Scholar Lost in Erudition", "Rutilant Arena"],
        (
            "Awakened Astral Trailblazer form wielding dual Verdict and"
            " Decimation modes alongside Express companions."
        ),
    ),
    "huohuo": (
        "Huohuo",
        ["Night of Fright", "Shared Feeling"],
        ["Warrior Goddess of Sun and Thunder", "Lushaka, the Sunken Seas"],
        (
            "Ten-Lords Commission judge-in-training whose Tail-powered Ultimate"
            " restores team Energy and boosts ATK."
        ),
    ),
    "hyacine": (
        "Hyacine",
        ["Long May Rainbows Adorn the Sky", "Memory's Curtain Never Falls"],
        [
            "Warrior Goddess of Sun and Thunder",
            "Giant Tree of Rapt Brooding",
        ],
        (
            "Sky Priestess of Amphoreus whose memosprite Little Ica provides"
            " rapid team healing and Max HP buffs."
        ),
    ),
    "hysilens": (
        "Hysilens",
        ["Why Does the Ocean Sing", "Reforged Remembrance"],
        ["Prisoner in Deep Confinement", "Revelry by the Sea"],
        (
            "Siren Knight of the Ocean's Coreflame who floods enemies with"
            " multi-element DoTs and Physical DoT detonations."
        ),
    ),
    "jade": (
        "Jade",
        ["Yet Hope Is Priceless", "Eternal Calculus"],
        ["The Ashblazing Grand Duke", "Sigonia, the Unclaimed Desolation"],
        (
            "IPC Bonajade Exchange executive who turns a designated Debt"
            " Collector into a rapid AoE follow-up engine."
        ),
    ),
    "jiaoqiu-hsr": (
        "Jiaoqiu",
        ["Those Many Springs", "Eyes of the Prey"],
        ["Prisoner in Deep Confinement", "Lushaka, the Sunken Seas"],
        (
            "Xianzhou Yaoqing counselor who blankets the field in Ashen Roast"
            " stacks to supercharge Ultimate vulnerability."
        ),
    ),
    "jingliu": (
        "Jingliu",
        ["I Shall Be My Own Sword", "Flame of Blood, Blaze My Path"],
        ["Scholar Lost in Erudition", "Bone Collection's Serene Demesne"],
        (
            "Former Sword Champion of the Luofu who enters Spectral"
            " Transmigration to cleave foes with HP-scaling moonlight."
        ),
    ),
    "jingyuan": (
        "Jing Yuan",
        ["Before Dawn", "Today Is Another Peaceful Day"],
        ["The Ashblazing Grand Duke", "The Wondrous BananAmusement Park"],
        (
            "Divine Foresight General of the Xianzhou Luofu commanding the"
            " mighty Lightning-Lord in 10-hit follow-up strikes."
        ),
    ),
    "kafka": (
        "Kafka",
        ["Why Does the Ocean Sing", "Patience Is All You Need"],
        ["Prisoner in Deep Confinement", "Revelry by the Sea"],
        (
            "Stellaron Hunter master manipulator who immediately detonates all"
            " active DoTs on enemies with every Skill and Ultimate."
        ),
    ),
    "lingsha": (
        "Lingsha",
        ["Scent Alone Stays True", "What Is Real?"],
        ["Iron Cavalry Against the Scourge", "Forge of the Kalpagni Lantern"],
        (
            "Cauldron Master of the Luofu Alchemy Commission whose incense"
            " spirit Fuyuan heals, cleanses, and shreds Break bars."
        ),
    ),
    "luocha": (
        "Luocha",
        ["Echoes of the Coffin", "Shared Feeling"],
        [
            "Warrior Goddess of Sun and Thunder",
            "Giant Tree of Rapt Brooding",
        ],
        (
            "Traveling merchant carrying a mysterious coffin who sustains teams"
            " SP-positively through Abyss Flower fields."
        ),
    ),
    "mblade": (
        "Mortenax Blade",
        ["Reforged in Hellfire", "Lies Dance on the Breeze"],
        ["Pioneer Diver of Dead Waters", "Duran, Dynasty of Running Wolves"],
        (
            "Scorched Nihility incarnation wielding hellfire debuffs and"
            " relentless follow-up pressure."
        ),
    ),
    "mydei": (
        "Mydei",
        ["Flame of Blood, Blaze My Path", "Ninja Record: Sound Hunt"],
        ["Scholar Lost in Erudition", "Bone Collection's Serene Demesne"],
        (
            "Undying Kremnoan prince who enters Vendetta state, trading HP"
            " losses for Godslayer Be God strikes."
        ),
    ),
    "pearl": (
        "Pearl",
        ["Colors for Tomorrow", "When She Decided to See"],
        ["Dreamlit Actor", "Broken Keel"],
        (
            "IPC Ten Stonehearts curator who anchors full 4-Elation teams with"
            " DEF-scaling protection and bonus turns."
        ),
    ),
    "phainon": (
        "Phainon",
        ["Thus Burns the Dawn", "On the Fall of an Aeon"],
        ["Wavestrider Captain", "Arcadia of Woven Dreams"],
        (
            "Deliverer of Amphoreus who transforms into Khaslana to unleash"
            " world-cleaving solo Destruction combos."
        ),
    ),
    "rappa": (
        "Rappa",
        ["Ninjutsu Inscription: Dazzling Evilbreaker", "After the Charmony Fall"],
        ["Iron Cavalry Against the Scourge", "Talia: Kingdom of Banditry"],
        (
            "Dazzling Ninja Galaxy Ranger who sweeps Imaginary-weak waves with"
            " Sealform Super Break slashes."
        ),
    ),
    "remembrance": (
        "Trailblazer (Remembrance)",
        ["This Love, Forever", "Victory In a Blink"],
        ["Sacerdos' Relived Ordeal", "Amphoreus, The Eternal Land"],
        (
            "Trailblazer accompanied by Mem, granting allies immediate action"
            " advance and True Damage amplification."
        ),
    ),
    "rin": (
        "Rin Tohsaka",
        ["Flickering Stars", "Into the Unreachable Veil"],
        ["Genius of Brilliant Stars", "Rutilant Arena"],
        (
            "Tohsaka magus prodigy channeling jewel sorcery for high-burst"
            " Quantum Erudition barrages."
        ),
    ),
    "robin": (
        "Robin",
        ["Flowing Nightglow", "For Tomorrow's Journey"],
        ["Musketeer of Wild Wheat", "Lushaka, the Sunken Seas"],
        (
            "Halovian superstar whose Concerto song advances the entire team"
            " simultaneously and adds coordinated Physical hits."
        ),
    ),
    "robinsummer": (
        "Robin • Summeretto",
        ["Rise and Sing", "Long May Rainbows Adorn the Sky"],
        ["Sacerdos' Relived Ordeal", "Amphoreus, The Eternal Land"],
        (
            "Summer Remembrance variant accompanied by Summer Songbirds to"
            " restore Energy and advance allies."
        ),
    ),
    "ruanmei": (
        "Ruan Mei",
        ["Past Self in Mirror", "Memories of the Past"],
        [
            "Watchmaker, Master of Dream Machinations",
            "Subspace ASC Center",
        ],
        (
            "Genius Society Member #81 who boosts team Weakness Break"
            " Efficiency, SPD, and All-Type RES PEN."
        ),
    ),
    "saber": (
        "Saber",
        ["A Thankless Coronation", "I Am As You Behold"],
        ["Wavestrider Captain", "Rutilant Arena"],
        (
            "King of Knights wielding Excalibur to unleash massive Wind"
            " Destruction waves fueled by Core Resonance."
        ),
    ),
    "seele": (
        "Seele",
        ["In the Night", "Cruising in the Stellar Sea"],
        ["Genius of Brilliant Stars", "Rutilant Arena"],
        (
            "Wildfire vanguard of Belobog who chains Resurgence extra turns"
            " after cutting down targets."
        ),
    ),
    "silverwolf": (
        "Silver Wolf",
        ["Lies Dance on the Breeze", "Incessant Rain"],
        ["Eagle of Twilight Line", "Lushaka, the Sunken Seas"],
        (
            "Stellaron Hunter master hacker who implants custom Weaknesses and"
            " shreds enemy DEF across the field."
        ),
    ),
    "sparkle": (
        "Sparkle",
        ["Earthly Escapade", "Dance! Dance! Dance!"],
        ["Sacerdos' Relived Ordeal", "Lushaka, the Sunken Seas"],
        (
            "Masked Fool who raises the team's Skill Point cap and funnels huge"
            " CRIT DMG and action advance to carries."
        ),
    ),
    "sparxie": (
        "Sparxie",
        ["Dazzled by a Flowery World", "Today's Good Luck"],
        ["Ever-Glorious Magical Girl", "Punklorde Stage Zero"],
        (
            "Flamboyant Fire Elation carry who converts ATK and Punchline"
            " stacks into explosive showtime finishers."
        ),
    ),
    "sunday": (
        "Sunday",
        ["A Grounded Ascent", "But the Battle Isn't Over"],
        ["Sacerdos' Relived Ordeal", "Lushaka, the Sunken Seas"],
        (
            "Former Oak Family head who advances both a hypercarry and their"
            " summon while refunding Energy and SP."
        ),
    ),
    "sw999": (
        "Silver Wolf Lv.999",
        ["Lies Dance on the Breeze", "Before the Tutorial Mission Starts"],
        ["Genius of Brilliant Stars", "Punklorde Stage Zero"],
        (
            "Overclocked Level 999 anomaly variant of Silver Wolf archived in"
            " ASTRIX's special vault."
        ),
    ),
    "theherta": (
        "The Herta",
        ["Into the Unreachable Veil", "Today Is Another Peaceful Day"],
        [
            "Scholar Lost in Erudition",
            "Izumo Gensei and Takama Divine Realm",
        ],
        (
            "Genius Society Member #83 who stacks Interpretation across waves"
            " to unleash devastating Enhanced Skills."
        ),
    ),
    "tribbie": (
        "Tribbie",
        ["If Time Were a Flower", "Dance! Dance! Dance!"],
        ["Poet of Mourning Collapse", "Bone Collection's Serene Demesne"],
        (
            "Messenger of Janusopolis whose tri-fold zone grants All-Type RES"
            " PEN and triggers frequent follow-up bombardments."
        ),
    ),
    "waveflair": (
        "Aventurine • Waveflair",
        ["Inherently Unjust Destiny", "Trend of the Universal Market"],
        ["Knight of Purity Palace", "Broken Keel"],
        (
            "Sun-drenched coastal Preservation variant fortifying allies with"
            " layered wager shields and counter-attacks."
        ),
    ),
    "yaoguang": (
        "Yaoguang",
        ["When She Decided to See", "Mushy Shroomy's Adventures"],
        ["Diviner of Distant Reach", "Tengoku@Livestream"],
        (
            "Xianzhou Yuque Seer Strategist whose Bountiful Luck zone"
            " supercharges Elation Punchlines and RES PEN."
        ),
    ),
    "yunli": (
        "Yunli",
        ["Dance at Sunset", "On the Fall of an Aeon"],
        ["The Wind-Soaring Valorous", "Duran, Dynasty of Running Wolves"],
        (
            "Zhuming sword prodigy who parries incoming strikes with Intuitive:"
            " Cull counter-slashes."
        ),
    ),
    "zhongli": (
        "Zhongli",
        ["Vortex Vanquisher", "Black Tassel"],
        ["Tenacity of the Millelith", "Archaic Petra"],
        (
            "Consultant of Wangsheng Funeral Parlor whose Jade Shield grants"
            " near-invulnerability and universal RES shred."
        ),
    ),
    "furina": (
        "Furina",
        ["Splendor of Tranquil Waters", "Fleuve Cendre Ferryman"],
        ["Golden Troupe", "Marechaussee Hunter"],
        (
            "Regina of All Waters whose Salon Solitaire and Fanfare stacks"
            " convert team HP fluctuations into massive DMG bonuses."
        ),
    ),
    "neuvillette": (
        "Neuvillette",
        ["Tome of the Eternal Flow", "Prototype Amber"],
        ["Marechaussee Hunter", "Heart of Depth"],
        (
            "Iudex of Fontaine who absorbs Sourcewater Droplets to unleash"
            " continuous, sweeping Equitable Judgment hydro torrents."
        ),
    ),
    "arlecchino": (
        "Arlecchino",
        ["Crimson Moon's Semblance", "White Tassel"],
        ["Fragment of Harmonic Whimsy", "Gladiator's Finale"],
        (
            "Fourth of the Fatui Harbingers who converts Bond of Life into"
            " scorching Masque of the Red Death normal attacks."
        ),
    ),
    "mavuika": (
        "Mavuika",
        ["A Thousand Blazing Suns", "Serpent Spine"],
        ["Obsidian Codex", "Scroll of the Hero of Cinder City"],
        (
            "Pyro Archon of Natlan who fuels Fighting Spirit through Nightsoul"
            " bursts to unleash blazing Flamestrider slashes."
        ),
    ),
    "miyabi": (
        "Hoshimi Miyabi",
        ["Hailstorm Shrine", "Fusion Compiler"],
        ["Branch & Blade Song", "Woodpecker Electro"],
        (
            "Chief of Hollow Special Operations Section 6 wielding Tailless in"
            " Frostburn-powered Shimotsuki stances."
        ),
    ),
    "camellya": (
        "Camellya",
        ["Red Spring", "Emerald of Genesis"],
        ["Havoc Eclipse", "Moonlit Clouds"],
        (
            "Black Shores Bloom Bearer spinning in crimson vines to unleash"
            " devastating Ephemeral Havoc bursts."
        ),
    ),
    "shorekeeper": (
        "The Shorekeeper",
        ["Stellar Symphony", "Variation"],
        ["Rejuvenating Glow", "Fallacy of No Return"],
        (
            "Guardian of the Black Shores whose Stellarealm heals allies and"
            " elevates team-wide CRIT Rate and CRIT DMG."
        ),
    ),
}

WEAPON_DESCRIPTIONS = {
    "whereabouts should dreams rest": (
        "Increases Break Effect by 60%. Deals 24% increased Break DMG to"
        " targets afflicted with Routed and reduces their SPD by 20%."
    ),
    "along the passing shore": (
        "Increases CRIT DMG by 36%. Inflicts Mirage Fizzle on hit, boosting"
        " DMG dealt by 24% and Ultimate DMG by an additional 24%."
    ),
    "a grounded ascent": (
        "After using Skill or Ultimate on one ally, regenerates 6 Energy and"
        " grants 1 stack of Hymn (+15% DMG up to 3 stacks), recovering 1 SP"
        " every 2 triggers."
    ),
    "flowing nightglow": (
        "Gains Cantillation stacks (+3% ERR each) when allies attack. Using"
        " Ultimate grants +48% ATK to the wearer and +24% DMG to the entire"
        " team."
    ),
    "make farewells more beautiful": (
        "Increases Max HP by 30%. When the wearer or memosprite loses HP,"
        " ignores 30% of enemy DEF and advances action by 12% when the"
        " memosprite disappears."
    ),
    "thus burns the dawn": (
        "Increases Base SPD by 12 and ignores 18% of enemy DEF. After using"
        " Ultimate, gains Blazing Sun to boost all DMG dealt by 60%."
    ),
    "this love forever": (
        "Increases SPD by 18%. Enhances memosprite ally buffs and amplifies"
        " team-wide CRIT DMG and True DMG output."
    ),
    "i venture forth to hunt": (
        "Increases CRIT Rate by 15%. Launching Follow-up ATKs grants Luminflux,"
        " allowing Ultimate DMG to ignore up to 54% of enemy DEF."
    ),
    "inherently unjust destiny": (
        "Increases DEF by 40% and grants +40% CRIT DMG when providing shields."
        " Follow-up attacks inflict +10% DMG taken on targets."
    ),
    "before dawn": (
        "Increases CRIT DMG by 36% and Skill/Ultimate DMG by 18%. Gaining"
        " Somnus Corpus boosts Follow-up ATK DMG by 48%."
    ),
    "into the unreachable veil": (
        "Increases CRIT Rate by 12% and Skill/Ultimate DMG by 60%. Consuming"
        " 140+ Energy recovers 1 Skill Point."
    ),
    "time woven into gold": (
        "Increases Base SPD by 12. Each Brocade stack increases CRIT DMG by 9%"
        " (up to 6 stacks) and boosts Basic ATK DMG at max stacks."
    ),
    "the hell where ideals burn": (
        "Increases CRIT Rate by 16%. When team max SP is 6 or higher, boosts"
        " ATK by 40% and stacks additional ATK after every Skill."
    ),
    "a thankless coronation": (
        "Increases CRIT DMG by 36%. Using Ultimate boosts ATK by 40% and"
        " regenerates 10% Max Energy when Max Energy is 300 or higher."
    ),
    "why does the ocean sing": (
        "Increases Effect Hit Rate by 40%. Enemies afflicted with the wearer's"
        " DoTs enter Enthrallment, taking +30% DoT DMG and granting +10% team"
        " SPD."
    ),
    "lies dance on the breeze": (
        "Increases SPD by 18%. Attacking enemies has a 120% base chance to"
        " inflict Baffle (-16% DEF) and Theft (-8% DEF)."
    ),
    "life should be cast to flames": (
        "Regenerates 10 Energy at turn start. Attacking Weakness-implanted"
        " enemies reduces their DEF by 12% and boosts DMG dealt by 60%."
    ),
    "if time were a flower": (
        "Increases CRIT DMG by 36%. Triggers Presage after follow-up attacks"
        " to regenerate Energy and grant +48% CRIT DMG to the team."
    ),
    "long may rainbows adorn the sky": (
        "Increases SPD by 18%. Consumes ally HP when using Basic/Skill/Ultimate"
        " to deal extra Additional DMG and boost enemy DMG taken by 18%."
    ),
    "flame of blood blaze my path": (
        "Increases Max HP by 18% and incoming healing by 20%. Consuming HP"
        " boosts Skill/Ultimate DMG by 30% (up to 60% when >500 HP lost)."
    ),
    "reforged remembrance": (
        "Increases Effect Hit Rate by 40%. Gaining Prophet stacks from DoT"
        " types boosts ATK by 5% and ignores 7.2% DEF per stack."
    ),
    "sailing towards a second life": (
        "Increases Break Effect by 60%. Break DMG ignores 20% DEF, and boosts"
        " SPD by 12% when Break Effect reaches 150%+."
    ),
    "past self in mirror": (
        "Increases Break Effect by 60%. Using Ultimate grants +24% team DMG"
        " for 3 turns, recovers 1 SP at 150%+ Break Effect, and restores 10"
        " Energy per wave."
    ),
    "splendor of tranquil waters": (
        "Increases Skill DMG by 24% when ally HP changes (up to 3 stacks) and"
        " boosts Max HP by 28% when other allies' HP fluctuates."
    ),
    "tome of the eternal flow": (
        "Increases Max HP by 16%. Charged Attack DMG increases by 14% per HP"
        " fluctuation stack (up to 3 stacks) and restores 8 Energy at max"
        " stacks."
    ),
    "crimson moons semblance": (
        "Grants a Bond of Life equal to 25% Max HP on Charged Attack hit and"
        " increases DMG dealt by up to 36% while Bond of Life is active."
    ),
    "a thousand blazing suns": (
        "Increases CRIT DMG by 20% and ATK by 28% when using an Elemental Skill"
        " or Burst, extended during Nightsoul's Blessing."
    ),
    "hailstorm shrine": (
        "Increases CRIT DMG by 48%. Using an EX Special Attack or triggering"
        " Shatter boosts Ice DMG by 20% (up to 2 stacks)."
    ),
    "red spring": (
        "Increases ATK by 12% and Basic Attack DMG by up to 40% when dealing"
        " Basic Attack DMG or consuming Concerto Energy."
    ),
    "stellar symphony": (
        "Increases Max HP by 12% and restores Concerto Energy when casting"
        " Resonance Liberation, boosting nearby allies' ATK by 14%."
    ),
}


# ==================== HELPERS ====================
def _norm_key(text: str) -> str:
  return re.sub(r"[^a-z0-9]", "", text.lower())


def _safe_add_fields(
    embed: discord.Embed, title: str, lines: list[str], inline: bool = False
):
  if not lines:
    embed.add_field(name=title, value="*None*", inline=inline)
    return
  chunks, buf = [], ""
  for line in lines:
    if len(buf) + len(line) + 1 > 980:
      chunks.append(buf)
      buf = line
    else:
      buf = f"{buf}\n{line}" if buf else line
  if buf:
    chunks.append(buf)
  for i, chunk in enumerate(chunks):
    embed.add_field(
        name=title if i == 0 else f"{title} ({i + 1})",
        value=chunk,
        inline=inline,
    )


def _infer_rarity(slug: str, raw_rarity=None) -> str:
  s = slug.lower()
  for tier in reversed(TIER_ORDER):
    if s in POPULARITY_TIERS.get(tier, set()):
      return tier
  if isinstance(raw_rarity, int) or (
      isinstance(raw_rarity, str) and raw_rarity.isdigit()
  ):
    return "Legendary" if int(raw_rarity) >= 5 else "Epic"
  return "Rare"


# ==================== SEPARATE TIER & ENTRY SELECTS ====================
class IndexSearchModal(discord.ui.Modal, title="Search Museum Index"):
  query = discord.ui.TextInput(
      label="Search by Name or Character",
      placeholder="e.g. A Grounded Ascent, Sunday, Firefly...",
      required=True,
      max_length=60,
  )

  def __init__(self, view: "MuseumIndexView"):
    super().__init__()
    self.index_view = view

  async def on_submit(self, interaction: discord.Interaction):
    q = self.query.value.strip().lower()
    entries = self.index_view.get_filtered()
    idx = next(
        (
            i
            for i, e in enumerate(entries)
            if q in e["name"].lower() or q in e.get("subtitle", "").lower()
        ),
        None,
    )
    if idx is None:
      return await interaction.response.send_message(
          f"🔍 No entry matching **`{self.query.value}`** found in current"
          " filter.",
          ephemeral=True,
      )
    self.index_view.page = idx // self.index_view.per_page
    self.index_view.cursor = idx % self.index_view.per_page
    self.index_view.show_detail = False
    self.index_view._rebuild_controls()
    embed, files = self.index_view.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self.index_view
    )


class TierSelect(discord.ui.Select):

  def __init__(self, parent_view: "MuseumIndexView"):
    self.parent_view = parent_view
    tier_defs = [
        ("ALL", "🌈", "Show all rarities"),
        ("Mythic", "🔴", "Mythic tier entries"),
        ("Legendary", "🟡", "Legendary tier entries"),
        ("Epic", "🟣", "Epic tier entries"),
        ("Rare", "🔵", "Rare tier entries"),
        ("Uncommon", "🟢", "Uncommon tier entries"),
        ("Common", "⚪", "Common tier entries"),
    ]
    options = [
        discord.SelectOption(
            label=f"Tier: {t_code}",
            value=t_code,
            description=desc,
            emoji=emo,
            default=(parent_view.tier_filter == t_code),
        )
        for t_code, emo, desc in tier_defs
    ]
    super().__init__(
        placeholder=f"🏷️ Filter by Tier (Current: {parent_view.tier_filter})",
        min_values=1,
        max_values=1,
        options=options,
        row=0,
    )

  async def callback(self, interaction: discord.Interaction):
    if interaction.user.id != self.parent_view.user_id:
      return await interaction.response.send_message(
          "This menu belongs to someone else.", ephemeral=True
      )
    self.parent_view.tier_filter = self.values[0]
    self.parent_view.page = 0
    self.parent_view.cursor = 0
    self.parent_view.show_detail = False
    self.parent_view._rebuild_controls()
    embed, files = self.parent_view.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self.parent_view
    )


class EntrySelect(discord.ui.Select):

  def __init__(self, parent_view: "MuseumIndexView"):
    self.parent_view = parent_view
    entries = parent_view.get_filtered()
    start = parent_view.page * parent_view.per_page
    slice_items = entries[start : start + parent_view.per_page]

    if not slice_items:
      options = [
          discord.SelectOption(
              label="No entries in this filter", value="NONE", default=True
          )
      ]
      disabled = True
    else:
      options = []
      for i, item in enumerate(slice_items):
        cfg = TIER_CONFIG[item["rarity"]]
        options.append(
            discord.SelectOption(
                label=f"{item['name']} [{item['game']}]"[:100],
                value=str(i),
                description=(item.get("subtitle") or item["rarity"])[:100],
                emoji=cfg["emoji"],
                default=(i == parent_view.cursor),
            )
        )
      disabled = False

    super().__init__(
        placeholder="🃏 Select a card / relic to inspect...",
        min_values=1,
        max_values=1,
        options=options[:25],
        disabled=disabled,
        row=1,
    )

  async def callback(self, interaction: discord.Interaction):
    if interaction.user.id != self.parent_view.user_id:
      return await interaction.response.send_message(
          "This menu belongs to someone else.", ephemeral=True
      )
    if self.values[0] == "NONE":
      return await interaction.response.defer()
    self.parent_view.cursor = int(self.values[0])
    self.parent_view.show_detail = False
    self.parent_view._rebuild_controls()
    embed, files = self.parent_view.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self.parent_view
    )


class MuseumIndexView(discord.ui.View):
  SECTIONS = [
      ("Weapons & Light Cones", "⚔️"),
      ("Artifacts & Relics", "🛡️"),
      ("Characters", "👤"),
  ]
  GAMES = ["ALL", "HSR", "GI", "WUWA", "ZZZ", "AE"]

  def __init__(self, cog: "MuseumGame", user_id: int):
    super().__init__(timeout=180)
    self.cog = cog
    self.user_id = user_id
    self.sec_idx = 0
    self.game_idx = 0
    self.tier_filter = "ALL"
    self.page = 0
    self.cursor = 0
    self.per_page = 12
    self.show_detail = False
    self._rebuild_controls()

  def _rebuild_controls(self):
    self.clear_items()
    self.add_item(TierSelect(self))
    self.add_item(EntrySelect(self))

    b_sec = discord.ui.Button(
        label="Sections", emoji="📚", style=discord.ButtonStyle.secondary, row=2
    )
    b_sec.callback = self.on_sections
    self.add_item(b_sec)

    b_search = discord.ui.Button(
        label="Search", emoji="🔍", style=discord.ButtonStyle.success, row=2
    )
    b_search.callback = self.on_search
    self.add_item(b_search)

    b_game = discord.ui.Button(
        label=f"Game: {self.GAMES[self.game_idx]}",
        emoji="🌐",
        style=discord.ButtonStyle.secondary,
        row=2,
    )
    b_game.callback = self.on_game
    self.add_item(b_game)

    b_prev = discord.ui.Button(
        label="Prev", emoji="◀️", style=discord.ButtonStyle.secondary, row=3
    )
    b_prev.callback = self.on_prev
    self.add_item(b_prev)

    b_next = discord.ui.Button(
        label="Next", emoji="▶️", style=discord.ButtonStyle.secondary, row=3
    )
    b_next.callback = self.on_next
    self.add_item(b_next)

    b_view = discord.ui.Button(
        label="Back" if self.show_detail else "View",
        emoji="🖼️",
        style=discord.ButtonStyle.primary,
        row=3,
    )
    b_view.callback = self.on_view
    self.add_item(b_view)

  def get_filtered(self) -> list[dict]:
    sec_name, _ = self.SECTIONS[self.sec_idx]
    g_filter = self.GAMES[self.game_idx]
    items = [v for v in self.cog.index_entries if v["section"] == sec_name]
    if g_filter != "ALL":
      items = [v for v in items if v["game"] == g_filter]
    if self.tier_filter != "ALL":
      items = [v for v in items if v["rarity"] == self.tier_filter]
    items.sort(key=lambda x: x["name"], reverse=True)
    return items

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    sec_name, sec_emoji = self.SECTIONS[self.sec_idx]
    g_label = self.GAMES[self.game_idx]
    t_label = self.tier_filter
    entries = self.get_filtered()
    total = len(entries)
    total_pages = max(1, (total + self.per_page - 1) // self.per_page)
    self.page = min(self.page, total_pages - 1)

    if total == 0:
      embed = discord.Embed(
          title=f"{sec_emoji} {sec_name} [{g_label} | {t_label}]",
          description="No entries match this filter.",
          color=discord.Color.dark_grey(),
      )
      embed.set_footer(
          text=(
              "Supports .png & .webp in images/<game>/lightcone/ • Tiers: ⚪ →"
              " 🔴"
          )
      )
      return embed, []

    start = self.page * self.per_page
    slice_items = entries[start : start + self.per_page]
    self.cursor = min(self.cursor, len(slice_items) - 1)

    if self.show_detail:
      item = slice_items[self.cursor]
      cfg = TIER_CONFIG[item["rarity"]]
      embed = discord.Embed(
          title=f"{cfg['emoji']} {item['name']} [{item['game']}]",
          description=(
              f"📖 **Description / Effect:**\n*{item.get('lore') or cfg['lore']}*\n\n"
              f"**Section:** `{item['section']}`\n"
              "**Associated Wielder(s):**"
              f" *{item.get('subtitle', 'Universal')}*"
          ),
          color=cfg["color"],
      )
      embed.add_field(name="Tier", value=f"**{item['rarity']}**", inline=True)
      embed.add_field(
          name="Coin Multiplier",
          value=f"**x{cfg['value_bonus']:.2f}**",
          inline=True,
      )

      files: list[discord.File] = []
      local_img = item.get("local_image")
      if local_img and os.path.exists(local_img):
        safe_fname = re.sub(
            r"[^a-zA-Z0-9._-]", "_", os.path.basename(local_img)
        )
        files.append(discord.File(local_img, filename=safe_fname))
        embed.set_image(url=f"attachment://{safe_fname}")
      elif item.get("image_url"):
        embed.set_image(url=item["image_url"])

      embed.set_footer(
          text=(
              "Supports .png & .webp in images/<game>/lightcone/ • Tiers: ⚪ →"
              " 🔴"
          )
      )
      return embed, files

    lines = []
    for idx, it in enumerate(slice_items):
      cfg = TIER_CONFIG[it["rarity"]]
      ptr = "👉" if idx == self.cursor else "•"
      sub = f" — *{it['subtitle']}*" if it.get("subtitle") else ""
      lines.append(f"{ptr} {cfg['emoji']} **{it['name']}** `[{it['game']}]`{sub}")

    embed = discord.Embed(
        title=f"{sec_emoji} {sec_name} [{g_label} | {t_label}]",
        description=(
            f"Total: **{total}** • Game: `{g_label}` • Tier: `{t_label}` •"
            f" Page **{self.page + 1}/{total_pages}**\nUse the **Tier** menu"
            " to filter rarity, pick a card in the **Card** menu, then press"
            " **View**."
        ),
        color=discord.Color.gold(),
    )
    _safe_add_fields(
        embed,
        f"📜 Entries ({start + 1}–{start + len(slice_items)} of {total})",
        lines,
    )
    embed.set_footer(
        text=(
            "Supports .png & .webp in images/<game>/lightcone/ • Tiers: ⚪ → 🔴"
        )
    )
    return embed, []

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if interaction.user.id != self.user_id:
      await interaction.response.send_message(
          "This menu belongs to someone else.", ephemeral=True
      )
      return False
    return True

  async def on_sections(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.sec_idx = (self.sec_idx + 1) % len(self.SECTIONS)
    self.page = 0
    self.cursor = 0
    self.show_detail = False
    self._rebuild_controls()
    embed, files = self.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self
    )

  async def on_search(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await interaction.response.send_modal(IndexSearchModal(self))

  async def on_game(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.game_idx = (self.game_idx + 1) % len(self.GAMES)
    self.page = 0
    self.cursor = 0
    self.show_detail = False
    self._rebuild_controls()
    embed, files = self.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self
    )

  async def on_prev(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    total_pages = max(
        1, (len(self.get_filtered()) + self.per_page - 1) // self.per_page
    )
    self.page = (self.page - 1) % total_pages
    self.cursor = 0
    self.show_detail = False
    self._rebuild_controls()
    embed, files = self.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self
    )

  async def on_next(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    total_pages = max(
        1, (len(self.get_filtered()) + self.per_page - 1) // self.per_page
    )
    self.page = (self.page + 1) % total_pages
    self.cursor = 0
    self.show_detail = False
    self._rebuild_controls()
    embed, files = self.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self
    )

  async def on_view(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.show_detail = not self.show_detail
    self._rebuild_controls()
    embed, files = self.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self
    )


# ==================== PAGINATED ACHIEVEMENTS VIEW ====================
class AchievementsView(discord.ui.View):

  def __init__(
      self, user_id: int, unlocked: list[str], equipped_title: str | None
  ):
    super().__init__(timeout=120)
    self.user_id = user_id
    self.unlocked = set(unlocked)
    self.equipped_title = equipped_title
    self.page = 0
    self.per_page = 6
    self.total_pages = (len(ACHIEVEMENTS) + self.per_page - 1) // self.per_page

  def build_embed(self) -> discord.Embed:
    start = self.page * self.per_page
    chunk = ACHIEVEMENTS[start : start + self.per_page]
    lines = []
    for ach in chunk:
      is_done = ach["id"] in self.unlocked
      status = "✅" if is_done else "🔒"
      eq = " **[EQUIPPED]**" if self.equipped_title == ach["title"] else ""
      lines.append(
          f"{status} {ach['icon']} **{ach['name']}** — Title:"
          f" `{ach['title']}`{eq}\n┗ *{ach['desc']}* | Buff:"
          f" **{ach['buff_text']}** (`+{ach['reward_coins']:,}🪙`)"
      )

    embed = discord.Embed(
        title=(
            f"🏆 Museum Achievements & Titles"
            f" ({len(self.unlocked)}/{len(ACHIEVEMENTS)})"
        ),
        description=(
            "Equip any unlocked title with `a title <title_name>` to activate"
            " its passive stat buff!"
        ),
        color=discord.Color.gold(),
    )
    _safe_add_fields(embed, f"Page {self.page + 1}/{self.total_pages}", lines)
    return embed

  @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary)
  async def prev_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if interaction.user.id != self.user_id:
      return await interaction.response.send_message(
          "This menu belongs to someone else.", ephemeral=True
      )
    self.page = (self.page - 1) % self.total_pages
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
  async def next_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if interaction.user.id != self.user_id:
      return await interaction.response.send_message(
          "This menu belongs to someone else.", ephemeral=True
      )
    self.page = (self.page + 1) % self.total_pages
    await interaction.response.edit_message(embed=self.build_embed(), view=self)


# ==================== MAIN COG: MuseumGame ====================
class MuseumGame(commands.Cog):

  def __init__(self, bot: commands.Bot):
    self.bot = bot
    self.save_file = "museum_saves.json"
    self.github_token = os.getenv("GITHUB_TOKEN") or os.getenv("astrix_save")
    self.github_repo = os.getenv("GITHUB_REPO", "")
    self.github_raw = os.getenv("GITHUB_RAW_BASE", "").rstrip("/")
    self.event_channel_id = int(os.getenv("EVENT_CHANNEL_ID", "0"))

    self.artifact_pool: dict[str, dict] = {}
    self.index_entries: list[dict] = []
    self._registry_synced = False

    self._sync_character_registry(force=True)
    self.auto_geode_event_task.start()

  def cog_unload(self):
    self.auto_geode_event_task.cancel()

  # -------------------- DATA PERSISTENCE --------------------
  def _load_saves(self) -> dict:
    if os.path.exists(self.save_file):
      try:
        with open(self.save_file, "r", encoding="utf-8") as f:
          data = json.load(f)
          if isinstance(data, dict):
            return data
      except Exception:
        pass
    return {}

  async def _save_data(self, data: dict):
    with open(self.save_file, "w", encoding="utf-8") as f:
      json.dump(data, f, ensure_ascii=False, indent=2)

    if self.github_token and self.github_repo:
      url = f"https://api.github.com/repos/{self.github_repo}/contents/{self.save_file}"
      headers = {
          "Authorization": f"token {self.github_token}",
          "Accept": "application/vnd.github.v3+json",
      }
      try:
        async with aiohttp.ClientSession() as session:
          sha = None
          async with session.get(url, headers=headers) as resp:
            if resp.status == 200:
              sha = (await resp.json()).get("sha")
          encoded = base64.b64encode(
              json.dumps(data, indent=2).encode("utf-8")
          ).decode("utf-8")
          payload = {"message": "Update museum_saves.json", "content": encoded}
          if sha:
            payload["sha"] = sha
          async with session.put(url, headers=headers, json=payload) as _:
            pass
      except Exception as e:
        print(f"[GitHub Sync Error]: {e}")

  def _get_player(self, uid: str, data: dict) -> dict:
    if uid not in data or not isinstance(data[uid], dict):
      data[uid] = {
          "started": False,
          "coins": 500,
          "museum_lv": 1,
          "dig_lv": 1,
          "fragments": {},
          "completed": [],
          "displayed": [],
          "stones": {"rough": 1, "astral": 0, "primordial": 0},
          "achievements": [],
          "equipped_title": None,
          "expedition_end": None,
          "expeditions_claimed": 0,
          "stones_cracked": 0,
          "pity": 0,
          "streak": 0,
          "last_daily": None,
          "last_vote": None,
          "last_income_claim": datetime.now().isoformat(),
      }
    p = data[uid]
    p.setdefault("stones", {"rough": 0, "astral": 0, "primordial": 0})
    p.setdefault("achievements", [])
    p.setdefault("equipped_title", None)
    p.setdefault("expeditions_claimed", 0)
    p.setdefault("stones_cracked", 0)
    p.setdefault("pity", 0)
    return p

  # -------------------- SUBFOLDER IMAGE SCANNER & REGISTRY --------------------
  def _build_image_index(self) -> dict[tuple[str, str], str]:
    img_map: dict[tuple[str, str], str] = {}
    base_images = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "images"
    )
    if not os.path.exists(base_images):
      base_images = "images"
    if not os.path.exists(base_images):
      return img_map

    for root, _, files in os.walk(base_images):
      rel = os.path.relpath(root, base_images)
      parts = rel.split(os.sep)
      game_code = parts[0].upper() if parts and parts[0] != "." else "HSR"
      sub_folder = parts[1].lower() if len(parts) > 1 else ""

      for fname in files:
        if fname.startswith(".") or not fname.lower().endswith(
            (".png", ".webp", ".jpg", ".jpeg")
        ):
          continue
        full_path = os.path.join(root, fname)
        stem = os.path.splitext(fname)[0]
        clean_stem = re.split(r"\s*[·•|]\s*", stem)[0].strip()
        norm_full = _norm_key(stem)
        norm_clean = _norm_key(clean_stem)

        img_map[(game_code, norm_clean)] = full_path
        img_map[(game_code, norm_full)] = full_path
        if sub_folder:
          img_map[(f"{game_code}:{sub_folder}", norm_clean)] = full_path
          img_map[(f"{game_code}:{sub_folder}", norm_full)] = full_path
    return img_map

  def _find_local_image(
      self, img_map: dict, game_code: str, item_name: str, folder_hint: str = ""
  ) -> str | None:
    g = game_code.upper()
    norm = _norm_key(item_name)
    if folder_hint and (f"{g}:{folder_hint}", norm) in img_map:
      return img_map[(f"{g}:{folder_hint}", norm)]
    if (g, norm) in img_map:
      return img_map[(g, norm)]
    for (k_game, k_norm), path in img_map.items():
      if k_game.startswith(g) and norm and (norm in k_norm or k_norm in norm):
        return path
    return None

  def _get_weapon_desc(
      self, weapon_name: str, owners: list[str], game_code: str
  ) -> str:
    clean_key = re.sub(r"[^a-z0-9 ]", "", weapon_name.lower()).strip()
    if clean_key in WEAPON_DESCRIPTIONS:
      return WEAPON_DESCRIPTIONS[clean_key]
    owner_txt = ", ".join(owners) if owners else "multiple characters"
    type_label = {
        "HSR": "Light Cone",
        "GI": "Weapon",
        "WUWA": "Weapon",
        "ZZZ": "W-Engine",
        "AE": "Weapon",
    }.get(game_code.upper(), "Armament")
    return (
        f"Signature / recommended {type_label} for **{owner_txt}** in"
        f" {game_code.upper()}."
    )

  def _sync_character_registry(self, force: bool = False):
    if self._registry_synced and not force:
      return
    self.artifact_pool.clear()
    self.index_entries.clear()

    img_map = self._build_image_index()
    weapons_seen: dict[str, dict] = {}
    sets_seen: dict[str, dict] = {}

    for slug, (cname, wpns, sets, lore) in KNOWN_CHAR_DATA.items():
      game = (
          "GI"
          if slug
          in ("furina", "neuvillette", "arlecchino", "mavuika", "zhongli")
          else (
              "ZZZ"
              if slug == "miyabi"
              else (
                  "WUWA" if slug in ("camellya", "shorekeeper") else "HSR"
              )
          )
      )
      rarity = _infer_rarity(slug)
      local_char_img = self._find_local_image(
          img_map, game, slug, folder_hint="character"
      ) or self._find_local_image(img_map, game, cname)

      self.index_entries.append({
          "name": cname,
          "game": game,
          "section": "Characters",
          "rarity": rarity,
          "subtitle": ", ".join(wpns[:1]),
          "lore": lore,
          "local_image": local_char_img,
      })

      for idx, w in enumerate(wpns):
        w_rarity = (
            rarity
            if idx == 0
            else ("Epic" if rarity in ("Mythic", "Legendary") else "Rare")
        )
        if w not in weapons_seen:
          weapons_seen[w] = {
              "name": w,
              "game": game,
              "section": "Weapons & Light Cones",
              "rarity": w_rarity,
              "owners": [cname],
              "local_image": self._find_local_image(
                  img_map, game, w, folder_hint="lightcone"
              ),
          }
        elif cname not in weapons_seen[w]["owners"]:
          weapons_seen[w]["owners"].append(cname)

      for s in sets:
        s_rarity = "Legendary" if rarity == "Mythic" else "Epic"
        if s not in sets_seen:
          sets_seen[s] = {
              "name": s,
              "game": game,
              "section": "Artifacts & Relics",
              "rarity": s_rarity,
              "owners": [cname],
              "lore": f"Relic / Artifact set equipped by {cname}.",
              "local_image": self._find_local_image(
                  img_map, game, s, folder_hint="relic"
              ),
          }
        elif cname not in sets_seen[s]["owners"]:
          sets_seen[s]["owners"].append(cname)

    for path in glob.glob("**/*.json", recursive=True):
      base = os.path.basename(path).lower()
      if base in ("museum_saves.json", "package.json", "tsconfig.json"):
        continue
      try:
        with open(path, "r", encoding="utf-8") as f:
          raw = json.load(f)
        records = (
            raw
            if isinstance(raw, list)
            else (list(raw.values()) if isinstance(raw, dict) else [])
        )
        for rec in records:
          if not isinstance(rec, dict) or "name" not in rec:
            continue
          cname = str(rec["name"])
          g_code = str(rec.get("game", "HSR")).upper()
          c_slug = _norm_key(cname)
          rarity = _infer_rarity(c_slug, rec.get("rarity"))

          if not any(
              e["name"] == cname and e["section"] == "Characters"
              for e in self.index_entries
          ):
            self.index_entries.append({
                "name": cname,
                "game": g_code,
                "section": "Characters",
                "rarity": rarity,
                "subtitle": (
                    f"{rec.get('element', '')} {rec.get('path', '')}".strip()
                ),
                "lore": rec.get("title", f"Playable character from {g_code}."),
                "image_url": rec.get("image"),
                "local_image": self._find_local_image(
                    img_map, g_code, cname, folder_hint="character"
                ),
            })

          for idx, w in enumerate(rec.get("weapons", [])):
            wname = w["name"] if isinstance(w, dict) else str(w)
            w_rarity = rarity if idx == 0 else "Epic"
            if wname not in weapons_seen:
              weapons_seen[wname] = {
                  "name": wname,
                  "game": g_code,
                  "section": "Weapons & Light Cones",
                  "rarity": w_rarity,
                  "owners": [cname],
                  "local_image": self._find_local_image(
                      img_map, g_code, wname, folder_hint="lightcone"
                  ),
              }
            elif cname not in weapons_seen[wname]["owners"]:
              weapons_seen[wname]["owners"].append(cname)

          for s in rec.get("sets", []):
            sname = s["name"] if isinstance(s, dict) else str(s)
            if not sname:
              continue
            if sname not in sets_seen:
              sets_seen[sname] = {
                  "name": sname,
                  "game": g_code,
                  "section": "Artifacts & Relics",
                  "rarity": "Epic",
                  "owners": [cname],
                  "lore": f"Relic / Artifact set from {g_code}.",
                  "local_image": self._find_local_image(
                      img_map, g_code, sname, folder_hint="relic"
                  ),
              }
            elif cname not in sets_seen[sname]["owners"]:
              sets_seen[sname]["owners"].append(cname)
      except Exception:
        continue

    base_images = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "images"
    )
    if not os.path.exists(base_images):
      base_images = "images"
    if os.path.exists(base_images):
      for root, _, files in os.walk(base_images):
        rel = os.path.relpath(root, base_images)
        parts = rel.split(os.sep)
        if len(parts) >= 2 and parts[1].lower() in (
            "lightcone",
            "lightcones",
            "weapon",
            "weapons",
            "wengine",
        ):
          g_code = parts[0].upper()
          for fname in sorted(files):
            if fname.startswith(".") or not fname.lower().endswith(
                (".png", ".webp", ".jpg", ".jpeg")
            ):
              continue
            stem = os.path.splitext(fname)[0]
            clean_name = re.split(r"\s*[·•|]\s*", stem)[0].strip()
            if (
                " - " in clean_name
                and _norm_key(clean_name.split(" - ", 1)[0]) in KNOWN_CHAR_DATA
            ):
              char_hint, w_title = clean_name.split(" - ", 1)
              owners_init = [KNOWN_CHAR_DATA[_norm_key(char_hint)][0]]
            else:
              w_title = clean_name
              owners_init = []

            full_p = os.path.join(root, fname)
            if w_title not in weapons_seen:
              weapons_seen[w_title] = {
                  "name": w_title,
                  "game": g_code,
                  "section": "Weapons & Light Cones",
                  "rarity": "Legendary" if owners_init else "Epic",
                  "owners": owners_init,
                  "local_image": full_p,
              }
            else:
              weapons_seen[w_title]["local_image"] = full_p
              for o in owners_init:
                if o not in weapons_seen[w_title]["owners"]:
                  weapons_seen[w_title]["owners"].append(o)

    for wname, info in weapons_seen.items():
      info["subtitle"] = (
          ", ".join(info["owners"])
          if info["owners"]
          else "Universal Light Cone / Weapon"
      )
      info["lore"] = self._get_weapon_desc(wname, info["owners"], info["game"])
      if not info.get("local_image"):
        info["local_image"] = self._find_local_image(
            img_map, info["game"], wname, folder_hint="lightcone"
        )
      self.index_entries.append(info)
      self.artifact_pool[wname] = info

    for sname, info in sets_seen.items():
      info["subtitle"] = ", ".join(info["owners"])
      self.index_entries.append(info)
      self.artifact_pool[sname] = info

    self._registry_synced = True

  # -------------------- ACHIEVEMENT & BUFF ENGINE --------------------
  def _get_title_buff(self, player: dict) -> tuple[str | None, float]:
    eq = player.get("equipped_title")
    if eq and eq in TITLE_TO_ACH:
      ach = TITLE_TO_ACH[eq]
      if ach["id"] in player.get("achievements", []):
        return ach["buff_type"], float(ach["buff_val"])
    return None, 0.0

  def _evaluate_achievements(self, player: dict) -> list[str]:
    unlocked = set(player.get("achievements", []))
    newly = []

    def unlock(aid: str):
      if aid not in unlocked and aid in ACHIEVEMENT_MAP:
        unlocked.add(aid)
        ach = ACHIEVEMENT_MAP[aid]
        player["coins"] += ach["reward_coins"]
        if not player.get("equipped_title"):
          player["equipped_title"] = ach["title"]
        newly.append(
            f"🏆 **{ach['name']}** (`{ach['title']}`) —"
            f" +{ach['reward_coins']:,} Coins"
        )

    completed = player.get("completed", [])
    mythic_cnt = sum(
        1
        for k in completed
        if self.artifact_pool.get(k, {}).get("rarity") == "Mythic"
    )
    legendary_cnt = sum(
        1
        for k in completed
        if self.artifact_pool.get(k, {}).get("rarity") == "Legendary"
    )

    if player.get("started"):
      unlock("novice_curator")
    if len(completed) >= 1:
      unlock("first_restoration")
    if len(completed) >= 10:
      unlock("collector_10")
    if len(completed) >= 30:
      unlock("collector_30")
    if legendary_cnt >= 1:
      unlock("legendary_owner")
    if mythic_cnt >= 1:
      unlock("mythic_owner")
    if mythic_cnt >= 5:
      unlock("mythic_5")
    if player.get("expeditions_claimed", 0) >= 10:
      unlock("expedition_10")
    if player.get("streak", 0) >= 7:
      unlock("streak_7")
    if player.get("coins", 0) >= 10000:
      unlock("tycoon_10k")
    if player.get("stones_cracked", 0) >= 10:
      unlock("geode_breaker")

    player["achievements"] = list(unlocked)
    return newly

  def _roll_item(self, luck_mult: float = 1.0, min_tier: str = "Common") -> str:
    min_idx = TIER_ORDER.index(min_tier) if min_tier in TIER_ORDER else 0
    allowed = TIER_ORDER[min_idx:]
    weights = []
    for t in allowed:
      w = TIER_CONFIG[t]["weight"]
      if t in ("Rare", "Epic", "Legendary", "Mythic"):
        w *= luck_mult
      weights.append(w)
    tier = random.choices(allowed, weights=weights, k=1)[0]
    pool = [k for k, v in self.artifact_pool.items() if v["rarity"] == tier]
    if not pool:
      pool = list(self.artifact_pool.keys())
    return random.choice(pool)

  # -------------------- HOURLY AUTO GEODE EVENT --------------------
  @tasks.loop(hours=2)
  async def auto_geode_event_task(self):
    data = self._load_saves()
    if self._get_active_event(data):
      return
    if random.random() < 0.45:
      ev_name = random.choice(AUTO_EVENT_NAMES)
      msg = await self.set_global_event(
          multiplier=2.0, hours=1.0, name=ev_name, auto_triggered=True
      )
      channel = (
          self.bot.get_channel(self.event_channel_id)
          if self.event_channel_id
          else None
      )
      if not channel:
        for g in self.bot.guilds:
          if (
              g.system_channel
              and g.system_channel.permissions_for(g.me).send_messages
          ):
            channel = g.system_channel
            break
      if channel:
        embed = discord.Embed(
            title=f"🌋 ARCHAEOLOGICAL GEODE EVENT: {ev_name}!",
            description=(
                f"{msg}\n"
                "• **Primordial Relic Core** (`🌟`) unlocked in `a geode` & `a"
                " crack`!\n"
                "• **100% Geode Stone drop** on every expedition claim (`a"
                " claim`)!"
            ),
            color=discord.Color.orange(),
        )
        await channel.send(embed=embed)

  @auto_geode_event_task.before_loop
  async def _before_auto_event(self):
    await self.bot.wait_until_ready()

  # -------------------- GLOBAL EVENT & GOD-MODE --------------------
  def _get_active_event(self, data: dict) -> dict | None:
    ev = data.get("_global_event")
    if not isinstance(ev, dict):
      return None
    ends_at_str = ev.get("ends_at")
    if not ends_at_str:
      return None
    ends_at = datetime.fromisoformat(ends_at_str)
    if datetime.now() >= ends_at:
      return None
    rem = ends_at - datetime.now()
    hrs, rem_sec = divmod(int(rem.total_seconds()), 3600)
    mins, _ = divmod(rem_sec, 60)
    return {
        "name": ev.get("name", "Multiverse Fever"),
        "multiplier": float(ev.get("multiplier", 2.0)),
        "time_left": f"{hrs}h {mins}m",
    }

  async def set_global_event(
      self,
      multiplier: float,
      hours: float,
      name: str = "Multiverse Fever",
      auto_triggered: bool = False,
  ) -> str:
    data = self._load_saves()
    if multiplier <= 1.0 or hours <= 0:
      data.pop("_global_event", None)
      await self._save_data(data)
      return (
          "🛑 **Global Event Ended.** Drop rates and Coin income returned to"
          " normal."
      )

    ends_at = datetime.now() + timedelta(hours=hours)
    data["_global_event"] = {
        "name": name,
        "multiplier": round(multiplier, 2),
        "ends_at": ends_at.isoformat(),
    }
    await self._save_data(data)
    return (
        f"🎉 **Global Event Started: `{name}`!**\n"
        f"• **Bonus:** **x{multiplier:.2f}** Museum Coin Income & Rare+ Drop"
        " Luck\n"
        f"• **Duration:** **{hours:g} hour(s)**"
    )

  async def grant_full_unlock(self, uid: str) -> str:
    self._sync_character_registry(force=True)
    data = self._load_saves()
    player = self._get_player(uid, data)

    player["started"] = True
    player["coins"] += 999999
    player["museum_lv"] = max(player["museum_lv"], 20)
    player["dig_lv"] = max(player["dig_lv"], 20)
    player["fragments"] = {}
    player["completed"] = list(self.artifact_pool.keys())
    player["achievements"] = [a["id"] for a in ACHIEVEMENTS]
    player["equipped_title"] = "Mythic Chosen"
    player["stones"] = {"rough": 50, "astral": 50, "primordial": 50}

    max_slots = player["museum_lv"] + 2
    sorted_best = sorted(
        player["completed"],
        key=lambda n: TIER_ORDER.index(
            self.artifact_pool.get(n, {}).get("rarity", "Common")
        ),
        reverse=True,
    )
    player["displayed"] = sorted_best[:max_slots]

    await self._save_data(data)
    return (
        "👑 **Owner Full-Unlock Complete!**\n"
        f"• **Unlocked Items:** {len(player['completed'])} /"
        f" {len(self.artifact_pool)} (100%)\n"
        f"• **Achievements:** {len(player['achievements'])} /"
        f" {len(ACHIEVEMENTS)} (100%)\n"
        f"• **Museum & Excavation:** Lv.{player['museum_lv']} /"
        f" Lv.{player['dig_lv']}\n"
        f"• **Balance:** {player['coins']:,} Coins"
    )

  @commands.command(name="admin_unlock_all", hidden=True)
  @commands.is_owner()
  async def admin_unlock_all_cmd(
      self, ctx: commands.Context, user: discord.Member = None
  ):
    target = user or ctx.author
    summary = await self.grant_full_unlock(str(target.id))
    await ctx.send(f"Target: {target.mention}\n{summary}", delete_after=15)

  @commands.command(name="admin_event", hidden=True)
  @commands.is_owner()
  async def admin_event_cmd(
      self,
      ctx: commands.Context,
      multiplier: float = 2.0,
      hours: float = 24.0,
      *,
      name: str = "Multiverse Fever",
  ):
    msg = await self.set_global_event(multiplier, hours, name)
    await ctx.send(msg)

  @commands.command(name="admin_give", hidden=True)
  @commands.is_owner()
  async def admin_give_cmd(
      self,
      ctx: commands.Context,
      user: discord.Member,
      coins: int = 0,
      *,
      item: str = "",
  ):
    self._sync_character_registry()
    data = self._load_saves()
    player = self._get_player(str(user.id), data)
    player["started"] = True
    player["coins"] += coins
    extra = ""
    key = item.strip().lower()
    if key in GEODE_STONES:
      player["stones"][key] = player["stones"].get(key, 0) + 5
      extra = f" + **5x {GEODE_STONES[key]['name']}**"
    elif item:
      match = next(
          (k for k in self.artifact_pool if item.lower() in k.lower()), None
      )
      if match and match not in player["completed"]:
        player["completed"].append(match)
        extra = f" + **{match}**"
    self._evaluate_achievements(player)
    await self._save_data(data)
    await ctx.send(
        f"✅ Granted **+{coins:,} Coins**{extra} to {user.mention}.",
        delete_after=15,
    )

  @commands.command(name="admin_skip", hidden=True)
  @commands.is_owner()
  async def admin_skip_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    player["expedition_end"] = (datetime.now() - timedelta(hours=24)).isoformat()
    await self._save_data(data)
    await ctx.send(
        "⏩ Fast-forwarded your expedition to 24.0h! Run `a claim`.",
        delete_after=10,
    )

  @commands.command(name="admin_reset", hidden=True)
  @commands.is_owner()
  async def admin_reset_cmd(self, ctx: commands.Context, user: discord.Member):
    data = self._load_saves()
    if str(user.id) in data:
      del data[str(user.id)]
      await self._save_data(data)
    await ctx.send(
        f"🗑️ Reset Museum data for {user.mention}.", delete_after=10
    )

  # -------------------- PLAYER COMMANDS --------------------
  @commands.hybrid_command(
      name="start",
      description="Create your Museum profile & claim Starter Gift",
  )
  async def start_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    if player["started"]:
      return await ctx.send(
          "🏛️ Your Museum is already active! Try `a dig`, `a museum`, or `a"
          " index`."
      )
    player["started"] = True
    notes = self._evaluate_achievements(player)
    await self._save_data(data)
    await ctx.send(
        "🏛️ **Welcome to the Multiverse Museum!** Claimed **500 Coins** &"
        " **1x 🪨 Rough Geode Stone**.\n"
        + ("\n".join(notes) if notes else "")
    )

  @commands.hybrid_command(
      name="dig", description="Start an AFK excavation expedition (up to 24h)"
  )
  async def dig_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    player["started"] = True
    if player.get("expedition_end"):
      return await ctx.send(
          "⛏️ Your expedition team is already digging! Use `a claim` to collect"
          " rewards."
      )
    player["expedition_end"] = datetime.now().isoformat()
    await self._save_data(data)
    await ctx.send(
        "⛏️ **Expedition Dispatched!** Your crew is excavating the Multiverse."
        " Run `a claim` anytime to collect!"
    )

  @commands.hybrid_command(
      name="claim",
      description="Collect Coins, fragments & Geode stones from your expedition",
  )
  async def claim_cmd(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    start_str = player.get("expedition_end")
    if not start_str:
      return await ctx.send("❌ No active expedition! Run `a dig` first.")

    elapsed_hrs = min(
        24.0,
        max(
            0.05,
            (datetime.now() - datetime.fromisoformat(start_str)).total_seconds()
            / 3600,
        ),
    )
    player["expedition_end"] = None
    player["expeditions_claimed"] = player.get("expeditions_claimed", 0) + 1

    ev = self._get_active_event(data)
    b_type, b_val = self._get_title_buff(player)
    luck_mult = (1.0 + (b_val if b_type == "luck" else 0.0)) * (
        ev["multiplier"] if ev else 1.0
    )
    income_mult = (1.0 + (b_val if b_type == "income" else 0.0)) * (
        ev["multiplier"] if ev else 1.0
    )
    extra_frags = int(b_val) if b_type == "extra_drop" else 0

    coins_earned = int((120 + elapsed_hrs * 80 * player["dig_lv"]) * income_mult)
    player["coins"] += coins_earned

    drops = max(1, min(6, int(elapsed_hrs // 2) + 1)) + extra_frags
    found_lines = []
    for _ in range(drops):
      item_name = self._roll_item(luck_mult)
      if item_name in player["completed"]:
        player["coins"] += 75
        found_lines.append(f"• Duplicate **{item_name}** (+75 Coins)")
      else:
        cur = player["fragments"].get(item_name, 0) + 1
        if cur >= 3:
          player["fragments"].pop(item_name, None)
          player["completed"].append(item_name)
          found_lines.append(f"• ✨ **RESTORED:** **{item_name}** (3/3)!")
        else:
          player["fragments"][item_name] = cur
          found_lines.append(f"• 🧩 **{item_name}** Fragment (`{cur}/3`)")

    stone_msg = ""
    if ev or random.random() < 0.40:
      s_key = random.choices(
          ["rough", "astral", "primordial"],
          weights=[60, 30, 10] if ev else [75, 22, 3],
          k=1,
      )[0]
      player["stones"][s_key] = player["stones"].get(s_key, 0) + 1
      stone_msg = (
          f"\n🎁 **Geode Drop:** +1x {GEODE_STONES[s_key]['emoji']}"
          f" **{GEODE_STONES[s_key]['name']}**"
      )

    notes = self._evaluate_achievements(player)
    await self._save_data(data)

    embed = discord.Embed(
        title="⛏️ Expedition Rewards Claimed",
        description=(
            f"Duration: **{elapsed_hrs:.1f}h** • Earned: **+{coins_earned:,}"
            f" Coins**{stone_msg}"
        ),
        color=discord.Color.green(),
    )
    _safe_add_fields(embed, "📦 Excavated Relics", found_lines)
    if notes:
      _safe_add_fields(embed, "🏆 Unlocked", notes)
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="museum",
      description="View your Museum displays, level & passive income",
  )
  async def museum_cmd(self, ctx: commands.Context, action: str = ""):
    self._sync_character_registry()
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    act = action.strip().lower()

    if act == "upgrade":
      cost = player["museum_lv"] * 1000
      if player["coins"] < cost:
        return await ctx.send(
            f"❌ Upgrade requires **{cost:,} Coins** (Balance:"
            f" **{player['coins']:,}**)."
        )
      player["coins"] -= cost
      player["museum_lv"] += 1
      await self._save_data(data)
      return await ctx.send(
          f"🏛️ Upgraded Museum to **Lv.{player['museum_lv']}**! Max display"
          f" slots: **{player['museum_lv'] + 2}**."
      )

    if act in ("auto", "optimize"):
      max_slots = player["museum_lv"] + 2
      best = sorted(
          player["completed"],
          key=lambda n: TIER_ORDER.index(
              self.artifact_pool.get(n, {}).get("rarity", "Common")
          ),
          reverse=True,
      )
      player["displayed"] = best[:max_slots]
      await self._save_data(data)
      return await ctx.send(
          f"✨ Auto-equipped your top **{len(player['displayed'])}** relics"
          " onto Museum pedestals!"
      )

    max_slots = player["museum_lv"] + 2
    if not player["displayed"] and player["completed"]:
      player["displayed"] = player["completed"][:max_slots]

    hourly_income = 0
    disp_lines = []
    for name in player["displayed"]:
      info = self.artifact_pool.get(name, {})
      r = info.get("rarity", "Common")
      cfg = TIER_CONFIG[r]
      hourly_income += int(50 * cfg["value_bonus"])
      disp_lines.append(f"{cfg['emoji']} **{name}** `[{info.get('game', 'HSR')}]`")

    embed = discord.Embed(
        title=(
            f"🏛️ {ctx.author.display_name}'s Multiverse Museum"
            f" (Lv.{player['museum_lv']})"
        ),
        description=(
            f"💰 Coins: **{player['coins']:,}** | 📈 Base Rate:"
            f" **{hourly_income:,}/hr**\n🎖️ Title:"
            f" `{player.get('equipped_title') or 'None'}` • Collection:"
            f" **{len(player['completed'])}/{len(self.artifact_pool)}**\nCommands:"
            " `a museum upgrade` • `a museum auto`"
        ),
        color=discord.Color.teal(),
    )
    _safe_add_fields(
        embed,
        f"🖼️ Displayed Relics ({len(player['displayed'])}/{max_slots})",
        disp_lines,
    )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="index",
      description=(
          "Browse or search Weapons, Light Cones, Artifacts & Characters"
      ),
  )
  async def index_cmd(self, ctx: commands.Context, *, query: str = ""):
    self._sync_character_registry()
    view = MuseumIndexView(self, ctx.author.id)
    if query:
      q = query.strip().lower()
      for s_idx, (sec_name, _) in enumerate(view.SECTIONS):
        items = [v for v in self.index_entries if v["section"] == sec_name]
        items.sort(key=lambda x: x["name"], reverse=True)
        found = next(
            (i for i, e in enumerate(items) if q in e["name"].lower()), None
        )
        if found is not None:
          view.sec_idx = s_idx
          view.page = found // view.per_page
          view.cursor = found % view.per_page
          view.show_detail = True
          view._rebuild_controls()
          break
    embed, files = view.build_payload()
    await ctx.send(embed=embed, files=files, view=view)

  @commands.hybrid_command(
      name="progress", description="Track your artifact restoration progress"
  )
  async def progress_cmd(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    total = max(1, len(self.artifact_pool))
    done = len(player["completed"])
    pct = done / total * 100
    frag_lines = [
        f"🧩 **{k}** — `{v}/3` fragments"
        for k, v in sorted(
            player["fragments"].items(), key=lambda x: x[1], reverse=True
        )[:15]
    ]
    embed = discord.Embed(
        title="📊 Multiverse Restoration Progress",
        description=(
            f"Restored: **{done}/{total}** (**{pct:.1f}%**) • In-Progress"
            f" Fragments: **{len(player['fragments'])}**"
        ),
        color=discord.Color.blue(),
    )
    _safe_add_fields(embed, "🔨 Partial Fragments", frag_lines)
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="inv",
      aliases=["inventory"],
      description="View your fragments, Geode stones & unlocked items",
  )
  async def inv_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    st = player["stones"]
    embed = discord.Embed(
        title=f"🎒 {ctx.author.display_name}'s Inventory",
        description=(
            f"💰 Coins: **{player['coins']:,}**\n🪨 Rough Geode:"
            f" **{st.get('rough', 0)}** | 💎 Astral Geode:"
            f" **{st.get('astral', 0)}** | 🌟 Primordial Core:"
            f" **{st.get('primordial', 0)}**"
        ),
        color=discord.Color.gold(),
    )
    comp_lines = [f"✅ **{name}**" for name in player["completed"][:20]]
    _safe_add_fields(
        embed, f"🏺 Unlocked Relics ({len(player['completed'])})", comp_lines
    )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="pull",
      description="Open standard Supply Crates (250 Coins/pull, Epic+ pity at 15)",
  )
  async def pull_cmd(self, ctx: commands.Context, count: int = 1):
    self._sync_character_registry()
    count = 5 if count >= 5 else 1
    cost = count * 250
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    if player["coins"] < cost:
      return await ctx.send(
          f"❌ Need **{cost:,} Coins** for {count}x pull (Balance:"
          f" **{player['coins']:,}**)."
      )

    player["coins"] -= cost
    ev = self._get_active_event(data)
    b_type, b_val = self._get_title_buff(player)
    luck_mult = (1.0 + (b_val if b_type == "luck" else 0.0)) * (
        ev["multiplier"] if ev else 1.0
    )

    results = []
    for _ in range(count):
      player["pity"] = player.get("pity", 0) + 1
      min_t = "Epic" if player["pity"] >= 15 else "Common"
      if min_t == "Epic":
        player["pity"] = 0
      item = self._roll_item(luck_mult, min_tier=min_t)
      r = self.artifact_pool[item]["rarity"]
      if r in ("Epic", "Legendary", "Mythic"):
        player["pity"] = 0
      emoji = TIER_CONFIG[r]["emoji"]
      if item in player["completed"]:
        player["coins"] += 100
        results.append(f"{emoji} **{item}** (Duplicate -> +100 Coins)")
      else:
        cur = player["fragments"].get(item, 0) + 1
        if cur >= 3:
          player["fragments"].pop(item, None)
          player["completed"].append(item)
          results.append(f"{emoji} ✨ **UNLOCKED: {item}** (3/3)!")
        else:
          player["fragments"][item] = cur
          results.append(f"{emoji} **{item}** (`{cur}/3`)")

    notes = self._evaluate_achievements(player)
    await self._save_data(data)
    embed = discord.Embed(
        title=f"📦 Astral Supply Crate x{count}",
        description=f"Pity Counter: **{player['pity']}/15**",
        color=discord.Color.purple(),
    )
    _safe_add_fields(embed, "🎲 Pull Results", results)
    if notes:
      _safe_add_fields(embed, "🏆 Unlocked", notes)
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="geode",
      aliases=["stones"],
      description="View & buy Geode Stones for gacha pulls",
  )
  async def geode_cmd(self, ctx: commands.Context, buy_tier: str = ""):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    ev = self._get_active_event(data)

    if buy_tier:
      key = buy_tier.strip().lower()
      if key not in GEODE_STONES:
        return await ctx.send("❌ Valid stones: `rough`, `astral`, `primordial`.")
      st = GEODE_STONES[key]
      if st["event_only"] and not ev:
        return await ctx.send(
            "🔒 **Primordial Relic Core** is only available during an active"
            " Geode Event!"
        )
      if player["coins"] < st["cost"]:
        return await ctx.send(
            f"❌ Need **{st['cost']:,} Coins** (Balance: **{player['coins']:,}**)."
        )
      player["coins"] -= st["cost"]
      player["stones"][key] = player["stones"].get(key, 0) + 1
      await self._save_data(data)
      return await ctx.send(
          f"🛍️ Purchased **1x {st['emoji']} {st['name']}**! Crack it with `a"
          f" crack {key}`."
      )

    embed = discord.Embed(
        title="💎 Archaeological Geode Gacha & Inventory",
        description=(
            "Inventory: 🪨 Rough:"
            f" **{player['stones'].get('rough', 0)}** | 💎 Astral:"
            f" **{player['stones'].get('astral', 0)}** | 🌟 Primordial:"
            f" **{player['stones'].get('primordial', 0)}**\nBuy: `a geode"
            " <rough|astral|primordial>` • Open: `a crack <type> [1|5]`"
        ),
        color=discord.Color.purple(),
    )
    for st in GEODE_STONES.values():
      lock_tag = " **[EVENT ONLY]**" if st["event_only"] and not ev else ""
      embed.add_field(
          name=f"{st['emoji']} {st['name']} — {st['cost']:,} Coins{lock_tag}",
          value=st["desc"],
          inline=False,
      )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="crack",
      description="Crack open Ancient Geode Stones for Rare+ relics",
  )
  async def crack_cmd(
      self, ctx: commands.Context, stone_type: str = "", count: int = 1
  ):
    self._sync_character_registry()
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    ev = self._get_active_event(data)

    key = stone_type.strip().lower()
    if not key:
      for cand in ("primordial", "astral", "rough"):
        if player["stones"].get(cand, 0) > 0:
          key = cand
          break

    if key not in GEODE_STONES or player["stones"].get(key, 0) <= 0:
      return await ctx.send(
          "❌ You don't have that Geode Stone! Use `a geode` to buy or `a dig`"
          " to find them."
      )

    count = min(5 if count >= 5 else 1, player["stones"][key])
    st = GEODE_STONES[key]
    player["stones"][key] -= count
    player["stones_cracked"] = player.get("stones_cracked", 0) + count

    b_type, b_val = self._get_title_buff(player)
    luck_mult = (1.0 + (b_val if b_type == "luck" else 0.0)) * (
        ev["multiplier"] if ev else 1.0
    )

    lines = []
    last_local_img = None
    for _ in range(count):
      item_name = self._roll_item(luck_mult, min_tier=st["min_tier"])
      info = self.artifact_pool[item_name]
      last_local_img = info.get("local_image") or last_local_img
      emoji = TIER_CONFIG[info["rarity"]]["emoji"]

      if random.random() < st["full_item_chance"]:
        if item_name not in player["completed"]:
          player["completed"].append(item_name)
          lines.append(
              f"{emoji} ✨ **JACKPOT FULL 3/3:** **{item_name}**"
              f" `[{info['game']}]`!"
          )
        else:
          ref = int(st["cost"] * 0.8)
          player["coins"] += ref
          lines.append(
              f"{emoji} Duplicate **{item_name}** -> Refunded **+{ref:,}"
              " Coins**!"
          )
      else:
        frags = st["bonus_fragments"]
        cur = player["fragments"].get(item_name, 0) + frags
        if cur >= 3:
          player["fragments"].pop(item_name, None)
          player["completed"].append(item_name)
          lines.append(f"{emoji} ✨ **COMPLETED (3/3):** **{item_name}**!")
        else:
          player["fragments"][item_name] = cur
          lines.append(f"{emoji} **+{frags}x [{item_name}]** (`{cur}/3`)")

    notes = self._evaluate_achievements(player)
    await self._save_data(data)

    embed = discord.Embed(
        title=f"{st['emoji']} Cracked {count}x {st['name']}",
        color=discord.Color.gold(),
    )
    _safe_add_fields(embed, "🎲 Appraisal Results", lines)
    if notes:
      _safe_add_fields(embed, "🏆 Unlocked", notes)

    files = []
    if last_local_img and os.path.exists(last_local_img):
      safe_f = re.sub(
          r"[^a-zA-Z0-9._-]", "_", os.path.basename(last_local_img)
      )
      files.append(discord.File(last_local_img, filename=safe_f))
      embed.set_thumbnail(url=f"attachment://{safe_f}")
    await ctx.send(embed=embed, files=files)

  @commands.hybrid_command(
      name="event", description="Check active Server Geode Event & rates"
  )
  async def event_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    ev = self._get_active_event(data)
    if not ev:
      return await ctx.send(
          "💤 No active Global Event right now. Events trigger automatically or"
          " via Admin!"
      )
    await ctx.send(
        f"🌋 **ACTIVE EVENT: `{ev['name']}`** (`x{ev['multiplier']:.2f}`"
        f" multiplier)\n⏳ Time Remaining: **{ev['time_left']}**\n"
        "• **Primordial Relic Core (`🌟`)** unlocked in `a geode`!"
    )

  @commands.hybrid_command(
      name="ach",
      aliases=["achievements", "titles"],
      description="View Achievements & equip Titles",
  )
  async def ach_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    self._evaluate_achievements(player)
    await self._save_data(data)
    view = AchievementsView(
        ctx.author.id, player["achievements"], player.get("equipped_title")
    )
    await ctx.send(embed=view.build_embed(), view=view)

  @commands.hybrid_command(
      name="title",
      description="Equip an unlocked Achievement Title for stat buffs",
  )
  async def title_cmd(self, ctx: commands.Context, *, title_name: str = ""):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    unlocked = [
        ACHIEVEMENT_MAP[a]["title"]
        for a in player.get("achievements", [])
        if a in ACHIEVEMENT_MAP
    ]
    if not unlocked:
      return await ctx.send("🔒 No Titles unlocked yet! Check `a ach`.")
    if not title_name:
      idx = (
          (unlocked.index(player["equipped_title"]) + 1) % len(unlocked)
          if player["equipped_title"] in unlocked
          else 0
      )
      chosen = unlocked[idx]
    else:
      chosen = next(
          (t for t in unlocked if title_name.lower() in t.lower()), None
      )
      if not chosen:
        return await ctx.send(f"❌ Title `{title_name}` not unlocked.")
    player["equipped_title"] = chosen
    await self._save_data(data)
    await ctx.send(
        f"🎖️ Equipped Title **`{chosen}`** — Buff:"
        f" **{TITLE_TO_ACH[chosen]['buff_text']}**"
    )

  @commands.hybrid_command(
      name="top",
      aliases=["lb", "leaderboard"],
      description="View server Museum rankings",
  )
  async def top_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    rows = []
    for uid, p in data.items():
      if uid.startswith("_") or not isinstance(p, dict):
        continue
      rows.append((uid, p.get("coins", 0), len(p.get("completed", []))))
    rows.sort(key=lambda x: (x[2], x[1]), reverse=True)
    lines = [
        (
            f"{'🥇' if i == 1 else '🥈' if i == 2 else '🥉' if i == 3 else f'**#{i}**'}"
            f" <@{uid}> — **{rels}** relics • **{coins:,}** Coins"
        )
        for i, (uid, coins, rels) in enumerate(rows[:10], start=1)
    ]
    embed = discord.Embed(
        title="🏆 Multiverse Museum Leaderboard", color=discord.Color.gold()
    )
    _safe_add_fields(embed, "Top 10 Curators", lines)
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="bal",
      aliases=["balance"],
      description="Check Coins, active Title, Geodes & cooldowns",
  )
  async def bal_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    st = player["stones"]
    await ctx.send(
        f"💰 **{ctx.author.display_name}'s Balance:** **{player['coins']:,}"
        f" Coins** | Streak: **{player.get('streak', 0)}d**\n🎖️ Active Title:"
        f" `{player.get('equipped_title') or 'None'}`\n🪨 Stones: Rough"
        f" **{st.get('rough', 0)}** • Astral **{st.get('astral', 0)}** •"
        f" Primordial **{st.get('primordial', 0)}**"
    )

  @commands.hybrid_command(
      name="daily", description="Claim daily Coins & streak bonus"
  )
  async def daily_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    today = datetime.now().date().isoformat()
    if player.get("last_daily") == today:
      return await ctx.send(
          "⏳ You already claimed today's Daily reward! Come back tomorrow."
      )
    player["last_daily"] = today
    player["streak"] = player.get("streak", 0) + 1
    reward = 300 + player["streak"] * 50
    player["coins"] += reward
    notes = self._evaluate_achievements(player)
    await self._save_data(data)
    await ctx.send(
        f"📅 **Daily Check-In (Streak: {player['streak']} days)!** Claimed"
        f" **+{reward:,} Coins**.\n"
        + ("\n".join(notes) if notes else "")
    )

  @commands.hybrid_command(
      name="vote", description="Vote for ASTRIX & claim a free Supply Crate"
  )
  async def vote_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    now = datetime.now()
    last_v = player.get("last_vote")
    if last_v and (now - datetime.fromisoformat(last_v)).total_seconds() < 43200:
      rem_h = (
          int(
              (43200 - (now - datetime.fromisoformat(last_v)).total_seconds())
              // 3600
          )
          + 1
      )
      return await ctx.send(
          f"🗳️ Vote link: {VOTE_URL}\n⏳ You can claim your next Vote reward in"
          f" **~{rem_h}h**."
      )
    player["last_vote"] = now.isoformat()
    player["coins"] += 400
    player["stones"]["rough"] = player["stones"].get("rough", 0) + 1
    await self._save_data(data)
    await ctx.send(
        f"🗳️ Thank you for voting at {VOTE_URL}! Claimed **+400 Coins** &"
        " **1x 🪨 Rough Geode Stone**."
    )


async def setup(bot: commands.Bot):
  await bot.add_cog(MuseumGame(bot))
