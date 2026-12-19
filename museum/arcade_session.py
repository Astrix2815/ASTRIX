"""Deterministic multi-encounter session primitives for ASTRAL ARCADE.

This module is deliberately independent from Discord so generators, uniqueness
checks and session transitions can be tested without a live interaction.
Discord views are adapters around this state machine; they must never duplicate
its scoring or progression rules.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
import hashlib
import heapq
import math
import random
import re
import unicodedata
from functools import lru_cache
from typing import Callable, Iterable

from museum.arcade_adaptation import reasoning_profile_signature
from museum.arcade_structural import structural_fingerprint

# Version the generator and accepted-answer/proof contract independently.
# Legacy checkpoints without these fields are treated as v1 and keep their
# serialized encounters; new sessions use the current v2 contracts.
ARCADE_GENERATOR_VERSION = 18
ARCADE_ANSWER_CONTRACT_VERSION = 7
ARCADE_FRACTURE_PROOF_CONTRACT_VERSION = 6


# The eight question types describe the cognitive task, not eight separate
# game engines. Every current engine combines a primary type with supporting
# skills, and the same map drives the in-game Rules guide and test coverage.
QUESTION_TYPE_CATALOG = {
    "open_ended": {
        "label": "Open-ended",
        "how_to_play": "Enter the answer manually; add evidence only when the prompt asks for it.",
    },
    "logical_reasoning": {
        "label": "Logical reasoning",
        "how_to_play": "Combine multiple clues and follow each valid implication to reach the conclusion.",
    },
    "scenario_analysis": {
        "label": "Scenario analysis",
        "how_to_play": "Evaluate the situation, choose a viable response and justify it with the given facts.",
    },
    "mathematics": {
        "label": "Mathematics",
        "how_to_play": "Show the calculation or pattern that connects the supplied values to the result.",
    },
    "cryptography": {
        "label": "Cryptography",
        "how_to_play": "Identify the cipher layers, derive the key and reverse each transformation in order.",
    },
    "investigation": {
        "label": "Investigation",
        "how_to_play": "Inspect the case-file evidence and identify the claim that the verified records contradict.",
    },
    "strategy": {
        "label": "Strategy",
        "how_to_play": "Plan the full sequence of turns, balancing actions, timing and limited resources.",
    },
    "constraint_challenge": {
        "label": "Constraint challenge",
        "how_to_play": "Find a valid solution while respecting every stated limit, step count and resource budget.",
    },
}

GAME_QUESTION_TYPES = {
    "paradox": {"primary": "investigation", "supporting": ("logical_reasoning", "open_ended")},
    "fracture": {"primary": "constraint_challenge", "supporting": ("mathematics", "scenario_analysis", "open_ended")},
    "cipher": {"primary": "cryptography", "supporting": ("mathematics", "open_ended")},
    "raid": {"primary": "strategy", "supporting": ("scenario_analysis",)},
}


def question_taxonomy(game: str) -> dict:
    """Return a copy of a game's primary question type and supporting skills."""
    key = {"memory": "paradox", "expedition": "fracture"}.get(str(game or "").lower(), str(game or "").lower())
    assignment = GAME_QUESTION_TYPES.get(key, {"primary": "logical_reasoning", "supporting": ()})
    return {
        "question_type": assignment["primary"],
        "question_type_tags": [assignment["primary"], *assignment["supporting"]],
    }



DIFFICULTY_ENCOUNTERS = {
    "initiate": 3,
    "adept": 4,
    "expert": 5,
    "master": 6,
    "nightmare": 7,
    "impossible": 8,
}
LEGACY_DIFFICULTIES = {
    "easy": "initiate",
    "medium": "adept",
    "hard": "expert",
}
DIFFICULTY_ALIASES = {**LEGACY_DIFFICULTIES, **{key: key for key in DIFFICULTY_ENCOUNTERS}}


def normalize_difficulty(value: str | None) -> str:
    """Return a canonical tier while accepting legacy saved/API values."""
    return DIFFICULTY_ALIASES.get(str(value or "adept").strip().lower(), "adept")


def encounter_count(difficulty: str | None) -> int:
    return DIFFICULTY_ENCOUNTERS[normalize_difficulty(difficulty)]


def normalize_answer(value: object) -> str:
    """Normalize harmless Unicode, case and whitespace differences."""
    text = unicodedata.normalize("NFKC", str(value or "")).strip().casefold()
    return " ".join(text.split())


def normalize_semantic_answer(value: object) -> str:
    """Normalize presentation-only differences without erasing meaningful tokens."""
    text = unicodedata.normalize("NFKC", str(value or "")).strip().casefold()
    text = text.translate(str.maketrans({
        "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-",
        "‘": "'", "’": "'", "“": '"', "”": '"',
    }))
    text = re.sub(r"^[\"']+|[\"']+$", "", text)
    text = re.sub(r"[.!?。！？,;:]+$", "", text).strip()
    return " ".join(text.split())


def _semantic_answer_candidates(encounter: "Encounter") -> list[str]:
    """Return explicit, bounded equivalences authored with an encounter."""
    metadata = encounter.metadata or {}
    values = [encounter.answer]
    values.extend(metadata.get("accepted_answers") or ())
    # Keep structured equivalence groups ahead of optional free-form aliases,
    # so the 96-candidate cap cannot silently discard the explicit groups.
    for group in metadata.get("answer_equivalence_groups") or ():
        if isinstance(group, (list, tuple, set)):
            values.extend(group)
    values.extend(metadata.get("semantic_answer_aliases") or ())
    candidates = []
    seen = set()
    for value in values[:96]:
        if not isinstance(value, str) or not value.strip() or len(value) > 240:
            continue
        normalized = normalize_semantic_answer(value)
        if normalized and normalized not in seen:
            seen.add(normalized)
            candidates.append(normalized)
    # Prefer the most specific phrase so short aliases do not swallow a longer
    # canonical answer and accidentally classify its remainder as explanation.
    return sorted(candidates, key=lambda item: (-len(item), item))


def _fingerprint_prompt(encounter: "Encounter") -> str:
    """Normalize presentation-only Fracture evidence additions for anti-repeat hashes.

    Before the visible telemetry table was added, Fracture stored the same
    per-link rows in options and used a one-line BUS CAP introduction. Keep
    those historical hashes stable when a checkpoint is migrated to include
    the now-visible table.
    """
    prompt = str(encounter.prompt or "")
    if encounter.game == "fracture":
        # For count-only entry tasks, the telemetry table is the evidence and
        # the answer options are merely numeric choices. Keep the table in the
        # fingerprint so different telemetry cannot collapse into duplicates.
        if encounter.metadata.get("task_form") not in {"safe_link_count", "governing_limit", "single_link_check"}:
            prompt = re.sub(
                r"(?m)^ACTIVE LINK TELEMETRY[^\n]*\n"
                r"(?:^LINK [A-Z] → [A-Z] · LOAD \d+ / BUS CAP \d+(?: · PHASE [A-C])?\n)+\n?",
                "",
                prompt,
            )
        prompt = prompt.replace(
            "Every row includes a separate local capacity reading.",
            "Each link also displays its own BUS CAP.",
        )
    return normalize_answer(prompt)


def _contains_required_evidence(body: str, value: object) -> bool:
    """Match numeric evidence as a whole number, not as a substring.

    A required load of 7 must not be satisfied by mentioning 17. Non-numeric
    evidence (event IDs, cipher keys, named tokens) keeps normalized matching
    because those identifiers can be adjacent to non-Latin text.
    """
    normalized_body = normalize_answer(body)
    token = normalize_answer(value)
    if not token:
        return False
    if re.fullmatch(r"-?\d+(?:\.\d+)?", token):
        return re.search(
            r"(?<!\d)" + re.escape(token) + r"(?!\d)",
            normalized_body,
        ) is not None
    return token in normalized_body


def legacy_question_fingerprint(encounter: "Encounter") -> str:
    """Return the pre-v2 digest so existing player anti-repeat history remains valid."""
    material = "\\0".join((
        encounter.game, encounter.mechanic, _fingerprint_prompt(encounter),
        normalize_answer(encounter.answer),
    )).encode("utf-8")
    return hashlib.sha256(material).digest()[:8].hex()


def question_fingerprint(encounter: "Encounter") -> str:
    """Compact v2 identity for the prompt, expected answer and full choice set.

    Choice sets are sorted before hashing: presenting the same evidence/options
    in a different UI order must not disguise a repeated question.
    """
    normalized_options = sorted(normalize_answer(value) for value in encounter.options)
    material = "\\0".join((
        encounter.game,
        encounter.mechanic,
        _fingerprint_prompt(encounter),
        normalize_answer(encounter.answer),
        "\\0".join(normalized_options),
    )).encode("utf-8")
    return hashlib.sha256(material).digest()[:8].hex()


@dataclass(frozen=True)
class Encounter:
    encounter_id: str
    game: str
    prompt: str
    answer: str
    options: tuple[str, ...]
    explanation: str
    observation_hint: str
    reasoning_hint: str
    guidance_hint: str
    mechanic: str
    metadata: dict = field(default_factory=dict)

    def validate(self) -> None:
        if not all((self.encounter_id, self.game, self.prompt, self.answer,
                    self.explanation, self.observation_hint,
                    self.reasoning_hint, self.guidance_hint, self.mechanic)):
            raise ValueError("Encounter is missing required content")
        if not self.options or len(self.options) != len(set(self.options)):
            raise ValueError("Encounter options must be non-empty and unique")
        if sum(normalize_answer(item) == normalize_answer(self.answer)
               for item in self.options) != 1:
            raise ValueError("Encounter must contain exactly one matching answer")
        if not isinstance(self.metadata, dict):
            raise ValueError("Encounter metadata must be a dictionary")
        taxonomy = question_taxonomy(self.game)
        primary = self.metadata.get("question_type", taxonomy["question_type"])
        tags = self.metadata.get("question_type_tags", taxonomy["question_type_tags"])
        if primary not in QUESTION_TYPE_CATALOG or not isinstance(tags, (list, tuple)):
            raise ValueError("Encounter question taxonomy is invalid")
        if not tags or any(tag not in QUESTION_TYPE_CATALOG for tag in tags) or primary not in tags:
            raise ValueError("Encounter question taxonomy must contain its primary type and valid tags")
        # Metadata remains mutable so old checkpoints can be enriched safely
        # without changing their already-generated question or answer.
        self.metadata["question_type"] = primary
        self.metadata["question_type_tags"] = list(dict.fromkeys(tags))

        # Migrate written-answer rubrics for sessions saved by earlier releases.
        # The original question and answer are retained; only missing contract
        # metadata and player-visible evidence are restored from saved facts.
        if self.game in {"paradox", "fracture"}:
            self.metadata.setdefault("requires_explanation", True)
        elif self.game == "cipher":
            self.metadata.setdefault(
                "requires_explanation", int(self.metadata.get("tier_rank", 0)) >= 3
            )
        if self.metadata.get("requires_explanation") and not self.metadata.get("required_first_line"):
            if self.game == "paradox":
                self.metadata["required_first_line"] = self.answer
            elif self.game == "fracture":
                overloaded_index = int(self.metadata.get("overloaded_index", -1))
                if 0 <= overloaded_index < 26:
                    self.metadata["required_first_line"] = (
                        f"LINK {chr(65 + overloaded_index)} IS OVERLOADED"
                    )
            elif self.game == "cipher":
                self.metadata["required_first_line"] = str(
                    self.metadata.get("plaintext") or self.answer
                )

        if self.game == "fracture" and "ACTIVE LINK TELEMETRY" not in self.prompt:
            rows = list(self.options)
            if rows and all("LOAD" in row and "BUS CAP" in row for row in rows):
                telemetry = (
                    "ACTIVE LINK TELEMETRY (use these readings for every diagnosis):\n"
                    + "\n".join(rows)
                )
                anchors = (
                    "Each link also displays its own BUS CAP.\n",
                    "Every row includes a separate local capacity reading.\n",
                )
                anchor = next((item for item in anchors if item in self.prompt), None)
                if anchor:
                    migrated_prompt = self.prompt.replace(
                        anchor, anchor + telemetry + "\n\n", 1
                    )
                else:
                    migrated_prompt = self.prompt.rstrip() + "\n\n" + telemetry + "\n"
                object.__setattr__(self, "prompt", migrated_prompt)


def _has_exact_certificate_line(explanation: str, expected: str) -> bool:
    """Require a standalone, exact proof certificate rather than keyword evidence."""
    target = normalize_answer(expected)
    return any(normalize_answer(line) == target for line in str(explanation).splitlines())


def _paradox_certificate_path(encounter: "Encounter", explanation: str) -> list[str] | None:
    """Return any valid directed proof path between the generated endpoints.

    The generator's stored path is a witness, not the only acceptable answer.
    A player's certificate is valid when every adjacent edge exists in the
    generated graph, the endpoints prove the reversed claim, and no node repeats.
    """
    witness = [str(value).upper() for value in encounter.metadata.get("proof_path", ())]
    if len(witness) < 2:
        return None
    certificates = [
        line.strip() for line in str(explanation).splitlines()
        if line.strip().upper().startswith("PATH:")
    ]
    if len(certificates) != 1:
        return None
    _, _, raw_path = certificates[0].partition(":")
    nodes = [part.strip().upper() for part in raw_path.split(">")]
    if (
        len(nodes) < 2
        or any(not re.fullmatch(r"E-\d{2}", node) for node in nodes)
        or len(nodes) != len(set(nodes))
        or nodes[0] != witness[0]
        or nodes[-1] != witness[-1]
    ):
        return None
    graph = encounter.metadata.get("graph")
    if not isinstance(graph, dict):
        return None
    if any(node not in graph for node in nodes):
        return None
    if any(
        right not in {str(value).upper() for value in graph.get(left, ())}
        for left, right in zip(nodes, nodes[1:])
    ):
        return None
    relay_window = encounter.metadata.get("relay_window")
    if relay_window is not None:
        delays = encounter.metadata.get("relay_delays", {})
        total_delay = sum(
            int(delays.get(left, {}).get(right, 1))
            for left, right in zip(nodes, nodes[1:])
        )
        if total_delay > int(relay_window):
            return None
    return nodes


def validate_impossible_proof(encounter: "Encounter", explanation: str) -> bool:
    """Validate an Impossible proof certificate against generated ground truth."""
    if int(encounter.metadata.get("tier_rank", 0)) < 5:
        return True
    if encounter.game == "paradox":
        return _paradox_certificate_path(encounter, explanation) is not None
    if encounter.game == "fracture":
        loads = encounter.metadata.get("proof_loads", {})
        capacity = int(encounter.metadata.get("capacity", 0))
        overloaded = chr(65 + int(encounter.metadata.get("overloaded_index", -1)))
        proof_contract_version = int(encounter.metadata.get("proof_contract_version", 1))
        if proof_contract_version < 3:
            # Legacy checkpoints used a single global capacity and a load-only
            # AUDIT line. Preserve that exact answer contract for saved runs.
            audit = "AUDIT: " + "; ".join(
                f"{label}={int(load)}" for label, load in sorted(loads.items())
            )
            actual = [label for label, load in loads.items() if int(load) > capacity]
        else:
            bus_caps = encounter.metadata.get("proof_limits", {})
            if set(bus_caps) != set(loads) or not loads:
                return False
            audit = "AUDIT: " + "; ".join(
                f"{label}={int(load)}/{int(bus_caps[label])}"
                for label, load in sorted(loads.items())
            )
            measured_loads = (
                encounter.metadata.get("proof_effective_loads", {})
                if proof_contract_version >= 5 else loads
            )
            if set(measured_loads) != set(loads):
                return False
            actual = [
                label for label, load in measured_loads.items()
                if int(load) > min(capacity, int(bus_caps[label]))
            ]
        return (
            bool(loads) and actual == [overloaded]
            and _has_exact_certificate_line(explanation, audit)
            and _has_exact_certificate_line(explanation, f"OVERLOAD: {overloaded}")
        )
    if encounter.game == "cipher":
        key = str(encounter.metadata.get("key", ""))
        shift = int(encounter.metadata.get("caesar_shift", -1))
        ciphertext = str(encounter.metadata.get("ciphertext", ""))
        rail_fence_rails = int(encounter.metadata.get("rail_fence_rails", 0) or 0)
        decoded_ciphertext = _rail_fence_decrypt(ciphertext, rail_fence_rails)
        intermediate = []
        key_offset = int(encounter.metadata.get("key_offset", 0))
        cursor = key_offset % len(key)
        for char in decoded_ciphertext:
            if "A" <= char.upper() <= "Z":
                key_shift = ord(key[cursor % len(key)].upper()) - 65
                intermediate.append(chr((ord(char.upper()) - 65 - key_shift) % 26 + 65))
                cursor += 1
            else:
                intermediate.append(char)
        intermediate_text = "".join(intermediate)
        plaintext = decrypt_cipher_signal(ciphertext, key, shift, key_offset, rail_fence_rails)
        if plaintext != str(encounter.metadata.get("plaintext", "")):
            return False
        rail_fence_clause = f"RAIL_FENCE={rail_fence_rails}; " if rail_fence_rails else ""
        if "key_offset" in encounter.metadata:
            expected = (
                f"DECRYPTION: KEY={key}; SHIFT={shift}; KEY_OFFSET={key_offset + 1}; "
                f"{rail_fence_clause}INTERMEDIATE={intermediate_text}; PLAINTEXT={plaintext}"
            )
        else:
            # Existing v4 Impossible checkpoints used a zero-offset key stream
            # and the original certificate; keep their saved answer contract.
            expected = (
                f"DECRYPTION: KEY={key}; SHIFT={shift}; "
                f"INTERMEDIATE={intermediate_text}; PLAINTEXT={plaintext}"
            )
        return _has_exact_certificate_line(explanation, expected)
    # Raid is proved by its three resolved tactical turns, not free-form text.
    return encounter.game == "raid"


def _stable_rng(seed: int | str, game: str, index: int) -> random.Random:
    material = f"astral-arcade:v1:{seed}:{game}:{index}".encode("utf-8")
    digest = hashlib.sha256(material).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _causal_path(graph: dict[str, set[str]], start: str, goal: str) -> list[str] | None:
    """Return one verifiable directed witness path, if it exists."""
    queue = [(start, [start])]
    visited = {start}
    while queue:
        node, path = queue.pop(0)
        if node == goal:
            return path
        for neighbor in sorted(graph.get(node, ())):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, [*path, neighbor]))
    return None


def _weighted_causal_path(
    graph: dict[str, set[str]],
    delays: dict[str, dict[str, int]],
    start: str,
    goal: str,
    max_cost: int | None = None,
) -> tuple[list[str], int] | None:
    """Return the minimum-delay causal path, optionally bounded by a relay window."""
    frontier = [(0, start, (start,))]
    best = {start: 0}
    while frontier:
        cost, node, path = heapq.heappop(frontier)
        if cost != best.get(node):
            continue
        if node == goal:
            return list(path), cost
        for target in sorted(graph.get(node, ())):
            next_cost = cost + int(delays.get(node, {}).get(target, 1))
            if max_cost is not None and next_cost > max_cost:
                continue
            if next_cost < best.get(target, 10**9):
                best[target] = next_cost
                heapq.heappush(frontier, (next_cost, target, (*path, target)))
    return None


def _causal_topological_order(
    graph: dict[str, set[str]] | dict[str, list[str]],
) -> tuple[str, ...] | None:
    """Return a deterministic topological order for a directed acyclic graph."""
    nodes = set(graph)
    for targets in graph.values():
        nodes.update(map(str, targets))
    indegree = {node: 0 for node in nodes}
    for left, targets in graph.items():
        for right in targets:
            target = str(right)
            indegree[target] = indegree.get(target, 0) + 1
    ready = [node for node, degree in indegree.items() if degree == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        node = heapq.heappop(ready)
        order.append(node)
        for target in sorted(map(str, graph.get(node, ()))):
            indegree[target] -= 1
            if indegree[target] == 0:
                heapq.heappush(ready, target)
    if len(order) != len(indegree):
        return None
    return tuple(order)


def _weighted_causal_reachable(
    graph: dict[str, set[str]] | dict[str, list[str]],
    delays: dict[str, dict[str, int]],
    start: str,
    max_cost: int | None = None,
    topological_order: Iterable[str] | None = None,
) -> set[str]:
    """Return every node with a shortest causal path within the optional relay window.

    For a DAG, topological dynamic programming computes the same shortest
    non-negative weighted paths in O(V + E), without a heap operation for each
    relaxation. Callers without a known topological order retain Dijkstra.
    """
    if topological_order is not None:
        # Hot callers pass an already-normalized tuple. Avoid rebuilding a
        # positions map and rescanning graph nodes for every source.
        order = (
            topological_order
            if isinstance(topological_order, tuple)
            else tuple(map(str, topological_order))
        )
        try:
            start_index = order.index(start)
        except ValueError:
            start_index = -1
        if start_index >= 0:
            best = {start: 0}
            for node in order[start_index:]:
                cost = best.get(node)
                if cost is None:
                    continue
                # Minimum-distance relaxation is order-independent, so retain
                # the graph's adjacency iteration and avoid sorting per source.
                for target in graph.get(node, ()):
                    next_cost = cost + int(delays.get(node, {}).get(target, 1))
                    if max_cost is not None and next_cost > max_cost:
                        continue
                    if next_cost < best.get(target, 10**9):
                        best[target] = next_cost
            return {
                node for node, cost in best.items()
                if node != start and (max_cost is None or cost <= max_cost)
            }

    # Generic fallback also handles cyclic graphs and callers without a DAG order.
    frontier = [(0, start)]
    best = {start: 0}
    while frontier:
        cost, node = heapq.heappop(frontier)
        if cost != best.get(node):
            continue
        for target in sorted(map(str, graph.get(node, ()))):
            next_cost = cost + int(delays.get(node, {}).get(target, 1))
            if max_cost is not None and next_cost > max_cost:
                continue
            if next_cost < best.get(target, 10**9):
                best[target] = next_cost
                heapq.heappush(frontier, (next_cost, target))
    return set(best) - {start}


def generate_paradox_encounter(seed: int | str, index: int = 0, difficulty: str = "adept") -> Encounter:
    """Generate a causal-graph contradiction puzzle with a unique false claim.

    Unlike the old linear timeline, the archive is a branching DAG. Players
    identify the sole reversed claim and prove it with an actual directed path;
    unrelated events are deliberate distractors, not mandatory filler.
    """
    rng = _stable_rng(seed, "paradox", index)
    tier = normalize_difficulty(difficulty)
    rank = tuple(DIFFICULTY_ENCOUNTERS).index(tier)
    event_count = 4 + rank
    events = [f"E-{number:02d}" for number in rng.sample(range(1, 100), event_count)]
    hidden_order = list(events)
    rng.shuffle(hidden_order)
    graph: dict[str, set[str]] = {event: set() for event in events}

    # Build a non-linear witness path. Its depth scales independently from
    # the total event count, so difficulty is inference depth, not just volume.
    witness_size = min(event_count, 3 + rank)
    witness_positions = sorted(rng.sample(range(event_count), witness_size))
    witness_path = [hidden_order[pos] for pos in witness_positions]
    for left, right in zip(witness_path, witness_path[1:]):
        graph[left].add(right)

    # Add branching and converging evidence without creating shortcuts through
    # the witness path. All edges respect the hidden causal order (a DAG).
    witness_nodes = set(witness_path)
    extra_edge_target = 0 if rank == 0 else event_count + rank * 2
    candidates = [
        (hidden_order[a], hidden_order[b])
        for a in range(event_count)
        for b in range(a + 1, event_count)
        if hidden_order[a] not in witness_nodes or hidden_order[b] not in witness_nodes
    ]
    rng.shuffle(candidates)
    for left, right in candidates[:extra_edge_target]:
        graph[left].add(right)

    incoming = {event: set() for event in events}
    for left, targets in graph.items():
        for right in targets:
            incoming[right].add(left)
    order_positions = {event: pos for pos, event in enumerate(hidden_order)}
    for event in events:
        if graph[event] or incoming[event]:
            continue
        pos = order_positions[event]
        anchor = min(
            witness_path,
            key=lambda item: abs(order_positions[item] - pos),
        )
        if order_positions[anchor] < pos:
            graph[anchor].add(event)
        else:
            graph[event].add(anchor)

    # Expert+ introduces a weighted relay window. Players must sum delays
    # along a continuous path; a connected route outside the window is not
    # sufficient evidence for a claim.
    relay_delays = {
        left: {right: (rng.randint(1, 3) if rank >= 2 else 1) for right in targets}
        for left, targets in graph.items()
    }
    witness_delay = sum(
        relay_delays[left][right] for left, right in zip(witness_path, witness_path[1:])
    )
    relay_window = witness_delay if rank >= 2 else None
    topological_order = tuple(hidden_order)
    reachable_by_source = {
        left: _weighted_causal_reachable(
            graph, relay_delays, left, max_cost=relay_window,
            topological_order=topological_order,
        )
        for left in events
    }
    # Preserve the original event-pair iteration order so the seeded shuffles
    # below retain the same deterministic result as the pairwise-Dijkstra path.
    reachable = [
        (left, right)
        for left in events
        for right in events
        if right != left and right in reachable_by_source[left]
    ]
    # Optional source-reliability modifier. Use a plausible but reversed
    # report that conflicts with a verified path; players must weigh evidence
    # provenance, not merely search for disconnected nodes.
    unverified_reports = []
    if rank >= 1 and rng.choice((True, False)):
        witness_pair = (witness_path[0], witness_path[-1])
        contradicted_pairs = [
            (right, left)
            for left, right in reachable
            if (left, right) != witness_pair
            and (right, left) != (witness_path[-1], witness_path[0])
        ]
        rng.shuffle(contradicted_pairs)
        unverified_reports = contradicted_pairs[:2]

    witness_start, witness_end = witness_path[0], witness_path[-1]
    false_pair = (witness_end, witness_start)
    true_pool = [
        pair for pair in reachable
        if pair != (witness_start, witness_end) and pair[1] != pair[0]
    ]
    rng.shuffle(true_pool)
    candidate_true_pairs = true_pool[:3]
    if len(candidate_true_pairs) != 3:
        raise RuntimeError("Causal graph did not produce enough distinct true claims")

    statements = [
        f"{left} occurred before {right}" for left, right in candidate_true_pairs
    ] + [f"{false_pair[0]} occurred before {false_pair[1]}"]
    rng.shuffle(statements)
    answer = f"{false_pair[0]} occurred before {false_pair[1]}"
    edge_lines = []
    for left in events:
        targets = sorted(graph[left])
        if not targets:
            continue
        if rank >= 2:
            rendered = ", ".join(
                f"{right}(+{relay_delays[left][right]})" for right in targets
            )
        else:
            rendered = ", ".join(targets)
        edge_lines.append(f"{left} → {rendered}")
    edge_count = sum(len(targets) for targets in graph.values())
    min_words = 50 if rank == 5 else (20 + rank * 6 if rank >= 2 else 0 if rank == 0 else 16)
    prompt = (
        "ASTRAL PARADOX / CAUSAL GRAPH INVESTIGATION\n"
        f"{event_count} events · {edge_count} records · 4 claims (1 false)\n"
        + "\n".join(edge_lines)
        + (f"\nRELAY WINDOW: ≤ {relay_window} cycles; sum edge delays along a path. "
           "Only paths within the window count."
           if relay_window is not None else "")
        + (
            "\nUNVERIFIED REPORTS (not admissible evidence):\n"
            + "\n".join(f"{left} ⇢ {right}" for left, right in unverified_reports)
            + "\nIgnore these reports; only verified records define causality."
            if unverified_reports else ""
        )
        + "\nDISPUTED CLAIMS:\n"
        + "\n".join(f"{i + 1}. {statement}" for i, statement in enumerate(statements))
        + "\nFind the single reversed claim. Enter only: E-XX occurred before E-YY. "
        "A valid path must fit the relay window; unrelated events have no fixed order."
    )
    encounter = Encounter(
        encounter_id=f"PAR-{index + 1:02d}",
        game="paradox",
        prompt=prompt,
        answer=answer,
        options=tuple(statements),
        explanation=(
            f"The archive proves {witness_start} before {witness_end} through "
            + " > ".join(witness_path)
            + f"; the disputed claim reverses that direction: {answer}."
        ),
        observation_hint=(
            "Treat each verified record as a directed arrow. Follow arrows forward; "
            "a chain of arrows proves transitive precedence. "
            + ("Ignore unverified reports; they do not establish a causal edge." if unverified_reports else "")
        ),
        reasoning_hint=(
            "Look for the disputed claim whose reverse direction has a continuous "
            "directed path. Ignore event pairs with no path between them."
        ),
        guidance_hint=(
            f"Start at {witness_start} and trace the converging/branching records "
            "until the opposite endpoint is reached. Check every adjacent link."
        ),
        mechanic="branching_causal_graph",
        metadata={
            "events": events,
            "verified_pairs": [(left, right) for left in events for right in sorted(graph[left])],
            "candidate_true_pairs": candidate_true_pairs,
            "graph": {key: sorted(value) for key, value in graph.items()},
            "accepted_answers": [
                f"{false_pair[0]} before {false_pair[1]}",
                f"{false_pair[0]} precedes {false_pair[1]}",
                f"{false_pair[0]} happened before {false_pair[1]}",
            ],
            "semantic_answer_aliases": [
                f"{false_pair[0]} is earlier than {false_pair[1]}",
                f"{false_pair[0]} comes before {false_pair[1]}",
                f"{false_pair[0]} predates {false_pair[1]}",
            ],
            "required_first_line_aliases": [
                answer,
                *(f"{false_pair[0]} {relation} {false_pair[1]}" for relation in (
                    "before", "precedes", "happened before", "is earlier than",
                    "comes before", "predates",
                )),
            ],
            "required_first_line": answer,
            "required_intermediate_events": witness_path[1:-1],
            "proof_path": witness_path,
            "requires_explanation": rank >= 1,
            "minimum_explanation_words": min_words,
            "max_explanation_words": 70,
            "tier_rank": rank,
            "variant": "branching_dag",
            "witness_depth": len(witness_path) - 1,
            "edge_count": edge_count,
            "relay_delays": relay_delays,
            "relay_window": relay_window,
            "rule_modifier": "bounded_relay_window" if relay_window is not None else None,
            "unverified_reports": unverified_reports,
            "rule_mix_version": 2,
            "rule_mix": (
                ["branching_causal_graph"]
                + (["weighted_relay_window"] if relay_window is not None else [])
                + (["source_reliability_filter"] if unverified_reports else [])
            ),
        },
    )
    encounter.validate()
    # Generator invariant: exactly one candidate is false under graph reachability.
    false_claims = [
        statement for statement in statements
        if _causal_path(
            graph,
            *statement.replace(" occurred before ", "|").split("|")[::-1],
        )
    ]
    if false_claims != [answer]:
        raise RuntimeError("Generated Paradox does not have exactly one provable contradiction")
    return encounter

def generate_fracture_encounter(seed: int | str, index: int = 0, difficulty: str = "adept") -> Encounter:
    """Build a dual-threshold routing puzzle with interacting reactor and bus limits."""
    rng = _stable_rng(seed, "fracture", index)
    tier = normalize_difficulty(difficulty)
    rank = tuple(DIFFICULTY_ENCOUNTERS).index(tier)
    link_count = 3 + rank
    task_form = (
        rng.choice(("overload_scan", "single_link_check"))
        if rank == 0
        else rng.choice(("overload_scan", "governing_limit", "boundary_link_scan"))
        if rank == 1
        else "overload_scan"
    )
    reactor_limit = rng.randint(84, 112)
    variant = (
        "global_reactor_limit" if rank == 0
        else "dual_capacity_bus" if rank == 1
        else rng.choice(("global_reactor_limit", "dual_capacity_bus"))
    )

    # Expert+ adds a compact phase-interference rule. The generator constructs
    # effective loads first, then derives displayed raw loads, so exactly one
    # link violates a constraint and the boundary cases remain provably safe.
    phase_surcharge = rng.randint(4, 9) if rank >= 2 else 0
    active_phase = rng.choice(("A", "B", "C")) if phase_surcharge else None
    neutral_phase = (
        next((phase for phase in ("A", "B", "C") if phase != active_phase), None)
        if active_phase else None
    )

    safe_records = []
    for link_index in range(link_count - 1):
        if variant == "dual_capacity_bus":
            bus_cap = rng.randint(reactor_limit - 12, reactor_limit + 12)
            if link_index == 0 or link_index == 1:
                bus_cap = reactor_limit
            elif link_index == 2:
                # Guarantee that at least one safe link is governed by its
                # local bus cap rather than the global reactor limit.
                bus_cap = reactor_limit - rng.randint(4, 10)
        else:
            bus_cap = reactor_limit
        phase = rng.choice(("A", "B", "C")) if phase_surcharge else None
        governing_limit = min(reactor_limit, bus_cap)
        surcharge = phase_surcharge if phase == active_phase else 0
        max_raw_load = governing_limit - surcharge
        # Initiate has a visible safety margin; later tiers deliberately move
        # safe readings closer to their governing threshold.
        minimum_safe_gap = 10 if rank == 0 else 2
        load = rng.randint(max(20, max_raw_load - 42), max_raw_load - minimum_safe_gap)
        safe_records.append((load, bus_cap, False, phase))

    # Keep boundary traps out of Initiate. Its safe records stay comfortably
    # below the single shared limit; Adept+ introduces equality and one-below.
    if rank >= 1:
        safe_records[0] = (reactor_limit, reactor_limit, False, neutral_phase)
        safe_records[1] = (reactor_limit - 1, reactor_limit, False, neutral_phase)

    overloaded_phase = rng.choice(("A", "B", "C")) if phase_surcharge else None
    overload_surcharge = phase_surcharge if overloaded_phase == active_phase else 0
    overload_source = (
        rng.choice(("local_bus", "reactor")) if rank == 1
        else "local_bus" if variant == "dual_capacity_bus"
        else "reactor"
    )
    governing_name = "local BUS CAP" if overload_source == "local_bus" else "global REACTOR LIMIT"
    governing_option = "1" if overload_source == "local_bus" else "2"
    if overload_source == "local_bus":
        # Breach only the local bus cap while remaining under the reactor.
        overloaded_bus_cap = reactor_limit - rng.randint(4, 12)
        effective_overloaded_load = rng.randint(overloaded_bus_cap + 1, reactor_limit)
    elif rank == 1:
        # The local cap is present but not binding for this failure; the global
        # reactor limit is the active bottleneck.
        overloaded_bus_cap = reactor_limit + rng.randint(4, 12)
        effective_overloaded_load = rng.randint(reactor_limit + 1, overloaded_bus_cap)
    else:
        overloaded_bus_cap = reactor_limit
        effective_overloaded_load = rng.randint(reactor_limit + 4, reactor_limit + 35)
    overloaded_load = effective_overloaded_load - overload_surcharge
    records = safe_records + [
        (overloaded_load, overloaded_bus_cap, True, overloaded_phase)
    ]
    rng.shuffle(records)

    loads = [record[0] for record in records]
    bus_caps = [record[1] for record in records]
    phases = [record[3] for record in records]
    effective_loads = [
        load + (phase_surcharge if phase == active_phase else 0)
        for load, phase in zip(loads, phases)
    ]
    telemetry_rows = tuple(
        f"LINK {chr(65 + pos)} → {chr(70 + pos)} · LOAD {load} / BUS CAP {bus_cap}"
        + (f" · PHASE {phase}" if phase_surcharge else "")
        for pos, (load, bus_cap, _is_overloaded, phase) in enumerate(records)
    )
    answer_index = next(pos for pos, record in enumerate(records) if record[2])
    overloaded_letter = chr(65 + answer_index)
    overloaded_answer = telemetry_rows[answer_index]
    safe_link_count = link_count - 1
    boundary_index = next((
        pos for pos, record in enumerate(records)
        if record[0] == reactor_limit and not record[2]
    ), None)
    boundary_letter = chr(65 + boundary_index) if boundary_index is not None else None
    probe_index = rng.randrange(link_count) if task_form == "single_link_check" else None
    probe_status = ("OVERLOADED" if probe_index == answer_index else "SAFE") if probe_index is not None else None
    if task_form == "single_link_check":
        answer = probe_status
        options = ("SAFE", "OVERLOADED")
    elif task_form == "safe_link_count":
        answer = str(safe_link_count)
        options = tuple(str(value) for value in range(1, link_count + 1))
    elif task_form == "governing_limit":
        # The select menu remains the crystal/link board. The binding-limit
        # choice is submitted through the written answer modal.
        answer = overloaded_answer
        options = telemetry_rows
    elif task_form == "boundary_link_scan":
        answer = telemetry_rows[boundary_index]
        options = telemetry_rows
    else:
        answer = overloaded_answer
        options = telemetry_rows
    accepted_answers = [
        chr(65 + answer_index),
        f"LINK {chr(65 + answer_index)}",
        f"LINK {chr(65 + answer_index)} IS OVERLOADED",
        f"{chr(65 + answer_index)} IS OVERLOADED",
        f"LINK {chr(65 + answer_index)} LOAD {overloaded_load}",
    ]
    semantic_answer_aliases = [
        f"THE OVERLOADED LINK IS {chr(65 + answer_index)}",
        f"{chr(65 + answer_index)} IS THE OVERLOADED LINK",
        f"ISOLATE LINK {chr(65 + answer_index)}",
        f"LINK {chr(65 + answer_index)} IS THE OVERLOAD",
    ]
    required_first_line = f"LINK {chr(65 + answer_index)} IS OVERLOADED"
    required_first_line_aliases = list(semantic_answer_aliases)
    if task_form == "single_link_check":
        accepted_answers = [
            probe_status,
            "YES" if probe_status == "OVERLOADED" else "NO",
            "OVERLOAD" if probe_status == "OVERLOADED" else "SAFE",
            f"LINK {chr(65 + probe_index)} IS {probe_status}",
        ]
        semantic_answer_aliases = [
            f"LINK {chr(65 + probe_index)} IS {probe_status}",
            f"{chr(65 + probe_index)} IS {probe_status}",
        ]
        required_first_line = None
        required_first_line_aliases = []
    elif task_form == "safe_link_count":
        accepted_answers = [
            answer, f"{answer} LINKS", f"{answer} SAFE LINKS",
            f"{answer} LINKS ARE SAFE",
        ]
        semantic_answer_aliases = [
            f"{answer} LINKS ARE SAFE",
            f"THERE ARE {answer} SAFE LINKS",
            f"{answer} LINKS DO NOT EXCEED THE LIMIT",
        ]
        required_first_line = None
        required_first_line_aliases = []
    elif task_form == "governing_limit":
        governing_option = "1" if overload_source == "local_bus" else "2"
        governing_name = "local BUS CAP" if overload_source == "local_bus" else "global REACTOR LIMIT"
        limit_aliases = (
            ["LOCAL BUS CAP", "BUS CAP", "LOCAL CAP"]
            if overload_source == "local_bus"
            else ["GLOBAL REACTOR LIMIT", "REACTOR LIMIT", "REACTOR"]
        )
        required_first_line = f"LINK {chr(65 + answer_index)} IS OVERLOADED"
        accepted_answers = [
            answer, required_first_line, governing_option, *limit_aliases,
        ]
        semantic_answer_aliases = (
            ["THE LOCAL BUS CAP IS BINDING", *limit_aliases]
            if overload_source == "local_bus"
            else ["THE GLOBAL REACTOR LIMIT IS BINDING", *limit_aliases]
        )
        required_first_line_aliases = [
            f"THE OVERLOADED LINK IS {chr(65 + answer_index)}",
            f"{chr(65 + answer_index)} IS THE OVERLOADED LINK",
            f"ISOLATE LINK {chr(65 + answer_index)}",
        ]
        # Keep the link board intact; accept the diagnosis line as the written
        # answer core, then verify the selected governing-limit option in proof.
    elif task_form == "boundary_link_scan":
        accepted_answers = [
            boundary_letter, f"LINK {boundary_letter}",
            f"LINK {boundary_letter} IS AT THE LIMIT",
            f"LINK {boundary_letter} LOAD {reactor_limit}",
        ]
        semantic_answer_aliases = [
            f"THE LINK AT THE LIMIT IS {boundary_letter}",
            f"{boundary_letter} IS EXACTLY AT THE REACTOR LIMIT",
            f"LINK {boundary_letter} IS EXACTLY AT THE LIMIT",
        ]
        required_first_line = (
            None if rank == 0 else f"LINK {boundary_letter} IS AT THE LIMIT"
        )
        required_first_line_aliases = (
            []
            if rank == 0
            else [
                f"THE LINK AT THE LIMIT IS {boundary_letter}",
                f"{boundary_letter} IS EXACTLY AT THE REACTOR LIMIT",
                f"LINK {boundary_letter} IS EXACTLY AT THE LIMIT",
            ]
        )
    rotate_index = next(pos for pos in range(link_count) if pos != answer_index)
    initial_angles = [120] * link_count
    initial_angles[rotate_index] = 90
    proof_loads = {chr(65 + pos): load for pos, load in enumerate(loads)}
    proof_limits = {chr(65 + pos): cap for pos, cap in enumerate(bus_caps)}
    safe_sample_indices = [
        pos for pos in range(link_count) if pos != answer_index
    ][:2]
    overloaded_governing_limit = min(reactor_limit, overloaded_bus_cap)
    overloaded_effective_load = effective_loads[answer_index]
    # Required evidence order: displayed load, adjusted load, global limit, bus cap.
    evidence = [
        str(overloaded_load), str(overloaded_effective_load),
        str(reactor_limit), str(overloaded_bus_cap),
    ]
    if task_form == "governing_limit":
        evidence.extend((governing_name, f"OPTION {governing_option}"))
    phase_explanation = (
        f" Its raw load {overloaded_load} receives a phase surcharge of "
        f"{overload_surcharge}, producing effective load {overloaded_effective_load}."
        if phase_surcharge else ""
    )
    if task_form == "single_link_check":
        reason = (
            f"LINK {chr(65 + probe_index)} is {probe_status.lower()}: its effective load "
            f"is {effective_loads[probe_index]}, and its governing limit is "
            f"{min(reactor_limit, bus_caps[probe_index])}. "
            "A load above the limit is overloaded; equality or less is safe."
        )
    elif task_form == "safe_link_count":
        if variant == "dual_capacity_bus":
            reason = (
                f"{answer} links are within both their local BUS CAP and the global reactor limit; "
                f"the remaining link {overloaded_answer} exceeds its governing local capacity."
            )
        else:
            reason = (
                f"{answer} links are safe because their LOAD values are at or below the reactor limit; "
                f"the remaining link {overloaded_answer} exceeds it."
            )
    elif task_form == "governing_limit":
        governing_name = "local BUS CAP" if overload_source == "local_bus" else "global REACTOR LIMIT"
        reason = (
            f"Option {governing_option} is correct: the {governing_name} is the binding threshold for "
            f"{overloaded_answer}; its effective LOAD exceeds that threshold but not the other one."
        )
    elif task_form == "boundary_link_scan":
        reason = (
            f"LINK {boundary_letter} has LOAD exactly equal to the reactor limit of "
            f"{reactor_limit}; equality is safe. The separate overload is {overloaded_answer}."
        )
    elif rank == 0:
        reason = (
            f"{overloaded_answer} is the only link above the shared reactor/BUS limit "
            f"of {reactor_limit}; every other link is comfortably below it."
        )
    elif overload_source == "local_bus":
        reason = (
            f"{overloaded_answer} has effective load {overloaded_effective_load} and exceeds its "
            f"local bus cap of {overloaded_bus_cap} while remaining under the global "
            f"reactor limit of {reactor_limit}; every other link is within both limits."
        )
    elif rank == 1:
        reason = (
            f"{overloaded_answer} has effective load {overloaded_effective_load} and exceeds "
            f"the global reactor limit of {reactor_limit} while remaining under its local "
            f"bus cap of {overloaded_bus_cap}; every other link is within both limits."
        )
    else:
        reason = (
            f"{overloaded_answer} has effective load {overloaded_effective_load} and exceeds "
            f"the global reactor and bus limit of {reactor_limit}; every other link "
            "remains within both limits."
        )
    reason += phase_explanation
    encounter = Encounter(
        encounter_id=f"FRA-{index + 1:02d}",
        game="fracture",
        prompt=(
            ("FRACTURE / SINGLE-LIMIT SCAN\n" if rank == 0 else "FRACTURE / DUAL-LIMIT ROUTING\n")
            + f"Active links: {link_count} · Reactor limit: {reactor_limit}\n"
            "ACTIVE LINK TELEMETRY\n"
            + "\n".join(telemetry_rows) + "\n"
            + (
                f"PHASE: {active_phase}; matching links gain +{phase_surcharge}.\n"
                "Effective = LOAD + phase bonus only when phases match.\n"
                if phase_surcharge else "Effective load = LOAD.\n"
            )
            + (
                "INITIATE RULE: every BUS CAP equals the reactor limit; compare LOAD with that one limit. Equality is safe.\n"
                if rank == 0 else
                "Safe iff effective load ≤ reactor limit AND local bus cap; equality is safe.\n"
            )
            + (
                (
                    (
                        "Count the links whose effective LOAD is at or below both their local BUS CAP and the global reactor limit. Enter the count only.\n"
                        if variant == "dual_capacity_bus"
                        else "Find how many links have LOAD at or below the reactor limit. Enter the count only.\n"
                    )
                    if task_form == "safe_link_count"
                    else (
                        "PROBE LINK: LINK " + chr(65 + probe_index) + "\n"
                        "Check the marked link only. Is it SAFE or OVERLOADED? Answer with one word.\n"
                        if task_form == "single_link_check"
                        else (
                            "Find the one link whose LOAD equals the reactor limit. Answer with its ID only.\n"
                            if task_form == "boundary_link_scan"
                            else "Find the one link whose LOAD is above the reactor limit. Answer with its ID only.\n"
                        )
                    )
                )
                if rank == 0 else
                (
                    (
                        "Which limit causes the overload? 1 = local BUS CAP; 2 = global REACTOR LIMIT. Answer 1 or 2.\n"
                        "Start your diagnosis with the overloaded LINK ID, then state OPTION 1 or OPTION 2 and explain why that limit is binding.\n"
                        "Use the controls to isolate the sole overload, connect every safe link and align the node."
                        if task_form == "governing_limit"
                        else (
                            "Identify the boundary link whose LOAD equals the reactor limit. "
                            "Start with the boundary LINK ID, then name the overloaded LINK ID and explain why equality is safe.\n"
                            "Use the controls to isolate the sole overload, connect every safe link and align the node."
                            if task_form == "boundary_link_scan"
                            else
                            "Isolate the sole overload, connect every safe link, and align the node.\n"
                            "Answer with the overloaded link only (for example: LINK C). "
                            "Use the controls to isolate it, connect safe links and align the node."
                        )
                    )
                )
            )
        ),
        answer=answer,
        options=options,
        explanation=reason,
        observation_hint=(
            "Compare each LOAD with the single REACTOR LIMIT; every BUS CAP is identical."
            if rank == 0 else
            "Compare each load with both the global reactor limit and its own bus cap; "
            "a link is safe only if neither limit is exceeded."
        ),
        reasoning_hint=(
            "A LOAD above the REACTOR LIMIT is OVERLOADED; a LOAD at or below it is SAFE."
            if rank == 0 else
            "For each link, use the lower of the two limits as its governing threshold. "
            "Isolate the sole failure, connect every other link and align the misdirected node."
        ),
        guidance_hint=(
            "Only one limit is active; there is no phase bonus or second limit to apply."
            if rank == 0 else
            f"Audit all {link_count} links against the global limit and their local bus caps; "
            "equality is safe for either constraint."
        ),
        mechanic="dual_capacity_bus_isolation",
        metadata={
            "capacity": reactor_limit,
            "loads": loads,
            "bus_caps": bus_caps,
            "telemetry_rows": list(telemetry_rows),
            "proof_loads": proof_loads,
            "proof_effective_loads": {
                chr(65 + pos): load for pos, load in enumerate(effective_loads)
            },
            "proof_limits": proof_limits,
            "effective_loads": effective_loads,
            "phases": phases,
            "active_phase": active_phase,
            "phase_surcharge": phase_surcharge,
            "overload_phase_surcharge": overload_surcharge,
            "overloaded_effective_load": overloaded_effective_load,
            "overloaded_index": answer_index,
            "required_first_line": required_first_line,
            "accepted_answers": accepted_answers,
            "semantic_answer_aliases": semantic_answer_aliases,
            "required_first_line_aliases": required_first_line_aliases,
            "requires_explanation": rank >= 1,
            "minimum_explanation_words": 58 if rank == 5 else (0 if rank == 0 else 10 + rank * 8),
            "max_explanation_words": 70,
            "required_evidence": evidence,
            "rotate_index": rotate_index,
            "initial_angles": initial_angles,
            "target_angle": 120,
            "tier_rank": rank,
            "boundary_loads": (
                [reactor_limit, reactor_limit - 1]
                if rank >= 1 else [loads[pos] for pos in safe_sample_indices]
            ),
            "boundary_effective_loads": (
                [reactor_limit, reactor_limit - 1]
                if rank >= 1 else [effective_loads[pos] for pos in safe_sample_indices]
            ),
            "boundary_limits": [reactor_limit, reactor_limit],
            "overloaded_governing_limit": overloaded_governing_limit,
            "variant": variant,
            "overload_source": overload_source,
            "governing_option": governing_option if task_form == "governing_limit" else None,
            "governing_name": governing_name if task_form == "governing_limit" else None,
            "task_form": task_form,
            "boundary_index": boundary_index,
            "boundary_letter": boundary_letter,
            "probe_index": probe_index,
            "probe_letter": chr(65 + probe_index) if probe_index is not None else None,
            "probe_status": probe_status,
            "rule_mix_version": 3,
            "rule_mix": [variant, task_form, *(["phase_interference"] if phase_surcharge else [])],
            "proof_contract_version": ARCADE_FRACTURE_PROOF_CONTRACT_VERSION,
        },
    )
    encounter.validate()
    actual_overloads = [
        pos for pos, (load, bus_cap, _is_overloaded, phase) in enumerate(records)
        if load + (phase_surcharge if phase == active_phase else 0)
        > min(reactor_limit, bus_cap)
    ]
    if actual_overloads != [answer_index]:
        raise RuntimeError("Generated Fracture does not have exactly one dual-limit overload")
    return encounter


_CIPHER_WORDS = (
    "ASTRAL ARCHIVE", "SILENT NEBULA", "ORBITAL GATE", "LUNAR SIGNAL",
    "CELESTIAL ENGINE", "QUANTUM HORIZON", "ECLIPSE PROTOCOL",
    "STELLAR MEMORY", "VOID CARTOGRAPHY", "CHRONO RELAY",
    "PHOTON CASCADE", "GRAVITY WELL", "DARK MATTER",
    "INTERSTELLAR ARCHIVE", "CHRONOLOGICAL PARADOX",
    "ASTRAL OBSERVATORY", "TRANSMISSION PROTOCOL",
    "CELESTIAL NAVIGATION", "NEBULAR CARTOGRAPHY",
    "DIMENSIONAL ANCHOR", "ECLIPSE TRANSMISSION",
    "SINGULARITY ENGINE", "QUANTUM CONSTELLATION",
)
_CIPHER_PREFIXES = (
    "ASTRAL", "CELESTIAL", "QUANTUM", "STELLAR", "LUNAR", "ORBITAL",
    "NEBULAR", "COSMIC", "CHRONO", "INTERSTELLAR", "DIMENSIONAL",
    "GRAVITATIONAL", "ECLIPTIC", "SOLAR", "GALACTIC", "VOID",
    "PHOTON", "SINGULARITY", "ECLIPSE", "HYPERSPACE", "PULSAR",
    "MAGNETAR", "DARKMATTER", "SUPERNOVA", "ASTROPHYSICAL",
    "TRANSDIMENSIONAL", "STARDUST", "IONIC", "PLASMA",
    "ASTROMETRIC", "INTERGALACTIC", "EXTRASOLAR", "HYPERCHRONIC",
    "MULTIVERSAL", "SUBQUANTUM", "ELECTROMAGNETIC", "ASTROLOGICAL",
    "SUPRANOVA", "NEUTRINO", "HELIOSPHERIC", "MAGNETOSPHERIC",
    "PROTOPLANETARY", "COSMOGRAPHIC", "PHOTONIC", "NEBULOSITY",
    "ASTRODYNAMIC", "CHRONOSPHERIC", "LUMINESCENT", "PLANETARY",
    "SIDEREAL", "SPECTRAL", "TEMPORAL", "SPACETIME", "EXTRADIMENSIONAL",
    "PARALLACTIC", "GRAVITONIC", "SOLARWIND", "STELLARWIND",
)
_CIPHER_NOUNS = (
    "ARCHIVE", "RELAY", "OBSERVATORY", "CONSTELLATION", "HORIZON",
    "ENGINE", "PROTOCOL", "CARTOGRAPHY", "TRANSMISSION", "ANCHOR",
    "CATALOGUE", "BEACON", "MATRIX", "SINGULARITY", "GATEWAY",
    "CHRONICLE", "RESONANCE", "CATALYST", "ARRAY", "CONVERGENCE",
    "NEXUS", "FREQUENCY", "PARALLAX", "MEMORY", "SEQUENCE",
    "CORE", "EQUINOX", "VECTOR", "REACTOR", "MANIFOLD",
    "ARCHIPELAGO", "CIPHER", "LABYRINTH", "TELEMETRY", "CONDUIT",
    "SYNTHESIS", "CATACLYSM", "BLUEPRINT", "ALGORITHM", "ARCHITECTURE",
    "EXPERIMENT", "HYPOTHESIS", "OBSERVATION", "SIMULATION", "CATALOG",
    "REPOSITORY", "DYNAMICS", "EQUILIBRIUM", "SPECTRUM", "SPECTROGRAPH",
    "TELESCOPE", "NAVIGATOR", "STARFORGE", "WAYSTATION", "CHAMBER",
    "CORRIDOR", "SANCTUARY", "MONOLITH", "CONVERTER", "RESONATOR",
)
_EXPANDED_CIPHER_PHRASES = tuple(
    f"{prefix} {noun}"
    for prefix in _CIPHER_PREFIXES
    for noun in _CIPHER_NOUNS
)

_CIPHER_KEYS = (
    "ORION", "LYRA", "VEGA", "SIRIUS", "ANDROMEDA", "PULSAR", "ZENITH",
    "CASSIOPEIA", "SAGITTARIUS", "TRIANGULUM", "OBSERVATORY",
    "HYPERION", "PERSEIDS", "EQUATORIAL", "CONSTELLATION",
)


_CIPHER_INITIATE_PHRASES = (
    "NOVA", "STAR", "MOON", "ORBIT", "COMET", "SOLAR", "LUNAR",
    "ECHO", "RIFT", "DUSK", "DAWN", "GLOW", "VOID", "WAVE", "BEACON",
)


@lru_cache(maxsize=6)
def _cipher_phrase_pool(tier_rank: int) -> tuple[str, ...]:
    """Reuse the tier-specific immutable phrase pool across reroll attempts."""
    rank = max(0, min(5, int(tier_rank)))
    if rank == 0:
        return _CIPHER_INITIATE_PHRASES
    if rank == 1:
        minimum_letters, maximum_letters = 8, 12
    else:
        minimum_letters = max(7 + rank * 2, 10 + rank)
        maximum_letters = 12 + rank * 4
    return tuple(
        item for item in (*_CIPHER_WORDS, *_EXPANDED_CIPHER_PHRASES)
        if minimum_letters <= len(_letters_only(item)) <= maximum_letters
    )


@lru_cache(maxsize=6)
def _cipher_key_pool(tier_rank: int) -> tuple[str, ...]:
    """Reuse the tier-specific immutable key pool across reroll attempts."""
    rank = max(0, min(5, int(tier_rank)))
    return tuple(item for item in _CIPHER_KEYS if len(item) >= 3 + rank)


_CIPHER_KEY_CLUES = {
    "ORION": "the hunter constellation",
    "LYRA": "the constellation that contains Vega",
    "VEGA": "the bright star in Lyra",
    "SIRIUS": "the brightest star in the night sky",
    "ANDROMEDA": "the chained princess constellation",
    "PULSAR": "a rapidly rotating neutron star",
    "ZENITH": "the point directly overhead",
    "CASSIOPEIA": "the W-shaped northern constellation",
    "SAGITTARIUS": "the zodiac constellation pointing toward the Milky Way's center",
    "TRIANGULUM": "the small northern constellation named for a three-sided shape",
    "OBSERVATORY": "a facility for observing celestial objects",
    "HYPERION": "Saturn's irregularly shaped moon",
    "PERSEIDS": "the annual meteor shower that peaks in August",
    "EQUATORIAL": "relating to Earth's equator",
    "CONSTELLATION": "a named pattern of stars in the sky",
}


@lru_cache(maxsize=2048)
def _cipher_route_recovery_crib(ciphertext: str) -> str | None:
    """Find the same unique 3-rail crib while decrypting each candidate route once."""
    pre_transposition_letters = _letters_only(_rail_fence_decrypt(ciphertext, 3))
    route_outputs = {
        rails: _letters_only(_rail_fence_decrypt(ciphertext, rails))
        for rails in (2, 3, 4)
    }
    for prefix_length in range(4, min(9, len(pre_transposition_letters) + 1)):
        candidate_crib = pre_transposition_letters[:prefix_length]
        matching_routes = [
            rails for rails, decoded in route_outputs.items()
            if decoded.startswith(candidate_crib)
        ]
        if matching_routes == [3]:
            return candidate_crib
    return None


@lru_cache(maxsize=4096)
def _cipher_pre_transposition(plaintext: str, key: str, shift: int, key_offset: int) -> str:
    """Cache the deterministic Caesar/Vigenere intermediate used by advanced tasks."""
    return _vigenere_encrypt(_caesar_encrypt(plaintext, int(shift)), key, int(key_offset))


@lru_cache(maxsize=4096)
def _cipher_integrity_checksum(plaintext: str) -> int:
    """Cache the exact weighted checksum shared by advanced Cipher archetypes."""
    return sum((position + 1) * ord(char) for position, char in enumerate(plaintext)) % 997

def _letters_only(value: str) -> str:
    return "".join(char for char in value.upper() if "A" <= char <= "Z")


def _vigenere_encrypt(text: str, key: str, key_offset: int = 0) -> str:
    output = []
    key = _letters_only(key)
    cursor = int(key_offset) % len(key)
    for char in text:
        if "A" <= char <= "Z":
            shift = ord(key[cursor % len(key)]) - 65
            output.append(chr((ord(char) - 65 + shift) % 26 + 65))
            cursor += 1
        else:
            output.append(char)
    return "".join(output)


def _caesar_encrypt(text: str, shift: int) -> str:
    return "".join(
        chr((ord(char) - 65 + shift) % 26 + 65) if "A" <= char <= "Z" else char
        for char in text
    )


def _rail_fence_pattern(length: int, rails: int) -> list[int]:
    """Return the zigzag rail index for each letter position."""
    length = max(0, int(length))
    rails = int(rails)
    if length <= 1 or rails <= 1:
        return [0] * length
    rails = min(rails, length)
    pattern = []
    rail, direction = 0, 1
    for _ in range(length):
        pattern.append(rail)
        if rail == 0:
            direction = 1
        elif rail == rails - 1:
            direction = -1
        rail += direction
    return pattern


def _rail_fence_encrypt(value: str, rails: int) -> str:
    """Apply rail-fence transposition to letters, retaining separators."""
    chars = list(str(value))
    positions = [i for i, char in enumerate(chars) if "A" <= char.upper() <= "Z"]
    letters = [chars[i] for i in positions]
    if int(rails) <= 1 or len(letters) <= 1:
        return str(value)
    pattern = _rail_fence_pattern(len(letters), rails)
    order = sorted(range(len(letters)), key=lambda i: (pattern[i], i))
    for position, letter in zip(positions, (letters[i] for i in order)):
        chars[position] = letter
    return "".join(chars)


def _rail_fence_decrypt(value: str, rails: int) -> str:
    """Reverse rail-fence transposition, retaining spaces and suffixes."""
    chars = list(str(value))
    positions = [i for i, char in enumerate(chars) if "A" <= char.upper() <= "Z"]
    encrypted = [chars[i] for i in positions]
    if int(rails) <= 1 or len(encrypted) <= 1:
        return str(value)
    pattern = _rail_fence_pattern(len(encrypted), rails)
    order = sorted(range(len(encrypted)), key=lambda i: (pattern[i], i))
    restored = [""] * len(encrypted)
    for cipher_index, plain_index in enumerate(order):
        restored[plain_index] = encrypted[cipher_index]
    for position, letter in zip(positions, restored):
        chars[position] = letter
    return "".join(chars)


def decrypt_cipher_signal(ciphertext: str, key: str, shift: int, key_offset: int = 0, rail_fence_rails: int = 0) -> str:
    """Reverse rail-fence, Vigenere and Caesar layers in order."""
    ciphertext = _rail_fence_decrypt(str(ciphertext), int(rail_fence_rails or 0))
    normalized_key = _letters_only(key)
    if not normalized_key:
        raise ValueError("Cipher key must contain at least one letter")
    output = []
    cursor = int(key_offset) % len(normalized_key)
    for char in str(ciphertext):
        if "A" <= char.upper() <= "Z":
            key_shift = ord(normalized_key[cursor % len(normalized_key)]) - 65
            value = ord(char.upper()) - 65
            output.append(chr((value - key_shift) % 26 + 65))
            cursor += 1
        else:
            output.append(char)
    intermediate = "".join(output)
    normalized_shift = int(shift) % 26
    return "".join(
        chr((ord(char) - 65 - normalized_shift) % 26 + 65)
        if "A" <= char <= "Z" else char
        for char in intermediate
    )


def generate_cipher_encounter(
    seed: int | str, index: int = 0, difficulty: str = "adept",
    preferred_profile: str | None = None,
) -> Encounter:
    """Generate a layered Vigenere/Caesar ciphertext with a reproducible key clue."""
    rng = _stable_rng(seed, "cipher", index)
    tier = normalize_difficulty(difficulty)
    tier_rank = tuple(DIFFICULTY_ENCOUNTERS).index(tier)
    if tier_rank == 0:
        minimum_letters, maximum_letters = 4, 7
    elif tier_rank == 1:
        minimum_letters, maximum_letters = 8, 12
    else:
        minimum_letters = max(7 + tier_rank * 2, 10 + tier_rank)
        maximum_letters = 12 + tier_rank * 4
    phrase_pool = _cipher_phrase_pool(tier_rank)
    key_pool = _cipher_key_pool(tier_rank)
    phrase = rng.choice(phrase_pool or _CIPHER_WORDS)
    # Initiate teaches the same underlying cryptography through two clear
    # workloads: one Caesar layer or one repeating-key layer. Adept bridges
    # from disclosed methods to key clues and optional two-layer decoding.
    cipher_mode = (
        rng.choice(("caesar_only", "vigenere_only"))
        if tier_rank == 0
        else rng.choice(("vigenere_only", "classic_layers"))
        if tier_rank == 1
        else None
    )
    key = "A" if cipher_mode in {"caesar_only", "rail_fence_only"} else rng.choice(key_pool or list(_CIPHER_KEYS))
    shift_magnitude = rng.randint(1, 3) if tier_rank == 0 else rng.randint(2 + tier_rank, 5 + tier_rank)
    shift = (
        0 if cipher_mode in {"vigenere_only", "rail_fence_only"}
        else shift_magnitude if rng.choice((True, False)) else -shift_magnitude
    )
    key_offset = (
        rng.randrange(1, len(key)) if tier_rank >= 4
        else rng.randrange(len(key)) if tier_rank >= 2
        else 0
    )
    plaintext = phrase.upper()
    if tier_rank >= 3:
        plaintext += f"-{rng.randint(0, 99999):05d}"
    intermediate = _caesar_encrypt(plaintext, shift)
    rail_fence_rails = (
        2 if cipher_mode == "rail_fence_only"
        else 3 if preferred_profile == "rail_fence_route_recovery"
        else 3 if tier_rank >= 3 and rng.choice((True, False))
        else 0
    )
    ciphertext = _vigenere_encrypt(intermediate, key, key_offset)
    if rail_fence_rails:
        ciphertext = _rail_fence_encrypt(ciphertext, rail_fence_rails)
    key_length = len(key)
    key_clue = _CIPHER_KEY_CLUES.get(key, "")
    if cipher_mode == "caesar_only":
        method_lines = f"Method: Caesar shift by {shift}.\n"
        decode_instruction = "Undo the Caesar shift; enter the exact decoded phrase only."
        explanation_text = "Undo the listed Caesar shift to recover the original phrase."
        observation_hint = "A Caesar shift moves every letter by the same signed amount."
        reasoning_hint = "Undo the listed Caesar shift; do not apply a repeating key."
        guidance_hint = "This is a Caesar-only signal. Reverse the listed shift."
        key_length_line = ""
    elif cipher_mode == "vigenere_only":
        key_copy = (
            f"Key: {key}.\n"
            if tier_rank == 0
            else f"Key clue: {key_clue}.\n"
        )
        method_lines = "Method: repeating-key Vigenere.\n" + key_copy
        decode_instruction = "Undo the repeating-key Vigenere layer; enter the exact decoded phrase only."
        explanation_text = f"Use the repeating key {key} to reverse the Vigenere layer and recover the phrase."
        observation_hint = (
            "Repeat the provided key over letters only; spaces do not advance the key."
            if tier_rank == 0
            else "Use the clue to identify the repeating key; spaces do not advance its position."
        )
        reasoning_hint = "Repeat the key over letters only, then reverse the Vigenere shifts."
        guidance_hint = (
            f"The repeating key is shown: {key}."
            if tier_rank == 0
            else "Use the key clue to identify the repeating key."
        )
        key_length_line = f"Key length: {key_length} letters.\n"
    elif cipher_mode == "rail_fence_only":
        method_lines = "Method: 2-rail fence transposition.\n"
        decode_instruction = "Reverse the 2-rail fence transposition; enter the exact decoded phrase only."
        explanation_text = "Undo the 2-rail fence transposition to recover the original phrase."
        observation_hint = "The letters alternate between the top and bottom rail; spaces stay in their original positions."
        reasoning_hint = "Separate the alternating top-rail and bottom-rail letters, then interleave them."
        guidance_hint = "Use the two alternating rows to restore the original letter order."
        key_length_line = ""
    else:
        method_lines = (
            f"Key clue: {key_clue}.\n"
            f"Second layer: Caesar shift by {shift}.\n"
        )
        decode_instruction = (
            "Reverse rail-fence first, then Vigenere, then Caesar; enter the exact decoded phrase only."
            if rail_fence_rails
            else "Reverse Vigenere first, then Caesar; enter the exact decoded phrase only."
        )
        explanation_text = (
            f"The key is {key}; "
            + ("reverse the 3-rail transposition first, then Vigenere; " if rail_fence_rails else "")
            + f"reverse Caesar shift {shift} last."
        )
        observation_hint = "Count only letters when aligning the repeating key; spaces do not advance the key."
        reasoning_hint = (
            "Undo the rail-fence zigzag first, then reverse Vigenere and Caesar."
            if rail_fence_rails
            else "Reverse the Vigenere layer first, then undo the Caesar shift."
        )
        guidance_hint = f"The key has {key_length} letters and is {key_clue}."
        key_length_line = f"Key length: {key_length} letters.\n"
    distractors = set()
    while len(distractors) < 3:
        candidate = rng.choice(phrase_pool)
        if candidate != plaintext:
            distractors.add(candidate)
    options = list(distractors) + [plaintext]
    rng.shuffle(options)
    answer = plaintext
    prompt = (
        "CIPHER WORKBENCH / SIGNAL DECODING\n"
        f"Ciphertext: {ciphertext}\n"
        + key_length_line
        + (f"Key alignment: begin at position {key_offset + 1}, then wrap through the key.\n" if tier_rank >= 2 else "")
        + method_lines
        + ("Rail-fence layer: 3-rail zigzag, applied last; reverse it first.\n" if rail_fence_rails == 3 else "")
        + decode_instruction
    )
    encounter = Encounter(
        encounter_id=f"CIP-{index + 1:02d}",
        game="cipher",
        prompt=prompt,
        answer=answer,
        options=tuple(options),
        explanation=explanation_text,
        observation_hint=observation_hint,
        reasoning_hint=reasoning_hint,
        guidance_hint=guidance_hint,
        mechanic="layered_vigenere_caesar",
        metadata={
            "ciphertext": ciphertext, "key": key, "key_length": key_length,
            "minimum_plaintext_letters": minimum_letters,
            "maximum_plaintext_letters": maximum_letters,
            "key_offset": key_offset,
            "caesar_shift": shift, "plaintext": plaintext, "intermediate": intermediate,
            # The decoded payload itself remains exact and machine-stable. These
            # aliases cover common explicit ways players identify that payload.
            "semantic_answer_aliases": [
                f"DECODED MESSAGE: {plaintext}",
                f"THE DECODED PHRASE IS {plaintext}",
                f"THE SIGNAL READS {plaintext}",
            ],
            "required_first_line_aliases": [
                plaintext,
                f"DECODED MESSAGE: {plaintext}",
                f"THE DECODED PHRASE IS {plaintext}",
                f"THE SIGNAL READS {plaintext}",
            ] if tier_rank >= 3 else [],
            "required_first_line": plaintext if tier_rank >= 3 else None,
            "rail_fence_rails": rail_fence_rails,
            "variant": (
                cipher_mode if cipher_mode else
                "rail_fence_vigenere_caesar" if rail_fence_rails else "signed_caesar_after_vigenere"
            ),
            "cipher_mode": cipher_mode,
            "method_disclosed": method_lines.startswith("Method:"),
            "key_disclosed": f"Key: {key}.\n" in method_lines,
            "rule_mix_version": 2,
            "rule_mix": [
                *([ "vigenere"] if cipher_mode in {None, "vigenere_only"} else []),
                *([ "caesar"] if cipher_mode in {None, "caesar_only"} else []),
                *(["key_alignment"] if tier_rank >= 2 else []),
                *(["numeric_suffix"] if tier_rank >= 3 else []),
                *(["rail_fence_transposition"] if rail_fence_rails else []),
            ],
            "requires_explanation": tier_rank >= 1,
            "minimum_explanation_words": 0 if tier_rank == 0 else (50 if tier_rank == 5 else 4 + tier_rank * 10),
            "max_explanation_words": 70 if tier_rank >= 3 else None,
            "required_evidence": [key, str(shift), str(key_offset + 1)] if tier_rank >= 3 else [],
            "tier_rank": tier_rank,
        },
    )
    encounter.validate()
    return encounter


_RAID_INTENTS = ("CHARGE", "GUARD", "CHANNEL")
_RAID_DOCTRINES = (
    (
        "Fortress Counter",
        {"CHARGE": "defend", "GUARD": "attack", "CHANNEL": "skill"},
        "Brace against CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill",
    ),
    (
        "Disruption Breach",
        {"CHARGE": "interrupt", "GUARD": "attack", "CHANNEL": "skill"},
        "Interrupt CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill",
    ),
    (
        "Overload Reversal",
        {"CHARGE": "skill", "GUARD": "attack", "CHANNEL": "interrupt"},
        "Use a charged skill against CHARGE, strike during GUARD, and interrupt CHANNEL",
    ),
    (
        "Precision Guard",
        {"CHARGE": "defend", "GUARD": "skill", "CHANNEL": "interrupt"},
        "Defend against CHARGE, use a charged skill during GUARD, and interrupt CHANNEL",
    ),
)
_RAID_WARDENS = (
    "The Hollow Regent", "Vesper-9", "The Glass Sovereign", "Null Archivist",
    "The Ashen Executor", "Chronos Warden", "The Pale Cartographer",
    "Oblivion Engine", "The Fracture King", "The Silent Matriarch",
    "The Starless Judge", "Axiom Devourer", "The Rift Colossus",
    "The Drowned Oracle", "The Last Astronomer", "The Umbral Marshal",
    "The Shattered Saint", "The Paradox Beast", "The Infinite Maw",
    "The Eclipse Curator", "The Entropy Knight", "The Celestial Tyrant",
    "The Memory Eater", "The Quantum Herald", "The Void Sovereign",
)
_RAID_ARENAS = (
    "a collapsing observatory", "the drowned archive", "a fractured moon",
    "the inverted citadel", "a silent orbital foundry", "the eclipse chamber",
    "a gravity-warped library", "the prism cathedral", "a derelict starship",
    "the event-horizon bridge", "a frozen reactor vault", "the nebula forge",
    "the shattered ringworld", "a mirror dimension", "the chronal prison",
    "the last beacon station", "a submerged engine hall", "the void garden",
    "the broken constellation", "the singularity platform",
)
_RAID_ANOMALIES = (
    "gravity reverses after each telegraph", "the arena leaks unstable energy",
    "visibility is reduced by spectral interference", "the floor shifts between turns",
    "chronal echoes repeat the previous intent", "the reactor periodically surges",
    "the Warden's signals arrive out of phase", "dimensional static masks weak signals",
    "the arena drains unused energy", "the party's formation is under pressure",
    "the core emits misleading decoy pulses", "the battlefield distorts distance",
    "residual energy amplifies the next strike", "the Warden is protected by a phase veil",
    "the environment destabilizes after every missed response",
)


def question_space_estimate(game: str, difficulty: str = "impossible") -> int:
    """Return a conservative theoretical upper bound for generated variants.

    These are combinatorial design-space estimates, not a claim that every
    possible variant has been materialized or hand-authored.
    """
    tier = normalize_difficulty(difficulty)
    rank = tuple(DIFFICULTY_ENCOUNTERS).index(tier)
    if game == "paradox":
        events = 4 + rank
        minimum_gap = 2 + rank
        pair_count = sum(events - gap for gap in range(minimum_gap, events))
        # One ordered event chain, three sampled true relations, then a
        # shuffle of the four displayed statements.
        relay_edge_bound = 3 * events + 2 * rank if rank >= 2 else 0
        relay_variants = 3 ** relay_edge_bound if rank >= 2 else 1
        source_reliability_variants = 2 if rank >= 1 else 1
        return (
            math.perm(99, events) * math.perm(pair_count, 3)
            * math.factorial(4) * relay_variants * source_reliability_variants
        )
    if game == "fracture":
        links = 3 + rank
        # Global reactor limit × two variant families × per-link bus-cap
        # choices × safe load choices × overloaded-link evidence choices.
        safe_link_pairs = 25 * 42
        overload_pair_bound = 9 * 35
        return (
            29 * 2 * (safe_link_pairs ** (links - 1))
            * overload_pair_bound * math.factorial(links)
        )
    if game == "cipher":
        phrases = _cipher_phrase_pool(rank)
        keys = _cipher_key_pool(rank)
        if rank == 0:
            # Caesar has six signed shifts; Vigenere has one disclosed key
            # choice and no Caesar layer.
            return max(1, len(phrases)) * (6 + len(keys))
        shift_variants = 8
        if rank == 1:
            # Adept chooses Vigenere-only or a two-layer Vigenere/Caesar path.
            return max(1, len(phrases)) * max(1, len(keys)) * (1 + shift_variants)
        suffix_variants = 100000 if rank >= 3 else 1
        alignment_variants = sum(len(key) for key in keys) if rank >= 2 else len(keys)
        transposition_variants = 2 if rank >= 3 else 1
        return (
            max(1, len(phrases)) * suffix_variants
            * max(1, alignment_variants) * shift_variants * transposition_variants
        )
    if game == "raid":
        protocol_variants = (3 * 2 * 4) if rank == 5 else (3 if rank >= 2 else 1)
        boss_health_variants = 1 if rank == 0 else 3
        energy_rule_variants = 2 if rank >= 2 else 1
        anomaly_variants = 1 if rank == 0 else len(_RAID_ANOMALIES)
        doctrine_variants = len(_RAID_DOCTRINES[:2]) if rank == 0 else len(_RAID_DOCTRINES)
        return (
            900000 * len(_RAID_WARDENS) * len(_RAID_ARENAS)
            * anomaly_variants * doctrine_variants
            * math.factorial(3) * boss_health_variants * protocol_variants
            * energy_rule_variants
        )
    raise ValueError(f"Unknown Arcade game: {game}")


def generate_raid_encounter(seed: int | str, index: int = 0, difficulty: str = "adept") -> Encounter:
    """Create a short tactical boss phase with a deterministic three-turn intent cycle."""
    rng = _stable_rng(seed, "raid", index)
    tier = normalize_difficulty(difficulty)
    rank = tuple(DIFFICULTY_ENCOUNTERS).index(tier)
    intents = list(_RAID_INTENTS)
    rng.shuffle(intents)
    # Initiate is deliberately forgiving: even the two weakest correct
    # responses (28 + 36) defeat a 56-HP Warden. Higher tiers require all
    # three doctrine responses and progressively add tactical modifiers.
    boss_hp = 56 if rank == 0 else 88 + (rank - 1) * 4 + rng.randint(0, 2)
    player_hp = 100 - rank * 3
    energy = 2 + (1 if rank >= 3 else 0)
    incident_code = rng.randint(100000, 999999)
    warden = rng.choice(_RAID_WARDENS)
    arena = rng.choice(_RAID_ARENAS)
    anomaly = rng.choice(_RAID_ANOMALIES) if rank >= 1 else None
    sequence = " → ".join(intents)
    doctrine_name, base_solution, directive = (
        rng.choice(_RAID_DOCTRINES[:2]) if rank == 0
        else rng.choice(_RAID_DOCTRINES)
    )
    energy_rule = "interrupt_refund" if rank >= 2 and rng.choice((True, False)) else "standard"
    solution = dict(base_solution)
    response_override = None
    override_line = ""
    if rank >= 2:
        response_override = tuple(sorted(rng.sample(_RAID_INTENTS, 2)))
        left, right = response_override
        solution[left], solution[right] = solution[right], solution[left]
        override_line = f"RESPONSE OVERRIDE: exchange the responses for {left} and {right}."
    doctrine_directive = directive
    beginner_response_key = (
        f"BEGINNER KEY: CHARGE → {solution['CHARGE'].upper()}; "
        f"GUARD → {solution['GUARD'].upper()}; CHANNEL → {solution['CHANNEL'].upper()}.\n"
        if rank == 0 else ""
    )
    encoded_protocol = None
    if rank == 5:
        action_codes = {"attack": 0, "defend": 1, "skill": 2, "interrupt": 3}
        multiplier = rng.choice((1, 3))
        offset = rng.randrange(4)
        encoded_protocol = {
            intent: (multiplier * action_codes[base_solution[intent]] + offset) % 4
            for intent in ("CHARGE", "GUARD", "CHANNEL")
        }
        doctrine_directive = (
            f"Encoded doctrine protocol: CHARGE={encoded_protocol['CHARGE']}, "
            f"GUARD={encoded_protocol['GUARD']}, CHANNEL={encoded_protocol['CHANNEL']}. "
            f"Decode each value with x = {multiplier} × (y - {offset}) mod 4. "
            "Action key: 0=ATTACK, 1=DEFEND, 2=SKILL, 3=INTERRUPT"
        )
    encounter = Encounter(
        encounter_id=f"RAID-{index + 1:02d}",
        game="raid",
        prompt=(
            "ASTRAL RAID / TACTICAL INCIDENT\n"
            f"Incident {incident_code} · Hostile: {warden}. Arena: {arena}.\n"
            f"Party integrity: {player_hp} · Warden integrity: {boss_hp} · Skill energy: {energy}.\n"
            + (f"Environmental anomaly: {anomaly}.\n" if rank >= 1 else "")
            + f"Telegraphed sequence: {sequence}.\n"
            f"Doctrine: {doctrine_name} — {doctrine_directive}.\n"
            + beginner_response_key
            + (f"{override_line}\n" if override_line else "")
            + (
                "ENERGY RULE: a successful INTERRUPT restores 1 skill energy (up to the starting cap).\n"
                if energy_rule == "interrupt_refund" else ""
            )
            + (
                "Choose the doctrine response for each intent; two correct strikes can end this easy phase early."
                if rank == 0 else
                "Match each intent to the adjusted response; plan all three turns and conserve energy."
            )
        ),
        answer="TACTICAL VICTORY",
        options=("TACTICAL VICTORY", "TACTICAL FAILURE"),
        explanation="The Warden was defeated while the party retained integrity.",
        observation_hint=f"Apply the {doctrine_name} doctrine to the full telegraphed sequence, not just the current intent.",
        reasoning_hint=(
            f"Doctrine mapping: CHARGE → {solution['CHARGE']}; "
            f"GUARD → {solution['GUARD']}; CHANNEL → {solution['CHANNEL']}."
        ),
        guidance_hint=f"Reserve skill energy for the {next(intent for intent, action in solution.items() if action == 'skill')} response.",
        mechanic="three_turn_boss_phase",
        metadata={
            "intents": intents,
            "incident_code": incident_code,
            "encoded_protocol": encoded_protocol,
            "protocol_multiplier": multiplier if rank == 5 else None,
            "protocol_offset": offset if rank == 5 else None,
            "warden": warden,
            "arena": arena,
            "anomaly": anomaly,
            "doctrine": doctrine_name,
            "solution": solution,
            "base_solution": base_solution,
            "response_override": response_override,
            "rule_modifier": "response_exchange" if response_override else None,
            "energy_rule": energy_rule,
            "rule_mix_version": 2,
            "rule_mix": [
                *(["response_exchange"] if response_override else ["base_doctrine"]),
                *(["encoded_doctrine"] if encoded_protocol else ["direct_doctrine"]),
                *(["interrupt_energy_refund"] if energy_rule == "interrupt_refund" else []),
            ],
            "boss_hp": boss_hp,
            "player_hp": player_hp,
            "energy": energy,
            "turns": 3,
            "required_correct_strikes": 2 if rank == 0 else 3,
            "tier_rank": rank,
            "semantic_answer_aliases": [
                "THE PARTY SURVIVES AND THE WARDEN FALLS",
                "THE WARDEN FALLS WHILE THE PARTY SURVIVES",
                "VICTORY WITH PARTY INTEGRITY",
            ],
        },
    )
    encounter.validate()
    return encounter


def resolve_raid_turn(encounter: Encounter, state: dict, action: str, *, targeted: bool = False) -> dict:
    """Resolve a tactical turn against the encounter's generated doctrine."""
    if encounter.game != "raid":
        raise ValueError("Raid resolver requires a Raid encounter")
    action = str(action or "").strip().lower()
    if action not in {"attack", "defend", "skill", "interrupt"}:
        raise ValueError("Unknown Raid action")
    current = dict(state)
    current["log"] = list(state.get("log", []))
    if current.get("finished"):
        raise ValueError("Raid phase has already ended")
    turn = int(current.get("turn", 0))
    if turn >= 3:
        raise ValueError("Raid phase has no remaining turns")
    if action == "attack" and not targeted:
        raise ValueError("Target the Warden before attacking")
    if action == "skill" and int(current.get("energy", 0)) < 1:
        raise ValueError("Not enough skill energy")

    intent = encounter.metadata["intents"][turn]
    pending_damage = int(current.get("pending_damage", 0) or 0)
    if pending_damage:
        current["boss_hp"] -= pending_damage
        current["log"].append(f"Carry-over damage resolved before turn {turn + 1}: Warden integrity -{pending_damage}.")
        current["pending_damage"] = 0
        if current["boss_hp"] <= 0 and current["player_hp"] > 0:
            current["turn"] = turn + 1
            current["victory"] = True
            current["defeat"] = False
            current["finished"] = True
            current["coordinate_bonus"] = False
            return current
    solution = encounter.metadata.get("solution", {
        "CHARGE": "defend", "GUARD": "attack", "CHANNEL": "skill",
    })
    expected_action = solution.get(intent)
    tier_rank = int(encounter.metadata.get("tier_rank", 0))
    charge_damage = 25 + tier_rank * 4
    channel_damage = 30 + tier_rank * 5
    bonus = 8 if current.get("coordinate_bonus") else 0
    line = f"Turn {turn + 1}: {action.upper()} against {intent}."

    if action == "skill":
        current["energy"] -= 1
    if action == expected_action:
        strike_damage = {
            "attack": 40,
            "defend": 28,
            "skill": 46,
            "interrupt": 36,
        }[action] + bonus
        current["boss_hp"] -= strike_damage
        current["log"].append(
            line + f" Doctrine matched. Warden integrity -{strike_damage}."
        )
        if action == "interrupt" and encounter.metadata.get("carryover_rule") == "interrupt_stagger":
            delayed = int(encounter.metadata.get("carryover_damage", 12))
            current["pending_damage"] = delayed
            current["log"].append(f"Interrupt stagger queued {delayed} carry-over damage for the next turn.")
        if action == "interrupt" and encounter.metadata.get("energy_rule") == "interrupt_refund":
            energy_cap = int(encounter.metadata.get("energy", current.get("energy", 0)))
            previous_energy = int(current.get("energy", 0))
            current["energy"] = min(energy_cap, previous_energy + 1)
            if current["energy"] > previous_energy:
                current["log"].append("Successful interrupt restored 1 skill energy.")
    elif intent == "CHARGE":
        current["player_hp"] -= charge_damage
        current["log"].append(line + f" Charge resolved; party integrity -{charge_damage}.")
    elif intent == "CHANNEL":
        current["player_hp"] -= channel_damage
        current["log"].append(line + f" Channel resolved; party integrity -{channel_damage}.")
    else:
        current["boss_hp"] += 12
        current["log"].append(line + " The Warden recovered 12 integrity.")

    current["coordinate_bonus"] = False
    current["turn"] = turn + 1
    current["victory"] = current["boss_hp"] <= 0 and current["player_hp"] > 0
    current["defeat"] = current["player_hp"] <= 0 or (
        current["turn"] >= 3 and not current["victory"]
    )
    current["finished"] = bool(current["victory"] or current["defeat"])
    return current


def adapt_legacy_encounter(game: str, payload: Iterable, index: int = 0) -> Encounter:
    """Wrap a legacy (prompt, answer, options, explanation) puzzle safely."""
    prompt, answer, options, explanation = payload
    options = tuple(str(value) for value in options)
    encounter = Encounter(
        encounter_id=f"{game.upper()}-{index + 1:02d}",
        game=game,
        prompt=str(prompt),
        answer=str(answer),
        options=options,
        explanation=str(explanation),
        observation_hint="Inspect the visible clues before choosing.",
        reasoning_hint="Compare the available choices against every stated rule.",
        guidance_hint="Eliminate choices that violate a stated constraint.",
        mechanic=f"{game}_legacy_adapter",
    )
    encounter.validate()
    return encounter


def _checkpoint_value(value):
    """Convert nested metadata into values accepted by the player-save JSON store."""
    if isinstance(value, dict):
        return {str(key): _checkpoint_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_checkpoint_value(item) for item in value]
    if isinstance(value, set):
        return [_checkpoint_value(item) for item in sorted(value, key=str)]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


@dataclass
class ArcadeSession:
    """Single-owner encounter sequence with retry-safe state transitions."""

    game: str
    difficulty: str
    seed: str
    encounters: tuple[Encounter, ...]
    current_index: int = 0
    attempts: int = 0
    wrong_answers: int = 0
    correct_answers: int = 0
    hint_usage: dict[int, list[str]] = field(default_factory=dict)
    action_count: int = 0
    ai_assist_count: int = 0
    ai_assist_encounters: list[int] = field(default_factory=list)
    encounter_attempts: dict[int, int] = field(default_factory=dict)
    adaptive_mode: str = "steady"
    adaptive_first_try_streak: int = 0
    results: list[bool] = field(default_factory=list)
    finished: bool = False
    generator_version: int = ARCADE_GENERATOR_VERSION
    answer_contract_version: int = ARCADE_ANSWER_CONTRACT_VERSION

    def __post_init__(self) -> None:
        self.generator_version = int(self.generator_version)
        self.answer_contract_version = int(self.answer_contract_version)
        if self.generator_version < 1 or self.generator_version > ARCADE_GENERATOR_VERSION:
            raise ValueError("Unsupported Arcade generator version")
        if self.answer_contract_version < 1 or self.answer_contract_version > ARCADE_ANSWER_CONTRACT_VERSION:
            raise ValueError("Unsupported Arcade answer contract version")
        self.difficulty = normalize_difficulty(self.difficulty)
        if len(self.encounters) != encounter_count(self.difficulty):
            raise ValueError("Session encounter count does not match its difficulty")
        if not self.encounters:
            raise ValueError("A session must contain at least one encounter")
        for encounter in self.encounters:
            encounter.validate()
            if encounter.game != self.game:
                raise ValueError("Session contains an encounter for another game")

    def claim_ai_assist(self) -> bool:
        """Consume one optional hint-polish slot (two per session, one per encounter)."""
        if self.finished or self.current is None or self.ai_assist_count >= 2:
            return False
        if self.current_index in self.ai_assist_encounters:
            return False
        self.ai_assist_count += 1
        self.ai_assist_encounters.append(self.current_index)
        return True

    @property
    def current(self) -> Encounter | None:
        if self.finished or self.current_index >= len(self.encounters):
            return None
        return self.encounters[self.current_index]

    @property
    def progress(self) -> tuple[int, int]:
        return (self.current_index, len(self.encounters))

    def to_checkpoint(self) -> dict:
        """Serialize the full question sequence and scoring state for safe resume."""
        return {
            "game": self.game,
            "difficulty": self.difficulty,
            "seed": self.seed,
            "generator_version": self.generator_version,
            "answer_contract_version": self.answer_contract_version,
            "encounters": [
                {
                    "encounter_id": item.encounter_id,
                    "game": item.game,
                    "prompt": item.prompt,
                    "answer": item.answer,
                    "options": list(item.options),
                    "explanation": item.explanation,
                    "observation_hint": item.observation_hint,
                    "reasoning_hint": item.reasoning_hint,
                    "guidance_hint": item.guidance_hint,
                    "mechanic": item.mechanic,
                    "metadata": _checkpoint_value(item.metadata),
                }
                for item in self.encounters
            ],
            "current_index": self.current_index,
            "attempts": self.attempts,
            "wrong_answers": self.wrong_answers,
            "correct_answers": self.correct_answers,
            "hint_usage": {str(key): list(value) for key, value in self.hint_usage.items()},
            "action_count": self.action_count,
            "ai_assist_count": self.ai_assist_count,
            "ai_assist_encounters": list(self.ai_assist_encounters),
            "encounter_attempts": {str(key): int(value) for key, value in self.encounter_attempts.items()},
            "adaptive_mode": self.adaptive_mode,
            "adaptive_first_try_streak": self.adaptive_first_try_streak,
            "results": list(self.results),
            "finished": self.finished,
        }

    @classmethod
    def from_checkpoint(cls, payload: dict) -> "ArcadeSession":
        """Rebuild a validated session from a player-save checkpoint."""
        if not isinstance(payload, dict) or not isinstance(payload.get("encounters"), list):
            raise ValueError("Invalid Arcade session checkpoint")
        encounters = []
        for item in payload["encounters"]:
            if not isinstance(item, dict):
                raise ValueError("Invalid Arcade encounter checkpoint")
            encounter = Encounter(
                encounter_id=str(item.get("encounter_id", "")),
                game=str(item.get("game", "")),
                prompt=str(item.get("prompt", "")),
                answer=str(item.get("answer", "")),
                options=tuple(str(value) for value in item.get("options", ())),
                explanation=str(item.get("explanation", "")),
                observation_hint=str(item.get("observation_hint", "")),
                reasoning_hint=str(item.get("reasoning_hint", "")),
                guidance_hint=str(item.get("guidance_hint", "")),
                mechanic=str(item.get("mechanic", "")),
                metadata=item.get("metadata") if isinstance(item.get("metadata"), dict) else {},
            )
            encounter.validate()
            encounters.append(encounter)
        # Pre-versioned player saves are legacy v1. Never regenerate their
        # already-serialized encounters using today's generator.
        generator_version = int(payload.get("generator_version", 1))
        answer_contract_version = int(payload.get("answer_contract_version", 1))
        if generator_version < 1 or generator_version > ARCADE_GENERATOR_VERSION:
            raise ValueError("Unsupported Arcade generator version")
        if answer_contract_version < 1 or answer_contract_version > ARCADE_ANSWER_CONTRACT_VERSION:
            raise ValueError("Unsupported Arcade answer contract version")
        session = cls(
            game=str(payload.get("game", "")),
            difficulty=str(payload.get("difficulty", "adept")),
            seed=str(payload.get("seed", "")),
            encounters=tuple(encounters),
            generator_version=generator_version,
            answer_contract_version=answer_contract_version,
        )
        session.current_index = int(payload.get("current_index", 0))
        if not 0 <= session.current_index <= len(session.encounters):
            raise ValueError("Arcade checkpoint progress is out of range")
        session.attempts = max(0, int(payload.get("attempts", 0)))
        session.wrong_answers = max(0, int(payload.get("wrong_answers", 0)))
        session.correct_answers = max(0, int(payload.get("correct_answers", 0)))
        hint_usage = payload.get("hint_usage")
        session.hint_usage = (
            {int(key): [str(value) for value in values if str(value) in {"observation", "reasoning", "guidance"}]
             for key, values in hint_usage.items() if str(key).isdigit() and isinstance(values, list)}
            if isinstance(hint_usage, dict) else {}
        )
        session.action_count = max(0, int(payload.get("action_count", 0)))
        session.ai_assist_count = min(2, max(0, int(payload.get("ai_assist_count", 0))))
        raw_ai_encounters = payload.get("ai_assist_encounters", [])
        if isinstance(raw_ai_encounters, list):
            session.ai_assist_encounters = sorted({
                int(index) for index in raw_ai_encounters
                if str(index).isdigit() and 0 <= int(index) < len(session.encounters)
            })[:2]
        else:
            session.ai_assist_encounters = []
        session.ai_assist_count = min(session.ai_assist_count, len(session.ai_assist_encounters))
        raw_attempts = payload.get("encounter_attempts", {})
        session.encounter_attempts = (
            {int(key): max(0, int(value)) for key, value in raw_attempts.items()
             if str(key).isdigit() and 0 <= int(key) < len(session.encounters)}
            if isinstance(raw_attempts, dict) else {}
        )
        session.adaptive_mode = str(payload.get("adaptive_mode", "steady"))
        if session.adaptive_mode not in {"steady", "support", "stretch"}:
            session.adaptive_mode = "steady"
        session.adaptive_first_try_streak = min(3, max(0, int(payload.get("adaptive_first_try_streak", 0))))
        session.results = [bool(value) for value in payload.get("results", [])]
        session.finished = bool(payload.get("finished", False))
        if session.finished or session.current_index >= len(session.encounters):
            raise ValueError("Completed Arcade sessions cannot be resumed")
        if session.correct_answers != session.current_index:
            raise ValueError("Arcade checkpoint answers do not match its progress")
        return session

    def submit(self, answer: object, *, require_explanation: bool = False, proof_locale: str = "en") -> dict:
        """Record one attempt; incorrect answers preserve the current encounter."""
        if self.finished or self.current is None:
            return {"accepted": False, "reason": "session_finished", "finished": True}
        encounter_index = self.current_index
        encounter_attempt = self.encounter_attempts.get(encounter_index, 0) + 1
        self.encounter_attempts[encounter_index] = encounter_attempt
        self.action_count += 1
        self.attempts += 1
        accepted = _semantic_answer_candidates(self.current)
        candidate = normalize_semantic_answer(answer)
        raw_candidate = unicodedata.normalize(
            "NFKC", str(answer or "")
        ).strip().casefold()
        # Accept an explicitly equivalent conclusion followed by an explanation.
        # This is deterministic metadata matching, not fuzzy/AI grading.
        matched_core = next((
            item for item in accepted
            if candidate == item
            or (
                candidate.startswith(item)
                and candidate[len(item):].startswith((" ", ".", ",", ";", ":", "\n"))
            )
        ), None)
        if matched_core:
            # Keep line breaks intact: Impossible certificates must occupy
            # standalone lines and are checked as exact proof objects.
            core_pattern = r"^\s*" + r"\s+".join(
                re.escape(token) for token in matched_core.split()
            ) + r"(?=$|[\s.,;:])"
            raw_match = re.match(core_pattern, raw_candidate, flags=re.IGNORECASE)
            explanation = (
                raw_candidate[raw_match.end():].lstrip(" .,:;!?-")
                if raw_match else candidate[len(matched_core):].lstrip(" .,:;!?-")
            )
        else:
            explanation = ""
        # Answer-first means prose is optional, not that supplied evidence is
        # ignored. Validate a player's explanation when they choose to include
        # one, while accepting a plain answer without a hidden format requirement.
        requires_explanation = bool(
            self.current.metadata.get("requires_explanation")
            and explanation.strip()
        )
        minimum_words = max(4, int(self.current.metadata.get("minimum_explanation_words", 4)))
        # Certificate lines are machine-checkable evidence, not prose. Keep
        # them out of the word count so players cannot satisfy the proof limit
        # by pasting a long PATH/AUDIT/DECRYPTION payload.
        proof_body = "\n".join(
            line for line in explanation.splitlines()
            if not re.match(r"^\s*(?:PATH:|AUDIT:|OVERLOAD:|DECRYPTION:)", line, re.IGNORECASE)
        ).strip()
        locale = str(proof_locale or "en").lower()
        maximum_words = self.current.metadata.get("max_explanation_words")
        if locale in {"ja", "zh-cn"}:
            # Japanese and Chinese do not delimit words with spaces. Count
            # meaningful CJK characters and convert the English word budget
            # to a language-appropriate character budget.
            cjk_pattern = r"[\u3040-\u30ff\u3400-\u9fff]" if locale == "ja" else r"[\u4e00-\u9fff]"
            cjk_count = len(re.findall(cjk_pattern, proof_body))
            latin_words = len(re.findall(r"[a-z0-9]+", proof_body, re.IGNORECASE))
            proof_length = cjk_count + latin_words * (2 if locale == "ja" else 3)
            multiplier = 2.5 if locale == "ja" else 3
            minimum_length = math.ceil(minimum_words * multiplier)
            maximum_length = (
                math.floor(int(maximum_words) * multiplier)
                if maximum_words is not None else None
            )
        elif locale == "vi":
            # Vietnamese text separates syllables with spaces; this counts
            # whitespace-delimited tiếng, not linguistically segmented words.
            proof_length = len(proof_body.split())
            minimum_length = minimum_words
            maximum_length = int(maximum_words) if maximum_words is not None else None
        else:
            # English, Hindi and Korean use whitespace-delimited proof units.
            proof_length = len(proof_body.split())
            minimum_length = minimum_words
            maximum_length = int(maximum_words) if maximum_words is not None else None
        explanation_valid = proof_length >= minimum_length and (
            maximum_length is None or proof_length <= maximum_length
        )
        required_events = self.current.metadata.get("required_intermediate_events", ())
        if required_events:
            # Impossible Paradox may use any valid route through the graph.
            # The prose must explain the intermediate nodes from that exact
            # submitted route; lower tiers retain their lighter threshold.
            if int(self.current.metadata.get("tier_rank", 0)) >= 5 and self.current.game == "paradox":
                submitted_path = _paradox_certificate_path(self.current, explanation)
                evidence_check = bool(submitted_path) and all(
                    _contains_required_evidence(proof_body, event)
                    for event in submitted_path[1:-1]
                )
            elif int(self.current.metadata.get("tier_rank", 0)) >= 5:
                evidence_check = all(
                    _contains_required_evidence(proof_body, event) for event in required_events
                )
            else:
                evidence_check = any(
                    _contains_required_evidence(proof_body, event) for event in required_events
                )
            explanation_valid = explanation_valid and evidence_check
        required_evidence = self.current.metadata.get("required_evidence", ())
        if required_evidence:
            explanation_valid = explanation_valid and all(
                _contains_required_evidence(proof_body, item) for item in required_evidence
            )
        if int(self.current.metadata.get("tier_rank", 0)) >= 5:
            explanation_valid = (
                explanation_valid
                and validate_impossible_proof(self.current, explanation)
            )
        required_first_line = self.current.metadata.get("required_first_line")
        first_line_valid = True
        if requires_explanation and required_first_line:
            first_line = str(answer or "").strip().splitlines()[0].strip()
            # Proof-bearing submissions must begin with a full diagnosis, not
            # a short answer-only alias such as "LINK A". Each generator may
            # explicitly list semantically equivalent full first lines.
            valid_first_lines = [
                required_first_line,
                *(self.current.metadata.get("required_first_line_aliases") or ()),
            ]
            first_line_valid = normalize_semantic_answer(first_line) in {
                normalize_semantic_answer(item) for item in valid_first_lines if item
            }
        correct = matched_core is not None and first_line_valid and (
            not requires_explanation or explanation_valid
        )
        if not correct:
            self.wrong_answers += 1
            return {
                "accepted": True, "correct": False, "finished": False,
                "encounter_index": self.current_index,
                "progress": self.progress,
            }
        # Adapt only the next encounter. The answer, evidence, reward and score
        # contract remain unchanged; support follows retries/hints, while a
        # short clean streak earns an optional verification lens.
        used_hints = bool(self.hint_usage.get(encounter_index, ()))
        if encounter_attempt > 1 or used_hints:
            self.adaptive_mode = "support"
            self.adaptive_first_try_streak = 0
        else:
            self.adaptive_first_try_streak += 1
            # Initiate stays a true onboarding tier: a clean streak never adds
            # an optional second-route challenge to the next encounter.
            self.adaptive_mode = (
                "stretch"
                if self.difficulty != "initiate" and self.adaptive_first_try_streak >= 2
                else "steady"
            )
        self.correct_answers += 1
        self.results.append(True)
        self.current_index += 1
        if self.current_index >= len(self.encounters):
            self.finished = True
        return {
            "accepted": True, "correct": True, "finished": self.finished,
            "encounter_index": self.current_index,
            "progress": self.progress,
        }

    def use_hint(self, tier: str) -> dict:
        tier = str(tier or "").strip().lower()
        if self.finished or self.current is None:
            return {"accepted": False, "reason": "session_finished"}
        if tier not in {"observation", "reasoning", "guidance"}:
            return {"accepted": False, "reason": "invalid_hint"}
        used = self.hint_usage.setdefault(self.current_index, [])
        if tier in used:
            return {"accepted": False, "reason": "hint_already_used"}
        used.append(tier)
        self.action_count += 1
        return {
            "accepted": True,
            "tier": tier,
            "text": getattr(self.current, f"{tier}_hint"),
            "hints_used": tuple(used),
        }

    def summary(self) -> dict:
        hint_penalty = sum(
            {"observation": 25, "reasoning": 50, "guidance": 100}.get(tier, 0)
            for tiers in self.hint_usage.values()
            for tier in tiers
        )
        performance_score = max(
            0,
            len(self.encounters) * 1000 - self.wrong_answers * 100 - hint_penalty,
        )
        return {
            "game": self.game,
            "difficulty": self.difficulty,
            "seed": self.seed,
            "encounters_total": len(self.encounters),
            "encounters_completed": self.current_index,
            "attempts": self.attempts,
            "wrong_answers": self.wrong_answers,
            "correct_answers": self.correct_answers,
            "first_try_solves": sum(
                1 for index in range(self.current_index)
                if self.encounter_attempts.get(index, 0) == 1
                and not self.hint_usage.get(index)
            ),
            "hints_used": sum(len(items) for items in self.hint_usage.values()),
            "hint_penalty": hint_penalty,
            "performance_score": performance_score,
            "hint_tiers": {index: tuple(items) for index, items in self.hint_usage.items()},
            "action_count": self.action_count,
            "finished": self.finished,
            "accuracy": (
                self.correct_answers / self.attempts if self.attempts else 0.0
            ),
        }




def _archetype_reachable(graph: dict, start: str, blocked_edge: tuple[str, str] | None = None) -> set[str]:
    """Return nodes reachable from start after optionally removing one directed edge."""
    seen = {start}
    pending = [start]
    while pending:
        node = pending.pop()
        for target in graph.get(node, ()):
            if blocked_edge == (node, target) or target in seen:
                continue
            seen.add(target)
            pending.append(target)
    seen.discard(start)
    return seen


def _minimum_cut(edges: list[tuple[str, str, int]], source: str, sink: str):
    """Find the unique minimum directed cut by enumerating source-side partitions.

    Every s-t cut is the set of directed edges leaving a vertex partition that
    contains source and excludes sink. The generated Fracture network has four
    intermediate vertices, so this checks 2**4 partitions instead of 2**8
    edge-removal subsets and avoids reachability traversal per subset. Sparse
    inputs with more vertices than edges retain the smaller edge-subset search.
    """
    intermediate = sorted({
        node
        for left, right, _capacity in edges
        for node in (left, right)
        if node != source and node != sink
    }, key=str)

    if len(intermediate) <= len(edges):
        best_cost = None
        best_cuts: set[frozenset[int]] = set()
        for mask in range(1 << len(intermediate)):
            source_side = {source}
            source_side.update(
                node for bit, node in enumerate(intermediate)
                if mask & (1 << bit)
            )
            cut = frozenset(
                index
                for index, (left, right, _capacity) in enumerate(edges)
                if left in source_side and right not in source_side
            )
            cost = sum(edges[index][2] for index in cut)
            if best_cost is None or cost < best_cost:
                best_cost = cost
                best_cuts = {cut}
            elif cost == best_cost:
                best_cuts.add(cut)
        if best_cost is None or len(best_cuts) != 1:
            return None
        return best_cost, sorted(next(iter(best_cuts)))

    # Sparse fallback: enumerate edge sets only when that search dimension is
    # smaller than the number of possible source-side vertex partitions.
    best_cost = None
    best_cuts: set[frozenset[int]] = set()
    for mask in range(1 << len(edges)):
        removed = frozenset(
            index for index in range(len(edges)) if mask & (1 << index)
        )
        seen = {source}
        pending = [source]
        while pending:
            node = pending.pop()
            for index, (left, right, _capacity) in enumerate(edges):
                if index not in removed and left == node and right not in seen:
                    seen.add(right)
                    pending.append(right)
        if sink in seen:
            continue
        cost = sum(edges[index][2] for index in removed)
        if best_cost is None or cost < best_cost:
            best_cost = cost
            best_cuts = {removed}
        elif cost == best_cost:
            best_cuts.add(removed)
    if best_cost is None or len(best_cuts) != 1:
        return None
    return best_cost, sorted(next(iter(best_cuts)))
def _apply_reasoning_archetype(
    encounter: Encounter, seed: int | str, index: int, difficulty: str,
    preferred_profile: str | None = None,
) -> Encounter:
    """Overlay a seeded, solver-checked task archetype on an existing encounter."""
    rank = tuple(DIFFICULTY_ENCOUNTERS).index(normalize_difficulty(difficulty))
    rng = _stable_rng(f"{seed}:reasoning-archetype", encounter.game, index)
    if rank == 0 and encounter.game == "paradox":
        if not rng.choice((True, False)):
            return encounter
        graph = {str(key): list(values) for key, values in encounter.metadata.get("graph", {}).items()}
        incoming = {node: 0 for node in graph}
        for targets in graph.values():
            for target in targets:
                incoming[str(target)] = incoming.get(str(target), 0) + 1
        origins = sorted(node for node, degree in incoming.items() if degree == 0)
        if not origins:
            return encounter
        graph_lines = [
            f"{left} → {', '.join(sorted(map(str, targets)))}"
            for left, targets in sorted(graph.items()) if targets
        ]
        answer = " ".join(origins)
        metadata = dict(encounter.metadata)
        metadata.update({
            "reasoning_archetype": "origin_node_identification",
            "origin_events": origins,
            "accepted_answers": [answer, ", ".join(origins), " and ".join(origins)],
            "semantic_answer_aliases": [
                " ".join(origins), ", ".join(origins),
                "ORIGIN " + " ".join(origins),
                "SOURCE " + " ".join(origins),
            ],
            "requires_explanation": False,
            "required_first_line": None,
            "required_first_line_aliases": [],
            "required_intermediate_events": [],
            "required_evidence": [],
            "minimum_explanation_words": 0,
            "max_explanation_words": None,
            "proof_path": [],
            "unverified_reports": [],
            "rule_mix": ["origin_node_identification"],
        })
        prompt = (
            "ASTRAL PARADOX / CAUSAL ORIGINS\n"
            + "\n".join(graph_lines)
            + "\nEvery arrow is a verified causal dependency.\n"
            + "Which event records have no incoming dependency?\n"
            + "List every origin event ID in ascending order, separated by spaces."
        )
        return replace(
            encounter, prompt=prompt, answer=answer, options=(answer,),
            explanation=(
                f"{', '.join(origins)} " +
                ("has" if len(origins) == 1 else "have") +
                " no incoming causal dependency; every other event has at least one predecessor."
            ),
            observation_hint="Look for event IDs that never appear on the right side of an arrow.",
            reasoning_hint="Count incoming arrows, not outgoing arrows. Include every event with zero predecessors.",
            guidance_hint="Scan the right-hand side of each record and mark IDs that never appear there.",
            metadata=metadata,
        )
    if rank < 2:
        return encounter

    if (
        encounter.game == "cipher"
        and rank >= 4
        and preferred_profile in {None, "rail_fence_route_recovery"}
        and int(encounter.metadata.get("rail_fence_rails", 0) or 0) == 3
        and (
            preferred_profile == "rail_fence_route_recovery"
            or rng.randrange(2) == 0
        )
    ):
        ciphertext = str(encounter.metadata.get("ciphertext", ""))
        route_crib = _cipher_route_recovery_crib(ciphertext)
        if route_crib is None:
            return encounter
        prompt = encounter.prompt.replace(
            "Rail-fence layer: 3-rail zigzag, applied last; reverse it first.\n",
            "",
        )
        prompt += (
            "\nROUTE RECOVERY: a rail-fence transposition was applied last."
            f"\nROUTE CRIB: the first {len(route_crib)} letters after Vigenere/Caesar, "
            f"before transposition, are {route_crib}."
            "\nTest 2-, 3-, and 4-rail routes; only one restores the crib."
            "\nReverse the route before the other cipher layers."
        )
        metadata = dict(encounter.metadata)
        metadata.update({
            "reasoning_archetype": "rail_fence_route_recovery",
            "route_rails_inferred": True,
            "route_crib": route_crib,
            "route_candidates": [2, 3, 4],
            "rule_mix": [*metadata.get("rule_mix", []), "rail_fence_route_inference"],
        })
        return replace(
            encounter,
            prompt=prompt,
            explanation=(
                encounter.explanation
                + f" The {len(route_crib)}-letter route crib uniquely identifies the 3-rail fence "
                "before the Vigenere and Caesar layers are reversed."
            ),
            observation_hint=(
                "Try each listed route size against the known prefix before reversing the other layers."
            ),
            reasoning_hint=(
                "Undo the rail-fence route first. The correct route restores the entire crib; "
                "then reverse Vigenere and Caesar."
            ),
            guidance_hint=(
                "Compare the 2-, 3- and 4-rail results with the crib; do not infer the route from length alone."
            ),
            metadata=metadata,
        )

    if (
        encounter.game == "cipher" and rank >= 4
        and preferred_profile in {None, "key_alignment_inference"}
        and (
            preferred_profile == "key_alignment_inference"
            or rng.randrange(4) == 0
        )
    ):
        plaintext = str(encounter.metadata.get("plaintext", ""))
        key = str(encounter.metadata.get("key", ""))
        shift = int(encounter.metadata.get("caesar_shift", 0))
        offset = int(encounter.metadata.get("key_offset", 0))
        rail_fence_rails = int(encounter.metadata.get("rail_fence_rails", 0) or 0)
        pre_transposition = _cipher_pre_transposition(plaintext, key, shift, offset)
        crib_plain = _letters_only(plaintext)[:4]
        crib_cipher = _letters_only(pre_transposition)[:4]
        checksum = _cipher_integrity_checksum(plaintext)
        alignment_line = f"Key alignment: begin at position {offset + 1}, then wrap through the key.\n"
        prompt = encounter.prompt.replace(alignment_line, "")
        prompt += (
            "\nALIGNMENT RECOVERY: the starting key position is hidden. "
            "Use the stated Caesar shift and this known-plaintext crib to infer it; "
            "the repeating key advances on letters only."
            f"\nKNOWN-PLAINTEXT CRIB: {crib_plain} → {crib_cipher} (before transposition)."
            f"\nINTEGRITY CHECK: weighted character checksum mod 997 = {checksum:03d}."
            "\nFormula: sum(1-based position × Unicode code point); include spaces and punctuation."
            "\nRecover the phrase, infer the key start, then verify the checksum."
        )
        metadata = dict(encounter.metadata)
        required_evidence = list(metadata.get("required_evidence", ()))
        required_evidence.append(f"{checksum:03d}")
        metadata.update({
            "reasoning_archetype": "key_alignment_inference",
            "key_offset_inferred": True,
            "required_evidence": required_evidence,
            "known_plaintext_crib": crib_plain,
            "known_ciphertext_crib": crib_cipher,
            "integrity_checksum": checksum,
            "rule_mix": [*metadata.get("rule_mix", []), "key_alignment_inference", "known_plaintext_crib", "integrity_checksum"],
        })
        return replace(
            encounter, prompt=prompt,
            explanation=(
                encounter.explanation
                + f" Infer the hidden key start from the crib and stated Caesar shift; "
                f"the weighted checksum is {checksum:03d}."
            ),
            observation_hint=encounter.observation_hint + " The crib is shown before transposition; use it with the Caesar shift to recover the repeating-key start.",
            reasoning_hint=encounter.reasoning_hint + " Infer the hidden key offset from the crib before decoding; then recompute the weighted checksum modulo 997.",
            guidance_hint=encounter.guidance_hint + " The key starts at a hidden position; derive it from the known-plaintext mapping.",
            metadata=metadata,
        )

    if (
        encounter.game == "cipher" and rank >= 4
        and preferred_profile in {None, "integrity_checksum_audit"}
        and (
            preferred_profile == "integrity_checksum_audit"
            or rng.randrange(3) == 0
        )
    ):
        plaintext = str(encounter.metadata.get("plaintext", ""))
        checksum = _cipher_integrity_checksum(plaintext)
        prompt = encounter.prompt + (
            f"\nINTEGRITY CHECK: weighted character checksum mod 997 = {checksum:03d}."
            "\nFormula: sum(1-based position × Unicode code point); include spaces and punctuation."
            "\nRecover the phrase, then verify its checksum before submission."
        )
        metadata = dict(encounter.metadata)
        required_evidence = list(metadata.get("required_evidence", ()))
        required_evidence.append(f"{checksum:03d}")
        metadata.update({
            "reasoning_archetype": "integrity_checksum_audit",
            "integrity_checksum": checksum,
            "required_evidence": required_evidence,
            "rule_mix": [*metadata.get("rule_mix", []), "integrity_checksum"],
        })
        return replace(
            encounter,
            prompt=prompt,
            explanation=(
                encounter.explanation
                + f" The weighted character checksum modulo 997 is {checksum:03d}."
            ),
            observation_hint=encounter.observation_hint
                + " Recompute the weighted checksum over the exact recovered text.",
            reasoning_hint=encounter.reasoning_hint
                + " Include spaces and punctuation, multiply each code point by its 1-based position, then reduce modulo 997.",
            guidance_hint=encounter.guidance_hint
                + f" The expected checksum is {checksum:03d}; verify it after decoding.",
            metadata=metadata,
        )

    if preferred_profile is not None and preferred_profile != "known_plaintext_checksum":
        return encounter
    if preferred_profile is None and not rng.choice((True, False)):
        return encounter

    if encounter.game == "paradox":
        graph = {str(key): list(values) for key, values in encounter.metadata.get("graph", {}).items()}
        delays = encounter.metadata.get("relay_delays", {})
        window = encounter.metadata.get("relay_window")
        topological_order = _causal_topological_order(graph)
        candidates = []
        for source in sorted(graph):
            before = _weighted_causal_reachable(
                graph, delays, source, max_cost=window,
                topological_order=topological_order,
            )
            for target in sorted(graph[source]):
                reduced = {
                    key: [value for value in values if (key, value) != (source, target)]
                    for key, values in graph.items()
                }
                after = _weighted_causal_reachable(
                    reduced, delays, source, max_cost=window,
                    topological_order=topological_order,
                )
                lost = sorted(before - after)
                if lost and len(lost) <= 4:
                    candidates.append((source, target, lost))
        if not candidates:
            return encounter
        source, target, lost = rng.choice(candidates)
        graph_lines = []
        for left in sorted(graph):
            rendered = []
            for right in sorted(graph[left]):
                delay = delays.get(left, {}).get(right)
                rendered.append(f"{right}(+{delay})" if window is not None else right)
            if rendered:
                graph_lines.append(f"{left} → {', '.join(rendered)}")
        answer = " ".join(lost)
        relay_rule = (
            f"\nRELAY WINDOW: ≤ {window} cycles; only paths within the window count."
            if window is not None else ""
        )
        unverified_lines = encounter.metadata.get("unverified_reports", ())
        unverified_copy = (
            "\nUNVERIFIED REPORTS (not admissible evidence):\n"
            + "\n".join(f"{left} ⇢ {right}" for left, right in unverified_lines)
            + "\nIgnore these reports; only verified records define causality."
            if unverified_lines else ""
        )
        prompt = (
            "ASTRAL PARADOX / CAUSAL INTERVENTION\n"
            + "\n".join(graph_lines)
            + relay_rule
            + unverified_copy
            + f"\nINTERVENTION: the verified edge {source} → {target} fails and is removed."
            + f"\nWhich events can no longer be reached from {source} through verified records?"
            + "\nEnter every affected event ID in ascending order, separated by spaces."
        )
        metadata = dict(encounter.metadata)
        metadata.update({
            "reasoning_archetype": "causal_intervention",
            "intervention_source": source,
            "intervention_edge": [source, target],
            "intervention_affected": lost,
            "accepted_answers": [", ".join(lost), " and ".join(lost)],
            "requires_explanation": False,
            "required_first_line": None,
            "required_intermediate_events": [],
            "required_evidence": [],
            "minimum_explanation_words": 0,
            "max_explanation_words": None,
            "rule_mix": [*metadata.get("rule_mix", []), "causal_intervention"],
        })
        return replace(
            encounter, prompt=prompt, answer=answer, options=(answer,),
            explanation=(
                f"Removing {source} → {target} disconnects exactly {', '.join(lost)} "
                "from the source; all other listed events retain a verified path."
            ),
            observation_hint="Trace every route from the source; do not assume a node depends on only one incoming edge.",
            reasoning_hint="Temporarily remove the failed edge, then recompute reachability. Alternate routes keep an event supported.",
            guidance_hint=f"Compare reachability before and after removing {source} → {target}.",
            metadata=metadata,
        )

    if encounter.game == "fracture":
        topology = [
            ("S", "A"), ("S", "B"), ("A", "C"), ("A", "D"),
            ("B", "C"), ("B", "D"), ("C", "T"), ("D", "T"),
        ]
        # A seeded superincreasing capacity set gives every edge subset a
        # distinct total cost, so the exact minimum cut is always unique.
        capacities = []
        for _ in topology:
            capacities.append(sum(capacities) + rng.randint(1, 3))
        rng.shuffle(capacities)
        edges = [
            (left, right, capacity)
            for (left, right), capacity in zip(topology, capacities)
        ]
        selected = _minimum_cut(edges, "S", "T")
        if selected is None:
            return encounter
        cut_cost, cut_indices = selected
        cut_labels = [f"L{index + 1}" for index in cut_indices]
        answer = " ".join(cut_labels) + f" {cut_cost}"
        edge_lines = [
            f"L{index + 1}: {left} → {right} · ISOLATION COST {capacity}"
            for index, (left, right, capacity) in enumerate(edges)
        ]
        prompt = (
            "FRACTURE / MINIMUM-CUT ISOLATION\n"
            "Directed links · Source S · Critical node T\n"
            + "\n".join(edge_lines)
            + "\nDisconnect S from T with the minimum total isolation cost."
            + "\nReport the selected link IDs in ascending order, followed by the numeric total cost."
        )
        metadata = dict(encounter.metadata)
        metadata.update({
            "reasoning_archetype": "minimum_cut",
            "minimum_cut_edges": cut_labels,
            "minimum_cut_cost": cut_cost,
            "minimum_cut_network": [
                {"id": f"L{index + 1}", "source": left, "target": right, "cost": capacity}
                for index, (left, right, capacity) in enumerate(edges)
            ],
            "accepted_answers": [
                ", ".join(cut_labels) + f" {cut_cost}",
                " ".join(cut_labels) + f" COST {cut_cost}",
            ],
            "requires_explanation": False,
            "required_first_line": None,
            "required_evidence": [],
            "required_intermediate_events": [],
            "rule_mix": [*metadata.get("rule_mix", []), "minimum_cut"],
        })
        return replace(
            encounter, prompt=prompt, answer=answer, options=(answer,),
            explanation=(
                f"Isolating {', '.join(cut_labels)} costs {cut_cost}; this is the unique "
                "minimum-capacity cut separating S from T."
            ),
            observation_hint="A cut must block every directed route from S to T, not just one visible path.",
            reasoning_hint="Compare the total isolation cost of candidate edge sets and verify that no S-to-T route survives.",
            guidance_hint="Check the two branches and the cross-links before choosing a cut.",
            metadata=metadata,
        )

    if encounter.game == "cipher":
        plaintext = str(encounter.metadata.get("plaintext", ""))
        key = str(encounter.metadata.get("key", ""))
        shift = int(encounter.metadata.get("caesar_shift", 0))
        offset = int(encounter.metadata.get("key_offset", 0))
        pre_transposition = _cipher_pre_transposition(plaintext, key, shift, offset)
        crib_plain = _letters_only(plaintext)[:4]
        crib_cipher = _letters_only(pre_transposition)[:4]
        checksum = _cipher_integrity_checksum(plaintext)
        prompt = encounter.prompt + (
            f"\nKNOWN-PLAINTEXT CRIB: {crib_plain} → {crib_cipher} (before transposition)."
            f"\nINTEGRITY CHECK: weighted character checksum mod 997 = {checksum:03d}."
            "\nFormula: sum(1-based position × Unicode code point); include spaces and punctuation."
            "\nRecover the phrase, then verify its checksum before submission."
        )
        metadata = dict(encounter.metadata)
        required_evidence = list(metadata.get("required_evidence", ()))
        required_evidence.append(f"{checksum:03d}")
        metadata.update({
            "reasoning_archetype": "known_plaintext_checksum",
            "known_plaintext_crib": crib_plain,
            "required_evidence": required_evidence,
            "known_ciphertext_crib": crib_cipher,
            "integrity_checksum": checksum,
            "rule_mix": [*metadata.get("rule_mix", []), "known_plaintext_crib", "integrity_checksum"],
        })
        return replace(
            encounter, prompt=prompt,
            explanation=(
                encounter.explanation
                + f" The known-plaintext crib exposes the first key-stream segment; "
                f"the weighted checksum is {checksum:03d}."
            ),
            observation_hint=encounter.observation_hint + " Use the known-plaintext crib to verify the repeating-key alignment.",
            reasoning_hint=encounter.reasoning_hint + " After reversing every layer, recompute the weighted checksum modulo 997.",
            guidance_hint=encounter.guidance_hint + f" The expected integrity checksum is {checksum:03d}.",
            metadata=metadata,
        )

    if encounter.game == "raid":
        metadata = dict(encounter.metadata)
        metadata.update({
            "carryover_rule": "interrupt_stagger",
            "carryover_damage": 12,
            "reasoning_archetype": "turn_order_carryover",
            "rule_mix": [*metadata.get("rule_mix", []), "turn_order_dependency", "carry_over_damage"],
        })
        return replace(
            encounter,
            prompt=encounter.prompt + (
                "\nTURN-ORDER LINK: a successful INTERRUPT plants 12 delayed damage."
                "\nThat damage resolves at the start of the next turn before its action."
                "\nPlan the sequence; a delayed strike can finish the Warden before another action."
            ),
            explanation=encounter.explanation + " A successful Interrupt schedules 12 damage at the start of the following turn.",
            observation_hint=encounter.observation_hint + " Consider whether a successful Interrupt now will resolve as damage before the next action.",
            reasoning_hint=encounter.reasoning_hint + " The delayed strike resolves before the next turn's response, so order matters.",
            guidance_hint=encounter.guidance_hint + " Preserve a valid response for the following intent after scheduling the delayed strike.",
            metadata=metadata,
        )
    return encounter


def _select_structurally_novel_candidate(
    candidate_pool, structural_counts, profile_counts=None, signature_counts=None
):
    """Choose by structural novelty, then profile balance, then stable attempt order."""
    profile_counts = profile_counts or {}
    signature_counts = signature_counts or {}
    return min(
        candidate_pool,
        key=lambda item: (
            structural_counts.get(item[0], 0),
            profile_counts.get(item[3], 0),
            signature_counts.get(item[4], 0),
            item[1],
        ),
    )


def _cipher_candidate_search_is_saturated(
    candidate_pool, structural_counts, profile_counts, signature_counts,
    minimum_profile_count=0,
):
    """Return true only when a candidate reaches the theoretical minimum QD score.

    The score is (structure uses, profile uses, signature uses, attempt index).
    A candidate with (0, minimum_profile_count, 0) cannot be beaten by any
    later proposal, whose attempt index is necessarily larger.
    """
    return any(
        structural_counts.get(item[0], 0) == 0
        and profile_counts.get(item[3], 0) == minimum_profile_count
        and signature_counts.get(item[4], 0) == 0
        for item in candidate_pool
    )


def _cipher_structural_candidate_window(tier_rank: int) -> int:
    """Maximum deterministic candidate budget for each Cipher tier."""
    rank = max(0, min(5, int(tier_rank)))
    if rank >= 5:
        return 12
    if rank >= 4:
        return 10
    if rank >= 2:
        return 6
    return 4


def _cipher_structural_minimum_candidate_window(tier_rank: int) -> int:
    """Minimum proposal sample before allowing a certified early stop."""
    rank = max(0, min(5, int(tier_rank)))
    if rank >= 5:
        return 6
    if rank >= 4:
        return 4
    return _cipher_structural_candidate_window(rank)


def build_session(game: str, difficulty: str, seed: int | str,
                  legacy_generators: dict[str, Callable] | None = None,
                  language: str = "en",
                  seen_fingerprints: Iterable[str] | None = None) -> ArcadeSession:
    """Build a session while avoiding saved and within-session question repeats."""
    game = str(game or "").strip().lower()
    tier = normalize_difficulty(difficulty)
    count = encounter_count(tier)
    seen = {str(value) for value in (seen_fingerprints or ())}
    session_seen = set()
    generators = {
        "paradox": generate_paradox_encounter,
        "fracture": generate_fracture_encounter,
        "cipher": generate_cipher_encounter,
        "raid": generate_raid_encounter,
    }
    generator = generators.get(game)
    if generator is None:
        raise ValueError(f"Unknown Arcade game: {game}")
    encounters = []
    # Ensure advanced sessions exercise both sides of their optional rule
    # family, rather than allowing random chance to repeat one reasoning style.
    tier_rank = tuple(DIFFICULTY_ENCOUNTERS).index(tier)
    profile_requirements = {
        "paradox": (True, lambda item: (
            item.metadata.get("reasoning_archetype")
            or ("source_reliability_filter" if "source_reliability_filter" in item.metadata.get("rule_mix", [])
                else "verified_records_only")
        )),
        "fracture": (True, lambda item: str(item.metadata.get("variant") or "")),
        "cipher": (True, lambda item: (
            item.metadata.get("reasoning_archetype")
            or item.metadata.get("cipher_mode")
            or ("rail_fence" if int(item.metadata.get("rail_fence_rails", 0)) > 0 else "classic_layers")
        )),
        "raid": (True, lambda item: str(item.metadata.get("doctrine") or "")),
    }
    require_profile_mix, profile_for = profile_requirements[game]
    required_profile_count = 2
    if game == "fracture" and tier_rank == 1:
        # Adept exposes both failure modes under the same two-limit rule:
        # a local BUS CAP breach and a global reactor-limit breach.
        required_profile_count = 2
        profile_for = lambda item: str(item.metadata.get("overload_source") or "")
    excluded_profile = None
    if game == "cipher" and tier_rank >= 4:
        # Rotate across five real methods; each session uses four and omits
        # one deterministically selected method, avoiding a fixed checklist.
        required_profile_count = 4
        profile_for = lambda item: str(
            item.metadata.get("reasoning_archetype") or "base_decode"
        )
        rotation_rng = _stable_rng(f"{seed}:cipher-profile-rotation", game, tier_rank)
        # The first encounter remains the disclosed base-decode anchor;
        # rotate only among the four advanced methods that can be omitted.
        excluded_profile = rotation_rng.choice((
            "key_alignment_inference",
            "integrity_checksum_audit",
            "known_plaintext_checksum",
            "rail_fence_route_recovery",
        ))
    # Pre-plan the three advanced profiles required after the first base-decode
    # encounter. This turns random profile rejection into deterministic constraint
    # propagation while preserving the seed-rotated omitted method.
    cipher_profile_plan = []
    if game == "cipher" and tier_rank >= 4:
        cipher_profile_plan = [
            profile for profile in (
                "key_alignment_inference",
                "integrity_checksum_audit",
                "known_plaintext_checksum",
                "rail_fence_route_recovery",
            )
            if profile != excluded_profile
        ]
        plan_rng = _stable_rng(f"{seed}:cipher-profile-plan", game, tier_rank)
        plan_rng.shuffle(cipher_profile_plan)
    if game == "fracture" and tier_rank == 0:
        # Initiate rotates between two direct-answer forms without introducing
        # threshold-counting or equality traps.
        required_profile_count = 2
        profile_for = lambda item: str(item.metadata.get("task_form") or "overload_scan")
    elif game == "fracture" and tier_rank == 1:
        # Cover both reasoning forms against both possible binding limits.
        required_profile_count = 4
        profile_for = lambda item: (
            f"{item.metadata.get('task_form') or 'overload_scan'}:"
            f"{item.metadata.get('overload_source') or 'unknown'}"
        )
    profiles_seen: set[str] = set()
    profile_history: list[str] = []
    # Structural fingerprints are intentionally a soft preference, not a
    # rejection rule: several generators have small legitimate profile pools.
    # Keep the first encounter's seed behavior stable; for later slots, inspect a
    # small deterministic candidate window and choose the least-used structure.
    structural_counts: dict[str, int] = {}
    profile_counts: dict[str, int] = {}
    signature_counts: dict[str, int] = {}
    structural_candidate_window = (
        _cipher_structural_candidate_window(tier_rank)
        if game == "cipher"
        else 24 if game == "fracture" and tier_rank == 1
        else 16
    )
    for index in range(count):
        encounter = None
        candidate_pool = []
        candidate_pool_fingerprints: set[str] = set()
        target_candidates = structural_candidate_window if index > 0 else 1
        minimum_candidates = (
            _cipher_structural_minimum_candidate_window(tier_rank)
            if game == "cipher" and index > 0
            else target_candidates
        )
        for attempt in range(256):
            candidate_seed = seed if attempt == 0 else f"{seed}:reroll:{attempt}"
            preferred_profile = (
                cipher_profile_plan[index - 1]
                if game == "cipher" and 0 < index <= len(cipher_profile_plan)
                else None
            )
            candidate = (
                generate_cipher_encounter(
                    candidate_seed, index, tier, preferred_profile=preferred_profile
                )
                if game == "cipher" and preferred_profile
                else generator(candidate_seed, index, tier)
            )
            if index > 0:
                candidate = _apply_reasoning_archetype(
                    candidate, candidate_seed, index, tier,
                    preferred_profile=preferred_profile,
                )
            candidate_profile = profile_for(candidate)
            if (
                excluded_profile
                and candidate_profile == excluded_profile
                and attempt < 240
            ):
                continue
            candidate_signature = reasoning_profile_signature(candidate)
            has_new_archetype = any(
                bool(item.metadata.get("reasoning_archetype")) for item in encounters
            )
            remaining_slots = count - len(encounters)
            if (
                tier_rank >= 2 and count >= 2
                and not has_new_archetype
                and remaining_slots <= 1
                and not candidate.metadata.get("reasoning_archetype")
            ):
                continue
            if (
                require_profile_mix
                and count >= 2
                and len(profiles_seen) < required_profile_count
                and candidate_profile in profiles_seen
            ):
                continue
            if (
                game == "raid"
                and profile_history
                and candidate_profile == profile_history[-1].rsplit("|", 1)[-1]
            ):
                continue
            if game == "cipher" and profile_history and candidate_profile == profile_history[-1].split("|", 1)[0]:
                continue
            # Anti-pattern cooldown: avoid repeating the same cognitive template
            # back-to-back, and on Master+ avoid a third copy in one run. Keep a
            # late deterministic fallback so small profile pools cannot dead-end.
            if attempt < 240 and tier_rank >= 1 and profile_history:
                if candidate_signature == profile_history[-1]:
                    continue
                if tier_rank >= 4 and profile_history.count(candidate_signature) >= 2:
                    continue
            fingerprint = question_fingerprint(candidate)
            legacy_fingerprint = legacy_question_fingerprint(candidate)
            candidate_fingerprints = {fingerprint, legacy_fingerprint}
            if candidate_fingerprints & seen:
                continue
            if candidate_fingerprints & session_seen:
                continue
            if candidate_fingerprints & candidate_pool_fingerprints:
                continue
            candidate_pool.append((
                structural_fingerprint(candidate),
                attempt,
                candidate,
                candidate_profile,
                candidate_signature,
                candidate_fingerprints,
            ))
            candidate_pool_fingerprints.update(candidate_fingerprints)
            if len(candidate_pool) >= target_candidates:
                break
            if game == "cipher" and len(candidate_pool) >= minimum_candidates:
                minimum_profile_count = (
                    0 if len(profiles_seen) < required_profile_count
                    else min(profile_counts.values(), default=0)
                )
                if _cipher_candidate_search_is_saturated(
                    candidate_pool, structural_counts, profile_counts,
                    signature_counts, minimum_profile_count,
                ):
                    break
        if candidate_pool:
            # Search stops early only when the current best reaches the objective's
            # theoretical lower bound. Otherwise, retain the full tier budget.
            chosen = _select_structurally_novel_candidate(
                candidate_pool, structural_counts, profile_counts, signature_counts
            )
            (
                chosen_structure,
                _,
                encounter,
                candidate_profile,
                candidate_signature,
                candidate_fingerprints,
            ) = chosen
            session_seen.update(candidate_fingerprints)
            structural_counts[chosen_structure] = structural_counts.get(chosen_structure, 0) + 1
            if candidate_profile:
                profile_counts[candidate_profile] = profile_counts.get(candidate_profile, 0) + 1
            if candidate_signature:
                signature_counts[candidate_signature] = signature_counts.get(candidate_signature, 0) + 1
            if require_profile_mix and candidate_profile:
                profiles_seen.add(candidate_profile)
            profile_history.append(candidate_signature)
        if encounter is None:
            raise RuntimeError(
                f"Could not find an unseen {game} question after 256 generation attempts; "
                "refusing to repeat a saved question."
            )
        encounters.append(encounter)
    return ArcadeSession(
        game=game, difficulty=tier, seed=str(seed),
        encounters=tuple(encounters),
    )
