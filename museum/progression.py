"""Progression primitives for Astral Arcade, AP exchange and Discord level roles.

These helpers are deliberately side-effect free except for mutating the supplied
player dictionary. Call them while holding the existing per-player save lock.
Discord role creation/assignment belongs to the guild adapter, not this module.
"""
from __future__ import annotations

ARCADE_GAMES = ("memory", "cipher", "expedition", "raid")

ARCADE_ACHIEVEMENTS = (
    {"id": "arcade_first_clear", "title": "Arcade Initiate", "kind": "plays", "need": 1},
    {"id": "arcade_memory_master", "title": "Memory Keeper", "kind": "game_wins", "game": "memory", "need": 10},
    {"id": "arcade_cipher_solver", "title": "Cipherbreaker", "kind": "game_wins", "game": "cipher", "need": 10},
    {"id": "arcade_expedition_scout", "title": "Rift Pathfinder", "kind": "game_wins", "game": "expedition", "need": 10},
    {"id": "arcade_raid_veteran", "title": "Warden's Bane", "kind": "game_wins", "game": "raid", "need": 10},
    {"id": "arcade_all_rounder", "title": "Astral All-Rounder", "kind": "games_played", "need": 4},
    {"id": "arcade_veteran", "title": "Hall of Legends", "kind": "wins", "need": 50},
)

# AP is a bonus side economy: 10 AP -> 100 Coins (weekly cap 3,000 Coins),
# or 25 AP -> 1 Astral Shard (weekly cap 5 Shards). Dig remains the main
# source of progression resources; exchange caps are resource-output caps.
EXCHANGE_RATES = {
    "coins": {"ap_cost": 10, "amount": 100, "weekly_cap": 3000, "wallet": "coins"},
    "shards": {"ap_cost": 25, "amount": 1, "weekly_cap": 5, "wallet": "astral_shards"},
}


def _nonnegative_int(value):
    try:
        return max(0, int(value))
    except (TypeError, ValueError, OverflowError):
        return 0


def ensure_ap_wallet(player: dict) -> dict:
    """Migrate the old lifetime leaderboard counter without granting spendable AP."""
    if not isinstance(player, dict):
        raise TypeError("player must be a dictionary")
    legacy = _nonnegative_int(player.get("astral_activity_points", 0))
    player["astral_ap_lifetime"] = max(
        legacy, _nonnegative_int(player.get("astral_ap_lifetime", 0))
    )
    player["astral_ap_balance"] = _nonnegative_int(player.get("astral_ap_balance", 0))
    return player


def record_arcade_result(player: dict, game: str, points: int, won: bool) -> list[dict]:
    """Record lifetime/spendable AP and return newly unlocked arcade achievements."""
    if game not in ARCADE_GAMES:
        raise ValueError("unknown Astral Arcade game")
    ensure_ap_wallet(player)
    awarded = _nonnegative_int(points)
    player["astral_ap_lifetime"] += awarded
    player["astral_activity_points"] = player["astral_ap_lifetime"]
    player["astral_ap_balance"] += awarded

    stats = player.get("astral_arcade_stats")
    if not isinstance(stats, dict):
        stats = {"games": {}, "plays": 0, "wins": 0}
        player["astral_arcade_stats"] = stats
    games = stats.get("games")
    if not isinstance(games, dict):
        games = {}
        stats["games"] = games
    game_stats = games.get(game)
    if not isinstance(game_stats, dict):
        game_stats = {"plays": 0, "wins": 0, "best_score": 0}
        games[game] = game_stats
    game_stats["plays"] = _nonnegative_int(game_stats.get("plays")) + 1
    game_stats["wins"] = _nonnegative_int(game_stats.get("wins")) + int(bool(won))
    game_stats["best_score"] = max(_nonnegative_int(game_stats.get("best_score")), awarded)
    stats["plays"] = _nonnegative_int(stats.get("plays")) + 1
    stats["wins"] = _nonnegative_int(stats.get("wins")) + int(bool(won))

    unlocked = player.get("arcade_achievements")
    if not isinstance(unlocked, list):
        unlocked = []
        player["arcade_achievements"] = unlocked
    newly_unlocked = []
    for achievement in ARCADE_ACHIEVEMENTS:
        aid = achievement["id"]
        if aid in unlocked:
            continue
        kind = achievement["kind"]
        if kind == "plays":
            progress = stats["plays"]
        elif kind == "wins":
            progress = stats["wins"]
        elif kind == "games_played":
            progress = sum(
                1 for key in ARCADE_GAMES
                if _nonnegative_int(games.get(key, {}).get("plays")) > 0
            )
        else:
            progress = _nonnegative_int(games.get(achievement["game"], {}).get("wins"))
        if progress >= achievement["need"]:
            unlocked.append(aid)
            newly_unlocked.append(dict(achievement))
    return newly_unlocked


def exchange_ap(player: dict, resource: str, batches: int, week_key: str) -> dict:
    """Atomically exchange AP under the caller's player lock; batches are whole lots."""
    ensure_ap_wallet(player)
    resource = str(resource or "").strip().lower()
    if resource not in EXCHANGE_RATES:
        return {"ok": False, "reason": "unknown_resource"}
    try:
        batches = int(batches)
    except (TypeError, ValueError, OverflowError):
        return {"ok": False, "reason": "invalid_amount"}
    if batches <= 0:
        return {"ok": False, "reason": "invalid_amount"}
    rate = EXCHANGE_RATES[resource]
    weekly = player.get("astral_ap_exchange_week")
    if not isinstance(weekly, dict) or weekly.get("week") != str(week_key):
        weekly = {"week": str(week_key), "coins": 0, "shards": 0}
        player["astral_ap_exchange_week"] = weekly
    already = _nonnegative_int(weekly.get(resource))
    output = rate["amount"] * batches
    if already + output > rate["weekly_cap"]:
        return {
            "ok": False, "reason": "weekly_cap",
            "remaining": max(0, rate["weekly_cap"] - already),
            "weekly_cap": rate["weekly_cap"],
        }
    cost = rate["ap_cost"] * batches
    if player["astral_ap_balance"] < cost:
        return {
            "ok": False, "reason": "insufficient_ap",
            "required": cost, "balance": player["astral_ap_balance"],
        }
    player["astral_ap_balance"] -= cost
    player[rate["wallet"]] = _nonnegative_int(player.get(rate["wallet"])) + output
    weekly[resource] = already + output
    return {
        "ok": True, "resource": resource, "spent_ap": cost,
        "received": output, "balance": player["astral_ap_balance"],
        "weekly_used": weekly[resource], "weekly_cap": rate["weekly_cap"],
    }


def level_role_delta(current_role_ids, level: int, role_by_level: dict[int, str]) -> tuple[set[str], set[str]]:
    """Return (roles_to_add, level_roles_to_remove), preserving unrelated roles."""
    try:
        current_level = max(0, int(level))
    except (TypeError, ValueError, OverflowError):
        current_level = 0
    eligible = []
    for threshold, role_id in (role_by_level or {}).items():
        try:
            threshold = int(threshold)
        except (TypeError, ValueError, OverflowError):
            continue
        if threshold <= current_level and str(role_id).strip():
            eligible.append((threshold, str(role_id)))
    target = max(eligible, default=(0, ""))[1]
    configured = {str(role_id) for role_id in (role_by_level or {}).values() if str(role_id).strip()}
    current = {str(role_id) for role_id in (current_role_ids or [])}
    remove = current & configured
    if target:
        remove.discard(target)
        add = {target} - current
    else:
        add = set()
    return add, remove
