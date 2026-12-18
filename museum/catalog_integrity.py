"""Stable identities and validation for the static ASTRIX catalog."""
from __future__ import annotations
import re
from collections import defaultdict


def _slug(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value or "").casefold()).strip("-")


def canonical_catalog_id(entry: dict) -> str:
    """Build a stable game/category-scoped ID without changing legacy save keys."""
    explicit = str(entry.get("id") or "").strip()
    game = str(entry.get("game") or "UNKNOWN").strip().upper()
    # Preserve only the curated ASTRIX Curio namespace. Source-game IDs can
    # collide across publishers/patches, so they are always game-scoped.
    if re.fullmatch(r"CUR-\\d{3}", explicit, flags=re.IGNORECASE):
        return explicit.upper()
    if explicit.startswith(f"{game}:"):
        return explicit
    section = str(entry.get("section") or "Characters").strip().casefold()
    if section in {"character", "characters"}:
        section = "character"
    elif any(token in section for token in ("armament", "weapon", "light cone", "w-engine")):
        section = "armament"
    elif any(token in section for token in ("curio", "relic", "artifact")):
        section = "curio"
    else:
        section = _slug(section) or "entry"
    name = _slug(entry.get("canonical_name") or entry.get("name"))
    return f"{game}:{section}:{name or 'unnamed'}"


def validate_catalog_entries(entries) -> list[dict]:
    """Return deterministic data-quality findings; never mutate source records."""
    rows = [entry for entry in entries if isinstance(entry, dict)]
    issues = []
    by_id = defaultdict(list)
    by_name = defaultdict(list)
    for entry in rows:
        cid = canonical_catalog_id(entry)
        by_id[cid].append(entry)
        game = str(entry.get("game") or "").strip().upper()
        name = str(entry.get("name") or "").strip()
        if not game:
            issues.append({"code": "missing_game", "name": name, "canonical_id": cid})
        if not name:
            issues.append({"code": "missing_name", "canonical_id": cid})
        by_name[(game, str(entry.get("section") or "").casefold(), _slug(name))].append(entry)
    for cid, matches in sorted(by_id.items()):
        if len(matches) > 1:
            issues.append({"code": "duplicate_id", "canonical_id": cid,
                           "names": sorted(str(item.get("name") or "") for item in matches)})
    for (game, section, name), matches in sorted(by_name.items()):
        if name and len(matches) > 1:
            issues.append({"code": "duplicate_entry", "game": game, "section": section,
                           "name": name, "count": len(matches)})
    return issues
