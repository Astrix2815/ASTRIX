"""Conservative post-generation checks for source-grounded hard claims."""
from __future__ import annotations

from dataclasses import dataclass
import re

_NUMERIC_CLAIM = re.compile(
    r"(?<![\w.])\d+(?:[,.]\d+)?\s*(?:%|percent(?:age)?|coins?|astral shards?|fragments?|pulls?|days?|hours?|minutes?|seconds?|characters?|armaments?)(?![a-z])",
    re.IGNORECASE,
)
_COMMAND = re.compile(r"[\x60](a\s+[a-z][a-z0-9_-]*)[\x60]|\b(?:run|use|try|type|enter|execute|dùng|gõ|nhập)\s+(a\s+[a-z][a-z0-9_-]*)(?=\s+(?:to|for|and\s+then|command|để|vào)\b)", re.IGNORECASE)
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


_NEGATION = {
    "not", "no", "never", "without", "cannot", "can't", "doesn't", "don't",
    "isn't", "aren't", "wasn't", "weren't", "won't", "не", "нет",
    "không", "chưa", "chẳng", "khong", "chua", "chang",
}
_SENTENCE_STOPWORDS = _KEY_STOPWORDS | {
    "this", "that", "these", "those", "it", "its", "they", "them", "their",
    "there", "here", "also", "only", "just", "very", "more", "most",
    "can", "could", "should", "would", "will", "may", "might", "must",
    "not", "no", "never", "without", "yes", "true", "false",
    "không", "chưa", "là", "của", "và", "có", "được", "này", "đó",
}


def _semantic_sentence_facts(block: str) -> list[tuple[str, frozenset[str], bool]]:
    """Extract simple proposition fingerprints; intentionally not a full NLP parser."""
    facts = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", block):
        sentence = sentence.strip()
        if not sentence or len(sentence) > 500:
            continue
        tokens = re.findall(r"[a-z0-9]+|[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]+", sentence.casefold())
        tokens = [token[:-1] if token.endswith("s") and len(token) > 4 else token for token in tokens]
        content = frozenset(
            token for token in tokens
            if token not in _SENTENCE_STOPWORDS and len(token) > 1
        )
        if len(content) < 3:
            continue
        negative = any(token in _NEGATION for token in tokens)
        facts.append((sentence[:180], content, negative))
    return facts


def detect_semantic_conflicts(evidence: str | None, *, similarity_threshold: float = 0.72, limit: int = 5) -> tuple[str, ...]:
    """Flag near-identical propositions with opposite explicit polarity across source blocks.

    This is a conservative lexical heuristic. It does not infer causality,
    temporal changes, exceptions, or complex conditional statements.
    """
    blocks = _source_blocks(str(evidence or ""))
    if len(blocks) < 2:
        return ()
    per_block = [_semantic_sentence_facts(block) for block in blocks]
    conflicts: list[str] = []
    seen: set[tuple[str, str]] = set()
    threshold = max(0.65, min(float(similarity_threshold), 0.95))

    for left_index in range(len(per_block)):
        for right_index in range(left_index + 1, len(per_block)):
            for left_text, left_tokens, left_negative in per_block[left_index]:
                for right_text, right_tokens, right_negative in per_block[right_index]:
                    if left_negative == right_negative:
                        continue
                    overlap = len(left_tokens & right_tokens)
                    union = len(left_tokens | right_tokens)
                    similarity = overlap / union if union else 0.0
                    if overlap < 3 or similarity < threshold:
                        continue
                    pair = tuple(sorted((left_text, right_text)))
                    if pair in seen:
                        continue
                    seen.add(pair)
                    conflicts.append(
                        "Opposite-polarity source statements: "
                        + repr(left_text) + " versus " + repr(right_text)
                    )
                    if len(conflicts) >= max(1, min(int(limit), 10)):
                        return tuple(conflicts)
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
            claim = (match.group(1) or match.group(2)) if pattern is _COMMAND else match.group(0)
            claim = claim.strip()
            if claim not in claims:
                claims.append(claim)

    checked: list[str] = []
    unsupported: list[str] = []
    for claim in claims:
        (checked if _normalize(claim) in source else unsupported).append(claim)
    return VerificationResult(not unsupported, tuple(checked), tuple(unsupported))


_CLAIM_STOPWORDS = _SENTENCE_STOPWORDS | {
    "i", "you", "we", "they", "he", "she", "my", "your", "our", "their",
    "about", "because", "therefore", "however", "please", "thanks",
    "mình", "bạn", "tôi", "chúng", "nó", "về", "nên", "vì", "nhưng",
    "để", "thì", "nếu", "khi", "với", "trong", "trên", "từ", "một",
}


def _claim_tokens(sentence: str) -> frozenset[str]:
    tokens = re.findall(
        r"[^\W_]+",
        str(sentence or "").casefold(),
    )
    normalized = []
    for token in tokens:
        if token.endswith("s") and len(token) > 4:
            token = token[:-1]
        if token not in _CLAIM_STOPWORDS and len(token) > 1:
            normalized.append(token)
    return frozenset(normalized)


def find_weakly_supported_claims(
    answer: str | None,
    evidence: str | None,
    *,
    similarity_threshold: float = 0.45,
    limit: int = 5,
) -> tuple[str, ...]:
    """Return factual-looking answer sentences with little lexical support in evidence.

    This is a review signal only: paraphrases and multilingual morphology can
    evade lexical matching, so callers must not treat it as a truth verdict.
    """
    source = str(evidence or "").strip()
    if not source:
        return ()
    source = re.sub(
        r"(?im)^\s*(?:SUBQUESTION\s+\d+|SOURCE\s*#?\d*|VERIFIED EVIDENCE)\s*:?.*$",
        " ",
        source,
    )
    source_sentences = [
        _claim_tokens(part)
        for part in re.split(r"(?<=[.!?])\s+|\n+", source)
    ]
    source_sentences = [tokens for tokens in source_sentences if len(tokens) >= 3]
    if not source_sentences:
        return ()

    threshold = max(0.25, min(float(similarity_threshold), 0.8))
    weak: list[str] = []
    seen: set[str] = set()
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", str(answer or "")):
        sentence = sentence.strip()
        if not sentence or len(sentence) > 500:
            continue
        tokens = _claim_tokens(sentence)
        if len(tokens) < 5:
            continue
        best = 0.0
        for source_tokens in source_sentences:
            overlap = len(tokens & source_tokens)
            score = overlap / len(tokens) if tokens else 0.0
            best = max(best, score)
            if best >= threshold:
                break
        if best < threshold and sentence.casefold() not in seen:
            seen.add(sentence.casefold())
            weak.append(sentence[:220])
            if len(weak) >= max(1, min(int(limit), 10)):
                break
    return tuple(weak)
