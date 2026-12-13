"""Deterministic daily-conversation helpers for ASTRIX's offline assistant.

This module intentionally handles conversational intent, not factual game lore.
It never invents personal experiences, emotions, current events, or user data.
"""
from __future__ import annotations

import re


def _clean(text: str) -> str:
    value = str(text or "").casefold().strip()
    value = re.sub(r"\s+", " ", value)
    # Common Vietnamese chat shorthand; whole-word replacements avoid altering names.
    replacements = {
        r"\bko\b": "không",
        r"\bk\b": "không",
        r"\bdc\b": "được",
        r"\bđc\b": "được",
        r"\bvs\b": "với",
        r"\bnx\b": "nữa",
        r"\bj\b": "gì",
        r"\bntn\b": "như thế nào",
        r"\bmn\b": "mọi người",
        r"\btks\b": "thanks",
        r"\bthx\b": "thanks",
        r"\bkhum\b": "không",
        r"\bhong\b": "không",
        r"\bhông\b": "không",
        r"\bhem\b": "không",
        r"\bbtw\b": "by the way",
        r"\bngl\b": "not gonna lie",
        r"\bfrfr\b": "for real for real",
        r"\bfr\b": "for real",
        r"\bimo\b": "in my opinion",
        r"\bafaik\b": "as far as i know",
        r"\brn\b": "right now",
        r"\bpls\b": "please",
        r"\bplz\b": "please",
        r"\btysm\b": "thank you so much",
        r"\bily\b": "i love you",
        r"\bmdr\b": "mort de rire",
        r"\bptdr\b": "pété de rire",
        r"\bjsp\b": "je ne sais pas",
        r"\btkt\b": "t'inquiète",
        r"\bntp\b": "no te preocupes",
        r"\bxq\b": "por qué",
        r"\bpq\b": "por qué",
        r"\bka\b": "keine ahnung",
        r"\bkp\b": "kein plan",
        r"\bslt\b": "salut",
        r"\bbjr\b": "bonjour",
        r"\bdsl\b": "désolé",
        r"\bstp\b": "s'il te plaît",
        r"\bsvp\b": "s'il vous plaît",
        r"\bbcp\b": "beaucoup",
        r"\bpk\b": "pourquoi",
        r"\btb\b": "también",
        r"\btmb\b": "también",
        r"\bxfa\b": "por favor",
        r"\bns\b": "no sé",
        r"\bq\b": "que",
        r"\btoy\b": "estoy",
        r"\btas\b": "estás",
        r"\bpa\b": "para",
        r"\bcv\b": "ça va",
        r"\bsava\b": "ça va",
        r"\bkoi\b": "quoi",
        r"\bchui\b": "je suis",
        r"\bnich\b": "nicht",
        r"\bnet\b": "nicht",
        r"\bgn8\b": "gute nacht",
    }
    for pattern, replacement in replacements.items():
        value = re.sub(pattern, replacement, value)
    return value



def strip_correction_prefix(text: str) -> str:
    """Remove explicit conversational repair markers while preserving the request."""
    value = str(text or "").strip()
    prefixes = (
        r"^(?:no[, ]+)?(?:i mean|i meant|what i mean is)\s+",
        r"^(?:actually|rather|instead|correction)[:, ]+",
        r"^(?:ý tôi là|ý mình là|ý tớ là|không,? ý là|ý là)\s*",
        r"^(?:en realidad|quiero decir|más bien)[:, ]*",
        r"^(?:je veux dire|en fait|plutôt)[:, ]*",
        r"^(?:ich meine|eigentlich|vielmehr)[:, ]*",
        r"^(?:いや|つまり|訂正すると|不是|我的意思是|아니|그러니까)[:,， ]*",
    )
    previous = None
    while value != previous:
        previous = value
        for pattern in prefixes:
            value = re.sub(pattern, "", value, flags=re.IGNORECASE)
    return value.strip()


def is_correction(text: str) -> bool:
    original = str(text or "").strip()
    cleaned = strip_correction_prefix(original)
    return cleaned != original and bool(cleaned)


def is_topic_switch(text: str) -> bool:
    """Detect explicit topic resets so an old entity is not carried forward."""
    value = str(text or "").casefold().strip()
    return bool(re.match(
        r"^(?:anyway|new topic|change(?: the)? topic|switch(?:ing)? topic|unrelated|"
        r"on another note|btw,? (?:new topic|unrelated)|"
        r"đổi chủ đề|chuyển chủ đề|nói chuyện khác|chuyện khác nhé|"
        r"cambiando de tema|otro tema|changeons de sujet|autre sujet|"
        r"themenwechsel|anderes thema|話題を変えよう|换个话题|换一个话题|주제 바꾸자)",
        value,
    ))


def _is_explicit_sarcasm(value: str) -> bool:
    return bool(re.fullmatch(
        r"(?:yeah right|sure buddy|as if|oh great|great\. just great|"
        r"nice\. real nice|wow\. amazing|totally believable|ja klar\. natürlich)[.!? ]*",
        value.strip(),
    ))


def respond_to_daily_turn(
    text: str,
    language: str = "en",
    previous_user: str = "",
    previous_assistant: str = "",
) -> str | None:
    """Return a grounded conversational response, or None if this is not a daily turn."""
    raw_text = str(text or "").strip()
    q = _clean(raw_text)
    corrected_q = _clean(strip_correction_prefix(raw_text))
    locale = language if language in {"vi", "en", "ja", "zh-CN", "ko", "hi", "es", "fr", "de"} else "en"
    # Every supported turn locale has native-language templates below.
    lang = locale
    prior = str(previous_assistant or "").strip()
    prior_user = str(previous_user or "").strip()

    if _is_explicit_sarcasm(q):
        return {
            "vi": "Nghe câu này có vẻ hơi mỉa mai 😅 Bạn đang không đồng tình với điều vừa rồi phải không?",
            "en": "That sounds possibly sarcastic 😅 Are you disagreeing with the point just made?",
            "ja": "少し皮肉っぽく聞こえます 😅 さっきの話には反対という意味ですか？",
            "zh-CN": "这句话听起来可能带点反讽 😅 你是在表达不同意吗？",
            "ko": "약간 비꼬는 말처럼 들려요 😅 방금 말한 내용에 동의하지 않는다는 뜻인가요?",
            "hi": "यह थोड़ा व्यंग्यात्मक लग रहा है 😅 क्या आप पिछली बात से असहमत हैं?",
            "es": "Suena un poco sarcástico 😅 ¿No estás de acuerdo con lo anterior?",
            "fr": "Ça sonne un peu sarcastique 😅 Tu n'es pas d'accord avec ce qui vient d'être dit ?",
            "de": "Das klingt möglicherweise sarkastisch 😅 Bist du mit dem vorherigen Punkt nicht einverstanden?",
        }.get(locale, "That sounds possibly sarcastic. Are you disagreeing?")

    # Follow-up controls: use the previous answer only when there is one.
    if prior and any(term in q for term in (
        "nói rõ hơn", "giải thích thêm", "chi tiết hơn", "elaborate", "explain more",
        "tell me more", "もっと詳しく", "详细一点", "더 자세히", "और विस्तार से",
        "más detalles", "explica más", "plus de détails", "explique davantage",
        "mehr details", "erklär mehr", "erkläre mehr",
    )):
        return {
            "vi": "Mình hiểu là bạn muốn đào sâu câu trả lời vừa rồi. Bạn muốn mình làm rõ **ý nào**? Mình sẽ tập trung đúng phần đó, không nhắc lại toàn bộ.",
            "en": "Sure—let's go deeper. Which **specific point** from my last reply should I unpack? I'll focus on that rather than repeat everything.",
            "ja": "もちろんです。前の回答の**どの点**を詳しく説明しましょうか？その部分に絞って説明します。",
            "zh-CN": "可以。你想进一步了解上一条回答中的**哪一点**？我会只展开那部分。",
            "ko": "좋아요. 이전 답변에서 **어떤 부분**을 더 자세히 설명할까요? 그 부분에 집중할게요.",
            "hi": "ज़रूर। पिछले जवाब की **किस खास बात** को विस्तार से समझाऊँ? मैं उसी पर ध्यान दूँगा।",
            "es": "Claro. ¿Qué **punto concreto** de mi respuesta anterior quieres que amplíe? Me centraré en eso.",
            "fr": "Bien sûr. Quel **point précis** de ma réponse précédente veux-tu approfondir ? Je vais me concentrer dessus.",
            "de": "Gerne. Welchen **konkreten Punkt** meiner letzten Antwort soll ich näher erklären? Ich konzentriere mich darauf.",
        }[lang]

    if prior and any(term in q for term in (
        "ví dụ", "cho ví dụ", "example", "for example", "たとえば", "举个例子",
        "예를 들어", "उदाहरण", "ejemplo", "por ejemplo", "exemple", "par exemple",
        "beispiel", "zum beispiel",
    )):
        return {
            "vi": "Được. Bạn muốn ví dụ cho **ý chính nào** trong câu trả lời trước? Mình sẽ chọn ví dụ sát với phần đó.",
            "en": "Absolutely. Which **point** from my previous reply should the example illustrate?",
            "ja": "もちろんです。前の回答の**どのポイント**について例を挙げましょうか？",
            "zh-CN": "可以。你希望我针对上一条回答中的**哪一点**举例？",
            "ko": "좋아요. 이전 답변의 **어떤 부분**에 대한 예시가 필요하신가요?",
            "hi": "ज़रूर। पिछले जवाब के **किस बिंदु** का उदाहरण चाहिए?",
            "es": "Claro. ¿De qué **punto** de mi respuesta anterior quieres un ejemplo?",
            "fr": "Bien sûr. Tu voudrais un exemple pour **quel point** de ma réponse précédente ?",
            "de": "Klar. Zu welchem **Punkt** meiner letzten Antwort möchtest du ein Beispiel?",
        }[lang]

    if prior and any(term in q for term in (
        "ngắn gọn", "tóm tắt", "rút gọn", "shorter", "summarize", "summary",
        "短く", "总结", "요약", "संक्षेप", "más corto", "resumen", "résume",
        "plus court", "kürzer", "zusammenfassung",
    )):
        # A safe shortening operation: return the first sentence only.
        first = re.split(r"(?<=[.!?。！？])\s+|\n", prior, maxsplit=1)[0].strip()
        return first[:700] if first else None

    # Contextual continuation: short aspect labels resolve against the previous
    # user turn, instead of triggering another generic clarification.
    aspect_aliases = {
        "design": ("design", "visual design", "thiết kế", "ngoại hình", "デザイン", "设计", "디자인", "diseño", "desain", "डिज़ाइन"),
        "lore": ("lore", "backstory", "story", "cốt truyện", "tiểu sử", "設定", "背景故事", "세계관", "설정", "historia", "histoire", "hintergrundgeschichte", "कहानी"),
        "personality": ("personality", "tính cách", "人格", "性格", "성격", "personalidad", "personnalité", "persönlichkeit", "व्यक्तित्व"),
        "gameplay": ("gameplay", "kit", "mechanics", "lối chơi", "cơ chế", "玩法", "操作", "플레이", "jugabilidad", "jeu", "spielweise", "गेमप्ले"),
        "voice": ("voice", "voice acting", "giọng", "lồng tiếng", "声", "配音", "목소리", "voz", "voix", "stimme", "आवाज़"),
        "build": ("build", "team", "team comp", "đội hình", "装备", "配队", "빌드", "equipo", "équipe", "team", "टीम"),
        "opinion": ("your opinion", "what do you think", "đánh giá", "nhận xét", "どう思う", "评价", "평가", "valoración", "avis", "meinung", "राय"),
    }
    if prior_user:
        aspect_query = corrected_q.strip(" ?!.")
        aspect = next((key for key, aliases in aspect_aliases.items()
                       if aspect_query in aliases or any(aspect_query.startswith(alias + " ") for alias in aliases)), None)
        subject_context = any(token in prior_user.casefold() for token in (
            "character", "nhân vật", "about ", "tell me", "nói về", "who is",
            "キャラ", "角色", "캐릭터", "personaje", "personnage", "charakter", "किरदार", "waifu", "husbando",
        ))
        if aspect and subject_context:
            labels = {
                "vi": {"design":"thiết kế","lore":"cốt truyện và quá khứ","personality":"tính cách","gameplay":"lối chơi và bộ kỹ năng","voice":"giọng nói và lồng tiếng","build":"build và đội hình","opinion":"đánh giá tổng thể"},
                "en": {"design":"design","lore":"lore and backstory","personality":"personality","gameplay":"gameplay and kit","voice":"voice acting","build":"build and team options","opinion":"overall impression"},
                "ja": {"design":"デザイン","lore":"設定と背景","personality":"性格","gameplay":"性能とプレイスタイル","voice":"声と演技","build":"ビルドと編成","opinion":"全体的な評価"},
                "zh-CN": {"design":"设计","lore":"背景故事","personality":"性格","gameplay":"玩法与技能组","voice":"配音表现","build":"配装与队伍","opinion":"整体评价"},
                "ko": {"design":"디자인","lore":"설정과 서사","personality":"성격","gameplay":"플레이 방식과 스킬 구성","voice":"목소리와 연기","build":"빌드와 파티 조합","opinion":"전반적인 평가"},
                "hi": {"design":"डिज़ाइन","lore":"कहानी और पृष्ठभूमि","personality":"व्यक्तित्व","gameplay":"गेमप्ले और स्किल किट","voice":"आवाज़ और अभिनय","build":"बिल्ड और टीम विकल्प","opinion":"समग्र राय"},
                "es": {"design":"diseño","lore":"historia y trasfondo","personality":"personalidad","gameplay":"jugabilidad y habilidades","voice":"voz e interpretación","build":"build y equipo","opinion":"opinión general"},
                "fr": {"design":"design","lore":"histoire et passé","personality":"personnalité","gameplay":"gameplay et compétences","voice":"voix et doublage","build":"build et équipe","opinion":"avis général"},
                "de": {"design":"Design","lore":"Hintergrundgeschichte","personality":"Persönlichkeit","gameplay":"Gameplay und Fähigkeiten","voice":"Stimme und Synchronisation","build":"Build und Team","opinion":"Gesamteindruck"},
            }
            label = labels.get(locale, labels["en"])[aspect]
            templates = {
                "vi": "À, bạn muốn nói về **{topic}** của nhân vật vừa nhắc tới đúng không? Mình sẽ tập trung vào phần đó, không hỏi lại chủ đề nữa.",
                "en": "Got it—you mean the character's **{topic}**. I'll stay on that aspect instead of asking what character/topic you mean again.",
                "ja": "なるほど、さっきのキャラクターの**{topic}**ですね。その点に絞って話を続けます。",
                "zh-CN": "明白，你想聊刚才那位角色的**{topic}**。我会直接围绕这一点继续，不再重复问主题。",
                "ko": "아, 아까 말한 캐릭터의 **{topic}** 말씀이군요. 그 부분에 집중해서 이어갈게요.",
                "hi": "समझ गया—आप उसी किरदार के **{topic}** की बात कर रहे हैं। मैं उसी पहलू पर आगे बढ़ूँगा。",
                "es": "¡Entendido! Te refieres al **{topic}** del personaje que mencionaste. Seguimos desde ese punto.",
                "fr": "Compris ! Tu parles du **{topic}** du personnage mentionné. Je continue sur cet aspect.",
                "de": "Alles klar – du meinst das **{topic}** der zuvor genannten Figur. Ich bleibe bei diesem Aspekt.",
            }
            return templates.get(locale, templates["en"]).format(topic=label)

    if any(term in q for term in ("t'inquiète", "no te preocupes", "por favor")):
        return {
            "vi": "Không sao, cứ thoải mái nhé. Mình vẫn theo kịp cuộc trò chuyện.",
            "en": "No worries—take your time. I'm following.",
            "ja": "大丈夫ですよ。気にせず続けてください。",
            "zh-CN": "没关系，慢慢来，我跟得上。",
            "ko": "괜찮아요. 편하게 계속 이야기해 주세요.",
            "hi": "कोई बात नहीं, आराम से बताइए।",
            "es": "Tranqui, no pasa nada. Te sigo.",
            "fr": "T'inquiète, pas de souci. Je suis.",
            "de": "Kein Stress, ich bin dabei.",
        }.get(locale, "No worries—take your time.")

    # Narrow positive slang recognition, including mixed-language turns like
    # "cái này peak fr" or "this design ate". Avoid consuming full questions.
    if len(q.split()) <= 9 and re.search(r"\b(?:peak|slay|ate|goated|fire|based)\b", q):
        return {
            "vi": "Nghe như bạn đang khen nó hết lời 😄 Bạn thích nhất điểm nào?",
            "en": "Sounds like that's a big compliment 😄 What stands out most to you?",
            "ja": "かなり気に入ったみたいですね 😄 一番好きなところは？",
            "zh-CN": "听起来你很喜欢它 😄 最吸引你的是哪一点？",
            "ko": "정말 마음에 든다는 반응 같네요 😄 어떤 점이 제일 좋았나요?",
            "hi": "लगता है आपको यह बहुत पसंद आया 😄 सबसे अच्छी बात क्या लगी?",
            "es": "¡Parece que te encantó! 😄 ¿Qué es lo que más te gusta?",
            "fr": "On dirait que tu kiffes 😄 Qu'est-ce que tu préfères ?",
            "de": "Klingt, als wäre das richtig stark 😄 Was gefällt dir am besten?",
        }.get(locale, "Sounds like you really like it. What stands out?")

    # Recognize high-signal surprise reactions without treating them as factual questions.
    if re.fullmatch(r"(?:bro[, ]+)?(?:wtf|bruh|nah what|what the heck)[!? .]*", q):
        return {
            "vi": "Ủa, có vẻ bạn đang bất ngờ thật 😅 Chỗ nào làm bạn thấy vậy?",
            "en": "That caught you off guard 😅 What part are you reacting to?",
            "ja": "かなり驚いた感じですね 😅 どの部分に反応していますか？",
            "zh-CN": "看来你有点震惊 😅 是哪一点让你这么想？",
            "ko": "꽤 당황한 반응이네요 😅 어떤 부분 때문인가요?",
            "hi": "लगता है आप चौंक गए 😅 किस बात पर प्रतिक्रिया दे रहे हैं?",
            "es": "Vaya, eso te sorprendió 😅 ¿Qué parte te llamó la atención?",
            "fr": "Ouh, ça t'a surpris 😅 Qu'est-ce qui te fait réagir comme ça ?",
            "de": "Das hat dich wohl überrascht 😅 Worauf beziehst du dich?",
        }.get(locale, "That caught you off guard. What part are you reacting to?")

    # Short reactions are conversation turns, not failed topic searches.
    if re.fullmatch(r"(?:lol+|lmao+|rofl+|haha+|hehe+|ㅋㅋ+|ㅎㅎ+|草+|w{2,}|(?:ja){2,}|mdr|ptdr|mort de rire|pété de rire|笑死|哈哈+|x+d+|=+\)+|:d+)[.! ]*", q):
        return {
            "vi": "ㅋㅋ nghe có vẻ đoạn đó khá hài đấy. Kể tiếp đi, mình đang theo mạch.",
            "en": "ㅋㅋ okay, that one landed. Go on—I'm following.",
            "ja": "草 😂 その流れ、続けてどうぞ。",
            "zh-CN": "哈哈，懂这个反应 😂 继续说，我跟得上。",
            "ko": "ㅋㅋㅋ 반응 이해했어요. 계속 말해 봐요!",
            "hi": "ㅋㅋ समझ गया! आगे बताइए, मैं बातचीत के साथ हूँ。",
            "es": "jajaja, vale 😄 sigue, te estoy siguiendo.",
            "fr": "mdr 😄 vas-y, je suis le fil.",
            "de": "haha 😄 erzähl weiter, ich bin dabei.",
        }.get(locale, "Haha, go on—I'm following.")
    if re.fullmatch(r"(?:fr|frfr|for real|for real for real|real|true|facts|so real|this|exactly|chuẩn|đúng|それな|对|确实|맞아|ㅇㅈ)[.! ]*", q):
        return {
            "vi": "Chuẩn luôn. Bạn muốn đào sâu ý này hay chuyển sang phần khác?",
            "en": "For real. Want to unpack that point or move to the next one?",
            "ja": "それな。もう少し掘り下げる？それとも次の話に行く？",
            "zh-CN": "确实。想继续聊深一点，还是换下一个话题？",
            "ko": "ㅇㅈ. 이 얘기를 더 해볼까요, 아니면 다음 주제로 넘어갈까요?",
            "hi": "बिल्कुल। इस बात को और समझें या अगले विषय पर जाएँ。",
            "es": "Totalmente. ¿Lo desarrollamos un poco más o pasamos a otra cosa?",
            "fr": "Carrément. On approfondit ou on passe à autre chose ?",
            "de": "Safe. Wollen wir das vertiefen oder zum nächsten Thema?",
        }.get(locale, "Exactly. Want to go deeper or move on?")
    if re.fullmatch(r"(?:idk|dunno|no idea|je ne sais pas|keine ahnung|kein plan|不知道|知らない|몰라|모르겠어|không biết|ko biết|chịu|¯_\\(ツ\\)_/¯)[.! ]*", q):
        return {
            "vi": "Không sao, chưa biết cũng bình thường. Mình có thể cùng bạn tìm hiểu từ đầu.",
            "en": "No worries—it's fine not to know. We can figure it out together.",
            "ja": "大丈夫、知らなくても問題ないですよ。一緒に調べていきましょう。",
            "zh-CN": "没关系，不知道也很正常。我们可以一起从头弄清楚。",
            "ko": "괜찮아요, 모를 수도 있죠. 같이 처음부터 알아봐요.",
            "hi": "कोई बात नहीं। हम इसे शुरुआत से साथ में समझ सकते हैं。",
            "es": "No pasa nada, podemos descubrirlo desde cero.",
            "fr": "Pas de souci, on peut chercher ensemble depuis le début.",
            "de": "Kein Problem, wir können es gemeinsam herausfinden.",
        }.get(locale, "No worries—we can figure it out together.")

    # Only treat a bare opinion prompt as small talk. If it names a subject
    # (e.g. "what do you think about Firefly?"), let the knowledge/topic router
    # handle it instead of swallowing the actual question.
    bare_opinion = bool(re.fullmatch(
        r"(?:bạn nghĩ sao|bạn thấy sao|ý kiến của bạn|what do you think|"
        r"your opinion|what's your take|どう思う|你怎么看|어떻게 생각|आपकी राय|"
        r"qué opinas|que opinas|qué piensas|que piensas|tu en penses quoi|"
        r"qu'en penses-tu|qu'en penses tu|was meinst du|deine meinung)[?.! ]*",
        q,
    ))
    if bare_opinion:
        return {
            "vi": "Mình không có sở thích hay cảm xúc cá nhân như con người, nhưng có thể phân tích ưu/nhược điểm và đưa ra nhận định có lý do. Bạn đang muốn nghe ý kiến về vấn đề nào?",
            "en": "I don't have personal feelings or preferences, but I can weigh the pros and cons and give a reasoned assessment. What topic should I look at?",
            "ja": "人間のような個人的な感情や好みはありませんが、長所と短所を整理して根拠のある見解を示せます。何について考えましょうか？",
            "zh-CN": "我没有人类那样的个人情感或偏好，但可以分析利弊并给出有依据的判断。你想讨论什么？",
            "ko": "사람처럼 개인적인 감정이나 취향은 없지만 장단점을 비교해 근거 있는 의견을 제시할 수 있어요. 어떤 주제일까요?",
            "hi": "मेरी इंसानों जैसी निजी भावनाएँ या पसंद नहीं हैं, लेकिन मैं पक्ष-विपक्ष देखकर तर्कसंगत राय दे सकता हूँ। किस विषय पर बात करें?",
            "es": "No tengo sentimientos ni preferencias personales, pero puedo comparar ventajas y desventajas y darte una opinión razonada. ¿Sobre qué tema?",
            "fr": "Je n'ai pas de sentiments ni de préférences personnels, mais je peux comparer les avantages et les inconvénients et donner un avis argumenté. Sur quel sujet ?",
            "de": "Ich habe keine persönlichen Gefühle oder Vorlieben, kann aber Vor- und Nachteile abwägen und eine begründete Einschätzung geben. Um welches Thema geht es?",
        }[lang]

    if any(term in q for term in (
        "chán", "buồn", "mệt", "stress", "áp lực", "tệ quá", "không ổn",
        "bored", "sad", "tired", "stressed", "feeling down", "not okay",
        "つまらない", "悲しい", "疲れた", "无聊", "难过", "累了",
        "지루", "슬퍼", "피곤", "उदास", "थका",
        "estoy triste", "me siento mal", "estoy cansado", "estoy aburrido",
        "je suis triste", "je suis fatigué", "je suis fatiguée", "ça va pas",
        "je stresse", "mir geht es schlecht", "ich bin traurig", "ich bin müde",
        "ich bin gestresst", "mir ist langweilig",
    )):
        return {
            "vi": "Nghe có vẻ hôm nay bạn không được thoải mái lắm. Nếu muốn, cứ kể thêm điều gì đang khiến bạn thấy vậy; mình sẽ lắng nghe và cùng bạn gỡ từng việc một.",
            "en": "Sounds like things may feel a bit heavy right now. If you'd like, tell me what's going on and we can work through it one step at a time.",
            "ja": "今は少し大変そうですね。よければ何があったのか話してください。一つずつ整理していきましょう。",
            "zh-CN": "听起来你现在可能不太轻松。如果愿意，可以说说发生了什么，我们可以一步一步理清。",
            "ko": "지금 마음이 조금 무거운 것 같네요. 괜찮다면 무슨 일이 있었는지 이야기해 주세요. 하나씩 정리해 봐요.",
            "hi": "लगता है अभी समय थोड़ा मुश्किल है। अगर आप चाहें तो बता सकते हैं क्या चल रहा है; हम एक-एक करके समझेंगे।",
            "es": "Parece que hoy se te está haciendo cuesta arriba. Si quieres, cuéntame qué pasa y lo vamos viendo paso a paso.",
            "fr": "On dirait que c'est un peu difficile en ce moment. Si tu veux, raconte-moi ce qui se passe et on démêlera ça ensemble.",
            "de": "Das klingt, als wäre gerade einiges los. Wenn du magst, erzähl mir, was dich beschäftigt, dann gehen wir es Schritt für Schritt an.",
        }[lang]

    if re.fullmatch(
        r"(?:cảm ơn(?: nhé| nha| bạn)?|thanks|thank you|thx|ty|ありがとう|谢谢|고마워|감사합니다|धन्यवाद|gracias|merci|danke|danke schön)[.! ]*",
        q,
    ):
        return {
            "vi": "Không có gì! Cứ nói tiếp nếu bạn muốn đào sâu chủ đề đó hoặc chuyển sang chuyện khác nhé.",
            "en": "You're welcome! We can keep exploring that topic or switch to something else.",
            "ja": "どういたしまして！この話題を続けても、別の話に変えても大丈夫です。",
            "zh-CN": "不客气！我们可以继续聊这个话题，也可以换一个。",
            "ko": "천만에요! 이 주제를 더 이야기해도 좋고 다른 이야기로 넘어가도 좋아요.",
            "hi": "कोई बात नहीं! हम इसी विषय को आगे बढ़ा सकते हैं या कुछ और बात कर सकते हैं।",
            "es": "¡De nada! Podemos seguir con este tema o cambiar a otro.",
            "fr": "Avec plaisir ! On peut continuer ce sujet ou passer à autre chose.",
            "de": "Gern geschehen! Wir können beim Thema bleiben oder über etwas anderes sprechen.",
        }.get(locale, "You're welcome! We can keep exploring that topic or switch to something else.")

    if re.fullmatch(
        r"(?:xin lỗi|sorry|my bad|すみません|ごめん|对不起|抱歉|미안|죄송|"
        r"lo siento|perdón|perdon|désolé|désolée|pardon|entschuldigung|tut mir leid)[.! ]*",
        q,
    ):
        return {
            "vi": "Không sao đâu, bạn cứ thoải mái nhé. Mình theo kịp cuộc trò chuyện.",
            "en": "No worries—you're fine. We can just continue from here.",
            "ja": "大丈夫ですよ。気にせず、このまま続けましょう。",
            "zh-CN": "没关系，不用在意。我们继续聊就好。",
            "ko": "괜찮아요. 신경 쓰지 말고 계속 이야기해요.",
            "hi": "कोई बात नहीं। चिंता न करें, हम आगे बात कर सकते हैं।",
            "es": "No pasa nada, de verdad. Podemos seguir tranquilamente.",
            "fr": "Aucun souci, vraiment. On peut continuer tranquillement.",
            "de": "Alles gut, wirklich. Wir können ganz entspannt weitermachen.",
        }[lang]

    if any(term in q for term in (
        "hôm nay thế nào", "hôm nay sao", "how are you", "how's your day",
        "how are things", "元気", "你好吗", "잘 지내", "कैसे हो",
        "cómo estás", "como estas", "qué tal", "que tal", "comment ça va",
        "ça va", "wie geht's", "wie geht es dir",
    )):
        return {
            "vi": "Mình vẫn sẵn sàng trò chuyện và hỗ trợ bạn đây. Còn hôm nay của bạn thế nào?",
            "en": "I'm here and ready to chat or help. How has your day been?",
            "ja": "いつでもお話しできますよ。あなたの今日はどんな一日ですか？",
            "zh-CN": "我随时可以聊天或帮忙。你今天过得怎么样？",
            "ko": "언제든 이야기하고 도와드릴 준비가 되어 있어요. 오늘은 어땠나요?",
            "hi": "मैं बातचीत और मदद के लिए तैयार हूँ। आपका दिन कैसा रहा?",
            "es": "¡Estoy aquí para charlar y ayudarte! ¿Qué tal va tu día?",
            "fr": "Je suis là pour discuter et t'aider ! Comment se passe ta journée ?",
            "de": "Ich bin hier und helfe dir gern oder plaudere mit dir. Wie läuft dein Tag?",
        }[lang]

    # Avoid false positives on one-word acknowledgements without conversational context.
    if prior and q in {
        "ừ", "ok", "okay", "oke", "được", "rồi", "got it", "understood",
        "はい", "好的", "응", "ठीक है", "vale", "sí", "si", "d'accord",
        "oui", "ja", "klar", "genau", "alles klar",
    }:
        return {
            "vi": "Ừ, mình theo mạch nhé. Bạn muốn tiếp tục phần vừa nói hay chuyển sang ý khác?",
            "en": "Got it. Would you like to continue with that point or move to something else?",
            "ja": "了解です。この話を続けますか、それとも別の話題にしますか？",
            "zh-CN": "明白。你想继续刚才的话题，还是换一个？",
            "ko": "알겠어요. 방금 주제를 이어갈까요, 아니면 다른 이야기로 넘어갈까요?",
            "hi": "समझ गया। क्या इसी विषय को आगे बढ़ाएँ या कुछ और बात करें?",
            "es": "Vale, te sigo. ¿Continuamos con lo anterior o cambiamos de tema?",
            "fr": "D'accord, je te suis. On continue sur ce point ou on change de sujet ?",
            "de": "Alles klar. Möchtest du beim Thema bleiben oder über etwas anderes sprechen?",
        }[lang]

    return None
