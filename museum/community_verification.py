"""Conservative post-generation checks for source-grounded hard claims."""
from __future__ import annotations

from dataclasses import dataclass
import re

_NUMERIC_CLAIM = re.compile(
    r"(?<![\w.])\d+(?:[,.]\d+)?\s*(?:%|percent(?:age)?|coins?|astral shards?|fragments?|pulls?|days?|hours?|minutes?|seconds?|characters?|armaments?)(?![a-z])",
    re.IGNORECASE,
)
_COMMAND = re.compile(r"[\x60](a\s+[a-z][a-z0-9_-]*)[\x60]", re.IGNORECASE)


@dataclass(frozen=True)
class VerificationResult:
    ok: bool
    checked_claims: tuple[str, ...] = ()
    unsupported_claims: tuple[str, ...] = ()


def _normalize(value: str) -> str:
    return " ".join(str(value or "").casefold().replace(",", "").split())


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
