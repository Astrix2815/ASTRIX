"""Deterministic response composition for ASTRIX's offline assistant.

This layer normalizes presentation only. It never rewrites verified game facts,
numbers, item names, command syntax, or claims supplied by the knowledge engine.
"""
from __future__ import annotations


_CLARIFICATIONS = {
    "en": "I don't have a verified answer for that yet. Could you name the game, command, item, character or feature? I'll avoid guessing.",
    "vi": "Mình chưa có câu trả lời đã xác minh cho câu hỏi này. Bạn cho mình biết game, lệnh, vật phẩm, nhân vật hoặc tính năng cụ thể nhé; mình sẽ tránh đoán sai.",
    "ja": "この質問について、まだ確認済みの回答がありません。ゲーム、コマンド、アイテム、キャラクター、機能を具体的に教えてください。推測は避けます。",
    "zh-CN": "这个问题目前没有经过验证的答案。请具体说明游戏、命令、物品、角色或功能，我会避免猜测。",
    "ko": "이 질문에 대해 아직 검증된 답변이 없습니다. 게임, 명령어, 아이템, 캐릭터 또는 기능을 구체적으로 알려주세요. 추측하지 않겠습니다.",
    "hi": "इस प्रश्न का सत्यापित उत्तर अभी उपलब्ध नहीं है। कृपया गेम, कमांड, आइटम, किरदार या सुविधा स्पष्ट करें। मैं अनुमान नहीं लगाऊँगा।",
}


def compose_response(
    answer: str | None,
    language: str = "en",
    *,
    status: str = "verified",
    max_chars: int = 1850,
) -> str:
    """Create a Discord-safe response without changing verified factual content.

    The output is bounded below Discord's 2,000-character message limit.
    """
    lang = str(language or "en")
    if status == "unsupported" or status not in {
        "verified", "live_unavailable", "clarification", "social"
    }:
        answer = _CLARIFICATIONS.get(lang, _CLARIFICATIONS["en"])

    text = str(answer or "")
    text = "".join(
        char for char in text
        if char in "\n\t" or (ord(char) >= 32 and ord(char) != 127)
    )
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    compact = []
    blank_count = 0
    for line in lines:
        if line:
            blank_count = 0
            compact.append(line)
        elif blank_count == 0:
            compact.append("")
            blank_count = 1
    text = "\n".join(compact).strip()
    if not text:
        text = _CLARIFICATIONS.get(lang, _CLARIFICATIONS["en"])

    try:
        limit = max(1, min(1900, int(max_chars)))
    except (TypeError, ValueError, OverflowError):
        limit = 1850
    if len(text) <= limit:
        return text

    prefix = text[: max(1, limit - 1)]
    boundary = max(
        prefix.rfind("\n\n"),
        prefix.rfind("\n"),
        prefix.rfind(". "),
        prefix.rfind("。"),
    )
    if boundary >= int(limit * 0.55):
        prefix = prefix[:boundary].rstrip()
    else:
        prefix = prefix.rstrip()
    return prefix + "…"
