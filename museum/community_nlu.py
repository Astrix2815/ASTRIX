"""Offline, language-aware input normalization for the ASTRIX community assistant.

This is deliberately a small intent-support layer, not machine translation or a
claim of LLM-level understanding. It preserves user text and adds conservative
aliases for common chat shorthand in the player's configured language.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

_SUPPORTED_LANGUAGES = frozenset({"en", "vi", "ja", "zh-CN", "ko", "hi", "es", "fr", "de"})

_VIETNAMESE_MARKS = re.compile(
    r"[ăâđêôơưĂÂĐÊÔƠƯ"
    r"àáạảãằắặẳẵầấậẩẫèéẹẻẽềếệểễ"
    r"ìíịỉĩòóọỏõồốộổỗờớợởỡùúụủũừứựửữỳýỵỷỹ]"
)
_VIETNAMESE_WORDS = {
    "minh", "toi", "ban", "khong", "ko", "kh", "dc", "duoc",
    "gi", "sao", "lam", "j", "ntn", "vay", "roi", "nhe", "voi",
    "nhung", "cai", "nay", "bt", "biet", "muon", "vs", "cx", "thoi",
    "thich", "neu", "chua", "dang", "kieu", "thay", "tui", "cau",
    "mn", "ng", "nv", "s", "z", "r", "nx", "wa",
}
_ENGLISH_WORDS = {
    "hello", "hi", "hey", "thanks", "thank", "please", "how", "what",
    "why", "when", "where", "which", "who", "is", "are", "you", "can",
    "could", "tell", "explain", "my", "i", "me", "the", "and", "it",
    "this", "that", "do", "does", "would", "should", "have", "has",
}


def detect_language(text: str, fallback: str = "en") -> str:
    """Detect the language of this turn, not merely the player's UI locale."""
    value = unicodedata.normalize("NFKC", str(text or "")).strip()
    if not value:
        return fallback if fallback in _SUPPORTED_LANGUAGES else "en"

    if re.search(r"[\uac00-\ud7af\u1100-\u11ff]", value):
        return "ko"
    if re.search(r"[\u0900-\u097f]", value):
        return "hi"
    if re.search(r"[\u3040-\u30ff]", value):
        return "ja"
    if re.search(r"[\u4e00-\u9fff]", value):
        return "zh-CN"
    tokens = set(re.findall(r"[a-zA-ZÀ-ÿ]+", value.casefold()))
    language_hints = {
        "es": {"hola", "gracias", "quiero", "personaje", "diseño", "historia", "hablame", "háblame", "pero", "porque", "tienes", "esto", "ntp", "xfa", "xq", "pq", "tmb", "precio", "cuanto", "cuánto", "cuesta", "probabilidad"},
        "fr": {"bonjour", "merci", "pourquoi", "parce", "personnage", "personnalité", "caractère", "parle", "histoire", "équipe", "avec", "mais", "comment", "voix", "jeu", "très", "déjà", "mdr", "ptdr", "jsp", "tkt", "slt", "bjr", "dsl", "prix", "combien", "coûte", "coute", "probabilité", "probabilite"},
        "de": {"hallo", "danke", "bitte", "warum", "weil", "charakter", "persönlichkeit", "hintergrundgeschichte", "äußeres", "erzähl", "erzahle", "nicht", "und", "wie", "stimme", "kp", "ka", "vllt", "preis", "kostet", "wahrscheinlichkeit", "funktioniert"},
    }
    for candidate, hints in language_hints.items():
        if len(tokens & hints) >= 1:
            return candidate
    if _VIETNAMESE_MARKS.search(value):
        return "vi"
    vietnamese_hits = len(tokens & _VIETNAMESE_WORDS)
    english_hits = len(tokens & _ENGLISH_WORDS)
    if vietnamese_hits >= 2 or (vietnamese_hits == 1 and english_hits == 0):
        return "vi"
    if english_hits:
        return "en"
    return fallback if fallback in _SUPPORTED_LANGUAGES else "en"


_LATIN_ALIASES = {
    "vi": {
        "ko": "khong", "kh": "khong", "k": "khong",
        "dc": "duoc", "đc": "duoc", "duoc": "duoc",
        "j": "gi", "z": "gi", "ntn": "the nao", "s": "sao",
        "lm": "lam", "mik": "minh", "mk": "minh", "mjk": "minh",
        "bn": "ban", "b": "ban", "vs": "voi", "nx": "nua",
        "n": "nua", "cx": "cung", "cug": "cung", "r": "roi",
        "th": "thoi", "v": "vay", "đg": "dang", "ib": "inbox",
        "mn": "moi nguoi", "ng": "nguoi", "nv": "nhan vat",
        "sao": "sao", "tks": "cam on", "thanks": "cam on",
        "kbt": "khong biet", "kb": "khong biet", "bt": "biet",
        "jz": "gi vay", "mun": "muon", "mún": "muon",
        "thik": "thich", "iu": "yeu", "wa": "qua",
    },
    "en": {
        "wut": "what", "wat": "what", "whut": "what", "helo": "hello", "hlo": "hello", "helllo": "hello",
        "u": "you", "ur": "your", "r": "are",
        "pls": "please", "plz": "please", "thx": "thanks",
        "ty": "thanks", "rn": "right now", "bc": "because",
        "cuz": "because", "tho": "though", "abt": "about",
        "idk": "i do not know", "imo": "in my opinion", "tbh": "to be honest",
        "ngl": "not gonna lie", "btw": "by the way", "wyd": "what are you doing",
        "wya": "where are you", "sup": "what is up", "brb": "be right back",
        "omw": "on my way", "gonna": "going to", "wanna": "want to",
        "frfr": "for real for real", "fr": "for real", "lowkey": "somewhat",
        "highkey": "very", "iykyk": "if you know you know", "no cap": "seriously",
        "teh": "the", "adn": "and", "becuase": "because",
        "recieve": "receive", "charcter": "character", "geod": "geode",
        "crakc": "crack", "infomation": "information",
        "info?": "information",
    },
    "es": {
        "ntp": "no te preocupes", "xq": "por qué", "pq": "por qué",
        "xfa": "por favor", "tmb": "también", "tb": "también",
        "q": "que", "k": "que", "dnd": "donde", "bn": "bien",
        "toy": "estoy", "tas": "estás", "pa": "para", "x": "por",
        "tb": "también", "ns": "no sé", "sipi": "sí",
        "precio": "price", "cuanto": "how much", "cuánto": "how much",
        "cuesta": "cost", "probabilidad": "probability", "probabilidades": "probability",
        "que hace": "what does", "qué hace": "what does", "para que sirve": "what does", "para qué sirve": "what does",
        "como funciona": "how does it work", "cómo funciona": "how does it work", "tipos": "types", "cuales": "which", "cuáles": "which",
    },
    "fr": {
        "mdr": "mort de rire", "ptdr": "pété de rire", "jsp": "je ne sais pas",
        "tkt": "t'inquiète", "slt": "salut", "bjr": "bonjour",
        "dsl": "désolé", "stp": "s'il te plaît", "svp": "s'il vous plaît",
        "bcp": "beaucoup", "pk": "pourquoi", "pq": "pourquoi",
        "cv": "ça va", "sava": "ça va", "koi": "quoi",
        "keske": "qu'est-ce que", "g": "j'ai", "chui": "je suis",
        "prix": "price", "combien": "how much", "coûte": "cost", "coute": "cost",
        "probabilité": "probability", "probabilite": "probability", "fonctionne": "how does it work",
        "types": "types", "quels": "which", "quelles": "which", "à quoi sert": "what does", "a quoi sert": "what does",
    },
    "de": {
        "kp": "kein plan", "ka": "keine ahnung",
        "vllt": "vielleicht", "eig": "eigentlich",
        "nich": "nicht", "net": "nicht", "thx": "danke",
        "gn8": "gute nacht", "moin": "guten morgen",
        "preis": "price", "kostet": "cost", "wahrscheinlichkeit": "probability",
        "funktioniert": "how does it work", "wofür": "what does", "wofur": "what does",
        "arten": "types", "welche": "which",
    },
}

# Phrases in non-Latin scripts are only mapped when they are common, clear
# feature intents. The original script remains in the normalized string.
_SCRIPT_ALIASES = {
    "ja": {
        "こんにちは": " hello ", "やあ": " hello ", "助けて": " help ",
        "使い方": " how to ", "どうやって": " how to ",
        "何ができる": " what can you do ", "ガチャ": " pull ",
        "キャラ": " character ", "キャラクター": " character ",
        "コレクション": " collection ", "チーム": " team ",
        "石": " geode ", "クラック": " crack ",
        "値段": " price ", "価格": " price ", "いくら": " how much ",
        "確率": " probability ", "何をする": " what does ", "何ですか": " what does ",
        "どんな効果": " effect ", "種類": " types ", "一覧": " list ", "比較": " compare ",
    },
    "zh-CN": {
        "你好": " hello ", "嗨": " hello ", "帮我": " help ",
        "怎么用": " how to ", "怎么做": " how to ",
        "能做什么": " what can you do ", "抽卡": " pull ",
        "角色": " character ", "收藏": " collection ",
        "队伍": " team ", "晶石": " geode ",
        "价格": " price ", "價錢": " price ", "多少钱": " how much ",
        "概率": " probability ", "几率": " probability ", "有什么用": " what does ",
        "作用": " effect ", "是什么": " what is ", "有哪些": " which ",
        "种类": " types ", "種類": " types ", "列表": " list ", "比较": " compare ",
    },
    "ko": {
        "안녕": " hello ", "도와줘": " help ", "사용법": " how to ",
        "뭐 할 수 있어": " what can you do ", "뽑기": " pull ",
        "캐릭터": " character ", "컬렉션": " collection ",
        "팀": " team ", "균열": " crack ",
        "가격": " price ", "얼마": " how much ", "확률": " probability ",
        "무슨 효과": " effect ", "무엇을": " what does ", "뭐야": " what is ",
        "종류": " types ", "목록": " list ", "비교": " compare ",
    },
    "hi": {
        "नमस्ते": " hello ", "मदद": " help ", "कैसे करें": " how to ",
        "क्या कर सकते": " what can you do ", "गचा": " pull ",
        "किरदार": " character ", "संग्रह": " collection ",
        "टीम": " team ", "कीमत": " price ", "कितना": " how much ",
        "संभावना": " probability ", "कितनी": " how much ", "क्या करता": " what does ", "क्या है": " what is ",
        "कौन से": " which ", "सूची": " list ", "तुलना": " compare ",
    },
}

# Accentless Vietnamese equivalents of the phrases the intent router knows.
_VI_PHRASES = {
    "xin chao": " hello ", "chao": " hello ",
    "giup": " help ", "lenh": " commands ",
    "lam gi": " what can you do ", "the nao": " how ",
    "tai sao": " why ", "vi sao": " why ",
    "nhan vat": " character ", "bo suu tap": " collection ", "manh thien": " astral shards ",
    "mo khoa": " unlock ", "ho so": " profile ", "thanh tuu": " achievement ",
    "tra cuu": " index ",
    "doi hinh": " team ", "diem danh": " daily ",
    "nhiem vu": " quest ", "dien thoai": " phone ",
    "gia bao nhieu": " price ", "chi phi": " cost ", "ti le": " rate ",
    "co may": " how many ", "la gi": " what is ",
    "noi tai": " passive ", "ky nang": " skill ", "tac dung": " effect ", "hieu ung": " effect ",
    "dap da": " crack ", "mo da": " crack ",
}


def _ascii_fold(value: str) -> str:
    value = value.replace("đ", "d").replace("Đ", "D")
    return "".join(
        char for char in unicodedata.normalize("NFD", value)
        if unicodedata.category(char) != "Mn"
    )


@lru_cache(maxsize=8)
def _compile_alias_pattern(keys: tuple[str, ...]) -> re.Pattern[str]:
    """Compile the small fixed alias dictionaries once, not once per message."""
    return re.compile(
        r"(?<![\w])(" + "|".join(
            sorted((re.escape(key) for key in keys), key=len, reverse=True)
        ) + r")(?![\w])",
        re.IGNORECASE,
    )


_VI_PHRASE_PATTERN = re.compile(
    r"(?<![a-z])(" + "|".join(
        sorted((re.escape(phrase) for phrase in _VI_PHRASES), key=len, reverse=True)
    ) + r")(?![a-z])"
)


def _replace_words(value: str, aliases: dict[str, str]) -> str:
    if not aliases:
        return value
    pattern = _compile_alias_pattern(tuple(aliases))
    return pattern.sub(lambda match: aliases[match.group(0).casefold()], value)

def normalize_message(text: str, language: str = "en") -> str:
    """Return a matching-friendly view while retaining original script/terms."""
    value = unicodedata.normalize("NFKC", str(text or "")).casefold()
    value = re.sub(r"<@!?\d+>", " ", value)
    value = re.sub(r"https?://\S+", " URL ", value)
    value = re.sub(r"\s+", " ", value).strip()
    lang = language if language in _SUPPORTED_LANGUAGES else "en"

    if lang == "vi":
        folded = _ascii_fold(value)
        folded = _replace_words(folded, _LATIN_ALIASES["vi"])
        folded = _VI_PHRASE_PATTERN.sub(
            lambda match: f"{match.group(0)} {_VI_PHRASES[match.group(0)].strip()}",
            folded,
        )
        # Accent folding already preserves Vietnamese word identity for matching.
        # Keep a single token stream; duplicating the entire sentence made compound
        # questions look like repeated clauses and polluted entity/context scoring.
        value = folded
    elif lang in {"en", "es", "fr", "de"}:
        value = _replace_words(value, _LATIN_ALIASES[lang])
    else:
        for phrase, alias in _SCRIPT_ALIASES.get(lang, {}).items():
            if phrase in value:
                value += alias

    # A few cross-language game terms are intentionally recognized regardless
    # of UI language; this helps mixed-language messages without changing reply locale.
    common = {
        "ガチャ": " pull ", "抽卡": " pull ", "뽑기": " pull ",
        "크랙": " crack ", "クラック": " crack ",
        "캐릭터": " character ", "角色": " character ",
    }
    for phrase, alias in common.items():
        if phrase in value:
            value += alias
    return re.sub(r"\s+", " ", value).strip()
