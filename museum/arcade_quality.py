"""Offline quality metrics for ASTRAL ARCADE question generation.

Aggregate-only: no player identifiers or message content. Metrics never change
answers, scoring, rewards, or generation decisions.
"""
from __future__ import annotations
import math
from collections import Counter
from typing import Iterable, Mapping

_ARCHETYPE_FAMILIES = {
    "causal_intervention": "causal_intervention",
    "minimum_cut": "network_optimization",
    "known_plaintext": "cryptanalysis",
    "turn_order_carryover": "temporal_strategy",
    "source_reliability_filter": "evidence_provenance",
    "rail_fence": "cryptanalysis",
    "rail_fence_vigenere_caesar": "cryptanalysis",
    "dual_capacity_bus_isolation": "constraint_isolation",
    "global_reactor_limit": "constraint_isolation",
    "dual_capacity_bus": "constraint_isolation",
    "response_exchange": "temporal_strategy",
    "interrupt_energy_refund": "resource_management",
    "base_doctrine": "tactical_mapping",
    "direct_doctrine": "tactical_mapping",
    "encoded_doctrine": "codebreaking",
    "classic_layers": "cryptanalysis",
}

def cognitive_signature(encounter) -> str:
    """Return the authored reasoning family for an encounter."""
    metadata = getattr(encounter, "metadata", {}) or {}
    archetype = str(metadata.get("reasoning_archetype") or "")
    if archetype:
        return _ARCHETYPE_FAMILIES.get(archetype, archetype)
    for rule in metadata.get("rule_mix", ()):
        if str(rule) in _ARCHETYPE_FAMILIES:
            return _ARCHETYPE_FAMILIES[str(rule)]
    variant = str(metadata.get("variant") or "")
    if variant:
        return _ARCHETYPE_FAMILIES.get(variant, variant)
    return str(getattr(encounter, "mechanic", "unknown"))

def cognitive_diversity_score(encounters: Iterable) -> dict:
    """Score family coverage, normalized entropy, and adjacent transitions."""
    items = list(encounters)
    if not items:
        return {"score": 0.0, "unique_families": 0, "family_count": 0,
                "entropy_score": 0.0, "transition_score": 0.0, "distribution": {}}
    signatures = [cognitive_signature(item) for item in items]
    counts = Counter(signatures)
    family_count = len(counts)
    coverage = family_count / len(items)
    if family_count <= 1:
        entropy_score = 0.0
    else:
        total = len(signatures)
        entropy = -sum((count / total) * math.log(count / total) for count in counts.values())
        entropy_score = entropy / math.log(family_count)
    transitions = (sum(a != b for a, b in zip(signatures, signatures[1:])) / (len(signatures) - 1)
                   if len(signatures) > 1 else 0.0)
    score = 100 * (0.45 * coverage + 0.35 * entropy_score + 0.20 * transitions)
    return {"score": round(score, 2), "unique_families": family_count,
            "family_count": len(items), "entropy_score": round(entropy_score * 100, 2),
            "transition_score": round(transitions * 100, 2),
            "distribution": dict(sorted(counts.items()))}

def estimate_cognitive_load(encounter) -> dict:
    """Estimate structural effort from solver-visible problem properties."""
    metadata = getattr(encounter, "metadata", {}) or {}
    game = str(getattr(encounter, "game", ""))
    rules = set(str(item) for item in metadata.get("rule_mix", ()) if item)
    archetype = str(metadata.get("reasoning_archetype") or "")
    if game == "paradox":
        graph = metadata.get("graph") or {}
        edges = sum(len(values) for values in graph.values()) if isinstance(graph, dict) else 0
        nodes = len(graph) if isinstance(graph, dict) else 0
        steps = max(1, len(metadata.get("proof_path", ())) - 1,
                    len(metadata.get("intervention_affected", ())))
        branches = max(0, edges - max(0, nodes - 1))
        operations = steps + math.ceil(branches / 2) + len(metadata.get("unverified_reports", ()))
    elif game == "fracture":
        links = len(metadata.get("loads", ())) or len(metadata.get("minimum_cut_network", ()))
        steps = max(1, links)
        operations = steps + len(metadata.get("minimum_cut_edges", ())) * 2
    elif game == "cipher":
        layers = 2 + int(bool(metadata.get("rail_fence_rails")))
        key_length = int(metadata.get("key_length", len(str(metadata.get("key", ""))) or 1))
        steps = layers + int("key_offset" in metadata)
        operations = steps + math.ceil(key_length / 3)
    elif game == "raid":
        steps = int(metadata.get("turns", 3))
        operations = steps * 2 + len(rules)
    else:
        steps, operations = 1, 1
    complexity = operations + len(rules) * 1.5 + (2 if archetype else 0)
    score = min(100.0, max(0.0, 12.0 + complexity * 5.5))
    return {"score": round(score, 2), "estimated_steps": int(steps),
            "rule_count": len(rules), "archetype": archetype or None,
            "band": ("introductory" if score < 30 else "moderate" if score < 50
                     else "challenging" if score < 70 else "advanced")}

def run_seed_sweep(game: str, difficulty: str, seeds: Iterable[str | int]) -> dict:
    """Generate reproducible sessions and report repeats, diversity, and load."""
    from museum.arcade_session import build_session, question_fingerprint
    seed_values = list(seeds)
    sessions = [build_session(game, difficulty, seed) for seed in seed_values]
    encounters = [item for session in sessions for item in session.encounters]
    signatures = Counter(cognitive_signature(item) for item in encounters)
    fingerprints = [question_fingerprint(item) for item in encounters]
    loads = [estimate_cognitive_load(item) for item in encounters]
    diversity = cognitive_diversity_score(encounters)
    return {
        "game": str(game), "difficulty": str(difficulty),
        "seeds_checked": len(seed_values), "encounters_checked": len(encounters),
        "unique_question_fingerprints": len(set(fingerprints)),
        "duplicate_question_count": len(fingerprints) - len(set(fingerprints)),
        "cognitive_diversity": diversity,
        "archetype_distribution": dict(sorted(signatures.items())),
        "load_distribution": {band: sum(item["band"] == band for item in loads)
                              for band in ("introductory", "moderate", "challenging", "advanced")},
        "mean_load_score": round(sum(item["score"] for item in loads) / len(loads), 2) if loads else 0.0,
        "max_load_score": max((item["score"] for item in loads), default=0.0),
    }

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
        run_seed_sweep(game, tier, seed_values)
        for game in game_values
        for tier in tier_values
    ]
    encounters = sum(item["encounters_checked"] for item in reports)
    duplicates = sum(item["duplicate_question_count"] for item in reports)
    total_families = Counter()
    total_loads = Counter()
    for report in reports:
        total_families.update(report["archetype_distribution"])
        total_loads.update(report["load_distribution"])
    return {
        "engines": list(game_values),
        "difficulties": list(tier_values),
        "seeds_per_cell": len(seed_values),
        "matrix_cells": len(reports),
        "encounters_checked": encounters,
        "unique_question_fingerprints": encounters - duplicates,
        "duplicate_question_count": duplicates,
        "duplicate_rate": round(duplicates / encounters, 6) if encounters else 0.0,
        "family_distribution": dict(sorted(total_families.items())),
        "load_distribution": {
            band: total_loads[band]
            for band in ("introductory", "moderate", "challenging", "advanced")
        },
        "cells": reports,
    }
