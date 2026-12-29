"""Read-only, signed ownership snapshots for Pocket Worlds Museum integration."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Mapping, Sequence

DISCORD_USER_ID_RE = re.compile(r"^\d{1,24}$")
CURIO_ID_RE = re.compile(r"^CUR-\d{3}$")
CANONICAL_CURIO_CATEGORIES = frozenset({
    "The Starbound Atlas", "Chronicles Beyond Time", "Relics of the Abyss",
    "Echoes of Eternity", "Genesis Remnants", "Heirlooms of the Firmament",
})


def build_pocket_worlds_museum_snapshot(
    discord_user_id: str,
    completed_names: Iterable[str],
    bridge_token: str,
    curio_archive: Sequence[Mapping[str, Any]],
    describe_curio: Callable[[str, Mapping[str, Any]], str],
    *,
    generated_at: str | None = None,
    snapshot_id: str | None = None,
) -> dict[str, Any]:
    """Build a stable, bounded, Curio-only payload and sign its canonical JSON.

    Ownership is derived solely from the ASTRIX Museum's completed collection.
    This helper does not mutate the supplied player data or the live inventory.
    """
    if not DISCORD_USER_ID_RE.fullmatch(str(discord_user_id or "")):
        raise ValueError("invalid Discord user ID")
    if not isinstance(bridge_token, str) or len(bridge_token) < 32:
        raise ValueError("bridge token must contain at least 32 characters")

    completed = {
        value.strip().casefold()
        for value in completed_names
        if isinstance(value, str) and value.strip()
    }
    owned: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for item in curio_archive:
        if not isinstance(item, Mapping):
            continue
        name = str(item.get("name") or "").strip()
        curio_id = str(item.get("id") or "").strip()
        category = str(item.get("category") or "").strip()
        if (
            not name
            or not CURIO_ID_RE.fullmatch(curio_id)
            or category not in CANONICAL_CURIO_CATEGORIES
            or len(name) > 180
            or name.casefold() not in completed
            or curio_id in seen_ids
        ):
            continue
        seen_ids.add(curio_id)
        description = describe_curio(name, item)
        if not isinstance(description, str):
            description = str(description or "")
        owned.append({
            "id": curio_id,
            "canonicalId": "ASTRIX:" + curio_id,
            "name": name,
            "kind": "curio",
            "game": "ASTRIX",
            "category": category,
            "description": description[:4000],
            "quantity": 1,
        })
        if len(owned) >= 30:
            break

    now = generated_at or datetime.now(timezone.utc).isoformat()
    payload: dict[str, Any] = {
        "schemaVersion": 1,
        "source": "astrix-bot-museum",
        "accountLinkId": hmac.new(
            bridge_token.encode("utf-8"),
            ("astrix-account:" + discord_user_id).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()[:24],
        "snapshotId": snapshot_id or secrets.token_urlsafe(18),
        "generatedAt": now,
        "catalogRevision": "astrix-main-curio-30",
        "ownedItems": owned,
    }
    canonical = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    payload["signature"] = hmac.new(
        bridge_token.encode("utf-8"), canonical, hashlib.sha256
    ).hexdigest()
    return payload


def verify_pocket_worlds_museum_snapshot(payload: Mapping[str, Any], bridge_token: str) -> bool:
    """Verify a snapshot's HMAC using the same canonical serialization."""
    if not isinstance(payload, Mapping) or not isinstance(bridge_token, str) or len(bridge_token) < 32:
        return False
    supplied = payload.get("signature")
    if not isinstance(supplied, str) or not re.fullmatch(r"[a-f0-9]{64}", supplied):
        return False
    unsigned = dict(payload)
    unsigned.pop("signature", None)
    canonical = json.dumps(
        unsigned, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    expected = hmac.new(bridge_token.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
    return hmac.compare_digest(supplied, expected)
