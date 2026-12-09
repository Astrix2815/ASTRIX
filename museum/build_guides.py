"""External build-guide directory for all supported ASTRIX games.

Only source-listed character names and profile routes are indexed here. This
module does not invent weapons, equipment or stat recommendations; detailed
pairings remain in museum.catalog.KNOWN_CHAR_DATA until individually reviewed.
"""
from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote_plus

GAME_GUIDE_SOURCES = {
    "HSR": {"name": "Honkai: Star Rail", "source": "Prydwen",
            "index_url": "https://www.prydwen.gg/star-rail/characters",
            "profile_base": "https://www.prydwen.gg/star-rail/characters/",
            "updated": "2026-11-28",
            "equipment": "Light Cones and Relics / Planar Ornaments"},
    "GI": {"name": "Genshin Impact", "source": "Prydwen",
           "index_url": "https://www.prydwen.gg/genshin-impact/characters",
           "profile_base": "https://www.prydwen.gg/genshin-impact/characters/",
           "updated": "2026-12-06",
           "equipment": "Weapons and Artifact Sets"},
    "WUWA": {"name": "Wuthering Waves", "source": "Prydwen",
             "index_url": "https://www.prydwen.gg/wuthering-waves/characters",
             "profile_base": "https://www.prydwen.gg/wuthering-waves/characters/",
             "updated": "2026-12-04",
             "equipment": "Weapons and Echo Sets"},
    "ZZZ": {"name": "Zenless Zone Zero", "source": "Prydwen",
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
"GI": """Aino|Albedo|Alhaitham|Aloy|Alyosha|Amber|Arataki Itto|Arlecchino|Baizhu|Barbara|Beidou|Bennett|Candace|Charlotte|Chasca|Chevreuse|Chiori|Chongyun|Citlali|Clorinde|Collei|Columbina|Cyno|Dahlia|Dehya|Diluc|Diona|Dori|Durin|Emilie|Escoffier|Eula|Faruzan|Fischl|Flins|Freminet|Furina|Gaming|Ganyu|Gorou|Hu Tao|Iansan|Ifa|Illuga|Ineffa|Jahoda|Jean|Kachina|Kaedehara Kazuha|Kaeya|Kamisato Ayaka|Kamisato Ayato|Kaveh|Keqing|Kinich|Kirara|Klee|Kujou Sara|Kuki Shinobu|Lan Yan|Lauma|Layla|Linnea|Lisa|Lohen|Lynette|Lyney|Mavuika|Mika|Mitya|Mona|Mualani|Nahida|Navia|Nefer|Neuvillette|Nicole|Nilou|Ningguang|Noelle|Odette|Ororon|Prune|Qiqi|Raiden Shogun|Razor|Rosaria|Sandrone|Sangonomiya Kokomi|Sayu|Sethos|Shenhe|Shikanoin Heizou|Sigewinne|Skirk|Sucrose|Tartaglia|Thoma|Tighnari|Traveler Anemo|Traveler Cryo|Traveler Dendro|Traveler Electro|Traveler Geo|Traveler Hydro|Traveler Pyro|Valeriy|Varesa|Varka|Venti|Vesna|Vodyanitsa|Wanderer|Wriothesley|Xiangling|Xianyun|Xiao|Xilonen|Xingqiu|Xinyan|Yae Miko|Yanfei|Yaoyao|Yelan|Yoimiya|Yumemizuki Mizuki|Yun Jin|Zhongli|Zibai""",
"WUWA": """Aalto|Aemeath|Augusta|Baizhi|Brant|Buling|Calcharo|Camellya|Cantarella|Carlotta|Cartethyia|Changli|Chisa|Chixia|Ciaccona|Danjin|Denia|Encore|Galbrena|Hiyuki|Hsin|Iuno|Jianxin|Jingran|Jinhsi|Jiyan|Lily|Lingyang|Lucilla|Lucy|Lumi|Lupa|Luuk Herssen|Lynae|Mornye|Mortefi|Phoebe|Phrolova|Qingxiao|Qiuyuan|Rebecca|Roccia|Rover Aero|Rover Electro|Rover Havoc|Rover Spectro|Sanhua|Sigrika|Suisui|Suoming|Taoqi|The Shorekeeper|Verina|Xiangli Yao|Yangyang|Yangyang Xuanling|Yinlin|Youhu|Yuanwu|Zani|Zhezhi""",
"ZZZ": """Alice|Anby|Anby Soldier 0|Anton|Aria|Astra Yao|Banyue|Ben|Billy|Billy Starlight|Burnice|Caesar|Cecilia|Cissia|Claret|Corin|Dialyn|Ellen|Evelyn|Grace|Harumasa|Hugie|Hugo|Jane Doe|Ju Fufu|Koleda|Lighter|Lucia|Lucy|Lycaon|Manato|Miyabi|Nangong Yu|Nekomata|Nicole|Norma|Orphie and Magus|Pan Yinhu|Phoenix|Piper|Promeia|Pulchra|Pyrois|Qingyi|Remielle|Rina|Roxy|Seed|Seth|Severian|Sigrid|Soldier 11|Soukaku|Sunbringer|Sunna|The Storyteller|Trigger|Velina|Vivian|Yanagi|Ye Shunguang|Yidhari|Yixuan|Yuzuha|Zhao|Zhu Yuan""",
"AE": """Akekuri|Alesh|Antal|Arcane|Arclight|Ardelia|Argent Flow|Avywenna|Camille|Catcher|Chen Qianyu|Da Pan|Ember|Endministrator|Estella|Fluorite|Gilberta|Kay|Laevatain|Last Rite|Lifeng|Liino|Mi Fu|Mimino|Perlica|Pogranichnik|Purrchena|Rossi|Si|Snowshine|Tangtang|Typhoeus|Wulfgard|Xaihi|Yvonne|Zhuang Fangyi"""
}

GUIDE_ROSTERS = {
    game: tuple(name.strip() for name in raw.split("|") if name.strip())
    for game, raw in _ROSTER_TEXT.items()
}

_PROFILE_SLUG_OVERRIDES = {
    ("HSR", "Dan Heng Imbibitor Lunae"): "dan-heng-imbibitor-lunae",
    ("HSR", "Dan Heng Permansor Terrae"): "dan-heng-permansor-terrae",
    ("HSR", "March 7th Evernight"): "march-7th-evernight",
    ("HSR", "March 7th The Hunt"): "march-7th-the-hunt",
    ("HSR", "Silver Wolf Lv 999"): "silver-wolf-999",
    ("HSR", "Tingyun Fugue"): "tingyun-fugue",
    ("HSR", "Topaz and Numby"): "topaz-and-numby",
    ("GI", "Hu Tao"): "hu-tao",
    ("GI", "Kaedehara Kazuha"): "kaedehara-kazuha",
    ("GI", "Kamisato Ayaka"): "kamisato-ayaka",
    ("GI", "Kamisato Ayato"): "kamisato-ayato",
    ("GI", "Kuki Shinobu"): "kuki-shinobu",
    ("GI", "Raiden Shogun"): "raiden-shogun",
    ("GI", "Sangonomiya Kokomi"): "sangonomiya-kokomi",
    ("GI", "Shikanoin Heizou"): "shikanoin-heizou",
    ("GI", "Yumemizuki Mizuki"): "yumemizuki-mizuki",
    ("WUWA", "The Shorekeeper"): "the-shorekeeper",
    ("WUWA", "Xiangli Yao"): "xiangli-yao",
    ("ZZZ", "Anby Soldier 0"): "anby-soldier-0",
    ("ZZZ", "Billy Starlight"): "billy-starlight",
    ("ZZZ", "Jane Doe"): "jane-doe",
    ("ZZZ", "Orphie and Magus"): "orphie-and-magus",
    ("AE", "Da Pan"): "da-pan",
    ("AE", "Argent Flow"): "argent-flow",
    ("AE", "Chen Qianyu"): "chen-qianyu",
    ("AE", "Last Rite"): "last-rite",
    ("AE", "Mi Fu"): "mi-fu",
    ("AE", "Zhuang Fangyi"): "zhuang-fangyi",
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
    "Aventurine • Waveflair": ("HSR", "Aventurine Waveflair"),
    "Himeko • Nova": ("HSR", "Himeko Nova"),
    "Dan Heng • Imbibitor Lunae": ("HSR", "Dan Heng Imbibitor Lunae"),
    "Dan Heng • Permansor Terrae": ("HSR", "Dan Heng Permansor Terrae"),
}

def _key(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", value.lower())

def _slug(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")

def get_game_source(game: str) -> dict | None:
    return GAME_GUIDE_SOURCES.get(str(game or "").upper())

def list_game_guides() -> list[dict]:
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
    alias = _NAME_ALIASES.get(raw)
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
    source = GAME_GUIDE_SOURCES[code]
    profile_slug = _PROFILE_SLUG_OVERRIDES.get((code, canonical_name), _slug(canonical_name))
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
        {"name": "GenshinDB", "domain": "genshindb.com", "index_url": "https://genshindb.com/"},
        {"name": "Genshin.gg", "domain": "genshin.gg", "index_url": "https://genshin.gg/"},
    ],
    "WUWA": [
        {"name": "Prydwen", "domain": "prydwen.gg", "index_url": "https://www.prydwen.gg/wuthering-waves/characters"},
        {"name": "WaveKit", "domain": "wavekit.net", "index_url": "https://wavekit.net/characters/"},
        {"name": "WutheringDB", "domain": "wutheringdb.com", "index_url": "https://wutheringdb.com/en"},
        {"name": "WuWaBuilds", "domain": "wuwa.build", "index_url": "https://wuwa.build/builds"},
    ],
    "ZZZ": [
        {"name": "Icy Veins", "domain": "icy-veins.com/zenless-zone-zero", "index_url": "https://www.icy-veins.com/zenless-zone-zero/agents"},
        {"name": "Zenless Builds", "domain": "zenless-builds.com", "index_url": "https://zenless-builds.com/en"},
        {"name": "Prydwen", "domain": "prydwen.gg", "index_url": "https://www.prydwen.gg/zenless/characters"},
        {"name": "ZenlessDB", "domain": "zenlessdb.com", "index_url": "https://zenlessdb.com/"},
    ],
    "AE": [
        {"name": "Endfield Build", "domain": "enfieldbuild.com", "index_url": "https://www.enfieldbuild.com/builds"},
        {"name": "Endfield.gg", "domain": "endfield.gg", "index_url": "https://endfield.gg/builds/"},
        {"name": "Endfield Hub", "domain": "endfieldhub.org", "index_url": "https://endfieldhub.org/tools/operator-builds"},
        {"name": "Prydwen", "domain": "prydwen.gg", "index_url": "https://www.prydwen.gg/arknights-endfield/characters"},
    ],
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

    return {
        "name": clean_name,
        "game": game,
        "game_name": metadata["name"],
        "source": sources[0]["name"],
        "equipment": metadata["equipment"],
        "guide_url": source_links[0]["url"],
        "index_url": metadata["index_url"],
        "sources": source_links,
        "is_direct_guide": False,
        "search_url": f"https://www.google.com/search?q={search_phrase}",
    }


def get_all_build_records() -> list[dict]:
    """Return all 386 indexed ASTRIX name/form entries with multi-site links."""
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
