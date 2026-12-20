"""Focused, repository-grounded domain routing for the ASTRIX chat assistant.

This module deliberately separates ASTRIX-native compatibility scores from
source-game meta claims. It is read-only and never accesses player saves.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping


_GAME_ALIASES = {
    "HSR": ("honkai star rail", "star rail", "starrail", "hsr", "崩坏星穹铁道", "崩壊スターレイル"),
    "GI": ("genshin impact", "genshin", "gi", "原神"),
    "WUWA": ("wuthering waves", "wuthering", "wuwa", "鸣潮", "鳴潮"),
    "ZZZ": ("zenless zone zero", "zenless zone", "zenless", "zzz", "绝区零", "ゼンレスゾーンゼロ"),
    "AE": ("arknights endfield", "endfield", "ae", "终末地"),
}
_GAME_NAMES = {
    "HSR": "Honkai: Star Rail",
    "GI": "Genshin Impact",
    "WUWA": "Wuthering Waves",
    "ZZZ": "Zenless Zone Zero",
    "AE": "Arknights: Endfield",
}
_WEAPON_REQUEST_TERMS = (
    "weapon", "weapons", "weapon effect", "light cone", "lightcone",
    "w-engine", "wengines", "armament", "armaments",
    "vu khi", "sung", "cung", "kiem", "gay", "vu khi nay",
    "arma", "armas", "arme", "waffe", "waffen", "무기", "武器", "हथियार",
)
_WEAPON_EVALUATION_TERMS = (
    "good", "strong", "best", "worth", "viable", "recommended", "recommend",
    "should i use", "should i equip", "is it", "is this", "what about", "how about", "what do you think", "effect", "passive",
    "stats", "explain", "about", "ngon", "tot", "manh", "on khong",
    "dang dung", "nen dung", "co hop", "phu hop", "dung duoc khong", "con cai", "cai nay thi sao",
    "danh gia", "hieu ung", "co tot", "xai duoc", "nen equip",
    "bueno", "fuerte", "merece la pena", "recomiendas", "bon", "fort",
    "utile", "recommande", "stark", "lohnt", "좋아", "강해", "쓸만",
    "추천", "效果", "强吗", "值得", "好用",
)
_WEAPON_RECOMMENDATION_TERMS = (
    "best weapon for", "what weapon should", "which weapon should",
    "which weapon for", "best light cone", "best w-engine",
    "what should i equip", "recommended weapon", "weapon recommendation",
    "vũ khí nào hợp", "vu khi nao hop", "vũ khí nào cho", "vu khi nao cho",
    "nên dùng vũ khí", "nen dung vu khi", "vũ khí tốt nhất", "vu khi tot nhat",
    "light cone nào", "w-engine nào", "weapon nao", "weapon for",
    "どの武器", "おすすめ武器", "最佳武器", "推荐什么武器",
    "어떤 무기", "추천 무기",
)

_UNLOCK_TERMS = ("unlock", "unlocked", "restored", "collection", "mo khoa", "phuc hoi", "解放", "解锁", "已解锁", "해금", "잠금 해제", "अनलॉक", "desbloqueado", "débloqué", "freigeschaltet")
_UNLOCK_LOCATION_TERMS = (
    "where", "where can", "where do", "where is", "where are",
    "see", "view", "check", "find", "look", "show me", "o dau", "xem",
    "kiem tra", "tim", "hien thi", "mo xem", "どこ", "查看", "哪里",
    "어디", "확인", "कहाँ", "ver", "donde", "voir", "ou", "finden",
    "ansehen",
)


def _fold(value: object) -> str:
    raw = unicodedata.normalize("NFKD", str(value or "").casefold())
    raw = "".join(char for char in raw if not unicodedata.combining(char))
    raw = raw.replace("đ", "d")
    return re.sub(r"[\W_]+", " ", raw, flags=re.UNICODE).strip()


def _contains_phrase(text: str, phrase: str) -> bool:
    haystack = _fold(text)
    needle = _fold(phrase)
    if not needle:
        return False
    # CJK and other scripts commonly omit spaces between words.
    if any(ord(char) > 127 and char.isalpha() for char in needle):
        return needle in haystack
    return (" " + needle + " ") in (" " + haystack + " ")


def _resolve_game(text: str, preferred_game: str | None = None) -> str | None:
    preferred_map = {
        "hsr": "HSR", "genshin": "GI", "gi": "GI", "wuwa": "WUWA",
        "zzz": "ZZZ", "endfield": "AE",
    }
    preferred = preferred_map.get(
        str(preferred_game or "").casefold(),
        str(preferred_game or "").upper(),
    )
    folded = " " + _fold(text) + " "
    for code, aliases in _GAME_ALIASES.items():
        if any((" " + _fold(alias) + " ") in folded for alias in aliases):
            return code
    return preferred if preferred in _GAME_NAMES else None


def _find_weapon_records(text: str, preferred_game: str | None = None) -> list[tuple[str, dict]]:
    """Find exact, longest weapon-name matches in the source-backed local catalog."""
    try:
        from museum.catalog import WEAPON_CATALOG_DESCRIPTIONS
    except (ImportError, AttributeError):
        return []
    game = _resolve_game(text, preferred_game)
    folded = " " + _fold(text) + " "
    matches: list[tuple[int, str, dict]] = []
    indexed: dict[tuple[str, str], dict] = {}
    for code, entries in (WEAPON_CATALOG_DESCRIPTIONS or {}).items():
        game_code = str(code).upper()
        if game and game_code != game:
            continue
        if not isinstance(entries, Mapping):
            continue
        for record in entries.values():
            if not isinstance(record, Mapping):
                continue
            name = str(record.get("name") or "").strip()
            key = _fold(name)
            if len(key) < 4 or (" " + key + " ") not in folded:
                continue
            indexed[(game_code, key)] = dict(record)

    # Astral Resonance also contains verified compatibility entries whose
    # full source-game description may not be present in the text catalog.
    try:
        from museum.astral_resonance import WEAPON_DIRECTORY
        for item in WEAPON_DIRECTORY.values():
            if not isinstance(item, Mapping):
                continue
            game_code = str(item.get("game") or "").upper()
            if game and game_code != game:
                continue
            name = str(item.get("name") or "").strip()
            key = _fold(name)
            if len(key) < 4 or (" " + key + " ") not in folded:
                continue
            indexed.setdefault((game_code, key), dict(item))
    except (ImportError, AttributeError, TypeError):
        pass

    for (game_code, key), record in indexed.items():
        matches.append((len(key), game_code, record))
    if not matches:
        return []
    longest = max(item[0] for item in matches)
    unique: dict[tuple[str, str], tuple[str, dict]] = {}
    for length, game_code, record in matches:
        if length != longest:
            continue
        name = str(record.get("name") or "").strip()
        unique[(game_code, _fold(name))] = (game_code, record)
    return list(unique.values())


def is_unlock_location_question(text: str) -> bool:
    """Recognize requests to view/check already-unlocked entries, not unlock mechanics."""
    folded = _fold(text)
    has_unlock = any(_contains_phrase(folded, term) for term in _UNLOCK_TERMS)
    if not has_unlock:
        return False
    has_location = any(_contains_phrase(folded, term) for term in _UNLOCK_LOCATION_TERMS)
    return has_location


def answer_unlock_location(
    text: str,
    language: str = "en",
    command_catalog: Iterable[Mapping[str, str]] = (),
) -> str | None:
    """Give the real player-facing destination for checking personal unlocks."""
    if not is_unlock_location_question(text):
        return None
    lang = str(language or "en")
    unlock_row = next(
        (
            row for row in (command_catalog or ())
            if str(row.get("name", "")).casefold().strip() == "unlock"
            or "unlock" in str(row.get("aliases", "")).casefold().split()
        ),
        None,
    )
    unlock_command = "a unlock"
    if unlock_row and str(unlock_row.get("signature", "")).strip():
        unlock_command += " " + str(unlock_row.get("signature", "")).strip()

    answers = {
        "en": (
            f"To check characters and Armaments you have already unlocked, open your personal collection with \\x60{unlock_command}\\x60. "
            "Use \\x60a index\\x60 for the full Multiverse Codex, including entries you do not own. "
            "I cannot confirm your account's actual unlock state from chat; the Unlock screen reads your saved collection."
        ),
        "vi": (
            f"Để xem nhân vật và Armament bạn đã mở khóa, mở bộ sưu tập cá nhân bằng \\x60{unlock_command}\\x60. "
            "Dùng \\x60a index\\x60 nếu muốn tra cứu toàn bộ Multiverse Codex, kể cả những mục bạn chưa sở hữu. "
            "Mình không tự xác nhận trạng thái save của bạn trong đoạn chat; màn Unlock sẽ hiển thị bộ sưu tập đã lưu."
        ),
        "ja": (
            f"すでに解放したキャラクターやArmamentは、個人コレクションの \\x60{unlock_command}\\x60 で確認できます。"
            "\\x60a index\\x60 は未所持の項目も含むMultiverse Codex全体の検索用です。"
            "チャットから保存データの解放状態を直接確認することはできません。"
        ),
        "zh-CN": (
            f"要查看已经解锁的角色和 Armament，请使用 \\x60{unlock_command}\\x60 打开个人收藏。"
            "\\x60a index\\x60 用于查询完整的 Multiverse Codex，也包括尚未拥有的条目。"
            "我无法在聊天中直接读取你的存档解锁状态；Unlock 页面会显示已保存的收藏。"
        ),
        "ko": (
            f"이미 해금한 캐릭터와 Armament는 개인 컬렉션 \\x60{unlock_command}\\x60에서 확인할 수 있어요. "
            "\\x60a index\\x60는 보유하지 않은 항목까지 포함한 전체 Multiverse Codex 검색용입니다. "
            "채팅에서 저장 데이터의 실제 해금 여부를 직접 확인할 수는 없어요."
        ),
        "hi": (
            f"पहले से अनलॉक किए गए किरदार और Armament देखने के लिए अपनी निजी collection \\x60{unlock_command}\\x60 खोलें। "
            "\\x60a index\\x60 पूरे Multiverse Codex को दिखाता है, जिसमें वे आइटम भी हैं जो आपके पास नहीं हैं। "
            "मैं चैट से आपके सेव में अनलॉक स्थिति सीधे नहीं पढ़ सकता।"
        ),
        "es": (
            f"Para ver los personajes y Armaments que ya has desbloqueado, abre tu colección personal con \\x60{unlock_command}\\x60. "
            "\\x60a index\\x60 consulta todo el Multiverse Codex, incluso lo que aún no tienes. "
            "No puedo leer desde el chat el estado real de tu partida guardada."
        ),
        "fr": (
            f"Pour voir les personnages et Armaments déjà débloqués, ouvre ta collection personnelle avec \\x60{unlock_command}\\x60. "
            "\\x60a index\\x60 permet de consulter tout le Multiverse Codex, y compris les entrées que tu ne possèdes pas. "
            "Je ne peux pas lire directement l'état de ta sauvegarde depuis le chat."
        ),
        "de": (
            f"Deine bereits freigeschalteten Charaktere und Armaments findest du in deiner persönlichen Sammlung über \\x60{unlock_command}\\x60. "
            "\\x60a index\\x60 durchsucht das vollständige Multiverse Codex, auch Einträge, die du nicht besitzt. "
            "Deinen tatsächlichen Speicherstand kann ich im Chat nicht direkt auslesen."
        ),
    }
    return answers.get(lang, answers["en"])


def _answer_weapon_recommendation(
    text: str,
    language: str,
    game: str | None,
    previous_text: str | None,
) -> str | None:
    """Recommend from the repository's ASTRIX fit model when no weapon is named."""
    combined = " ".join(
        part for part in (str(previous_text or "").strip(), str(text or "").strip())
        if part
    )
    try:
        from museum.community_intelligence import understand_message
        parsed = understand_message(
            combined, language, previous_text=None, channel_game=game
        )
        character = parsed.character
        game_code = parsed.game or _resolve_game(combined, game)
    except (ImportError, AttributeError, TypeError, ValueError):
        character = None
        game_code = _resolve_game(combined, game)

    if not character:
        prompts = {
            "vi": "Bạn đang hỏi vũ khí cho nhân vật nào và thuộc game nào? Mình cần đúng nhân vật để không gợi ý sai hệ vũ khí.",
            "en": "Which character and game do you mean? I need both to avoid recommending the wrong weapon family.",
            "ja": "どのゲームの、どのキャラクター向けですか？武器種を間違えないため、両方を教えてください。",
            "zh-CN": "你想为哪款游戏中的哪位角色选武器？我需要这两项信息来避免推荐错误的武器类型。",
            "ko": "어느 게임의 어떤 캐릭터를 위한 무기인가요? 잘못된 무기 유형을 추천하지 않도록 두 가지를 알려주세요.",
            "hi": "किस गेम के किस किरदार के लिए हथियार चाहिए? गलत weapon family बताने से बचने के लिए दोनों नाम बताइए।",
            "es": "¿Para qué personaje y juego? Necesito ambos datos para no recomendar una categoría de arma incorrecta.",
            "fr": "Pour quel personnage et quel jeu ? J'ai besoin des deux pour éviter une catégorie d'arme incompatible.",
            "de": "Für welchen Charakter und welches Spiel? Ich brauche beides, um keine falsche Waffenklasse zu empfehlen.",
        }
        return prompts.get(language, prompts["en"])

    if not game_code:
        prompts = {
            "vi": f"Mình nhận diện được **{character}**, nhưng cần biết bạn đang nói về game nào để chọn đúng hệ vũ khí.",
            "en": f"I found **{character}**, but I need the game to select the correct weapon family.",
        }
        return prompts.get(language, prompts["en"])

    try:
        from museum.astral_resonance import rank_compatible_weapons
        ranked = rank_compatible_weapons(f"{game_code} {character}")[:3]
    except (ImportError, AttributeError, KeyError, TypeError, ValueError):
        ranked = []
    if not ranked:
        return {
            "vi": f"ASTRIX chưa có hồ sơ tương thích vũ khí đã xác minh cho **{character}** trong {_GAME_NAMES.get(game_code, game_code)}. Mình không muốn tự đoán vũ khí tốt nhất.",
            "en": f"ASTRIX has no verified weapon-fit profile for **{character}** in {_GAME_NAMES.get(game_code, game_code)} yet, so I won't guess a best weapon.",
        }.get(language, f"No verified weapon-fit profile is available for {character} in {_GAME_NAMES.get(game_code, game_code)}.")

    best = ranked[0]
    game_name = _GAME_NAMES.get(game_code, game_code)
    rows = [
        f"{index}. **{item['name']}** — {item.get('tier', 'Compatible')} ({item.get('score', '—')}/100)"
        for index, item in enumerate(ranked, start=1)
    ]
    if language == "vi":
        result = (
            f"Trong **{game_name}**, với **{character}**, lựa chọn đứng đầu trong hồ sơ tương thích Astral Resonance của ASTRIX là **{best['name']}** "
            f"({best.get('tier', 'Compatible')}, {best.get('score', '—')}/100). "
            f"{best.get('reason', '')}\nCác lựa chọn tiếp theo:\n" + "\n".join(rows[1:])
            + "\nLưu ý: điểm này phản ánh độ phù hợp theo dữ liệu ASTRIX, không phải mô phỏng DPS hoặc tier list meta hiện tại của game gốc."
        )
    else:
        result = (
            f"For **{character}** in **{game_name}**, the top result in ASTRIX's Astral Resonance compatibility data is **{best['name']}** "
            f"({best.get('tier', 'Compatible')}, {best.get('score', '—')}/100). "
            f"{best.get('reason', '')}\nOther compatible options:\n" + "\n".join(rows[1:])
            + "\nThis is an ASTRIX fit recommendation, not a source-game DPS simulation or live meta tier list."
        )
    try:
        from museum.catalog import get_weapon_desc
        description = get_weapon_desc(str(best["name"]), [], game_code)
        if description and "not available for this item yet" not in description.casefold():
            result += (
                ("\nHiệu ứng/mô tả trong dữ liệu game: " if language == "vi" else "\nGame-catalog effect/description: ")
                + str(description)[:420]
            )
    except (ImportError, AttributeError, KeyError, TypeError, ValueError):
        pass
    return result[:1750]


def answer_weapon_question(
    text: str,
    language: str = "en",
    game: str | None = None,
    previous_text: str | None = None,
) -> str | None:
    """Explain a named in-game weapon and, when possible, score its ASTRIX fit."""
    current = str(text or "").strip()
    previous = str(previous_text or "").strip()
    combined = " ".join(part for part in (previous, current) if part)
    if not combined:
        return None

    weapon_terms_present = any(_contains_phrase(combined, term) for term in _WEAPON_REQUEST_TERMS)
    evaluation_cue = any(_contains_phrase(current, term) for term in _WEAPON_EVALUATION_TERMS)
    records = _find_weapon_records(combined, game)
    recommendation_request = any(
        _contains_phrase(current, term)
        for term in _WEAPON_RECOMMENDATION_TERMS
    )
    if not records and recommendation_request:
        return _answer_weapon_recommendation(
            current, language, game, previous
        )
    if not records or not (weapon_terms_present or evaluation_cue):
        return None

    if len(records) > 1:
        candidates = sorted({
            f"{record.get('name')} ({_GAME_NAMES.get(code, code)})"
            for code, record in records
        })
        if len(candidates) > 1:
            prompts = {
                "vi": "Mình tìm thấy nhiều vũ khí trùng tên: " + ", ".join(candidates[:4]) + ". Bạn đang hỏi game nào?",
                "en": "I found weapons with that name in more than one game: " + ", ".join(candidates[:4]) + ". Which game do you mean?",
                "ja": "同じ名前の武器が複数のゲームにあります。どのゲームの武器ですか？",
                "zh-CN": "多个游戏中都有同名武器。你指的是哪款游戏？",
                "ko": "여러 게임에 같은 이름의 무기가 있어요. 어느 게임을 말하나요?",
                "hi": "इस नाम के हथियार एक से अधिक गेम में हैं। आप किस गेम की बात कर रहे हैं?",
                "es": "Hay armas con ese nombre en varios juegos. ¿De cuál hablas?",
                "fr": "Cette arme existe dans plusieurs jeux. De quel jeu parles-tu ?",
                "de": "Diese Waffe kommt in mehreren Spielen vor. Welches Spiel meinst du?",
            }
            return prompts.get(language, prompts["en"])

    game_code, weapon_record = records[0]
    weapon_name = str(weapon_record.get("name") or "Unknown weapon")
    game_name = _GAME_NAMES.get(game_code, game_code)
    description = ""
    # Prefer the catalogue's reviewed in-game effect summary where one exists;
    # fall back to the source-backed game description/lore without calling it meta.
    try:
        from museum.catalog import get_weapon_desc
        reviewed_description = get_weapon_desc(weapon_name, [], game_code)
        if reviewed_description and "not available for this item yet" not in reviewed_description.casefold():
            description = str(reviewed_description).strip()
    except (ImportError, AttributeError, KeyError, TypeError, ValueError):
        description = ""
    if not description:
        description = str(
            weapon_record.get("short_description")
            or weapon_record.get("description")
            or ""
        ).strip()
    if len(description) > 480:
        description = description[:477].rsplit(" ", 1)[0] + "..."
    if str(weapon_record.get("verification_status") or "").casefold() == "unverified":
        return {
            "vi": f"Mục {weapon_name} trong dữ liệu {game_name} đang được đánh dấu chưa xác minh, nên mình chưa thể đánh giá nó như một vũ khí chính thức.",
            "en": f"{weapon_name} is flagged as unverified in the {game_name} data, so I can't assess it as a confirmed in-game weapon.",
        }.get(language, f"{weapon_name} is flagged as unverified in the {game_name} data.")

    try:
        from museum.community_intelligence import understand_message
        parsed = understand_message(
            current,
            language,
            previous_text=previous or None,
            channel_game=game,
        )
        character_name = parsed.character
        character_game = parsed.game or _resolve_game(combined, game)
        if not character_name:
            combined_parsed = understand_message(
                combined,
                language,
                channel_game=character_game,
            )
            character_name = combined_parsed.character
            character_game = combined_parsed.game or character_game
    except (ImportError, AttributeError, TypeError, ValueError):
        character_name = None
        character_game = _resolve_game(combined, game)

    if not character_name:
        templates = {
            "vi": (
                f"Mình nhận diện được **{weapon_name}** thuộc **{game_name}**. "
                + (f"Mô tả trong danh mục: {description} " if description else "")
                + "Nhưng chưa thể kết luận vũ khí này mạnh hay yếu nếu chưa biết bạn định dùng cho nhân vật nào. Bạn đang muốn đánh giá nó cho ai?"
            ),
            "en": (
                f"I found **{weapon_name}** in the {game_name} catalog. "
                + (f"Catalog description: {description} " if description else "")
                + "I can't call it good or bad without knowing the character you want to use it on. Which character is it for?"
            ),
            "ja": f"{weapon_name} は {game_name} のデータにあります。強さや相性を判断するには、誰に装備させるか教えてください。",
            "zh-CN": f"我在 {game_name} 数据中找到了 {weapon_name}。要判断它是否适合，需要知道你打算给哪位角色使用。",
            "ko": f"{weapon_name}은(는) {game_name} 데이터에서 찾았어요. 좋은 무기인지 판단하려면 누구에게 장착할지 알려주세요.",
            "hi": f"{weapon_name} {game_name} के डेटा में मिला है। यह अच्छा है या नहीं बताने के लिए बताइए कि इसे किस किरदार पर इस्तेमाल करेंगे。",
            "es": f"He encontrado {weapon_name} en los datos de {game_name}. Para valorar si merece la pena, necesito saber para qué personaje.",
            "fr": f"J'ai trouvé {weapon_name} dans les données de {game_name}. Pour juger si elle vaut le coup, il me faut le personnage concerné.",
            "de": f"Ich habe {weapon_name} in den {game_name}-Daten gefunden. Um die Waffe zu bewerten, brauche ich den Charakter, für den du sie einsetzen möchtest.",
        }
        return templates.get(language, templates["en"])

    character_game_code = _resolve_game(combined, character_game or game) or game_code
    try:
        from museum.astral_resonance import evaluate_weapon
        fit = evaluate_weapon(f"{character_game_code} {character_name}", weapon_name)
    except (ImportError, AttributeError, KeyError, TypeError, ValueError):
        fit = {"compatible": False, "status": "scoring_unavailable"}

    if fit.get("compatible"):
        tier = str(fit.get("tier") or "Compatible")
        score = fit.get("score")
        reason = str(fit.get("reason") or "")
        score_text = f"{tier} ({score}/100)" if score is not None else tier
        breakdown = fit.get("components") or {}
        if language == "vi":
            detail = (
                f"**{weapon_name}** cho **{character_name}** ({game_name}): **{score_text}** theo hệ chấm Astral Resonance của ASTRIX. "
                f"{reason} Đây là điểm tương thích nội bộ ASTRIX, không phải xếp hạng meta/DPS của game gốc."
                + (f" Mô tả trong danh mục game: {description}" if description else "")
            )
            if breakdown:
                detail += " Phân rã: " + ", ".join(
                    f"{label} {breakdown.get(key)}"
                    for key, label in (("stat_fit", "stat"), ("passive_fit", "hiệu ứng"),
                                       ("condition_uptime", "độ ổn định"), ("role_fit", "vai trò"),
                                       ("flexibility", "linh hoạt"))
                    if key in breakdown
                ) + "."
            return detail
        return (
            f"**{weapon_name}** for **{character_name}** ({game_name}): **{score_text}** under ASTRIX's Astral Resonance compatibility model. "
            f"{reason} This is an ASTRIX fit score, not the source game's live meta or DPS ranking."
            + (f" Catalog description: {description}" if description else "")
        )

    if str(fit.get("status") or "") == "incompatible":
        required = str(fit.get("character_class") or "unknown")
        actual = str(fit.get("weapon_class") or "unknown")
        if language == "vi":
            return (
                f"{weapon_name} không phù hợp với {character_name} theo dữ liệu tương thích ASTRIX: "
                f"nhân vật dùng hệ {required}, còn vũ khí thuộc hệ {actual}. "
                "Đây là kiểm tra loại vũ khí trong ASTRIX, không phải kết luận vũ khí yếu trong game gốc."
                + (f" Hiệu ứng/mô tả trong dữ liệu game: {description}" if description else "")
            )
        return (
            f"{weapon_name} is not a compatible fit for {character_name} in ASTRIX's verified pairing data: "
            f"the character uses {required}, while the weapon belongs to {actual}. "
            "This is an ASTRIX compatibility check, not a claim that the weapon is weak in its source game."
            + (f" Game-catalog effect/description: {description}" if description else "")
        )

    if language == "vi":
        return (
            f"{weapon_name} thuộc {game_name} và có trong danh mục vũ khí cục bộ, nhưng mình chưa có bản ghi chấm điểm tương thích ASTRIX đã xác minh cho cặp {character_name} + {weapon_name}. "
            "Mình sẽ không tự gán tier hay điểm."
        )
    return (
        f"{weapon_name} is listed for {game_name}, but there is no verified ASTRIX compatibility score for {character_name} + {weapon_name}. "
        "I won't invent a tier or score."
    )


__all__ = ["answer_unlock_location", "answer_weapon_question", "is_unlock_location_question"]
