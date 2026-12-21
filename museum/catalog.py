import base64
import glob
import gzip
import hashlib
import json
import os
import re
from urllib.parse import quote
from PIL import Image
from museum.config import TIER_ORDER

GITHUB_OWNER_REPO = "Astrix2815/ASTRIX"
GITHUB_BRANCH = "main"
SUPPORTED_IMAGE_EXTS = (".jpg", ".png", ".webp", ".jpeg")
SUPPORTED_GAMES = ["HSR", "GI", "WUWA", "ZZZ", "AE"]

# Shared ASTRIX archive illustration for Curios without verified item-specific art.
CURIO_ARCHIVE_FILE = "curio_archive.webp"
GEODE_ARTWORK_FILES = {
    "rough": "rough_geode.webp",
    "astral": "astral_geode.webp",
    "primordial": "primordial_geode.webp",
}
GEODE_ARTWORK_BY_NAME = {
    "roughgeodestone": "rough",
    "astralgeodestone": "astral",
    "primordialreliccore": "primordial",
}

# Original ASTRIX Curio Archive. These are separate from third-party game Curios.
ASTRIX_CURIO_ARCHIVE = (
    {"id": "CUR-001", "name": "The Atlas of Dying Stars", "category": "The Starbound Atlas"},
    {"id": "CUR-002", "name": "The Celestial Meridian", "category": "The Starbound Atlas"},
    {"id": "CUR-003", "name": "The Observatory of Forgotten Suns", "category": "The Starbound Atlas"},
    {"id": "CUR-004", "name": "The Starfall Hourglass", "category": "The Starbound Atlas"},
    {"id": "CUR-005", "name": "The Navigator's Last Compass", "category": "The Starbound Atlas"},
    {"id": "CUR-006", "name": "The Chronos Shard", "category": "Chronicles Beyond Time"},
    {"id": "CUR-007", "name": "The Clockwork of Eternity", "category": "Chronicles Beyond Time"},
    {"id": "CUR-008", "name": "The Hour of the Unborn", "category": "Chronicles Beyond Time"},
    {"id": "CUR-009", "name": "The Last King's Pocket Watch", "category": "Chronicles Beyond Time"},
    {"id": "CUR-010", "name": "The Paradoxical Crown", "category": "Chronicles Beyond Time"},
    {"id": "CUR-011", "name": "The Heart of the Hollow", "category": "Relics of the Abyss"},
    {"id": "CUR-012", "name": "The Nameless Obelisk", "category": "Relics of the Abyss"},
    {"id": "CUR-013", "name": "The Abyssal Tear", "category": "Relics of the Abyss"},
    {"id": "CUR-014", "name": "The Silent Singularity", "category": "Relics of the Abyss"},
    {"id": "CUR-015", "name": "The Shattered Gate", "category": "Relics of the Abyss"},
    {"id": "CUR-016", "name": "The Memory of a Thousand Worlds", "category": "Echoes of Eternity"},
    {"id": "CUR-017", "name": "The Choir of Silent Souls", "category": "Echoes of Eternity"},
    {"id": "CUR-018", "name": "The Archive of Lost Names", "category": "Echoes of Eternity"},
    {"id": "CUR-019", "name": "The Echoing Reliquary", "category": "Echoes of Eternity"},
    {"id": "CUR-020", "name": "The Last Photograph", "category": "Echoes of Eternity"},
    {"id": "CUR-021", "name": "The First Flame Vessel", "category": "Genesis Remnants"},
    {"id": "CUR-022", "name": "The Seed of Creation", "category": "Genesis Remnants"},
    {"id": "CUR-023", "name": "The Leviathan's Eye", "category": "Genesis Remnants"},
    {"id": "CUR-024", "name": "The Root of the World", "category": "Genesis Remnants"},
    {"id": "CUR-025", "name": "The Crown of the First Dawn", "category": "Genesis Remnants"},
    {"id": "CUR-026", "name": "The Seraphic Prism", "category": "Heirlooms of the Firmament"},
    {"id": "CUR-027", "name": "The Throne of the Starborn", "category": "Heirlooms of the Firmament"},
    {"id": "CUR-028", "name": "The Astral Covenant", "category": "Heirlooms of the Firmament"},
    {"id": "CUR-029", "name": "The Wings of the Celestial", "category": "Heirlooms of the Firmament"},
    {"id": "CUR-030", "name": "The Eternal Dawn Bell", "category": "Heirlooms of the Firmament"},
)

CURIO_ARCHIVE_DESCRIPTIONS = {
    "CUR-001": "The Atlas charts the final paths of stars that have already vanished, preserving constellations no living sky can show.",
    "CUR-002": "A celestial instrument that traces invisible meridians between distant worlds and their hidden points of convergence.",
    "CUR-003": "An abandoned observatory whose lenses still gather the fading light of suns erased from history.",
    "CUR-004": "An hourglass filled with falling starlight; each turn marks a moment when fate briefly changes direction.",
    "CUR-005": "A compass that points not north, but toward the destination its bearer has forgotten.",
    "CUR-006": "A fragment of crystallized time that keeps a single instant from dissolving into the past.",
    "CUR-007": "A self-winding mechanism said to measure the age of eternity through gears that never repeat a turn.",
    "CUR-008": "A timepiece that counts the hours before a world is born, though its hands have never moved.",
    "CUR-009": "A monarch's watch containing one final minute that no clock elsewhere can remember.",
    "CUR-010": "A crown forged around a temporal contradiction, resting between the ruler who was and the ruler yet to be.",
    "CUR-011": "A darkened core that holds the last warmth of a place swallowed by the abyss.",
    "CUR-012": "An unmarked obelisk whose surface records names only when their owners have been forgotten.",
    "CUR-013": "A tear-shaped relic condensed from the pressure of the deepest astral trenches.",
    "CUR-014": "A silent core where distant stars bend inward and vanish without leaving an echo.",
    "CUR-015": "A broken gateway whose fragments still shimmer with routes to worlds beyond the known horizon.",
    "CUR-016": "A memory vessel said to preserve the impressions of a thousand separate realities.",
    "CUR-017": "A spectral choir sealed in crystal, its harmonies audible only in moments of complete silence.",
    "CUR-018": "An archive that safeguards identities lost between timelines, waiting for someone to remember them.",
    "CUR-019": "A reliquary that returns faint echoes of every object once entrusted to its care.",
    "CUR-020": "A final photograph capturing a fleeting scene from a world that no longer exists.",
    "CUR-021": "A vessel containing the first spark of a flame that predates the oldest recorded dawn.",
    "CUR-022": "A living seed carrying the pattern from which an untouched world might one day grow.",
    "CUR-023": "A colossal eye-like relic that watches the tides of creation from beneath the cosmic deep.",
    "CUR-024": "A root-shaped remnant believed to anchor a world's foundations across shifting realities.",
    "CUR-025": "A radiant crown preserving the first light that broke through the primordial dark.",
    "CUR-026": "A prism that divides celestial light into colors unseen by ordinary stars.",
    "CUR-027": "An empty throne reserved for a starborn sovereign whose name has yet to be written.",
    "CUR-028": "A covenant tablet binding distant constellations through an oath older than recorded time.",
    "CUR-029": "Feathered wings preserved in astral glass, carrying traces of a forgotten celestial passage.",
    "CUR-030": "A bell whose dawn-like resonance marks the return of light after the longest cosmic night.",
}


def get_curio_description(name: str, info: dict | None = None) -> str:
  """Return a concise Curio description, preferring authored archive copy."""
  record = info if isinstance(info, dict) else {}
  item = next((entry for entry in ASTRIX_CURIO_ARCHIVE
               if norm_key(str(entry.get("name") or "")) == norm_key(name)
               or str(record.get("id") or "") == str(entry.get("id") or "")), None)
  if item:
    return CURIO_ARCHIVE_DESCRIPTIONS[str(item["id"])]
  existing = str(record.get("description") or record.get("lore") or record.get("source_description") or "").strip()
  if existing:
    return existing[:220]
  game = str(record.get("game") or "the multiverse").strip()
  return f"A restored Curio from {game}, preserved among the Museum's collected exhibits."


SLUG_ALIASES = {
    "sw999": "silverwolf",
    "silverwolflv999": "silverwolf",
    "danhengpt": "danheng",
    "himekonova": "himeko",
    "robinsummer": "robin",
    "robinsummeretto": "robinsummer",
    "waveflair": "aventurine",
    "mblade": "blade",
}

# Prefer dedicated variant/abbreviated assets when present; canonical artwork
# remains the fallback when a variant-specific file does not exist.
ARTWORK_SLUG_ALIASES = {
    "silverwolflv999": "sw999",
    "silverwolflevel999": "sw999",
    "sw999": "sw999",
    "danhengpt": "danhengpt",
    "himekonova": "himekonova",
    "robinsummer": "robinsummer",
    "robinsummeretto": "robinsummer",
    "waveflair": "waveflair",
    "mblade": "mblade",
}

# Curated database labels that intentionally differ from the artwork filename.
# Values point to real stems already present in the repository.
ARTWORK_NAME_ALIASES = {
    "ashveilssignaturelightcone": "Ashveil - The Finale of a Lie",
    "thefinaleofalie": "Ashveil - The Finale of a Lie",
    "gateofbabylon": "Gilgamesh - I Am As You Behold",
    "iamasyoubehold": "Gilgamesh - I Am As You Behold",
    "adminoverflowoverride": "Silver Wolf LV.999 - Welcome to the Cosmic City",
    "welcometothecosmiccity": "Silver Wolf LV.999 - Welcome to the Cosmic City",
    "tidebreakerwager": "Aventurine • Waveflair - Summer Rides the Surf",
    "summerridesthesurf": "Aventurine • Waveflair - Summer Rides the Surf",
}

GAME_BY_SLUG = {
    "furina": "GI",
    "neuvillette": "GI",
    "arlecchino": "GI",
    "mavuika": "GI",
    "zhongli": "GI",
    "hutao": "GI",
    "raiden": "GI",
    "nahida": "GI",
    "kazuha": "GI",
    "yelan": "GI",
    "navia": "GI",
    "clorinde": "GI",
    "xiao": "GI",
    "wanderer": "GI",
    "miyabi": "ZZZ",
    "ellen": "ZZZ",
    "zhuyuan": "ZZZ",
    "janedoe": "ZZZ",
    "caesar": "ZZZ",
    "burnice": "ZZZ",
    "astra": "ZZZ",
    "qingyi": "ZZZ",
    "lighter": "ZZZ",
    "yanagi": "ZZZ",
    "harumasa": "ZZZ",
    "camellya": "WUWA",
    "shorekeeper": "WUWA",
    "changli": "WUWA",
    "jinhsi": "WUWA",
    "carlotta": "WUWA",
    "yinlin": "WUWA",
    "jiyan": "WUWA",
    "xiangliyao": "WUWA",
    "zhezhi": "WUWA",
    "endministrator": "AE",
    "laevatain": "AE",
    "perlica": "AE",
    "gilberta": "AE",
    "yvonne": "AE",
    "ember": "AE",
    "lastrite": "AE",
    "lifeng": "AE",
    "pogranichnik": "AE",
    "xaihi": "AE",
    "ardelia": "AE",
    "akekuri": "AE",
    "avywenna": "AE",
    "chenqianyu": "AE",
    "snowshine": "AE",
    "wulfgard": "AE",
    "alesh": "AE",
    "arclight": "AE",
    "estella": "AE",
    "fluorite": "AE",
    "antal": "AE",
    "catcher": "AE",
    "dapan": "AE",
    "arcane": "AE",
    "argentflow": "AE",
    "camille": "AE",
    "kay": "AE",
    "liino": "AE",
    "mifu": "AE",
    "mimino": "AE",
    "purrchena": "AE",
    "rossi": "AE",
    "si": "AE",
    "tangtang": "AE",
    "typhoeus": "AE",
    "zhuangfangyi": "AE",
}

# Fallback for installations that predate the data-driven roster file.
ENDFIELD_OPERATOR_ROSTER_V17 = (
    "Akekuri", "Alesh", "Antal", "Arcane", "Arclight", "Ardelia",
    "Argent Flow", "Avywenna", "Camille", "Catcher", "Chen Qianyu",
    "Da Pan", "Ember", "Endministrator", "Estella", "Fluorite",
    "Gilberta", "Kay", "Laevatain", "Last Rite", "Lifeng", "Liino",
    "Mi Fu", "Mimino", "Perlica", "Pogranichnik", "Purrchena",
    "Rossi", "Si", "Snowshine", "Tangtang", "Typhoeus", "Wulfgard",
    "Xaihi", "Yvonne", "Zhuang Fangyi",
)


def load_game_rosters() -> dict:
  """Load versioned game rosters from JSON so future catalog updates need no code edit."""
  path = os.path.join(os.path.dirname(__file__), "data", "game_rosters.json")
  try:
    with open(path, "r", encoding="utf-8") as handle:
      raw = json.load(handle)
  except (OSError, ValueError, TypeError):
    raw = {}
  games = raw.get("games", {}) if isinstance(raw, dict) else {}
  result = {}
  for game_code, data in games.items():
    if not isinstance(data, dict):
      continue
    result[str(game_code).upper()] = {
        "version": str(data.get("version") or ""),
        "characters": [str(name).strip() for name in data.get("characters", []) if str(name).strip()],
        "armaments": [str(name).strip() for name in data.get("armaments", []) if str(name).strip()],
        "roster_source": str(data.get("roster_source") or ""),
        "patch_source": str(data.get("patch_source") or ""),
    }
  if "AE" not in result:
    result["AE"] = {
        "version": "1.7",
        "characters": list(ENDFIELD_OPERATOR_ROSTER_V17),
        "armaments": ["Star of Tomorrow"],
    }
  return result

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
        ["Scholar Lost in Erudition", "Izumo Gensei and Takama Divine Realm"],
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
        ["The Unreachable Side", "Flame of Blood, Blaze My Path"],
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
        ["But the Battle Isn't Over", "Past and Future"],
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
        ["I Am As You Behold", "A Thankless Coronation", "Thus Burns the Dawn", "Gate of Babylon"],
        ["Scholar Lost in Erudition", "Cosmic Life Sciences Institute", "City of Converging Stars", "Izumo Gensei and Takama Divine Realm"],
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
        ["Night on the Milky Way", "Before Dawn"],
        ["The Ashblazing Grand Duke", "Sigonia, the Unclaimed Desolation"],
        (
            "Astral Express navigator who calls down orbital laser barrages"
            " whenever enemies suffer Weakness Break."
        ),
    ),
    "himekonova": (
        "Himeko • Nova",
        ["A Star That Lights the Night", "Into the Unreachable Veil"],
        ["As Navigator Isee Sees It", "Fallen Star Anchorage", "The Wondrous BananAmusement Park"],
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
        ["I Shall Be My Own Sword", "On the Fall of an Aeon"],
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
        ["Patience Is All You Need", "Why Does the Ocean Sing"],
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
        ["Reforged in Hellfire", "Lies Dance on the Breeze", "Before the Tutorial Mission Starts", "Resolution Shines As Pearls of Sweat", "Holiday Thermae Escapade"],
        ["Divine-Querying Master Smith", "Sprightly Vonwacq", "Bone Collection's Serene Demesne"],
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
        ["World-Remaking Deliverer", "Amphoreus, The Eternal Land"],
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
        ["World-Remaking Deliverer", "Amphoreus, The Eternal Land"],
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
        ["A Thankless Coronation", "On the Fall of an Aeon", "Thus Burns the Dawn", "Excalibur's Radiance"],
        ["Wavestrider Captain", "Cosmic Life Sciences Institute", "Izumo Gensei and Takama Divine Realm", "Inert Salsotto"],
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
        ["Incessant Rain", "Before the Tutorial Mission Starts"],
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
        ["Welcome to the Cosmic City", "Today's Good Luck", "Mushy Shroomy's Adventures", "A Little Getaway", "Admin Overflow Override"],
        ["Ever-Glorious Magical Girl", "Diviner of Distant Reach", "Punklorde Stage Zero", "Admin Overflow Override"],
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
        ["Summer Rides the Surf", "Today's Good Luck", "Welcome to the Cosmic City", "Until the Flowers Bloom Again", "A Little Getaway", "Mushy Shroomy's Adventures", "Tidebreaker Wager"],
        ["Ever-Glorious Magical Girl", "Punklorde Stage Zero"],
        (
            "Sun-drenched coastal Preservation variant fortifying allies with"
            " layered wager shields and counter-attacks."
        ),
    ),
    "yaoguang": (
        "Yaoguang",
        ["Seer's Jade Ledger", "When She Decided to See"],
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


# Character-first English introductions; gameplay summaries are retained separately.
CHARACTER_DESCRIPTIONS = {
    "acheron": "A wandering swordswoman who cuts through the silence between worlds, carrying memories that refuse to fade.",
    "aglaea": "An elegant Chrysos Heir whose golden threads bind duty, beauty, and the fate of Amphoreus.",
    "aha": "The ever-grinning Aeon of Elation, finding cosmic delight in surprises, absurdity, and the punchline no one sees coming.",
    "anaxa": "A brilliant and uncompromising scholar who challenges accepted truths in pursuit of knowledge beyond convention.",
    "archer": "A steadfast hero from another world, driven by an unshakable ideal to protect others even at great personal cost.",
    "argenti": "A devoted Knight of Beauty whose sincere admiration for beauty inspires him to defend it wherever he travels.",
    "ashveil": "A sharp-minded Lightning hunter whose cool confidence hides a ruthless instinct for turning every opening into an advantage.",
    "aventurine": "A dazzling IPC strategist who wagers against impossible odds, masking a deeply guarded past behind an effortless smile.",
    "blackswan": "A graceful Memokeeper who gathers the secrets of memory, reading the past as carefully as others read a book.",
    "blade": "A haunted swordsman who walks toward death with quiet resolve, bound to an immortal past he cannot escape.",
    "boothill": "A brash cyborg cowboy with a sharp tongue, a personal code, and a relentless pursuit of justice.",
    "bronya": "A disciplined and compassionate leader who shoulders the hopes of Belobog while striving to build a better future.",
    "castorice": "A solemn Chrysos Heir who walks beside death, bearing a fragile tenderness beneath her otherworldly calm.",
    "cerydra": "A formidable ruler whose ambition and resolve shape the course of nations, never content to leave destiny to chance.",
    "cipher": "A sly and elusive trickster who thrives on secrets, misdirection, and staying several steps ahead of everyone else.",
    "cyrene": "A mysterious presence whose gentle warmth carries echoes of distant memories and a fate intertwined with Amphoreus.",
    "danhengil": "The awakened Vidyadhara form of Dan Heng, a reserved guardian forced to confront the legacy of a life that was never truly his.",
    "danhengpt": "A quiet and watchful wanderer who values distance and self-control, yet never turns away from those who need protection.",
    "elation": "An embodiment of the path of Elation, where laughter, unpredictability, and the joy of the unexpected defy every rule.",
    "evernight": "A mysterious figure wrapped in the hush of remembrance, carrying the weight of forgotten hours and an uncertain destiny.",
    "feixiao": "The bold and forthright Merlin's Claw, a peerless warrior whose fierce spirit refuses to yield even to her own fate.",
    "firefly": "A gentle yet resolute girl who fights for the chance to choose her own future beyond the armor of SAM.",
    "fugue": "A survivor who reclaimed her identity after losing everything, now moving forward with quiet strength and hard-won hope.",
    "fuxuan": "The confident Master Diviner of the Luofu, whose foresight and unwavering logic guide her through impossible decisions.",
    "gilamesh": "A proud and formidable warrior whose immense strength is matched by an unyielding sense of honor.",
    "harmony": "A manifestation of the Harmony, embodying the power of unity, shared purpose, and voices moving as one.",
    "himeko": "A brilliant and adventurous navigator who repaired an old star rail and now guides the Astral Express toward the unknown.",
    "himekonova": "A renewed expression of Himeko's pioneering spirit, carrying the same curiosity that drives her toward distant horizons.",
    "huohuo": "A timid young Foxian whose courage grows each time she faces the spirits and fears that follow her.",
    "hyacine": "A warm-hearted healer whose kindness brings comfort to others, even when the burden of caring weighs heavily on her.",
    "hysilens": "A poised Chrysos Heir whose connection to the tides carries both the calm of the sea and the force of its depths.",
    "jade": "An elegant and calculating Stoneheart who understands the value of every desire and never makes an investment without a plan.",
    "jiaoqiu-hsr": "A smiling Foxian healer and counselor whose culinary remedies conceal a keen mind and a talent for subtle schemes.",
    "jingliu": "A legendary swordswoman whose cold discipline and fractured memories are all that remain of a once-glorious past.",
    "jingyuan": "The relaxed yet perceptive general of the Luofu, whose strategic patience conceals the mind of a master tactician.",
    "kafka": "A composed and enigmatic Stellaron Hunter who treats danger like a performance and speaks as though fate is already written.",
    "lingsha": "A perceptive Vidyadhara healer whose refined manner and keen senses help her uncover what others overlook.",
    "luocha": "A courteous traveling merchant carrying a mysterious coffin, whose healing skill and hidden purpose invite more questions than answers.",
    "mblade": "A battle-worn swordsman shaped by centuries of suffering, whose quiet menace reflects a past he cannot leave behind.",
    "mydei": "A fierce Chrysos Heir who embraces hardship without hesitation, driven by the will to reclaim what was lost.",
    "pearl": "An analytical and refined Stoneheart who seeks beauty in the remnants of civilization while guarding the principles she represents.",
    "phainon": "A resolute Chrysos Heir who bears an immense burden and presses onward, determined to forge a future from a broken fate.",
    "rappa": "A self-proclaimed ninja whose vivid imagination turns every mission into an epic tale of discipline, style, and justice.",
    "remembrance": "A presence devoted to preserving what time would erase, where every memory becomes a thread connecting past and future.",
    "rin": "A determined young hero whose courage and loyalty shine brightest when those around her are in danger.",
    "robin": "A celebrated Halovian singer whose gentle voice seeks to unite distant hearts through the power of music.",
    "robinsummer": "A free-spirited new chapter for Robin, following the echoes of memory toward fresh inspiration and a melody of her own.",
    "ruanmei": "An elegant and quietly driven Genius Society scholar whose fascination with life pushes the boundaries of creation.",
    "saber": "A noble knight guided by an unwavering ideal of kingship, whose strength is inseparable from her sense of duty.",
    "seele": "A fearless Wildfire fighter from the Underworld, quick to act and fiercely protective of those left behind.",
    "silverwolf": "A playful master hacker who treats reality like a game system and every obstacle like code waiting to be rewritten.",
    "sparkle": "A mischievous Masked Fool who delights in performance, deception, and turning the world into her personal stage.",
    "sparxie": "A flamboyant performer who thrives on spectacle, mischief, and the thrill of keeping everyone guessing.",
    "sunday": "A dignified idealist whose desire to create a peaceful world leads him to question the cost of control and salvation.",
    "sw999": "A legendary evolution of the galaxy's most playful hacker, treating even the impossible as another challenge to clear.",
    "theherta": "A brilliant and unapologetically eccentric Genius Society member who pursues only the mysteries worthy of her attention.",
    "tribbie": "A lively Chrysos Heir whose many facets carry a shared devotion to the people and fate of Amphoreus.",
    "waveflair": "A daring gambler who rides the crest of danger with a smile, turning shifting tides into his next calculated wager.",
    "yaoguang": "A bold and unconventional Seer Strategist who sees the threads of fate yet still dares to challenge their direction.",
    "yunli": "A spirited sword hunter raised among the Xianzhou, whose blunt honesty and love of blades are matched by a strong sense of justice.",
    "zhongli": "A composed and knowledgeable consultant whose calm wisdom conceals the memories of an ancient Geo Archon.",
    "furina": "A theatrical former Hydro Archon whose flair for the stage masks years of sacrifice, loneliness, and hard-won courage.",
    "neuvillette": "The reserved Chief Justice of Fontaine, whose measured judgment is tempered by a deepening understanding of human emotion.",
    "arlecchino": "The formidable Knave of the Fatui, a calculating protector whose care for her House is as severe as her methods.",
    "mavuika": "A fearless leader whose warmth and conviction inspire her people to face even the darkest trials together.",
    "miyabi": "The disciplined chief of Section 6, a master swordswoman whose cool precision is guided by an uncompromising sense of duty.",
    "camellya": "A capricious Bloom Bearer whose playful charm and dangerous impulses conceal an intense hunger for freedom.",
    "shorekeeper": "A quiet guardian of the Black Shores whose devotion to humanity is expressed through patience, sacrifice, and unwavering care.",
    "aino": "Aino is a curious young engineer from Nod-Krai whose inventions and practical ingenuity support her companions.",
    "albedo": "Albedo is the reclusive Chief Alchemist of the Knights of Favonius, pursuing the mysteries of life through patient research.",
    "alhaitham": "Alhaitham is the Akademiya's rational-minded Scribe, relying on sharp analysis and independence rather than convention.",
    "aloy": "Aloy is a skilled hunter from another world, driven by compassion and determination to protect people from looming threats.",
    "amber": "Amber is the Outrider of the Knights of Favonius, an energetic scout known for her optimism and dependable gliding skills.",
    "aratakiitto": "Arataki Itto is the boisterous leader of the Arataki Gang, an oni whose pride, loyalty, and love of competition define him.",
    "baizhu": "Baizhu is Bubu Pharmacy's physician, a gentle but enigmatic healer whose knowledge is tied to the serpent Changsheng.",
    "barbara": "Barbara is the deaconess of the Church of Favonius and Mondstadt's beloved idol, devoted to healing others through song.",
    "beidou": "Beidou is the fearless captain of the Crux Fleet, famed for defeating the great sea beast Haishan and leading by example.",
    "bennett": "Bennett is an Adventurers' Guild member whose terrible luck never extinguishes his optimism or desire to explore.",
    "candace": "Candace is the guardian of Aaru Village, protecting its people with calm resolve and an unwavering sense of hospitality.",
    "charlotte": "Charlotte is an energetic reporter for The Steambird, always pursuing the truth behind Fontaine's most intriguing stories.",
    "chasca": "Chasca is a skilled peacekeeper of the Flower-Feather Clan, shaped by conflict and committed to keeping Natlan united.",
    "chevreuse": "Chevreuse leads Fontaine's Special Security and Surveillance Patrol, enforcing the law with precision and justice.",
    "chiori": "Chiori is an acclaimed Inazuman fashion designer based in Fontaine, known for exacting standards and fearless creativity.",
    "chongyun": "Chongyun is a young Liyue exorcist whose immense positive energy makes his spirit-purging work unusually complicated.",
    "citlali": "Citlali is an ancient shaman of the Masters of the Night-Wind, whose guarded nature hides deep care for her people.",
    "clorinde": "Clorinde is Fontaine's renowned Champion Duelist, carrying out formal duels with composure, skill, and a strict code.",
    "collei": "Collei is a trainee forest ranger in Sumeru, gradually building confidence while overcoming the painful legacy of her past.",
    "columbina": "Columbina is the mysterious Third of the Fatui Harbingers, an unsettling figure whose true nature remains guarded.",
    "cyno": "Cyno is the General Mahamatra of the Akademiya, an uncompromising enforcer who investigates misconduct without favoritism.",
    "dehya": "Dehya is a respected Eremite mercenary known as the Flame-Mane, guided by loyalty and a strong personal honor code.",
    "diluc": "Diluc is the owner of the Dawn Winery and a secret protector of Mondstadt who acts beyond the Knights' reach.",
    "diona": "Diona is a Cat's Tail bartender who despises alcohol and wishes to ruin Mondstadt's wine industry despite her talent.",
    "dori": "Dori is a resourceful Sumeru merchant whose business instincts can obtain almost anything—for the right price.",
    "durin": "Durin is a gentle dragon connected to ancient alchemical mysteries, seeking a place in a world that fears his origins.",
    "emilie": "Emilie is a celebrated Fontaine perfumer whose refined craft is supported by a keen eye for detail and forensic insight.",
    "escoffier": "Escoffier is a celebrated Fontaine chef whose uncompromising culinary standards are matched by technical mastery.",
    "eula": "Eula is the Spindrift Knight, a Lawrence Clan descendant who fights to define her own legacy.",
    "faruzan": "Faruzan is a distinguished Haravatat scholar whose century-old knowledge of ancient mechanisms comes with a direct personality.",
    "fischl": "Fischl is an eccentric Adventurers' Guild investigator who styles herself a princess of another world, accompanied by Oz.",
    "freminet": "Freminet is a reserved Fontaine diver who finds comfort beneath the sea, away from the expectations of the surface.",
    "gaming": "Gaming is a Wushou dancer from Liyue who pursues his passion with fearless enthusiasm and a strong sense of family.",
    "ganyu": "Ganyu is the half-qilin secretary of the Liyue Qixing, balancing adeptal heritage with lifelong dedication to her duties.",
    "gorou": "Gorou is the loyal general of Watatsumi Island's forces, admired for courage and attentive leadership.",
    "hutao": "Hu Tao is the 77th Director of the Wangsheng Funeral Parlor, treating the boundary between life and death with playful seriousness.",
    "iansan": "Iansan is a renowned Natlan fitness coach whose discipline, strength, and commitment inspire those around her.",
    "ifa": "Ifa is a saurian veterinarian from Natlan, combining practical medical knowledge with a relaxed and caring nature.",
    "illuga": "Illuga is a young Lightkeeper whose duties place him on the front line against dangers threatening Nod-Krai.",
    "ineffa": "Ineffa is an advanced mechanical companion whose artificial nature is balanced by a developing sense of individuality.",
    "jahoda": "Jahoda is a resourceful courier and adventurer from Nod-Krai, relying on quick thinking to navigate uncertain situations.",
    "jean": "Jean is the Acting Grand Master of the Knights of Favonius, carrying Mondstadt's responsibilities with tireless dedication.",
    "kachina": "Kachina is a young warrior of the Nanatzcayan whose perseverance lets her face challenges beyond her years.",
    "kaedeharakazuha": "Kaedehara Kazuha is a wandering samurai whose poetic sensitivity and mastery of wind guide his travels.",
    "kaeya": "Kaeya is the Cavalry Captain of the Knights of Favonius, a charismatic strategist whose hidden past complicates his loyalties.",
    "kamisatoayaka": "Kamisato Ayaka is the Yashiro Commission's Shirasagi Himegimi, admired for grace, compassion, and duty.",
    "kamisatoayato": "Kamisato Ayato is head of the Kamisato Clan and Yashiro Commissioner, managing Inazuma's politics through careful strategy.",
    "kaveh": "Kaveh is a renowned Sumeru architect whose artistic ideals and empathy often place him at odds with practical concerns.",
    "keqing": "Keqing is the Yuheng of the Liyue Qixing, determined to shape humanity's future through action rather than reliance on gods.",
    "kinich": "Kinich is a skilled Huitztlan saurian hunter who accepts dangerous commissions alongside the enigmatic Ajaw.",
    "kirara": "Kirara is a nekomata courier for Komaniya Express, taking pride in delivering every package safely and on time.",
    "klee": "Klee is an energetic young Knight of Favonius whose love of explosives regularly turns Mondstadt's quiet days into adventures.",
    "kujousara": "Kujou Sara is the tengu general of the Tenryou Commission, a disciplined warrior devoted to the Shogun.",
    "kukishinobu": "Kuki Shinobu is the capable Arataki Gang deputy, using legal training and practical skills to keep its antics under control.",
    "lanyan": "Lan Yan is a skilled artisan from Chenyu Vale, whose craft and calm determination reflect the traditions of her home.",
    "lauma": "Lauma is a priestess of the Frostmoon Scions, closely connected to ancient lunar rites and Nod-Krai's spiritual traditions.",
    "layla": "Layla is a sleep-deprived Rtawahist student whose remarkable astrological calculations contrast with constant exhaustion.",
    "linnea": "Linnea is a knowledgeable naturalist whose research and observations help illuminate the living world around her.",
    "lisaminci": "Lisa Minci is the Knights of Favonius Librarian, a brilliant mage who prefers a relaxed life despite her formidable education.",
    "lynette": "Lynette is a quiet magician's assistant from the House of the Hearth, whose reserved demeanor conceals sharp observation.",
    "lyney": "Lyney is Fontaine's celebrated magician, captivating audiences while protecting the secrets of his family.",
    "mika": "Mika is a surveyor and cartographer of the Knights of Favonius, valued for careful fieldwork and a considerate nature.",
    "monamegistus": "Mona Megistus is an astrologist of exceptional talent who studies the stars with strict discipline despite chronic lack of Mora.",
    "mualani": "Mualani is a cheerful guide and champion surfer of the People of the Springs, welcoming visitors with infectious enthusiasm.",
    "nahida": "Nahida is the Dendro Archon and guardian of Sumeru, whose curiosity and compassion grew into profound understanding.",
    "navia": "Navia is president of the Spina di Rosula, a warm-hearted leader determined to protect Fontaine and honor her family's legacy.",
    "nilou": "Nilou is the star performer of the Zubayr Theater, using dance to bring joy and defend the value of art in Sumeru.",
    "ningguang": "Ningguang is the Tianquan of the Liyue Qixing, a formidable businesswoman whose foresight shapes the harbor's future.",
    "noelle": "Noelle is an earnest maid of the Knights of Favonius, tirelessly helping others while training to become a knight.",
    "ororon": "Ororon is a member of the Masters of the Night-Wind whose unusual outlook and connection to the night kingdom shape his choices.",
    "qiqi": "Qiqi is a zombie herbalist apprentice at Bubu Pharmacy, whose quiet routine is shaped by memory loss and an adeptal past.",
    "raidenshogun": "Raiden Shogun is Inazuma's ruler, an eternal warrior whose pursuit of unchanging eternity is challenged by her people's lives.",
    "razor": "Razor is a boy raised by wolves in Wolvendom, learning human society while remaining deeply connected to the wild.",
    "rosaria": "Rosaria is a nun of the Church of Favonius who protects Mondstadt through suspicion and decisive action.",
    "sandrone": "Sandrone is the mysterious Marionette, one of the Fatui Harbingers, whose mechanical research and motives remain obscure.",
    "sangonomiyakokomi": "Sangonomiya Kokomi is Watatsumi Island's Divine Priestess, a thoughtful strategist responsible for guiding her people.",
    "sayu": "Sayu is a tiny ninja of the Shuumatsuban who hopes to grow taller by sleeping, though missions rarely let her rest.",
    "sethos": "Sethos is heir to the Temple of Silence, a skilled archer whose easygoing manner hides serious responsibilities.",
    "shenhe": "Shenhe is an adepti-trained human from Liyue whose extraordinary strength is tempered by a gradual return to human connection.",
    "shikanoinheizou": "Shikanoin Heizou is a sharp-witted Tenryou Commission detective who solves cases through intuition and unconventional reasoning.",
    "sigewinne": "Sigewinne is head nurse of the Fortress of Meropide, a Melusine whose kindness and medical expertise support its residents.",
    "skirk": "Skirk is a formidable warrior from the Abyss, trained by Surtalogi and connected to forces beyond ordinary Teyvat.",
    "sucrose": "Sucrose is an alchemist of the Knights of Favonius, fascinated by bio-alchemy and the hidden possibilities of life.",
    "tartaglia": "Tartaglia, also known as Childe, is the Eleventh Fatui Harbinger, a battle-loving warrior whose loyalty to family is sincere.",
    "thoma": "Thoma is the Kamisato Clan's trusted housekeeper, a friendly fixer who builds bridges between Inazuma's people.",
    "tighnari": "Tighnari is the Forest Watcher of Avidya Forest, a knowledgeable botanist who protects the rainforest and teaches others.",
    "varesa": "Varesa is a powerful and cheerful warrior of Natlan whose love of food is matched by her athletic strength.",
    "varka": "Varka is the Grand Master of the Knights of Favonius, a legendary knight whose expedition keeps him far from Mondstadt.",
    "wanderer": "The Wanderer is a former Fatui Harbinger who abandoned his old identities and now seeks meaning beyond his written fate.",
    "wriothesley": "Wriothesley is administrator of the Fortress of Meropide, a pragmatic leader who maintains order beneath Fontaine.",
    "xiangling": "Xiangling is the adventurous chef of Wanmin Restaurant, always experimenting with ingredients and unusual culinary ideas.",
    "xianyun": "Xianyun, also known as Cloud Retainer, is an adeptus whose inventive genius and affection for her disciples shape her life.",
    "xilonen": "Xilonen is a master Natlan engraver whose technical skill and cool confidence make her an indispensable artisan.",
    "xingqiu": "Xingqiu is the second son of the Feiyun Commerce Guild, a devoted reader and martial artist guided by chivalric ideals.",
    "xinyan": "Xinyan is a rock musician from Liyue who challenges convention with loud performances and belief in her art.",
    "yaemiko": "Yae Miko is the Guuji of the Grand Narukami Shrine, a cunning kitsune whose wit and influence extend across Inazuma.",
    "yanfei": "Yanfei is a legal adviser in Liyue, a half-illuminated beast whose expertise resolves disputes through clear contracts.",
    "yaoyao": "Yaoyao is an attentive young disciple of the adepti, known for kindness and an instinct to care for everyone around her.",
    "yelan": "Yelan is a mysterious intelligence operative who works beyond Liyue's government, gathering secrets with precision.",
    "yoimiya": "Yoimiya is the Queen of the Summer Festival in Inazuma, a fireworks maker whose warmth brings people together.",
    "yumemizukimizuki": "Yumemizuki Mizuki is a clinical psychologist and inn owner, combining professional insight with gentle hospitality.",
    "yunjin": "Yun Jin is the celebrated director and star performer of the Yun-Han Opera Troupe, preserving Liyue's theatrical traditions.",
    "zibai": "Zibai is a figure tied to Liyue's ancient lunar history, connecting current events with forgotten legends.",
    "flins": "Flins is a mysterious figure from Nod-Krai whose duties and history are tied to the region's conflict with the Wild Hunt.",
    "aalto": "Aalto is a witty Information Broker and Black Shores member, trading in secrets while keeping his own motives hidden.",
    "baizhi": "Baizhi is a Huaxu Academy researcher whose calm intellect and bond with her Remnant Creature You'tan guide her work.",
    "calcharo": "Calcharo is the ruthless leader of the Ghost Hounds, a mercenary organization that accepts dangerous contracts.",
    "carlotta": "Carlotta is the refined eldest daughter of the Montelli family, balancing artistic taste with formidable resolve.",
    "ciaccona": "Ciaccona is a wandering musician whose melodies connect her to the people and mysteries of Rinascita.",
    "galbrena": "Galbrena is a formidable Resonator whose story is intertwined with the dangers and secrets surrounding the Black Shores.",
    "jianxin": "Jianxin is a Taoist martial artist raised in the wilderness, pursuing spiritual understanding through disciplined practice.",
    "lingyang": "Lingyang is a young liondance performer from Jinzhou whose sincerity and enthusiasm help him connect with others.",
    "mortefi": "Mortefi is a Huaxu Academy researcher, a brilliant but short-tempered scholar specializing in Tacetite weaponry.",
    "qiuyuan": "Qiuyuan is a wandering swordsman whose measured demeanor and martial discipline reflect a life shaped by the blade.",
    "roccia": "Roccia is a theatrical member of the Fool's Troupe, using illusion and playful misdirection to support her companions.",
    "sigrika": "Sigrika is a Resonator whose path is connected to the newer chapters of Solaris-3 and its regional conflicts.",
    "taoqi": "Taoqi directs the Ministry of Development's border defense division, preferring calm administration to unnecessary conflict.",
    "xiangliyao": "Xiangli Yao is a brilliant Huaxu Academy researcher whose mastery of electromagnetism makes him a formidable fighter.",
    "yuanwu": "Yuanwu owns a boxing gym in Jinzhou, a disciplined martial artist who values steady training and honest strength.",
    "zhezhi": "Zhezhi is a shy commission painter whose artistic sensitivity allows her to bring imagined scenes to life.",
    "aemeath": "Aemeath is a Resonator connected to the latest Solaris-3 story developments; her role should be read in the current main quest.",
    "augusta": "Augusta is a commanding figure of Septimont whose leadership and martial power shape the city's struggle for its future.",
    "brant": "Brant is the charismatic captain of the Troupe of Fools, leading his crew with theatrical flair and genuine loyalty.",
    "buling": "Buling is a character from the newer Solaris-3 roster whose personal history is best understood through her in-game story.",
    "cantarella": "Cantarella heads the Fisalia family in Ragunna, wielding influence through elegance, secrets, and calculated decisions.",
    "cartethyia": "Cartethyia is a legendary figure of Rinascita whose identity and fate are central to the region's struggle against the Lament.",
    "changli": "Changli is the counselor of Jinzhou's magistrate, a brilliant strategist who uses foresight and patience to guide events.",
    "chisa": "Chisa is a Resonator whose abilities and personal journey are tied to the evolving story of Solaris-3.",
    "chixia": "Chixia is an energetic Jinzhou Patroller who approaches every mission with enthusiasm and a strong desire to protect her home.",
    "danjin": "Danjin is a wandering sword-wielding Resonator whose pursuit of justice is driven by intense conviction.",
    "encore": "Encore is a cheerful Black Shores member who travels with her Woolies, blending imagination with powerful Resonance.",
    "iuno": "Iuno is a mysterious figure associated with Rinascita's unfolding events, connecting personal conviction with regional fate.",
    "jinhsi": "Jinhsi is the Magistrate of Jinzhou, chosen by Sentinel Jué and entrusted with guiding the city through the Lament.",
    "jiyan": "Jiyan is the steadfast General of the Midnight Rangers, leading Jinzhou's defense with strategic skill and personal resolve.",
    "lumi": "Lumi is a courier for Lollo Logistics, known for her upbeat attitude and determination to complete every delivery.",
    "lupa": "Lupa is a fierce gladiator from Septimont whose competitive spirit and loyalty drive her through the city's trials.",
    "lynae": "Lynae is a Resonator whose journey belongs to the latest chapters of Solaris-3 and its expanding cast.",
    "mornye": "Mornye is a character from the newer Solaris-3 roster whose research and story connections are established in her in-game archive.",
    "phoebe": "Phoebe is a devoted member of the Order of the Deep, whose faith and inner doubts shape her role in Rinascita.",
    "phrolova": "Phrolova is a dangerous figure tied to the Fractsidus and the Lament, placing her among Solaris-3's major antagonists.",
    "rover": "Rover is the amnesiac protagonist of Wuthering Waves, awakening in a changed world and searching for the truth behind their identity.",
    "sanhua": "Sanhua is Jinhsi's trusted aide, a taciturn Resonator whose ability to perceive soundless frequencies shapes her outlook.",
    "verina": "Verina is a gentle botanist and former Pioneer Association member whose affinity with plants reflects her nurturing nature.",
    "yangyang": "Yangyang is a calm Jinzhou scout who guides Rover through the unfamiliar world with empathy and dependable judgment.",
    "yinlin": "Yinlin is a former Jinzhou Patroller and skilled investigator who manipulates puppet strings while pursuing threats from the shadows.",
    "youhu": "Youhu is an antiques appraiser whose cheerful curiosity and unusual insight uncover stories hidden in old objects.",
    "zani": "Zani is a disciplined Averardo Bank security officer in Septimont, balancing professional duty with personal conviction.",
    "alexandrinasebastiane": "Alexandrina (Rina) is the elegant head maid of Victoria Housekeeping, whose calm professionalism conceals a supernatural nature.",
    "alicethymefield": "Alice Thymefield is a member of the Spook Shack, bringing curiosity and an unconventional outlook to New Eridu's strange cases.",
    "anbydemara": "Anby Demara is a composed Cunning Hares member, known for precise combat skills and fascination with action films.",
    "antonivanov": "Anton Ivanov is a high-energy Belobog Industries officer whose confidence and loyalty power through difficult jobs.",
    "aria": "Aria is an enigmatic performer connected to New Eridu's music scene and its emerging talents.",
    "asabaharumasa": "Asaba Harumasa is a laid-back Section 6 member whose sharp instincts and hidden burdens contrast with his casual manner.",
    "astrayao": "Astra Yao is a celebrated singer whose public warmth and artistic influence make her a major figure in New Eridu.",
    "banyue": "Banyue is a martial artist whose discipline and unusual strength connect him to the traditions of Yunkui Summit.",
    "benbigger": "Ben Bigger is Belobog Industries' dependable finance officer, a gentle bear whose imposing strength protects his coworkers.",
    "billykid": "Billy Kid is a cyborg Cunning Hares member, an enthusiastic action-hero fan who fights with theatrical flair.",
    "burnicewhite": "Burnice White is the Sons of Calydon's eccentric bartender and pyrotechnics enthusiast, turning danger into a party.",
    "caesar": "Caesar King leads the Sons of Calydon, a bold biker chief whose sense of responsibility guides her crew.",
    "cissia": "Cissia is a newer New Eridu Agent; use her official Agent story as the authority for personal background.",
    "corinwickes": "Corin Wickes is a timid Victoria Housekeeping maid whose enormous strength contrasts with her nervous manner.",
    "dialyn": "Dialyn is a newer New Eridu Agent whose role is tied to the city's evolving factions and conflicts.",
    "ellenjoe": "Ellen Joe is a Victoria Housekeeping maid who would rather relax than work, despite being a formidable shark Thiren fighter.",
    "evelynchevalier": "Evelyn Chevalier is Astra Yao's trusted manager and bodyguard, combining meticulous planning with decisive combat skill.",
    "gracehoward": "Grace Howard is Belobog Industries' eccentric engineer, fascinated by machines and treating robots with unusual affection.",
    "hoshimimiyabi": "Hoshimi Miyabi is chief of Section 6 and heir to the Hoshimi family, a disciplined swordswoman carrying a heavy legacy.",
    "hugovlad": "Hugo Vlad is a refined vampire-like figure whose history and rivalry are tied to the darker side of New Eridu.",
    "janedoe": "Jane Doe is an undercover criminal investigator whose agility and talent for deception make her an exceptional operative.",
    "jufufu": "Ju Fufu is a lively Yunkui Summit disciple whose playful manner accompanies serious martial training.",
    "koledabelobog": "Koleda Belobog is the young president of Belobog Industries, determined to prove herself while carrying her father's legacy.",
    "komanomanato": "Komano Manato is a Spook Shack member whose earnest nature draws him into New Eridu's supernatural affairs.",
    "lighter": "Lighter is the champion of the Sons of Calydon, a veteran boxer whose quiet confidence conceals a protective streak.",
    "luciaelowen": "Lucia Elowen is a newer New Eridu Agent whose personal story is tied to the city's latest developments.",
    "lucianademontefio": "Luciana de Montefio, known as Lucy, is a spirited Sons of Calydon member who commands her boar companions.",
    "nangongyu": "Nangong Yu is a performer associated with New Eridu's emerging talents, balancing stage presence with a deeper story.",
    "nekomiyamana": "Nekomiya Mana, or Nekomata, is a nimble Cunning Hares member whose playful mischief hides a sharp survival instinct.",
    "nicoledemara": "Nicole Demara founded the Cunning Hares, a clever negotiator whose schemes are often complicated by debt.",
    "orphiemagnusson": "Orphie Magnusson is an Obol Squad member whose resolve and combat expertise support the Defense Force's missions.",
    "panyinhu": "Pan Yinhu is a martial artist and chef connected to Yunkui Summit, blending culinary skill with traditional discipline.",
    "piperwheel": "Piper Wheel is a veteran trucker of the Sons of Calydon, whose relaxed demeanor hides surprising strength and experience.",
    "promeia": "Promeia is a member of the Krampus Compliance Authority, enforcing corporate regulations with a distinctive sense of judgment.",
    "pulchrafellini": "Pulchra Fellini is a cunning feline mercenary whose pragmatism and shifting loyalties make her a dangerous opponent.",
    "qingyi": "Qingyi is a Public Security officer whose mechanical origins and relaxed personality make her an unconventional investigator.",
    "remielledan": "Remielle Dan is a newer New Eridu Agent whose story is linked to the city's latest faction developments.",
    "seed": "Seed is an Agent from the expanding New Eridu cast whose background is established in her official story introduction.",
    "soldier0anby": "Soldier 0 - Anby is a mysterious operative whose past and combat training connect her to classified Defense Force work.",
    "soldier11": "Soldier 11 is an elite Obol Squad operative who follows orders with unwavering discipline while concealing personal feelings.",
    "soukaku": "Soukaku is a cheerful Section 6 member whose enormous appetite and loyal nature accompany formidable combat strength.",
    "sunbringer": "Sunbringer is a legendary figure whose legacy is connected to the origins and hidden history of New Eridu.",
    "sunna": "Sunna is a newer Agent whose place in New Eridu's changing factions is established through her in-game story.",
    "trigger": "Trigger is a skilled Obol Squad sniper whose calm focus and battlefield awareness make her a reliable operative.",
    "tsukishiroyanagi": "Tsukishiro Yanagi is Section 6's deputy chief, a meticulous leader who balances strict discipline with care for her team.",
    "ukinamiyuzuha": "Ukinami Yuzuha is a resourceful Spook Shack member whose quick thinking helps navigate supernatural incidents.",
    "vivianbanshee": "Vivian Banshee is a Mockingbird operative, a graceful yet unsettling figure whose devotion shapes her actions.",
    "vonlycaon": "Von Lycaon is the impeccably mannered head of Victoria Housekeeping's field operations, combining loyalty with precise combat technique.",
    "yeshunguang": "Ye Shunguang is a Yunkui Summit disciple whose swordsmanship and spiritual journey place her at the center of newer stories.",
    "yidharimurphy": "Yidhari Murphy is a newer New Eridu Agent whose official Agent story provides the basis for her background.",
    "yixuan": "Yixuan is the master of Yunkui Summit, a formidable martial artist whose teachings shape the next generation.",
    "zhuyuan": "Zhu Yuan is captain of the Criminal Investigation Special Response Team, dedicated to law enforcement and public safety.",
    "barbarapegg": "Barbara Pegg is Mondstadt's deaconess and beloved idol, devoted to healing others through music and the restorative power of her Hydro Vision.",
    "dahlia": "Dahlia is a deacon of the Church of Favonius whose easy charm and resourcefulness support the church's work in Mondstadt.",
    "dilucragniv": "Diluc Ragnvindr is the owner of the Dawn Winery and a secret protector of Mondstadt who acts beyond the Knights' reach.",
    "dionakätzlein": "Diona Kätzlein is the Cat's Tail bartender who despises alcohol and wishes to ruin Mondstadt's wine industry despite her talent.",
    "eulalawrence": "Eula Lawrence is the Spindrift Knight, a Lawrence Clan descendant who fights to define her own legacy apart from her family's past.",
    "jeangunnhildr": "Jean Gunnhildr is the Acting Grand Master of the Knights of Favonius, carrying Mondstadt's responsibilities with tireless dedication.",
    "kaeya alberich": "Kaeya Alberich is the Cavalry Captain of the Knights of Favonius, a charismatic strategist whose hidden past complicates his loyalties.",
    "lohen": "Lohen is a knight associated with the Knights of Favonius, known for his experience and dependable presence in Mondstadt.",
    "lumine": "Lumine is one of the twin travelers separated from her sibling, exploring Teyvat while searching for answers about their lost journey.",
    "mitya": "Mitya is a figure recorded in the expanded Teyvat archive; consult current in-game story material before assigning further biography.",
    "nefer": "Nefer is a mysterious Sumeru figure whose ambitions and connections place her among the intriguing powers emerging in the region.",
    "nicole": "Nicole is an archive entry whose exact identity should be confirmed against the current in-game Teyvat record before adding further lore.",
    "odette": "Odette is an archive entry whose official identity is not sufficiently established; keep the description conservative pending verification.",
    "prune": "Prune is an archive entry whose identity is not sufficiently established in official character material; avoid speculative biography.",
    "valeriy": "Valeriy is an archive entry whose official identity requires confirmation; retain a conservative description until verified.",
    "venti": "Venti is Mondstadt's carefree bard who is secretly Barbatos, the Anemo Archon, valuing freedom above direct rule.",
    "vesna": "Vesna is a figure in the Nod-Krai archive whose role belongs to newer story developments; avoid assigning unverified details.",
    "vodyanitsa": "Vodyanitsa is an archive entry associated with Nod-Krai; its precise identity should be confirmed with official story material.",
    "alyosha": "Alyosha is an archive entry whose official character identity requires confirmation; avoid inventing biography beyond verified material.",
    "evan": "Evanescia is a mysterious figure whose path through the evolving cosmos is tied to the newest developments in the Trailblazer's journey.",
    "gilgamesh": "Gilgamesh is the legendary King of Heroes, whose overwhelming arsenal and royal pride define his appearance in the crossover roster.",
    "jiaoqiu": "Jiaoqiu is a Foxian healer and counselor of the Xianzhou Yaoqing, whose culinary remedies conceal a keen mind and subtle schemes.",
    "welt": "Welt Yang is a former Anti-Entropy sovereign who travels with the Astral Express, carrying the experience and resolve of another world.",
    "yanqing": "Yanqing is the gifted swordmaster lieutenant of the Xianzhou Luofu's Cloud Knights, devoted to perfecting his swordsmanship.",
    "aeonaha": "Aha is the Aeon of Elation, finding cosmic delight in absurdity, unpredictable events, and the punchline no one expects.",
    "denia": "Denia is a newer Resonator in the expanding Solaris-3 archive; use her in-game profile and story appearance as the source of truth.",
    "hiyuki": "Hiyuki is a Resonator from the newer Solaris-3 roster whose role is connected to the latest regional conflicts and alliances.",
    "hsin": "Hsin is an archive character whose official biography should be confirmed against the current Wuthering Waves story before adding specifics.",
    "jingran": "Jingran is a figure in the expanding Solaris-3 roster; keep her background grounded in her official profile and story appearances.",
    "lily": "Lily is an entry in the newer Solaris-3 roster; retain only details confirmed by her in-game profile and story.",
    "lucilla": "Lucilla is a character in the newer Solaris-3 roster whose background should be grounded in her official story introduction.",
    "lucy": "Lucy is a Resonator in the expanded Solaris-3 archive; consult her in-game introduction for confirmed affiliations and background.",
    "luukherssen": "Luuk Herssen is a figure connected to the newer Solaris-3 narrative, with his role best verified through official story records.",
    "qingxiao": "Qingxiao is a character recorded in the expanded Solaris-3 archive; avoid assigning unverified affiliations beyond official material.",
    "rebecca": "Rebecca is a newer Resonator whose story details should be taken from her in-game profile and current main-quest appearances.",
    "suisui": "Suisui is a character from the expanding Solaris-3 roster whose confirmed biography is found in her in-game introduction.",
    "suoming": "Suoming is a figure in the newer Solaris-3 archive; keep her description tied to verified story details rather than speculation.",
    "theshorekeeper": "The Shorekeeper is an ancient guardian of the Black Shores, devoted to protecting humanity and preserving its chance at a future.",
    "yangyangxuanling": "Yangyang's Xuanling entry is an alternate archive record; distinguish it from her standard profile and use the associated in-game story for details.",
    "pyrois": "Pyrois is an entry in the expanding New Eridu Agent archive; verify the official Agent profile before assigning further personal lore.",
    "sethlowell": "Seth Lowell is an earnest officer of the Criminal Investigation Special Response Team, committed to protecting the innocent.",
    "vesper": "Vesper is an entry in the newer New Eridu Agent archive; keep its biography limited to details confirmed by the in-game Agent record.",
    "zhao": "Zhao is a newer New Eridu Agent whose role and affiliations should be taken from the current in-game character archive.",
    "dilucragnvindr": "Diluc Ragnvindr is the owner of the Dawn Winery and a secret protector of Mondstadt who acts beyond the Knights' reach.",
    "dionaktzlein": "Diona Kätzlein is the Cat's Tail bartender who despises alcohol and wishes to ruin Mondstadt's wine industry despite her talent.",
    "kaeyaalberich": "Kaeya Alberich is the Cavalry Captain of the Knights of Favonius, a charismatic strategist whose hidden past complicates his loyalties.",
    "evanescia": "Evanescia is a mysterious figure whose path through the evolving cosmos is tied to the newest developments in the Trailblazer's journey.",
}


# Display-name aliases for character records whose artwork/catalog slug differs.
CHARACTER_DESCRIPTION_ALIASES = {
    "danhengimbibitorlunae": "danhengil",
    "danhengpermansorterrae": "danhengpt",
    "silverwolflv999": "sw999",
    "silverwolflevel999": "sw999",
    "robinsummeretto": "robinsummer",
    "aventurinewaveflair": "waveflair",
    "mortenaxblade": "mblade",
    "hoshimimiyabi": "miyabi",
    "ellenjoe": "ellen",
    "raidenshogun": "raiden",
    "weltyang": "welt",
    "aeonaha": "aha",
}


def get_character_description(name: str, *aliases: str) -> str:
    """Resolve curated character prose from display names, slugs, and aliases."""
    normalized_descriptions = {
        re.sub(r"[^a-z0-9]", "", str(key).casefold()): value
        for key, value in CHARACTER_DESCRIPTIONS.items()
    }
    for candidate in (name, *aliases):
        key = re.sub(r"[^a-z0-9]", "", str(candidate or "").casefold())
        if not key:
            continue
        description = normalized_descriptions.get(key)
        if description:
            return description
        alias_key = CHARACTER_DESCRIPTION_ALIASES.get(key)
        if alias_key:
            description = normalized_descriptions.get(
                re.sub(r"[^a-z0-9]", "", alias_key.casefold())
            )
            if description:
                return description
    return ""

CURIO_SETS = [
    # ==================== HSR ====================
    (
        "Pioneer Diver of Dead Waters",
        "HSR",
        "Mythic",
        "Boosts DMG against debuffed enemies and grants extra CRIT Rate/DMG.",
    ),
    (
        "Iron Cavalry Against the Scourge",
        "HSR",
        "Mythic",
        "Increases Break Effect and ignores enemy DEF on Break/Super Break DMG.",
    ),
    (
        "The Wondrous BananAmusement Park",
        "HSR",
        "Mythic",
        "Boosts CRIT DMG substantially when a summon or memosprite is active.",
    ),
    (
        "Scholar Lost in Erudition",
        "HSR",
        "Legendary",
        "Boosts Skill and Ultimate DMG with extra bonus after using Ultimate.",
    ),
    (
        "Poet of Mourning Collapse",
        "HSR",
        "Legendary",
        "Boosts Quantum DMG and grants up to 32% CRIT Rate at low SPD.",
    ),
    (
        "The Wind-Soaring Valorous",
        "HSR",
        "Legendary",
        "Increases ATK, CRIT DMG on Follow-up ATKs, and Ultimate DMG.",
    ),
    (
        "Izumo Gensei and Takama Divine Realm",
        "HSR",
        "Legendary",
        "Increases ATK and grants +12% CRIT Rate when paired with a same-Path ally.",
    ),
    (
        "Sacerdos' Relived Ordeal",
        "HSR",
        "Epic",
        "Boosts SPD and stacks CRIT DMG on an ally when using Skill/Ultimate.",
    ),
    (
        "Longevous Disciple",
        "HSR",
        "Epic",
        "Boosts Max HP and stacks CRIT Rate when taking damage or losing HP.",
    ),
    (
        "Punklorde Stage Zero",
        "HSR",
        "Epic",
        "Amplifies Elation and erratic high-voltage anomaly output.",
    ),
    (
        "Revelry by the Sea",
        "HSR",
        "Epic",
        "Boosts ATK and DoT damage when reaching high ATK thresholds.",
    ),
    (
        "Broken Keel",
        "HSR",
        "Rare",
        "Increases Effect RES and grants +10% team CRIT DMG at 30%+ Effect RES.",
    ),
    # ==================== GI ====================
    (
        "Emblem of Severed Fate",
        "GI",
        "Mythic",
        "Boosts Energy Recharge and Elemental Burst DMG up to 75% of ER.",
    ),
    (
        "Obsidian Codex",
        "GI",
        "Mythic",
        "Grants +40% CRIT Rate while consuming Nightsoul points in Natlan.",
    ),
    (
        "Golden Troupe",
        "GI",
        "Mythic",
        "Amplifies Elemental Skill DMG heavily, especially when off-field.",
    ),
    (
        "Marechaussee Hunter",
        "GI",
        "Mythic",
        "Increases Normal/Charged ATK DMG and grants up to 36% CRIT Rate on HP shifts.",
    ),
    (
        "Scroll of the Hero of Cinder City",
        "GI",
        "Mythic",
        "Grants team-wide Elemental DMG bonus and Energy upon triggering Nightsoul reactions.",
    ),
    (
        "Deepwood Memories",
        "GI",
        "Legendary",
        "Boosts Dendro DMG and shreds enemy Dendro RES by 30% on Skill or Burst hit.",
    ),
    (
        "Gilded Dreams",
        "GI",
        "Legendary",
        "Increases Elemental Mastery and grants scaling ATK% or EM based on party elements.",
    ),
    (
        "Viridescent Venerer",
        "GI",
        "Legendary",
        "Boosts Anemo DMG and shreds 40% Elemental RES of swirled elements.",
    ),
    (
        "Crimson Witch of Flames",
        "GI",
        "Legendary",
        "Enhances Vaporize/Melt reactions and stacks Pyro DMG Bonus on Elemental Skill.",
    ),
    (
        "Flower of Paradise Lost",
        "GI",
        "Legendary",
        "Dramatically increases Bloom, Hyperbloom, and Burgeon reaction damage.",
    ),
    (
        "Nighttime Whispers in the Echoing Woods",
        "GI",
        "Legendary",
        "Increases ATK and grants up to 50% Geo DMG Bonus under Crystallize shields.",
    ),
    (
        "Desert Pavilion Chronicle",
        "GI",
        "Legendary",
        "Boosts Anemo DMG, Attack SPD, and Normal/Charged/Plunging Attack DMG.",
    ),
    (
        "Shimenawa's Reminiscence",
        "GI",
        "Legendary",
        "Consumes 15 Energy on Skill cast to boost Normal/Charged/Plunging DMG by 50%.",
    ),
    (
        "Unfinished Reverie",
        "GI",
        "Legendary",
        "Increases ATK and ramps up DMG dealt by 50% when Burning enemies are nearby.",
    ),
    (
        "Long Night's Oath",
        "GI",
        "Legendary",
        "Boosts Plunging Attack DMG and stacks Radiance on Plunge/Charged/Skill hits.",
    ),
    (
        "Finale of the Deep Galleries",
        "GI",
        "Legendary",
        "Boosts Cryo DMG and enhances Normal Attack or Elemental Burst DMG at 0 Energy.",
    ),
    (
        "Fragment of Harmonic Whimsy",
        "GI",
        "Epic",
        "Boosts ATK and DMG dealt whenever Bond of Life value increases or decreases.",
    ),
    (
        "Blizzard Strayer",
        "GI",
        "Epic",
        "Grants up to +40% CRIT Rate against Cryo-affected or Frozen opponents.",
    ),
    (
        "Heart of Depth",
        "GI",
        "Epic",
        "Boosts Hydro DMG and increases Normal/Charged Attack DMG after Elemental Skill.",
    ),
    (
        "Pale Flame",
        "GI",
        "Epic",
        "Boosts Physical DMG and stacks ATK% on Elemental Skill hits.",
    ),
    (
        "Husk of Opulent Dreams",
        "GI",
        "Epic",
        "Stacks DEF% and Geo DMG Bonus while dealing Geo DMG or waiting off-field.",
    ),
    (
        "Ocean-Hued Clam",
        "GI",
        "Epic",
        "Records healing into a Sea-Dyed Foam bubble that detonates for AoE damage.",
    ),
    (
        "Song of Days Past",
        "GI",
        "Epic",
        "Converts party healing into a flat damage buff for the active character.",
    ),
    (
        "Vourukasha's Glow",
        "GI",
        "Epic",
        "Increases HP and boosts Elemental Skill and Burst DMG when taking damage.",
    ),
    (
        "Nymph's Dream",
        "GI",
        "Epic",
        "Grants stacked ATK% and Hydro DMG Bonus from Normal, Charged, and Skill hits.",
    ),
    (
        "Vermillion Hereafter",
        "GI",
        "Epic",
        "Increases ATK upon using Burst and stacks additional ATK as HP decreases.",
    ),
    (
        "Echoes of an Offering",
        "GI",
        "Epic",
        "Increases ATK and triggers Valley Rite procs to amplify Normal Attack DMG.",
    ),
    (
        "Thundering Fury",
        "GI",
        "Epic",
        "Boosts Electro DMG, Aggravate/Overloaded damage, and reduces Skill cooldown.",
    ),
    (
        "Noblesse Oblige",
        "GI",
        "Rare",
        "Increases Elemental Burst DMG and grants +20% team ATK after Burst.",
    ),
    (
        "Tenacity of the Millelith",
        "GI",
        "Rare",
        "Boosts HP and grants team-wide ATK and Shield Strength on Skill hits.",
    ),
    (
        "Archaic Petra",
        "GI",
        "Rare",
        "Boosts Geo DMG and grants +35% Elemental DMG to the Crystallize shard element.",
    ),
    (
        "Gladiator's Finale",
        "GI",
        "Rare",
        "Increases ATK by 18% and boosts Normal Attack DMG by 35% for melee weapons.",
    ),
    (
        "Wanderer's Troupe",
        "GI",
        "Rare",
        "Increases Elemental Mastery and boosts Charged Attack DMG for Bow/Catalyst users.",
    ),
    (
        "Bloodstained Chivalry",
        "GI",
        "Rare",
        "Boosts Physical DMG and removes Charged Attack Stamina cost after defeating foes.",
    ),
    (
        "Maiden Beloved",
        "GI",
        "Rare",
        "Increases Healing Effectiveness and boosts incoming healing for the whole party.",
    ),
    (
        "Instructor",
        "GI",
        "Uncommon",
        "Grants +120 Elemental Mastery to the entire party after triggering a reaction.",
    ),
    # ==================== WUWA ====================
    (
        "Havoc Eclipse",
        "WUWA",
        "Mythic",
        "Amplifies Havoc DMG up to 37.5% through Basic/Heavy stack buildup.",
    ),
    (
        "Empyrean Anthem",
        "WUWA",
        "Mythic",
        "Boosts Resonance Skill and coordinated attack damage for sub-DPS carries.",
    ),
    (
        "Frosty Resolve",
        "WUWA",
        "Mythic",
        "Enhances Glacio damage and Resonance Skill burst output.",
    ),
    (
        "Eternal Radiance",
        "WUWA",
        "Mythic",
        "Grants +20% CRIT Rate and +15% Spectro DMG when inflicting Spectro Frazzle.",
    ),
    (
        "Tidebreaking Courage",
        "WUWA",
        "Mythic",
        "Boosts Energy Regen and grants +30% All-Attribute DMG at 250%+ Energy Regen.",
    ),
    (
        "Molten Rift",
        "WUWA",
        "Legendary",
        "Increases Fusion DMG and boosts Fusion output after Resonance Liberation.",
    ),
    (
        "Void Thunder",
        "WUWA",
        "Legendary",
        "Increases Electro DMG and stacks Electro DMG on Heavy/Liberation hits.",
    ),
    (
        "Sierra Gale",
        "WUWA",
        "Legendary",
        "Increases Aero DMG and boosts Aero output after Intro Skill.",
    ),
    (
        "Celestial Light",
        "WUWA",
        "Legendary",
        "Increases Spectro DMG and boosts Spectro output after Intro Skill.",
    ),
    (
        "Freezing Frost",
        "WUWA",
        "Legendary",
        "Increases Glacio DMG and stacks additional Glacio DMG on Basic/Heavy hits.",
    ),
    (
        "Midnight Veil",
        "WUWA",
        "Legendary",
        "Boosts Havoc DMG and grants +15% Havoc DMG amplification to incoming Resonator.",
    ),
    (
        "Gusts of Welkin",
        "WUWA",
        "Legendary",
        "Boosts Aero DMG and grants team-wide Aero DMG Bonus upon inflicting Aero Erosion.",
    ),
    (
        "Windward Pilgrimage",
        "WUWA",
        "Legendary",
        "Grants +10% CRIT Rate and +30% Aero DMG when hitting Aero Erosion targets.",
    ),
    (
        "Flaming Clawprint",
        "WUWA",
        "Legendary",
        "Increases Fusion DMG and boosts Resonance Liberation and team Fusion output.",
    ),
    (
        "Moonlit Clouds",
        "WUWA",
        "Epic",
        "Boosts Energy Regen and increases next resonator's ATK by 22.5%.",
    ),
    (
        "Lingering Tunes",
        "WUWA",
        "Epic",
        "Boosts ATK% and scales additional ATK while remaining on-field.",
    ),
    (
        "Rejuvenating Glow",
        "WUWA",
        "Epic",
        "Increases Healing Bonus and boosts team ATK by 15% for 30s on heal.",
    ),
    (
        "Dream of the Lost",
        "WUWA",
        "Epic",
        "Boosts Echo Skill DMG and amplifies Havoc output at low Resonance Energy.",
    ),
    (
        "Crown of Valor",
        "WUWA",
        "Epic",
        "Stacks ATK% and CRIT DMG whenever gaining a Shield.",
    ),
    (
        "Law of Harmony",
        "WUWA",
        "Epic",
        "Grants Heavy Attack DMG Bonus and team-wide Echo Skill DMG amplification.",
    ),
    (
        "Flamewing's Shadow",
        "WUWA",
        "Epic",
        "Increases Echo Skill CRIT Rate and boosts Fusion DMG on Echo casts.",
    ),
    (
        "Thread of Severed Fate",
        "WUWA",
        "Epic",
        "Stacks ATK% and Resonance Liberation DMG when inflicting Havoc Bane.",
    ),
    (
        "Pact of Neonlight Leap",
        "WUWA",
        "Epic",
        "Increases Spectro DMG and boosts incoming Resonator's ATK via Tune Rupture.",
    ),
    (
        "Halo of Starry Radiance",
        "WUWA",
        "Epic",
        "Increases Healing Bonus and grants up to 25% team-wide ATK on healing.",
    ),
    (
        "Rite of Gilded Revelation",
        "WUWA",
        "Epic",
        "Increases Spectro DMG and stacks Basic Attack DMG Bonus.",
    ),
    (
        "Trailblazing Star",
        "WUWA",
        "Epic",
        "Increases Fusion DMG and grants +20% CRIT Rate after inflicting Fusion Burst.",
    ),
    (
        "Chromatic Foam",
        "WUWA",
        "Epic",
        "Increases Fusion DMG and transfers Fusion DMG Bonus to the next Resonator.",
    ),
    (
        "Sound of True Name",
        "WUWA",
        "Epic",
        "Boosts Aero DMG and enhances Echo Skill damage output.",
    ),
    (
        "Inferno Rider Sonata",
        "WUWA",
        "Rare",
        "Overlord Echo curio boosting Fusion DMG and Basic Attack speed.",
    ),
    (
        "Tempest Memphis Sonata",
        "WUWA",
        "Rare",
        "Overlord Echo curio enhancing Electro DMG and Heavy Attack burst.",
    ),
    (
        "Crownless Sonata",
        "WUWA",
        "Rare",
        "Overlord Echo curio amplifying Havoc DMG and Resonance Skill power.",
    ),
    (
        "Feilian Beringal Sonata",
        "WUWA",
        "Rare",
        "Overlord Echo curio boosting Aero DMG and Heavy Attack amplification.",
    ),
    (
        "Lampylumen Myriad Sonata",
        "WUWA",
        "Rare",
        "Overlord Echo curio boosting Glacio DMG and Resonance Skill damage.",
    ),
    (
        "Mourning Aix Sonata",
        "WUWA",
        "Rare",
        "Overlord Echo curio amplifying Spectro DMG and Resonance Liberation.",
    ),
    (
        "Bell-Borne Geochelone Sonata",
        "WUWA",
        "Rare",
        "Calamity Echo curio providing damage reduction and team DMG boost.",
    ),
    (
        "Dreamless Sonata",
        "WUWA",
        "Rare",
        "Calamity Echo curio unleashing high-multiplier Havoc slashes.",
    ),
    (
        "Jue Sonata",
        "WUWA",
        "Rare",
        "Sentinel Echo curio dealing coordinated Spectro damage over time.",
    ),
    (
        "Fallacy of No Return Sonata",
        "WUWA",
        "Rare",
        "Calamity Echo curio boosting team Energy Regen and ATK.",
    ),
    (
        "Hecate Sonata",
        "WUWA",
        "Rare",
        "Calamity Echo curio amplifying coordinated attack damage across the team.",
    ),
    # ==================== ZZZ ====================
    (
        "Branch & Blade Song",
        "ZZZ",
        "Mythic",
        "Increases CRIT DMG and grants bonus CRIT DMG/Anomaly Mastery on Disorder.",
    ),
    (
        "Woodpecker Electro",
        "ZZZ",
        "Mythic",
        "Boosts CRIT Rate and stacks ATK% on Basic, Dodge, and EX Special hits.",
    ),
    (
        "Astral Voice",
        "ZZZ",
        "Mythic",
        "Increases ATK% and stacks Astral buffs to boost squad Quick Assist DMG.",
    ),
    (
        "Shadow Harmony",
        "ZZZ",
        "Mythic",
        "Boosts Aftershock and Dash Attack DMG while stacking ATK% and CRIT Rate.",
    ),
    (
        "King of the Summit",
        "ZZZ",
        "Mythic",
        "Increases Daze dealt by EX Special and boosts squad CRIT DMG by up to 30%.",
    ),
    (
        "Chaotic Metal",
        "ZZZ",
        "Legendary",
        "Increases Ether DMG and boosts CRIT DMG on Corruption triggers.",
    ),
    (
        "Polar Metal",
        "ZZZ",
        "Legendary",
        "Increases Ice DMG and boosts Basic/Dash DMG on Freeze/Shatter.",
    ),
    (
        "Fanged Metal",
        "ZZZ",
        "Legendary",
        "Increases Physical DMG and boosts DMG against Assaulted foes.",
    ),
    (
        "Inferno Metal",
        "ZZZ",
        "Legendary",
        "Increases Fire DMG and grants +28% CRIT Rate when hitting Burning enemies.",
    ),
    (
        "Thunder Metal",
        "ZZZ",
        "Legendary",
        "Increases Electric DMG and boosts ATK by 28% while enemies are Shocked.",
    ),
    (
        "Freedom Blues",
        "ZZZ",
        "Legendary",
        "Increases Anomaly Proficiency and reduces target Anomaly Buildup RES.",
    ),
    (
        "Phaethon's Melody",
        "ZZZ",
        "Legendary",
        "Increases Anomaly Mastery and boosts Ether DMG and Anomaly Proficiency.",
    ),
    (
        "Yunkui Tales",
        "ZZZ",
        "Legendary",
        "Increases HP% and stacks CRIT Rate and Sheer DMG on EX Special/Chain.",
    ),
    (
        "Dawn's Bloom",
        "ZZZ",
        "Legendary",
        "Boosts Basic Attack DMG heavily for Attack-specialty Agents.",
    ),
    (
        "Moonlight Lullaby",
        "ZZZ",
        "Legendary",
        "Increases Energy Regen and boosts squad DMG when Support uses EX Special/Ult.",
    ),
    (
        "Hormone Punk",
        "ZZZ",
        "Epic",
        "Grants a strong +25% ATK buff upon entering combat or swapping in.",
    ),
    (
        "Swing Jazz",
        "ZZZ",
        "Epic",
        "Boosts Energy Regen and increases squad DMG after Chain/Ultimate activation.",
    ),
    (
        "Chaos Jazz",
        "ZZZ",
        "Epic",
        "Enhances Anomaly Proficiency and Fire/Electric EX Special & Assist damage.",
    ),
    (
        "Puffer Electro",
        "ZZZ",
        "Epic",
        "Boosts PEN Ratio and grants extra ATK after triggering Ultimate.",
    ),
    (
        "Proto Punk",
        "ZZZ",
        "Epic",
        "Boosts Shield effect and squad DMG when triggering Defensive/Evasive Assist.",
    ),
    (
        "White Water Ballad",
        "ZZZ",
        "Epic",
        "Increases Physical DMG and boosts CRIT Rate and ATK inside Ether Veil.",
    ),
    (
        "Shining Aria",
        "ZZZ",
        "Epic",
        "Increases Ether DMG and boosts Anomaly Proficiency on Basic Attack hits.",
    ),
    (
        "Bunny in Wonderland",
        "ZZZ",
        "Epic",
        "Increases Max HP and boosts squad ATK and CRIT DMG under Ether Veil.",
    ),
    (
        "Note of Damnation",
        "ZZZ",
        "Epic",
        "Increases Fire DMG and stacks Fire RES ignore on Charged/EX Special hits.",
    ),
    (
        "Hollow Resonator Disc",
        "ZZZ",
        "Epic",
        "Tuned Hollow drive disc amplifying Decibel generation and Ultimate tempo.",
    ),
    (
        "Etheric Overdrive Disc",
        "ZZZ",
        "Epic",
        "High-density Ether disc boosting Anomaly buildup rate across squads.",
    ),
    (
        "Vanguard Striker Disc",
        "ZZZ",
        "Epic",
        "Offensive drive disc increasing Chain Attack and Quick Assist multipliers.",
    ),
    (
        "Tactical Stunner Disc",
        "ZZZ",
        "Epic",
        "Calibrated impact disc extending enemy Stun DMG multiplier windows.",
    ),
    (
        "Shockstar Disco",
        "ZZZ",
        "Rare",
        "Increases Impact and boosts Daze dealt by Basic, Dash, and EX Special.",
    ),
    (
        "Soul Rock",
        "ZZZ",
        "Rare",
        "Increases DEF and grants a shield on EX Special to reduce incoming damage.",
    ),
    (
        "Sixth Street Custom I",
        "ZZZ",
        "Rare",
        "Custom Bardic Needle tuning disc boosting baseline ATK and Impact.",
    ),
    (
        "Sixth Street Custom II",
        "ZZZ",
        "Rare",
        "Custom Bardic Needle tuning disc boosting Anomaly Proficiency and HP.",
    ),
    (
        "Scott Outpost Issue A",
        "ZZZ",
        "Rare",
        "Standard Hollow Zero clearance disc enhancing Defense and survivability.",
    ),
    (
        "Scott Outpost Issue B",
        "ZZZ",
        "Rare",
        "Standard Hollow Zero clearance disc enhancing Energy Regen and Mobility.",
    ),
    (
        "New Eridu Patrol Disc",
        "ZZZ",
        "Rare",
        "Public Security regulation disc tuned for balanced squad suppression.",
    ),
    (
        "Belobog Heavy Core",
        "ZZZ",
        "Rare",
        "Industrial heavy-duty drive disc increasing Daze and Fire/Physical output.",
    ),
    (
        "Victoria Housekeeping Seal",
        "ZZZ",
        "Rare",
        "Precision-crafted service disc boosting CRIT consistency and Ice/Physical DMG.",
    ),
    (
        "Cunning Hares Lucky Coin",
        "ZZZ",
        "Rare",
        "Improvised oddity disc boosting Dodge Counter and Dash Attack damage.",
    ),
    (
        "Sons of Calydon Badge",
        "ZZZ",
        "Rare",
        "Outer Ring nitro-tuned disc amplifying Burn/Assault damage bursts.",
    ),
    (
        "Section 6 Tactical Chip",
        "ZZZ",
        "Rare",
        "Elite Hollow Special Operations disc maximizing Frostburn and CRIT output.",
    ),

]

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

def _load_weapon_description_catalog() -> dict[str, dict[str, dict]]:
  """Load offline, source-backed descriptions keyed by game and normalized name."""
  result: dict[str, dict[str, dict]] = {}
  data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
  catalog_path = os.path.join(data_dir, "weapon_descriptions.json")
  try:
    with open(catalog_path, "r", encoding="utf-8") as handle:
      catalog = json.load(handle)
    games = catalog.get("games", {}) if isinstance(catalog, dict) else {}
    if isinstance(games, dict):
      for game, records in games.items():
        if not isinstance(records, dict):
          continue
        game_records = result.setdefault(str(game).upper(), {})
        for key, record in records.items():
          if isinstance(record, dict) and record.get("description"):
            game_records[re.sub(r"[^a-z0-9]", "", str(key).lower())] = record
  except (OSError, ValueError, TypeError):
    pass

  # Genshin DB distributes its English weapon dataset as a gzip-compressed
  # JSON payload. Keep it local so Museum never needs a runtime network call.
  compressed_path = os.path.join(data_dir, "genshin_weapon_data.b64")
  try:
    with open(compressed_path, "r", encoding="ascii") as handle:
      compressed = base64.b64decode(handle.read().strip())
    payload = json.loads(gzip.decompress(compressed).decode("utf-8"))
    records = payload.get("data", {}).get("English", {}).get("weapons", {})
    if isinstance(records, dict):
      game_records = result.setdefault("GI", {})
      for record in records.values():
        if not isinstance(record, dict):
          continue
        name = str(record.get("name") or "").strip()
        description = str(
            record.get("description") or record.get("descriptionRaw") or ""
        ).strip()
        if name and description:
          game_records[re.sub(r"[^a-z0-9]", "", name.lower())] = {
              "name": name,
              "description": description,
              "source": "theBowja/genshin-db-dist English weapons dataset",
          }
  except (OSError, ValueError, TypeError, gzip.BadGzipFile):
    pass
  return result


WEAPON_CATALOG_DESCRIPTIONS = _load_weapon_description_catalog()


_IMG_INDEX_CACHE: tuple[tuple[str, ...], dict[tuple[str, str], str]] | None = (
    None
)
_REGISTRY_CACHE: (
    tuple[tuple[str, float], tuple[dict[str, dict], list[dict]]] | None
) = None


def _images_root_dir() -> str:
  root_images = os.path.join(_project_root(), "images")
  if os.path.isdir(root_images):
    return root_images
  if os.path.isdir("images"):
    return os.path.abspath("images")
  return root_images


def _image_search_roots(base_images: str | None = None) -> list[tuple[str, str | None]]:
  """Return current image roots, including legacy game-level asset folders."""
  root_images = base_images or _images_root_dir()
  roots: list[tuple[str, str | None]] = []
  if os.path.isdir(root_images):
    roots.append((root_images, None))
  project_root = _project_root()
  for game in SUPPORTED_GAMES:
    legacy_root = os.path.join(project_root, game.lower())
    if os.path.isdir(legacy_root):
      roots.append((legacy_root, game.upper()))
  return roots


def _images_dir_signature(base_images: str) -> tuple[str, ...]:
  """Invalidate registry caches when artwork or versioned catalog JSON changes."""
  signature: list[str] = []
  for root, _ in _image_search_roots(base_images):
    for current, dirs, _files in os.walk(root):
      dirs.sort()
      try:
        stat = os.stat(current)
        signature.append(f"{current}|{stat.st_mtime_ns}|{len(dirs)}")
      except OSError:
        signature.append(f"{current}|missing")

  # Include data files as well as directory timestamps: overwriting an existing
  # JSON file does not reliably change its parent directory's mtime.
  project_root = os.path.dirname(os.path.dirname(__file__))
  ignored_json = {"museum_save.json", "museum_saves.json", "package.json", "tsconfig.json"}
  root_catalog_json = [
      path for path in glob.glob(os.path.join(project_root, "*.json"))
      if os.path.basename(path).lower() not in ignored_json
  ]
  data_files = [
      os.path.join(os.path.dirname(__file__), "data", "game_rosters.json"),
      os.path.join(os.path.dirname(__file__), "data", "weapon_descriptions.json"),
      *root_catalog_json,
  ]
  for path in sorted(set(data_files)):
    try:
      stat = os.stat(path)
      signature.append(f"{path}|{stat.st_mtime_ns}|{stat.st_size}")
    except OSError:
      signature.append(f"{path}|missing")
  return tuple(signature)


def norm_key(text: str) -> str:
  return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def normalize_section(raw_section: str) -> str:
  sec = (raw_section or "").strip().lower()
  if sec in {
      "armaments",
      "armament",
      "light cones",
      "light cone",
      "lightcone",
      "lightcones",
      "weapons",
      "weapon",
      "w-engine",
      "w-engines",
      "wengine",
      "wengines",
      "signature",
      "signatures",
  }:
    return "Armaments"
  if sec in {
      "curios",
      "curio",
      "relics",
      "relic",
      "artifacts",
      "artifact",
      "relic sets",
      "relics & curios",
      "curios & relics",
      "curios (relics)",
      "the starbound atlas",
      "chronicles beyond time",
      "relics of the abyss",
      "echoes of eternity",
      "genesis remnants",
      "heirlooms of the firmament",
  }:
    return "Curios"
  if sec in {"geodes", "geode"}:
    return "Geodes"
  return "Characters"


def get_canonical_character_rarity(name: str) -> str | None:
  """Return the curated rarity for a known character, independent of UI state."""
  slug = norm_key(name)
  if not slug:
    return None
  candidates = [slug]
  alias = SLUG_ALIASES.get(slug)
  if alias:
    candidates.append(norm_key(alias))
  # Resolve curated display names (for example, Dan Heng • Imbibitor Lunae)
  # back to the canonical roster slug before looking up its tier.
  for roster_slug, record in KNOWN_CHAR_DATA.items():
    if record and norm_key(str(record[0])) == slug:
      candidates.append(roster_slug)
  for tier in reversed(TIER_ORDER):
    tier_names = POPULARITY_TIERS.get(tier, set())
    if any(candidate in tier_names for candidate in candidates):
      return tier
  return None



def required_fragments_for_entry(name: str, info: dict | None = None) -> int:
  """Return a stable rarity- and identity-based restoration cost.

  Characters and Armaments use the same rarity bands. Other collection
  entries (including Curios) retain the legacy three-fragment requirement.
  Existing partial progress is never rewritten when these thresholds change.
  Character keys retain their established hash so their current costs remain
  unchanged; Armaments use a separate namespace to avoid cross-category
  collisions. Costs are stable across restarts and deployments.
  """
  record = info if isinstance(info, dict) else {}
  section = normalize_section(str(record.get("section") or "Characters"))
  if section not in {"Characters", "Armaments"}:
    return 3

  canonical_rarity = (
      get_canonical_character_rarity(name) if section == "Characters" else None
  )
  rarity = str(record.get("rarity") or canonical_rarity or "Common")
  ranges = {
      "Common": (15, 25),
      "Uncommon": (20, 30),
      "Rare": (30, 45),
      "Epic": (50, 75),
      "Legendary": (90, 130),
      "Mythic": (150, 220),
  }
  low, high = ranges.get(rarity, ranges["Common"])
  if high <= low:
    return low

  game = str(record.get("game") or "").upper()
  slug = norm_key(name) or str(name or "").strip().lower()
  stable_key = (
      f"{game}:{slug}"
      if section == "Characters"
      else f"ARMAMENTS:{game}:{slug}"
  )
  digest = hashlib.sha256(stable_key.encode("utf-8")).digest()
  return low + (int.from_bytes(digest[:4], "big") % (high - low + 1))



def infer_rarity(slug: str, raw_rarity=None) -> str:
  canonical = get_canonical_character_rarity(slug)
  if canonical:
    return canonical
  if isinstance(raw_rarity, int) or (
      isinstance(raw_rarity, str) and raw_rarity.isdigit()
  ):
    return "Legendary" if int(raw_rarity) >= 5 else "Epic"
  return "Rare"


def _project_root() -> str:
  return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _weapon_section_for_game(game_code: str) -> str:
  return "Armaments"


def _relic_section_for_game(game_code: str) -> str:
  return "Curios"


def scan_dir_for_slug(
    folder: str, slug: str, skip_dirs: set[str] | None = None
) -> str | None:
  if not folder or not os.path.isdir(folder):
    return None
  skips = {d.lower() for d in (skip_dirs or set())}
  for dirpath, dirnames, filenames in os.walk(folder):
    dirnames[:] = [d for d in dirnames if d.lower() not in skips]
    for fname in sorted(filenames, key=lambda s: s.lower()):
      if fname.startswith("."):
        continue
      stem, ext = os.path.splitext(fname)
      if ext.lower() in SUPPORTED_IMAGE_EXTS:
        if re.sub(r"[^a-z0-9]", "", stem.lower()) == slug:
          return os.path.join(dirpath, fname)
  return None


def build_stem_candidates(raw_name: str, slug: str) -> list[str]:
  clean_parts = re.findall(r"[A-Za-z0-9]+", raw_name or "")
  pascal = "".join(p[:1].upper() + p[1:] for p in clean_parts)
  camel = "".join(p.capitalize() for p in clean_parts)
  compact = "".join(clean_parts)
  candidates: list[str] = []
  for item in (slug, compact, pascal, camel, (raw_name or "").strip()):
    if item and item not in candidates:
      candidates.append(item)
  return candidates


def _legacy_root_asset_category(path: str) -> str:
  """Separate wide legacy Build cards from portrait character artwork."""
  try:
    with Image.open(path) as image:
      width, height = image.size
      return "build" if width > 0 and height > 0 and width / height >= 1.25 else "character"
  except Exception:
    # Preserve compatibility with older opaque/test assets: unknown files are
    # not assumed to be Build cards.
    return "character"


def _candidate_games(info: dict | None) -> list[str]:
  """Only search the explicitly requested game; cross-game artwork is never a fallback."""
  raw_game = info.get("game") if isinstance(info, dict) else None
  game = str(raw_game or "HSR").strip().upper()
  return [game] if game in SUPPORTED_GAMES else []


def _character_art_slug_candidates(name: str) -> list[str]:
  """Build ordered filename keys for canonical names, aliases and level variants."""
  slug = norm_key(name)
  if not slug:
    return []

  # Strip only a trailing level marker; never alter the stored/display name.
  base_slug = re.sub(r"(?:lv|level)\d+$", "", slug)
  candidates: list[str] = []

  def add(value: str) -> None:
    value = norm_key(value)
    if value and value not in candidates:
      candidates.append(value)

  add(slug)
  # Exact display variants may map to a shortened on-disk filename such as
  # Silver Wolf LV.999 -> sw999.png. Try that before the base character art.
  add(ARTWORK_SLUG_ALIASES.get(slug, ""))
  add(base_slug)

  # Resolve canonical names and any remaining registered aliases.
  for current in tuple(candidates):
    add(SLUG_ALIASES.get(current, ""))

  # Include reverse aliases so either the short or canonical filename works.
  for current in tuple(candidates):
    for alias_key, canonical_slug in SLUG_ALIASES.items():
      if norm_key(canonical_slug) == current:
        add(alias_key)

  # Display names may differ substantially from their actual asset stems.
  for current in tuple(candidates):
    for roster_slug, record in KNOWN_CHAR_DATA.items():
      if record and norm_key(str(record[0])) == current:
        add(roster_slug)

  return candidates


def infer_character_game(name: str, info: dict | None = None) -> str | None:
  """Infer a missing roster game only when its character art is unambiguous."""
  img_map = build_image_index()
  candidates = _character_art_slug_candidates(name)
  if isinstance(info, dict):
    for candidate in _character_art_slug_candidates(str(info.get("slug") or "")):
      if candidate not in candidates:
        candidates.append(candidate)
  if not candidates:
    return None

  matches: list[str] = []
  for game in SUPPORTED_GAMES:
    if any(
        img_map.get((f"{game}:character", candidate))
        or find_local_image(img_map, game, candidate, folder_hint="character")
        for candidate in candidates
    ):
      matches.append(game)
  return matches[0] if len(matches) == 1 else None


def find_local_character_art(name: str, info: dict | None = None) -> str | None:
  """Resolve character art through one shared, case-insensitive asset index."""
  # Do not trust a cached local_image blindly: old registry entries may point
  # at legacy root-level Build cards. Resolve through the game/character index.
  candidates = _character_art_slug_candidates(name)
  if not candidates:
    return None

  img_map = build_image_index()
  games_to_try = _candidate_games(info)

  # Prefer an exact variant file, then its canonical/base artwork.
  for game in games_to_try:
    game_key = game.upper()
    for candidate in candidates:
      for index_key in (f"{game_key}:character",):
        found = img_map.get((index_key, candidate))
        if found and os.path.isfile(found):
          return found

  # Keep the broader catalog matcher as a fallback for older asset layouts.
  for game in games_to_try:
    for candidate in candidates:
      found = find_local_image(img_map, game, candidate, folder_hint="character")
      if found and os.path.isfile(found):
        return found

  # Older roster entries may have an incomplete GAME_BY_SLUG mapping and
  # therefore arrive tagged as HSR even though their only portrait lives in
  # GI/ZZZ/WUWA/AE. Recover artwork only when the filename identifies exactly
  # one other game's character asset; never guess between duplicate names.
  unique_game_matches: dict[str, str] = {}
  for game in SUPPORTED_GAMES:
    if game in games_to_try:
      continue
    for candidate in candidates:
      found = img_map.get((f"{game}:character", candidate))
      if not found:
        found = find_local_image(img_map, game, candidate, folder_hint="character")
      if found and os.path.isfile(found):
        unique_game_matches[game] = found
        break
  if len(unique_game_matches) == 1:
    return next(iter(unique_game_matches.values()))

  # Support legacy cached artwork, including canonical aliases.
  cache_dir = "/tmp/astrix_char_cache"
  if os.path.isdir(cache_dir):
    for game in games_to_try:
      for candidate in candidates:
        for ext in SUPPORTED_IMAGE_EXTS:
          cached_path = os.path.join(cache_dir, f"{game}_{candidate}{ext}")
          if os.path.isfile(cached_path) and os.path.getsize(cached_path) > 0:
            return cached_path

  return None


def find_character_art(name: str, info: dict | None = None) -> str | None:
  # Tránh gọi urlopen chặn luồng trong hot-path của Discord; URL GitHub sẽ được xử lý qua resolve_character_art_url.
  return find_local_character_art(name, info)


def resolve_character_art_url(
    name: str, info: dict | None = None, cog=None
) -> str | None:
  if isinstance(info, dict) and info.get("image_url"):
    image_url = info["image_url"]
    if isinstance(image_url, str) and image_url.startswith(("http://", "https://")):
      return image_url

  local_path = find_local_character_art(name, info)
  if not local_path:
    return None

  raw_base = (getattr(cog, "github_raw", "") or "").strip().rstrip("/")
  if not raw_base:
    raw_base = (
        f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}"
    )

  try:
    relative_path = os.path.relpath(local_path, _project_root()).replace(os.sep, "/")
    if relative_path.startswith("../") or relative_path == "..":
      return None
    return f"{raw_base}/{quote(relative_path, safe='/')}?v=20261213-astrix-art1"
  except Exception:
    return None


def resolve_index_image_url(
    item: dict, cat_key: str = "characters", cog=None
) -> str | None:
  """Return a verified local-art URL or a supplied URL; never guess filenames."""
  if not isinstance(item, dict):
    return None

  name = str(item.get("name") or "").strip()
  if not name:
    return None

  raw_base = (getattr(cog, "github_raw", "") or "").strip().rstrip("/")
  if not raw_base:
    raw_base = (
        f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}"
    )

  info = dict(item)
  if not info.get("section"):
    info["section"] = (
        "Armaments" if cat_key in {"armaments", "light_cones"}
        else "Curios" if cat_key in {"relics", "curios"}
        else "Characters"
    )
  section = normalize_section(info.get("section"))
  # Every category uses immutable raw GitHub URLs; bump the query version when
  # artwork changes so Discord/CDN caches cannot keep showing previous images.
  cache_version = "?v=20261213-astrix-curio-geode2"
  local_path = find_local_artwork(name, info)
  if isinstance(local_path, str) and os.path.isfile(local_path):
    try:
      relative_path = os.path.relpath(local_path, _project_root()).replace(os.sep, "/")
      if not relative_path.startswith("../") and relative_path != "..":
        return f"{raw_base}/{quote(relative_path, safe='/')}{cache_version}"
    except (OSError, ValueError):
      pass

  # Use ASTRIX archive art only when a Curio has no verified item-specific art.
  fallback_path = None
  if section == "Curios":
    fallback_path = os.path.join(
        _project_root(), "images", "curios", CURIO_ARCHIVE_FILE
    )
  elif section == "Geodes":
    geode_key = GEODE_ARTWORK_BY_NAME.get(norm_key(name))
    fallback_file = GEODE_ARTWORK_FILES.get(geode_key)
    if fallback_file:
      fallback_path = os.path.join(_project_root(), "geode", fallback_file)
      if not os.path.isfile(fallback_path):
        fallback_path = os.path.join(
            _project_root(), "images", "geodes", fallback_file
        )

  if fallback_path and os.path.isfile(fallback_path):
    try:
      relative_path = os.path.relpath(
          fallback_path, _project_root()
      ).replace(os.sep, "/")
      if not relative_path.startswith("../") and relative_path != "..":
        return f"{raw_base}/{quote(relative_path, safe='/')}{cache_version}"
    except (OSError, ValueError):
      pass

  image_url = item.get("image_url")
  if isinstance(image_url, str) and image_url.startswith(("http://", "https://")):
    return image_url
  return None


def filter_catalog_items(
    *,
    cat_key: str,
    game_filter: str = "All",
    tier_filter: str = "All",
    geode_stones: dict | None = None,
    index_entries: list[dict] | None = None,
    artifact_pool: dict | None = None,
) -> list[dict]:
  if cat_key == "geodes":
    stones = geode_stones or {}
    base_items = [
        {
            "name": st["name"],
            "game": "EVENT" if st.get("event_only") else "ALL",
            "section": "Geodes",
            "rarity": (
                "Mythic"
                if st.get("min_tier") == "Legendary"
                else ("Legendary" if st.get("min_tier") == "Epic" else "Rare")
            ),
            "subtitle": (
                f"Cost: {int(st.get('cost', 0)):,} Coins • Min Tier:"
                f" {st.get('min_tier', 'Common')}"
            ),
            "lore": st.get("desc", ""),
        }
        for st in stones.values()
    ]
  elif index_entries:
    if cat_key == "characters":
      target_sec = "Characters"
    elif cat_key == "armaments":
      target_sec = "Armaments"
    else:
      target_sec = "Curios"

    matched = [
        e
        for e in index_entries
        if normalize_section(e.get("section", "Characters")) == target_sec
    ]
    # Keep an empty category empty; never leak entries from another tab.
    base_items = matched
  else:
    pool = artifact_pool or {}
    base_items = [
        {
            "name": name,
            "game": info.get("game", "HSR"),
            "section": normalize_section(info.get("section", "Curios")),
            "rarity": info.get("rarity", "Common"),
            "subtitle": normalize_section(info.get("section", "Curios")),
            "lore": f"Restorable {info.get('game', 'HSR')} entry.",
            "local_image": info.get("local_image"),
        }
        for name, info in pool.items()
    ]

  if game_filter and game_filter != "All":
    target_game = game_filter.strip().upper()
    base_items = [
        e
        for e in base_items
        if (e.get("game") or "").strip().upper() == target_game
    ]

  if tier_filter and tier_filter != "All":
    target_tier = tier_filter.strip().lower()
    base_items = [
        e
        for e in base_items
        if (e.get("rarity") or "Common").strip().lower() == target_tier
    ]

  return base_items


def build_image_index() -> dict[tuple[str, str], str]:
  """Index images by game, category and normalized filename."""
  global _IMG_INDEX_CACHE
  base_images = _images_root_dir()
  sig = _images_dir_signature(base_images)
  if _IMG_INDEX_CACHE is not None and _IMG_INDEX_CACHE[0] == sig:
    return _IMG_INDEX_CACHE[1]

  img_map: dict[tuple[str, str], str] = {}
  for root_base, legacy_game in _image_search_roots(base_images):
    for root, dirs, files in os.walk(root_base):
      dirs.sort()
      rel = os.path.relpath(root, root_base)
      rel_parts = [] if rel == "." else rel.split(os.sep)
      if legacy_game:
        game_code = legacy_game
        # Legacy root assets are mixed: portrait artwork belongs to Index,
        # landscape cards belong to Build. Explicit subfolders stay authoritative.
        sub_folder = rel_parts[0].lower() if rel_parts else ""
      else:
        game_code = (
            rel_parts[0].upper()
            if rel_parts
            else "HSR"
        )
        sub_folder = rel_parts[1].lower() if len(rel_parts) > 1 else ""

      for fname in sorted(files, key=str.casefold):
        if fname.startswith(".") or not fname.lower().endswith(
            SUPPORTED_IMAGE_EXTS
        ):
          continue
        full_path = os.path.join(root, fname)
        asset_folder = sub_folder or _legacy_root_asset_category(full_path)
        stem = os.path.splitext(fname)[0]
        clean_stem = re.split(r"\s*[·•|]\s*", stem)[0].strip()
        norm_full = norm_key(stem)
        norm_clean = norm_key(clean_stem)
        if not norm_full:
          continue

        # Keep first deterministic match for duplicate names.
        img_map.setdefault((game_code, norm_clean), full_path)
        img_map.setdefault((game_code, norm_full), full_path)
        if asset_folder:
          img_map.setdefault((f"{game_code}:{asset_folder}", norm_clean), full_path)
          img_map.setdefault((f"{game_code}:{asset_folder}", norm_full), full_path)

        # Category-root Curio assets (images/curios, images/relics and
        # images/artifacts) are not game-scoped. Index them once in the shared
        # cache so Index and Crack can resolve them without walking the folders
        # on every item lookup. The archive image remains a fallback only.
        if (
            not legacy_game
            and rel_parts
            and rel_parts[0].lower() in {"curios", "relics", "artifacts"}
            and norm_full != norm_key(CURIO_ARCHIVE_FILE.rsplit(".", 1)[0])
        ):
          img_map.setdefault(("CURIO", norm_clean), full_path)
          img_map.setdefault(("CURIO", norm_full), full_path)

  _IMG_INDEX_CACHE = (sig, img_map)
  return img_map


def find_local_image(
    img_map: dict, game_code: str, item_name: str, folder_hint: str = ""
) -> str | None:
  """Find a local asset by exact normalized name, then safe deterministic aliases."""
  g = str(game_code or "HSR").upper()
  norm = norm_key(item_name)
  if not norm:
    return None

  candidates: list[str] = []

  def add_candidate(value: str) -> None:
    value = norm_key(value)
    if value and value not in candidates:
      candidates.append(value)

  # Curated alternate labels must be tried before fuzzy matching.
  add_candidate(ARTWORK_NAME_ALIASES.get(norm, ""))
  add_candidate(norm)
  add_candidate(ARTWORK_SLUG_ALIASES.get(norm, ""))
  add_candidate(SLUG_ALIASES.get(norm, ""))
  for alias_key, alias_value in SLUG_ALIASES.items():
    if norm_key(alias_value) == norm:
      add_candidate(alias_key)

  preferred_keys = []
  normalized_hint = folder_hint.strip().lower()
  if normalized_hint:
    preferred_keys.append(f"{g}:{normalized_hint}")
  if not normalized_hint:
    preferred_keys.append(g)
  for candidate in candidates:
    for key in preferred_keys:
      found = img_map.get((key, candidate))
      if found and os.path.isfile(found):
        return found

  # Some assets include the owner and/or game in the filename:
  # e.g. "Robin • Summeretto - Rise and Sing · Honkai Star Rail.webp".
  # Match the requested title as a sufficiently specific substring.
  search_keys = [f"{g}:{normalized_hint}"] if normalized_hint else [g]
  scored: list[tuple[int, int, str]] = []
  for candidate in candidates:
    if len(candidate) < 6:
      continue
    for key in search_keys:
      for (indexed_game, indexed_name), path in img_map.items():
        if indexed_game != key or candidate not in indexed_name:
          continue
        scored.append((-len(candidate), len(indexed_name), path))
  for _, _, path in sorted(set(scored)):
    if os.path.isfile(path):
      return path
  return None


def find_local_artwork(name: str, info: dict | None = None) -> str | None:
  """Resolve local Character, Armament or Curio artwork using its game/category."""
  record = info if isinstance(info, dict) else {}
  # Resolve from the requested game's category index instead of trusting
  # legacy local_image pointers, which may reference Build uploads.
  section = normalize_section(str(record.get("section") or "Characters"))
  game = str(record.get("game") or "HSR").strip().upper() or "HSR"
  if section == "Characters":
    return find_local_character_art(name, {**record, "game": game})

  # Geode artwork is a fixed three-asset catalog, not a game-indexed item.
  # Crack, Index grid and Index detail all use this resolver, so resolve the
  # canonical stone name here before attempting any generic game lookup.
  if section == "Geodes":
    geode_key = GEODE_ARTWORK_BY_NAME.get(norm_key(name))
    filename = GEODE_ARTWORK_FILES.get(geode_key)
    if not filename:
      return None
    geode_path = os.path.join(_project_root(), "geode", filename)
    if os.path.isfile(geode_path):
      return geode_path
    # Keep compatibility with older deployments that stored these images
    # under images/geodes/.
    legacy_path = os.path.join(_project_root(), "images", "geodes", filename)
    return legacy_path if os.path.isfile(legacy_path) else None

  img_map = build_image_index()
  if section == "Armaments":
    hints = (
        ("lightcone", "lightcones", "weapon", "weapons", "w-engine", "wengines", "armaments")
        if game == "HSR"
        else ("weapon", "weapons", "w-engine", "wengines", "armaments", "lightcone")
    )
  elif section == "Curios":
    # Original ASTRIX Curios are stored in the top-level Curio/ directory.
    # Prefer their stable CUR-### ID, then fall back to the canonical name.
    archive_item = next((
        item for item in ASTRIX_CURIO_ARCHIVE
        if (record.get("id") and str(item.get("id")) == str(record.get("id")))
        or norm_key(str(item.get("name") or "")) == norm_key(name)
    ), None)
    if archive_item:
      curio_dir = os.path.join(_project_root(), "Curio")
      prefix = norm_key(str(archive_item["id"]))
      if os.path.isdir(curio_dir):
        matches = []
        for filename in os.listdir(curio_dir):
          stem, ext = os.path.splitext(filename)
          if ext.lower() in SUPPORTED_IMAGE_EXTS and norm_key(stem).startswith(prefix):
            full_path = os.path.join(curio_dir, filename)
            if os.path.isfile(full_path):
              matches.append(full_path)
        if matches:
          return sorted(matches, key=lambda path: path.casefold())[0]

    # Retain compatibility with previous category-root Curio/Relic layouts.
    target = norm_key(name)
    if target:
      image_root = os.path.join(_project_root(), "images")
      for folder_name in ("curios", "relics", "artifacts"):
        folder = os.path.join(image_root, folder_name)
        if not os.path.isdir(folder):
          continue
        matches = []
        for walk_root, dirs, files in os.walk(folder):
          dirs.sort(key=str.casefold)
          for filename in files:
            stem, ext = os.path.splitext(filename)
            if ext.lower() not in SUPPORTED_IMAGE_EXTS:
              continue
            candidate = re.sub(r"^cur[0-9]+", "", norm_key(stem))
            if candidate == norm_key(CURIO_ARCHIVE_FILE.rsplit(".", 1)[0]):
              continue
            if candidate == target:
              matches.append(os.path.join(walk_root, filename))
        if matches:
          return sorted(matches, key=lambda path: path.casefold())[0]
    # Retain compatibility with existing game-sourced Curio/Relic assets.
    found = find_local_image(img_map, "CURIO", name)
    if found and os.path.isfile(found):
      return found
    hints = ("relic", "relics", "curio", "curios", "artifact", "artifacts")
  else:
    hints = ("character", "weapon", "lightcone", "relic")

  for hint in hints:
    found = find_local_image(img_map, game, name, folder_hint=hint)
    if found and os.path.isfile(found):
      return found
  # Crack results and collection cards must still show the ASTRIX Curio
  # archive illustration when an individual Curio has no verified asset.
  if section == "Curios":
    archive_path = os.path.join(_project_root(), "images", "curios", CURIO_ARCHIVE_FILE)
    if os.path.isfile(archive_path):
      return archive_path
  # Do not fall through to another category: a similarly named character
  # image is not a valid substitute for a missing Armament or Curio.
  return None


def get_weapon_desc(
    weapon_name: str, owners: list[str], game_code: str
) -> str:
  clean_key = re.sub(r"[^a-z0-9 ]", "", weapon_name.lower()).strip()
  if clean_key in WEAPON_DESCRIPTIONS:
    return WEAPON_DESCRIPTIONS[clean_key]

  game = str(game_code or "").strip().upper()
  record = WEAPON_CATALOG_DESCRIPTIONS.get(game, {}).get(norm_key(weapon_name))
  if isinstance(record, dict):
    description = str(
        record.get("description") or record.get("short_description") or ""
    ).strip()
    if description:
      return description

  # Missing source data must remain visibly missing, never be replaced with
  # invented game-wide filler or a description inferred from the owner.
  return "A verified in-game description is not available for this item yet."


def get_armament_metadata(
    armament_name: str, pool: dict | None = None
) -> dict:
  """Trả về thông tin Armament (game, rarity, owners) phục vụ tính buff trang bị."""
  raw = (armament_name or "").strip()
  if not raw:
    return {"name": "", "game": "HSR", "rarity": "Common", "owners": []}

  target_pool = pool if isinstance(pool, dict) else {}
  matched_name = None
  matched_info = None

  for k, v in target_pool.items():
    if not isinstance(v, dict):
      continue
    if k.lower() == raw.lower() or norm_key(k) == norm_key(raw):
      matched_name = k
      matched_info = v
      break

  if not matched_info:
    for k, v in target_pool.items():
      if not isinstance(v, dict):
        continue
      if raw.lower() in k.lower() or (
          norm_key(raw) and norm_key(raw) in norm_key(k)
      ):
        matched_name = k
        matched_info = v
        break

  resolved_name = matched_name or raw
  game = (
      str((matched_info or {}).get("game") or "HSR").strip().upper()
      or "HSR"
  )
  rarity = str((matched_info or {}).get("rarity") or "Epic").strip()

  owners: list[str] = []
  n_key = norm_key(resolved_name)
  for _, (cname, wpns, _, _) in KNOWN_CHAR_DATA.items():
    for w in wpns:
      if norm_key(w) == n_key and cname not in owners:
        owners.append(cname)

  return {
      "name": resolved_name,
      "game": game,
      "rarity": rarity,
      "owners": owners,
  }


def _parse_weapon_asset_stem(
    stem: str, game_code: str = ""
) -> tuple[str, list[str]]:
  """Resolve item titles from source names without truncating owner tags."""
  clean_name = re.sub(
      r"\s*[·|]\s*(?:Honkai Star Rail|Genshin Impact|Wuthering Waves|"
      r"Zenless Zone Zero|Arknights:? Endfield)\s*$",
      "",
      str(stem or ""),
      flags=re.IGNORECASE,
  ).strip()
  clean_name = re.sub(r"\s*-\s*full$", "", clean_name, flags=re.IGNORECASE)
  # The art filename uses UK spelling; the in-game Light Cone title uses US spelling.
  normalized_stem = norm_key(clean_name).replace(
      "coloursfortomorrow", "colorsfortomorrow"
  )
  game = str(game_code or "").strip().upper()

  # Match the longest verified item title anywhere in owner-prefixed artwork.
  # This handles names such as "Himeko • Nova A Star That Lights the Night"
  # and "Aventurine • Waveflair - Summer Rides the Surf".
  candidates = [
      record
      for record in WEAPON_CATALOG_DESCRIPTIONS.get(game, {}).values()
      if isinstance(record, dict) and record.get("name")
  ]
  matches = [
      record
      for record in candidates
      if norm_key(str(record.get("name"))) in normalized_stem
  ]
  if matches:
    matched = max(matches, key=lambda item: len(norm_key(str(item["name"]))))
    owner_hint = (
        clean_name.split(" - ", 1)[0]
        if " - " in clean_name
        else clean_name.split("•", 1)[0]
    )
    owner_name = re.split(r"\s*[•|]\s*", owner_hint)[0].strip()
    owner_slug = norm_key(owner_name)
    owners = []
    for slug, record in KNOWN_CHAR_DATA.items():
      if record and owner_slug in {norm_key(slug), norm_key(str(record[0]))}:
        owners = [str(record[0])]
        break
    return str(matched["name"]), owners

  if " - " in clean_name:
    owner_hint, _, item_hint = clean_name.rpartition(" - ")
    owner_name = re.split(r"\s*[•|]\s*", owner_hint)[0].strip()
    owner_slug = norm_key(owner_name)
    for slug, record in KNOWN_CHAR_DATA.items():
      if record and owner_slug in {norm_key(slug), norm_key(str(record[0]))}:
        return item_hint.strip(), [str(record[0])]
  return clean_name, []


def build_registry() -> tuple[dict[str, dict], list[dict]]:
  global _REGISTRY_CACHE, WEAPON_CATALOG_DESCRIPTIONS
  base_images = _images_root_dir()
  sig = _images_dir_signature(base_images)
  if _REGISTRY_CACHE is not None and _REGISTRY_CACHE[0] == sig:
    return _REGISTRY_CACHE[1]

  # Reload description data after its file signature changes, so JSON-only
  # catalog updates are picked up without requiring a Python code edit.
  WEAPON_CATALOG_DESCRIPTIONS = _load_weapon_description_catalog()

  artifact_pool: dict[str, dict] = {}
  index_entries: list[dict] = []

  img_map = build_image_index()
  weapons_seen: dict[tuple[str, str], dict] = {}
  sets_seen: dict[tuple[str, str], dict] = {}

  for slug, (cname, wpns, sets, lore) in KNOWN_CHAR_DATA.items():
    game = GAME_BY_SLUG.get(slug) or infer_character_game(cname, {"slug": slug},) or "HSR"
    rarity = infer_rarity(slug)
    local_char_img = find_local_image(
        img_map, game, slug, folder_hint="character"
    ) or find_local_image(img_map, game, cname, folder_hint="character")

    char_entry = {
        "name": cname,
        "game": game,
        "section": "Characters",
        "rarity": rarity,
        "subtitle": ", ".join(wpns[:1]),
        "lore": get_character_description(slug, cname) or lore,
        "character_description": get_character_description(slug, cname) or lore,
        "gameplay_desc": lore,
        "local_image": local_char_img,
    }
    index_entries.append(char_entry)
    if local_char_img or slug in SLUG_ALIASES or slug in SLUG_ALIASES.values():
      artifact_pool[cname] = {
          "game": game,
          "rarity": rarity,
          "section": "Characters",
          "local_image": local_char_img,
      }

    w_sec = _weapon_section_for_game(game)
    for idx, w in enumerate(wpns):
      wname = w.get("name", "") if isinstance(w, dict) else str(w)
      if not wname:
        continue
      w_source_desc = (
          w.get("description") or w.get("desc") or w.get("lore")
          if isinstance(w, dict) else None
      )
      w_rarity = (
          rarity
          if idx == 0
          else ("Epic" if rarity in ("Mythic", "Legendary") else "Rare")
      )
      w_key = (game, wname)
      if w_key not in weapons_seen:
        weapons_seen[w_key] = {
            "name": wname,
            "game": game,
            "section": w_sec,
            "rarity": w_rarity,
            "owners": [cname],
            "source_description": w_source_desc,
            "local_image": find_local_image(
                img_map, game, wname, folder_hint="lightcone"
            ),
        }
      else:
        if w_source_desc and not weapons_seen[w_key].get("source_description"):
          weapons_seen[w_key]["source_description"] = w_source_desc
        if cname not in weapons_seen[w_key]["owners"]:
          weapons_seen[w_key]["owners"].append(cname)

    s_sec = _relic_section_for_game(game)
    for idx, s in enumerate(sets):
      if rarity == "Mythic" and idx == 0:
        s_rarity = "Mythic"
      elif rarity in ("Mythic", "Legendary"):
        s_rarity = "Legendary"
      else:
        s_rarity = "Epic"
      s_key = (game, s)
      if s_key not in sets_seen:
        sets_seen[s_key] = {
            "name": s,
            "game": game,
            "section": s_sec,
            "rarity": s_rarity,
            "owners": [cname],
            "lore": f"Curio set equipped by {cname}.",
            "local_image": find_local_image(
                img_map, game, s, folder_hint="relic"
            ),
        }
      else:
        if TIER_ORDER.index(s_rarity) > TIER_ORDER.index(
            sets_seen[s_key]["rarity"]
        ):
          sets_seen[s_key]["rarity"] = s_rarity
        if cname not in sets_seen[s_key]["owners"]:
          sets_seen[s_key]["owners"].append(cname)

  for sname, g_code, s_rarity, s_lore in CURIO_SETS:
    s_sec = _relic_section_for_game(g_code)
    s_key = (g_code, sname)
    if s_key not in sets_seen:
      sets_seen[s_key] = {
          "name": sname,
          "game": g_code,
          "section": s_sec,
          "rarity": s_rarity,
          "owners": [],
          "lore": s_lore,
          "local_image": find_local_image(
              img_map, g_code, sname, folder_hint="relic"
          ),
      }

  for path in glob.glob(os.path.join(_project_root(), "*.json")):
    base = os.path.basename(path).lower()
    if base in (
        "museum_save.json",
        "museum_saves.json",
        "package.json",
        "tsconfig.json",
    ):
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
        c_slug = norm_key(cname)
        rarity = infer_rarity(c_slug, rec.get("rarity"))

        if not any(
            e["name"] == cname
            and e["game"] == g_code
            and e["section"] == "Characters"
            for e in index_entries
        ):
          curated_description = get_character_description(
              cname, c_slug, rec.get("canonical_name"), rec.get("slug")
          )
          fallback_description = (
              rec.get("character_description") or rec.get("description")
              or rec.get("title", f"Playable character from {g_code}.")
          )
          description = curated_description or fallback_description
          index_entries.append({
              "name": cname,
              "game": g_code,
              "section": "Characters",
              "rarity": rarity,
              "subtitle": (
                  f"{rec.get('element', '')} {rec.get('path', '')}".strip()
              ),
              "lore": description,
              "character_description": description,
              "gameplay_desc": rec.get("gameplay_desc") or rec.get("combat_description"),
              "image_url": rec.get("image"),
              "local_image": find_local_image(
                  img_map, g_code, cname, folder_hint="character"
              ),
          })

        w_sec = _weapon_section_for_game(g_code)
        for idx, w in enumerate(rec.get("weapons", [])):
          wname = w["name"] if isinstance(w, dict) else str(w)
          if not wname:
            continue
          w_source_desc = (
              w.get("description") or w.get("desc") or w.get("lore")
              if isinstance(w, dict) else None
          )
          w_rarity = rarity if idx == 0 else "Epic"
          w_key = (g_code, wname)
          if w_key not in weapons_seen:
            weapons_seen[w_key] = {
                "name": wname,
                "game": g_code,
                "section": w_sec,
                "rarity": w_rarity,
                "owners": [cname],
                "source_description": w_source_desc,
                "local_image": find_local_image(
                    img_map, g_code, wname, folder_hint="lightcone"
                ),
            }
          else:
            if w_source_desc and not weapons_seen[w_key].get("source_description"):
              weapons_seen[w_key]["source_description"] = w_source_desc
            if cname not in weapons_seen[w_key]["owners"]:
              weapons_seen[w_key]["owners"].append(cname)

        s_sec = _relic_section_for_game(g_code)
        for s in rec.get("sets", []):
          sname = s["name"] if isinstance(s, dict) else str(s)
          if not sname:
            continue
          s_key = (g_code, sname)
          if s_key not in sets_seen:
            sets_seen[s_key] = {
                "name": sname,
                "game": g_code,
                "section": s_sec,
                "rarity": "Epic",
                "owners": [cname],
                "lore": f"Curio set from {g_code}.",
                "local_image": find_local_image(
                    img_map, g_code, sname, folder_hint="relic"
                ),
            }
          elif cname not in sets_seen[s_key]["owners"]:
            sets_seen[s_key]["owners"].append(cname)
    except Exception:
      continue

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
          "armaments",
      ):
        g_code = parts[0].upper()
        w_sec = _weapon_section_for_game(g_code)
        for fname in sorted(files):
          if fname.startswith(".") or not fname.lower().endswith(
              SUPPORTED_IMAGE_EXTS
          ):
            continue
          stem = os.path.splitext(fname)[0]
          if g_code == "AE" and norm_key(stem) in {
              "contingentmeasure",
              "phantomrain",
          }:
            # These legacy files do not correspond to any weapon in the
            # verified 86-item Version 1.7 Endfield roster.
            continue
          w_title, owners_init = _parse_weapon_asset_stem(stem, g_code)

          full_p = os.path.join(root, fname)
          w_key = (g_code, w_title)
          if w_key not in weapons_seen:
            weapons_seen[w_key] = {
                "name": w_title,
                "game": g_code,
                "section": w_sec,
                "rarity": "Legendary" if owners_init else "Epic",
                "owners": owners_init,
                "local_image": full_p,
            }
          else:
            weapons_seen[w_key]["local_image"] = full_p
            for o in owners_init:
              if o not in weapons_seen[w_key]["owners"]:
                weapons_seen[w_key]["owners"].append(o)

  # Versioned roster data is intentionally externalized to JSON. Future
  # operator/armament name updates can be made by updating game_rosters.json.
  game_rosters = load_game_rosters()
  for game_code, roster in game_rosters.items():
    version = roster.get("version") or ""
    existing_characters = {
        str(entry.get("name") or "").casefold()
        for entry in index_entries
        if str(entry.get("game") or "").upper() == game_code
        and normalize_section(str(entry.get("section") or "")) == "Characters"
    }
    for operator_name in roster.get("characters", []):
      if operator_name.casefold() in existing_characters:
        continue
      index_entries.append({
          "name": operator_name,
          "game": game_code,
          "section": "Characters",
          "rarity": "Unrated",
          "subtitle": f"{game_code} · Version {version}" if version else game_code,
          "lore": "",
          "source_version": version,
      })

  for record in WEAPON_CATALOG_DESCRIPTIONS.get("AE", {}).values():
    if not isinstance(record, dict):
      continue
    weapon_name = str(record.get("name") or "").strip()
    if not weapon_name:
      continue
    weapon_key = ("AE", weapon_name)
    if weapon_key not in weapons_seen:
      weapons_seen[weapon_key] = {
          "name": weapon_name,
          "game": "AE",
          "section": _weapon_section_for_game("AE"),
          "rarity": "Unrated",
          "owners": [],
          "source_description": str(record.get("description") or "").strip(),
          "local_image": find_local_image(
              img_map, "AE", weapon_name, folder_hint="lightcone"
          ),
          "source_version": "1.7",
      }
    elif record.get("description") and not weapons_seen[weapon_key].get("source_description"):
      weapons_seen[weapon_key]["source_description"] = str(record.get("description") or "").strip()

  # Additional name-only armaments from the versioned roster file are indexed
  # even before optional lore, rarity and artwork are supplied.
  for game_code, roster in game_rosters.items():
    for weapon_name in roster.get("armaments", []):
      weapon_key = (game_code, weapon_name)
      if weapon_key not in weapons_seen:
        weapons_seen[weapon_key] = {
            "name": weapon_name,
            "game": game_code,
            "section": _weapon_section_for_game(game_code),
            "rarity": "Unrated",
            "owners": [],
            "source_description": "",
            "local_image": find_local_image(
                img_map, game_code, weapon_name, folder_hint="lightcone"
            ),
            "source_version": roster.get("version") or "",
        }

  for (_, wname), info in weapons_seen.items():
    info["subtitle"] = (
        ", ".join(info["owners"])
        if info["owners"]
        else f"Universal {info['section'][:-1]}"
    )
    info["lore"] = (
        str(info.get("source_description")).strip()
        if info.get("source_description")
        else get_weapon_desc(wname, info["owners"], info["game"])
    )
    info["weapon_description"] = info["lore"]
    if not info.get("local_image"):
      info["local_image"] = find_local_image(
          img_map, info["game"], wname, folder_hint="lightcone"
      )
    index_entries.append(info)
    artifact_pool[wname] = info

  for (_, sname), info in sets_seen.items():
    if normalize_section(info.get("section")) == "Curios":
      info["description"] = get_curio_description(sname, info)
      info["lore"] = info["description"]
    info["subtitle"] = (
        ", ".join(info["owners"])
        if info["owners"]
        else f"Universal {info['game']} Curio"
    )
    index_entries.append(info)
    artifact_pool[sname] = info

  # Add stable game/category-scoped identities and searchable aliases while
  # preserving legacy display names and player-save keys.
  from museum.catalog_integrity import canonical_catalog_id
  for entry in index_entries:
    entry["canonical_id"] = canonical_catalog_id(entry)
    entry.setdefault("canonical_name", entry.get("name", ""))
    if normalize_section(str(entry.get("section") or "")) == "Characters":
      slug = next((key for key, record in KNOWN_CHAR_DATA.items()
                   if record and norm_key(str(record[0])) == norm_key(str(entry.get("name") or ""))), "")
      aliases = [alias for alias, target in SLUG_ALIASES.items()
                 if target == slug and alias]
      if aliases:
        entry.setdefault("aliases", aliases)
  for name, info in artifact_pool.items():
    if isinstance(info, dict):
      info.setdefault("canonical_id", canonical_catalog_id({**info, "name": name}))
  result = (artifact_pool, index_entries)
  _REGISTRY_CACHE = (sig, result)
  return result
