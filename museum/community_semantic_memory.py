"""Small, deterministic cross-lingual concept bridge for personal-memory retrieval.

This is a curated concept lexicon, not a translation model or general semantic
embedding. It adds stable concept features only for clear, high-value preference
phrases across ASTRIX's supported locales.
"""
from __future__ import annotations

import re
from functools import lru_cache

from museum.community_nlu import _SUPPORTED_LANGUAGES, detect_language, normalize_message

# Concept -> locale -> phrases. Keep phrases distinctive to avoid broad personal
# memory disclosure from generic words such as "good", "like", or "character".
_CONCEPT_PHRASES = {
    "answer_concise": {
        "en": ("concise answers", "short answers", "brief answers", "keep it short", "be concise"),
        "vi": ("tra loi ngan gon", "cau tra loi ngan gon", "noi ngan gon", "viet ngan gon"),
        "es": ("respuestas breves", "respuestas concisas", "responde brevemente"),
        "fr": ("réponses courtes", "réponses concises", "réponds brièvement"),
        "de": ("kurze antworten", "knappe antworten", "antworte kurz"),
        "ja": ("簡潔に答えて", "短く答えて", "短い回答"),
        "zh-CN": ("简短回答", "简洁地回答", "回答简洁"),
        "ko": ("짧게 답변", "간결하게 답변", "간단한 답변"),
        "hi": ("संक्षिप्त उत्तर", "छोटे जवाब", "संक्षेप में जवाब"),
    },
    "answer_detailed": {
        "en": ("detailed explanations", "detailed answers", "in depth", "explain thoroughly"),
        "vi": ("giai thich chi tiet", "tra loi chi tiet", "noi ro tung buoc"),
        "es": ("explicaciones detalladas", "respuestas detalladas", "explica en detalle"),
        "fr": ("explications détaillées", "réponses détaillées", "explique en détail"),
        "de": ("detaillierte erklärungen", "ausführliche antworten", "erkläre ausführlich"),
        "ja": ("詳しく説明", "詳しい回答", "詳細に説明"),
        "zh-CN": ("详细解释", "详细回答", "深入解释"),
        "ko": ("자세히 설명", "상세한 답변", "자세한 설명"),
        "hi": ("विस्तृत जवाब", "विस्तार से समझाओ", "विस्तृत व्याख्या"),
    },
    "reply_vietnamese": {
        "en": ("reply in vietnamese", "answer in vietnamese", "use vietnamese"),
        "vi": ("tra loi bang tieng viet", "dung tieng viet", "noi bang tieng viet"),
        "es": ("responde en vietnamita", "usa vietnamita"),
        "fr": ("réponds en vietnamien", "utilise le vietnamien"),
        "de": ("antworte auf vietnamesisch", "verwende vietnamesisch"),
        "ja": ("ベトナム語で答えて", "ベトナム語を使って"),
        "zh-CN": ("用越南语回答", "请用越南语"),
        "ko": ("베트남어로 답변", "베트남어를 사용"),
        "hi": ("वियतनामी में जवाब", "वियतनामी भाषा में"),
    },
    "reply_english": {
        "en": ("reply in english", "answer in english", "use english"),
        "vi": ("tra loi bang tieng anh", "dung tieng anh", "noi bang tieng anh"),
        "es": ("responde en inglés", "usa inglés"),
        "fr": ("réponds en anglais", "utilise l'anglais"),
        "de": ("antworte auf englisch", "verwende englisch"),
        "ja": ("英語で答えて", "英語を使って"),
        "zh-CN": ("用英语回答", "请用英文"),
        "ko": ("영어로 답변", "영어를 사용"),
        "hi": ("अंग्रेज़ी में जवाब", "अंग्रेजी भाषा में"),
    },
    "tone_casual": {
        "en": ("casual tone", "friendly tone", "talk casually", "sound natural"),
        "vi": ("giong noi tu nhien", "noi chuyen than thien", "van phong thoai mai"),
        "es": ("tono informal", "tono cercano", "habla de forma natural"),
        "fr": ("ton décontracté", "ton amical", "parle naturellement"),
        "de": ("lockerer ton", "freundlicher ton", "sprich natürlich"),
        "ja": ("自然な口調", "カジュアルな口調", "親しみやすく話して"),
        "zh-CN": ("轻松语气", "自然一点", "友好的语气"),
        "ko": ("편한 말투", "자연스러운 말투", "친근하게 말해"),
        "hi": ("अनौपचारिक लहजा", "स्वाभाविक तरीके से", "दोस्ताना अंदाज़"),
    },
    "tone_formal": {
        "en": ("formal tone", "professional tone", "speak formally"),
        "vi": ("giong van trang trong", "van phong chuyen nghiep", "noi chuyen trang trong"),
        "es": ("tono formal", "tono profesional"),
        "fr": ("ton formel", "ton professionnel"),
        "de": ("formeller ton", "professioneller ton"),
        "ja": ("丁寧な口調", "フォーマルな口調"),
        "zh-CN": ("正式语气", "专业语气"),
        "ko": ("격식 있는 말투", "공식적인 말투"),
        "hi": ("औपचारिक लहजा", "पेशेवर भाषा"),
    },
    "include_examples": {
        "en": ("include examples", "give me examples", "with examples"),
        "vi": ("dua vi du", "co vi du", "them vi du"),
        "es": ("incluye ejemplos", "dame ejemplos", "con ejemplos"),
        "fr": ("ajoute des exemples", "donne des exemples", "avec des exemples"),
        "de": ("mit beispielen", "gib beispiele", "beispiele hinzufügen"),
        "ja": ("例を入れて", "例を挙げて", "例付きで"),
        "zh-CN": ("举例说明", "提供例子", "加上例子"),
        "ko": ("예시를 들어", "예시 포함", "예를 들어 설명"),
        "hi": ("उदाहरण दो", "उदाहरण सहित", "उदाहरण शामिल करो"),
    },
    "step_by_step": {
        "en": ("step by step", "one step at a time", "in numbered steps"),
        "vi": ("tung buoc mot", "huong dan tung buoc", "lam theo buoc"),
        "es": ("paso a paso", "por pasos"),
        "fr": ("étape par étape", "pas à pas"),
        "de": ("schritt für schritt", "schrittweise"),
        "ja": ("ステップごとに", "一つずつ手順", "順番に説明"),
        "zh-CN": ("一步一步", "分步骤说明", "逐步解释"),
        "ko": ("단계별로", "차근차근 설명", "한 단계씩"),
        "hi": ("चरण दर चरण", "एक एक करके", "क्रमवार समझाओ"),
    },
    "avoid_emoji": {
        "en": ("no emojis", "avoid emojis", "without emojis"),
        "vi": ("khong dung emoji", "khong su dung emoji", "han che emoji"),
        "es": ("sin emojis", "no uses emojis"),
        "fr": ("sans emojis", "évite les emojis"),
        "de": ("keine emojis", "ohne emojis"),
        "ja": ("絵文字を使わない", "絵文字なし"),
        "zh-CN": ("不要使用表情符号", "不要用emoji"),
        "ko": ("이모지 사용하지 마", "이모티콘 없이"),
        "hi": ("इमोजी मत इस्तेमाल करो", "बिना इमोजी"),
    },
}

def _has_phrase(text: str, phrase: str) -> bool:
    if not phrase:
        return False
    # Scripts without whitespace use direct substring matching. Latin phrases
    # require word boundaries so short fragments cannot trigger a concept.
    if re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\u0900-\u097f]", phrase):
        return phrase in text
    return re.search(r"(?<![\w])" + re.escape(phrase) + r"(?![\w])", text) is not None

@lru_cache(maxsize=4096)
def _normalized_phrase(locale: str, phrase: str) -> str:
    return normalize_message(phrase, locale).casefold().strip()

def semantic_memory_concepts(value: str) -> frozenset[str]:
    """Extract conservative cross-lingual concept IDs from a short text."""
    raw = str(value or "").strip()
    if not raw:
        return frozenset()
    detected = detect_language(raw, fallback="en")
    locales = tuple(dict.fromkeys((detected, *_SUPPORTED_LANGUAGES)))
    normalized = {
        locale: normalize_message(raw, locale).casefold()
        for locale in locales
    }
    found: set[str] = set()
    for concept, variants in _CONCEPT_PHRASES.items():
        for locale, phrases in variants.items():
            text = normalized.get(locale)
            if text is None:
                text = normalize_message(raw, locale).casefold()
            if any(_has_phrase(text, _normalized_phrase(locale, phrase)) for phrase in phrases):
                found.add(concept)
                break
    return frozenset(found)
