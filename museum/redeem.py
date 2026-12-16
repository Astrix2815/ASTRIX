"""One-time promotional redeem codes for ASTRIX."""
from __future__ import annotations

REDEEM_CODES: dict[str, dict[str, int | bool]] = {
    "ASTRIX100": {"shards": 100, "coins": 20_000, "random_character": True, "random_geode": False},
    "MUSEUM50K": {"shards": 0, "coins": 50_000, "random_character": True, "random_geode": True},
}


def normalize_redeem_code(code: str | None) -> str:
    """Normalize user-entered codes while preserving their exact identity."""
    return "".join(str(code or "").strip().upper().split())
