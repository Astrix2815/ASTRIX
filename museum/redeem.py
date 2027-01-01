"""One-time promotional redeem codes for ASTRIX."""
from __future__ import annotations

ANNOUNCEMENT_CHANNEL_ID = 1582444453182840975
ANNOUNCEMENT_ROLE_ID = 1582443927439544390
REDEEM_CAMPAIGN_ID = "ASTRIX_HAPPY_NEW_YEAR_2027"
REDEEM_CAMPAIGN_CODE = "HAPPYNEWYEAR"
ACTIVE_REDEEM_CODES = (REDEEM_CAMPAIGN_CODE,)
REDEEM_EXPIRES_AT = "2027-01-31T23:59:00+07:00"

REDEEM_CODES: dict[str, dict[str, int | bool]] = {
    "ASTRIX100": {"shards": 100, "coins": 20_000, "random_character": True, "random_geode": False},
    "MUSEUM50K": {"shards": 0, "coins": 50_000, "random_character": True, "random_geode": True},
    "MERRYCHRISTMAS": {"coins": 200_000, "shards_min": 100, "shards_max": 1_000, "random_character_count": 2},
    "HAPPYNEWYEAR": {"coins": 200_000, "shards": 250, "random_character_count": 3},
}


def normalize_redeem_code(code: str | None) -> str:
    """Normalize user-entered codes while preserving their exact identity."""
    return "".join(str(code or "").strip().upper().split())
