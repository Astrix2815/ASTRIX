"""Read-only gameplay balance models built from live ASTRIX configuration.

No function in this module mutates player saves or live economy values.
Collection completion uses a Poissonized coupon-collector approximation:
per-entry fragment arrivals are independent exponential processes. This
produces useful planning estimates, not exact pity-aware pull guarantees.
"""
from __future__ import annotations

import random
import statistics
from typing import Any

from museum.catalog import required_fragments_for_entry
from museum.config import (
    DAILY_QUESTS,
    DIG_REST_HOURS,
    GEODE_STONES,
    PULL_CONFIG,
    SHARD_CURRENCY,
    SHOP_ITEMS,
    TIER_ORDER,
    WEEKLY_QUESTS,
)


ARMAMENT_SECTIONS = {
    "armaments", "weapons", "light cones", "lightcones",
    "w-engines", "wengines", "signature", "signatures",
}


def _eligible_pool(artifact_pool: dict[str, dict]) -> dict[str, dict]:
    eligible = {}
    for name, info in (artifact_pool or {}).items():
        if not isinstance(info, dict):
            continue
        section = str(info.get("section") or "").strip().lower()
        game = str(info.get("game") or "").strip().upper()
        is_character = section in {"character", "characters"}
        is_armament = section in ARMAMENT_SECTIONS
        is_astrix_curio = (
            game == "ASTRIX"
            and section in {"curio", "curios"}
            and str(info.get("id") or "").startswith("CUR-")
        )
        if is_character or is_armament or is_astrix_curio:
            eligible[str(name)] = info
    return eligible


def _item_weight(info: dict, currency: str) -> float:
    if currency == "coins":
        return 1.0
    section = str(info.get("section") or "").strip().lower()
    if section in {"character", "characters"} or section in ARMAMENT_SECTIONS:
        return 1.25
    return 1.0


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, max(0, int((len(ordered) - 1) * fraction)))
    return round(ordered[index], 2)


def build_excavation_scenario_report(
    *,
    excavation_level: int = 1,
    standard_hours: float = 24.0,
    radar_hours: float = 36.0,
    rest_hours: float = DIG_REST_HOURS,
) -> dict[str, Any]:
    """Compare the configured standard AFK cap and Radar cap."""
    level = int(excavation_level)
    standard = float(standard_hours)
    radar = float(radar_hours)
    rest = float(rest_hours)
    if not 1 <= level <= 100:
        raise ValueError("excavation_level must be between 1 and 100")
    if not 0 < standard <= 24 or not 0 < radar <= 36 or not 0 <= rest <= 168:
        raise ValueError("AFK/rest durations are outside supported limits")
    shard_chance = max(0.0, min(1.0, float(SHARD_CURRENCY.get("dig_drop_chance", 0.14))))
    shard_min = int(SHARD_CURRENCY.get("dig_min", 1))
    shard_max = max(shard_min, int(SHARD_CURRENCY.get("dig_max", 2)))
    average_shards = (shard_min + shard_max) / 2
    base_geode_chance = 0.40

    def scenario(hours: float, income_multiplier: float) -> dict[str, Any]:
        drops = max(1, min(5, int(hours // 3) + 1))
        return {
            "afk_cap_hours": hours,
            "base_coins": int(70 + hours * 42 * level),
            "radar_coin_multiplier": income_multiplier,
            "coins_with_configured_multiplier": int((70 + hours * 42 * level) * income_multiplier),
            "base_fragment_rolls": drops,
            "expected_shards": round(shard_chance * average_shards, 3),
            "expected_geode_drops": round(base_geode_chance, 3),
            "cycle_hours_including_rest": round(hours + rest, 2),
            "theoretical_cycles_per_30_days": round((30 * 24) / (hours + rest), 2),
        }

    return {
        "excavation_level": level,
        "standard_24h": scenario(standard, 1.0),
        "radar_36h": scenario(radar, 1.20),
        "assumptions": {
            "radar_coin_bonus": "+20% as configured in SHOP_ITEMS.afk_radar",
            "rest_hours": rest,
            "shard_drop_chance": shard_chance,
            "geode_drop_chance": base_geode_chance,
            "excluded": [
                "player title and team buffs",
                "active global event multipliers",
                "random outcomes and actual claim cadence",
                "extra drops from achievements, Bonds or Armaments",
            ],
        },
    }


def build_economy_sources_sinks_report() -> dict[str, Any]:
    """Expose configured Coin sources/sinks and shard-only shop costs."""
    coin_sources = [
        {
            "id": "expedition_base",
            "formula": "70 + elapsed_hours * 42 * excavation_level",
            "notes": "Before title, Radar, Ledger, team and event multipliers.",
        },
        {
            "id": "duplicate_compensation",
            "values": {"standard": 35, "vault_ledger": 85},
            "currency": "Coins per duplicate",
        },
        {
            "id": "daily_quests",
            "max_coins": sum(int(q.get("reward_coins", 0)) for q in DAILY_QUESTS),
            "max_shards": sum(int(q.get("reward_shards", 0)) for q in DAILY_QUESTS),
        },
        {
            "id": "weekly_quests",
            "max_coins": sum(int(q.get("reward_coins", 0)) for q in WEEKLY_QUESTS),
            "max_shards": sum(int(q.get("reward_shards", 0)) for q in WEEKLY_QUESTS),
        },
    ]
    coin_sinks = [
        {
            "id": f"pull_{count}",
            "coins": int(PULL_CONFIG["coins"][key]),
            "shards": int(PULL_CONFIG["shards"][key]),
        }
        for count, key in ((1, "single"), (10, "ten"), (50, "fifty"))
    ]
    coin_sinks.extend([
        {"id": f"geode_{key}", "coins": int(value["cost"])}
        for key, value in GEODE_STONES.items()
    ])
    coin_sinks.extend([
        {"id": "excavation_upgrade", "formula": "current_excavation_level * 800"},
        {"id": "museum_upgrade", "formula": "current_museum_level * 1000"},
    ])
    shard_sinks = [
        {"id": key, "shards": int(value.get("cost", 0))}
        for key, value in SHOP_ITEMS.items()
        if str(value.get("currency") or "").lower() == "shards"
    ]
    return {
        "coin_sources": coin_sources,
        "coin_sinks": coin_sinks,
        "shard_sources": [
            {"id": "excavation", "chance": SHARD_CURRENCY.get("dig_drop_chance", 0.14),
             "range": [SHARD_CURRENCY.get("dig_min", 1), SHARD_CURRENCY.get("dig_max", 2)]},
            {"id": "geode_cracking", "chance": SHARD_CURRENCY.get("geode_drop_chance", 0.25),
             "range": [SHARD_CURRENCY.get("geode_min", 1), SHARD_CURRENCY.get("geode_max", 3)]},
            {"id": "daily_and_weekly_quests"},
        ],
        "shard_sinks": shard_sinks,
        "limitations": [
            "Does not estimate per-player net income; play frequency and buffs vary.",
            "Redeem codes and manual owner grants are excluded as non-repeatable sources.",
            "Random Geode, duplicate and drop outcomes are not converted into guaranteed income.",
        ],
    }


def build_museum_capacity_synergy_report(
    artifact_pool: dict[str, dict],
    *,
    completed_names: list[str] | set[str] | None = None,
    displayed_names: list[str] | None = None,
    museum_level: int = 1,
) -> dict[str, Any]:
    """Model display capacity and category thresholds using the live synergy rule."""
    pool = _eligible_pool(artifact_pool)
    # Live Museum eligibility is Curio-only: only original ASTRIX CUR-* exhibits
    # contribute to display slots and category synergy.
    museum_pool = {
        name: info for name, info in pool.items()
        if str(info.get("game") or "").strip().upper() == "ASTRIX"
        and str(info.get("id") or "").startswith("CUR-")
        and str(info.get("section") or "").strip().lower() in {"curio", "curios"}
    }
    categories: dict[str, int] = {}
    for info in museum_pool.values():
        category = str(info.get("category") or "").strip()
        if category:
            categories[category] = categories.get(category, 0) + 1
    completed = set(completed_names or [])
    displayed = []
    seen = set()
    for name in displayed_names or []:
        if name in seen or name not in completed or name not in museum_pool:
            continue
        seen.add(name)
        displayed.append(name)
    level = min(100, max(1, int(museum_level)))
    displayed_categories = {
        str(museum_pool[name].get("category") or "").strip()
        for name in displayed
        if str(pool[name].get("category") or "").strip()
    }
    category_count = len(displayed_categories)
    synergy = 1.50 if category_count >= 3 else (1.25 if category_count == 2 else 1.0)
    available_categories = sorted(categories)
    return {
        "museum_level": level,
        "display_slots": level + 2,
        "displayed_count": len(displayed),
        "display_over_capacity": max(0, len(displayed) - (level + 2)),
        "displayed_categories": sorted(displayed_categories),
        "displayed_category_count": category_count,
        "base_synergy": synergy,
        "next_synergy_threshold": (
            None if category_count >= 3 else (3 if category_count == 2 else 2)
        ),
        "archive_category_count": len(available_categories),
        "archive_categories": available_categories,
        "capacity_curve": [
            {"museum_level": lv, "display_slots": lv + 2}
            for lv in (1, 5, 10, 25, 50, 75, 100)
        ],
        "rule": "1 category = 1.00x; 2 categories = 1.25x; 3+ categories = 1.50x; team synergy is additive.",
        "limitations": [
            "When no player collection is supplied, displayed synergy is not inferred from the global archive.",
            "Team synergy_flat is not included in the base Museum tier.",
        ],
    }


def simulate_collection_completion(
    artifact_pool: dict[str, dict],
    *,
    currency: str = "coins",
    trials: int = 20,
    seed: int = 2815,
) -> dict[str, Any]:
    """Estimate collection completion workload by rarity with live fragment costs.

    Each entry receives fragments as an independent Poisson process at its
    exact within-rarity item weight. The slowest entry determines completion.
    Rarity-tier pull counts are then estimated from the configured base tier
    probability. Pity, bundles, duplicates and Geodes are intentionally omitted.
    """
    currency_key = "shards" if str(currency).lower() in {"shards", "astral_shards"} else "coins"
    trial_count = max(1, min(100, int(trials)))
    eligible = _eligible_pool(artifact_pool)
    grouped: dict[str, list[tuple[str, int, float]]] = {tier: [] for tier in TIER_ORDER}
    for name, info in eligible.items():
        tier = str(info.get("rarity") or "Common")
        if tier not in grouped:
            tier = "Common"
        weight = _item_weight(info, currency_key)
        required = required_fragments_for_entry(name, info)
        grouped[tier].append((name, required, weight))

    config = PULL_CONFIG[currency_key]
    tier_weights = config["tier_weights"]
    total_tier_weight = sum(float(v) for v in tier_weights.values())
    rng = random.Random(int(seed) + (1 if currency_key == "shards" else 0))
    results: dict[str, Any] = {}
    total_required = 0
    for tier in TIER_ORDER:
        entries = grouped[tier]
        if not entries:
            continue
        total_required += sum(required for _, required, _ in entries)
        total_item_weight = sum(weight for _, _, weight in entries)
        tier_probability = float(tier_weights.get(tier, 0.0)) / total_tier_weight
        if tier_probability <= 0 or total_item_weight <= 0:
            continue
        hit_samples = []
        pull_samples = []
        for _ in range(trial_count):
            completion_hits = 0.0
            for _, required, weight in entries:
                probability = weight / total_item_weight
                # Sum of exponential waiting times is a Gamma arrival-time
                # approximation for this entry's required fragment count.
                completion_time = sum(rng.expovariate(probability) for _ in range(required))
                completion_hits = max(completion_hits, completion_time)
            hit_samples.append(completion_hits)
            pull_samples.append(completion_hits / tier_probability)
        results[tier] = {
            "entry_count": len(entries),
            "required_fragments": sum(required for _, required, _ in entries),
            "average_fragments_per_entry": round(
                sum(required for _, required, _ in entries) / len(entries), 2
            ),
            "max_fragments_for_one_entry": max(required for _, required, _ in entries),
            "estimated_rarity_hits_mean": round(statistics.fmean(hit_samples), 2),
            "estimated_total_pulls_p50": _percentile(pull_samples, 0.50),
            "estimated_total_pulls_p90": _percentile(pull_samples, 0.90),
        }
    return {
        "currency": currency_key,
        "trials": trial_count,
        "entry_count": len(eligible),
        "total_required_fragments": total_required,
        "by_rarity": results,
        "method": "Poissonized weighted coupon-collector approximation using live fragment costs and base rarity weights.",
        "limitations": [
            "Not a pity-aware or exact discrete pull simulation.",
            "Excludes 10x/50x bundle discounts, duplicate compensation, Geodes, events, buffs and existing inventory.",
            "The estimate describes a fresh full-collection run; already-owned entries are not subtracted.",
        ],
    }


def build_gameplay_balance_report(
    artifact_pool: dict[str, dict],
    *,
    trials: int = 20,
    seed: int = 2815,
) -> dict[str, Any]:
    eligible = _eligible_pool(artifact_pool)
    coin_collection = simulate_collection_completion(
        eligible, currency="coins", trials=trials, seed=seed
    )
    shard_collection = simulate_collection_completion(
        eligible, currency="shards", trials=trials, seed=seed
    )
    museum = build_museum_capacity_synergy_report(eligible)
    return {
        "pool_entries": len(eligible),
        "economy": build_economy_sources_sinks_report(),
        "excavation": build_excavation_scenario_report(),
        "museum": museum,
        "collection": {
            "total_required_fragments": coin_collection["total_required_fragments"],
            "coins": coin_collection,
            "shards": shard_collection,
        },
        "supply_crate_config": {
            currency: {
                "single_cost": int(config["single"]),
                "ten_pull_cost": int(config["ten"]),
                "fifty_pull_cost": int(config["fifty"]),
                "base_tier_weights": dict(config["tier_weights"]),
                "pity_caps": dict(config.get("pity_caps") or {}),
            }
            for currency, config in PULL_CONFIG.items()
        },
        "generated_method": "Read-only model generated from the post-registry artifact pool and live museum.config values.",
    }
