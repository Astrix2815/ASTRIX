"""Conservative multilingual turn signals for ASTRIX conversation intelligence.

Signals are short-lived hints, not diagnoses or facts about a player. They are
computed locally from the current message and are never persisted separately.
"""
from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class TurnSignals:
    emotion: str = "neutral"
    tone: str = "neutral"
    urgency: str = "normal"
    humor: str = "neutral"
    request_shape: str = "single"


# Keep cues phrase-based and conservative. The same detector supports the nine
# account languages without translating or rewriting the user's original text.
_EMOTIONS = {
    "frustration": (
        "frustrated", "annoyed", "fed up", "so frustrating", "bực quá", "ức chế",
        "khó chịu thật", "cay thật", "イライラ", "烦死了", "好烦", "짜증나",
        "짜증이 나", "परेशान", "frustrado", "frustrada", "me molesta",
        "ça m'énerve", "énervé", "énervée", "genervt", "frustriert",
    ),
    "sadness": (
        "i feel sad", "i'm sad", "im sad", "feeling down", "feel down",
        "disappointed", "upset", "buồn quá", "mình buồn", "tôi buồn",
        "thất vọng", "tủi thân", "悲しい", "寂しい気持ち", "难过", "伤心",
        "속상해", "슬퍼", "우울해", "उदास", "triste", "decepcionado",
        "déçu", "déçue", "traurig", "enttäuscht",
    ),
    "stress": (
        "stressed", "under pressure", "overwhelmed", "anxious", "worried", "tired", "exhausted",
        "lo lắng", "áp lực quá", "căng thẳng", "quá tải", "mệt", "mệt mỏi", "kiệt sức", "不安", "压力好大", "孤单", "累了", "疲れた",
        "压力很大", "스트레스", "불안해", "부담돼", "피곤해", "तनाव", "थका हुआ", "ansioso",
        "ansiosa", "estresado", "estresada", "stressé", "stressée", "fatigué", "fatiguée",
        "gestresst", "überfordert", "müde", "erschöpft",
    ),
    "excitement": (
        "so excited", "i'm excited", "im excited", "can't wait", "cant wait",
        "háo hức", "mong quá", "期待してる", "楽しみ", "好期待", "好兴奋",
        "기대돼", "신나", "उत्साहित", "emocionado", "emocionada",
        "j'ai hâte", "freue mich", "vorfreude",
    ),
    "confusion": (
        "i'm confused", "im confused", "feeling confused", "don't get it",
        "dont get it", "không hiểu", "mình chưa hiểu", "rối quá", "わからない",
        "よくわからない", "不太懂", "没搞懂", "이해가 안", "잘 모르겠어",
        "समझ नहीं", "no entiendo", "je ne comprends pas", "je comprends pas",
        "ich verstehe nicht",
    ),
    "boredom": (
        "i'm bored", "im bored", "so bored", "chán quá", "buồn chán", "chán ghê",
        "暇だ", "退屈", "好无聊", "无聊死了", "심심해", "지루해", "बोर हो",
        "aburrido", "aburrida", "je m'ennuie", "langweilig",
    ),
    "loneliness": (
        "i feel lonely", "i'm lonely", "im lonely", "feeling alone",
        "cô đơn", "một mình quá", "寂しい", "孤独", "외로워", "외롭다",
        "अकेला महसूस", "me siento solo", "me siento sola", "je me sens seul",
        "je me sens seule", "ich fühle mich allein", "einsam",
    ),
    "positive": (
        "i'm happy", "im happy", "so happy", "i'm proud", "im proud",
        "vui quá", "mình vui", "tự hào quá", "嬉しい", "开心", "太开心了",
        "기뻐", "행복해", "खुश", "feliz", "content", "contente",
        "je suis heureux", "je suis heureuse", "glücklich",
    ),
}

_FORMAL = (
    "please", "could you", "would you", "kindly", "xin vui lòng",
    "làm ơn", "kính nhờ", "恐れ入ります", "お願いします", "请问",
    "麻烦你", "부탁드립니다", "कृपया", "por favor", "s'il vous plaît",
    "bitte",
)
_CASUAL = (
    "lol", "lmao", "ngl", "frfr", "tbh", "bro", "bruh", "dude",
    "ko", "khum", "hong", "dc", "đc", "jz", "mn", "ㅋㅋ", "ㅎㅎ",
    "草", "w", "jaja", "mdr", "ptdr", "jsp", "tkt", "xq", "pq",
    "vllt", "kp", "ka",
)
_HUMOR = (
    "lol", "lmao", "rofl", "haha", "hehe", "jajaja", "mdr", "ptdr",
    "ㅋㅋ", "ㅎㅎ", "草", "wkwk", "kek", "💀", "😂", "🤣",
    "just kidding", "jk", "đùa thôi", "nói đùa", "joke",
)
_URGENT = (
    "urgent", "urgently", "asap", "right now", "immediately", "emergency",
    "gấp", "ngay lập tức", "ngay bây giờ", "cần ngay", "khẩn cấp",
    "至急", "今すぐ", "紧急", "马上", "급해", "지금 당장", "긴급",
    "तुरंत", "अभी", "urgente", "tout de suite", "sofort", "dringend",
)
_MULTI_PART = (
    " and also ", " also ", " plus ", " as well as ", " then ",
    " với cả ", " thêm nữa ", " đồng thời ", " ngoài ra ",
    " además ", " también ", " et aussi ", " ainsi que ",
    " außerdem ", " zusätzlich ", " さらに ", " 另外 ", " 而且 ",
    " 그리고 ", " 또한 ", " साथ ही ",
)


def _has_phrase(value: str, phrase: str) -> bool:
    phrase = str(phrase or "").casefold().strip()
    if not phrase:
        return False
    if any("\u3000" <= char <= "\u9fff" or "\uac00" <= char <= "\ud7af"
           or "\u0900" <= char <= "\u097f" for char in phrase):
        return phrase in value
    return re.search(r"(?<![\w])" + re.escape(phrase) + r"(?![\w])", value) is not None


def _match_category(value: str, categories: dict[str, tuple[str, ...]]) -> str:
    for category, phrases in categories.items():
        if any(_has_phrase(value, phrase) for phrase in phrases):
            return category
    return "neutral"


def analyze_turn(text: str) -> TurnSignals:
    """Extract bounded, explainable hints from one message; never infer a diagnosis."""
    value = re.sub(r"\s+", " ", str(text or "").casefold()).strip()
    if not value:
        return TurnSignals()

    emotion = _match_category(value, _EMOTIONS)
    tone = "formal" if any(_has_phrase(value, phrase) for phrase in _FORMAL) else (
        "casual" if any(_has_phrase(value, phrase) for phrase in _CASUAL) else "neutral"
    )
    urgency = "high" if any(_has_phrase(value, phrase) for phrase in _URGENT) else "normal"
    humor = "playful" if any(_has_phrase(value, phrase) for phrase in _HUMOR) else "neutral"

    question_count = value.count("?") + value.count("？")
    has_list = bool(re.search(r"(?:^|\s)(?:\d+[.)]|[-*•])\s+", value))
    has_multiple_parts = any(phrase in f" {value} " for phrase in _MULTI_PART)
    request_shape = "multi_part" if question_count > 1 or has_list or has_multiple_parts else (
        "fragment" if len(value.split()) <= 3 and question_count == 0 else "single"
    )
    return TurnSignals(
        emotion=emotion, tone=tone, urgency=urgency, humor=humor,
        request_shape=request_shape,
    )


_EMPATHY = {
    "vi": {
        "frustration": "Nghe có vẻ chuyện này đang làm bạn bực thật. Nếu muốn, kể mình đoạn đang vướng nhé — mình cùng bạn gỡ từng bước.",
        "sadness": "Nghe có vẻ hôm nay không dễ dàng với bạn. Nếu muốn kể thêm, mình đang theo dõi câu chuyện; không cần phải vội tìm cách giải quyết ngay.",
        "stress": "Có vẻ bạn đang phải xoay xở khá nhiều. Mình có thể cùng bạn chia nhỏ từng việc để đỡ rối hơn.",
        "excitement": "Nghe háo hức thật đó! Có điều gì khiến bạn mong chờ nhất vậy?",
        "confusion": "Không sao đâu, mình có thể cùng bạn gỡ từng phần. Bạn đang thấy khó hiểu nhất ở chỗ nào?",
        "boredom": "Có vẻ bạn đang hơi chán. Mình có thể đổi gió bằng một chủ đề game hoặc tám chuyện linh tinh.",
        "loneliness": "Cảm giác một mình đôi khi khá nặng nề. Nếu bạn muốn, cứ kể thêm điều đang khiến bạn thấy như vậy nhé.",
        "positive": "Nghe vui thật! Có chuyện gì vừa xảy ra mà khiến bạn phấn khởi vậy?",
    },
    "en": {
        "frustration": "That sounds genuinely frustrating. If you want, tell me where it got stuck and we can work through it one step at a time.",
        "sadness": "Sounds like today has been a rough one. If you want to talk about it, I'm here to follow along—there's no need to rush into fixing anything.",
        "stress": "It sounds like you've got a lot on your plate. We can break it into smaller pieces if that would help.",
        "excitement": "That sounds exciting! What's the part you're looking forward to most?",
        "confusion": "No worries—we can untangle it one piece at a time. Which part feels most confusing?",
        "boredom": "Sounds like you're a bit bored. We could switch things up with a game topic or just chat.",
        "loneliness": "Feeling alone can be heavy. If you'd like, you can tell me a little more about what's been going on.",
        "positive": "That's lovely to hear! What happened that made you feel so good?",
    },
    "ja": {
        "frustration": "それはかなりもどかしいですね。よければ、どこでつまずいたのか一緒に整理しましょう。",
        "sadness": "今日は大変な一日だったようですね。話したければ、急いで解決しようとせずに聞きますよ。",
        "stress": "いろいろ抱えているようですね。必要なら、一つずつ小さく分けて整理しましょう。",
        "excitement": "楽しみですね！いちばん待ち遠しいのは何ですか？",
        "confusion": "大丈夫です。一つずつ整理しましょう。どの部分がいちばん分かりにくいですか？",
        "boredom": "少し退屈しているようですね。ゲームの話でも、気軽なおしゃべりでもしましょうか。",
        "loneliness": "一人だとつらく感じることもありますよね。よければ、何があったのか話してください。",
        "positive": "それはうれしいですね！何かいいことがあったんですか？",
    },
    "zh-CN": {
        "frustration": "听起来这件事确实让你很烦。如果愿意，可以告诉我卡在哪里，我们一步步理清。",
        "sadness": "听起来你今天过得不太容易。如果想聊聊，我会认真跟着你的话题，不急着给出解决方案。",
        "stress": "感觉你最近要处理的事情不少。需要的话，我们可以把它们拆成小步骤。",
        "excitement": "听起来很令人期待！你最期待的是哪一部分？",
        "confusion": "没关系，我们可以一点点理清。你觉得最难理解的是哪一部分？",
        "boredom": "听起来有点无聊。我们可以聊聊游戏，或者随便换个轻松的话题。",
        "loneliness": "感到孤单有时确实不好受。如果你愿意，可以多说说最近发生了什么。",
        "positive": "听起来真不错！发生什么让你这么开心？",
    },
    "ko": {
        "frustration": "정말 답답했겠어요. 괜찮다면 어디에서 막혔는지 말해 주세요. 같이 하나씩 풀어볼게요.",
        "sadness": "오늘이 쉽지 않은 날이었던 것 같아요. 원한다면 서둘러 해결책을 찾기보다 이야기를 먼저 들어볼게요.",
        "stress": "한꺼번에 감당할 일이 많아 보이네요. 원하면 작은 단계로 나눠서 같이 정리해 봐요.",
        "excitement": "정말 기대되겠네요! 가장 기다려지는 부분이 뭐예요?",
        "confusion": "괜찮아요. 하나씩 정리해 봐요. 어떤 부분이 가장 헷갈리나요?",
        "boredom": "조금 지루한가 봐요. 게임 이야기를 하거나 가볍게 다른 주제로 바꿔볼까요?",
        "loneliness": "외로움은 꽤 무겁게 느껴질 수 있어요. 괜찮다면 무슨 일이 있었는지 더 이야기해 주세요.",
        "positive": "좋은 소식이네요! 어떤 일이 있어서 그렇게 기분이 좋아졌어요?",
    },
    "hi": {
        "frustration": "यह सच में परेशान करने वाला लग रहा है। चाहें तो बताइए कहाँ अटके हैं; हम इसे धीरे-धीरे सुलझा सकते हैं।",
        "sadness": "लगता है आज का दिन आसान नहीं रहा। अगर बात करना चाहें, तो मैं सुनने के लिए यहाँ हूँ; अभी समाधान ढूँढ़ना ज़रूरी नहीं।",
        "stress": "लगता है आपके पास एक साथ बहुत कुछ है। चाहें तो हम इसे छोटे-छोटे हिस्सों में बाँट सकते हैं।",
        "excitement": "यह तो रोमांचक लग रहा है! आप सबसे ज़्यादा किस बात का इंतज़ार कर रहे हैं?",
        "confusion": "कोई बात नहीं, हम इसे एक-एक करके समझेंगे। कौन-सा हिस्सा सबसे उलझा हुआ है?",
        "boredom": "लगता है आप थोड़ा ऊब रहे हैं। गेम की बात करें या कोई हल्का-फुल्का विषय चुनें?",
        "loneliness": "अकेलापन भारी लग सकता है। अगर चाहें, तो बता सकते हैं कि क्या चल रहा है।",
        "positive": "यह सुनकर अच्छा लगा! ऐसा क्या हुआ जिससे आप इतने खुश हैं?",
    },
    "es": {
        "frustration": "Vaya, suena realmente frustrante. Si quieres, dime dónde te has atascado y lo vemos paso a paso.",
        "sadness": "Parece que hoy no está siendo un día fácil. Si te apetece hablar, te sigo; no hace falta buscar una solución enseguida.",
        "stress": "Parece que tienes muchas cosas encima. Podemos dividirlas en pasos más pequeños.",
        "excitement": "¡Qué ilusión! ¿Qué es lo que más esperas?",
        "confusion": "No pasa nada; lo aclaramos poco a poco. ¿Qué parte te resulta más confusa?",
        "boredom": "Parece que estás algo aburrido. Podemos hablar de juegos o cambiar a un tema más ligero.",
        "loneliness": "Sentirse solo puede pesar bastante. Si quieres, cuéntame un poco más de lo que está pasando.",
        "positive": "¡Qué bien! ¿Qué ha pasado para que estés tan contento?",
    },
    "fr": {
        "frustration": "Ça a l'air vraiment frustrant. Si tu veux, dis-moi où ça bloque et on démêle ça étape par étape.",
        "sadness": "On dirait que la journée n'a pas été facile. Si tu veux en parler, je t'écoute, sans chercher à tout régler trop vite.",
        "stress": "Tu as l'air d'avoir beaucoup de choses à gérer. On peut les découper en petites étapes.",
        "excitement": "Ça donne envie ! Qu'est-ce que tu attends avec le plus d'impatience ?",
        "confusion": "Pas de souci, on va démêler ça ensemble. Quelle partie te semble la plus confuse ?",
        "boredom": "On dirait que tu t'ennuies un peu. On peut parler de jeux ou choisir un sujet plus léger.",
        "loneliness": "La solitude peut être lourde. Si tu veux, tu peux me raconter un peu ce qui se passe.",
        "positive": "C'est chouette ! Qu'est-ce qui t'a rendu aussi content aujourd'hui ?",
    },
    "de": {
        "frustration": "Das klingt wirklich frustrierend. Wenn du magst, sag mir, wo es hakt, und wir gehen es Schritt für Schritt durch.",
        "sadness": "Das klingt nach einem schwierigen Tag. Wenn du reden möchtest, höre ich zu; wir müssen nicht sofort eine Lösung finden.",
        "stress": "Du scheinst gerade einiges gleichzeitig stemmen zu müssen. Wir können es in kleinere Schritte aufteilen.",
        "excitement": "Das klingt spannend! Worauf freust du dich am meisten?",
        "confusion": "Kein Problem, wir sortieren das gemeinsam. Welcher Teil ist gerade am verwirrendsten?",
        "boredom": "Du scheinst dich etwas zu langweilen. Wir können über Games reden oder ein leichteres Thema wählen.",
        "loneliness": "Einsamkeit kann schwer sein. Wenn du möchtest, erzähl mir ein wenig, was gerade los ist.",
        "positive": "Das freut mich! Was ist passiert, dass du dich so gut fühlst?",
    },
}

_REQUEST_CUES = (
    "can you", "could you", "please help", "help me", "explain", "how do i",
    "what should i", "what can i do", "why ", "how ", "help pls",
    "giúp mình", "giúp tôi", "giải thích", "làm sao", "nên làm gì",
    "どうすれば", "教えて", "帮我", "怎么", "如何", "어떻게", "도와줘",
    "क्या करूँ", "मदद करो", "qué debería", "cómo puedo", "aide-moi",
    "comment faire", "wie soll ich", "hilf mir",
)
_DISCLOSURE_CUES = (
    "i feel", "i'm", "im ", "i am", "feeling", "today is", "today has been",
    "mình", "tôi", "tớ", "em ", "hôm nay", "đang", "mệt", "buồn",
    "悲しい", "寂しい", "つらい", "今日は", "今天", "我觉得", "我很", "最近",
    "나는", "요즘", "기분이", "힘들어", "आज", "मैं", "estoy", "me siento",
    "je me sens", "je suis", "aujourd'hui", "ich fühle", "ich bin",
)


def respond_to_emotional_turn(text: str, language: str = "en") -> str | None:
    """Respond empathetically to clear emotional disclosures, not mixed requests."""
    raw = re.sub(r"\s+", " ", str(text or "").casefold()).strip()
    if not raw or len(raw) > 500 or "?" in raw or "？" in raw:
        return None
    emotion = _match_category(raw, _EMOTIONS)
    if emotion == "neutral":
        return None
    if any(_has_phrase(raw, cue) for cue in _REQUEST_CUES):
        return None
    disclosed = any(_has_phrase(raw, cue) for cue in _DISCLOSURE_CUES)
    if not disclosed:
        return None
    locale = str(language or "en")
    if locale not in _EMPATHY:
        locale = "en"
    return _EMPATHY[locale].get(emotion)
