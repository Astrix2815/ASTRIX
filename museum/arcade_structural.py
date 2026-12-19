"""Data-agnostic structural fingerprints for ASTRAL ARCADE encounters.

These fingerprints are conservative similarity buckets for offline QA and
anti-repeat analysis. They are not proofs of graph isomorphism or puzzle
equivalence, and must never affect answer validation or scoring.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from functools import lru_cache


def _digest(payload: dict) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:20]


@lru_cache(maxsize=512)
def _initial_graph_color(in_degree: int, out_degree: int) -> str:
    """Cache the stable first-round Weisfeiler-Lehman node color."""
    return _digest({"in": int(in_degree), "out": int(out_degree)})


@lru_cache(maxsize=16384)
def _refined_graph_color(
    self_color: str,
    parent_colors: tuple[str, ...],
    child_colors: tuple[str, ...],
) -> str:
    """Cache a pure WL refinement keyed by the three color neighborhoods."""
    return _digest({
        "self": self_color,
        "parents": parent_colors,
        "children": child_colors,
    })


def _graph_shape(graph) -> dict:
    """Return a label-independent Weisfeiler-Lehman-style DAG shape summary."""
    if not isinstance(graph, dict) or not graph:
        return {"nodes": 0, "edges": 0, "in_degrees": [], "out_degrees": [], "wl": []}
    nodes = list(graph)
    adjacency = {node: set(graph.get(node, ())) for node in nodes}
    # Include referenced targets even if malformed/omitted as explicit keys.
    for targets in tuple(adjacency.values()):
        for target in targets:
            adjacency.setdefault(target, set())
    incoming = {node: set() for node in adjacency}
    for source, targets in adjacency.items():
        for target in targets:
            incoming[target].add(source)
    colors = {
        node: _initial_graph_color(len(incoming[node]), len(adjacency[node]))
        for node in adjacency
    }
    rounds = min(6, max(1, len(adjacency)))
    for _ in range(rounds):
        refined = {}
        for node in adjacency:
            refined[node] = _refined_graph_color(
                colors[node],
                tuple(sorted(colors[parent] for parent in incoming[node])),
                tuple(sorted(colors[child] for child in adjacency[node])),
            )
        if refined == colors:
            break
        colors = refined
    return {
        "nodes": len(adjacency),
        "edges": sum(len(targets) for targets in adjacency.values()),
        "in_degrees": sorted(len(values) for values in incoming.values()),
        "out_degrees": sorted(len(values) for values in adjacency.values()),
        "wl": sorted(Counter(colors.values()).items()),
    }


def _fracture_shape(metadata: dict) -> dict:
    loads = [int(value) for value in metadata.get("loads", ())]
    caps = [int(value) for value in metadata.get("bus_caps", ())]
    effective = [int(value) for value in metadata.get("effective_loads", loads)]
    count = max(len(loads), len(caps), len(effective))
    if not count:
        return {"links": 0}
    # Preserve the relation of each link to its limits, not the raw values.
    rows = []
    for index in range(count):
        load = effective[index] if index < len(effective) else 0
        cap = caps[index] if index < len(caps) else 0
        reactor = int(metadata.get("capacity", 0) or 0)
        governing = min(cap, reactor) if cap and reactor else max(cap, reactor)
        relation = "over" if governing and load > governing else "equal" if governing and load == governing else "under"
        local_vs_global = "local" if cap and reactor and cap < reactor else "global" if cap and reactor and cap > reactor else "tied"
        rows.append((relation, local_vs_global))
    return {
        "links": count,
        "variant": str(metadata.get("variant") or "unknown"),
        "task_form": str(metadata.get("task_form") or "dual_limit_audit"),
        "phase_rule": bool(metadata.get("phase_surcharge")),
        "phase_matches": sum(
            1 for phase in metadata.get("phases", ())
            if phase and phase == metadata.get("active_phase")
        ),
        "link_relations": sorted(rows),
        # Keep position-sensitive topology separately: two puzzles with the
        # same multiset of safe/equal/overloaded links can still present a
        # different scan pattern to the player.
        "link_relations_by_position": rows,
        "overload_positions": [
            index for index, (relation, _) in enumerate(rows) if relation == "over"
        ],
        "overload_count": sum(1 for relation, _ in rows if relation == "over"),
        "overload_source": str(metadata.get("overload_source") or "unspecified"),
        "probe_status": str(metadata.get("probe_status") or "none"),
        "probe_position": int(metadata.get("probe_index", -1) if metadata.get("probe_index") is not None else -1),
        "local_limit_count": sum(1 for cap in caps if reactor and cap < reactor),
        "reasoning_archetype": str(metadata.get("reasoning_archetype") or "dual_limit_audit"),
        "minimum_cut": bool(metadata.get("minimum_cut_network")),
        "minimum_cut_network": _minimum_cut_topology(metadata),
    }


def _minimum_cut_topology(metadata: dict) -> dict:
    """Describe a min-cut network without retaining node labels or cost values."""
    network = metadata.get("minimum_cut_network") or ()
    adjacency = {}
    for edge in network:
        if not isinstance(edge, dict):
            continue
        source = str(edge.get("source") or "")
        target = str(edge.get("target") or "")
        if source and target:
            adjacency.setdefault(source, []).append(target)
            adjacency.setdefault(target, [])
    if not adjacency:
        return {"nodes": 0, "edges": 0, "cut_size": 0}
    shape = _graph_shape(adjacency)
    shape["cut_size"] = len(metadata.get("minimum_cut_edges") or ())
    return shape


def _cipher_shape(metadata: dict) -> dict:
    mode = str(metadata.get("cipher_mode") or metadata.get("variant") or "layered")
    rails = int(metadata.get("rail_fence_rails") or 0)
    key_length = int(metadata.get("key_length") or len(str(metadata.get("key") or "")))
    return {
        "mode": mode,
        "reasoning_archetype": str(metadata.get("reasoning_archetype") or "layered_decoding"),
        "known_plaintext_crib": bool(metadata.get("known_plaintext_crib")),
        "integrity_checksum": metadata.get("integrity_checksum") is not None,
        "layers": [
            name for name, active in (
                ("rail_fence", rails > 0),
                ("vigenere", mode not in {"caesar_only"}),
                ("caesar", mode not in {"vigenere_only"}),
            ) if active
        ],
        "key_length_band": "none" if key_length == 0 else "short" if key_length <= 4 else "medium" if key_length <= 7 else "long",
        "key_alignment": "key_offset" in metadata and int(metadata.get("key_offset") or 0) != 0,
        "key_offset_inferred": bool(metadata.get("key_offset_inferred")),
        "numeric_suffix": "numeric_suffix" in metadata.get("rule_mix", ()),
    }


def _raid_shape(metadata: dict) -> dict:
    intents = [str(item) for item in metadata.get("intents", ())]
    solution = metadata.get("solution") or {}
    return {
        "turns": len(intents) or int(metadata.get("turns", 0) or 0),
        "intent_cycle": intents,
        "response_pattern": [str(solution.get(intent, "unknown")) for intent in intents],
        "doctrine_family": str(metadata.get("doctrine") or "unknown"),
        "response_exchange": bool(metadata.get("response_override")),
        "encoded_protocol": bool(metadata.get("encoded_protocol")),
        "energy_refund": metadata.get("energy_rule") == "interrupt_refund",
        "carryover": metadata.get("carryover_rule") or "none",
        "delayed_damage": int(metadata.get("carryover_damage") or 0) > 0,
        "reasoning_archetype": str(metadata.get("reasoning_archetype") or "doctrine_mapping"),
    }


def structural_profile(encounter) -> dict:
    """Describe the reasoning structure while deliberately discarding labels/values."""
    metadata = getattr(encounter, "metadata", {}) or {}
    game = str(getattr(encounter, "game", "unknown"))
    if game == "paradox":
        shape = _graph_shape(metadata.get("graph"))
        shape.update({
            "reasoning_archetype": str(metadata.get("reasoning_archetype") or "causal_claim_audit"),
            "intervention": bool(metadata.get("intervention_edge")),
            "intervention_affected_count": len(metadata.get("intervention_affected") or ()),
            "origin_count": len(metadata.get("origin_events") or ()),
            "relay_window": metadata.get("relay_window") is not None,
            "weighted_edges": any(
                int(weight) != 1
                for rows in (metadata.get("relay_delays") or {}).values()
                for weight in rows.values()
            ),
            "unverified_report_count": len(metadata.get("unverified_reports", ())),
            "witness_depth": max(0, int(metadata.get("witness_depth", 0) or 0)),
        })
    elif game == "fracture":
        shape = _fracture_shape(metadata)
    elif game == "cipher":
        shape = _cipher_shape(metadata)
    elif game == "raid":
        shape = _raid_shape(metadata)
    else:
        shape = {"mechanic": str(getattr(encounter, "mechanic", "unknown"))}
    payload = {"game": game, "shape": shape}
    return {
        "game": game,
        "fingerprint": _digest(payload),
        "shape": shape,
    }


def structural_fingerprint(encounter) -> str:
    """Return a compact structural similarity key for aggregate comparisons."""
    return structural_profile(encounter)["fingerprint"]
