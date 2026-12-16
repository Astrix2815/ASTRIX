"""Deterministic, conservative quality checks for generated ASTRIX answers.

This is a risk triage layer, not a proof engine or an LLM-as-judge.
"""
from __future__ import annotations

import re
from typing import Any

from museum.community_verification import (
    detect_semantic_conflicts, detect_source_conflicts,
    find_weakly_supported_claims, verify_grounded_answer,
)
from museum.community_source_reliability import parse_evidence_reliability


_FACTUAL_MARKERS = re.compile(
    r"\b(what|why|when|where|which|who|how many|how much|how does|does|is there|"
    r"what is|is\\s+(?:this|that|there|it|the|a|an)|tell me about|explain|compare|recommend|current|latest|price|date|"
    r"là gì|tại sao|khi nào|ở đâu|bao nhiêu|như thế nào|giải thích|so sánh|"
    r"mới nhất|hiện tại|có phải|làm sao)\b",
    re.IGNORECASE,
)
_HARD_CLAIM = re.compile(
    r"(?<![\w.])\d+(?:[,.]\d+)?\s*(?:%|percent(?:age)?|coins?|astral shards?|"
    r"fragments?|pulls?|days?|hours?|minutes?|seconds?|characters?|armaments?|"
    r"lần|ngày|giờ|phút|xu|mảnh)(?![a-z])",
    re.IGNORECASE,
)
_ABSOLUTE = re.compile(
    r"\b(always|never|guaranteed|100%|definitely|certainly|must|"
    r"luôn luôn|không bao giờ|chắc chắn|đảm bảo|100%)\b",
    re.IGNORECASE,
)


def requires_grounded_evidence(question: str) -> bool:
    """Return true when answering this prompt requires factual source evidence.

    The marker set covers all nine supported locales and is deliberately
    conservative. Casual social statements remain eligible for generation.
    """
    value = str(question or "").strip()
    if not value:
        return False
    if _FACTUAL_MARKERS.search(value):
        return True
    multilingual_markers = re.compile(
        r"(?:什么|为什么|何时|哪里|多少|怎么|哪一个|目前|最新|"
        r"何|なぜ|いつ|どこ|いくら|どう|どの|現在|最新|"
        r"무엇|왜|언제|어디|얼마|어떻게|어느|현재|최신|"
        r"क्या|क्यों|कब|कहाँ|कितना|कैसे|कौन|वर्तमान|नवीनतम|"
        r"qué|por qué|cuándo|dónde|cuánto|cómo|cuál|actual|último|"
        r"quoi|pourquoi|quand|où|combien|comment|quel|actuel|dernier|"
        r"was\\s+ist|warum|wann|wo|wie viel|wie|welche|aktuell|neueste)"
    )
    return bool(multilingual_markers.search(value))

def audit_generated_answer(question: str, answer: str, evidence: str | None) -> dict[str, Any]:
    """Return explainable risk signals without claiming semantic fact verification."""
    q = str(question or "").strip()
    a = str(answer or "").strip()
    source = str(evidence or "").strip()
    reasons: list[str] = []
    hard_claims = list(dict.fromkeys(match.group(0).strip() for match in _HARD_CLAIM.finditer(a)))
    absolute_claims = list(dict.fromkeys(match.group(0).strip() for match in _ABSOLUTE.finditer(a)))
    factual_question = requires_grounded_evidence(q)
    source_reliability = parse_evidence_reliability(source)

    if not factual_question:
        return {
            "risk_score": 0,
            "risk_level": "low",
            "verification_status": "not_applicable",
            "risk_reasons": [],
            "hard_claims": hard_claims[:8],
            "source_conflicts": [],
            "semantic_conflicts": [],
            "weakly_supported_claims": [],
            "source_reliability": source_reliability,
        }

    score = 0
    verification_status = "not_checked"
    source_conflicts = detect_source_conflicts(source)
    semantic_conflicts = detect_semantic_conflicts(source)
    weakly_supported_claims = find_weakly_supported_claims(a, source)
    if not source:
        score += 65
        reasons.append("No repository-grounded evidence was available for this factual question.")
        verification_status = "no_evidence"
    else:
        verification = verify_grounded_answer(a, source)
        verification_status = "passed" if verification.ok else "unsupported_claims"
        if not verification.ok:
            score += 70
            reasons.append(
                "One or more numeric claims or inline ASTRIX commands were not found in the supplied evidence: "
                + ", ".join(verification.unsupported_claims[:5])
            )
        elif verification.checked_claims:
            reasons.append("Hard claims checked against supplied evidence.")
        else:
            score += 10
            reasons.append("Evidence was supplied, but no numeric or inline-command claims were available for this limited check.")

    if weakly_supported_claims:
        score += min(35, 12 * len(weakly_supported_claims))
        reasons.append(
            "Some answer statements have weak lexical support in retrieved evidence; review these claims: "
            + " | ".join(weakly_supported_claims[:3])
        )
        if verification_status == "passed":
            verification_status = "partial_support"

    if source_conflicts or semantic_conflicts:
        score += 70
        verification_status = "source_conflict"
        reasons.extend(source_conflicts[:2])
        reasons.extend(semantic_conflicts[:3])

    if source_reliability["sources"]:
        if source_reliability["independent_source_count"] <= 1:
            reasons.append(
                "Retrieved evidence has no independent second-source corroboration; "
                "multiple documents from the same origin count as one source."
            )
        freshness = source_reliability["freshness"]
        if freshness == "unknown":
            reasons.append("Source publication/update date is unknown; freshness cannot be confirmed.")
        elif freshness == "stale":
            score += 20
            reasons.append("At least one retrieved source is older than one year; verify whether its facts still apply.")
        elif freshness == "aging":
            score += 8
            reasons.append("At least one retrieved source is older than 90 days; consider a freshness check.")
        if source_reliability["reliability_level"] == "low":
            score += 15
            reasons.append("Retrieved source provenance has a low authority rating.")
    if hard_claims and not source:
        score += 10
        reasons.append("The answer contains specific numeric or game-mechanic claims without source evidence.")
    if absolute_claims:
        score += min(15, 5 * len(absolute_claims))
        reasons.append("The answer uses absolute or certainty language; review the wording.")

    score = min(100, score)
    level = "high" if score >= 65 else "medium" if score >= 35 else "low"
    return {
        "risk_score": score,
        "risk_level": level,
        "verification_status": verification_status,
        "risk_reasons": reasons[:5],
        "hard_claims": hard_claims[:8],
        "source_conflicts": list(source_conflicts[:5]),
        "semantic_conflicts": list(semantic_conflicts[:5]),
        "weakly_supported_claims": list(weakly_supported_claims[:5]),
        "source_reliability": source_reliability,
    }
