"""Structured, privacy-scoped conversational context for ASTRIX.

This is working memory, not a player profile or permanent transcript. It is
bounded by the owning ConversationMemory session TTL and never persisted to
player saves or shared between users.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Iterable

from museum.community_dialogue import is_correction, is_topic_switch, strip_correction_prefix
from museum.community_intelligence import understand_message
from museum.community_signals import analyze_turn

_SOCIAL = {"social_greet", "social_thanks", "social_bye"}
_ASPECTS = ("design", "personality", "story", "gameplay", "voice", "build", "ability")
_ENTITY_WORDS = re.compile(
    r"\b(?:this|that|it|they|them|her|his|their|nó|đó|cái đó|nhân vật này|"
    r"that character|this character|彼|それ|那个|它|그|그것)\b",
    re.IGNORECASE,
)
_CLARIFICATION_LATIN = re.compile(
    r"\b(?:which|what|who|which one|do you mean|nào|ai|gì|cu[aá]l(?:es)?|"
    r"qu[eé]|qu[ií]en|quel(?:le|s|les)?|was|wer|welch(?:e|er|es)?|"
    r"какой|какая|какие)\b",
    re.IGNORECASE,
)
_CLARIFICATION_SCRIPT_TERMS = (
    "どれ", "どちら", "どの", "哪个", "哪一个", "什么", "谁",
    "어느", "무엇", "누구", "कौन", "क्या", "किस",
)


def is_clarification_question(text: str) -> bool:
    """Recognize focused clarification questions across all supported locales."""
    value = str(text or "").strip()
    if not value.endswith(("?", "？")):
        return False
    return bool(
        _CLARIFICATION_LATIN.search(value)
        or any(term in value for term in _CLARIFICATION_SCRIPT_TERMS)
    )



@dataclass
class ContextFrame:
    """A compact snapshot of the active conversational thread for one user."""

    game: str | None = None
    character: str | None = None
    item: str | None = None
    topic: str | None = None
    aspect: str | None = None
    last_user_text: str = ""
    last_assistant_text: str = ""
    pending_clarification: bool = False
    ambiguous_entity: bool = False
    turn_kind: str = "new_topic"
    is_follow_up: bool = False
    turn_count: int = 0
    topic_epoch: int = 0
    updated_at: float = 0.0
    recent_intents: list[str] = field(default_factory=list)
    # Current-turn cues are intentionally provisional and expire with this frame.
    emotion_hint: str = "neutral"
    tone_hint: str = "neutral"
    urgency_hint: str = "normal"
    humor_hint: str = "neutral"
    request_shape: str = "single"

    def reset_topic(self) -> None:
        self.game = None
        self.character = None
        self.item = None
        self.topic = None
        self.aspect = None
        self.pending_clarification = False
        self.ambiguous_entity = False
        self.recent_intents.clear()
        self.topic_epoch += 1

    def update(
        self,
        text: str,
        *,
        language: str = "en",
        channel_game: str | None = None,
        assistant_text: str = "",
        now: float = 0.0,
    ) -> "ContextFrame":
        raw = str(text or "").strip()
        if not raw:
            return self
        signals = analyze_turn(raw)
        self.emotion_hint = signals.emotion
        self.tone_hint = signals.tone
        self.urgency_hint = signals.urgency
        self.humor_hint = signals.humor
        self.request_shape = signals.request_shape
        topic_switched = is_topic_switch(raw)
        was_pending_clarification = self.pending_clarification
        correction = is_correction(raw)
        if topic_switched:
            self.reset_topic()

        corrected = strip_correction_prefix(raw)
        parsed = understand_message(
            corrected,
            language,
            previous_text=None if topic_switched else (self.last_user_text or None),
            channel_game=channel_game,
        )
        self.is_follow_up = bool(parsed.is_follow_up and not topic_switched)
        self.pending_clarification = False
        explicit_new_game = parsed.game and self.game and parsed.game != self.game
        explicit_new_entity = bool(parsed.character or parsed.item)
        if explicit_new_game:
            self.character = None
            self.item = None
            self.topic = None
            self.aspect = None
            self.pending_clarification = False

        if parsed.ambiguous_entity:
            # Never silently attach a pronoun to a stale entity when NLU says
            # multiple concrete entities are plausible.
            self.character = None
            self.item = None
            self.ambiguous_entity = True
            self.pending_clarification = True
        else:
            self.ambiguous_entity = False
            if parsed.character:
                self.character = parsed.character
                self.item = None
            elif parsed.item:
                self.item = parsed.item
                self.character = None

        if parsed.game:
            self.game = parsed.game
        elif channel_game and not self.game:
            self.game = channel_game

        useful_intents = [item for item in parsed.intents if item not in _SOCIAL]
        if parsed.ambiguous_entity:
            self.turn_kind = "ambiguous"
        elif topic_switched:
            self.turn_kind = "new_topic"
        elif correction:
            self.turn_kind = "correction"
        elif was_pending_clarification:
            self.turn_kind = "answer_to_clarification"
        elif len(useful_intents) > 1:
            self.turn_kind = "multi_intent"
        elif parsed.is_follow_up:
            self.turn_kind = "follow_up"
        else:
            self.turn_kind = "new_topic"

        if useful_intents:
            self.recent_intents = (self.recent_intents + useful_intents) [-5:]
            self.topic = useful_intents[0]
            aspect = next((item for item in useful_intents if item in _ASPECTS), None)
            if aspect:
                self.aspect = aspect
        elif parsed.is_follow_up and self.topic:
            # Preserve topic and entity only for a parser-classified follow-up.
            pass
        elif not parsed.is_follow_up and not explicit_new_entity:
            # A new unrelated request must not inherit a previous entity.
            if not _ENTITY_WORDS.search(corrected):
                self.character = None
                self.item = None
                self.aspect = None

        self.last_user_text = corrected[:1000]
        if assistant_text:
            self.last_assistant_text = str(assistant_text)[:1600]
            self.pending_clarification = (
                self.pending_clarification
                or is_clarification_question(self.last_assistant_text)
            )
        self.turn_count += 1
        self.updated_at = float(now or 0.0)
        return self

    def to_prompt_context(self) -> str:
        """Render a tiny, bounded, user-scoped context note for the model."""
        parts = []
        if self.game:
            parts.append(f"game={self.game}")
        if self.character:
            parts.append(f"active_character={self.character}")
        if self.item:
            parts.append(f"active_item={self.item}")
        if self.topic:
            parts.append(f"topic={self.topic}")
        if self.aspect:
            parts.append(f"current_aspect={self.aspect}")
        parts.append(f"turn_kind={self.turn_kind}")
        parts.append(
            "turn_signals="
            f"emotion:{self.emotion_hint},tone:{self.tone_hint},"
            f"urgency:{self.urgency_hint},humor:{self.humor_hint},"
            f"request:{self.request_shape}"
        )
        parts.append("Signals are uncertain style cues; adapt gently and never assume or diagnose.")
        if self.is_follow_up:
            parts.append("is_follow_up=true")
        if self.pending_clarification:
            parts.append("pending_clarification=true")
        if self.ambiguous_entity:
            parts.append("entity_ambiguous=true; ask one focused clarification")
        if self.last_user_text:
            parts.append("last_user_turn=" + self.last_user_text[:180])
        if self.last_assistant_text:
            parts.append("last_assistant_turn=" + self.last_assistant_text[:220])
        parts.append(f"turn_count={max(0, int(self.turn_count))}")
        parts.append(f"topic_epoch={max(0, int(self.topic_epoch))}")
        return "ACTIVE CONVERSATION FRAME (user-scoped, bounded and provisional): " + "; ".join(parts)

    def snapshot(self) -> dict:
        """Return a detached, JSON-safe snapshot for tests and internal diagnostics."""
        return asdict(self)


def build_context_frame(
    history: Iterable,
    current_text: str,
    *,
    language: str = "en",
    channel_game: str | None = None,
    assistant_text: str = "",
    now: float = 0.0,
) -> ContextFrame:
    """Rebuild a frame from a bounded private history without cross-user context."""
    frame = ContextFrame()
    entries = list(history or [])[-6:]
    for index, entry in enumerate(entries):
        if isinstance(entry, (tuple, list)) and len(entry) >= 2:
            user_text, assistant = str(entry[0] or ""), str(entry[1] or "")
        else:
            user_text, assistant = str(entry or ""), ""
        frame.update(
            user_text, language=language, channel_game=channel_game,
            assistant_text=assistant, now=now,
        )
    return frame.update(
        current_text, language=language, channel_game=channel_game,
        assistant_text=assistant_text, now=now,
    )
