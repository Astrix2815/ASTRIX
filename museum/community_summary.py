"""On-demand, privacy-bounded summaries of visible Discord channel history.

The module is deliberately extractive: it reports recurring terms and representative
messages instead of inventing a paraphrase when no language model is configured.
History is fetched only after an explicit user request and is never persisted.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime
from typing import Iterable

_SUMMARY_PATTERNS = (
    r"\b(?:summari[sz]e|summary)\b.*\b(?:chat|conversation|messages?|history|above|here)\b|"
    r"\b(?:chat|conversation|messages?|history)\b.*\b(?:summari[sz]e|summary)\b",
    r"\b(?:give me a recap|recap (?:this|the) (?:chat|conversation)|catch me up|summari[sz]e (?:the )?last \d+ hours?)\b",
    r"\b(?:chat history|conversation history|what did we (?:talk|discuss))\b",
    r"\b(?:tóm tắt|tom tat|tổng kết|tong ket)\b.*\b(?:chat|lịch sử|lich su|trò chuyện|tro chuyen|tin nhắn|tin nhan)\b|"
    r"\b(?:chat|lịch sử|lich su|trò chuyện|tro chuyen|tin nhắn|tin nhan)\b.*\b(?:tóm tắt|tom tat|tổng kết|tong ket)\b",
    r"\b(?:resumen|resume la conversacion|résume|récapitulatif)\b.*\b(?:chat|conversation|conversaci[oó]n|historial)\b",
    r"\bchat-zusammenfassung\b|\bzusammenfass(?:en|ung)\b.*\b(?:chat|verlauf|nachrichten)\b",
    r"(?:会話を要約|チャット.*まとめ|聊天总结|总结一下聊天|대화 요약|채팅 요약)",
    r"(?:बातचीत का सार|चैट का सारांश)",
)
_COUNT_RE = re.compile(
    r"(?:(?:last|latest|recent|cuối|gần nhất|últimos?|der letzten)\s*)?(\d{1,4})\s*"
    r"(?:messages?|msgs?|tin nhắn|tin nhan|mensajes|nachrichten)",
    re.IGNORECASE,
)
_HOURS_RE = re.compile(r"(?:last\s*)?(\d{1,2})\s*(?:hours?|hrs?|h\b|tiếng|tieng|giờ|gio)", re.IGNORECASE)
MAX_HISTORY_MESSAGES = 3000
MAX_HISTORY_HOURS = 12

_STOPWORDS = set("""
a an the and or but if then so to of in on at for from with about is are was were
be been being it this that these those i you he she we they me my your our their
what when where why how do does did can could would should will just very more
some any all not no yes ok okay please thanks thank hey hello hi
là và của có cho với một những các được đang thì mà này đó gì sao như không mình
bạn tôi nó họ chúng ta cũng đã sẽ về trong ngoài khi nào đâu vậy nhé thôi ạ
""".split())


def is_summary_request(text: str) -> bool:
    """Return true only for explicit requests to summarize chat/history."""
    value = str(text or "").casefold()
    return any(re.search(pattern, value, re.IGNORECASE) for pattern in _SUMMARY_PATTERNS)


def requested_message_limit(text: str, default: int = 1000) -> int:
    """Parse an optional message count; default to 1,000 and cap at 3,000."""
    match = _COUNT_RE.search(str(text or ""))
    if not match:
        return max(10, min(MAX_HISTORY_MESSAGES, int(default)))
    return max(10, min(MAX_HISTORY_MESSAGES, int(match.group(1))))


def requested_history_hours(text: str) -> int | None:
    """Return an explicitly requested lookback window, capped at 12 hours."""
    match = _HOURS_RE.search(str(text or ""))
    if not match:
        return None
    return max(1, min(MAX_HISTORY_HOURS, int(match.group(1))))


def _tokens(text: str) -> list[str]:
    return [
        token.casefold() for token in re.findall(r"[^\W_]+", str(text or ""), re.UNICODE)
        if len(token) >= 3 and token.casefold() not in _STOPWORDS
        and not token.isdigit()
    ]


def _stamp(value) -> str:
    if isinstance(value, datetime):
        return value.strftime("%H:%M")
    return "--:--"


def build_history_summary(
    messages: Iterable,
    language: str = "en",
    *,
    requester_id: int | None = None,
    bot_user_id: int | None = None,
    limit: int = 60,
) -> str:
    """Create a compact, bounded, extractive summary from Discord message objects."""
    selected = []
    for message in messages:
        author = getattr(message, "author", None)
        content = " ".join(str(getattr(message, "content", "") or "").split())
        if not content or getattr(message, "webhook_id", None):
            continue
        author_id = getattr(author, "id", None)
        if getattr(author, "bot", False) and author_id != bot_user_id:
            continue
        if re.match(r"^(?:a\s+|/)", content, re.IGNORECASE):
            continue
        if getattr(message, "attachments", None):
            content += " [attachment]"
        selected.append({
            "author": str(getattr(author, "display_name", None)
                           or getattr(author, "name", None) or "Member")[:40],
            "content": content[:500],
            "created_at": getattr(message, "created_at", None),
            "author_id": author_id,
        })
    # Discord history is newest-first; render in chronological order.
    selected = list(reversed(selected[-max(10, min(MAX_HISTORY_MESSAGES, limit)):]))
    locale = language if language in {"vi", "en", "ja", "zh-CN", "ko", "hi", "es", "fr", "de"} else "en"
    labels = {
        "en": ("Chat recap", "Messages reviewed", "Participants", "Recurring topics", "Notable messages", "No readable messages were found in the requested history."),
        "vi": ("Tóm tắt trò chuyện", "Tin nhắn đã xem", "Người tham gia", "Chủ đề nổi bật", "Tin nhắn đáng chú ý", "Không tìm thấy tin nhắn văn bản phù hợp trong lịch sử được yêu cầu."),
        "ja": ("チャットの要約", "確認したメッセージ", "参加者", "主な話題", "注目メッセージ", "対象の履歴に読めるメッセージがありません。"),
        "zh-CN": ("聊天摘要", "已查看消息", "参与者", "主要话题", "重点消息", "所选聊天记录中没有可读取的文本消息。"),
        "ko": ("채팅 요약", "확인한 메시지", "참여자", "주요 주제", "주요 메시지", "요청한 기록에서 읽을 수 있는 메시지가 없습니다."),
        "hi": ("चैट सारांश", "देखे गए संदेश", "सक्रिय सदस्य", "मुख्य विषय", "महत्वपूर्ण संदेश", "चुनी गई चैट में पढ़ने योग्य संदेश नहीं मिले।"),
        "es": ("Resumen del chat", "Mensajes revisados", "Participantes", "Temas recurrentes", "Mensajes destacados", "No se encontraron mensajes de texto legibles en el historial solicitado."),
        "fr": ("Résumé du chat", "Messages consultés", "Participants", "Sujets récurrents", "Messages à retenir", "Aucun message lisible trouvé dans l’historique demandé."),
        "de": ("Chat-Zusammenfassung", "Geprüfte Nachrichten", "Aktive Personen", "Wiederkehrende Themen", "Wichtige Nachrichten", "Keine lesbaren Nachrichten im angefragten Verlauf gefunden."),
    }
    title, count_label, people_label, topics_label, highlights_label, empty = labels[locale]
    if not selected:
        return f"**{title}**\n{empty}"

    people = list(dict.fromkeys(item["author"] for item in selected))
    frequencies = Counter(token for item in selected for token in _tokens(item["content"]))
    top_terms = [term for term, _ in frequencies.most_common(5)]

    # Select representative messages by informative vocabulary, then restore time order.
    ranked = []
    for index, item in enumerate(selected):
        tokens = set(_tokens(item["content"]))
        score = sum(1.0 + min(frequencies[token], 4) * 0.15 for token in tokens)
        if "?" in item["content"] or "？" in item["content"]:
            score += 1.25
        if len(item["content"]) < 12:
            score *= 0.25
        ranked.append((score, index, item))
    chosen = sorted(ranked, key=lambda row: (row[0], row[1]), reverse=True)[:8]
    chosen = sorted(chosen, key=lambda row: row[1])

    lines = [
        f"**{title}**",
        f"• {count_label}: **{len(selected)}**",
        f"• {people_label}: **{len(people)}**",
    ]
    if top_terms:
        lines.append(f"\n**{topics_label}:** " + " · ".join(top_terms))
    lines.append(f"\n**{highlights_label}:**")
    for _, _, item in chosen:
        snippet = item["content"]
        if len(snippet) > 170:
            snippet = snippet[:167].rsplit(" ", 1)[0] + "…"
        lines.append(f"• **{item['author']}** ({_stamp(item['created_at'])}): {snippet}")
    if len(people) > 8:
        lines.insert(3, f"• +{len(people) - 8} more participants")
    result = "\n".join(lines)
    # Stay below Discord's 2000-character message limit with room for formatting.
    return result[:1850].rsplit("\n", 1)[0] if len(result) > 1850 else result
