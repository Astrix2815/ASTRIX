import base64
from datetime import datetime, timedelta
import glob
import json
import os
import random
import re
import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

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
    "Uncommon": {
        "antal",
        "catcher",
        "dapan",
    },
    "Common": {
        "yanqing",
    },
}

KNOWN_CHAR_DATA = {
    "acheron": (
        "Acheron",
        ["Along the Passing Shore", "Good Night and Sleep Well"],
        ["Pioneer Diver of Dead Waters", "Izumo Gensei and Takama Divine Realm"],
        "Self-Proclaimed Galaxy Ranger carrying a long odachi; slashes through Slashed Dream stacks to unleash overwhelming Nihility burst.",
    ),
    "aglaea": (
        "Aglaea",
        ["Time Woven Into Gold", "Sweat Now, Cry Less"],
        ["Hero of Triumphant Song", "The Wondrous BananAmusement Park"],
        "Chrysos Heir of Romance in Amphoreus who commands Garmentmaker in high-speed synchronized Remembrance assaults.",
    ),
    "aha": (
        "Aeon ★ Aha",
        ['Upon the First Echo of "Aha"', "Mushy Shroomy's Adventures"],
        ["Dreamlit Actor", "God's Moment of Joy"],
        "The Aeon of Elation incarnate, turning every battle into an unpredictable stage of Punchlines and Instant turns.",
    ),
    "anaxa": (
        "Anaxa",
        ["Life Should Be Cast to Flames", "Eternal Calculus"],
        ["Scholar Lost in Erudition", "Rutilant Arena"],
        "Grove of Epiphany scholar who implants every Weakness type onto foes and chains multi-target Erudition skills.",
    ),
    "archer": (
        "Archer",
        ["The Hell Where Ideals Burn", "The Finale of a Lie"],
        ["Genius of Brilliant Stars", "Rutilant Arena"],
        "Counter Guardian summoned from Unlimited Blade Works, converting surplus Skill Points into relentless single-target barrages.",
    ),
    "argenti": (
        "Argenti",
        ["An Instant Before A Gaze", "Today Is Another Peaceful Day"],
        ["Scholar Lost in Erudition", "Sigonia, the Unclaimed Desolation"],
        "Knight of Beauty who channels dual-stage Ultimate energy to sweep multi-wave Erudition encounters.",
    ),
    "ashveil": (
        "Ashveil",
        ["The Finale of a Lie", "Baptism of Pure Thought"],
        ["The Ashblazing Grand Duke", "Duran, Dynasty of Running Wolves"],
        "Lightning Hunt specialist who weaves rapid follow-up executions and stacks CRIT devastation.",
    ),
    "aventurine": (
        "Aventurine",
        ["Inherently Unjust Destiny", "Moment of Victory"],
        ["Self-Enshrouded Recluse", "Broken Keel"],
        "Senior Manager of the IPC Strategic Investment Department who blankets allies in stackable Fortified Wager shields.",
    ),
    "blackswan": (
        "Black Swan",
        ["Reforged Remembrance", "Eyes of the Prey"],
        ["Prisoner in Deep Confinement", "Revelry by the Sea"],
        "Memokeeper of the Garden of Recollection who weaves Arcana cards to erode enemies with stacking DoTs.",
    ),
    "blade": (
        "Blade",
        ["Flame of Blood, Blaze My Path", "The Unreachable Side"],
        ["Longevous Disciple", "Bone Collection's Serene Demesne"],
        "Immortal Stellaron Hunter who sacrifices his own HP to unleash sweeping Hellscape slashes and Shuhu's Gift counters.",
    ),
    "boothill": (
        "Boothill",
        ["Sailing Towards A Second Life", "Shadowed by Night"],
        ["Iron Cavalry Against the Scourge", "Talia: Kingdom of Banditry"],
        "Cyborg Galaxy Ranger who locks bosses into Standoff duels and detonates massive Physical Break damage.",
    ),
    "bronya": (
        "Bronya",
        ["A Grounded Ascent", "But the Battle Isn't Over"],
        ["Sacerdos' Relived Ordeal", "Broken Keel"],
        "Supreme Guardian of Belobog who grants immediate turn advancement, DMG boosts, and CRIT DMG buffs.",
    ),
    "castorice": (
        "Castorice",
        ["Make Farewells More Beautiful", "Sweat Now, Cry Less"],
        ["Poet of Mourning Collapse", "Bone Collection's Serene Demesne"],
        "Daughter of River Styx in Amphoreus who summons Netherwing Pollux to unleash HP-scaling Quantum breath.",
    ),
    "cerydra": (
        "Cerydra",
        ["Epoch Etched in Golden Blood", "Dance! Dance! Dance!"],
        ["Sacerdos' Relived Ordeal", "Lushaka, the Sunken Seas"],
        "Imperial strategist of Amphoreus whose Merit crown duplicates allied Skills and amplifies hypercarry bursts.",
    ),
    "cipher": (
        "Cipher",
        ["Lies Dance on the Breeze", "Resolution Shines As Pearls of Sweat"],
        ["Pioneer Diver of Dead Waters", "Lushaka, the Sunken Seas"],
        "Elusive Trickery Chrysos Heir who records team damage and unleashes stored True Damage in a flash.",
    ),
    "cyrene": (
        "Cyrene",
        ["This Love, Forever", "Victory In a Blink"],
        ["World-Remaking Deliverer", "Amphoreus, The Eternal Land"],
        "Embodiment of Amphoreus's memories who supercharges Chrysos Heirs and Remembrance teams with boundless support.",
    ),
    "danhengil": (
        "Dan Heng • Imbibitor Lunae",
        ["Brighter Than the Sun", "On the Fall of an Aeon"],
        ["Scholar Lost in Erudition", "Rutilant Arena"],
        "Vidyadhara High Elder of the Luofu who consumes up to 3 Skill Points per turn for Fulgurant Leap.",
    ),
    "danhengpt": (
        "Dan Heng • Permansor Terrae",
        ["Though Worlds Apart", "Texture of Memories"],
        ["Self-Enshrouded Recluse", "Lushaka, the Sunken Seas"],
        "Heir of Earth's Coreflame who fortifies allies with unyielding Preservation barriers and team-wide utility.",
    ),
    "elation": (
        "Trailblazer (Elation)",
        ["When She Decided to See", "Tomorrow, Together"],
        ["Dreamlit Actor", "Punklorde Stage Zero"],
        "The Trailblazer stepping onto the Path of Elation, fueling Punchlines and triggering ally Elation Skills.",
    ),
    "evan": (
        "Evanescia",
        ["Until the Flowers Bloom Again", "Elation Brimming With Blessings"],
        ["Ever-Glorious Magical Girl", "Punklorde Stage Zero"],
        "Physical Elation virtuoso who converts high Energy cycling into dazzling floral Elation finishers.",
    ),
    "evernight": (
        "Evernight",
        ["To Evernight's Stars", "Memory's Curtain Never Falls"],
        ["World-Remaking Deliverer", "Bone Collection's Serene Demesne"],
        "Enigmatic Ice Remembrance manifestation whose memosprite Evey amplifies HP-scaling Remembrance lineups.",
    ),
    "feixiao": (
        "Feixiao",
        ["I Venture Forth to Hunt", "Cruising in the Stellar Sea"],
        ["The Wind-Soaring Valorous", "Duran, Dynasty of Running Wolves"],
        "Merlin's Claw of the Xianzhou Yaoqing who converts every allied attack into Flying Aureus Ultimate strikes.",
    ),
    "firefly": (
        "Firefly",
        ["Whereabouts Should Dreams Rest", "On the Fall of an Aeon"],
        ["Iron Cavalry Against the Scourge", "Forge of the Kalpagni Lantern"],
        "Stellaron Hunter pilot of SAM who enters Complete Combustion to incinerate broken foes with Super Break.",
    ),
    "fugue": (
        "Fugue",
        ["Long Road Leads Home", "Resolution Shines As Pearls of Sweat"],
        ["Iron Cavalry Against the Scourge", "Forge of the Kalpagni Lantern"],
        "Reborn Foxian tactician who grants Exo-Toughness bars and enables universal Super Break triggers.",
    ),
    "fuxuan": (
        "Fu Xuan",
        ["She Already Shut Her Eyes", "Texture of Memories"],
        ["Longevous Disciple", "Broken Keel"],
        "Master Diviner of the Luofu Divination Commission who redirects team damage and boosts CRIT Rate via Matrix of Prescience.",
    ),
    "gilamesh": (
        "Gilgamesh",
        ["I Am As You Behold", "A Thankless Coronation"],
        ["Scholar Lost in Erudition", "Inert Salsotto"],
        "King of Heroes unleashing Gate of Babylon volleys and royal joint follow-up assaults.",
    ),
    "harmony": (
        "Trailblazer (Harmony)",
        ["Past Self in Mirror", "Memories of the Past"],
        ["Watchmaker, Master of Dream Machinations", "Talia: Kingdom of Banditry"],
        "Clockie-accompanied Trailblazer whose Backup Dancer buff turns Weakness Breaks into explosive Super Break DMG.",
    ),
    "himeko": (
        "Himeko",
        ["Before Dawn", "Night on the Milky Way"],
        ["The Ashblazing Grand Duke", "Sigonia, the Unclaimed Desolation"],
        "Astral Express navigator who calls down orbital laser barrages whenever enemies suffer Weakness Break.",
    ),
    "himekonova": (
        "Himeko • Nova",
        ["A Star That Lights the Night", "Into the Unreachable Veil"],
        ["Scholar Lost in Erudition", "Rutilant Arena"],
        "Awakened Astral Trailblazer form wielding dual Verdict and Decimation modes alongside Express companions.",
    ),
    "huohuo": (
        "Huohuo",
        ["Night of Fright", "Shared Feeling"],
        ["Warrior Goddess of Sun and Thunder", "Lushaka, the Sunken Seas"],
        "Ten-Lords Commission judge-in-training whose Tail-powered Ultimate restores team Energy and boosts ATK.",
    ),
    "hyacine": (
        "Hyacine",
        ["Long May Rainbows Adorn the Sky", "Memory's Curtain Never Falls"],
        ["Warrior Goddess of Sun and Thunder", "Giant Tree of Rapt Brooding"],
        "Sky Priestess of Amphoreus whose memosprite Little Ica provides rapid team healing and Max HP buffs.",
    ),
    "hysilens": (
        "Hysilens",
        ["Why Does the Ocean Sing", "Reforged Remembrance"],
        ["Prisoner in Deep Confinement", "Revelry by the Sea"],
        "Siren Knight of the Ocean's Coreflame who floods enemies with multi-element DoTs and Physical DoT detonations.",
    ),
    "jade": (
        "Jade",
        ["Yet Hope Is Priceless", "Eternal Calculus"],
        ["The Ashblazing Grand Duke", "Sigonia, the Unclaimed Desolation"],
        "IPC Bonajade Exchange executive who turns a designated Debt Collector into a rapid AoE follow-up engine.",
    ),
    "jiaoqiu-hsr": (
        "Jiaoqiu",
        ["Those Many Springs", "Eyes of the Prey"],
        ["Prisoner in Deep Confinement", "Lushaka, the Sunken Seas"],
        "Xianzhou Yaoqing counselor who blankets the field in Ashen Roast stacks to supercharge Ultimate vulnerability.",
    ),
    "jingliu": (
        "Jingliu",
        ["I Shall Be My Own Sword", "Flame of Blood, Blaze My Path"],
        ["Scholar Lost in Erudition", "Bone Collection's Serene Demesne"],
        "Former Sword Champion of the Luofu who enters Spectral Transmigration to cleave foes with HP-scaling moonlight.",
    ),
    "jingyuan": (
        "Jing Yuan",
        ["Before Dawn", "Today Is Another Peaceful Day"],
        ["The Ashblazing Grand Duke", "The Wondrous BananAmusement Park"],
        "Divine Foresight General of the Xianzhou Luofu commanding the mighty Lightning-Lord in 10-hit follow-up strikes.",
    ),
    "kafka": (
        "Kafka",
        ["Why Does the Ocean Sing", "Patience Is All You Need"],
        ["Prisoner in Deep Confinement", "Revelry by the Sea"],
        "Stellaron Hunter master manipulator who immediately detonates all active DoTs on enemies with every Skill and Ultimate.",
    ),
    "lingsha": (
        "Lingsha",
        ["Scent Alone Stays True", "What Is Real?"],
        ["Iron Cavalry Against the Scourge", "Forge of the Kalpagni Lantern"],
        "Cauldron Master of the Luofu Alchemy Commission whose incense spirit Fuyuan heals, cleanses, and shreds Break bars.",
    ),
    "luocha": (
        "Luocha",
        ["Echoes of the Coffin", "Shared Feeling"],
        ["Warrior Goddess of Sun and Thunder", "Giant Tree of Rapt Brooding"],
        "Traveling merchant carrying a mysterious coffin who sustains teams SP-positively through Abyss Flower fields.",
    ),
    "mblade": (
        "Mortenax Blade",
        ["Reforged in Hellfire", "Lies Dance on the Breeze"],
        ["Pioneer Diver of Dead Waters", "Duran, Dynasty of Running Wolves"],
        "Scorched Nihility incarnation wielding hellfire debuffs and relentless follow-up pressure.",
    ),
    "mydei": (
        "Mydei",
        ["Flame of Blood, Blaze My Path", "Ninja Record: Sound Hunt"],
        ["Scholar Lost in Erudition", "Bone Collection's Serene Demesne"],
        "Undying Kremnoan prince who enters Vendetta state, trading HP losses for Godslayer Be God strikes.",
    ),
    "pearl": (
        "Pearl",
        ["Colors for Tomorrow", "When She Decided to See"],
        ["Dreamlit Actor", "Broken Keel"],
        "IPC Ten Stonehearts curator who anchors full 4-Elation teams with DEF-scaling protection and bonus turns.",
    ),
    "phainon": (
        "Phainon",
        ["Thus Burns the Dawn", "On the Fall of an Aeon"],
        ["Wavestrider Captain", "Arcadia of Woven Dreams"],
        "Deliverer of Amphoreus who transforms into Khaslana to unleash world-cleaving solo Destruction combos.",
    ),
    "rappa": (
        "Rappa",
        ["Ninjutsu Inscription: Dazzling Evilbreaker", "After the Charmony Fall"],
        ["Iron Cavalry Against the Scourge", "Talia: Kingdom of Banditry"],
        "Dazzling Ninja Galaxy Ranger who sweeps Imaginary-weak waves with Sealform Super Break slashes.",
    ),
    "remembrance": (
        "Trailblazer (Remembrance)",
        ["This Love, Forever", "Victory In a Blink"],
        ["Sacerdos' Relived Ordeal", "Amphoreus, The Eternal Land"],
        "Trailblazer accompanied by Mem, granting allies immediate action advance and True Damage amplification.",
    ),
    "rin": (
        "Rin Tohsaka",
        ["Flickering Stars", "Into the Unreachable Veil"],
        ["Genius of Brilliant Stars", "Rutilant Arena"],
        "Tohsaka magus prodigy channeling jewel sorcery for high-burst Quantum Erudition barrages.",
    ),
    "robin": (
        "Robin",
        ["Flowing Nightglow", "For Tomorrow's Journey"],
        ["Musketeer of Wild Wheat", "Lushaka, the Sunken Seas"],
        "Halovian superstar whose Concerto song advances the entire team simultaneously and adds coordinated Physical hits.",
    ),
    "robinsummer": (
        "Robin • Summeretto",
        ["Rise and Sing", "Long May Rainbows Adorn the Sky"],
        ["Sacerdos' Relived Ordeal", "Amphoreus, The Eternal Land"],
        "Summer Remembrance variant accompanied by Summer Songbirds to restore Energy and advance allies.",
    ),
    "ruanmei": (
        "Ruan Mei",
        ["Past Self in Mirror", "Memories of the Past"],
        ["Watchmaker, Master of Dream Machinations", "Subspace ASC Center"],
        "Genius Society Member #81 who boosts team Weakness Break Efficiency, SPD, and All-Type RES PEN.",
    ),
    "saber": (
        "Saber",
        ["A Thankless Coronation", "I Am As You Behold"],
        ["Wavestrider Captain", "Rutilant Arena"],
        "King of Knights wielding Excalibur to unleash massive Wind Destruction waves fueled by Core Resonance.",
    ),
    "seele": (
        "Seele",
        ["In the Night", "Cruising in the Stellar Sea"],
        ["Genius of Brilliant Stars", "Rutilant Arena"],
        "Wildfire vanguard of Belobog who chains Resurgence extra turns after cutting down targets.",
    ),
    "silverwolf": (
        "Silver Wolf",
        ["Lies Dance on the Breeze", "Incessant Rain"],
        ["Eagle of Twilight Line", "Lushaka, the Sunken Seas"],
        "Stellaron Hunter master hacker who implants custom Weaknesses and shreds enemy DEF across the field.",
    ),
    "sparkle": (
        "Sparkle",
        ["Earthly Escapade", "Dance! Dance! Dance!"],
        ["Sacerdos' Relived Ordeal", "Lushaka, the Sunken Seas"],
        "Masked Fool who raises the team's Skill Point cap and funnels huge CRIT DMG and action advance to carries.",
    ),
    "sparxie": (
        "Sparxie",
        ["Dazzled by a Flowery World", "Today's Good Luck"],
        ["Ever-Glorious Magical Girl", "Punklorde Stage Zero"],
        "Flamboyant Fire Elation carry who converts ATK and Punchline stacks into explosive showtime finishers.",
    ),
    "sunday": (
        "Sunday",
        ["A Grounded Ascent", "But the Battle Isn't Over"],
        ["Sacerdos' Relived Ordeal", "Lushaka, the Sunken Seas"],
        "Former Oak Family head who advances both a hypercarry and their summon while refunding Energy and SP.",
    ),
    "sw999": (
        "Silver Wolf Lv.999",
        ["Lies Dance on the Breeze", "Before the Tutorial Mission Starts"],
        ["Genius of Brilliant Stars", "Punklorde Stage Zero"],
        "Overclocked Level 999 anomaly variant of Silver Wolf archived in ASTRIX's special vault.",
    ),
    "theherta": (
        "The Herta",
        ["Into the Unreachable Veil", "Today Is Another Peaceful Day"],
        ["Scholar Lost in Erudition", "Izumo Gensei and Takama Divine Realm"],
        "True form of Genius Society Member #83 who stacks Interpretation layers to detonate screen-wide Enhanced Skills.",
    ),
    "tribbie": (
        "Tribbie",
        ["If Time Were a Flower", "Dance! Dance! Dance!"],
        ["Poet of Mourning Collapse", "Bone Collection's Serene Demesne"],
        "Janusopolis messenger trio providing team-wide All-Type RES PEN, Vulnerability zones, and frequent follow-up volleys.",
    ),
    "waveflair": (
        "Aventurine • Waveflair",
        ["Summer Rides the Surf", "Today's Good Luck"],
        ["Ever-Glorious Magical Girl", "Punklorde Stage Zero"],
        "Quantum Elation coastal variant riding Fervor waves alongside rapid follow-up allies.",
    ),
    "welt": (
        "Welt",
        ["Lies Dance on the Breeze", "In the Name of the World"],
        ["Pioneer Diver of Dead Waters", "Izumo Gensei and Takama Divine Realm"],
        "Astral Express veteran manipulating gravitational black holes to imprison enemies and shred DEF.",
    ),
    "yanqing": (
        "Yanqing",
        ["The Finale of a Lie", "Sleep Like the Dead"],
        ["Scholar Lost in Erudition", "Rutilant Arena"],
        "Cloud Knight Lieutenant of the Luofu channeling Soulsteel Sync for soaring CRIT stats when shielded.",
    ),
    "yaoguang": (
        "Yao Guang",
        ["When She Decided to See", "Elation Brimming With Blessings"],
        ["Diviner of Distant Reach", "Lushaka, the Sunken Seas"],
        "High-speed Physical Elation amplifier who converts excess SPD into team-wide Elation and accelerates Aha.",
    ),
    "yunli": (
        "Yunli",
        ["Dance at Sunset", "On the Fall of an Aeon"],
        ["The Wind-Soaring Valorous", "Duran, Dynasty of Running Wolves"],
        "Zhuming sword prodigy wielding a massive greatsword to parry enemy attacks with Intuit: Cull.",
    ),
}

CONE_WEAPON_ITEMS = [
    {"name": "A Dream Scented in Wheat", "game": "HSR", "description": "Sunlit Light Cone capturing golden fields and steady combat momentum."},
    {"name": "A Little Getaway", "game": "HSR", "description": "A rare peaceful breather away from relentless duty, boosting supportive rhythm."},
    {"name": "Why Does the Ocean Sing", "game": "HSR", "description": "Hysilens's signature Light Cone: boosts Effect Hit Rate and amplifies DoT / debuff pressure."},
    {"name": "Good Night and Sleep Well", "game": "HSR", "description": "4★ Nihility staple: increases DMG dealt based on the number of debuffs on the target."},
    {"name": "Time Woven Into Gold", "game": "HSR", "description": "Aglaea's signature Light Cone: raises base SPD and enhances Basic ATK and memosprite DMG."},
    {"name": "Sweat Now, Cry Less", "game": "HSR", "description": "4★ Battle Pass Light Cone: increases CRIT Rate and DMG while the wearer has a memosprite."},
    {"name": 'Upon the First Echo of "Aha"', "game": "HSR", "description": "Elation signature Light Cone echoing Aha's punchlines and high-tempo follow-up bursts."},
    {"name": "Mushy Shroomy's Adventures", "game": "HSR", "description": "Playful archival Light Cone offering flexible combat stat boosts."},
    {"name": "Life Should Be Cast to Flames", "game": "HSR", "description": "Anaxa's signature Light Cone: enhances offensive scaling and Erudition skill output."},
    {"name": "Eternal Calculus", "game": "HSR", "description": "Herta Shop Erudition Light Cone: stacks ATK and SPD when striking multiple enemies."},
    {"name": "The Hell Where Ideals Burn", "game": "HSR", "description": "Archer's signature Light Cone: boosts CRIT Rate and rewards heavy Skill Point expenditure."},
    {"name": "The Finale of a Lie", "game": "HSR", "description": "Hunt Light Cone: boosts CRIT DMG and amplifies damage after attacking."},
    {"name": "An Instant Before A Gaze", "game": "HSR", "description": "Argenti's signature Light Cone: boosts CRIT DMG and Ultimate DMG based on Max Energy."},
    {"name": "Today Is Another Peaceful Day", "game": "HSR", "description": "4★ Battle Pass Erudition Light Cone: increases DMG dealt based on Max Energy."},
    {"name": "Baptism of Pure Thought", "game": "HSR", "description": "Hunt Light Cone: boosts CRIT DMG and follow-up attack DMG against debuffed foes."},
    {"name": "Inherently Unjust Destiny", "game": "HSR", "description": "Aventurine's signature Light Cone: boosts DEF, follow-up CRIT DMG, and target DMG taken."},
    {"name": "Moment of Victory", "game": "HSR", "description": "Preservation Light Cone: boosts DEF and Effect Hit Rate while drawing enemy aggro."},
    {"name": "Reforged Remembrance", "game": "HSR", "description": "Black Swan's signature Light Cone: boosts Effect Hit Rate and lets DoTs ignore DEF."},
    {"name": "Eyes of the Prey", "game": "HSR", "description": "4★ Nihility Light Cone: increases Effect Hit Rate and DoT damage."},
    {"name": "Flame of Blood, Blaze My Path", "game": "HSR", "description": "Blade's signature Light Cone: increases Max HP and skill DMG when losing or consuming HP."},
    {"name": "The Unreachable Side", "game": "HSR", "description": "Destruction Light Cone: boosts Max HP and CRIT Rate, with bonus DMG after taking hits or losing HP."},
    {"name": "Sailing Towards A Second Life", "game": "HSR", "description": "Boothill's signature Light Cone: boosts Break CRIT DMG and ignores DEF on Break DMG."},
    {"name": "Shadowed by Night", "game": "HSR", "description": "Hunt Light Cone: boosts Break Effect and SPD upon entering battle or dealing Break DMG."},
    {"name": "A Grounded Ascent", "game": "HSR", "description": "Sunday/Bronya's signature Light Cone: regenerates Energy, buffs allied DMG, and refunds SP."},
    {"name": "But the Battle Isn't Over", "game": "HSR", "description": "Harmony Light Cone: boosts Energy Regeneration Rate, refunds 1 SP after Ultimate, and buffs next ally."},
    {"name": "Make Farewells More Beautiful", "game": "HSR", "description": "Castorice's signature Light Cone: boosts Max HP and empowers memosprite / HP-draining teams."},
    {"name": "Epoch Etched in Golden Blood", "game": "HSR", "description": "Cerydra's signature Light Cone: amplifies carry skill bursts and tactical support."},
    {"name": "Dance! Dance! Dance!", "game": "HSR", "description": "4★ Harmony staple: advances all allies' actions forward after using Ultimate."},
    {"name": "Lies Dance on the Breeze", "game": "HSR", "description": "Nihility signature Light Cone: increases SPD and applies debuffs that raise enemy DMG taken."},
    {"name": "Resolution Shines As Pearls of Sweat", "game": "HSR", "description": "4★ Nihility Light Cone: chance to inflict Ensnared and reduce target DEF on hit."},
    {"name": "This Love, Forever", "game": "HSR", "description": "Cyrene's signature Light Cone: elevates team-wide support power and damage amplification."},
    {"name": "Victory In a Blink", "game": "HSR", "description": "Remembrance Light Cone: boosts DMG and supports memosprite-driven attacks."},
    {"name": "Brighter Than the Sun", "game": "HSR", "description": "Dan Heng • Imbibitor Lunae's signature Light Cone: boosts CRIT Rate, ATK, and Energy after Basic ATK."},
    {"name": "On the Fall of an Aeon", "game": "HSR", "description": "Herta Shop Destruction Light Cone: stacks ATK on attacks and boosts DMG on Weakness Break."},
    {"name": "Though Worlds Apart", "game": "HSR", "description": "Dan Heng • Permansor Terrae's signature Light Cone: bolsters shields and defensive/offensive utility."},
    {"name": "Texture of Memories", "game": "HSR", "description": "Herta Shop Preservation Light Cone: grants Effect RES and a DMG-reducing shield."},
    {"name": "When She Decided to See", "game": "HSR", "description": "Elation Light Cone: boosts Elation damage and builds momentum across turns."},
    {"name": "Tomorrow, Together", "game": "HSR", "description": "4★ Light Cone: provides dependable baseline combat stats and damage scaling."},
    {"name": "Until the Flowers Bloom Again", "game": "HSR", "description": "Evanescia's signature Light Cone: boosts burst finishers and Elation damage."},
    {"name": "Elation Brimming With Blessings", "game": "HSR", "description": "Elation Light Cone: enhances Elation triggers and team burst cadence."},
    {"name": "To Evernight's Stars", "game": "HSR", "description": "Evernight's signature Light Cone: boosts memosprite DMG and Remembrance synergy."},
    {"name": "Memory's Curtain Never Falls", "game": "HSR", "description": "Remembrance Light Cone: increases SPD and boosts DMG dealt by allies/memosprites."},
    {"name": "I Venture Forth to Hunt", "game": "HSR", "description": "Feixiao's signature Light Cone: boosts CRIT Rate and ignores DEF on Ultimate / follow-up attacks."},
    {"name": "Cruising in the Stellar Sea", "game": "HSR", "description": "Herta Shop Hunt Light Cone: boosts CRIT Rate and grants ATK upon defeating enemies."},
    {"name": "Whereabouts Should Dreams Rest", "game": "HSR", "description": "Firefly's signature Light Cone: boosts Break Effect and increases target Break DMG taken."},
    {"name": "Long Road Leads Home", "game": "HSR", "description": "Fugue's signature Light Cone: boosts Break Effect and enables Super Break synergy."},
    {"name": "She Already Shut Her Eyes", "game": "HSR", "description": "Fu Xuan's signature Light Cone: boosts Max HP, Energy Regen, and wave-start team healing."},
    {"name": "I Am As You Behold", "game": "HSR", "description": "Gilgamesh's signature Light Cone: boosts CRIT stats and multi-strike attack DMG."},
    {"name": "A Thankless Coronation", "game": "HSR", "description": "Destruction Light Cone: boosts CRIT DMG and main carry skill damage."},
    {"name": "Past Self in Mirror", "game": "HSR", "description": "Ruan Mei's signature Light Cone: boosts Break Effect, restores SP on Ultimate, and buffs team DMG."},
    {"name": "Memories of the Past", "game": "HSR", "description": "4★ Harmony Light Cone: boosts Break Effect and grants extra Energy when attacking."},
    {"name": "Before Dawn", "game": "HSR", "description": "Jing Yuan's signature Light Cone: boosts CRIT DMG and amplifies follow-up attack DMG."},
    {"name": "Night on the Milky Way", "game": "HSR", "description": "Erudition Light Cone: boosts ATK per enemy on field and increases DMG on Weakness Break."},
    {"name": "A Star That Lights the Night", "game": "HSR", "description": "Himeko • Nova's signature Light Cone: boosts skill output and empowers special states."},
    {"name": "Into the Unreachable Veil", "game": "HSR", "description": "The Herta's signature Light Cone: boosts CRIT stats, Skill/Ultimate DMG, and SP recovery."},
    {"name": "Night of Fright", "game": "HSR", "description": "Huohuo's signature Light Cone: boosts Energy Regen and grants team ATK buff on Ultimate."},
    {"name": "Shared Feeling", "game": "HSR", "description": "4★ Abundance Light Cone: increases outgoing healing and restores Energy to all allies on Skill."},
    {"name": "Long May Rainbows Adorn the Sky", "game": "HSR", "description": "Hyacine's signature Light Cone: boosts SPD, healing, and memosprite team support."},
    {"name": "Yet Hope Is Priceless", "game": "HSR", "description": "Jade's signature Light Cone: boosts CRIT Rate and ignores DEF on follow-up attacks."},
    {"name": "Those Many Springs", "game": "HSR", "description": "Jiaoqiu's signature Light Cone: boosts Effect Hit Rate and inflicts vulnerability debuffs."},
    {"name": "I Shall Be My Own Sword", "game": "HSR", "description": "Jingliu's signature Light Cone: boosts CRIT DMG and increases DMG when allies lose HP."},
    {"name": "Patience Is All You Need", "game": "HSR", "description": "Kafka's signature Light Cone: boosts DoT DMG, SPD, and inflicts Erode on hit."},
    {"name": "Scent Alone Stays True", "game": "HSR", "description": "Lingsha's signature Light Cone: boosts Break Effect and makes targets take more Break DMG."},
    {"name": "What Is Real?", "game": "HSR", "description": "4★ Abundance Light Cone: boosts Break Effect and restores wearer HP on attack."},
    {"name": "Echoes of the Coffin", "game": "HSR", "description": "Luocha's signature Light Cone: boosts ATK and grants team SPD after using Ultimate."},
    {"name": "Reforged in Hellfire", "game": "HSR", "description": "Mortenax Blade's signature Light Cone: boosts debuff scaling and follow-up pressure."},
    {"name": "Ninja Record: Sound Hunt", "game": "HSR", "description": "4★ Destruction Light Cone: boosts Max HP and CRIT DMG when losing HP."},
    {"name": "Colors for Tomorrow", "game": "HSR", "description": "Pearl's signature Light Cone: bolsters defensive scaling and Elation team strength."},
    {"name": "Thus Burns the Dawn", "game": "HSR", "description": "Phainon's signature Light Cone: boosts base SPD, ignores DEF, and amplifies Destruction DMG."},
    {"name": "Ninjutsu Inscription: Dazzling Evilbreaker", "game": "HSR", "description": "Rappa's signature Light Cone: boosts Break Effect and grants Energy at battle start / Ultimate."},
    {"name": "After the Charmony Fall", "game": "HSR", "description": "4★ Erudition Light Cone: boosts Break Effect and SPD after using Ultimate."},
    {"name": "Flickering Stars", "game": "HSR", "description": "Rin Tohsaka's signature Light Cone: boosts CRIT Rate and burst attack DMG."},
    {"name": "Flowing Nightglow", "game": "HSR", "description": "Robin's signature Light Cone: boosts ATK and grants team DMG buff on Ultimate."},
    {"name": "For Tomorrow's Journey", "game": "HSR", "description": "4★ Harmony Light Cone: increases ATK and DMG dealt after using Ultimate."},
    {"name": "Rise and Sing", "game": "HSR", "description": "Robin • Summeretto's signature Light Cone: boosts SPD, Energy Regen, and support DMG."},
    {"name": "In the Night", "game": "HSR", "description": "Seele's signature Light Cone: boosts CRIT Rate and scales Basic/Skill DMG with SPD."},
    {"name": "Incessant Rain", "game": "HSR", "description": "Silver Wolf's signature Light Cone: boosts Effect Hit Rate, CRIT Rate, and target DMG taken."},
    {"name": "Before the Tutorial Mission Starts", "game": "HSR", "description": "4★ Nihility Light Cone: boosts Effect Hit Rate and regenerates Energy when hitting DEF-reduced foes."},
    {"name": "Earthly Escapade", "game": "HSR", "description": "Sparkle's signature Light Cone: grants substantial CRIT Rate and CRIT DMG buffs to allies."},
    {"name": "Dazzled by a Flowery World", "game": "HSR", "description": "Sparxie's signature Light Cone: boosts CRIT/ATK and Elation skill finishers."},
    {"name": "Today's Good Luck", "game": "HSR", "description": "4★ Battle Pass Light Cone: grants a rotating CRIT stat boost to the wearer."},
    {"name": "If Time Were a Flower", "game": "HSR", "description": "Tribbie's signature Light Cone: boosts CRIT DMG, follow-up DMG, and team support."},
    {"name": "Summer Rides the Surf", "game": "HSR", "description": "Aventurine • Waveflair's signature Light Cone: boosts offensive stats and Elation tempo."},
    {"name": "In the Name of the World", "game": "HSR", "description": "Nihility Light Cone: boosts DMG against debuffed targets and increases Skill ATK."},
    {"name": "Sleep Like the Dead", "game": "HSR", "description": "Hunt Light Cone: boosts CRIT DMG and grants a large CRIT Rate boost if an attack doesn't crit."},
    {"name": "Diviner of Distant Reach", "game": "HSR", "description": "Yao Guang's signature Light Cone: boosts SPD and optimizes team-wide Elation DMG."},
    {"name": "Dance at Sunset", "game": "HSR", "description": "Yunli's signature Light Cone: boosts CRIT Rate, follow-up DMG, and aggro."},
]

CONE_DESC_MAP = {item["name"].lower(): item["description"] for item in CONE_WEAPON_ITEMS}

SUPPORTED_IMAGE_EXTS = (".png", ".webp", ".jpg", ".jpeg")
GAME_CODES = ("hsr", "ae", "gi", "wuwa", "zzz")


def _strip_game_suffix(raw_stem: str) -> str:
  cleaned = re.sub(
      r"\s*[·•\-–—|]+\s*(honkai\s*:?\s*star\s*rail|genshin\s*impact|wuthering\s*waves|zenless\s*zone\s*zero|arknights\s*:?\s*endfield|hsr|gi|wuwa|zzz|ae)\s*$",
      "",
      raw_stem,
      flags=re.IGNORECASE,
  )
  return cleaned.strip()


def _normalize_slug(text: str) -> str:
  return re.sub(r"[^a-z0-9]", "", text.strip().lower())


def _slug_variants(text: str) -> set[str]:
  base = _normalize_slug(text)
  variants = {base} if base else set()
  no_quotes = re.sub(r"[\"'\`“”‘’]", "", text.strip().lower())
  v1 = _normalize_slug(no_quotes)
  if v1:
    variants.add(v1)
  return variants


def resolve_rarity(slug: str) -> str:
  clean = _normalize_slug(slug)
  for tier, members in POPULARITY_TIERS.items():
    if any(_normalize_slug(m) == clean for m in members):
      return tier
  return "Common"


class MuseumGame(commands.Cog):

  def __init__(self, bot):
    self.bot = bot
    self.save_file = "museum_saves.json"

    self.gh_token = os.getenv("GITHUB_TOKEN")
    self.gh_repo = os.getenv("GITHUB_REPO", "chillchill1825-png/ASTRIX")
    self.gh_branch = os.getenv("GITHUB_BRANCH", "main")

    self._folder_snapshot = {}
    self.char_data = []
    self.cone_weapon_items = [dict(x) for x in CONE_WEAPON_ITEMS]
    self.artifact_pool = {}
    self._weapons_cache = []
    self._sets_cache = []
    self._sync_character_registry(force=True)

  def _iter_media_files(self, root_dir: str) -> list[str]:
    if not os.path.exists(root_dir):
      return []
    matched = []
    for dirpath, _, filenames in os.walk(root_dir):
      for fname in sorted(filenames):
        if fname.lower().endswith(SUPPORTED_IMAGE_EXTS):
          matched.append(os.path.join(dirpath, fname))
    return matched

  def _capture_folder_snapshot(self) -> dict:
    snap = {}
    watch_roots = list(GAME_CODES) + ["images", "image"]
    for root in watch_roots:
      if os.path.exists(root):
        snap[root] = os.path.getmtime(root)
        for dirpath, dirnames, filenames in os.walk(root):
          snap[dirpath] = os.path.getmtime(dirpath)
          for d in dirnames:
            d_full = os.path.join(dirpath, d)
            snap[d_full] = os.path.getmtime(d_full)
          for f in filenames:
            if f.lower().endswith(SUPPORTED_IMAGE_EXTS):
              f_full = os.path.join(dirpath, f)
              snap[f_full] = os.path.getmtime(f_full)
    return snap

  def _scan_images_library(self) -> list[dict]:
    records = []
    seen = set()

    for game_code in GAME_CODES:
      base_img_dir = os.path.join("images", game_code)
      for fpath in self._iter_media_files(base_img_dir):
        norm_p = os.path.normpath(fpath)
        if norm_p in seen:
          continue
        seen.add(norm_p)

        rel_parts = [p.lower() for p in os.path.relpath(norm_p, "images").replace("\\", "/").split("/")]
        sub_folders = rel_parts[1:-1] if len(rel_parts) > 2 else []
        raw_stem = os.path.splitext(os.path.basename(norm_p))[0]
        clean_title = _strip_game_suffix(raw_stem)
        after_dash = clean_title.split(" - ", 1)[1].strip() if " - " in clean_title else clean_title

        category_hint = "character" if any("char" in s for s in sub_folders) else "weapon"

        slug_set = (
            _slug_variants(clean_title)
            | _slug_variants(after_dash)
            | _slug_variants(raw_stem)
        )

        records.append({
            "path": norm_p,
            "game": game_code.upper(),
            "sub_folders": sub_folders,
            "category_hint": category_hint,
            "raw_stem": raw_stem,
            "clean_title": clean_title,
            "after_dash": after_dash,
            "slug_set": slug_set,
            "norm_clean": _normalize_slug(clean_title),
            "norm_after_dash": _normalize_slug(after_dash),
        })

    return records

  def _find_image_for_entry(
      self,
      name: str,
      game_code: str,
      media_records: list[dict],
      prefer_category: str | None = None,
  ) -> str | None:
    target_variants = _slug_variants(name)
    target_norm = _normalize_slug(name)
    target_game = game_code.strip().upper()
    if not target_variants:
      return None

    for rec in media_records:
      if rec["game"] != target_game:
        continue
      if prefer_category and rec["category_hint"] != prefer_category:
        continue
      if target_variants & rec["slug_set"]:
        return rec["path"]

    for rec in media_records:
      if rec["game"] != target_game:
        continue
      if target_variants & rec["slug_set"]:
        return rec["path"]

    for rec in media_records:
      if rec["game"] != target_game:
        continue
      if target_norm and len(target_norm) >= 5 and (
          target_norm in rec["norm_clean"] or target_norm in rec["norm_after_dash"]
      ):
        return rec["path"]

    return None

  def _sync_character_registry(self, force: bool = False) -> bool:
    current_snap = self._capture_folder_snapshot()
    if not force and current_snap == self._folder_snapshot:
      return False

    self._folder_snapshot = current_snap
    media_records = self._scan_images_library()
    self.char_data = self._load_all_characters(media_records)
    self.artifact_pool = self._build_artifact_pool(media_records)

    self._weapons_cache = sorted(
        [(k, v) for k, v in self.artifact_pool.items() if v.get("type") == "Weapon"],
        key=lambda x: (
            TIER_ORDER.index(x[1].get("rarity", "Common")),
            x[1].get("game", ""),
            x[0],
        ),
        reverse=True,
    )
    self._sets_cache = sorted(
        [(k, v) for k, v in self.artifact_pool.items() if v.get("type") == "Gear Set"],
        key=lambda x: (
            TIER_ORDER.index(x[1].get("rarity", "Common")),
            x[1].get("game", ""),
            x[0],
        ),
        reverse=True,
    )
    return True

  def _load_all_characters(self, media_records: list[dict]):
    all_chars = []
    seen_keys = set()

    for folder in GAME_CODES:
      if os.path.exists(folder):
        for file_path in glob.glob(os.path.join(folder, "**", "*.json"), recursive=True):
          try:
            with open(file_path, "r", encoding="utf-8") as f:
              content = json.load(f)
              items = content if isinstance(content, list) else [content]
              for item in items:
                if isinstance(item, dict) and item.get("name"):
                  slug_guess = item.get("slug") or item["name"].lower().replace(" ", "")
                  item.setdefault("game", folder)
                  item.setdefault("rarity", resolve_rarity(slug_guess))
                  item.setdefault("description", TIER_CONFIG[item["rarity"]]["lore"])
                  item.setdefault(
                      "image_path",
                      self._find_image_for_entry(
                          item["name"], folder, media_records, prefer_category="character"
                      ),
                  )
                  all_chars.append(item)
                  seen_keys.add(f"{folder}:{item['name'].lower()}")
          except Exception as e:
            print(f"[MuseumGame] Skipped invalid JSON {file_path}: {e}")

      for img_path in sorted(glob.glob(os.path.join(folder, "**", "*.png"), recursive=True)):
        slug = os.path.splitext(os.path.basename(img_path))[0].lower()
        rarity = resolve_rarity(slug)
        if slug in KNOWN_CHAR_DATA:
          entry = KNOWN_CHAR_DATA[slug]
          char_name, weapons, sets = entry[0], entry[1], entry[2]
          desc = entry[3] if len(entry) > 3 else TIER_CONFIG[rarity]["lore"]
        else:
          char_name = slug.replace("-", " ").title()
          weapons = [f"{char_name}'s Signature Armament"]
          sets = [f"{char_name}'s Protocol Gear"]
          desc = f"{char_name} ({folder.upper()}) — {TIER_CONFIG[rarity]['lore']}"

        key = f"{folder}:{char_name.lower()}"
        if key not in seen_keys:
          seen_keys.add(key)
          museum_char_img = self._find_image_for_entry(
              char_name, folder, media_records, prefer_category="character"
          )
          all_chars.append({
              "game": folder,
              "slug": slug,
              "name": char_name,
              "rarity": rarity,
              "description": desc,
              "image_path": museum_char_img or img_path,
              "weapons": weapons,
              "sets": sets,
          })

    return all_chars

  def _build_artifact_pool(self, media_records: list[dict]):
    pool = {}

    for c_item in self.cone_weapon_items:
      w_name = str(c_item.get("name", "")).strip()
      if not w_name:
        continue
      game = str(c_item.get("game", "HSR")).upper()
      rarity = resolve_rarity(w_name)
      w_img = self._find_image_for_entry(w_name, game, media_records, prefer_category="weapon")
      pool[w_name] = {
          "name": w_name,
          "type": "Weapon",
          "game": game,
          "rarity": rarity,
          "owners": [],
          "image_path": w_img,
          "description": c_item.get("description") or TIER_CONFIG[rarity]["lore"],
      }

    for char in self.char_data:
      game = str(char.get("game", "unknown")).upper()
      owner = str(char.get("name", "Unknown")).strip()
      rarity = char.get("rarity", "Common")
      if rarity not in TIER_CONFIG:
        rarity = "Common"

      for w in char.get("weapons", []):
        w_name = str(w).strip() if not isinstance(w, dict) else str(w.get("name", "")).strip()
        if not w_name or w_name.lower() == "multiplication":
          continue
        w_img = self._find_image_for_entry(w_name, game, media_records, prefer_category="weapon")
        w_desc = CONE_DESC_MAP.get(w_name.lower()) or (
            f"Light Cone / Weapon associated with **{owner}** (`{game}`). "
            f"{char.get('description', TIER_CONFIG[rarity]['lore'])}"
        )

        if w_name not in pool:
          pool[w_name] = {
              "name": w_name,
              "type": "Weapon",
              "game": game,
              "rarity": rarity,
              "owners": [owner],
              "image_path": w_img,
              "description": w_desc,
          }
        else:
          if owner not in pool[w_name]["owners"]:
            pool[w_name]["owners"].append(owner)
          if TIER_ORDER.index(rarity) > TIER_ORDER.index(pool[w_name]["rarity"]):
            pool[w_name]["rarity"] = rarity
          if not pool[w_name].get("image_path") and w_img:
            pool[w_name]["image_path"] = w_img

      for s in char.get("sets", []):
        s_name = str(s.get("name", "")).strip() if isinstance(s, dict) else str(s).strip()
        if not s_name:
          continue
        s_img = self._find_image_for_entry(s_name, game, media_records)
        s_desc = (
            f"Gear / Relic Set recommended for **{owner}** (`{game}`). "
            f"{char.get('description', TIER_CONFIG[rarity]['lore'])}"
        )

        if s_name not in pool:
          pool[s_name] = {
              "name": s_name,
              "type": "Gear Set",
              "game": game,
              "rarity": rarity,
              "owners": [owner],
              "image_path": s_img,
              "description": s_desc,
          }
        else:
          if owner not in pool[s_name]["owners"]:
            pool[s_name]["owners"].append(owner)
          if TIER_ORDER.index(rarity) > TIER_ORDER.index(pool[s_name]["rarity"]):
            pool[s_name]["rarity"] = rarity
          if not pool[s_name].get("image_path") and s_img:
            pool[s_name]["image_path"] = s_img

    known_norms = {_normalize_slug(k) for k in pool.keys()}
    for rec in media_records:
      if rec["category_hint"] == "character":
        continue
      display_title = rec["clean_title"]
      if not display_title:
        continue
      norm_t = _normalize_slug(display_title)
      if norm_t in known_norms or rec["norm_after_dash"] in known_norms:
        for item in pool.values():
          if item["game"] == rec["game"] and _normalize_slug(item["name"]) in (
              norm_t,
              rec["norm_after_dash"],
          ):
            if not item.get("image_path"):
              item["image_path"] = rec["path"]
        continue

      sub_label = " / ".join(rec["sub_folders"]) if rec["sub_folders"] else "item"
      rarity = resolve_rarity(display_title)
      pool[display_title] = {
          "name": display_title,
          "type": "Weapon",
          "game": rec["game"],
          "rarity": rarity,
          "owners": [],
          "image_path": rec["path"],
          "description": f"Archived {sub_label} item ({rec['game']}) from {os.path.basename(rec['path'])}.",
      }
      known_norms.add(norm_t)

    return pool

  def search_index_entries(self, query: str) -> list[dict]:
    self._sync_character_registry()
    q_raw = query.strip().lower()
    q_norm = _normalize_slug(query)
    if not q_raw:
      return []

    all_entries = []
    for name, info in self._weapons_cache:
      all_entries.append({
          "name": name,
          "game": str(info.get("game", "unknown")).upper(),
          "rarity": info.get("rarity", "Common"),
          "owners": info.get("owners", []),
          "type": "Weapon",
          "image_path": info.get("image_path"),
          "description": info.get("description", ""),
      })
    for name, info in self._sets_cache:
      all_entries.append({
          "name": name,
          "game": str(info.get("game", "unknown")).upper(),
          "rarity": info.get("rarity", "Common"),
          "owners": info.get("owners", []),
          "type": "Gear Set",
          "image_path": info.get("image_path"),
          "description": info.get("description", ""),
      })
    for c in self.char_data:
      rarity = c.get("rarity", "Common")
      all_entries.append({
          "name": c.get("name", "Unknown"),
          "game": str(c.get("game", "unknown")).upper(),
          "rarity": rarity,
          "owners": [c.get("name", "Unknown")],
          "type": "Character",
          "image_path": c.get("image_path"),
          "description": c.get("description", TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["lore"]),
          "weapons": c.get("weapons", []),
          "sets": c.get("sets", []),
      })

    scored = []
    for entry in all_entries:
      e_name = entry["name"].lower()
      e_norm = _normalize_slug(entry["name"])
      owners_norm = [_normalize_slug(o) for o in entry.get("owners", [])]

      score = 0
      if e_name == q_raw or (q_norm and e_norm == q_norm):
        score = 100
      elif e_name.startswith(q_raw) or (q_norm and e_norm.startswith(q_norm)):
        score = 80
      elif q_raw in e_name or (q_norm and q_norm in e_norm):
        score = 60
      elif any(q_norm and q_norm in on for on in owners_norm):
        score = 40

      if score > 0:
        scored.append((score, entry))

    scored.sort(key=lambda x: (x[0], TIER_ORDER.index(x[1].get("rarity", "Common"))), reverse=True)
    return [item for _, item in scored]

  def build_entry_detail_embed_and_file(self, entry: dict) -> tuple[discord.Embed, discord.File | None]:
    rarity = entry.get("rarity", "Common")
    t_cfg = TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])
    owners_str = ", ".join(entry.get("owners", []))

    detail_embed = discord.Embed(
        title=f"{t_cfg['emoji']} {entry['name']} ({entry['type']} • {entry['game']})",
        description=entry.get("description", t_cfg["lore"]),
        color=t_cfg["color"],
    )
    detail_embed.add_field(
        name="🏷️ Rarity Tier",
        value=f"{t_cfg['emoji']} **{rarity}** (Drop Weight: `{t_cfg['weight']}`)",
        inline=True,
    )
    if owners_str:
      detail_embed.add_field(
          name="👤 Associated Character(s)",
          value=owners_str,
          inline=True,
      )

    if entry["type"] == "Character":
      w_list = ", ".join(entry.get("weapons", [])[:3]) or "None"
      s_list = (
          ", ".join(
              s["name"] if isinstance(s, dict) else str(s)
              for s in entry.get("sets", [])[:3]
          )
          or "None"
      )
      detail_embed.add_field(
          name="⚔️ Signature / Recommended Weapons",
          value=w_list,
          inline=False,
      )
      detail_embed.add_field(
          name="🛡️ Recommended Gear Sets",
          value=s_list,
          inline=False,
      )

    img_path = entry.get("image_path")
    dfile = None
    if img_path and os.path.exists(img_path) and img_path.lower().endswith(SUPPORTED_IMAGE_EXTS):
      fname = os.path.basename(img_path)
      dfile = discord.File(img_path, filename=fname)
      detail_embed.set_image(url=f"attachment://{fname}")

    return detail_embed, dfile

  def _load_saves(self):
    if not os.path.exists(self.save_file):
      return {}
    try:
      with open(self.save_file, "r", encoding="utf-8") as f:
        return json.load(f)
    except Exception:
      return {}

  async def _save_data(self, data: dict):
    with open(self.save_file, "w", encoding="utf-8") as f:
      json.dump(data, f, ensure_ascii=False, indent=2)

    if not self.gh_token or not self.gh_repo:
      return

    url = f"https://api.github.com/repos/{self.gh_repo}/contents/{self.save_file}"
    headers = {
        "Authorization": f"Bearer {self.gh_token}",
        "Accept": "application/vnd.github+json",
    }
    encoded_content = base64.b64encode(
        json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    ).decode("utf-8")

    try:
      async with aiohttp.ClientSession() as session:
        sha = None
        async with session.get(url, headers=headers, params={"ref": self.gh_branch}) as resp:
          if resp.status == 200:
            res_json = await resp.json()
            sha = res_json.get("sha")

        payload = {
            "message": "Auto-sync museum save data",
            "content": encoded_content,
            "branch": self.gh_branch,
        }
        if sha:
          payload["sha"] = sha

        async with session.put(url, headers=headers, json=payload) as put_resp:
          if put_resp.status not in (200, 201):
            err_text = await put_resp.text()
            print(f"[MuseumGame] GitHub sync error ({put_resp.status}): {err_text}")
    except Exception as e:
      print(f"[MuseumGame] GitHub connection error: {e}")

  def _get_player(self, user_id: str, data: dict):
    if user_id not in data:
      data[user_id] = {
          "coins": 500,
          "museum_lv": 1,
          "dig_lv": 1,
          "dig_start": None,
          "started": False,
          "last_daily": None,
          "daily_streak": 0,
          "last_vote": None,
          "fragments": {},
          "completed": [],
          "displayed": [],
      }
    data[user_id].setdefault("started", False)
    data[user_id].setdefault("last_daily", None)
    data[user_id].setdefault("daily_streak", 0)
    data[user_id].setdefault("last_vote", None)
    data[user_id]["displayed"] = [
        i for i in data[user_id]["displayed"] if i in self.artifact_pool
    ]
    return data[user_id]

  def _grant_random_fragments(self, player: dict, count: int):
    self._sync_character_registry()
    all_items = list(self.artifact_pool.keys())
    if not all_items:
      return [], [], 0

    weights = [
        TIER_CONFIG.get(
            self.artifact_pool[k].get("rarity", "Common"),
            TIER_CONFIG["Common"],
        )["weight"]
        for k in all_items
    ]
    dropped_names = random.choices(all_items, weights=weights, k=count)
    newly_completed = []
    duplicate_coins = 0

    for item_name in dropped_names:
      rarity = self.artifact_pool[item_name].get("rarity", "Common")
      bonus_mult = TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["value_bonus"]

      if item_name in player["completed"]:
        duplicate_coins += int(80 * bonus_mult)
        continue

      player["fragments"][item_name] = player["fragments"].get(item_name, 0) + 1
      if player["fragments"][item_name] >= 3:
        del player["fragments"][item_name]
        player["completed"].append(item_name)
        newly_completed.append(item_name)

        max_slots = player["museum_lv"] + 2
        if len(player["displayed"]) < max_slots:
          player["displayed"].append(item_name)

    player["coins"] += duplicate_coins
    return dropped_names, newly_completed, duplicate_coins

  def _calculate_synergy(self, displayed_items: list) -> float:
    owner_counts = {}
    for item in displayed_items:
      info = self.artifact_pool.get(item)
      if info:
        for owner in info["owners"]:
          owner_counts[owner] = owner_counts.get(owner, 0) + 1

    bonus = 1.0
    for count in owner_counts.values():
      if count >= 2:
        bonus += 0.25 * (count - 1)
    return round(bonus, 2)

  def _calculate_rarity_income_bonus(self, displayed_items: list) -> int:
    extra = 0
    for item in displayed_items:
      info = self.artifact_pool.get(item)
      if info:
        rarity = info.get("rarity", "Common")
        mult = TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["value_bonus"]
        extra += int(45 * (mult - 1.0))
    return extra

  def _format_cooldown(self, iso_str, hours_limit: int) -> str:
    if not iso_str:
      return "✅ Ready now"
    last_dt = datetime.fromisoformat(iso_str)
    diff = datetime.now() - last_dt
    limit_td = timedelta(hours=hours_limit)
    if diff >= limit_td:
      return "✅ Ready now"
    rem = limit_td - diff
    hrs, remainder = divmod(int(rem.total_seconds()), 3600)
    mins, _ = divmod(remainder, 60)
    return f"⏳ {hrs}h {mins}m left"

  @commands.hybrid_command(
      name="start",
      description=(
          "Create your Museum profile, view beginner guide, and claim Starter"
          " Gift"
      ),
  )
  async def start_cmd(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    if player["started"]:
      return await ctx.send(
          f"👋 Welcome back, **{ctx.author.display_name}**! You have already"
          " claimed your Starter Gift.\nUse `a dig` to excavate, `a index` for"
          " all items, `a progress` for progress, `a inv` for inventory, and"
          " `a bal` for balance!"
      )

    await ctx.defer()
    player["started"] = True
    player["coins"] += 1000
    dropped_names, _, _ = self._grant_random_fragments(player, 2)
    await self._save_data(data)

    frag_list = ", ".join(
        f"{TIER_CONFIG[self.artifact_pool[n]['rarity']]['emoji']} **{n}**"
        f" `[{self.artifact_pool[n]['game']}]`"
        for n in dropped_names
    )

    embed = discord.Embed(
        title="🌱 Welcome to Multiverse Museum!",
        description=(
            f"Your curator profile is now active, **{ctx.author.display_name}**!"
            " Here is your **Starter Gift** and separated commands:"
        ),
        color=discord.Color.green(),
    )
    embed.add_field(
        name="🎁 Starter Gift Claimed",
        value=(
            f"• **+1,000 Coins** (Balance: **{player['coins']:,}**)\n"
            f"• **2 Artifact Fragments:** {frag_list or 'None'}"
        ),
        inline=False,
    )
    embed.add_field(
        name="🧭 Commands Guide (Slash `/cmd` or Prefix `a cmd`)",
        value=(
            "• `a help` — Goals, gameplay loop & full command list\n"
            "• `a index` or `a index <name>` — Browse sections or search directly\n"
            "• `a progress` — Your collection progress\n"
            "• `a inv` / `a inventory` — Your bag & unlocked items\n"
            "• `a bal` / `a balance` — Coins, levels & cooldowns\n"
            "• `a dig` -> `a claim` & `a museum` — Excavate, claim & upgrade"
        ),
        inline=False,
    )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="index",
      description="Browse Item Index sections or search directly by name (e.g. a index before dawn)",
  )
  @app_commands.describe(query="Optional item, light cone, gear set, or character name to jump straight to")
  async def item_index(self, ctx: commands.Context, *, query: str = None):
    self._sync_character_registry()
    uid = str(ctx.author.id)

    if query and query.strip():
      matches = self.search_index_entries(query.strip())
      if not matches:
        hub = IndexHubView(self, uid)
        msg = await ctx.send(
            f"❌ No index entry found matching **`{query.strip()}`**. Pick a section or press **🔍 Search** below:",
            embed=hub.build_embed(),
            view=hub,
        )
        hub.message = msg
        return
      if len(matches) == 1:
        detail_embed, dfile = self.build_entry_detail_embed_and_file(matches[0])
        if dfile:
          return await ctx.send(embed=detail_embed, file=dfile)
        return await ctx.send(embed=detail_embed)

      res_view = IndexSearchResultView(self, uid, query.strip(), matches)
      msg = await ctx.send(embed=res_view.build_embed(), view=res_view)
      res_view.message = msg
      return

    hub = IndexHubView(self, uid)
    msg = await ctx.send(embed=hub.build_embed(), view=hub)
    hub.message = msg

  @commands.hybrid_command(
      name="progress",
      description="View your collection restoration progress across the game",
  )
  async def progress_cmd(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    total_all = len(self.artifact_pool)
    total_w = len(self._weapons_cache)
    total_s = len(self._sets_cache)

    unlocked_w = sum(
        1
        for item in player["completed"]
        if self.artifact_pool.get(item, {}).get("type") == "Weapon"
    )
    unlocked_s = sum(
        1
        for item in player["completed"]
        if self.artifact_pool.get(item, {}).get("type") == "Gear Set"
    )
    pct = (len(player["completed"]) / total_all * 100) if total_all else 0.0

    in_prog_lines = []
    for k, v in list(player["fragments"].items())[:20]:
      info = self.artifact_pool.get(k, {})
      r_emoji = TIER_CONFIG.get(
          info.get("rarity", "Common"), TIER_CONFIG["Common"]
      )["emoji"]
      in_prog_lines.append(
          f"• {r_emoji} **{k}** `[{info.get('game', '?')}]`: **{v}/3**"
      )

    embed = discord.Embed(
        title=f"📈 Collection Progress — {ctx.author.display_name}",
        description=(
            f"Overall Completion: **{len(player['completed'])} /"
            f" {total_all}** (**{pct:.1f}%**)\n"
            f"• Weapons Unlocked: **{unlocked_w} / {total_w}**\n"
            f"• Gear Sets Unlocked: **{unlocked_s} / {total_s}**\n"
            f"• Items in Restoration (`x/3`): **{len(player['fragments'])}**"
        ),
        color=discord.Color.blurple(),
    )
    embed.add_field(
        name="🧩 Active Restoration Progress (3/3 to Unlock)",
        value=(
            "\n".join(in_prog_lines)
            or "_No fragments in progress. Use `a dig` then `a claim`!_"
        ),
        inline=False,
    )
    embed.set_footer(
        text="Use 'a index' for all obtainable items | 'a inv' for your bag"
    )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="inventory",
      aliases=["inv"],
      description="View your bag fragments, unlocked items, and displayed gear",
  )
  async def inventory_cmd(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    frag_lines = []
    for k, v in list(player["fragments"].items())[:20]:
      info = self.artifact_pool.get(k, {})
      r_emoji = TIER_CONFIG.get(
          info.get("rarity", "Common"), TIER_CONFIG["Common"]
      )["emoji"]
      frag_lines.append(
          f"• {r_emoji} **{k}** `[{info.get('game', '?')}]`: **{v}/3**"
      )

    comp_lines = []
    for k in player["completed"][-20:]:
      info = self.artifact_pool.get(k, {})
      r_emoji = TIER_CONFIG.get(
          info.get("rarity", "Common"), TIER_CONFIG["Common"]
      )["emoji"]
      comp_lines.append(f"• {r_emoji} **{k}** `[{info.get('game', '?')}]`")

    disp_lines = []
    for k in player["displayed"]:
      info = self.artifact_pool.get(k, {})
      r_emoji = TIER_CONFIG.get(
          info.get("rarity", "Common"), TIER_CONFIG["Common"]
      )["emoji"]
      disp_lines.append(f"{r_emoji} **{k}** `[{info.get('game', '?')}]`")

    embed = discord.Embed(
        title=f"🎒 Inventory — {ctx.author.display_name}",
        description="Your held fragments, restored items, and active displays.",
        color=discord.Color.green(),
    )
    embed.add_field(
        name=f"🧩 Fragments in Bag ({len(player['fragments'])} types)",
        value=(
            "\n".join(frag_lines)
            or "_No fragments in bag. Use `a dig` then `a claim`!_"
        ),
        inline=False,
    )
    embed.add_field(
        name=f"🏛️ Unlocked Items ({len(player['completed'])})",
        value="\n".join(comp_lines) or "_No unlocked items yet._",
        inline=False,
    )
    embed.add_field(
        name=(
            f"🖼️ Displayed ({len(player['displayed'])} /"
            f" {player['museum_lv'] + 2} slots)"
        ),
        value="\n".join(disp_lines) or "_Nothing on display yet._",
        inline=False,
    )
    embed.set_footer(
        text="Use 'a museum' to upgrade slots & Auto-Optimize Displays"
    )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="balance",
      aliases=["bal"],
      description="View your Coins balance, facility levels, Synergy & cooldowns",
  )
  async def balance_cmd(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    synergy = self._calculate_synergy(player["displayed"])
    rarity_bonus = self._calculate_rarity_income_bonus(player["displayed"])
    max_slots = player["museum_lv"] + 2
    hourly_est = int(
        (50 + len(player["displayed"]) * 45 + rarity_bonus) * synergy
        + player["dig_lv"] * 30
    )

    if player["dig_start"] is None:
      dig_status = "💤 Idle (Use `a dig` to start)"
    else:
      hrs = (
          datetime.now() - datetime.fromisoformat(player["dig_start"])
      ).total_seconds() / 3600
      dig_status = f"⛏️ Digging **{min(hrs, 24.0):.1f}h / 24.0h**"

    embed = discord.Embed(
        title=f"💰 Balance — {ctx.author.display_name}",
        color=discord.Color.gold(),
    )
    embed.add_field(
        name="💵 Wallet & Income",
        value=(
            f"• **Coins:** **{player['coins']:,}**\n"
            f"• **Est. Rate:** **~{hourly_est:,} Coins/hr** (Synergy:"
            f" **x{synergy}**, Rarity Bonus: **+{rarity_bonus}/hr**)\n"
            f"• **Daily Streak:** **{player['daily_streak']}** day(s)"
        ),
        inline=False,
    )
    embed.add_field(
        name="🏛️ Upgrades",
        value=(
            f"• **Museum:** **Lv.{player['museum_lv']}**"
            f" ({len(player['displayed'])}/{max_slots} slots) — Next:"
            f" **{player['museum_lv'] * 600:,} Coins**\n"
            f"• **Excavation Team:** **Lv.{player['dig_lv']}** — Next:"
            f" **{player['dig_lv'] * 500:,} Coins**"
        ),
        inline=False,
    )
    embed.add_field(
        name="⏱️ Expedition & Cooldowns",
        value=(
            f"• **Expedition:** {dig_status}\n"
            "• **Daily (`a daily`):**"
            f" {self._format_cooldown(player['last_daily'], 24)}\n"
            "• **Vote (`a vote`):**"
            f" {self._format_cooldown(player['last_vote'], 12)}"
        ),
        inline=False,
    )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="dig",
      description="Send your expedition team to excavate artifacts (AFK)",
  )
  async def dig(self, ctx: commands.Context):
    self._sync_character_registry()
    if not self.artifact_pool:
      return await ctx.send(
          "❌ No character or artifact data found in the game folders!"
      )

    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    if player["dig_start"] is not None:
      start_dt = datetime.fromisoformat(player["dig_start"])
      hours = (datetime.now() - start_dt).total_seconds() / 3600
      return await ctx.send(
          f"⛏️ Your expedition team has already been digging for **{hours:.1f}"
          " hours**!\nUse `a claim` or `/claim` to collect your rewards"
          " before starting a new expedition."
      )

    player["dig_start"] = datetime.now().isoformat()
    await ctx.defer()
    await self._save_data(data)

    await ctx.send(
        "🧭 **Expedition Started!** Your excavation team (Lv."
        f" {player['dig_lv']}) is now excavating across the multiverse.\nYou"
        " can close Discord and return in **6–24 hours** with `a claim` (or"
        " `/claim`) to collect your loot!"
    )

  @commands.hybrid_command(
      name="claim",
      description="Collect excavated artifact fragments and museum revenue",
  )
  async def claim(self, ctx: commands.Context):
    self._sync_character_registry()
    if not self.artifact_pool:
      return await ctx.send("❌ The artifact pool is currently empty!")

    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    if player["dig_start"] is None:
      return await ctx.send(
          "❌ You haven't sent out an expedition team yet! Use `a dig` or"
          " `/dig` first."
      )

    start_dt = datetime.fromisoformat(player["dig_start"])
    elapsed_hours = (datetime.now() - start_dt).total_seconds() / 3600
    capped_hours = min(elapsed_hours, 24.0)

    if capped_hours < 0.08:
      return await ctx.send(
          "⏳ Your team just departed less than 5 minutes ago. Check back later!"
      )

    await ctx.defer()

    synergy = self._calculate_synergy(player["displayed"])
    rarity_bonus = self._calculate_rarity_income_bonus(player["displayed"])
    hourly_income = (
        50 + len(player["displayed"]) * 45 + rarity_bonus
    ) * synergy + player["dig_lv"] * 30
    earned_coins = int(hourly_income * capped_hours)
    player["coins"] += earned_coins

    num_drops = max(1, int((capped_hours / 2.0) * (1 + player["dig_lv"] * 0.25)))
    dropped_names, newly_completed, duplicate_coins = (
        self._grant_random_fragments(player, num_drops)
    )

    player["dig_start"] = None
    await self._save_data(data)

    embed = discord.Embed(
        title="🏛️ Museum Excavation Report",
        color=discord.Color.gold(),
    )
    embed.add_field(
        name="⏱️ Expedition Time",
        value=f"{capped_hours:.1f} hrs (Max 24h)",
        inline=True,
    )
    embed.add_field(
        name="💰 Revenue Earned",
        value=(
            f"+{earned_coins + duplicate_coins:,} Coins (Synergy: x{synergy})"
        ),
        inline=True,
    )

    drop_lines = []
    for n in set(dropped_names):
      info = self.artifact_pool[n]
      r_emoji = TIER_CONFIG.get(info["rarity"], TIER_CONFIG["Common"])["emoji"]
      drop_lines.append(
          f"• {r_emoji} **{n}** `[{info['game']}]` *({info['rarity']})*"
      )

    embed.add_field(
        name="📦 Fragments Discovered",
        value="\n".join(drop_lines[:12]) or "None",
        inline=False,
    )

    if newly_completed:
      comp_lines = [
          f"✨ {TIER_CONFIG[self.artifact_pool[n]['rarity']]['emoji']} **{n}**"
          for n in newly_completed
      ]
      embed.add_field(
          name="🎉 Restoration Complete (3/3 Fragments)!",
          value="\n".join(comp_lines),
          inline=False,
      )

    embed.set_footer(
        text=(
            "Use 'a dig' for a new run | 'a inv' for bag | 'a bal' for"
            " balance"
        )
    )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="daily",
      description="Claim your daily check-in Coins and bonus artifact fragment",
  )
  async def daily(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)
    now = datetime.now()

    if player["last_daily"]:
      last_dt = datetime.fromisoformat(player["last_daily"])
      diff = now - last_dt
      if diff < timedelta(hours=24):
        rem = timedelta(hours=24) - diff
        hours, remainder = divmod(int(rem.total_seconds()), 3600)
        minutes, _ = divmod(remainder, 60)
        return await ctx.send(
            "⏳ You have already claimed your daily reward! Come back in"
            f" **{hours}h {minutes}m**."
        )
      if diff <= timedelta(hours=48):
        player["daily_streak"] += 1
      else:
        player["daily_streak"] = 1
    else:
      player["daily_streak"] = 1

    await ctx.defer()

    streak_bonus = min(player["daily_streak"] - 1, 7) * 50
    base_reward = 350 + streak_bonus
    player["coins"] += base_reward
    player["last_daily"] = now.isoformat()

    dropped_names, newly_completed, dup_coins = self._grant_random_fragments(
        player, 1
    )
    await self._save_data(data)

    d_info = self.artifact_pool[dropped_names[0]]
    r_emoji = TIER_CONFIG[d_info["rarity"]]["emoji"]

    embed = discord.Embed(
        title="📅 Daily Check-In Reward",
        description=(
            f"🔥 **Current Streak:** {player['daily_streak']} day(s)\n"
            f"💰 **Coins Received:** +{base_reward + dup_coins:,} Coins"
            f" *(Base 350 + Streak {streak_bonus})*\n"
            f"📦 **Bonus Fragment:** {r_emoji} **{dropped_names[0]}**"
            f" `[{d_info['game']}]` *({d_info['rarity']})*"
        ),
        color=discord.Color.green(),
    )
    if newly_completed:
      embed.add_field(
          name="🎉 Restoration Complete!",
          value=f"✨ **{newly_completed[0]}** is now unlocked!",
          inline=False,
      )
    embed.set_footer(text="Keep your daily streak going for up to +350 bonus Coins!")
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="vote",
      description="Support ASTRIX by voting and claim a special Supply Crate",
  )
  async def vote(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)
    now = datetime.now()

    view = discord.ui.View()
    view.add_item(
        discord.ui.Button(
            label="Vote for ASTRIX",
            style=discord.ButtonStyle.link,
            url=VOTE_URL,
            emoji="🗳️",
        )
    )

    if player["last_vote"]:
      last_dt = datetime.fromisoformat(player["last_vote"])
      diff = now - last_dt
      if diff < timedelta(hours=12):
        rem = timedelta(hours=12) - diff
        hours, remainder = divmod(int(rem.total_seconds()), 3600)
        minutes, _ = divmod(remainder, 60)
        return await ctx.send(
            "⏳ You already claimed your Vote Crate! Next vote available in"
            f" **{hours}h {minutes}m**.",
            view=view,
        )

    await ctx.defer()

    vote_coins = 500
    player["coins"] += vote_coins
    player["last_vote"] = now.isoformat()

    dropped_names, newly_completed, dup_coins = self._grant_random_fragments(
        player, 2
    )
    await self._save_data(data)

    drop_str = ", ".join(
        f"{TIER_CONFIG[self.artifact_pool[n]['rarity']]['emoji']} **{n}**"
        f" `[{self.artifact_pool[n]['game']}]`"
        for n in dropped_names
    )
    embed = discord.Embed(
        title="🗳️ Thank You for Voting!",
        description=(
            f"💰 **Vote Reward:** +{vote_coins + dup_coins:,} Coins\n"
            f"🎁 **Supply Crate (2 Fragments):** {drop_str}"
        ),
        color=discord.Color.purple(),
    )
    if newly_completed:
      comp_lines = [f"✨ **{n}**" for n in newly_completed]
      embed.add_field(
          name="🎉 Restoration Complete!",
          value="\n".join(comp_lines),
          inline=False,
      )
    embed.set_footer(text="You can vote and claim again every 12 hours!")
    await ctx.send(embed=embed, view=view)

  @commands.hybrid_command(
      name="museum",
      description="View your museum, upgrade facilities, and arrange displays",
  )
  async def museum(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    max_slots = player["museum_lv"] + 2
    synergy = self._calculate_synergy(player["displayed"])

    status_text = "Resting (Use `a dig` or `/dig` to start an expedition)"
    if player["dig_start"]:
      hours = (
          datetime.now() - datetime.fromisoformat(player["dig_start"])
      ).total_seconds() / 3600
      status_text = f"Excavating for **{hours:.1f} hours**"

    embed = discord.Embed(
        title=f"🏛️ {ctx.author.display_name}'s Multiverse Museum",
        description=(
            f"💰 **Balance:** {player['coins']:,} Coins\n"
            f"🧭 **Status:** {status_text}\n"
            f"🏛️ **Museum Level:** Lv.{player['museum_lv']}"
            f" ({len(player['displayed'])}/{max_slots} Displays)\n"
            f"⛏️ **Excavation Level:** Lv.{player['dig_lv']}\n"
            f"✨ **Character Synergy Bonus:** x{synergy}"
        ),
        color=discord.Color.blurple(),
    )

    disp_lines = []
    for item in player["displayed"]:
      info = self.artifact_pool.get(item)
      if info:
        r_emoji = TIER_CONFIG.get(info["rarity"], TIER_CONFIG["Common"])[
            "emoji"
        ]
        owners_str = ", ".join(info["owners"][:2]) or "Archive"
        disp_lines.append(
            f"{r_emoji} **{item}** `[{info['game']}]` — *{owners_str}*"
        )

    embed.add_field(
        name="🖼️ Current Exhibition",
        value="\n".join(disp_lines) or "_No artifacts on display yet_",
        inline=False,
    )

    frag_lines = [
        f"• {k}: **{v}/3** fragments"
        for k, v in list(player["fragments"].items())[:5]
    ]
    if frag_lines:
      embed.add_field(
          name="🧩 Fragments in Restoration",
          value="\n".join(frag_lines),
          inline=False,
      )

    embed.add_field(
        name="📚 Multiverse Collection Progress",
        value=(
            f"Restored: **{len(player['completed'])} /"
            f" {len(self.artifact_pool)}** artifacts *(Use `a index` for all"
            " items, `a progress` for progress, `a inv` for bag)*"
        ),
        inline=False,
    )

    view = MuseumControlView(self, uid)
    await ctx.send(embed=embed, view=view)

  @commands.hybrid_command(
      name="admin_give",
      description="[Founder] Grant Coins or a completed artifact to a user",
  )
  @commands.has_permissions(administrator=True)
  @app_commands.default_permissions(administrator=True)
  @app_commands.describe(
      user="Target user",
      coins="Amount of Coins to add (optional)",
      artifact="Exact artifact/weapon name to unlock (optional)",
  )
  async def admin_give(
      self,
      ctx: commands.Context,
      user: discord.Member,
      coins: int = 0,
      *,
      artifact: str = None,
  ):
    self._sync_character_registry()
    data = self._load_saves()
    uid = str(user.id)
    player = self._get_player(uid, data)
    logs = []

    if coins != 0:
      player["coins"] = max(0, player["coins"] + coins)
      logs.append(f"💰 **{coins:+,} Coins** (New balance: {player['coins']:,})")

    if artifact:
      matched = next(
          (
              k
              for k in self.artifact_pool
              if k.lower() == artifact.strip().lower()
          ),
          None,
      )
      if not matched:
        return await ctx.send(
            f"❌ Artifact `{artifact}` not found in database!"
        )
      if matched not in player["completed"]:
        player["completed"].append(matched)
        player["fragments"].pop(matched, None)
      logs.append(
          f"🏛️ Unlocked **{matched}** `[{self.artifact_pool[matched]['game']}]`"
      )

    if not logs:
      return await ctx.send("⚠️ Please specify `coins` or `artifact` to grant.")

    await ctx.defer()
    await self._save_data(data)
    await ctx.send(
        f"✅ **Founder Grant Applied to {user.mention}:**\n" + "\n".join(logs)
    )

  @commands.hybrid_command(
      name="admin_skip",
      description="[Founder] Instantly fast-forward your current expedition to 24h",
  )
  @commands.has_permissions(administrator=True)
  @app_commands.default_permissions(administrator=True)
  async def admin_skip(self, ctx: commands.Context):
    data = self._load_saves()
    uid = str(ctx.author.id)
    player = self._get_player(uid, data)

    if player["dig_start"] is None:
      return await ctx.send(
          "❌ You don't have an active expedition. Use `a dig` or `/dig` first!"
      )

    player["dig_start"] = (datetime.now() - timedelta(hours=24)).isoformat()

    await ctx.defer()
    await self._save_data(data)
    await ctx.send(
        "⏩ **Time Warp Complete!** Your expedition is now at **24.0 hours**."
        " Run `a claim` or `/claim` now!"
    )

  @commands.hybrid_command(
      name="admin_reset",
      description="[Founder] Reset a user's museum progress",
  )
  @commands.has_permissions(administrator=True)
  @app_commands.default_permissions(administrator=True)
  async def admin_reset(self, ctx: commands.Context, user: discord.Member):
    data = self._load_saves()
    uid = str(user.id)
    if uid in data:
      del data[uid]
      await ctx.defer()
      await self._save_data(data)
      await ctx.send(
          f"🗑️ Reset all museum data for **{user.display_name}**."
      )
    else:
      await ctx.send("ℹ️ That user has no saved data yet.")


# ==================== ITEM INDEX HUB + MODAL SEARCH + SECTION BROWSER ====================
class IndexSearchModal(discord.ui.Modal, title="Search Item Index"):
  query_input = discord.ui.TextInput(
      label="Item / Light Cone / Character Name",
      placeholder="e.g. Before Dawn, Firefly, Wheat, Acheron...",
      min_length=1,
      max_length=80,
      required=True,
  )

  def __init__(self, cog: MuseumGame, uid: str):
    super().__init__()
    self.cog = cog
    self.uid = uid

  async def on_submit(self, interaction: discord.Interaction):
    q = str(self.query_input.value).strip()
    matches = self.cog.search_index_entries(q)
    if not matches:
      return await interaction.response.send_message(
          f"❌ No index entry found matching **`{q}`**.", ephemeral=True
      )
    if len(matches) == 1:
      detail_embed, dfile = self.cog.build_entry_detail_embed_and_file(matches[0])
      if dfile:
        return await interaction.response.send_message(
            embed=detail_embed, file=dfile, ephemeral=True
        )
      return await interaction.response.send_message(
          embed=detail_embed, ephemeral=True
      )

    res_view = IndexSearchResultView(self.cog, self.uid, q, matches)
    await interaction.response.send_message(
        embed=res_view.build_embed(), view=res_view, ephemeral=True
    )


class IndexHubView(discord.ui.View):

  def __init__(self, cog: MuseumGame, uid: str):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = uid
    self.message: discord.Message | None = None

  async def on_timeout(self):
    for child in self.children:
      child.disabled = True
    if self.message:
      try:
        await self.message.edit(view=self)
      except Exception:
        pass

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Please run `a index` or `/index` to open your own Item Index!",
          ephemeral=True,
      )
      return False
    return True

  def build_embed(self) -> discord.Embed:
    w_count = len(self.cog._weapons_cache)
    s_count = len(self.cog._sets_cache)
    c_count = len(self.cog.char_data)

    embed = discord.Embed(
        title="📚 Item Index",
        description=(
            "*Pick a section, or press **🔍 Search** (or type `a index <name>`)"
            " to jump straight to an item.*\n──────────────────────────────"
        ),
        color=discord.Color.blurple(),
    )
    embed.add_field(
        name=f"⚔️ Weapons & Light Cones ({w_count})",
        value="Light Cones • Signature Weapons • HSR • AE • GI • WUWA • ZZZ",
        inline=False,
    )
    embed.add_field(
        name=f"🛡️ Gear & Relic Sets ({s_count})",
        value="Relic Sets • Planar Ornaments • Protocol Gear • Artifacts",
        inline=False,
    )
    embed.add_field(
        name=f"👤 Characters ({c_count})",
        value="Playable Heroes • Rarity Tiers • Signature Loadouts",
        inline=False,
    )
    embed.set_footer(
        text="Tip: Type 'a index <name>' to jump directly to any item or character"
    )
    return embed

  @discord.ui.button(
      label="Open Weapons / Cones",
      style=discord.ButtonStyle.primary,
      emoji="⚔️",
      row=0,
  )
  async def open_weapons(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    view = GameIndexView(self.cog, self.uid, category="weapons", game_filter="ALL", page=0)
    view.message = interaction.message
    await interaction.response.edit_message(embed=view.build_embed(), view=view)

  @discord.ui.button(
      label="Open Gear Sets",
      style=discord.ButtonStyle.primary,
      emoji="🛡️",
      row=0,
  )
  async def open_sets(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    view = GameIndexView(self.cog, self.uid, category="sets", game_filter="ALL", page=0)
    view.message = interaction.message
    await interaction.response.edit_message(embed=view.build_embed(), view=view)

  @discord.ui.button(
      label="Open Characters",
      style=discord.ButtonStyle.primary,
      emoji="👤",
      row=0,
  )
  async def open_characters(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    view = GameIndexView(self.cog, self.uid, category="characters", game_filter="ALL", page=0)
    view.message = interaction.message
    await interaction.response.edit_message(embed=view.build_embed(), view=view)

  @discord.ui.button(
      label="Search",
      style=discord.ButtonStyle.success,
      emoji="🔍",
      row=1,
  )
  async def open_search(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await interaction.response.send_modal(IndexSearchModal(self.cog, self.uid))


class SearchResultSelect(discord.ui.Select):

  def __init__(self, parent_view: "IndexSearchResultView"):
    self.parent_view = parent_view
    options = []
    for idx, entry in enumerate(parent_view.matches[:25]):
      rarity = entry.get("rarity", "Common")
      emoji = TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["emoji"]
      options.append(
          discord.SelectOption(
              label=entry["name"][:100],
              value=str(idx),
              description=f"{entry.get('type', 'Item')} • {rarity} • {entry.get('game', '?')}"[:100],
              emoji=emoji,
              default=(idx == parent_view.selected_idx),
          )
      )
    super().__init__(
        placeholder="Select matching result...",
        min_values=1,
        max_values=1,
        options=options,
        row=0,
    )

  async def callback(self, interaction: discord.Interaction):
    if str(interaction.user.id) != self.parent_view.uid:
      return await interaction.response.send_message(
          "❌ Not your search menu!", ephemeral=True
      )
    self.parent_view.selected_idx = int(self.values[0])
    self.parent_view._rebuild_components()
    await interaction.response.edit_message(
        embed=self.parent_view.build_embed(), view=self.parent_view
    )


class IndexSearchResultView(discord.ui.View):

  def __init__(self, cog: MuseumGame, uid: str, query: str, matches: list[dict]):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = uid
    self.query = query
    self.matches = matches[:25]
    self.selected_idx = 0
    self.message: discord.Message | None = None
    self._rebuild_components()

  async def on_timeout(self):
    for child in self.children:
      child.disabled = True
    if self.message:
      try:
        await self.message.edit(view=self)
      except Exception:
        pass

  def _rebuild_components(self):
    self.clear_items()
    self.add_item(SearchResultSelect(self))

    view_btn = discord.ui.Button(
        label="View",
        style=discord.ButtonStyle.success,
        emoji="🖼️",
        row=1,
    )
    view_btn.callback = self._on_view
    self.add_item(view_btn)

    search_again_btn = discord.ui.Button(
        label="Search",
        style=discord.ButtonStyle.secondary,
        emoji="🔍",
        row=1,
    )
    search_again_btn.callback = self._on_search_again
    self.add_item(search_again_btn)

    hub_btn = discord.ui.Button(
        label="Index Hub",
        style=discord.ButtonStyle.primary,
        emoji="📚",
        row=1,
    )
    hub_btn.callback = self._on_hub
    self.add_item(hub_btn)

  def build_embed(self) -> discord.Embed:
    lines = []
    for idx, entry in enumerate(self.matches[:12]):
      r_emoji = TIER_CONFIG.get(entry.get("rarity", "Common"), TIER_CONFIG["Common"])["emoji"]
      pointer = "👉 " if idx == self.selected_idx else "• "
      lines.append(
          f"{pointer}{r_emoji} **{entry['name']}** `[{entry['game']}]` *({entry['type']})*"
      )

    embed = discord.Embed(
        title=f"🔍 Search Results for `{self.query}` ({len(self.matches)})",
        description="\n".join(lines),
        color=discord.Color.green(),
    )
    embed.set_footer(text="Select a result above and press View to inspect image & description")
    return embed

  async def _on_view(self, interaction: discord.Interaction):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ Not your search menu!", ephemeral=True
      )
    entry = self.matches[self.selected_idx]
    detail_embed, dfile = self.cog.build_entry_detail_embed_and_file(entry)
    if dfile:
      await interaction.response.send_message(
          embed=detail_embed, file=dfile, ephemeral=True
      )
    else:
      await interaction.response.send_message(
          embed=detail_embed, ephemeral=True
      )

  async def _on_search_again(self, interaction: discord.Interaction):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ Not your search menu!", ephemeral=True
      )
    await interaction.response.send_modal(IndexSearchModal(self.cog, self.uid))

  async def _on_hub(self, interaction: discord.Interaction):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ Not your search menu!", ephemeral=True
      )
    hub = IndexHubView(self.cog, self.uid)
    hub.message = interaction.message
    await interaction.response.edit_message(embed=hub.build_embed(), view=hub)


class IndexTierSelect(discord.ui.Select):
  """Menu chọn thẳng Tier để không phải bấm xoay vòng nhiều lần."""

  def __init__(self, parent_view: "GameIndexView"):
    self.parent_view = parent_view
    tier_choices = [
        ("ALL", "🌐", "Show all rarity tiers"),
        ("Mythic", "🔴", "Mythic tier"),
        ("Legendary", "🟡", "Legendary tier"),
        ("Epic", "🟣", "Epic tier"),
        ("Rare", "🔵", "Rare tier"),
        ("Uncommon", "🟢", "Uncommon tier"),
        ("Common", "⚪", "Common tier"),
    ]
    options = [
        discord.SelectOption(
            label=f"Tier: {t_name}",
            value=t_name,
            description=desc,
            emoji=emoji,
            default=(parent_view.tier_filter == t_name),
        )
        for t_name, emoji, desc in tier_choices
    ]
    super().__init__(
        placeholder=f"Select Tier (Current: {parent_view.tier_filter})...",
        min_values=1,
        max_values=1,
        options=options,
        row=2,
    )

  async def callback(self, interaction: discord.Interaction):
    if not await self.parent_view._check_owner(interaction):
      return
    self.parent_view.tier_filter = self.values[0]
    self.parent_view.page = 0
    self.parent_view.selected_idx = 0
    self.parent_view._rebuild_components()
    await interaction.response.edit_message(
        embed=self.parent_view.build_embed(), view=self.parent_view
    )


class IndexItemSelect(discord.ui.Select):

  def __init__(self, parent_view: "GameIndexView", page_entries: list):
    self.parent_view = parent_view
    options = []
    for idx, entry in enumerate(page_entries[:25]):
      rarity = entry.get("rarity", "Common")
      emoji = TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["emoji"]
      label = entry["name"][:100]
      owners_preview = ", ".join(entry.get("owners", [])[:2]) or entry.get("type", "Item")
      sub = f"{rarity} • {entry.get('game', '?')} • {owners_preview}"[:100]
      options.append(
          discord.SelectOption(
              label=label,
              value=str(idx),
              description=sub,
              emoji=emoji,
              default=(idx == parent_view.selected_idx),
          )
      )

    if not options:
      options.append(
          discord.SelectOption(
              label="No items on this page", value="0", default=True
          )
      )

    super().__init__(
        placeholder="Select an item / character to inspect...",
        min_values=1,
        max_values=1,
        options=options,
        row=3,
        disabled=(len(page_entries) == 0),
    )

  async def callback(self, interaction: discord.Interaction):
    if not await self.parent_view._check_owner(interaction):
      return
    self.parent_view.selected_idx = int(self.values[0])
    self.parent_view._rebuild_components()
    await interaction.response.edit_message(
        embed=self.parent_view.build_embed(), view=self.parent_view
    )


class GameIndexView(discord.ui.View):

  def __init__(
      self,
      cog: MuseumGame,
      uid: str,
      category: str = "weapons",
      game_filter: str = "ALL",
      tier_filter: str = "ALL",
      page: int = 0,
  ):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = uid
    self.category = category
    self.game_filter = game_filter
    self.tier_filter = tier_filter
    self.page = page
    self.per_page = 12
    self.selected_idx = 0
    self.message: discord.Message | None = None
    self._rebuild_components()

  async def on_timeout(self):
    for child in self.children:
      child.disabled = True
    if self.message:
      try:
        await self.message.edit(view=self)
      except Exception:
        pass

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Please run `/index` or `a index` to browse the item index!",
          ephemeral=True,
      )
      return False
    return True

  def _get_filtered_entries(self) -> list:
    entries = []

    if self.category == "characters":
      for c in self.cog.char_data:
        game_code = str(c.get("game", "unknown")).upper()
        rarity = c.get("rarity", "Common")
        if self.game_filter != "ALL" and game_code != self.game_filter:
          continue
        if self.tier_filter != "ALL" and rarity != self.tier_filter:
          continue
        entries.append({
            "name": c.get("name", "Unknown"),
            "game": game_code,
            "rarity": rarity,
            "owners": [c.get("name", "Unknown")],
            "type": "Character",
            "image_path": c.get("image_path"),
            "description": c.get(
                "description",
                TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["lore"],
            ),
            "weapons": c.get("weapons", []),
            "sets": c.get("sets", []),
        })
      entries.sort(
          key=lambda x: (
              TIER_ORDER.index(x["rarity"])
              if x["rarity"] in TIER_ORDER
              else 0,
              x["game"],
              x["name"],
          ),
          reverse=True,
      )
      return entries

    source = (
        self.cog._weapons_cache
        if self.category == "weapons"
        else self.cog._sets_cache
    )
    for name, info in source:
      game_code = str(info.get("game", "unknown")).upper()
      rarity = info.get("rarity", "Common")
      if self.game_filter != "ALL" and game_code != self.game_filter:
        continue
      if self.tier_filter != "ALL" and rarity != self.tier_filter:
        continue
      entries.append({
          "name": name,
          "game": game_code,
          "rarity": rarity,
          "owners": info.get("owners", []),
          "type": info.get("type", "Item"),
          "image_path": info.get("image_path"),
          "description": info.get(
              "description",
              TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["lore"],
          ),
      })
    return entries

  def _get_page_entries(self) -> tuple[list, int, int]:
    all_entries = self._get_filtered_entries()
    total_pages = max(1, (len(all_entries) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start_idx = self.page * self.per_page
    page_entries = all_entries[start_idx : start_idx + self.per_page]
    if page_entries:
      self.selected_idx = max(0, min(self.selected_idx, len(page_entries) - 1))
    else:
      self.selected_idx = 0
    return page_entries, len(all_entries), total_pages

  def _rebuild_components(self):
    self.clear_items()
    page_entries, _, _ = self._get_page_entries()

    hub_btn = discord.ui.Button(
        label="Sections",
        style=discord.ButtonStyle.secondary,
        emoji="📚",
        row=0,
    )
    hub_btn.callback = self._on_hub
    self.add_item(hub_btn)

    search_btn = discord.ui.Button(
        label="Search",
        style=discord.ButtonStyle.success,
        emoji="🔍",
        row=0,
    )
    search_btn.callback = self._on_search
    self.add_item(search_btn)

    g_btn = discord.ui.Button(
        label=f"Game: {self.game_filter}",
        style=discord.ButtonStyle.secondary,
        emoji="🌐",
        row=0,
    )
    g_btn.callback = self._on_cycle_game
    self.add_item(g_btn)

    prev_btn = discord.ui.Button(
        label="Prev",
        style=discord.ButtonStyle.secondary,
        emoji="◀️",
        row=1,
    )
    prev_btn.callback = self._on_prev
    self.add_item(prev_btn)

    next_btn = discord.ui.Button(
        label="Next",
        style=discord.ButtonStyle.secondary,
        emoji="▶️",
        row=1,
    )
    next_btn.callback = self._on_next
    self.add_item(next_btn)

    view_btn = discord.ui.Button(
        label="View",
        style=discord.ButtonStyle.primary,
        emoji="🖼️",
        row=1,
        disabled=(len(page_entries) == 0),
    )
    view_btn.callback = self._on_view
    self.add_item(view_btn)

    self.add_item(IndexTierSelect(self))
    self.add_item(IndexItemSelect(self, page_entries))

  def build_embed(self) -> discord.Embed:
    page_entries, total_count, total_pages = self._get_page_entries()
    start_idx = self.page * self.per_page

    cat_titles = {
        "weapons": "⚔️ Weapons & Light Cones",
        "sets": "🛡️ Gear & Relic Sets",
        "characters": "👤 Characters",
    }
    title = (
        f"{cat_titles.get(self.category, '📜 Item Index')}"
        f" [{self.game_filter} | {self.tier_filter}]"
    )
    color = (
        discord.Color.gold()
        if self.category == "weapons"
        else (
            discord.Color.teal()
            if self.category == "sets"
            else discord.Color.blurple()
        )
    )

    embed = discord.Embed(
        title=title,
        description=(
            f"Total: **{total_count}** • Game: **`{self.game_filter}`** • Tier:"
            f" **`{self.tier_filter}`** • Page **`{self.page + 1}/{total_pages}`**\n"
            "*Pick a Tier or entry below and press **View**, or press **🔍 Search** to jump by name.*"
        ),
        color=color,
    )

    if not page_entries:
      embed.add_field(
          name="📭 Empty",
          value="No entries found for this section, game, and tier filter.",
          inline=False,
      )
    else:
      lines = []
      for idx, entry in enumerate(page_entries):
        rarity = entry.get("rarity", "Common")
        r_emoji = TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["emoji"]
        pointer = "👉 " if idx == self.selected_idx else "• "
        owners = ", ".join(entry.get("owners", [])[:2])
        owner_suffix = f" — *{owners}*" if owners else ""
        lines.append(
            f"{pointer}{r_emoji} **{entry['name']}** `[{entry['game']}]`{owner_suffix}"
        )

      embed.add_field(
          name=(
              f"📜 Entries ({start_idx + 1}–{start_idx + len(page_entries)} of"
              f" {total_count})"
          ),
          value="\n".join(lines),
          inline=False,
      )

    embed.set_footer(
        text="Supports .png & .webp in images/<game>/ • Tiers: ⚪→🔴"
    )
    return embed

  async def _on_hub(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    hub = IndexHubView(self.cog, self.uid)
    hub.message = interaction.message
    await interaction.response.edit_message(embed=hub.build_embed(), view=hub)

  async def _on_search(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await interaction.response.send_modal(IndexSearchModal(self.cog, self.uid))

  async def _on_cycle_game(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    order = ["ALL", "HSR", "AE", "GI", "WUWA", "ZZZ"]
    self.game_filter = order[(order.index(self.game_filter) + 1) % len(order)]
    self.page = 0
    self.selected_idx = 0
    self._rebuild_components()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  async def _on_prev(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.page = max(0, self.page - 1)
    self.selected_idx = 0
    self._rebuild_components()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  async def _on_next(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    _, total_count, _ = self._get_page_entries()
    total_pages = max(1, (total_count + self.per_page - 1) // self.per_page)
    self.page = min(total_pages - 1, self.page + 1)
    self.selected_idx = 0
    self._rebuild_components()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  async def _on_view(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    page_entries, _, _ = self._get_page_entries()
    if not page_entries:
      return await interaction.response.send_message(
          "❌ Nothing to view on this page.", ephemeral=True
      )

    entry = page_entries[self.selected_idx]
    detail_embed, dfile = self.cog.build_entry_detail_embed_and_file(entry)
    if dfile:
      await interaction.response.send_message(
          embed=detail_embed, file=dfile, ephemeral=True
      )
    else:
      await interaction.response.send_message(
          embed=detail_embed, ephemeral=True
      )


class MuseumControlView(discord.ui.View):

  def __init__(self, cog: MuseumGame, uid: str):
    super().__init__(timeout=90)
    self.cog = cog
    self.uid = uid

  @discord.ui.button(
      label="Upgrade Museum (+1 Slot)",
      style=discord.ButtonStyle.primary,
      emoji="🏛️",
  )
  async def upgrade_museum(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ This is not your museum!", ephemeral=True
      )
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    cost = player["museum_lv"] * 600

    if player["coins"] < cost:
      return await interaction.response.send_message(
          f"❌ You need **{cost:,} Coins** to upgrade your Museum!",
          ephemeral=True,
      )

    player["coins"] -= cost
    player["museum_lv"] += 1
    await interaction.response.defer(ephemeral=True)
    await self.cog._save_data(data)
    await interaction.followup.send(
        f"🎉 Upgraded **Museum to Lv.{player['museum_lv']}** (+1 display slot"
        " unlocked)!",
        ephemeral=True,
    )

  @discord.ui.button(
      label="Upgrade Team (+Drop Rate)",
      style=discord.ButtonStyle.success,
      emoji="⛏️",
  )
  async def upgrade_dig(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ This is not your museum!", ephemeral=True
      )
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    cost = player["dig_lv"] * 500

    if player["coins"] < cost:
      return await interaction.response.send_message(
          f"❌ You need **{cost:,} Coins** to upgrade your Excavation Team!",
          ephemeral=True,
      )

    player["coins"] -= cost
    player["dig_lv"] += 1
    await interaction.response.defer(ephemeral=True)
    await self.cog._save_data(data)
    await interaction.followup.send(
        f"⛏️ Upgraded **Excavation Team to Lv.{player['dig_lv']}**!",
        ephemeral=True,
    )

  @discord.ui.button(
      label="Auto-Optimize Displays",
      style=discord.ButtonStyle.secondary,
      emoji="✨",
  )
  async def auto_optimize(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if str(interaction.user.id) != self.uid:
      return await interaction.response.send_message(
          "❌ This is not your museum!", ephemeral=True
      )
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)

    if not player["completed"]:
      return await interaction.response.send_message(
          "❌ You haven't restored any artifacts yet!", ephemeral=True
      )

    max_slots = player["museum_lv"] + 2
    owner_freq = {}
    for item in player["completed"]:
      info = self.cog.artifact_pool.get(item)
      if info:
        for o in info["owners"]:
          owner_freq[o] = owner_freq.get(o, 0) + 1

    def item_score(item_name):
      info = self.cog.artifact_pool.get(item_name)
      if not info:
        return (0, 0)
      synergy_score = max([owner_freq.get(o, 0) for o in info["owners"]] or [0])
      rarity_score = TIER_ORDER.index(info.get("rarity", "Common"))
      return (synergy_score, rarity_score)

    sorted_items = sorted(player["completed"], key=item_score, reverse=True)
    player["displayed"] = sorted_items[:max_slots]
    new_synergy = self.cog._calculate_synergy(player["displayed"])

    await interaction.response.defer(ephemeral=True)
    await self.cog._save_data(data)
    await interaction.followup.send(
        "✨ Displays auto-optimized for maximum character synergy & rarity!"
        f" Your new multiplier is **x{new_synergy}**.",
        ephemeral=True,
    )


async def setup(bot):
  await bot.add_cog(MuseumGame(bot))
