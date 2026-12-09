from functools import lru_cache
import io
import os
import re
from urllib.parse import quote
from urllib.request import Request, urlopen
from museum.buff_research import (
  PAIR_SYNERGY_CAPS,
  get_active_pair_synergies,
  get_active_cross_game_bonds,
)

try:
  from PIL import Image, ImageDraw, ImageFont
except ImportError:
  Image = ImageDraw = ImageFont = None

GITHUB_OWNER_REPO = "Astrix2815/ASTRIX"
GITHUB_BRANCH = "main"
SUPPORTED_IMAGE_EXTS = (".jpg", ".png", ".webp", ".jpeg")

_ART_CACHE: dict[str, "Image.Image"] = {}
_NEGATIVE_ART_URLS: set[str] = set()

DISPLAY_NAMES: dict[str, str] = {
    "sw999": "Silver Wolf Lv.999",
    "silverwolf": "Silver Wolf",
    "danhengil": "Dan Heng • Imbibitor Lunae",
    "danhengpt": "Dan Heng • Permansor Terrae",
    "himekonova": "Himeko • Nova",
    "robinsummer": "Robin • Summeretto",
    "waveflair": "Aventurine • Waveflair",
    "theherta": "The Herta",
    "janedoe": "Jane Doe",
    "zhuyuan": "Zhu Yuan",
    "mblade": "Mortenax Blade",
    "firefly": "Firefly",
    "acheron": "Acheron",
    "aventurine": "Aventurine",
    "sunday": "Sunday",
    "robin": "Robin",
    "saber": "Saber",
    "archer": "Archer",
    "castorice": "Castorice",
    "phainon": "Phainon",
    "cyrene": "Cyrene",
    "sparkle": "Sparkle",
    "sparxie": "Sparxie",
    "hyacine": "Hyacine",
    "kafka": "Kafka",
    "aha": "Aeon ★ Aha",
    "feixiao": "Feixiao",
    "jingyuan": "Jing Yuan",
    "ruanmei": "Ruan Mei",
    "furina": "Furina",
    "neuvillette": "Neuvillette",
    "arlecchino": "Arlecchino",
    "mavuika": "Mavuika",
    "raiden": "Raiden Shogun",
    "zhongli": "Zhongli",
    "nahida": "Nahida",
    "shorekeeper": "The Shorekeeper",
    "camellya": "Camellya",
    "jinhsi": "Jinhsi",
    "changli": "Changli",
    "carlotta": "Carlotta",
    "miyabi": "Hoshimi Miyabi",
    "astra": "Astra Yao",
    "ellen": "Ellen Joe",
    "caesar": "Caesar King",
    "endministrator": "Endministrator",
    "laevatain": "Laevatain",
    "perlica": "Perlica",
}

# ==================== CHARACTER ABILITIES DATABASE ====================
# Key = slug viết thường không dấu cách/ký tự đặc biệt (vd: "danhengil", "firefly", "sunday")
CHARACTER_ABILITIES: dict[str, dict] = {
    # --- HSR ---
    "firefly": {
        "name": "Complete Combustion",
        "type": "Expedition",
        "desc": "+25% Coin income & +15% Rare+ drop luck on expeditions.",
        "buff": {"coin_mult": 0.25, "luck_mult": 0.15},
    },
    "acheron": {
        "name": "Slashed Dream",
        "type": "Fortune",
        "desc": "+30% Rare+ drop luck across Supply Crates & expeditions.",
        "buff": {"luck_mult": 0.30},
    },
    "aventurine": {
        "name": "All or Nothing",
        "type": "Economy",
        "desc": "+30% Coin income & +10% Rare+ drop luck.",
        "buff": {"coin_mult": 0.30, "luck_mult": 0.10},
    },
    "sunday": {
        "name": "Ode to Caress and Cicatrix",
        "type": "Support",
        "desc": "Amplifies all other team members' abilities by +20%.",
        "buff": {"team_amp": 0.20},
    },
    "robin": {
        "name": "Vox Harmonique",
        "type": "Synergy",
        "desc": "+0.15x flat Museum Synergy & +15% Coin income.",
        "buff": {"synergy_flat": 0.15, "coin_mult": 0.15},
    },
    "robinsummer": {
        "name": "Summer Concerto",
        "type": "Synergy",
        "desc": "+0.20x flat Museum Synergy & +15% Rare+ drop luck.",
        "buff": {"synergy_flat": 0.20, "luck_mult": 0.15},
    },
    "saber": {
        "name": "Excalibur",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition claim & +15% Coin income.",
        "buff": {"extra_drop": 1, "coin_mult": 0.15},
    },
    "archer": {
        "name": "Unlimited Blade Works",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition claim & +12% Rare+ luck.",
        "buff": {"extra_drop": 1, "luck_mult": 0.12},
    },
    "castorice": {
        "name": "Netherwing's Breath",
        "type": "Fortune",
        "desc": "+25% Rare+ drop luck & +0.10x flat Museum Synergy.",
        "buff": {"luck_mult": 0.25, "synergy_flat": 0.10},
    },
    "phainon": {
        "name": "Dawn of Amphoreus",
        "type": "Expedition",
        "desc": "+25% Coin income & +1 bonus fragment per expedition.",
        "buff": {"coin_mult": 0.25, "extra_drop": 1},
    },
    "cyrene": {
        "name": "This Love, Forever",
        "type": "Support",
        "desc": "Amplifies team abilities by +15% & +0.10x flat Synergy.",
        "buff": {"team_amp": 0.15, "synergy_flat": 0.10},
    },
    "sparkle": {
        "name": "A Thousand Faces",
        "type": "Economy",
        "desc": "+22% Coin income & +18% Rare+ drop luck.",
        "buff": {"coin_mult": 0.22, "luck_mult": 0.18},
    },
    "sparxie": {
        "name": "Flowery Showtime",
        "type": "Fortune",
        "desc": "+20% Rare+ drop luck & +15% Coin income.",
        "buff": {"luck_mult": 0.20, "coin_mult": 0.15},
    },
    "hyacine": {
        "name": "Little Ica's Breeze",
        "type": "Support",
        "desc": "+15% Coin income & +15% Rare+ drop luck.",
        "buff": {"coin_mult": 0.15, "luck_mult": 0.15},
    },
    "kafka": {
        "name": "Twilight Trill",
        "type": "Expedition",
        "desc": "+20% Coin income & +20% Rare+ drop luck.",
        "buff": {"coin_mult": 0.20, "luck_mult": 0.20},
    },
    "silverwolf": {
        "name": "System Override",
        "type": "Fortune",
        "desc": "+28% Rare+ drop luck on pulls and expeditions.",
        "buff": {"luck_mult": 0.28},
    },
    "sw999": {
        "name": "Lv.999 Root Access",
        "type": "Fortune",
        "desc": "+35% Rare+ drop luck & +1 bonus fragment per claim.",
        "buff": {"luck_mult": 0.35, "extra_drop": 1},
    },
    "aha": {
        "name": "Elation's Punchline",
        "type": "Wildcard",
        "desc": "+30% Rare+ drop luck, +20% Coins & +0.15x Synergy.",
        "buff": {"luck_mult": 0.30, "coin_mult": 0.20, "synergy_flat": 0.15},
    },
    "theherta": {
        "name": "Genius Society #83",
        "type": "Research",
        "desc": "+1 bonus fragment per expedition & +20% Rare+ luck.",
        "buff": {"extra_drop": 1, "luck_mult": 0.20},
    },
    "feixiao": {
        "name": "Flying Aureus",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition & +20% Coin income.",
        "buff": {"extra_drop": 1, "coin_mult": 0.20},
    },
    "jingyuan": {
        "name": "Lightning-Lord",
        "type": "Economy",
        "desc": "+25% Coin income & +10% Rare+ drop luck.",
        "buff": {"coin_mult": 0.25, "luck_mult": 0.10},
    },
    "danhengil": {
        "name": "Fulgurant Leap",
        "type": "Economy",
        "desc": "+25% Coin income & +0.10x flat Museum Synergy.",
        "buff": {"coin_mult": 0.25, "synergy_flat": 0.10},
    },
    "ruanmei": {
        "name": "Petals to Stream",
        "type": "Synergy",
        "desc": "+0.20x flat Museum Synergy & +15% Coin income.",
        "buff": {"synergy_flat": 0.20, "coin_mult": 0.15},
    },
    # --- GENSHIN IMPACT ---
    "furina": {
        "name": "Salon Solitaire",
        "type": "Synergy",
        "desc": "+0.20x flat Museum Synergy & +15% Coin income.",
        "buff": {"synergy_flat": 0.20, "coin_mult": 0.15},
    },
    "neuvillette": {
        "name": "Equitable Judgment",
        "type": "Economy",
        "desc": "+30% Coin income & +10% Rare+ drop luck.",
        "buff": {"coin_mult": 0.30, "luck_mult": 0.10},
    },
    "arlecchino": {
        "name": "Balemoon Rising",
        "type": "Fortune",
        "desc": "+25% Rare+ drop luck & +15% Coin income.",
        "buff": {"luck_mult": 0.25, "coin_mult": 0.15},
    },
    "mavuika": {
        "name": "Blazing Sun",
        "type": "Expedition",
        "desc": "+1 bonus fragment per expedition & +20% Coin income.",
        "buff": {"extra_drop": 1, "coin_mult": 0.20},
    },
    "raiden": {
        "name": "Musou Shinsetsu",
        "type": "Support",
        "desc": "Amplifies team abilities by +15% & +15% Coin income.",
        "buff": {"team_amp": 0.15, "coin_mult": 0.15},
    },
    "zhongli": {
        "name": "Planet Befall",
        "type": "Economy",
        "desc": "+25% Coin income & +0.10x flat Museum Synergy.",
        "buff": {"coin_mult": 0.25, "synergy_flat": 0.10},
    },
    "nahida": {
        "name": "Illusory Heart",
        "type": "Synergy",
        "desc": "+0.20x flat Museum Synergy & +15% Rare+ drop luck.",
        "buff": {"synergy_flat": 0.20, "luck_mult": 0.15},
    },
    # --- WUTHERING WAVES ---
    "shorekeeper": {
        "name": "Stellarealm",
        "type": "Support",
        "desc": "Amplifies all other team members' abilities by +20%.",
        "buff": {"team_amp": 0.20},
    },
    "camellya": {
        "name": "Ephemeral Blossom",
        "type": "Fortune",
        "desc": "+25% Rare+ drop luck & +15% Coin income.",
        "buff": {"luck_mult": 0.25, "coin_mult": 0.15},
    },
    "jinhsi": {
        "name": "Illuminous Epiphany",
        "type": "Economy",
        "desc": "+25% Coin income & +15% Rare+ drop luck.",
        "buff": {"coin_mult": 0.25, "luck_mult": 0.15},
    },
    "changli": {
        "name": "Radiance of Fealty",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition & +15% Rare+ luck.",
        "buff": {"extra_drop": 1, "luck_mult": 0.15},
    },
    "carlotta": {
        "name": "Fatal Finale",
        "type": "Economy",
        "desc": "+28% Coin income & +12% Rare+ drop luck.",
        "buff": {"coin_mult": 0.28, "luck_mult": 0.12},
    },
    # --- ZENLESS ZONE ZERO ---
    "miyabi": {
        "name": "Frostburn Slash",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition & +20% Rare+ luck.",
        "buff": {"extra_drop": 1, "luck_mult": 0.20},
    },
    "astra": {
        "name": "Cadenza of Stars",
        "type": "Support",
        "desc": "Amplifies team abilities by +18% & +0.12x flat Synergy.",
        "buff": {"team_amp": 0.18, "synergy_flat": 0.12},
    },
    "ellen": {
        "name": "Sharknami",
        "type": "Expedition",
        "desc": "+22% Coin income & +15% Rare+ drop luck.",
        "buff": {"coin_mult": 0.22, "luck_mult": 0.15},
    },
    "caesar": {
        "name": "Sons of Calydon",
        "type": "Synergy",
        "desc": "+0.18x flat Museum Synergy & +15% Coin income.",
        "buff": {"synergy_flat": 0.18, "coin_mult": 0.15},
    },
    # --- ARKNIGHTS: ENDFIELD ---
    "endministrator": {
        "name": "Originium Protocol",
        "type": "Command",
        "desc": "+20% Coin income, +20% Rare+ luck & +0.15x Synergy.",
        "buff": {"coin_mult": 0.20, "luck_mult": 0.20, "synergy_flat": 0.15},
    },
    "laevatain": {
        "name": "Twilight Flame",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition & +20% Coin income.",
        "buff": {"extra_drop": 1, "coin_mult": 0.20},
    },
    "perlica": {
        "name": "Endfield Logistics",
        "type": "Support",
        "desc": "Amplifies team abilities by +15% & +15% Coin income.",
        "buff": {"team_amp": 0.15, "coin_mult": 0.15},
    },
}

DEFAULT_ABILITY: dict = {
    "name": "Multiverse Resonance",
    "type": "Passive",
    "desc": "+10% Coin income & +10% Rare+ drop luck.",
    "buff": {"coin_mult": 0.10, "luck_mult": 0.10},
}

CHAR_ARMAMENT_PROFILES: dict[str, tuple[str, str, list[str]]] = {
    "arlecchino": ("dps", "high", ["Crimson Moon's Semblance", "White Tassel"]),
    "mavuika": ("dps", "high", ["A Thousand Blazing Suns", "Serpent Spine"]),
    "neuvillette": ("dps", "high", ["Tome of the Eternal Flow", "Prototype Amber"]),
    "miyabi": ("dps", "high", ["Hailstorm Shrine", "Fusion Compiler"]),
    "camellya": ("dps", "high", ["Red Spring", "Emerald of Genesis"]),
    "castorice": ("dps", "high", ["Make Farewells More Beautiful", "Sweat Now, Cry Less"]),
    "phainon": ("dps", "high", ["Thus Burns the Dawn", "On the Fall of an Aeon"]),
    "saber": ("dps", "high", ["Excalibur's Radiance", "A Thankless Coronation"]),
    "archer": ("dps", "high", ["The Hell Where Ideals Burn", "The Finale of a Lie"]),
    "laevatain": ("dps", "high", ["Twilight Flame Armament"]),
    "ellen": ("dps", "high", ["Deep Sea Visitor"]),
    "carlotta": ("dps", "high", ["The Last Dance"]),
    "jinhsi": ("dps", "high", ["Ages of Harvest"]),
    "changli": ("dps", "high", ["Blazing Brilliance"]),
    "firefly": ("dps", "moderate", ["Whereabouts Should Dreams Rest", "On the Fall of an Aeon"]),
    "acheron": ("dps", "moderate", ["Along the Passing Shore", "Good Night and Sleep Well"]),
    "feixiao": ("dps", "moderate", ["I Venture Forth to Hunt", "Cruising in the Stellar Sea"]),
    "jingyuan": ("dps", "moderate", ["Before Dawn", "Today Is Another Peaceful Day"]),
    "danhengil": ("dps", "moderate", ["Brighter Than the Sun", "On the Fall of an Aeon"]),
    "theherta": ("dps", "moderate", ["Into the Unreachable Veil", "Today Is Another Peaceful Day"]),
    "kafka": ("subdps", "moderate", ["Patience Is All You Need", "Why Does the Ocean Sing"]),
    "silverwolf": ("subdps", "moderate", ["Incessant Rain", "Before the Tutorial Mission Starts"]),
    "sw999": ("subdps", "moderate", ["Admin Overflow Override", "Before the Tutorial Mission Starts"]),
    "furina": ("subdps", "moderate", ["Splendor of Tranquil Waters", "Fleuve Cendre Ferryman"]),
    "raiden": ("subdps", "moderate", ["Engulfing Lightning", "The Catch"]),
    "shorekeeper": ("support", "low", ["Stellar Symphony", "Variation"]),
    "robin": ("support", "low", ["Flowing Nightglow", "For Tomorrow's Journey"]),
    "robinsummer": ("support", "low", ["Rise and Sing", "Long May Rainbows Adorn the Sky"]),
    "sunday": ("support", "low", ["A Grounded Ascent", "But the Battle Isn't Over"]),
    "sparkle": ("support", "low", ["Earthly Escapade", "Dance! Dance! Dance!"]),
    "ruanmei": ("support", "low", ["Past Self in Mirror", "Memories of the Past"]),
    "aventurine": ("support", "low", ["Inherently Unjust Destiny", "Moment of Victory"]),
    "cyrene": ("support", "low", ["This Love, Forever", "Victory In a Blink"]),
    "zhongli": ("support", "low", ["Vortex Vanquisher", "Black Tassel"]),
    "nahida": ("support", "low", ["A Thousand Floating Dreams", "Sacrificial Fragments"]),
    "astra": ("support", "low", ["Elegant Vanity"]),
    "caesar": ("support", "low", ["Tusks of Fury"]),
    "endministrator": ("support", "low", ["Originium Protocol Armament"]),
    "perlica": ("support", "low", ["Endfield Logistics Armament"]),
}

OVERPERFORMING_ARMAMENTS: dict[str, dict[str, float | str]] = {
    "crimsonmoonssemblance": {
        "label": "Standout BIS (Bond of Life Spike)",
        "coin_mult": 0.16,
        "luck_mult": 0.12,
        "synergy_flat": 0.08,
        "extra_drop": 0,
    },
    "athousandblazingsuns": {
        "label": "Standout BIS (Burst & ATK Spike)",
        "coin_mult": 0.16,
        "luck_mult": 0.12,
        "synergy_flat": 0.08,
        "extra_drop": 0,
    },
    "hailstormshrine": {
        "label": "Standout BIS (Frostburn Spike)",
        "coin_mult": 0.16,
        "luck_mult": 0.14,
        "synergy_flat": 0.08,
        "extra_drop": 1,
    },
    "makefarewellsmorebeautiful": {
        "label": "Standout BIS (HP & DEF Ignore Spike)",
        "coin_mult": 0.15,
        "luck_mult": 0.12,
        "synergy_flat": 0.08,
        "extra_drop": 0,
    },
    "thusburnsthedawn": {
        "label": "Standout BIS (Blazing Sun Spike)",
        "coin_mult": 0.16,
        "luck_mult": 0.12,
        "synergy_flat": 0.08,
        "extra_drop": 0,
    },
    "redspring": {
        "label": "Standout BIS (Basic/Concerto Spike)",
        "coin_mult": 0.15,
        "luck_mult": 0.12,
        "synergy_flat": 0.08,
        "extra_drop": 0,
    },
}


def _norm_slug(slug: str) -> str:
  return re.sub(r"[^a-z0-9]", "", (slug or "").strip().lower())


_DISPLAY_NAME_TO_KEY = {
    _norm_slug(display_name): key
    for key, display_name in DISPLAY_NAMES.items()
}


def _character_key(name: str) -> str:
  """Accept either an internal slug/alias or the character's display name."""
  normalized = _norm_slug(name)
  return _DISPLAY_NAME_TO_KEY.get(normalized, normalized)


def format_character_display_name(raw_name: str) -> str:
  cleaned = (raw_name or "").strip()
  if not cleaned:
    return "Unknown"
  key = _norm_slug(cleaned)
  if key in DISPLAY_NAMES:
    return DISPLAY_NAMES[key]
  if cleaned.islower() or "_" in cleaned or "-" in cleaned:
    return cleaned.replace("_", " ").replace("-", " ").title()
  return cleaned


def get_character_ability(slug: str) -> dict:
  clean = _character_key(slug)
  return CHARACTER_ABILITIES.get(clean, DEFAULT_ABILITY)


def evaluate_slot_loadout(
    char_slug: str, armament_name: str | None = None
) -> dict:
  c_slug = _character_key(char_slug)
  w_slug = _norm_slug(armament_name)
  role, sig_gap, sig_list = CHAR_ARMAMENT_PROFILES.get(
      c_slug, ("dps", "moderate", [])
  )

  if not w_slug:
    return {
        "equipped": False,
        "match_type": "none",
        "label": "No Armament",
        "role": role,
        "sig_gap": sig_gap,
        "buff": {
            "coin_mult": 0.0,
            "luck_mult": 0.0,
            "synergy_flat": 0.0,
            "extra_drop": 0,
        },
    }

  norm_sigs = [_norm_slug(w) for w in sig_list if w]
  is_primary_bis = bool(norm_sigs and w_slug == norm_sigs[0])
  is_alt_bis = bool(w_slug in norm_sigs[1:])

  if is_primary_bis:
    if role == "dps" and sig_gap == "high":
      buff = {
          "coin_mult": 0.15,
          "luck_mult": 0.12,
          "synergy_flat": 0.08,
          "extra_drop": 1,
      }
      match_type, label = "bis_high", "BIS Signature (High Impact)"
    elif role == "support" or sig_gap == "low":
      buff = {
          "coin_mult": 0.05,
          "luck_mult": 0.05,
          "synergy_flat": 0.08,
          "extra_drop": 0,
      }
      match_type, label = "bis_low", "Signature (Low Gap)"
    else:
      buff = {
          "coin_mult": 0.09,
          "luck_mult": 0.08,
          "synergy_flat": 0.05,
          "extra_drop": 0,
      }
      match_type, label = "bis_moderate", "Signature (Moderate Gap)"
  elif is_alt_bis:
    buff = {
        "coin_mult": 0.04,
        "luck_mult": 0.04,
        "synergy_flat": 0.02,
        "extra_drop": 0,
    }
    match_type, label = "alt_match", "Alt / F2P Match"
  else:
    buff = {
        "coin_mult": 0.02,
        "luck_mult": 0.02,
        "synergy_flat": 0.0,
        "extra_drop": 0,
    }
    match_type, label = "off_meta", "Off-Set Armament"

  standout = OVERPERFORMING_ARMAMENTS.get(w_slug)
  if standout and is_primary_bis:
    buff = {
        "coin_mult": max(
            buff["coin_mult"], float(standout.get("coin_mult", 0.0))
        ),
        "luck_mult": max(
            buff["luck_mult"], float(standout.get("luck_mult", 0.0))
        ),
        "synergy_flat": max(
            buff["synergy_flat"], float(standout.get("synergy_flat", 0.0))
        ),
        "extra_drop": max(
            buff["extra_drop"], int(standout.get("extra_drop", 0))
        ),
    }
    match_type = "overperforming"
    label = str(standout.get("label", "Overperforming Signature"))

  special_bond = None
  if is_primary_bis:
    special_bond = {
        "name": "Perfect Synchronization",
        "title": "ASTRAL RESONANCE · SPECIAL BOND",
        "description": "Character × Signature Armament",
        "visual_effect": "A signature-link glow frames the character and weapon.",
        "effect_type": "collection_visual",
    }

  return {
      "equipped": True,
      "match_type": match_type,
      "label": label,
      "role": role,
      "sig_gap": sig_gap,
      "special_bond": special_bond,
      "buff": buff,
  }


def compute_team_loadout_buffs(
    team_slugs: list[str], equipped_armaments: dict[str, str] | None = None
) -> dict:
  raw_eq_map = equipped_armaments if isinstance(equipped_armaments, dict) else {}
  # Saved keys are display names (e.g. "Silver Wolf Lv.999"), while team
  # entries are normalized slugs. Normalize both sides before loadout lookup.
  eq_map = {
      _character_key(str(key)): value
      for key, value in raw_eq_map.items()
      if value
  }
  unique_slugs = []
  for s in team_slugs or []:
    c = _character_key(s)
    if c and c not in unique_slugs:
      unique_slugs.append(c)
  unique_slugs = unique_slugs[:4]

  total_coin = 0.0
  total_luck = 0.0
  total_synergy = 0.0
  total_extra_drop = 0
  team_amp = 0.0
  slot_details = []

  for idx, slug in enumerate(unique_slugs):
    ab = get_character_ability(slug)
    b = ab.get("buff", {})
    wep = eq_map.get(slug) or eq_map.get(str(idx + 1))
    loadout = evaluate_slot_loadout(slug, wep)
    wb = loadout["buff"]

    total_coin += float(b.get("coin_mult", 0.0)) + float(
        wb.get("coin_mult", 0.0)
    )
    total_luck += float(b.get("luck_mult", 0.0)) + float(
        wb.get("luck_mult", 0.0)
    )
    total_synergy += float(b.get("synergy_flat", 0.0)) + float(
        wb.get("synergy_flat", 0.0)
    )
    total_extra_drop += int(b.get("extra_drop", 0)) + int(
        wb.get("extra_drop", 0)
    )
    team_amp += float(b.get("team_amp", 0.0))

    slot_details.append({
        "slot": idx + 1,
        "slug": slug,
        "armament": wep,
        "ability": ab,
        "loadout": loadout,
    })

  # Source-backed original-game synergies are translated into small ASTRIX
  # Museum bonuses. The source confirms the mechanic/pairing; these values
  # are ASTRIX balance numbers and are never copied from combat percentages.
  active_pairs = get_active_pair_synergies(unique_slugs)
  active_cross_game_bonds = get_active_cross_game_bonds(unique_slugs)
  pair_totals = {
      "coin_mult": 0.0,
      "luck_mult": 0.0,
      "synergy_flat": 0.0,
      "extra_drop": 0,
  }
  for rule in active_pairs:
    for key in pair_totals:
      value = rule.get("buff", {}).get(key, 0)
      pair_totals[key] += int(value) if key == "extra_drop" else float(value)

  pair_bonus = {
      key: min(float(PAIR_SYNERGY_CAPS.get(key, value)), float(value))
      if key != "extra_drop"
      else min(int(PAIR_SYNERGY_CAPS.get(key, value)), int(value))
      for key, value in pair_totals.items()
  }

  amp_mult = 1.0 + team_amp
  return {
      "coin_mult": round(total_coin * amp_mult + pair_bonus["coin_mult"], 4),
      "luck_mult": round(total_luck * amp_mult + pair_bonus["luck_mult"], 4),
      "synergy_flat": round(total_synergy * amp_mult + pair_bonus["synergy_flat"], 4),
      "extra_drop": total_extra_drop + pair_bonus["extra_drop"],
      "team_amp": round(team_amp, 4),
      "pair_bonus": pair_bonus,
      "pair_synergies": [
          {
              "id": rule["id"],
              "name": rule["name"],
              "game": rule["game"],
              "description": rule["description"],
              "museum_effect": rule["museum_effect"],
              "source_url": rule["source_url"],
          }
          for rule in active_pairs
      ],
      "cross_game_bonds": [
          {
              "id": bond["id"],
              "name": bond["name"],
              "games": bond["games"],
              "shared_theme": bond["shared_theme"],
              "special_effect": bond["special_effect"],
              "effect_type": bond["effect_type"],
          }
          for bond in active_cross_game_bonds
      ],
      "slots": slot_details,
  }


def get_team_buffs(team_slugs: list[str]) -> dict:
  full = compute_team_loadout_buffs(team_slugs, equipped_armaments={})
  return {
      "coin_mult": full["coin_mult"],
      "luck_mult": full["luck_mult"],
      "synergy_flat": full["synergy_flat"],
      "extra_drop": full["extra_drop"],
      "team_amp": full["team_amp"],
  }


@lru_cache(maxsize=32)
def _load_font(size: int, bold: bool = False):
  if ImageFont is None:
    return None
  candidates = (
      [
          "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
          "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
          "C:/Windows/Fonts/arialbd.ttf",
      ]
      if bold
      else [
          "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
          "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
          "C:/Windows/Fonts/arial.ttf",
      ]
  )
  for fp in candidates:
    if os.path.isfile(fp):
      try:
        return ImageFont.truetype(fp, size=size)
      except Exception:
        continue
  return ImageFont.load_default()


def _wrap_text(text: str, max_chars: int = 34, max_lines: int = 3) -> list[str]:
  words = (text or "").split()
  if not words:
    return []
  lines = []
  cur = ""
  for w in words:
    cand = f"{cur} {w}".strip() if cur else w
    if len(cand) <= max_chars:
      cur = cand
    else:
      if cur:
        lines.append(cur)
      cur = w
      if len(lines) >= max_lines:
        break
  if cur and len(lines) < max_lines:
    lines.append(cur)
  if len(lines) == max_lines and len(" ".join(words)) > len(" ".join(lines)):
    lines[-1] = lines[-1][: max(0, max_chars - 3)] + "..."
  return lines


def _load_art_image(item: dict) -> "Image.Image | None":
  img_path = item.get("image_path")
  if img_path and os.path.isfile(img_path):
    cache_key = f"local:{img_path}:{os.path.getmtime(img_path)}"
    if cache_key in _ART_CACHE:
      return _ART_CACHE[cache_key].copy()
    try:
      with Image.open(img_path) as im:
        rgba = im.convert("RGBA")
        _ART_CACHE[cache_key] = rgba
        return rgba.copy()
    except Exception as exc:
      print(
          f"[ASTRIX][render_team_banner] Failed opening local {img_path}: {exc}"
      )

  raw_name = (item.get("name") or "").strip()
  slug = _norm_slug(raw_name)
  if not slug:
    return None

  game = (item.get("game") or "hsr").strip().lower()
  remote_key = f"remote:{game}:{slug}"
  if remote_key in _ART_CACHE:
    return _ART_CACHE[remote_key].copy()

  clean_parts = re.findall(r"[A-Za-z0-9]+", raw_name)
  stems = []
  for cand in (
      slug,
      "".join(clean_parts),
      "".join(p[:1].upper() + p[1:] for p in clean_parts),
  ):
    if cand and cand not in stems:
      stems.append(cand)

  games_to_try = [g for g in (game, "hsr", "gi", "wuwa", "zzz", "ae") if g]
  raw_base = (
      f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}"
  )

  for g in games_to_try:
    for stem in stems[:2]:
      for ext in SUPPORTED_IMAGE_EXTS:
        url = f"{raw_base}/images/{g}/character/{quote(stem + ext)}"
        if url in _NEGATIVE_ART_URLS:
          continue
        try:
          req = Request(url, headers={"User-Agent": "ASTRIX-Bot/1.0"})
          with urlopen(req, timeout=1.5) as resp:
            if resp.status == 200:
              data = resp.read()
              if data:
                with Image.open(io.BytesIO(data)) as im:
                  rgba = im.convert("RGBA")
                  _ART_CACHE[remote_key] = rgba
                  return rgba.copy()
        except Exception:
          _NEGATIVE_ART_URLS.add(url)
          continue

  return None


def render_team_banner(
    entries: list[dict], max_slots: int = 4
) -> io.BytesIO:
  if Image is None or ImageDraw is None or ImageFont is None:
    raise RuntimeError(
        "Pillow (`PIL`) is not installed yet. Add `Pillow` to"
        " requirements.txt and redeploy."
    )

  card_w, card_h = 280, 390
  gap = 18
  padding = 20
  total_w = padding * 2 + max_slots * card_w + (max_slots - 1) * gap
  total_h = padding * 2 + card_h

  rarity_colors = {
      "Mythic": (239, 68, 68),
      "Legendary": (245, 197, 66),
      "Epic": (168, 85, 247),
      "Rare": (59, 130, 246),
      "Uncommon": (34, 197, 94),
      "Common": (156, 163, 175),
  }

  canvas = Image.new("RGBA", (total_w, total_h), (20, 22, 28, 255))
  draw = ImageDraw.Draw(canvas)
  font_badge = _load_font(12, bold=True)
  font_title = _load_font(17, bold=True)
  font_sub = _load_font(13, bold=True)
  font_desc = _load_font(12, bold=False)

  for idx in range(max_slots):
    x0 = padding + idx * (card_w + gap)
    y0 = padding
    x1 = x0 + card_w
    y1 = y0 + card_h

    item = entries[idx] if idx < len(entries) else {"empty": True}
    if item.get("empty"):
      draw.rounded_rectangle(
          [x0, y0, x1, y1],
          radius=16,
          fill=(32, 35, 44, 255),
          outline=(75, 85, 99, 255),
          width=2,
      )
      draw.text(
          (x0 + 76, y0 + 182),
          f"EMPTY SLOT {idx + 1}",
          fill=(156, 163, 175),
          font=font_title,
      )
      continue

    rarity = item.get("rarity", "Common")
    border_col = rarity_colors.get(rarity, (156, 163, 175))
    draw.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=16,
        fill=(30, 33, 42, 255),
        outline=border_col,
        width=4,
    )

    art_box = (x0 + 14, y0 + 14, x1 - 14, y0 + 236)
    draw.rounded_rectangle(art_box, radius=10, fill=(22, 24, 30, 255))

    art = _load_art_image(item)
    if art is not None:
      try:
        target_w = art_box[2] - art_box[0]
        target_h = art_box[3] - art_box[1]
        art.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
        paste_x = art_box[0] + (target_w - art.width) // 2
        paste_y = art_box[1] + (target_h - art.height) // 2
        canvas.alpha_composite(art, (paste_x, paste_y))
      except Exception as exc:
        print(f"[ASTRIX][render_team_banner] Composite error: {exc}")
        draw.text(
            (x0 + 88, y0 + 115),
            "NO IMAGE",
            fill=(120, 125, 135),
            font=font_sub,
        )
    else:
      draw.text(
          (x0 + 88, y0 + 115), "NO IMAGE", fill=(120, 125, 135), font=font_sub
      )

    draw.rounded_rectangle(
        [x0 + 18, y0 + 18, x0 + 128, y0 + 38],
        radius=6,
        fill=(15, 17, 22, 225),
    )
    draw.text(
        (x0 + 24, y0 + 22),
        f"SLOT {idx + 1} • {item.get('game', 'HSR')}",
        fill=border_col,
        font=font_badge,
    )

    name_txt = format_character_display_name(
        str(item.get("name", "Unknown"))
    )[:25]
    ab_name = f"Skill: {item.get('ability_name', 'Passive')}"[:32]
    ab_lines = _wrap_text(
        item.get("ability_desc", ""), max_chars=34, max_lines=2
    )
    wep_txt = str(item.get("armament") or "").strip()

    draw.text(
        (x0 + 16, y0 + 245), name_txt, fill=(255, 255, 255), font=font_title
    )
    draw.text(
        (x0 + 16, y0 + 269), ab_name, fill=border_col, font=font_sub
    )
    cur_y = y0 + 290
    for line in ab_lines:
      draw.text(
          (x0 + 16, cur_y),
          line,
          fill=(209, 213, 219),
          font=font_desc,
      )
      cur_y += 16
    if wep_txt:
      draw.text(
          (x0 + 16, y0 + 334),
          f"Armament: {wep_txt[:24]}",
          fill=(253, 224, 71),
          font=font_desc,
      )

  buf = io.BytesIO()
  canvas.save(buf, format="PNG")
  buf.seek(0)
  return buf
