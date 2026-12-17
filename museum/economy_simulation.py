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
        weight = 1.25 if currency == "shards" and (is_character or is_armament) else 1.0
        summary[tier]["count"] += 1
        summary[tier]["weight"] += weight
    return summary


def target_share_from_pool(
    artifact_pool: dict[str, dict],
    target_name: str,
    currency: str = "coins",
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
    summary = supply_pool_summary(artifact_pool, currency)
    total_weight = float(summary[tier]["weight"])
    if total_weight <= 0:
        raise ValueError("target rarity has no eligible Supply Crate entries")
    currency = "shards" if str(currency).lower() in {"shards", "astral_shards"} else "coins"
    target_weight = 1.25 if currency == "shards" and (is_character or is_armament) else 1.0
    return target_weight / total_weight
