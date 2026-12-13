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
    }
    for pattern, replacement in replacements.items():
        value = re.sub(pattern, replacement, value)
    return value


def respond_to_daily_turn(
    text: str,
    language: str = "en",
    previous_user: str = "",
    previous_assistant: str = "",
) -> str | None:
    """Return a grounded conversational response, or None if this is not a daily turn."""
    q = _clean(text)
    lang = language if language in {"vi", "en", "ja", "zh-CN", "ko", "hi"} else "en"
    prior = str(previous_assistant or "").strip()
    prior_user = str(previous_user or "").strip()

    # Follow-up controls: use the previous answer only when there is one.
    if prior and any(term in q for term in (
        "nói rõ hơn", "giải thích thêm", "chi tiết hơn", "elaborate", "explain more",
        "tell me more", "もっと詳しく", "详细一点", "더 자세히", "और विस्तार से",
    )):
        return {
            "vi": "Mình hiểu là bạn muốn đào sâu câu trả lời vừa rồi. Bạn muốn mình làm rõ **ý nào**? Mình sẽ tập trung đúng phần đó, không nhắc lại toàn bộ.",
            "en": "Sure—let's go deeper. Which **specific point** from my last reply should I unpack? I'll focus on that rather than repeat everything.",
            "ja": "もちろんです。前の回答の**どの点**を詳しく説明しましょうか？その部分に絞って説明します。",
            "zh-CN": "可以。你想进一步了解上一条回答中的**哪一点**？我会只展开那部分。",
            "ko": "좋아요. 이전 답변에서 **어떤 부분**을 더 자세히 설명할까요? 그 부분에 집중할게요.",
            "hi": "ज़रूर। पिछले जवाब की **किस खास बात** को विस्तार से समझाऊँ? मैं उसी पर ध्यान दूँगा।",
        }[lang]

    if prior and any(term in q for term in (
        "ví dụ", "cho ví dụ", "example", "for example", "たとえば", "举个例子",
        "예를 들어", "उदाहरण",
    )):
        return {
            "vi": "Được. Bạn muốn ví dụ cho **ý chính nào** trong câu trả lời trước? Mình sẽ chọn ví dụ sát với phần đó.",
            "en": "Absolutely. Which **point** from my previous reply should the example illustrate?",
            "ja": "もちろんです。前の回答の**どのポイント**について例を挙げましょうか？",
            "zh-CN": "可以。你希望我针对上一条回答中的**哪一点**举例？",
            "ko": "좋아요. 이전 답변의 **어떤 부분**에 대한 예시가 필요하신가요?",
            "hi": "ज़रूर। पिछले जवाब के **किस बिंदु** का उदाहरण चाहिए?",
        }[lang]

    if prior and any(term in q for term in (
        "ngắn gọn", "tóm tắt", "rút gọn", "shorter", "summarize", "summary",
        "短く", "总结", "요약", "संक्षेप",
    )):
        # A safe shortening operation: return the first sentence only.
        first = re.split(r"(?<=[.!?。！？])\s+|\n", prior, maxsplit=1)[0].strip()
        return first[:700] if first else None

    # Only treat a bare opinion prompt as small talk. If it names a subject
    # (e.g. "what do you think about Firefly?"), let the knowledge/topic router
    # handle it instead of swallowing the actual question.
    bare_opinion = bool(re.fullmatch(
        r"(?:bạn nghĩ sao|bạn thấy sao|ý kiến của bạn|what do you think|"
        r"your opinion|what's your take|どう思う|你怎么看|어떻게 생각|आपकी राय)[?.! ]*",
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
        }[lang]

    if any(term in q for term in (
        "chán", "buồn", "mệt", "stress", "áp lực", "tệ quá", "không ổn",
        "bored", "sad", "tired", "stressed", "feeling down", "not okay",
        "つまらない", "悲しい", "疲れた", "无聊", "难过", "累了",
        "지루", "슬퍼", "피곤", "उदास", "थका",
    )):
        return {
            "vi": "Nghe có vẻ hôm nay bạn không được thoải mái lắm. Nếu muốn, cứ kể thêm điều gì đang khiến bạn thấy vậy; mình sẽ lắng nghe và cùng bạn gỡ từng việc một.",
            "en": "Sounds like things may feel a bit heavy right now. If you'd like, tell me what's going on and we can work through it one step at a time.",
            "ja": "今は少し大変そうですね。よければ何があったのか話してください。一つずつ整理していきましょう。",
            "zh-CN": "听起来你现在可能不太轻松。如果愿意，可以说说发生了什么，我们可以一步一步理清。",
            "ko": "지금 마음이 조금 무거운 것 같네요. 괜찮다면 무슨 일이 있었는지 이야기해 주세요. 하나씩 정리해 봐요.",
            "hi": "लगता है अभी समय थोड़ा मुश्किल है। अगर आप चाहें तो बता सकते हैं क्या चल रहा है; हम एक-एक करके समझेंगे।",
        }[lang]

    if any(term in q for term in (
        "cảm ơn", "thanks", "thank you", "thx", "ありがとう", "谢谢", "고마워", "धन्यवाद",
    )):
        return {
            "vi": "Không có gì! Cứ nói tiếp nếu bạn muốn đào sâu chủ đề đó hoặc chuyển sang chuyện khác nhé.",
            "en": "You're welcome! We can keep exploring that topic or switch to something else.",
            "ja": "どういたしまして！この話題を続けても、別の話に変えても大丈夫です。",
            "zh-CN": "不客气！我们可以继续聊这个话题，也可以换一个。",
            "ko": "천만에요! 이 주제를 더 이야기해도 좋고 다른 이야기로 넘어가도 좋아요.",
            "hi": "कोई बात नहीं! हम इसी विषय को आगे बढ़ा सकते हैं या कुछ और बात कर सकते हैं।",
        }[lang]

    if any(term in q for term in (
        "xin lỗi", "sorry", "my bad", "すみません", "ごめん", "对不起", "抱歉", "미안", "죄송",
    )):
        return {
            "vi": "Không sao đâu, bạn cứ thoải mái nhé. Mình theo kịp cuộc trò chuyện.",
            "en": "No worries—you're fine. We can just continue from here.",
            "ja": "大丈夫ですよ。気にせず、このまま続けましょう。",
            "zh-CN": "没关系，不用在意。我们继续聊就好。",
            "ko": "괜찮아요. 신경 쓰지 말고 계속 이야기해요.",
            "hi": "कोई बात नहीं। चिंता न करें, हम आगे बात कर सकते हैं।",
        }[lang]

    if any(term in q for term in (
        "hôm nay thế nào", "hôm nay sao", "how are you", "how's your day",
        "how are things", "元気", "你好吗", "잘 지내", "कैसे हो",
    )):
        return {
            "vi": "Mình vẫn sẵn sàng trò chuyện và hỗ trợ bạn đây. Còn hôm nay của bạn thế nào?",
            "en": "I'm here and ready to chat or help. How has your day been?",
            "ja": "いつでもお話しできますよ。あなたの今日はどんな一日ですか？",
            "zh-CN": "我随时可以聊天或帮忙。你今天过得怎么样？",
            "ko": "언제든 이야기하고 도와드릴 준비가 되어 있어요. 오늘은 어땠나요?",
            "hi": "मैं बातचीत और मदद के लिए तैयार हूँ। आपका दिन कैसा रहा?",
        }[lang]

    # Avoid false positives on one-word acknowledgements without conversational context.
    if prior and q in {"ừ", "ok", "okay", "oke", "được", "rồi", "got it", "understood", "はい", "好的", "응", "ठीक है"}:
        return {
            "vi": "Ừ, mình theo mạch nhé. Bạn muốn tiếp tục phần vừa nói hay chuyển sang ý khác?",
            "en": "Got it. Would you like to continue with that point or move to something else?",
            "ja": "了解です。この話を続けますか、それとも別の話題にしますか？",
            "zh-CN": "明白。你想继续刚才的话题，还是换一个？",
            "ko": "알겠어요. 방금 주제를 이어갈까요, 아니면 다른 이야기로 넘어갈까요?",
            "hi": "समझ गया। क्या इसी विषय को आगे बढ़ाएँ या कुछ और बात करें?",
        }[lang]

    return None
