"""Multidimensional, non-purchasable player progression role rules.

This module is deliberately pure: it reads existing save fields and returns role
keys. Discord role creation/synchronization is handled by the bot integration.
"""
from __future__ import annotations

from collections.abc import Mapping

# Seven visually separated hues: slate → teal → blue → violet → crimson → orange → gold.
# These are deliberately not adjacent shades, so roles remain easy to distinguish in Discord.
MAIN_ROLE_LADDER = (
    (0, "ASTRIX • Newcomer", 0x8793A8),
    (3, "ASTRIX • Explorer", 0x00BFA6),
    (7, "ASTRIX • Adventurer", 0x2878D0),
    (12, "ASTRIX • Veteran", 0x8E44AD),
    (18, "ASTRIX • Elite", 0xD64550),
    (24, "ASTRIX • Master", 0xE67E22),
    (30, "ASTRIX • Astral Legend", 0xF1C40F),
)

# Each branch contributes independently. A specialist can advance through
# Dig, collection, achievements or Arcade without being forced to grind Museum.
_LEVEL_STEPS = ((5, 1), (15, 2), (30, 3), (50, 4), (75, 5), (100, 6))
_COLLECTION_STEPS = ((10, 1), (25, 2), (50, 3), (100, 4), (200, 5), (400, 6))
_ARCADE_WIN_STEPS = ((5, 1), (10, 2), (25, 3), (50, 4), (100, 5), (200, 6))


def _int(value, default=0):
    try:
        return max(0, int(value))
    except (TypeError, ValueError, OverflowError):
        return default


def _step_score(value, steps):
    score = 0
    for threshold, points in steps:
        if value >= threshold:
            score = points
    return score


def progression_score(player: Mapping) -> dict:
    """Return capped per-dimension points and total; malformed legacy data is safe."""
    museum = min(100, _int(player.get("museum_lv", 1)))
    dig = min(100, _int(player.get("dig_lv", 1)))
    completed = player.get("completed")
    collection = len({item for item in completed if isinstance(item, str)}) if isinstance(completed, list) else 0
    achievements = player.get("achievements")
    achievement_count = len(set(a for a in achievements if isinstance(a, str))) if isinstance(achievements, list) else 0
    game_stats = player.get("arcade_game_stats")
    arcade_wins = sum(
        _int(stats.get("wins", 0))
        for stats in game_stats.values()
        if isinstance(game_stats, Mapping) and isinstance(stats, Mapping)
    ) if isinstance(game_stats, Mapping) else 0

    dimensions = {
        "museum": _step_score(museum, _LEVEL_STEPS),
        "dig": _step_score(dig, _LEVEL_STEPS),
        "collection": _step_score(collection, _COLLECTION_STEPS),
        "achievements": min(6, achievement_count),
        "arcade": _step_score(arcade_wins, _ARCADE_WIN_STEPS),
    }
    return {
        "score": sum(dimensions.values()),
        "dimensions": dimensions,
        "museum_level": museum,
        "dig_level": dig,
        "collection_count": collection,
        "achievement_count": achievement_count,
        "arcade_wins": arcade_wins,
    }


def earned_main_role(player: Mapping) -> str:
    score = progression_score(player)["score"]
    eligible = [name for threshold, name, _ in MAIN_ROLE_LADDER if score >= threshold]
    return eligible[-1]


def earned_collection_roles(player: Mapping) -> set[str]:
    count = progression_score(player)["collection_count"]
    raw_achievements = player.get("achievements")
    achievements = {item for item in raw_achievements if isinstance(item, str)} if isinstance(raw_achievements, list) else set()
    # Collection ranks are one ladder, not cumulative badges. Keep only the
    # highest rank the player currently qualifies for.
    ladder = (
        (10, "Restorer"), (25, "Archivist"), (50, "Historian"),
        (100, "Golden Seeker"), (200, "Grand Curator"),
        (400, "Astral Collector"),
    )
    eligible = [role for threshold, role in ladder if count >= threshold]
    return {eligible[-1]} if eligible else set()


def earned_achievement_roles(player: Mapping) -> set[str]:
    raw = player.get("achievements")
    achievements = {item for item in raw if isinstance(item, str)} if isinstance(raw, list) else set()
    roles = set()
    # Mythic ownership ranks are a single mutually-exclusive ladder.
    if "mythic_5" in achievements:
        roles.add("Astral Sovereign")
    elif "mythic_owner" in achievements:
        roles.add("Mythic Chosen")
    if "expedition_10" in achievements:
        roles.add("Trailblazer")
    if "geode_breaker" in achievements:
        roles.add("Geode Breaker")
    return roles


def earned_activity_roles(player: Mapping) -> set[str]:
    raw_achievements = player.get("achievements")
    achievements = {item for item in raw_achievements if isinstance(item, str)} if isinstance(raw_achievements, list) else set()
    game_stats = player.get("arcade_game_stats")
    game_stats = game_stats if isinstance(game_stats, Mapping) else {}
    roles = set()
    expedition = game_stats.get("expedition")
    raid = game_stats.get("raid")
    cipher = game_stats.get("cipher")
    memory = game_stats.get("memory")
    if isinstance(expedition, Mapping) and _int(expedition.get("wins")) >= 10:
        roles.add("Expedition Specialist")
    if isinstance(raid, Mapping) and _int(raid.get("wins")) >= 10:
        roles.add("Raid Conqueror")
    if isinstance(cipher, Mapping) and _int(cipher.get("wins")) >= 10:
        roles.add("Cipher Master")
    if isinstance(memory, Mapping) and _int(memory.get("wins")) >= 10:
        roles.add("Memory Keeper")
    if any(key.startswith("arcade_") for key in achievements):
        roles.add("Arcade Challenger")
    if _int(player.get("expeditions_claimed", 0)) >= 10 or "expedition_10" in achievements:
        roles.add("Expedition Specialist")
    return roles


def earned_special_roles(player: Mapping) -> set[str]:
    """Special honors are earned through play; Founder/Supporter remain manual."""
    raw_achievements = player.get("achievements")
    achievements = {item for item in raw_achievements if isinstance(item, str)} if isinstance(raw_achievements, list) else set()
    stats = player.get("arcade_game_stats")
    stats = stats if isinstance(stats, Mapping) else {}
    total_wins = sum(_int(v.get("wins", 0)) for v in stats.values() if isinstance(v, Mapping))
    season = player.get("astral_activity_season")
    archived_seasons = player.get("astral_activity_seasons")
    owned_badges = player.get("astral_arcade_badges")
    archived_seasons = archived_seasons if isinstance(archived_seasons, Mapping) else {}
    owned_badges = set(item for item in owned_badges if isinstance(item, str)) if isinstance(owned_badges, list) else set()
    season_champion_earned = (
        isinstance(season, Mapping) and _int(season.get("points", 0)) >= 2000
    ) or any(
        isinstance(record, Mapping) and _int(record.get("points", 0)) >= 2000
        for record in archived_seasons.values()
    ) or "arcade_season_2000" in achievements or "Season Luminary" in owned_badges
    roles = set()
    if total_wins >= 50 or "arcade_50_wins" in achievements:
        roles.add("Arcade Champion")
    if season_champion_earned:
        roles.add("Seasonal Champion")
    if _int(player.get("museum_lv", 1)) >= 100 and _int(player.get("dig_lv", 1)) >= 50:
        roles.add("Museum Curator")
    return roles



LEGACY_EXPLORER_ROLE_ID = 1582443916698063035


def progression_sync_target_ids(
    member_role_ids: Mapping,
    managed_role_ids=(),
    saved_player_ids=(),
) -> list[str]:
    """Select saved players and holders of any managed/legacy progression role.

    The old implementation only selected holders of one legacy Explorer role,
    so users with newer ranks (or stale lower ranks) were silently skipped.
    """
    managed = {int(role_id) for role_id in managed_role_ids if str(role_id).isdigit()}
    managed.add(LEGACY_EXPLORER_ROLE_ID)
    saved = {str(uid) for uid in saved_player_ids if not str(uid).startswith("_")}
    targets = set()
    for uid, role_ids in member_role_ids.items():
        key = str(uid)
        if key.startswith("_"):
            continue
        held = {int(role_id) for role_id in (role_ids or ()) if str(role_id).isdigit()}
        if held & managed or key in saved:
            targets.add(key)
    return sorted(targets)


def explorer_role_target_ids(member_role_ids: Mapping, explorer_role_ids=()) -> list[str]:
    """Return only members holding one of the explicitly supplied Explorer roles."""
    allowed = {int(role_id) for role_id in explorer_role_ids if str(role_id).isdigit()}
    if not allowed:
        return []
    targets = []
    for uid, role_ids in member_role_ids.items():
        key = str(uid)
        if key.startswith("_"):
            continue
        held = {int(role_id) for role_id in (role_ids or ()) if str(role_id).isdigit()}
        if held & allowed:
            targets.append(key)
    return sorted(set(targets))


def evaluate_player_roles(player: Mapping) -> dict:
    """Return only automatically earned roles; AP wallet/cosmetics are ignored."""
    return {
        "main": earned_main_role(player),
        "collection": earned_collection_roles(player),
        "achievement": earned_achievement_roles(player),
        "activity": earned_activity_roles(player),
        "special": earned_special_roles(player),
        "score": progression_score(player),
    }
