"""Offline quality metrics for ASTRAL ARCADE question generation.

Aggregate-only: no player identifiers or message content. Metrics never change
answers, scoring, rewards, or generation decisions.
"""
from __future__ import annotations
import math
import time
from collections import Counter
from typing import Iterable, Mapping

from museum.arcade_structural import structural_fingerprint

_ARCHETYPE_FAMILIES = {
    "causal_intervention": "causal_intervention",
    "origin_node_identification": "causal_topology",
    "minimum_cut": "network_optimization",
    "known_plaintext": "cryptanalysis",
    "caesar_only": "single_shift_decoding",
    "vigenere_only": "repeating_key_decoding",
    "classic_layers": "layered_cryptanalysis",
    "known_plaintext_crib": "known_plaintext",
    "integrity_checksum": "integrity_verification",
    "turn_order_carryover": "temporal_strategy",
    "source_reliability_filter": "evidence_provenance",
    "rail_fence": "cryptanalysis",
    "rail_fence_vigenere_caesar": "cryptanalysis",
    "rail_fence_transposition": "cryptanalysis",
    "dual_capacity_bus_isolation": "dual_capacity_constraints",
    "global_reactor_limit": "global_threshold_constraints",
    "dual_capacity_bus": "dual_capacity_constraints",
    "overload_scan": "threshold_detection",
    "safe_link_count": "safe_capacity_counting",
    "boundary_link_scan": "boundary_detection",
    "single_link_check": "single_threshold_check",
    "governing_limit": "binding_constraint_diagnosis",
    "phase_interference": "conditional_constraints",
    "response_exchange": "response_adaptation",
    "interrupt_energy_refund": "resource_management",
    "base_doctrine": "tactical_mapping",
    "direct_doctrine": "tactical_mapping",
    "encoded_doctrine": "codebreaking",
    "classic_layers": "layered_cryptanalysis",
    "vigenere": "cryptanalysis",
    "caesar": "cryptanalysis",
    "key_alignment": "key_alignment",
    "numeric_suffix": "numeric_reasoning",
    "verified_records_only": "evidence_provenance",
    "weighted_relay": "temporal_strategy",
    "relay_window": "temporal_strategy",
    "Fortress Counter": "defensive_timing",
    "Disruption Breach": "interrupt_timing",
    "Overload Reversal": "resource_conversion",
    "Precision Guard": "precision_control",
}

def cognitive_signature(encounter) -> str:
    """Return a composite reasoning profile, retaining interacting rule families.

    Older logic selected only the first matching rule. That hid secondary skills
    (for example Raid resource management behind response exchange) and made
    whole engines appear to have one cognitive family.
    """
    metadata = getattr(encounter, "metadata", {}) or {}
    tokens = set()
    archetype = str(metadata.get("reasoning_archetype") or "")
    if archetype:
        tokens.add(_ARCHETYPE_FAMILIES.get(archetype, archetype))
    for rule in metadata.get("rule_mix", ()):
        family = _ARCHETYPE_FAMILIES.get(str(rule))
        if family:
            tokens.add(family)
    variant = str(metadata.get("variant") or "")
    if variant:
        family = _ARCHETYPE_FAMILIES.get(variant, variant)
        tokens.add(family)
    doctrine = str(metadata.get("doctrine") or "")
    if doctrine:
        tokens.add(_ARCHETYPE_FAMILIES.get(doctrine, doctrine))
    if not tokens:
        mechanic = str(getattr(encounter, "mechanic", "unknown"))
        tokens.add(mechanic)
    return "+".join(sorted(tokens))

def cognitive_diversity_score(encounters: Iterable) -> dict:
    """Score composite-profile coverage, normalized entropy, and transitions.

    Coverage is normalized to a modest three-profile target rather than divided
    by encounter count; adding more seeds must not mechanically destroy a score.
    """
    items = list(encounters)
    if not items:
        return {"score": 0.0, "unique_families": 0, "family_count": 0,
                "encounter_count": 0, "coverage_score": 0.0, "entropy_score": 0.0,
                "transition_score": 0.0, "distribution": {}}
    signatures = [cognitive_signature(item) for item in items]
    counts = Counter(signatures)
    profile_count = len(counts)
    coverage = min(1.0, profile_count / 3.0)
    if profile_count <= 1:
        entropy_score = 0.0
    else:
        total = len(signatures)
        entropy = -sum((count / total) * math.log(count / total) for count in counts.values())
        entropy_score = entropy / math.log(profile_count)
    transitions = (
        sum(a != b for a, b in zip(signatures, signatures[1:])) / (len(signatures) - 1)
        if len(signatures) > 1 else 0.0
    )
    score = 100 * (0.45 * coverage + 0.35 * entropy_score + 0.20 * transitions)
    return {
        "score": round(score, 2),
        "unique_families": profile_count,
        "family_count": profile_count,
        "encounter_count": len(items),
        "coverage_score": round(coverage * 100, 2),
        "entropy_score": round(entropy_score * 100, 2),
        "transition_score": round(transitions * 100, 2),
        "distribution": dict(sorted(counts.items())),
    }

def estimate_cognitive_load(encounter) -> dict:
    """Estimate structural effort with engine-normalized, inspectable components.

    This remains a QA heuristic, not a claim about subjective human difficulty.
    The v1 formula over-weighted raw rule counts and saturated most tiers at 100.
    """
    metadata = getattr(encounter, "metadata", {}) or {}
    game = str(getattr(encounter, "game", ""))
    rules = set(str(item) for item in metadata.get("rule_mix", ()) if item)
    archetype = str(metadata.get("reasoning_archetype") or "")
    components = {}
    if game == "paradox":
        graph = metadata.get("graph") or {}
        edges = sum(len(values) for values in graph.values()) if isinstance(graph, dict) else 0
        nodes = len(graph) if isinstance(graph, dict) else 0
        steps = max(1, len(metadata.get("proof_path", ())) - 1,
                    len(metadata.get("intervention_affected", ())))
        branches = max(0, edges - max(0, nodes - 1))
        evidence = len(metadata.get("unverified_reports", ()))
        components = {"steps": steps, "branch_points": branches, "evidence_checks": evidence}
        raw = 12 + steps * 4 + branches * 1.5 + evidence * 3 + len(rules) * 2
    elif game == "fracture":
        links = len(metadata.get("loads", ())) or len(metadata.get("minimum_cut_network", ()))
        cut_size = len(metadata.get("minimum_cut_edges", ()))
        steps = max(1, links)
        dual_limit = int(str(metadata.get("variant") or "") == "dual_capacity_bus")
        phase_check = int(bool(metadata.get("phase_surcharge")))
        comparison_steps = dual_limit + phase_check
        components = {
            "links_to_audit": links,
            "cut_edges": cut_size,
            "active_capacity_limits": 1 + dual_limit,
            "phase_adjustments": phase_check,
        }
        raw = (
            10 + links * 3 + cut_size * 5 + len(rules) * 2
            + dual_limit * 7 + phase_check * 3
        )
    elif game == "cipher":
        rails = int(metadata.get("rail_fence_rails", 0) or 0)
        cipher_mode = str(metadata.get("cipher_mode") or "")
        layers = (
            1 if cipher_mode in {"caesar_only", "vigenere_only", "rail_fence_only"}
            else 2 + int(bool(rails))
        )
        key_length = int(metadata.get("key_length", len(str(metadata.get("key", ""))) or 1))
        alignment_step = int(bool(metadata.get("key_offset_inferred")))
        steps = layers + alignment_step
        proof_words = int(metadata.get("minimum_explanation_words", 0) or 0)
        proof_effort = min(15.0, proof_words * 0.25)
        components = {
            "cipher_layers": layers,
            "key_length": key_length,
            "alignment_step": alignment_step,
            "required_proof_words": proof_words,
            "proof_effort": round(proof_effort, 2),
        }
        method_disclosed = bool(metadata.get("method_disclosed"))
        key_disclosed = bool(metadata.get("key_disclosed"))
        fully_disclosed = method_disclosed and (key_length <= 1 or key_disclosed)
        if fully_disclosed:
            # Score what the prompt actually reveals, not its tier label.
            raw = 10 + layers * 6 + min(key_length, 6) * 0.5 + len(rules)
        else:
            raw = 10 + layers * 7 + min(key_length, 12) * 1.5 + steps * 2 + len(rules) * 1.5
        raw += proof_effort
    elif game == "raid":
        steps = int(metadata.get("turns", 3))
        solution = metadata.get("solution") or {}
        distinct_responses = len(set(str(value) for value in solution.values()))
        modifiers = sum(bool(metadata.get(key)) for key in (
            "response_override", "encoded_protocol", "carryover_rule",
        ))
        resource_rules = int(metadata.get("energy_rule") == "interrupt_refund")
        required_strikes = int(metadata.get("required_correct_strikes", 2))
        extra_strike_steps = max(0, required_strikes - 2)
        boss_hp = int(metadata.get("boss_hp", 0) or 0)
        player_hp = int(metadata.get("player_hp", 100) or 100)
        # Boss and party integrity are live combat constraints: higher
        # durability and lower party safety require tighter action sequencing.
        boss_pressure = max(0, boss_hp - 96) * 0.75
        survival_pressure = max(0, 100 - player_hp) * 0.75
        components = {
            "tactical_turns": steps,
            "distinct_responses": distinct_responses,
            "doctrine_modifiers": modifiers,
            "resource_rules": resource_rules,
            "required_correct_strikes": required_strikes,
            "boss_integrity_pressure": round(boss_pressure, 2),
            "party_integrity_pressure": round(survival_pressure, 2),
        }
        raw = (
            5 + steps * 3 + distinct_responses * 3 + modifiers * 4
            + resource_rules * 3 + extra_strike_steps * 7
            + boss_pressure + survival_pressure
        )
    else:
        steps = 1
        components = {"steps": steps}
        raw = 15
    score = min(100.0, max(0.0, float(raw)))
    return {
        "score": round(score, 2),
        "estimated_steps": int(steps),
        "rule_count": len(rules),
        "archetype": archetype or None,
        "components": components,
        "band": ("introductory" if score < 30 else "moderate" if score < 50
                 else "challenging" if score < 70 else "advanced"),
    }

def _candidate_effort_summary(samples: Iterable[Mapping]) -> dict:
    """Summarize deterministic candidate-generation work without retaining seed values."""
    rows = [row for row in samples if isinstance(row, Mapping)]
    totals = sorted(max(0, int(row.get("candidate_attempts", 0))) for row in rows)
    attempts = [
        max(0, int(value))
        for row in rows
        for value in row.get("attempts_per_encounter", ())
    ]
    if not totals:
        return {
            "session_count": 0, "mean_attempts_per_session": 0.0,
            "p50_attempts_per_session": 0, "p95_attempts_per_session": 0,
            "max_attempts_per_session": 0, "mean_attempts_per_encounter": 0.0,
        }

    def percentile(values: list[int], fraction: float) -> int:
        index = max(0, min(len(values) - 1, math.ceil(fraction * len(values)) - 1))
        return values[index]

    return {
        "session_count": len(totals),
        "mean_attempts_per_session": round(sum(totals) / len(totals), 2),
        "p50_attempts_per_session": percentile(totals, 0.50),
        "p95_attempts_per_session": percentile(totals, 0.95),
        "max_attempts_per_session": max(totals),
        "mean_attempts_per_encounter": round(sum(attempts) / len(attempts), 2) if attempts else 0.0,
    }


def _latency_summary(samples_ms: Iterable[float]) -> dict:
    """Summarize in-process session-build timings using nearest-rank percentiles."""
    values = sorted(max(0.0, float(value)) for value in samples_ms)
    if not values:
        return {
            "sample_count": 0, "mean_ms": 0.0, "p50_ms": 0.0,
            "p95_ms": 0.0, "min_ms": 0.0, "max_ms": 0.0,
        }

    def percentile(fraction: float) -> float:
        index = max(0, min(len(values) - 1, math.ceil(fraction * len(values)) - 1))
        return values[index]

    return {
        "sample_count": len(values),
        "mean_ms": round(sum(values) / len(values), 3),
        "p50_ms": round(percentile(0.50), 3),
        "p95_ms": round(percentile(0.95), 3),
        "min_ms": round(values[0], 3),
        "max_ms": round(values[-1], 3),
    }


def run_seed_sweep(
    game: str,
    difficulty: str,
    seeds: Iterable[str | int],
    _include_latency_samples: bool = False,
) -> dict:
    """Generate reproducible sessions and report repeats, diversity, and load."""
    from museum.arcade_session import build_session, question_fingerprint
    seed_values = list(seeds)
    sessions = []
    generation_latencies_ms = []
    generation_effort_samples = []
    for seed in seed_values:
        effort = {}
        started_ns = time.perf_counter_ns()
        session = build_session(game, difficulty, seed, generation_metrics=effort)
        generation_latencies_ms.append((time.perf_counter_ns() - started_ns) / 1_000_000)
        generation_effort_samples.append(effort)
        sessions.append(session)
    encounters = [item for session in sessions for item in session.encounters]
    signatures = Counter(cognitive_signature(item) for item in encounters)
    fingerprints = [question_fingerprint(item) for item in encounters]
    structural_fingerprints = [structural_fingerprint(item) for item in encounters]
    structural_counts = Counter(structural_fingerprints)
    # Keep session-local repetition separate from cross-session generator
    # concentration. The latter measures pool breadth; the former measures
    # whether a single player sees the same structure repeatedly in one run.
    session_structural_profiles = [
        [structural_fingerprint(item) for item in session.encounters]
        for session in sessions
    ]
    session_cognitive_profiles = [
        [cognitive_signature(item) for item in session.encounters]
        for session in sessions
    ]
    session_cognitive_unique = [len(set(profiles)) for profiles in session_cognitive_profiles]
    within_session_cognitive_repeats = sum(
        len(profiles) - len(set(profiles))
        for profiles in session_cognitive_profiles
    )
    within_session_repeats = sum(
        len(profiles) - len(set(profiles))
        for profiles in session_structural_profiles
    )
    within_session_unique_total = sum(
        len(set(profiles)) for profiles in session_structural_profiles
    )
    loads = [estimate_cognitive_load(item) for item in encounters]
    diversity = cognitive_diversity_score(encounters)
    report = {
        "game": str(game), "difficulty": str(difficulty),
        "seeds_checked": len(seed_values), "encounters_checked": len(encounters),
        "unique_question_fingerprints": len(set(fingerprints)),
        "duplicate_question_count": len(fingerprints) - len(set(fingerprints)),
        "unique_structural_fingerprints": len(structural_counts),
        "structural_repeat_count": len(structural_fingerprints) - len(structural_counts),
        "structural_repeat_rate": round((len(structural_fingerprints) - len(structural_counts)) / len(structural_fingerprints), 6) if structural_fingerprints else 0.0,
        "structural_profile_distribution": dict(sorted(structural_counts.items())),
        "within_session_structural_repeat_count": within_session_repeats,
        "within_session_structural_repeat_rate": round(
            within_session_repeats / len(encounters), 6
        ) if encounters else 0.0,
        "within_session_unique_structures": within_session_unique_total,
        "mean_unique_structures_per_session": round(
            within_session_unique_total / len(sessions), 3
        ) if sessions else 0.0,
        "within_session_cognitive_repeat_count": within_session_cognitive_repeats,
        "mean_unique_cognitive_profiles_per_session": round(
            sum(session_cognitive_unique) / len(session_cognitive_unique), 3
        ) if session_cognitive_unique else 0.0,
        "min_unique_cognitive_profiles_per_session": min(session_cognitive_unique, default=0),
        "max_unique_cognitive_profiles_per_session": max(session_cognitive_unique, default=0),
        "cognitive_diversity": diversity,
        "archetype_distribution": dict(sorted(signatures.items())),
        "load_distribution": {band: sum(item["band"] == band for item in loads)
                              for band in ("introductory", "moderate", "challenging", "advanced")},
        "mean_load_score": round(sum(item["score"] for item in loads) / len(loads), 2) if loads else 0.0,
        "max_load_score": max((item["score"] for item in loads), default=0.0),
        "generation_latency_ms": _latency_summary(generation_latencies_ms),
        "candidate_generation_effort": _candidate_effort_summary(generation_effort_samples),
    }
    if _include_latency_samples:
        report["_generation_latency_samples_ms"] = generation_latencies_ms
        report["_candidate_generation_effort_samples"] = generation_effort_samples
    return report

def aggregate_player_analytics(session_summaries: Iterable[Mapping]) -> dict:
    """Aggregate summaries without retaining player-level identity."""
    rows = [row for row in session_summaries if isinstance(row, Mapping)]
    total = len(rows)
    completed = sum(bool(row.get("finished")) for row in rows)
    attempts = sum(max(0, int(row.get("attempts", 0))) for row in rows)
    correct = sum(max(0, int(row.get("correct_answers", 0))) for row in rows)
    wrong = sum(max(0, int(row.get("wrong_answers", 0))) for row in rows)
    hints = sum(max(0, int(row.get("hints_used", 0))) for row in rows)
    encounters = sum(max(0, int(row.get("encounters_total", 0))) for row in rows)
    first_try = sum(max(0, int(row.get("first_try_solves", 0))) for row in rows)
    return {"sessions": total, "completion_rate": round(completed / total, 4) if total else 0.0,
            "answer_accuracy": round(correct / attempts, 4) if attempts else 0.0,
            "retry_rate": round(wrong / attempts, 4) if attempts else 0.0,
            "hint_rate": round(hints / encounters, 4) if encounters else 0.0,
            "first_try_solve_rate": round(first_try / encounters, 4) if encounters else 0.0,
            "encounters": encounters, "attempts": attempts, "hints_used": hints}


def run_calibration_matrix(
    games: Iterable[str] = ("paradox", "fracture", "cipher", "raid"),
    difficulties: Iterable[str] = ("initiate", "adept", "expert", "master", "nightmare", "impossible"),
    seeds: Iterable[str | int] = range(64),
) -> dict:
    """Run a deterministic engine × tier × seed matrix for offline QA.

    The result is aggregate-only. It deliberately reports duplicate rates and
    family/load distributions instead of failing on a threshold that has not
    yet been validated against human playtests.
    """
    game_values = tuple(str(value) for value in games)
    tier_values = tuple(str(value) for value in difficulties)
    seed_values = tuple(seeds)
    reports = [
        run_seed_sweep(game, tier, seed_values, _include_latency_samples=True)
        for game in game_values
        for tier in tier_values
    ]
    generation_latency_samples = []
    generation_effort_samples = []
    for report in reports:
        generation_latency_samples.extend(report.pop("_generation_latency_samples_ms", ()))
        generation_effort_samples.extend(report.pop("_candidate_generation_effort_samples", ()))
    encounters = sum(item["encounters_checked"] for item in reports)
    duplicates = sum(item["duplicate_question_count"] for item in reports)
    total_families = Counter()
    total_loads = Counter()
    total_structural_profiles = Counter()
    within_cell_structural_repeats = 0
    within_cell_structural_unique = 0
    within_session_structural_repeats = 0
    within_session_structural_unique = 0
    for report in reports:
        total_families.update(report["archetype_distribution"])
        total_loads.update(report["load_distribution"])
        total_structural_profiles.update(report["structural_profile_distribution"])
        within_cell_structural_repeats += report["structural_repeat_count"]
        within_cell_structural_unique += report["unique_structural_fingerprints"]
        within_session_structural_repeats += report["within_session_structural_repeat_count"]
        within_session_structural_unique += report["within_session_unique_structures"]
    cross_cell_structural_overlap = max(
        0, within_cell_structural_unique - len(total_structural_profiles)
    )
    return {
        "engines": list(game_values),
        "difficulties": list(tier_values),
        "seeds_per_cell": len(seed_values),
        "matrix_cells": len(reports),
        "encounters_checked": encounters,
        "generation_latency_ms": _latency_summary(generation_latency_samples),
        "candidate_generation_effort": _candidate_effort_summary(generation_effort_samples),
        "unique_question_fingerprints": encounters - duplicates,
        "duplicate_question_count": duplicates,
        "duplicate_rate": round(duplicates / encounters, 6) if encounters else 0.0,
        # Repeats are counted within each engine × difficulty cell. A profile
        # shared across different tiers is reported separately, not mislabeled
        # as a repeated encounter within one calibration cohort.
        "unique_structural_fingerprints": within_cell_structural_unique,
        "structural_repeat_count": within_cell_structural_repeats,
        "structural_repeat_rate": round(within_cell_structural_repeats / encounters, 6) if encounters else 0.0,
        "unique_structural_profiles_across_matrix": len(total_structural_profiles),
        "cross_cell_structural_overlap_count": cross_cell_structural_overlap,
        "structural_profile_distribution": dict(sorted(total_structural_profiles.items())),
        "within_session_structural_repeat_count": within_session_structural_repeats,
        "within_session_structural_repeat_rate": round(
            within_session_structural_repeats / encounters, 6
        ) if encounters else 0.0,
        "within_session_unique_structures": within_session_structural_unique,
        "mean_unique_structures_per_session": round(
            within_session_structural_unique / (len(reports) * len(seed_values)), 3
        ) if reports and seed_values else 0.0,
        "family_distribution": dict(sorted(total_families.items())),
        "load_distribution": {
            band: total_loads[band]
            for band in ("introductory", "moderate", "challenging", "advanced")
        },
        "cells": reports,
    }
