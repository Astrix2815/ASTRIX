"""Conservative post-generation checks for source-grounded hard claims."""
from __future__ import annotations

from dataclasses import dataclass
import re

_NUMERIC_CLAIM = re.compile(
    r"(?<![\w.])\d+(?:[,.]\d+)?\s*(?:%|percent(?:age)?|coins?|astral shards?|fragments?|pulls?|days?|hours?|minutes?|seconds?|characters?|armaments?)(?![a-z])",
    re.IGNORECASE,
)
_COMMAND = re.compile(r"[\x60](a\s+[a-z][a-z0-9_-]*)[\x60]", re.IGNORECASE)
_SOURCE_BLOCK = re.compile(r"(?im)^\s*(?:SUBQUESTION\s+\d+|SOURCE\s*#?\d*|VERIFIED SOURCE\s*#?\d*)\s*:")
_FACT_NUMBER = re.compile(
    r"(?<![\w.])(\d+(?:[,.]\d+)?)\s*(%|percent(?:age)?|coins?|astral shards?|fragments?|pulls?|days?|hours?|minutes?|seconds?|characters?|armaments?)\b",
    re.IGNORECASE,
)
_KEY_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "of", "for", "to", "at",
    "and", "or", "in", "on", "with", "per", "be", "from", "requires",
    "require", "need", "needs", "has", "have", "get", "gets", "costs",
}


@dataclass(frozen=True)
class VerificationResult:
    ok: bool
    checked_claims: tuple[str, ...] = ()
    unsupported_claims: tuple[str, ...] = ()


def _normalize(value: str) -> str:
    return " ".join(str(value or "").casefold().replace(",", "").split())


def _source_blocks(evidence: str) -> list[str]:
    """Split only explicit retrieved-source/subquestion boundaries."""
    text = str(evidence or "").strip()
    matches = list(_SOURCE_BLOCK.finditer(text))
    if len(matches) < 2:
        return []
    return [
        text[matches[index].end():matches[index + 1].start()].strip()
        for index in range(len(matches) - 1)
    ] + [text[matches[-1].end():].strip()]


def detect_source_conflicts(evidence: str | None, *, limit: int = 5) -> tuple[str, ...]:
    """Find same-metric numeric disagreements across explicitly separate evidence blocks.

    This deliberately avoids comparing unrelated numbers in a single source or
    treating two unrelated subquestions as contradictory.
    """
    blocks = _source_blocks(str(evidence or ""))
    if len(blocks) < 2:
        return ()

    facts: dict[tuple[str, str], dict[int, set[int]]] = {}
    for block_index, block in enumerate(blocks):
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", block):
            for match in _FACT_NUMBER.finditer(sentence):
                prefix = sentence[:match.start()].casefold()
                words = re.findall(r"[a-z][a-z0-9_-]*", prefix)
                key_words = [
                    word for word in words
                    if word not in _KEY_STOPWORDS and not word.isdigit()
                ][-3:]
                if len(key_words) < 2:
                    continue
                key = (" ".join(key_words), match.group(2).casefold().rstrip("s"))
                value = int(float(match.group(1).replace(",", "")) * 1000)
                facts.setdefault(key, {}).setdefault(value, set()).add(block_index)

    conflicts = []
    for (metric, unit), values in facts.items():
        source_values = [
            (value, block_ids) for value, block_ids in values.items()
            if len(block_ids) >= 1
        ]
        if len(source_values) < 2:
            continue
        all_blocks = set().union(*(block_ids for _, block_ids in source_values))
        if len(all_blocks) < 2:
            continue
        rendered = sorted({value / 1000 for value, _ in source_values})
        conflicts.append(
            f"Conflicting source values for '{metric}' ({unit}): "
            + ", ".join(f"{value:g}" for value in rendered)
        )
        if len(conflicts) >= max(1, min(int(limit), 10)):
            break
    return tuple(conflicts)


def verify_grounded_answer(answer: str, evidence: str | None) -> VerificationResult:
    """Reject numeric claims and inline-code ASTRIX commands absent from evidence."""
    draft = str(answer or "")
    source = _normalize(str(evidence or ""))
    if not source:
        return VerificationResult(False, (), ("missing grounding evidence",))

    claims: list[str] = []
    for pattern in (_NUMERIC_CLAIM, _COMMAND):
        for match in pattern.finditer(draft):
            claim = match.group(1) if pattern is _COMMAND else match.group(0)
            claim = claim.strip()
            if claim not in claims:
                claims.append(claim)

    checked: list[str] = []
    unsupported: list[str] = []
    for claim in claims:
        (checked if _normalize(claim) in source else unsupported).append(claim)
    return VerificationResult(not unsupported, tuple(checked), tuple(unsupported))
