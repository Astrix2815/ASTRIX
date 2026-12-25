"""External build-guide directory for all supported ASTRIX games.

Only source-listed character names and profile routes are indexed here. This
module does not invent weapons, equipment or stat recommendations; detailed
pairings remain in museum.catalog.KNOWN_CHAR_DATA until individually reviewed.
"""
from __future__ import annotations

import os
import re
import unicodedata
from urllib.parse import quote_plus

from museum.build_data import BUILD_CHANNELS


def get_build_game_for_channel(channel_id=None, parent_channel_id=None):
    """Return the game assigned to a channel or its parent thread channel."""
    try:
        direct_id = int(channel_id or 0)
    except (TypeError, ValueError):
        direct_id = 0
    if direct_id in BUILD_CHANNELS:
        return BUILD_CHANNELS[direct_id]
    try:
        parent_id = int(parent_channel_id or 0)
    except (TypeError, ValueError):
        parent_id = 0
    return BUILD_CHANNELS.get(parent_id)


def is_build_game_channel(channel_id=None, parent_channel_id=None, game_code=None):
    """Return whether a supported public Build Data command may run.

    The per-game channel IDs below describe the developer's own server layout;
    Discord channel IDs are not portable between guilds. Public bot commands
    must therefore not require a server to recreate those private channel IDs.
    The command name already selects the game, so any channel is valid.
    """
    expected = str(game_code or "").strip().upper()
    return expected in {"HSR", "GI", "WUWA", "ZZZ", "AE"}


GAME_GUIDE_SOURCES = {
    "HSR": {"name": "Honkai: Star Rail", "source": "Prydwen",
            "index_url": "https://www.prydwen.gg/star-rail/characters",
            "profile_base": "https://www.prydwen.gg/star-rail/characters/",
            "updated": "2026-11-28",
            "equipment": "Light Cones and Relics / Planar Ornaments"},
    "GI": {"name": "Genshin Impact", "source": "KeqingMains",
           "index_url": "https://www.prydwen.gg/genshin-impact/characters",
           "profile_base": "https://www.prydwen.gg/genshin-impact/characters/",
           "updated": "2026-12-17",
           "equipment": "Weapons and Artifact Sets"},
    "WUWA": {"name": "Wuthering Waves", "source": "WaveKit",
             "index_url": "https://www.prydwen.gg/wuthering-waves/characters",
             "profile_base": "https://www.prydwen.gg/wuthering-waves/characters/",
             "updated": "2026-12-04",
             "equipment": "Weapons and Echo Sets"},
    "ZZZ": {"name": "Zenless Zone Zero", "source": "Zenless Builds",
            "index_url": "https://www.prydwen.gg/zenless/characters",
            "profile_base": "https://www.prydwen.gg/zenless/characters/",
            "updated": "2026-12-06",
            "equipment": "W-Engines and Drive Discs"},
    "AE": {"name": "Arknights: Endfield", "source": "Endfield Build",
           "index_url": "https://www.enfieldbuild.com/builds",
           "profile_base": "https://www.enfieldbuild.com/characters/",
           "updated": "2026-11-30",
           "equipment": "Weapons and Gear Sets"},
}

# Playable/source-listed names at the update dates above. Explicit future-patch
# placeholders from the Wuthering Waves and Genshin directories are excluded.
_ROSTER_TEXT = {
"HSR": """Acheron|Aglaea|Aha|Anaxa|Archer|Argenti|Arlan|Ashveil|Asta|Aventurine|Aventurine Waveflair|Bailu|Black Swan|Blade|Boothill|Bronya|Castorice|Cerydra|Cipher|Clara|Cyrene|Dan Heng|Dan Heng Imbibitor Lunae|Dan Heng Permansor Terrae|Dr Ratio|Evanescia|Feixiao|Firefly|Fu Xuan|Gallagher|Gepard|Gilgamesh|Guinaifen|Hanya|Herta|Himeko|Himeko Nova|Hook|Huohuo|Hyacine|Hysilens|Jade|Jiaoqiu|Jing Yuan|Jingliu|Kafka|Lingsha|Luka|Luocha|Lynx|March 7th|March 7th Evernight|March 7th The Hunt|Misha|Mortenax Blade|Moze|Mydei|Natasha|Pearl|Pela|Phainon|Qingque|Rappa|Rin Tohsaka|Robin|Robin Summeretto|Ruan Mei|Saber|Sampo|Seele|Serval|Silver Wolf|Silver Wolf Lv 999|Sparkle|Sparxie|Sunday|Sushang|The Dahlia|The Herta|Tingyun|Tingyun Fugue|Topaz and Numby|Trailblazer Destruction|Trailblazer Elation|Trailblazer Harmony|Trailblazer Preservation|Trailblazer Remembrance|Tribbie|Welt|Xueyi|Yanqing|Yao Guang|Yukong|Yunli""",
"GI": """Aino|Albedo|Alhaitham|Aloy|Alyosha|Amber|Arataki Itto|Arlecchino|Baizhu|Barbara|Beidou|Bennett|Candace|Charlotte|Chasca|Chevreuse|Chiori|Chongyun|Citlali|Clorinde|Collei|Columbina|Cyno|Dahlia|Dehya|Diluc|Diona|Dori|Durin|Emilie|Escoffier|Eula|Faruzan|Fischl|Flins|Freminet|Furina|Gaming|Ganyu|Gorou|Hu Tao|Iansan|Ifa|Illuga|Ineffa|Jahoda|Jean|Kachina|Kaedehara Kazuha|Kaeya|Kamisato Ayaka|Kamisato Ayato|Kaveh|Keqing|Kinich|Kirara|Klee|Kujou Sara|Kuki Shinobu|Lan Yan|Lauma|Layla|Linnea|Lisa|Lohen|Lynette|Lyney|Mavuika|Mika|Mitya|Mona|Mualani|Nahida|Navia|Nefer|Neuvillette|Nicole|Nilou|Ningguang|Noelle|Odette|Ororon|Prune|Qiqi|Raiden Shogun|Razor|Rosaria|Sandrone|Sangonomiya Kokomi|Sayu|Sethos|Shenhe|Shikanoin Heizou|Sigewinne|Skirk|Sucrose|Tartaglia|Thoma|Tighnari|Traveler Anemo|Traveler Cryo|Traveler Dendro|Traveler Electro|Traveler Geo|Traveler Hydro|Traveler Pyro|Valeriy|Varesa|Varka|Venti|Vesna|Vodyanitsa|Wanderer|Wriothesley|Xiangling|Xianyun|Xiao|Xilonen|Xingqiu|Xinyan|Yae Miko|Yanfei|Yaoyao|Yelan|Yoimiya|Yumemizuki Mizuki|Yun Jin|Zhongli|Zibai|Anastasya|Danica""",
"WUWA": """Aalto|Aemeath|Augusta|Baizhi|Brant|Buling|Calcharo|Camellya|Cantarella|Carlotta|Cartethyia|Changli|Chisa|Chixia|Ciaccona|Danjin|Denia|Encore|Galbrena|Hiyuki|Hsin|Iuno|Jianxin|Jingran|Jinhsi|Jiyan|Lily|Lingyang|Lucilla|Lucy|Lumi|Lupa|Luuk Herssen|Lynae|Mornye|Mortefi|Phoebe|Phrolova|Qingxiao|Qiuyuan|Rebecca|Roccia|Rover Aero|Rover Electro|Rover Havoc|Rover Spectro|Sanhua|Sigrika|Suisui|Suoming|Taoqi|The Shorekeeper|Verina|Xiangli Yao|Yangyang|Yangyang Xuanling|Yinlin|Youhu|Yuanwu|Zani|Zhezhi""",
"ZZZ": """Alice|Anby|Anby Soldier 0|Anton|Aria|Astra Yao|Banyue|Ben|Billy|Billy Starlight|Burnice|Caesar|Cecilia|Cissia|Claret|Corin|Dialyn|Ellen|Evelyn|Grace|Harumasa|Hugie|Hugo|Jane Doe|Ju Fufu|Koleda|Lighter|Lucia|Lucy|Lycaon|Manato|Miyabi|Nangong Yu|Nekomata|Nicole|Norma|Orphie and Magus|Pan Yinhu|Phoenix|Piper|Promeia|Pulchra|Pyrois|Qingyi|Remielle|Rina|Roxy|Seed|Seth|Severian|Sigrid|Soldier 11|Soukaku|Sunbringer|Sunna|The Storyteller|Trigger|Velina|Vivian|Yanagi|Ye Shunguang|Yidhari|Yixuan|Yuzuha|Zhao|Zhu Yuan""",
"AE": """Akekuri|Alesh|Antal|Arcane|Arclight|Ardelia|Argent Flow|Avywenna|Camille|Catcher|Chen Qianyu|Da Pan|Ember|Endministrator|Estella|Fluorite|Gilberta|Kay|Laevatain|Last Rite|Lifeng|Liino|Mi Fu|Mimino|Perlica|Pogranichnik|Purrchena|Rossi|Si|Snowshine|Tangtang|Typhoeus|Wulfgard|Xaihi|Yvonne|Zhuang Fangyi"""
}

GUIDE_ROSTERS = {
    game: tuple(name.strip() for name in raw.split("|") if name.strip())
    for game, raw in _ROSTER_TEXT.items()
}


_GAME_PREFIXES = {
    "hsr": "HSR", "star rail": "HSR",
    "gi": "GI", "genshin": "GI", "genshin impact": "GI",
    "wuwa": "WUWA", "wuthering waves": "WUWA",
    "zzz": "ZZZ", "zenless": "ZZZ", "zenless zone zero": "ZZZ",
    "ae": "AE", "endfield": "AE", "arknights endfield": "AE",
}
_NAME_ALIASES = {
    "Hoshimi Miyabi": ("ZZZ", "Miyabi"),
    "Miyabi": ("ZZZ", "Miyabi"),
    "Silver Wolf Lv.999": ("HSR", "Silver Wolf Lv 999"),
    "Robin • Summeretto": ("HSR", "Robin Summeretto"),
    "RobinSummeretto": ("HSR", "Robin Summeretto"),
    "robinsummer": ("HSR", "Robin Summeretto"),
    "Aventurine • Waveflair": ("HSR", "Aventurine Waveflair"),
    "Himeko • Nova": ("HSR", "Himeko Nova"),
    "Dan Heng • Imbibitor Lunae": ("HSR", "Dan Heng Imbibitor Lunae"),
    "Dan Heng • Permansor Terrae": ("HSR", "Dan Heng Permansor Terrae"),
}

def _key(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", value.lower())


_NORMALIZED_NAME_ALIASES = {
    _key(alias): target for alias, target in _NAME_ALIASES.items()
}


def _legacy_catalog_build_data(profile: dict) -> dict | None:
    """Return source-catalogued Light Cones / Relics for this exact game + character.

    This bridges the older KNOWN_CHAR_DATA archive into the newer Build UI
    without converting source-game references into ASTRIX fit scores.
    """
    try:
        from museum.catalog import GAME_BY_SLUG, KNOWN_CHAR_DATA
    except Exception:
        return None

    def key(value: str) -> str:
        return "".join(
            ch for ch in str(value or "").casefold()
            if ch.isalnum()
        )

    target_name = key(profile.get("name"))
    target_slug = key(profile.get("slug"))
    target_game = str(profile.get("game") or "").upper()
    for slug, record in KNOWN_CHAR_DATA.items():
        if not isinstance(record, (tuple, list)) or len(record) < 3:
            continue
        record_game = str(GAME_BY_SLUG.get(slug, "HSR")).upper()
        if record_game != target_game:
            continue
        # Some legacy entries use a display alias (e.g. Hoshimi Miyabi)
        # while the roster uses a short canonical name (Miyabi). Match both
        # within the already-verified game namespace.
        if key(slug) == target_slug or key(record[0]) == target_name:
            return {
                "name": str(record[0]),
                "weapons": tuple(str(item) for item in (record[1] or ()) if str(item).strip()),
                "equipment_sets": tuple(str(item) for item in (record[2] or ()) if str(item).strip()),
                "description": str(record[3] or "") if len(record) > 3 else "",
            }
    return None



def discover_uploaded_roster_names(root: str | None = None) -> dict[str, tuple[str, ...]]:
    """Discover new character portraits from top-level game folders.

    Upload <game-code>/<character-name>.png (or jpg/webp) and the name is
    added to the Build Guide directory on the next bot start when the filename
    has a known alias, an explicit word separator, or CamelCase. Opaque
    one-word slugs must be registered explicitly to avoid false characters.
    Unverified weapon families remain blocked from compatibility recommendations.
    """
    root = root or os.path.dirname(os.path.dirname(__file__))
    extensions = {".png", ".jpg", ".jpeg", ".webp"}
    aliases = {
        # HSR display variants whose image filenames are short Path/form slugs.
        "kazuha": "Kaedehara Kazuha",
        "mblade": "Mortenax Blade",
        "robinsummer": "Robin Summeretto",
        "waveflair": "Aventurine Waveflair",
        "sw999": "Silver Wolf Lv 999",
        "danhengil": "Dan Heng Imbibitor Lunae",
        "danhengpt": "Dan Heng Permansor Terrae",
        "elation": "Trailblazer Elation",
        "evernight": "March 7th Evernight",
        "fugue": "Tingyun Fugue",
        "harmony": "Trailblazer Harmony",
        "remembrance": "Trailblazer Remembrance",
        "rin": "Rin Tohsaka",
        "anemotraveler": "Traveler Anemo",
        "cryotraveler": "Traveler Cryo",
        "dendrotraveler": "Traveler Dendro",
        "electrotraveler": "Traveler Electro",
        "geotraveler": "Traveler Geo",
        "hydrotraveler": "Traveler Hydro",
        "pyrotraveler": "Traveler Pyro",
        # ZZZ artwork files often use full Agent names rather than roster names.
        "alexandrinasebastianerina": "Rina",
        "alicethymefield": "Alice",
        "anbydemara": "Anby",
        "antonivanov": "Anton",
        "asabaharumasa": "Harumasa",
        "benbigger": "Ben",
        "billykid": "Billy",
        "billystarlight": "Billy Starlight",
        "burnicewhite": "Burnice",
        "caesarking": "Caesar",
        "claretflint": "Claret",
        "corinwickes": "Corin",
        "ellenjoe": "Ellen",
        "evelynchevalier": "Evelyn",
        "gracehoward": "Grace",
        "hoshimimiyabi": "Miyabi",
        "hugovlad": "Hugo",
        "koledabelobog": "Koleda",
        "komanomanato": "Manato",
        "luciaelowen": "Lucia",
        "nekomiyamananekomata": "Nekomata",
        "nicoledemara": "Nicole",
        "normahollowell": "Norma",
        "orphiemagnussonmagus": "Orphie and Magus",
        "piperwheel": "Piper",
        "pulchrafellini": "Pulchra",
        "sethlowell": "Seth",
        "soldier0anby": "Anby Soldier 0",
        "tsukishiroyanagi": "Yanagi",
        "ukinamiyuzuha": "Yuzuha",
        "velinaairgid": "Velina",
        "vivianbanshee": "Vivian",
        "vonlycaon": "Lycaon",
    }
    # These files are not playable characters in the folder they appear in.
    # Keep the image assets in the repository, but never create cross-game or
    # unverified roster entries from them.
    # Game folder establishes the namespace; ignore generic exported assets.
    ignored_stems = {
        game: {"image", "cover", "build", "builddata", "thumbnail", "preview"}
        for game in GUIDE_ROSTERS
    }
    ignored_stems["ZZZ"].update({"robin", "thanhtoan"})
    discovered: dict[str, tuple[str, ...]] = {}
    for game, names in GUIDE_ROSTERS.items():
        folder = os.path.join(root, game.lower())
        try:
            filenames = os.listdir(folder)
        except OSError:
            continue
        known = {_key(name) for name in names}
        additions = {}
        for filename in filenames:
            stem, extension = os.path.splitext(filename)
            if extension.lower() not in extensions:
                continue
            key = _key(stem)
            if not key or key in known or key in ignored_stems.get(game, set()):
                continue
            name = aliases.get(key)
            if not name:
                # The per-game folder identifies the game. A curated image
                # filename is authoritative even when it is a one-word slug.
                readable = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", stem)
                readable = re.sub(r"[_-]+", " ", readable).strip()
                name = " ".join(part.capitalize() for part in readable.split())
            if name and _key(name) not in known:
                additions[_key(name)] = name
        if additions:
            discovered[game] = tuple(sorted(additions.values(), key=str.casefold))
    return discovered


def refresh_uploaded_roster_index(root: str | None = None) -> bool:
    """Merge newly uploaded game-folder images into the live roster index.

    Cheap and idempotent: command lookups can call this without a bot restart.
    It indexes names only and never invents equipment, stats, or builds.
    """
    changed = False
    for game, new_names in discover_uploaded_roster_names(root).items():
        existing = GUIDE_ROSTERS.get(game, ())
        merged = tuple(sorted({*existing, *new_names}, key=str.casefold))
        if merged != existing:
            GUIDE_ROSTERS[game] = merged
            changed = True
    return changed


# Prime once at import; subsequent lookups refresh the same index live.
refresh_uploaded_roster_index()

def get_game_source(game: str) -> dict | None:
    return GAME_GUIDE_SOURCES.get(str(game or "").upper())

def list_game_guides() -> list[dict]:
    refresh_uploaded_roster_index()
    return [
        {
            "game": game,
            **source,
            "character_count": len(GUIDE_ROSTERS.get(game, ())),
            "sources": GAME_BUILD_SOURCES.get(game, []),
        }
        for game, source in GAME_GUIDE_SOURCES.items()
    ]

def resolve_build_guide(query: str, preferred_game: str | None = None) -> dict | None:
    """Resolve a name to its current source guide; ambiguous names return None.

    Prefix a query with a game code/name when needed, e.g. 'ZZZ Lucy'.
    """
    refresh_uploaded_roster_index()
    raw = str(query or "").strip()
    if not raw:
        return None
    game = str(preferred_game or "").upper() or None
    lowered = raw.lower()
    for prefix, code in sorted(_GAME_PREFIXES.items(), key=lambda item: len(item[0]), reverse=True):
        if lowered.startswith(prefix + " "):
            game = code
            raw = raw[len(prefix):].strip()
            break
    alias = _NAME_ALIASES.get(raw) or _NORMALIZED_NAME_ALIASES.get(_key(raw))
    if alias:
        alias_game, canonical = alias
        if game and game != alias_game:
            return None
        game, raw = alias_game, canonical

    query_key = _key(raw)
    if not query_key:
        return None
    exact: list[tuple[str, str]] = []
    partial: list[tuple[str, str]] = []
    for code, names in GUIDE_ROSTERS.items():
        if game and code != game:
            continue
        for name in names:
            name_key = _key(name)
            if query_key == name_key:
                exact.append((code, name))
            elif query_key in name_key or name_key in query_key:
                partial.append((code, name))
    matches = exact or partial
    if len(matches) != 1:
        return None

    code, canonical_name = matches[0]
    return make_build_guide_lookup(canonical_name, code)


# Independent source directories used for character-by-character build lookups.
# These are research references, not claims that every site has a guide for
# every ASTRIX variant. Google site-restricted queries keep missing/renamed
# pages discoverable without manufacturing a direct profile URL.
GAME_BUILD_SOURCES = {
    "HSR": [
        {"name": "Prydwen", "domain": "prydwen.gg", "index_url": "https://www.prydwen.gg/star-rail/characters"},
        {"name": "KQM Star Rail", "domain": "hsr.keqingmains.com", "index_url": "https://hsr.keqingmains.com/"},
        {"name": "HSR Build", "domain": "hsr-build.com", "index_url": "https://hsr-build.com/"},
        {"name": "StarRailPedia", "domain": "starrailpedia.com", "index_url": "https://starrailpedia.com/en/guides/"},
        {"name": "HSR Atlas", "domain": "hsratlas.com", "index_url": "https://hsratlas.com/data"},
    ],
    "GI": [
        {"name": "KeqingMains", "domain": "keqingmains.com", "index_url": "https://keqingmains.com/"},
        {"name": "Prydwen", "domain": "prydwen.gg", "index_url": "https://www.prydwen.gg/genshin-impact/characters"},
        {"name": "Genshin Build", "domain": "genshin-build.com", "index_url": "https://genshin-build.com/"},
        {"name": "GenshinDB", "domain": "genshindb.com", "index_url": "https://genshindb.com/"},
        {"name": "Genshin.gg", "domain": "genshin.gg", "index_url": "https://genshin.gg/"},
        {"name": "Mobalytics", "domain": "mobalytics.gg/genshin-impact", "index_url": "https://mobalytics.gg/genshin-impact/characters"},
        {"name": "Icy Veins", "domain": "icy-veins.com/genshin-impact", "index_url": "https://www.icy-veins.com/genshin-impact/"},
    ],
    "WUWA": [
        {"name": "WaveKit", "domain": "wavekit.net", "index_url": "https://wavekit.net/characters/"},
        {"name": "WutheringDB", "domain": "wutheringdb.com", "index_url": "https://wutheringdb.com/en"},
        {"name": "WuWaBuilds", "domain": "wuwa.build", "index_url": "https://wuwa.build/builds"},
        {"name": "Prydwen", "domain": "prydwen.gg", "index_url": "https://www.prydwen.gg/wuthering-waves/characters"},
    ],
    "ZZZ": [
        {"name": "Zenless Builds", "domain": "zenless-builds.com", "index_url": "https://zenless-builds.com/en"},
        {"name": "GachaKits", "domain": "gachakits.com/zzz", "index_url": "https://gachakits.com/zzz/"},
        {"name": "ZenlessDB", "domain": "zenlessdb.com", "index_url": "https://zenlessdb.com/"},
        {"name": "Icy Veins", "domain": "icy-veins.com/zenless-zone-zero", "index_url": "https://www.icy-veins.com/zenless-zone-zero/agents"},
    ],
    "AE": [
        {"name": "Endfield Build", "domain": "enfieldbuild.com", "index_url": "https://www.enfieldbuild.com/builds"},
        {"name": "Endfield.gg", "domain": "endfield.gg", "index_url": "https://endfield.gg/builds/"},
        {"name": "Endfield Hub", "domain": "endfieldhub.org", "index_url": "https://endfieldhub.org/tools/operator-builds"},
        {"name": "EndfieldTools", "domain": "endfieldtools.dev", "index_url": "https://endfieldtools.dev/database/"},
    ],
}


DIRECT_CHARACTER_GUIDES = {
    ("GI", "anastasya"): {
        "name": "Mobalytics",
        "url": "https://mobalytics.gg/genshin-impact/characters/anastasya-build-guide",
        "alternatives": (
            ("Icy Veins", "https://www.icy-veins.com/genshin-impact/anastasya-guide-best-builds"),
            ("GameWith", "https://gamewith.net/genshin-impact/article/show/25145"),
        ),
    },
    ("GI", "danica"): {
        "name": "Mobalytics",
        "url": "https://mobalytics.gg/genshin-impact/characters/danica-build-guide",
        "alternatives": (
            ("Icy Veins", "https://www.icy-veins.com/genshin-impact/danica-guide-best-builds"),
            ("GameWith", "https://gamewith.net/genshin-impact/article/show/76473"),
        ),
    },
}


def make_build_guide_lookup(name: str, game: str) -> dict | None:
    """Build one character's multi-site lookup card without inventing a build."""
    game = str(game or "").upper()
    metadata = GAME_GUIDE_SOURCES.get(game)
    sources = GAME_BUILD_SOURCES.get(game)
    clean_name = str(name or "").strip()
    if not metadata or not sources or not clean_name:
        return None

    search_phrase = quote_plus(f'"{clean_name}" {metadata["name"]} character build guide')
    direct = DIRECT_CHARACTER_GUIDES.get((game, _key(clean_name)))
    source_links = []
    for source in sources:
        query = quote_plus(
            f'site:{source["domain"]} "{clean_name}" "{metadata["name"]}" build'
        )
        source_links.append({
            "name": source["name"],
            "domain": source["domain"],
            "url": f"https://www.google.com/search?q={query}",
            "index_url": source["index_url"],
            "kind": "site_search",
        })

    if direct:
        direct_links = [{
            "name": direct["name"], "domain": "mobalytics.gg",
            "url": direct["url"], "index_url": direct["url"],
            "kind": "direct_guide",
        }]
        direct_links.extend({
            "name": source_name, "domain": source_url.split("/")[2],
            "url": source_url, "index_url": source_url,
            "kind": "direct_guide",
        } for source_name, source_url in direct["alternatives"])
        source_links = direct_links + source_links

    return {
        "name": clean_name,
        "game": game,
        "game_name": metadata["name"],
        "source": direct["name"] if direct else sources[0]["name"],
        "equipment": metadata["equipment"],
        "guide_url": source_links[0]["url"],
        "index_url": metadata["index_url"],
        "sources": source_links,
        "is_direct_guide": bool(direct),
        "search_url": f"https://www.google.com/search?q={search_phrase}",
    }


def get_all_build_records() -> list[dict]:
    """Return all indexed ASTRIX name/form entries with multi-site links."""
    refresh_uploaded_roster_index()
    records = []
    for game, names in GUIDE_ROSTERS.items():
        for name in names:
            guide = make_build_guide_lookup(name, game)
            if guide:
                records.append({
                    "name": name,
                    "game": game,
                    "sources": guide["sources"],
                    "is_direct_guide": False,
                })
    return records
