"""Deterministic-seed Monte Carlo tools for balancing Supply Crate progression.

This module is intentionally not used by live pull commands. It mirrors the
production pity rules so balance proposals can be evaluated before changing
player-facing costs or drop rates. Target selection is represented by the
fraction of a rarity pool occupied by the desired entry.
"""
from __future__ import annotations

import random
import statistics
from typing import Any

from museum import pity


def simulate_target_completion(
    *,
    tier_weights: dict[str, float],
    target_tier: str,
    target_share: float,
    fragments_required: int,
    currency: str = "coins",
    luck_mult: float = 1.0,
    pity_caps: dict[str, int] | None = None,
    soft_pity: dict[str, Any] | None = None,
    trials: int = 2_000,
    seed: int = 2815,
) -> dict[str, float | int]:
    """Estimate pulls needed to collect enough fragments for one target entry.

    Assumptions: every pull chooses one item; entries within the target rarity
    pool are sampled with the supplied target_share; each target hit adds one
    fragment. The caller should derive target_share from the real live pool
    (including production character/armament weighting where applicable).

    The function uses the same tier weighting, hard-pity, Coin Epic-pity and
    Astral Shard soft-pity helpers as production. It does not model Coin
    duplicate compensation, Geodes, AP exchanges, events, or inventory state.
    """
    if target_tier not in pity.TIER_ORDER:
        raise ValueError("target_tier must be a known rarity")
    if not 0.0 < float(target_share) <= 1.0:
        raise ValueError("target_share must be in (0, 1]")
    if int(fragments_required) < 1:
        raise ValueError("fragments_required must be positive")
    if int(trials) < 1:
        raise ValueError("trials must be positive")
    currency = "shards" if str(currency).lower() in {"shards", "astral_shards"} else "coins"
    caps = pity.clean_caps(pity_caps)
    soft = pity.clean_soft(soft_pity, caps) if currency == "shards" else None
    target_index = pity.TIER_ORDER.index(target_tier)
    rng = random.Random(seed)
    pull_totals: list[int] = []
    observed_tiers = {tier: 0 for tier in pity.TIER_ORDER}
    max_pulls = max(10_000, int(fragments_required) * 100_000)

    for _ in range(int(trials)):
        counters = {tier: 0 for tier in caps}
        fragments = 0
        pulls = 0
        while fragments < int(fragments_required):
            pulls += 1
            if pulls > max_pulls:
                raise RuntimeError("simulation exceeded safety pull limit")

            min_tier = pity.step(counters, caps)
            if soft:
                soft_base = pity.adjusted_tier_probabilities(
                    tier_weights, luck_mult
                ).get(soft["tier"], 0.0)
                if rng.random() < pity.soft_force_chance(
                    counters, soft, soft_base
                ):
                    if pity.TIER_ORDER.index(soft["tier"]) > pity.TIER_ORDER.index(min_tier):
                        min_tier = soft["tier"]

            roll_min, roll_max = pity.roll_bounds(min_tier, currency)
            probabilities = pity.adjusted_tier_probabilities(
                tier_weights, luck_mult, min_tier=roll_min, max_tier=roll_max
            )
            tiers = list(probabilities)
            tier = rng.choices(
                tiers, weights=[probabilities[item] for item in tiers], k=1
            )[0]
            observed_tiers[tier] += 1
            pity.resolve(counters, caps, tier)

            if pity.TIER_ORDER.index(tier) == target_index and rng.random() < target_share:
                fragments += 1

        pull_totals.append(pulls)

    ordered = sorted(pull_totals)
    p50 = ordered[int((len(ordered) - 1) * 0.50)]
    p90 = ordered[int((len(ordered) - 1) * 0.90)]
    total_pulls = sum(pull_totals)
    mean_pulls = statistics.fmean(pull_totals)
    return {
        "trials": int(trials),
        "mean_pulls": round(mean_pulls, 2),
        "median_pulls": p50,
        "p90_pulls": p90,
        "mean_coins_cost": round(mean_pulls * 500, 2)
        if currency == "coins" else 0,
        "mean_shards_cost": round(mean_pulls * 6, 2)
        if currency == "shards" else 0,
        "observed_target_tier_rate": round(
            observed_tiers[target_tier] / total_pulls, 6
        ),
    }


def supply_pool_summary(
    artifact_pool: dict[str, dict],
    currency: str = "coins",
    *,
    character_boost: float = 1.25,
    armament_boost: float = 1.25,
) -> dict[str, dict[str, float | int]]:
    """Summarize the exact eligible item pools and weights used by live pulls.

    Eligibility mirrors MuseumCog._refresh_tier_cache. Astral Shards apply the
    same 1.25 item weight to Characters and Armaments; ASTRIX Curios retain
    weight 1.0. Coins sample every eligible item uniformly within its rarity.
    """
    currency = "shards" if str(currency).lower() in {"shards", "astral_shards"} else "coins"
    armament_sections = {
        "armaments", "weapons", "light cones", "lightcones",
        "w-engines", "wengines", "signature", "signatures",
    }
    summary = {
        tier: {"count": 0, "weight": 0.0}
        for tier in pity.TIER_ORDER
    }
    for info in (artifact_pool or {}).values():
        if not isinstance(info, dict):
            continue
        section = str(info.get("section") or "").strip().lower()
        game = str(info.get("game") or "").strip().upper()
        is_character = section in {"character", "characters"}
        is_armament = section in armament_sections
        is_astrix_curio = (
            game == "ASTRIX"
            and section in {"curio", "curios"}
            and str(info.get("id") or "").startswith("CUR-")
        )
        if not (is_character or is_armament or is_astrix_curio):
            continue
        tier = info.get("rarity", "Common")
        if tier not in summary:
            tier = "Common"
        weight = (
            float(character_boost) if is_character else
            (float(armament_boost) if is_armament else 1.0)
        ) if currency == "shards" else 1.0
        summary[tier]["count"] += 1
        summary[tier]["weight"] += weight
    return summary


def target_share_from_pool(
    artifact_pool: dict[str, dict],
    target_name: str,
    currency: str = "coins",
    *,
    character_boost: float = 1.25,
    armament_boost: float = 1.25,
) -> float:
    """Return a target entry's exact within-rarity selection probability."""
    if target_name not in (artifact_pool or {}):
        raise ValueError("target entry is not present in the live artifact pool")
    target = artifact_pool[target_name]
    if not isinstance(target, dict):
        raise ValueError("target entry has no valid pool metadata")
    section = str(target.get("section") or "").strip().lower()
    game = str(target.get("game") or "").strip().upper()
    armament_sections = {
        "armaments", "weapons", "light cones", "lightcones",
        "w-engines", "wengines", "signature", "signatures",
    }
    is_character = section in {"character", "characters"}
    is_armament = section in armament_sections
    is_astrix_curio = (
        game == "ASTRIX"
        and section in {"curio", "curios"}
        and str(target.get("id") or "").startswith("CUR-")
    )
    if not (is_character or is_armament or is_astrix_curio):
        raise ValueError("target entry is excluded from the live Supply Crate pool")
    tier = target.get("rarity", "Common")
    if tier not in pity.TIER_ORDER:
        tier = "Common"
    summary = supply_pool_summary(
        artifact_pool,
        currency,
        character_boost=character_boost,
        armament_boost=armament_boost,
    )
    total_weight = float(summary[tier]["weight"])
    if total_weight <= 0:
        raise ValueError("target rarity has no eligible Supply Crate entries")
    currency = "shards" if str(currency).lower() in {"shards", "astral_shards"} else "coins"
    target_weight = (
        float(character_boost) if is_character else
        (float(armament_boost) if is_armament else 1.0)
    ) if currency == "shards" else 1.0
    return target_weight / total_weight


def build_worst_case_pool_report(
    artifact_pool: dict[str, dict],
    fragment_requirements: dict[str, int],
    *,
    tier_weights_by_currency: dict[str, dict[str, float]],
    pity_caps: dict[str, int] | None = None,
    soft_pity: dict[str, Any] | None = None,
    trials: int = 500,
    seed: int = 2815,
    character_boost: float = 1.25,
    armament_boost: float = 1.25,
) -> dict[str, dict[str, Any]]:
    """Simulate the hardest-to-restore eligible target in each rarity/currency.

    The selected target maximizes fragments_required / target_share, so this
    is a conservative representative, not an average-player forecast. Costs
    use single-pull equivalents (500 Coins or 6 Shards per pull); discounted
    10x/50x bundles, duplicates, Geodes, AP exchanges, events and inventory
    are intentionally excluded.
    """
    if int(trials) < 1:
        raise ValueError("trials must be positive")
    eligible: dict[str, dict] = {}
    armament_sections = {
        "armaments", "weapons", "light cones", "lightcones",
        "w-engines", "wengines", "signature", "signatures",
    }
    for name, info in (artifact_pool or {}).items():
        if not isinstance(info, dict):
            continue
        section = str(info.get("section") or "").strip().lower()
        game = str(info.get("game") or "").strip().upper()
        is_character = section in {"character", "characters"}
        is_armament = section in armament_sections
        is_curio = (
            game == "ASTRIX"
            and section in {"curio", "curios"}
            and str(info.get("id") or "").startswith("CUR-")
        )
        if (is_character or is_armament or is_curio) and name in fragment_requirements:
            eligible[name] = info

    report: dict[str, dict[str, Any]] = {}
    currencies = ("coins", "shards")
    for currency_index, currency in enumerate(currencies):
        weights = tier_weights_by_currency[currency]
        pool_summary = supply_pool_summary(
            eligible,
            currency,
            character_boost=character_boost,
            armament_boost=armament_boost,
        )
        for tier in pity.TIER_ORDER:
            candidates = []
            for name, info in eligible.items():
                item_tier = info.get("rarity", "Common")
                if item_tier not in pity.TIER_ORDER:
                    item_tier = "Common"
                if item_tier != tier:
                    continue
                required = int(fragment_requirements[name])
                if required < 1:
                    raise ValueError("fragment requirements must be positive")
                share = target_share_from_pool(
                    eligible,
                    name,
                    currency,
                    character_boost=character_boost,
                    armament_boost=armament_boost,
                )
                candidates.append((required / share, name, required, share))
            if not candidates:
                continue
            _, target_name, required, share = min(candidates, key=lambda row: (-row[0], row[1]))
            simulation = simulate_target_completion(
                tier_weights=weights,
                target_tier=tier,
                target_share=share,
                fragments_required=required,
                currency=currency,
                pity_caps=pity_caps,
                soft_pity=soft_pity if currency == "shards" else None,
                trials=trials,
                seed=int(seed) + currency_index * 1009 + pity.TIER_ORDER.index(tier),
            )
            report[f"{currency}:{tier}"] = {
                "eligible_count": int(pool_summary[tier]["count"]),
                "target": target_name,
                "fragments_required": required,
                "target_share": round(share, 8),
                "target_odds_percent": round(share * 100, 5),
                **simulation,
            }
    return report


def build_live_supply_crate_balance_report(
    artifact_pool: dict[str, dict],
    *,
    trials: int = 2_000,
    seed: int = 2815,
) -> dict[str, dict[str, Any]]:
    """Build a full report from the same catalog and pull configuration as live ASTRIX.

    Fragment requirements come from museum.catalog.required_fragments_for_entry;
    tier weights, pity caps and soft pity come from museum.config.PULL_CONFIG.
    The caller should pass the post-registry MuseumGame.artifact_pool so the
    ASTRIX Curio archive and preloaded roster match production eligibility.
    """
    from museum.catalog import required_fragments_for_entry
    from museum.config import PULL_CONFIG

    fragment_requirements = {}
    for name, info in (artifact_pool or {}).items():
        if not isinstance(info, dict):
            continue
        section = str(info.get("section") or "").strip().lower()
        game = str(info.get("game") or "").strip().upper()
        is_character = section in {"character", "characters"}
        is_armament = section in {
            "armaments", "weapons", "light cones", "lightcones",
            "w-engines", "wengines", "signature", "signatures",
        }
        is_astrix_curio = (
            game == "ASTRIX"
            and section in {"curio", "curios"}
            and str(info.get("id") or "").startswith("CUR-")
        )
        if is_character or is_armament or is_astrix_curio:
            fragment_requirements[name] = required_fragments_for_entry(name, info)

    coins = PULL_CONFIG["coins"]
    shards = PULL_CONFIG["shards"]
    return build_worst_case_pool_report(
        artifact_pool,
        fragment_requirements,
        tier_weights_by_currency={
            "coins": coins["tier_weights"],
            "shards": shards["tier_weights"],
        },
        pity_caps=coins.get("pity_caps"),
        soft_pity=shards.get("soft_pity"),
        character_boost=float(shards.get("character_boost", 1.25)),
        armament_boost=float(shards.get("armament_boost", 1.25)),
        trials=trials,
        seed=seed,
    )
