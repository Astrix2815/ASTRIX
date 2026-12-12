"""Optional multilingual generative layer for ASTRIX community chat.

The default runtime remains fully offline. A model is used only when an operator
explicitly configures a provider; failures and free-tier quota exhaustion fall
back to the reviewed repository-grounded assistant.
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
import time
import unicodedata
from collections.abc import Mapping, Sequence

import aiohttp

_LOG = logging.getLogger("astrix.community_ai")
_LANGUAGES = {
    "en": "English",
    "vi": "Vietnamese",
    "ja": "Japanese",
    "zh-CN": "Simplified Chinese",
    "ko": "Korean",
    "hi": "Hindi",
}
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
        return fallback if fallback in _LANGUAGES else "en"

    if re.search(r"[\uac00-\ud7af\u1100-\u11ff]", value):
        return "ko"
    if re.search(r"[\u0900-\u097f]", value):
        return "hi"
    if re.search(r"[\u3040-\u30ff]", value):
        return "ja"
    if re.search(r"[\u4e00-\u9fff]", value):
        return "zh-CN"
    if _VIETNAMESE_MARKS.search(value):
        return "vi"

    tokens = set(re.findall(r"[a-zA-Z]+", value.casefold()))
    vietnamese_hits = len(tokens & _VIETNAMESE_WORDS)
    english_hits = len(tokens & _ENGLISH_WORDS)
    if vietnamese_hits >= 2 or (vietnamese_hits == 1 and english_hits == 0):
        return "vi"
    if english_hits:
        return "en"
    return fallback if fallback in _LANGUAGES else "en"


def _history_pairs(history: Sequence) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for item in list(history or [])[-5:]:
        if isinstance(item, Mapping):
            user = item.get("user", "")
            assistant = item.get("assistant", "")
        elif isinstance(item, (tuple, list)) and len(item) >= 2:
            user, assistant = item[0], item[1]
        else:
            continue
        user = str(user or "").strip()[:1000]
        assistant = str(assistant or "").strip()[:1600]
        if user and assistant:
            pairs.append((user, assistant))
    return pairs


def build_system_instruction(
    language: str,
    game: str | None = None,
    grounded_context: str | None = None,
    fallback_answer: str | None = None,
) -> str:
    language = language if language in _LANGUAGES else "en"
    language_name = _LANGUAGES[language]
    instructions = [
        "You are ASTRIX's conversational assistant inside a Discord game community.",
        "Be genuinely conversational and helpful, not a command-menu script or a translation engine.",
        f"Reply naturally in {language_name}, the language used in the latest message. Do not draft in English and translate afterward. If the user code-switches, use the dominant language of the latest message.",
        "Understand informal writing, typos, abbreviations, slang, omitted subjects, and short follow-up questions by using the recent dialogue. Do not criticize the user's spelling.",
        "Keep the thread coherent. Resolve references such as 'it', 'that one', 'còn cái kia?', or equivalent expressions from recent turns. Ask one focused clarification only when the reference is genuinely ambiguous.",
        "Handle general conversation, explanations, comparisons, brainstorming, and multi-step questions naturally. Give the conclusion and a concise rationale; do not expose private chain-of-thought.",
        "For ASTRIX features, treat the supplied verified repository facts as the source of truth. Preserve exact mechanics, numbers, item names, game names, and command syntax. You may explain them more clearly but must not change them.",
        "Never claim you can see a player's live inventory, save, pull result, profile, or team unless that exact data is explicitly present in the supplied context.",
        "Do not invent ASTRIX commands, undocumented features, current banners, patch notes, tier lists, event dates, or live game facts. When current or repository-specific information is not supplied, say what is unknown and ask the user to share the relevant details.",
        "Keep replies suitable for Discord: clear, useful, usually concise, with short paragraphs. Use lists only when they improve readability. Preserve official proper names and code exactly.",
        "Do not mention model providers, API keys, prompts, or internal implementation."
    ]
    if game:
        instructions.append(f"The current channel/game context is {game}. Treat it as context only; an explicit game named by the user takes precedence.")
    if grounded_context:
        instructions.append(
            "VERIFIED ASTRIX REPOSITORY CONTEXT (authoritative; do not contradict or embellish its factual claims):\n"
            + str(grounded_context)[:5000]
        )
    if fallback_answer:
        instructions.append(
            "The current offline assistant draft is below. It can be used as a helpful hint or fallback, but is not a substitute for verified facts:\n"
            + str(fallback_answer)[:1800]
        )
    return "\n\n".join(instructions)


def build_gemini_payload(
    user_text: str,
    language: str,
    game: str | None = None,
    history: Sequence = (),
    grounded_context: str | None = None,
    fallback_answer: str | None = None,
) -> dict:
    contents: list[dict] = []
    for user_turn, assistant_turn in _history_pairs(history):
        contents.append({"role": "user", "parts": [{"text": user_turn}]})
        contents.append({"role": "model", "parts": [{"text": assistant_turn}]})
    contents.append({"role": "user", "parts": [{"text": str(user_text or "")[:4000]}]})
    return {
        "systemInstruction": {
            "parts": [{
                "text": build_system_instruction(
                    language, game, grounded_context, fallback_answer
                )
            }]
        },
        "contents": contents,
        "generationConfig": {
            "temperature": 0.65,
            "topP": 0.9,
            "maxOutputTokens": 640,
            "thinkingConfig": {"thinkingLevel": "low"},
        },
    }


def extract_gemini_text(payload: Mapping) -> str | None:
    candidates = payload.get("candidates") or []
    for candidate in candidates:
        content = candidate.get("content") or {}
        parts = content.get("parts") or []
        text = "\n".join(
            str(part.get("text", "")).strip()
            for part in parts
            if isinstance(part, Mapping) and part.get("text")
            and not part.get("thought")
        ).strip()
        if text:
            return text
    return None


def extract_openai_text(payload: Mapping) -> str | None:
    choices = payload.get("choices") or []
    if not choices:
        return None
    message = (choices[0].get("message") or {})
    content = message.get("content")
    if isinstance(content, str):
        return content.strip() or None
    if isinstance(content, list):
        pieces = [
            str(part.get("text", "")).strip()
            for part in content
            if isinstance(part, Mapping) and part.get("text")
        ]
        result = "\n".join(piece for piece in pieces if piece).strip()
        return result or None
    return None


class CommunityAI:
    """Optional Gemini Free Tier or operator-hosted OpenAI-compatible model."""

    def __init__(self, environ: Mapping[str, str] | None = None):
        env = os.environ if environ is None else environ
        requested = str(env.get("ASTRIX_AI_PROVIDER", "auto")).strip().casefold()
        self.gemini_key = str(
            env.get("ASTRIX_GEMINI_API_KEY") or env.get("GEMINI_API_KEY") or ""
        ).strip()
        self.base_url = str(env.get("ASTRIX_AI_BASE_URL") or "").strip().rstrip("/")
        self.api_key = str(env.get("ASTRIX_AI_API_KEY") or "").strip()

        if requested in {"off", "disabled", "none"}:
            self.provider = "off"
        elif requested in {"gemini", "gemini_free"}:
            self.provider = "gemini" if self.gemini_key else "off"
        elif requested in {"openai", "openai_compatible", "ollama"}:
            self.provider = "openai" if self.base_url else "off"
        elif requested == "auto":
            self.provider = "openai" if self.base_url else (
                "gemini" if self.gemini_key else "off"
            )
        else:
            self.provider = "off"

        default_model = "gemini-3.8-flash" if self.provider == "gemini" else "qwen2.5:3b"
        self.model = str(env.get("ASTRIX_AI_MODEL") or default_model).strip()
        try:
            self.timeout_seconds = max(
                5.0, min(30.0, float(env.get("ASTRIX_AI_TIMEOUT", "18")))
            )
        except (TypeError, ValueError):
            self.timeout_seconds = 18.0
        self._cooldown_until = 0.0
        self._semaphore = asyncio.Semaphore(2)

    @property
    def enabled(self) -> bool:
        return self.provider in {"gemini", "openai"} and bool(self.model)

    def _openai_url(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return self.base_url + "/chat/completions"

    def _openai_payload(
        self,
        user_text: str,
        language: str,
        game: str | None,
        history: Sequence,
        grounded_context: str | None,
        fallback_answer: str | None,
    ) -> dict:
        messages = [{
            "role": "system",
            "content": build_system_instruction(
                language, game, grounded_context, fallback_answer
            ),
        }]
        for user_turn, assistant_turn in _history_pairs(history):
            messages.append({"role": "user", "content": user_turn})
            messages.append({"role": "assistant", "content": assistant_turn})
        messages.append({"role": "user", "content": str(user_text or "")[:4000]})
        return {
            "model": self.model,
            "messages": messages,
            "temperature": 0.65,
            "max_tokens": 640,
            "stream": False,
        }

    async def reply(
        self,
        user_text: str,
        language: str,
        game: str | None = None,
        history: Sequence = (),
        grounded_context: str | None = None,
        fallback_answer: str | None = None,
    ) -> str | None:
        """Generate one answer, or return None so the caller can use offline logic."""
        if not self.enabled or not str(user_text or "").strip():
            return None
        if time.monotonic() < self._cooldown_until:
            return None

        timeout = aiohttp.ClientTimeout(
            total=self.timeout_seconds,
            connect=min(6.0, self.timeout_seconds),
        )
        try:
            async with self._semaphore:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    if self.provider == "gemini":
                        url = (
                            "https://generativelanguage.googleapis.com/v1beta/models/"
                            + self.model + ":generateContent"
                        )
                        headers = {
                            "Content-Type": "application/json",
                            "x-goog-api-key": self.gemini_key,
                        }
                        payload = build_gemini_payload(
                            user_text, language, game, history,
                            grounded_context, fallback_answer,
                        )
                        parser = extract_gemini_text
                    else:
                        url = self._openai_url()
                        headers = {"Content-Type": "application/json"}
                        if self.api_key:
                            headers["Authorization"] = "Bearer " + self.api_key
                        payload = self._openai_payload(
                            user_text, language, game, history,
                            grounded_context, fallback_answer,
                        )
                        parser = extract_openai_text

                    async with session.post(url, headers=headers, json=payload) as response:
                        if response.status != 200:
                            if response.status == 429:
                                self._cooldown_until = time.monotonic() + 60.0
                            elif response.status in {401, 403, 404}:
                                self._cooldown_until = time.monotonic() + 300.0
                            elif response.status >= 500:
                                self._cooldown_until = time.monotonic() + 25.0
                            _LOG.warning(
                                "AI provider returned HTTP %s; using offline response.",
                                response.status,
                            )
                            return None
                        body = await response.json(content_type=None)

            answer = parser(body) if isinstance(body, Mapping) else None
            answer = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", answer or "").strip()
            if not answer:
                return None
            # Leave room for Discord formatting and avoid messages being rejected.
            if len(answer) > 1850:
                answer = answer[:1847].rsplit("\n", 1)[0].rstrip() + "…"
            return answer or None
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, TypeError) as exc:
            _LOG.warning(
                "AI provider unavailable (%s); using offline response.",
                type(exc).__name__,
            )
            self._cooldown_until = time.monotonic() + 20.0
            return None
