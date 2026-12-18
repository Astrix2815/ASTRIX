"""Deterministic multi-seed quality gates for every ASTRAL ARCADE generator."""

import unittest

from museum.arcade_session import (
    DIFFICULTY_ENCOUNTERS,
    build_session,
    decrypt_cipher_signal,
    encounter_count,
    question_fingerprint,
    resolve_raid_turn,
    validate_impossible_proof,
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

        if encounter.game == "paradox":
            graph = metadata["graph"]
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
            self.assertFalse(_reachable(graph, path[-1], path[0]))
            self.assertEqual(metadata["witness_depth"], len(path) - 1)
            self.assertEqual(metadata["tier_rank"], rank)
            self.assertEqual(len(metadata["events"]), 6 + rank * 2)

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

        elif encounter.game == "fracture":
            loads = metadata["proof_loads"]
            capacity = metadata["capacity"]
            overloaded = [
                label for label, load in loads.items()
                if int(load) > int(capacity)
            ]
            self.assertEqual(overloaded, [chr(65 + metadata["overloaded_index"])])
            self.assertEqual(len(loads), 4 + rank * 2)
            self.assertEqual(metadata["boundary_loads"], [capacity, capacity - 1])
            self.assertEqual(metadata["tier_rank"], rank)

            if rank == 5:
                audit = "AUDIT: " + "; ".join(
                    f"{label}={int(load)}"
                    for label, load in sorted(loads.items())
                )
                certificate = (
                    encounter.answer + "\n"
                    + ("The measured load exceeds the reactor limit; all other links are safe. " * 12)
                    + f"\n{audit}\nOVERLOAD: {overloaded[0]}"
                )
                self.assertTrue(validate_impossible_proof(encounter, certificate))
                first_label, first_load = sorted(loads.items())[0]
                bad_audit = audit.replace(
                    f"{first_label}={int(first_load)}",
                    f"{first_label}={int(first_load) + 1}",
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
            self.assertGreaterEqual(len(key), 3 + rank)
            self.assertGreaterEqual(sum(char.isalpha() for char in plaintext), 10 + rank)
            self.assertEqual(
                decrypt_cipher_signal(metadata["ciphertext"], key, shift),
                plaintext,
            )

            if rank == 5:
                certificate = (
                    f"DECRYPTION: KEY={key}; SHIFT={shift}; "
                    f"INTERMEDIATE={metadata['intermediate']}; PLAINTEXT={plaintext}"
                )
                proof = (
                    plaintext + "\n"
                    + ("The repeating key reverses the first layer before the signed shift is undone. " * 12)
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
                    self.assertEqual(decoded, codes[metadata["solution"][intent]])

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
                self.assertGreaterEqual(metadata["key_length"], 3 + rank)
                self.assertGreaterEqual(
                    metadata["minimum_explanation_words"],
                    4 + rank * 15 if rank < 5 else 80,
                )
                self.assertGreaterEqual(
                    sum(char.isalpha() for char in metadata["plaintext"]),
                    10 + rank,
                )

            for previous, current in zip(raid, raid[1:]):
                self.assertGreater(previous["player_hp"], current["player_hp"])
                self.assertGreaterEqual(current["boss_hp"], previous["boss_hp"])
            self.assertIsNone(raid[4]["encoded_protocol"])
            self.assertIsNotNone(raid[5]["encoded_protocol"])


if __name__ == "__main__":
    unittest.main()
