"""Shared, locale-tolerant catalog search for Index and Museum."""
from __future__ import annotations
import re
import unicodedata
from difflib import SequenceMatcher
from typing import Iterable


def normalize_search_text(value: object) -> str:
    raw = unicodedata.normalize("NFKD", str(value or ""))
    raw = "".join(char for char in raw if not unicodedata.combining(char))
    raw = raw.replace("đ", "d").replace("Đ", "D").casefold()
    # Preserve CJK/Hangul and other Unicode letters so localized aliases are
    # searchable even when the writing system does not use whitespace tokens.
    normalized = "".join(char if char.isalnum() else " " for char in raw)
    return " ".join(normalized.split())


def _entry_terms(entry: dict) -> list[str]:
    terms = [entry.get("name"), entry.get("canonical_name"), entry.get("display_name"),
             entry.get("subtitle"), entry.get("section"), entry.get("game")]
    for key in ("aliases", "search_terms", "localized_names", "translations", "tags"):
        values = entry.get(key) or []
        if isinstance(values, dict):
            values = list(values.values())
        elif isinstance(values, str):
            values = [values]
        if isinstance(values, Iterable):
            terms.extend(values)
    return [normalize_search_text(term) for term in terms if normalize_search_text(term)]


def catalog_match_score(query: str, entry: dict) -> float:
    q = normalize_search_text(query)
    if not q:
        return 1.0
    terms = _entry_terms(entry)
    if not terms:
        return 0.0
    if q in terms:
        return 1000.0
    if any(term.startswith(q) for term in terms):
        return 900.0
    if any(q in term for term in terms):
        return 800.0
    query_tokens = q.split()
    scores = []
    for term in terms:
        tokens = term.split()
        if all(any(token in candidate for candidate in tokens) for token in query_tokens):
            scores.append(700.0 + len(query_tokens))
        elif all(any(SequenceMatcher(None, token, candidate).ratio() >= 0.78
                     for candidate in tokens) for token in query_tokens):
            scores.append(500.0 + sum(max((SequenceMatcher(None, token, candidate).ratio()
                                          for candidate in tokens), default=0.0)
                                      for token in query_tokens))
        elif len(q) >= 4:
            ratio = SequenceMatcher(None, q, term).ratio()
            if ratio >= 0.82:
                scores.append(300.0 * ratio)
    return max(scores, default=0.0)


def rank_catalog_entries(query: str, entries: Iterable[dict]) -> list[dict]:
    ranked = []
    for entry in entries:
        if isinstance(entry, dict):
            score = catalog_match_score(query, entry)
            if score > 0:
                ranked.append((score, str(entry.get("name") or "").casefold(), entry))
    ranked.sort(key=lambda row: (-row[0], row[1]))
    return [row[2] for row in ranked]
