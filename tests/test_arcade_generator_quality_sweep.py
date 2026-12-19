"""Deterministic multi-seed quality gates for every ASTRAL ARCADE generator."""

import unittest

from museum.arcade_quality import estimate_cognitive_load
from museum.arcade_session import (
    DIFFICULTY_ENCOUNTERS,
    QUESTION_TYPE_CATALOG,
    question_taxonomy,
    build_session,
    decrypt_cipher_signal,
    encounter_count,
    question_fingerprint,
    resolve_raid_turn,
    validate_impossible_proof,
    _weighted_causal_path,
    _minimum_cut,
)


def _reachable(graph, start, goal):
    pending = [start]
    visited = set()
    while pending:
        node = pending.pop()
        if node == goal:
            return True
        if node in visited:
            continue
        visited.add(node)
        pending.extend(graph.get(node, ()))
    return False


class ArcadeGeneratorQualitySweepTests(unittest.TestCase):
    """Exercise all game/tier combinations with fixed, reproducible seed sets."""

    SEED_COUNT = 16
    GAMES = ("paradox", "fracture", "cipher", "raid")
    TIERS = tuple(DIFFICULTY_ENCOUNTERS)

    def test_all_generators_are_valid_diverse_and_deterministic_across_seeds(self):
        seen_fingerprints = {
            (game, tier): set()
            for game in self.GAMES
            for tier in self.TIERS
        }

        for seed_index in range(self.SEED_COUNT):
            seed = f"arcade-quality-sweep-{seed_index:03d}"
            for game in self.GAMES:
                for rank, tier in enumerate(self.TIERS):
                    with self.subTest(seed=seed, game=game, tier=tier):
                        session = build_session(game, tier, seed)
                        self.assertEqual(len(session.encounters), encounter_count(tier))
                        self.assertEqual(session.game, game)
                        fingerprints = [
                            question_fingerprint(encounter)
                            for encounter in session.encounters
                        ]
                        self.assertEqual(len(fingerprints), len(set(fingerprints)))
                        if seed_index in (0, self.SEED_COUNT - 1):
                            repeated = build_session(game, tier, seed)
                            self.assertEqual(
                                fingerprints,
                                [question_fingerprint(item) for item in repeated.encounters],
                            )

                        for encounter, fingerprint in zip(session.encounters, fingerprints):
                            encounter.validate()
                            self.assertEqual(encounter.game, game)
                            self.assertIn(encounter.answer, encounter.options)
                            expected_taxonomy = question_taxonomy(game)
                            self.assertEqual(
                                encounter.metadata["question_type"],
                                expected_taxonomy["question_type"],
                            )
                            self.assertEqual(
                                encounter.metadata["question_type_tags"],
                                expected_taxonomy["question_type_tags"],
                            )
                            self.assertTrue(set(encounter.metadata["question_type_tags"]).issubset(QUESTION_TYPE_CATALOG))
                            if game == "fracture" and encounter.metadata.get("reasoning_archetype") != "minimum_cut":
                                task_form = encounter.metadata.get("task_form", "overload_scan")
                                if task_form in {"overload_scan", "governing_limit", "boundary_link_scan"}:
                                    for visible_link in encounter.options:
                                        self.assertIn(f"\n{visible_link}\n", encounter.prompt)
                                elif task_form == "single_link_check":
                                    self.assertIn("SAFE or OVERLOADED", encounter.prompt)
                                elif task_form == "safe_link_count":
                                    self.assertIn("Enter the count only", encounter.prompt)
                            self.assertNotIn(
                                fingerprint,
                                seen_fingerprints[(game, tier)],
                                "A question fingerprint repeated across distinct seeds.",
                            )
                            seen_fingerprints[(game, tier)].add(fingerprint)
                            self._validate_ground_truth(encounter, rank)

        # Every one of the seed samples must produce a different session
        # fingerprint set for each game/tier pair.
        for key, fingerprints in seen_fingerprints.items():
            with self.subTest(game=key[0], tier=key[1]):
                self.assertGreaterEqual(len(fingerprints), self.SEED_COUNT)

    def _validate_ground_truth(self, encounter, rank):
        metadata = encounter.metadata

        if encounter.game == "paradox" and metadata.get("reasoning_archetype") == "causal_intervention":
            graph = metadata["graph"]
            source = metadata["intervention_source"]
            left, right = metadata["intervention_edge"]
            delays = metadata.get("relay_delays", {})
            window = metadata.get("relay_window")
            before = {
                node for node in graph
                if node != source and _weighted_causal_path(graph, delays, source, node, max_cost=window)
            }
            reduced = {
                key: [value for value in values if (key, value) != (left, right)]
                for key, values in graph.items()
            }
            after = {
                node for node in graph
                if node != source and _weighted_causal_path(reduced, delays, source, node, max_cost=window)
            }
            self.assertEqual(sorted(before - after), metadata["intervention_affected"])
            self.assertEqual(encounter.answer, " ".join(metadata["intervention_affected"]))
            self.assertEqual(metadata["tier_rank"], rank)
            return

        if encounter.game == "paradox":
            graph = metadata["graph"]
            if metadata.get("reasoning_archetype") == "origin_node_identification":
                incoming = {node: 0 for node in graph}
                for targets in graph.values():
                    for target in targets:
                        incoming[target] += 1
                origins = sorted(node for node, degree in incoming.items() if degree == 0)
                self.assertEqual(metadata["origin_events"], origins)
                self.assertEqual(encounter.answer, " ".join(origins))
                self.assertEqual(metadata["accepted_answers"][0], encounter.answer)
                self.assertTrue(all(degree > 0 for node, degree in incoming.items() if node not in origins))
                self.assertEqual(metadata["tier_rank"], rank)
                return
            path = metadata["proof_path"]
            self.assertGreaterEqual(len(path), 2)
            self.assertEqual(len(path), len(set(path)))
            self.assertTrue(all(
                right in graph.get(left, ())
                for left, right in zip(path, path[1:])
            ))
            self.assertEqual(
                encounter.answer,
                f"{path[-1]} occurred before {path[0]}",
            )
            for left, right in metadata["candidate_true_pairs"]:
                self.assertTrue(_reachable(graph, left, right))
                if metadata.get("relay_window") is not None:
                    self.assertIsNotNone(_weighted_causal_path(
                        graph, metadata["relay_delays"], left, right,
                        max_cost=metadata["relay_window"],
                    ))
            if metadata.get("relay_window") is not None:
                self.assertLessEqual(
                    sum(
                        metadata["relay_delays"][left][right]
                        for left, right in zip(path, path[1:])
                    ),
                    metadata["relay_window"],
                )
            self.assertFalse(_reachable(graph, path[-1], path[0]))
            self.assertEqual(metadata["witness_depth"], len(path) - 1)
            self.assertEqual(metadata["tier_rank"], rank)
            self.assertEqual(len(metadata["events"]), 4 + rank)

            if rank == 5:
                proof = (
                    encounter.answer + "\n"
                    + ("Every adjacent edge follows the verified archive records. " * 24)
                    + "\nPATH: " + " > ".join(path)
                )
                self.assertTrue(validate_impossible_proof(encounter, proof))
                tampered = (
                    encounter.answer + "\n"
                    + ("Every adjacent edge follows the verified archive records. " * 24)
                    + "\nPATH: " + " > ".join(reversed(path))
                )
                self.assertFalse(validate_impossible_proof(encounter, tampered))

        elif encounter.game == "fracture" and metadata.get("reasoning_archetype") == "minimum_cut":
            edges = [
                (item["source"], item["target"], item["cost"])
                for item in metadata["minimum_cut_network"]
            ]
            cut = _minimum_cut(edges, "S", "T")
            self.assertIsNotNone(cut)
            self.assertEqual(cut[0], metadata["minimum_cut_cost"])
            self.assertEqual(
                [f"L{index + 1}" for index in cut[1]],
                metadata["minimum_cut_edges"],
            )
            self.assertEqual(
                encounter.answer,
                " ".join(metadata["minimum_cut_edges"]) + f" {metadata['minimum_cut_cost']}",
            )
            self.assertEqual(metadata["tier_rank"], rank)
            return

        elif encounter.game == "fracture":
            loads = metadata["proof_loads"]
            effective_loads = metadata["proof_effective_loads"]
            bus_caps = metadata["proof_limits"]
            capacity = int(metadata["capacity"])
            overloaded = [
                label for label, load in effective_loads.items()
                if int(load) > min(capacity, int(bus_caps[label]))
            ]
            expected_label = chr(65 + metadata["overloaded_index"])
            self.assertEqual(overloaded, [expected_label])
            self.assertEqual(len(loads), 3 + rank)
            if rank == 0:
                safe_labels = [label for label in sorted(loads) if label != expected_label][:2]
                self.assertEqual(
                    metadata["boundary_loads"],
                    [loads[label] for label in safe_labels],
                )
                self.assertEqual(
                    metadata["boundary_effective_loads"],
                    [effective_loads[label] for label in safe_labels],
                )
                self.assertIsNone(metadata["boundary_index"])
                self.assertTrue(all(
                    int(value) <= capacity - 10
                    for value in metadata["boundary_loads"]
                ))
            else:
                self.assertEqual(metadata["boundary_loads"], [capacity, capacity - 1])
                self.assertEqual(
                    metadata["boundary_effective_loads"], [capacity, capacity - 1]
                )
            self.assertEqual(metadata["boundary_limits"], [capacity, capacity])
            self.assertEqual(metadata["tier_rank"], rank)
            self.assertEqual(metadata["proof_contract_version"], 6)

            if metadata["overload_source"] == "local_bus":
                self.assertGreater(int(effective_loads[expected_label]), int(bus_caps[expected_label]))
                self.assertLessEqual(int(effective_loads[expected_label]), capacity)
            else:
                self.assertGreater(int(effective_loads[expected_label]), capacity)
                if metadata["variant"] == "dual_capacity_bus":
                    self.assertLessEqual(int(effective_loads[expected_label]), int(bus_caps[expected_label]))
                else:
                    self.assertEqual(int(bus_caps[expected_label]), capacity)

            if metadata["variant"] == "dual_capacity_bus":
                self.assertTrue(any(
                    int(bus_caps[label]) < capacity
                    for label in loads if label != expected_label
                ))
            else:
                self.assertEqual(metadata["variant"], "global_reactor_limit")

            if rank == 5:
                audit = "AUDIT: " + "; ".join(
                    f"{label}={int(load)}/{int(bus_caps[label])}"
                    for label, load in sorted(loads.items())
                )
                overload_load = int(loads[expected_label])
                overload_bus_cap = int(bus_caps[expected_label])
                governing = min(capacity, overload_bus_cap)
                explanation = (
                    f"The overloaded reading is {overload_load}; its global reactor "
                    f"limit is {capacity} and its local bus cap is {overload_bus_cap}. "
                    f"The governing threshold is {governing}. "
                    + ("Every other link remains within both limits. " * 16)
                )
                certificate = (
                    encounter.answer + "\n"
                    + explanation
                    + f"\n{audit}\nOVERLOAD: {expected_label}"
                )
                self.assertTrue(validate_impossible_proof(encounter, certificate))
                first_label, first_load = sorted(loads.items())[0]
                first_cap = int(bus_caps[first_label])
                bad_audit = audit.replace(
                    f"{first_label}={int(first_load)}/{first_cap}",
                    f"{first_label}={int(first_load) + 1}/{first_cap}",
                    1,
                )
                tampered = certificate.replace(audit, bad_audit, 1)
                self.assertFalse(validate_impossible_proof(encounter, tampered))
        elif encounter.game == "cipher":
            key = metadata["key"]
            shift = metadata["caesar_shift"]
            plaintext = metadata["plaintext"]
            self.assertEqual(metadata["tier_rank"], rank)
            self.assertEqual(metadata["key_length"], len(key))
            if metadata.get("cipher_mode") in {"caesar_only", "rail_fence_only"}:
                self.assertEqual(key, "A")
                self.assertEqual(len(key), 1)
            else:
                self.assertGreaterEqual(len(key), 3 + rank)
            minimum_plaintext_letters = 4 if rank == 0 else 8 if rank == 1 else 10 + rank
            self.assertGreaterEqual(
                sum(char.isalpha() for char in plaintext), minimum_plaintext_letters
            )
            self.assertEqual(
                decrypt_cipher_signal(metadata["ciphertext"], key, shift, metadata.get("key_offset", 0), metadata.get("rail_fence_rails", 0)),
                plaintext,
            )

            if rank == 5:
                rail_fence_rails = int(metadata.get("rail_fence_rails", 0) or 0)
                rail_fence_clause = f"RAIL_FENCE={rail_fence_rails}; " if rail_fence_rails else ""
                certificate = (
                    f"DECRYPTION: KEY={key}; SHIFT={shift}; KEY_OFFSET={int(metadata.get('key_offset', 0)) + 1}; "
                    f"{rail_fence_clause}INTERMEDIATE={metadata['intermediate']}; PLAINTEXT={plaintext}"
                )
                proof = (
                    plaintext + "\n"
                    + ((f"The 3-rail transposition is reversed first. " if rail_fence_rails else "")
                       + f"The repeating key begins at position {int(metadata.get('key_offset', 0)) + 1} and reverses the Vigenere layer before the signed shift is undone. " * 12)
                    + "\n" + certificate
                )
                self.assertTrue(validate_impossible_proof(encounter, proof))
                tampered = proof.replace(f"SHIFT={shift}", f"SHIFT={shift + 1}", 1)
                self.assertFalse(validate_impossible_proof(encounter, tampered))

        elif encounter.game == "raid":
            self.assertEqual(metadata["tier_rank"], rank)
            self.assertEqual(len(metadata["intents"]), 3)
            state = {
                "turn": 0,
                "boss_hp": metadata["boss_hp"],
                "player_hp": metadata["player_hp"],
                "energy": metadata["energy"],
                "coordinate_bonus": False,
                "log": [],
                "finished": False,
            }
            for intent in metadata["intents"]:
                if state.get("finished"):
                    break
                action = metadata["solution"][intent]
                state = resolve_raid_turn(
                    encounter,
                    state,
                    action,
                    targeted=(action == "attack"),
                )
            self.assertTrue(state["victory"])
            self.assertTrue(state["finished"])

            if rank == 5:
                codes = {"attack": 0, "defend": 1, "skill": 2, "interrupt": 3}
                multiplier = metadata["protocol_multiplier"]
                offset = metadata["protocol_offset"]
                self.assertIn(multiplier, (1, 3))
                for intent, encoded in metadata["encoded_protocol"].items():
                    decoded = (multiplier * (int(encoded) - offset)) % 4
                    self.assertEqual(decoded, codes[metadata["base_solution"][intent]])
                pair = metadata["response_override"]
                base = dict(metadata["base_solution"])
                base[pair[0]], base[pair[1]] = base[pair[1]], base[pair[0]]
                self.assertEqual(base, metadata["solution"])

    def test_initiate_cognitive_load_stays_introductory_across_seed_matrix(self):
        for seed_index in range(32):
            seed = f"arcade-initiate-load-{seed_index:03d}"
            for game in self.GAMES:
                session = build_session(game, "initiate", seed)
                for encounter in session.encounters:
                    load = estimate_cognitive_load(encounter)
                    self.assertLess(
                        load["score"], 30,
                        (game, seed, load),
                    )
                    self.assertEqual(load["band"], "introductory")

    def test_substantive_difficulty_signals_increase_with_each_tier(self):
        for seed_index in range(self.SEED_COUNT):
            seed = f"arcade-difficulty-profile-{seed_index:03d}"
            per_game = {game: [] for game in self.GAMES}
            for tier in self.TIERS:
                for game in self.GAMES:
                    session = build_session(game, tier, seed)
                    per_game[game].append(session.encounters[0].metadata)

            paradox = per_game["paradox"]
            fracture = per_game["fracture"]
            cipher = per_game["cipher"]
            raid = per_game["raid"]

            for previous, current in zip(paradox, paradox[1:]):
                self.assertGreater(len(current["events"]), len(previous["events"]))
                self.assertGreater(current["witness_depth"], previous["witness_depth"])

            for previous, current in zip(fracture, fracture[1:]):
                self.assertGreater(len(current["proof_loads"]), len(previous["proof_loads"]))
                self.assertGreater(
                    current["minimum_explanation_words"],
                    previous["minimum_explanation_words"],
                )

            for rank, metadata in enumerate(cipher):
                single_layer = metadata.get("cipher_mode") in {"caesar_only", "rail_fence_only"}
                if single_layer:
                    self.assertEqual(metadata["key_length"], 1)
                else:
                    self.assertGreaterEqual(metadata["key_length"], 3 + rank)
                if rank == 0:
                    self.assertEqual(metadata["minimum_explanation_words"], 0)
                    self.assertFalse(metadata["requires_explanation"])
                else:
                    self.assertGreaterEqual(
                        metadata["minimum_explanation_words"],
                        4 + rank * 10 if rank < 5 else 50,
                    )
                    self.assertTrue(metadata["requires_explanation"])
                self.assertGreaterEqual(
                    sum(char.isalpha() for char in metadata["plaintext"]),
                    4 if rank == 0 else 8 if rank == 1 else 10 + rank,
                )

            for previous, current in zip(raid, raid[1:]):
                self.assertGreater(previous["player_hp"], current["player_hp"])
                self.assertGreaterEqual(current["boss_hp"], previous["boss_hp"])
            self.assertIsNone(raid[4]["encoded_protocol"])
            self.assertIsNotNone(raid[5]["encoded_protocol"])


if __name__ == "__main__":
    unittest.main()
