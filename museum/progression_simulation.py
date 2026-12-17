"""Read-only Excavation and Museum upgrade curve diagnostics.

This mirrors the current live upgrade costs and the base expedition Coin
formula. It deliberately does not mutate player state or recommend balance
changes; bonuses, event multipliers, AFK timing, and Curio synergy are reported
as exclusions rather than guessed.
"""
from __future__ import annotations

from typing import Any


MAX_LEVEL = 100
EXCAVATION_UNIT_COST = 800
MUSEUM_UNIT_COST = 1_000
EXPEDITION_BASE_COINS = 70
EXCAVATION_COINS_PER_HOUR_PER_LEVEL = 42


def upgrade_cost(level: int, unit_cost: int, target_level: int | None = None) -> int:
    """Return the exact live-style cost for upgrading from level to target."""
    start = int(level)
    target = min(MAX_LEVEL, max(start + 1, int(target_level or start + 1)))
    if start < 1 or start >= MAX_LEVEL or int(unit_cost) < 0:
        raise ValueError("level must be 1..99 and unit_cost must be nonnegative")
    return sum(range(start, target)) * int(unit_cost)


def build_progression_upgrade_report(
    *,
    max_level: int = MAX_LEVEL,
    expedition_hours: float = 24.0,
    rest_hours: float = 12.0,
) -> dict[str, Any]:
    """Build upgrade curves from the current production constants.

    Excavation payback compares only the *incremental* base Coins from one
    full expedition after upgrading, not the full expedition reward. Museum
    upgrades add one display slot but have no guaranteed direct Coin return.
    """
    cap = min(MAX_LEVEL, max(2, int(max_level)))
    hours = float(expedition_hours)
    rest = float(rest_hours)
    if not 0.0 < hours <= 36.0 or not 0.0 <= rest <= 168.0:
        raise ValueError("expedition_hours/rest_hours are outside safe bounds")

    excavation = []
    museum = []
    excavation_cumulative = 0
    museum_cumulative = 0
    incremental_claim_gain = EXCAVATION_COINS_PER_HOUR_PER_LEVEL * hours

    for level in range(1, cap):
        dig_cost = level * EXCAVATION_UNIT_COST
        museum_cost = level * MUSEUM_UNIT_COST
        excavation_cumulative += dig_cost
        museum_cumulative += museum_cost
        excavation.append({
            "from_level": level,
            "to_level": level + 1,
            "next_upgrade_cost": dig_cost,
            "cumulative_cost_from_level_1": excavation_cumulative,
            "base_coins_per_expedition_before": int(
                EXPEDITION_BASE_COINS + hours * EXCAVATION_COINS_PER_HOUR_PER_LEVEL * level
            ),
            "base_coins_per_expedition_after": int(
                EXPEDITION_BASE_COINS + hours * EXCAVATION_COINS_PER_HOUR_PER_LEVEL * (level + 1)
            ),
            "incremental_coins_per_full_expedition": round(incremental_claim_gain, 2),
            "full_expedition_claims_to_recover_upgrade_cost": round(
                dig_cost / incremental_claim_gain, 4
            ),
            "theoretical_cycle_hours": round(hours + rest, 2),
        })
        museum.append({
            "from_level": level,
            "to_level": level + 1,
            "next_upgrade_cost": museum_cost,
            "cumulative_cost_from_level_1": museum_cumulative,
            "display_slots_before": level + 2,
            "display_slots_after": level + 3,
            "direct_coin_return": None,
            "note": "Display capacity only; no guaranteed direct Coin return is assumed.",
        })

    return {
        "max_level": cap,
        "assumptions": {
            "expedition_hours": hours,
            "post_claim_rest_hours": rest,
            "excavation_cost_formula": "current_level * 800 Coins",
            "museum_cost_formula": "current_level * 1000 Coins",
            "base_expedition_coin_formula": "70 + expedition_hours * 42 * excavation_level",
            "excavation_payback": "incremental base Coins only; excludes all buffs and stochastic drops",
            "museum_return": "one additional display slot; Curio synergy is not assumed",
            "excluded": [
                "player-specific titles, team buffs, shop toggles and events",
                "AFK cap and actual claim cadence",
                "Shards, Geodes, fragments, duplicates and Supply Crates",
                "Curio category mix and Museum synergy",
                "existing player balances and inventories",
            ],
        },
        "excavation": excavation,
        "museum": museum,
        "total_cost_to_max": {
            "excavation": excavation_cumulative,
            "museum": museum_cumulative,
        },
    }
