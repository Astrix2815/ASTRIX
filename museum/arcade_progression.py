"""Persistent Astral Arcade progression and capped AP exchanges.

Lifetime AP is a leaderboard statistic. Spendable AP is a separate wallet.
The exchange caps deliberately keep Dig as the primary resource-farming loop.
"""
from __future__ import annotations

ARCADE_GAMES = ("memory", "cipher", "expedition", "raid")
def _safe_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


EXCHANGE_RATES = {
    "coins": {"ap": 10, "reward": 100, "weekly_cap": 3000},
    "shards": {"ap": 25, "reward": 1, "weekly_cap": 5},
    "rough": {"ap": 40, "reward": 1, "weekly_cap": 2},
}


def record_arcade_result(player: dict, game: str, points: int, won: bool) -> list[str]:
    """Record one completed score run and unlock matching lifetime achievements."""
    if not isinstance(player, dict) or game not in ARCADE_GAMES:
        return []
    points = max(0, _safe_int(points))
    player["astral_activity_points"] = max(0, _safe_int(player.get("astral_activity_points", 0))) + points
    player["astral_activity_spendable_ap"] = max(
        0, _safe_int(player.get("astral_activity_spendable_ap", 0))
    ) + points
    stats_by_game = player.setdefault("arcade_game_stats", {})
    if not isinstance(stats_by_game, dict):
        stats_by_game = player["arcade_game_stats"] = {}
    stats = stats_by_game.get(game)
    if not isinstance(stats, dict):
        stats = stats_by_game[game] = {"plays": 0, "wins": 0, "points": 0}
    stats["plays"] = max(0, _safe_int(stats.get("plays", 0))) + 1
    stats["wins"] = max(0, _safe_int(stats.get("wins", 0))) + int(bool(won))
    stats["points"] = max(0, _safe_int(stats.get("points", 0))) + points

    unlocked = player.setdefault("achievements", [])
    if not isinstance(unlocked, list):
        unlocked = player["achievements"] = []
    unlocked[:] = [item for item in unlocked if isinstance(item, str)]
    existing = set(unlocked)
    earned = set()
    for game_key in ARCADE_GAMES:
        game_stats = stats_by_game.get(game_key)
        wins = max(0, _safe_int(game_stats.get("wins", 0))) if isinstance(game_stats, dict) else 0
        if wins >= 1:
            earned.add(f"arcade_{game_key}_first")
        if wins >= 10:
            earned.add(f"arcade_{game_key}_veteran")
    total_wins = sum(
        max(0, _safe_int(value.get("wins", 0)))
        for value in stats_by_game.values() if isinstance(value, dict)
    )
    if all(
        isinstance(stats_by_game.get(key), dict)
        and max(0, _safe_int(stats_by_game[key].get("wins", 0))) >= 1
        for key in ARCADE_GAMES
    ):
        earned.add("arcade_all_four")
    if total_wins >= 50:
        earned.add("arcade_50_wins")
    if _safe_int(player["astral_activity_points"]) >= 1000:
        earned.add("arcade_1000_ap")
    newly = sorted(earned - existing)
    player["achievements"] = list(dict.fromkeys([*unlocked, *newly]))
    return newly


def exchange_ap(player: dict, resource: str, amount: int, week: str,
                shard_key: str = "astral_shards") -> dict:
    """Atomically mutate a player snapshot for a capped weekly AP exchange."""
    if not isinstance(player, dict) or resource not in EXCHANGE_RATES:
        return {"ok": False, "reason": "invalid_resource"}
    amount = max(1, min(100, _safe_int(amount, 1)))
    config = EXCHANGE_RATES[resource]
    ledger = player.get("astral_activity_exchange_week")
    if not isinstance(ledger, dict) or ledger.get("week") != str(week):
        ledger = {"week": str(week), "coins": 0, "shards": 0, "rough": 0}
        player["astral_activity_exchange_week"] = ledger
    used = max(0, _safe_int(ledger.get(resource, 0)))
    # Caps and ledger values are measured in resources received, not batches.
    allowed = min(
        amount,
        max(0, int(config["weekly_cap"]) - used) // int(config["reward"]),
    )
    if allowed <= 0:
        return {"ok": False, "reason": "weekly_cap", "used": used,
                "cap": int(config["weekly_cap"])}
    cost = allowed * int(config["ap"])
    balance = max(0, _safe_int(player.get("astral_activity_spendable_ap", 0)))
    if balance < cost:
        return {"ok": False, "reason": "insufficient_ap", "balance": balance,
                "cost": cost, "used": used, "cap": int(config["weekly_cap"])}
    reward = allowed * int(config["reward"])
    player["astral_activity_spendable_ap"] = balance - cost
    ledger[resource] = used + reward
    if resource == "coins":
        player["coins"] = max(0, _safe_int(player.get("coins", 0))) + reward
    elif resource == "shards":
        player[shard_key] = max(0, _safe_int(player.get(shard_key, 0))) + reward
    else:
        stones = player.setdefault("stones", {})
        if not isinstance(stones, dict):
            stones = player["stones"] = {}
        stones["rough"] = max(0, _safe_int(stones.get("rough", 0))) + reward
    return {"ok": True, "resource": resource, "amount": allowed,
            "cost": cost, "reward": reward, "balance": balance - cost,
            "used": used + reward, "cap": int(config["weekly_cap"])}
