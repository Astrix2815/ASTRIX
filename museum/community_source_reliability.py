"""Explainable provenance and conservative source-reliability scoring.

Authority describes the maintained source type, not whether a retrieved claim is
true. Freshness remains unknown unless a source supplies a verifiable date.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
import re
from typing import Iterable


_KIND_AUTHORITY = {
    "game_rule": 0.98,
    "currency": 0.98,
    "geode": 0.98,
    "shop_item": 0.98,
    "quest": 0.98,
    "achievement": 0.98,
    "command": 0.99,
    "build_guide": 0.62,
}


@dataclass(frozen=True)
class SourceReliability:
    source_id: str
    kind: str
    authority_score: float
    freshness: str
    independence_group: str
    updated_at: str | None = None


def _freshness(updated_at: str | None, *, today: date | None = None) -> str:
    """Classify only explicit ISO dates; missing or unparseable dates stay unknown."""
    raw = str(updated_at or "").strip()
    if not raw:
        return "unknown"
    try:
        parsed = date.fromisoformat(raw[:10])
    except ValueError:
        return "unknown"
    current = today or datetime.now(timezone.utc).date()
    age_days = (current - parsed).days
    if age_days < -1:
        return "unknown"
    if age_days <= 90:
        return "fresh"
    if age_days <= 365:
        return "aging"
    return "stale"


def assess_source(
    source_id: str, kind: str, source_path: str, updated_at: str | None = None,
) -> SourceReliability:
    """Score provenance conservatively; freshness needs an explicit ISO update date."""
    normalized_kind = str(kind or "unknown").strip().casefold()
    path = str(source_path or "").strip().casefold()
    if path.startswith("museum/config.py:"):
        group = "astrix-config"
    elif path.startswith("runtime command catalogue:"):
        group = "astrix-runtime"
    elif path.startswith("museum/build_guides.py:"):
        group = "curated-guide-index"
    else:
        group = "unknown-origin"
    return SourceReliability(
        source_id=str(source_id or "unknown")[:120],
        kind=normalized_kind,
        authority_score=_KIND_AUTHORITY.get(normalized_kind, 0.35),
        freshness=_freshness(updated_at),
        independence_group=group,
        updated_at=str(updated_at).strip() if updated_at else None,
    )


def summarize_reliability(sources: Iterable[SourceReliability]) -> dict:
    """Aggregate unique source groups so duplicate documents do not fake corroboration."""
    items = list(sources)
    if not items:
        return {
            "source_count": 0, "independent_source_count": 0,
            "authority_score": None, "freshness": "unknown",
            "reliability_level": "unknown",
        }
    groups = {item.independence_group for item in items if item.independence_group != "unknown-origin"}
    # One authority group contributes once, regardless of how many matching
    # documents it returned. Distinct groups are averaged, not multiplied.
    by_group: dict[str, float] = {}
    for item in items:
        group = item.independence_group
        by_group[group] = max(by_group.get(group, 0.0), item.authority_score)
    score = round(sum(by_group.values()) / len(by_group), 3) if by_group else None
    level = (
        "unknown" if score is None else
        "high" if score >= 0.90 else
        "medium" if score >= 0.70 else "low"
    )
    return {
        "source_count": len(items),
        "independent_source_count": len(groups),
        "authority_score": score,
        "freshness": "unknown",
        "reliability_level": level,
    }


_META = re.compile(
    r"\[SOURCE META\]\s+id=(\S+)\s+kind=(\S+)\s+authority=([0-9.]+)\s+"
    r"freshness=(\S+)\s+updated=(\S+)\s+group=(\S+)"
)


def parse_evidence_reliability(evidence: str | None) -> dict:
    """Read only metadata emitted by ASTRIX retrieval; ordinary prose is not trusted as metadata."""
    found = []
    for match in _META.finditer(str(evidence or "")):
        source_id, kind, authority, freshness, updated_at, group = match.groups()
        try:
            score = max(0.0, min(1.0, float(authority)))
        except ValueError:
            continue
        found.append(SourceReliability(
            source_id, kind, score, freshness, group,
            None if updated_at == "unknown" else updated_at,
        ))
    result = summarize_reliability(found)
    if found:
        # Preserve the least-fresh status; unknown never becomes current by consensus.
        freshness_rank = {"fresh": 0, "aging": 1, "stale": 2, "unknown": 3}
        result["freshness"] = max(
            (item.freshness for item in found),
            key=lambda value: freshness_rank.get(value, 3),
        )
        result["sources"] = [
            {"id": item.source_id, "kind": item.kind,
             "authority_score": item.authority_score,
             "freshness": item.freshness, "updated_at": item.updated_at,
             "independence_group": item.independence_group}
            for item in found[:6]
        ]
    else:
        result["sources"] = []
    return result
