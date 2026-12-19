"""Regression tests for data-agnostic ASTRAL ARCADE structural fingerprints."""
import unittest
from types import SimpleNamespace

from museum.arcade_structural import (
    structural_fingerprint, structural_profile,
    _initial_graph_color, _refined_graph_color,
)
from museum.arcade_session import (
    build_session, generate_cipher_encounter, generate_fracture_encounter,
    generate_paradox_encounter, generate_raid_encounter,
    _select_structurally_novel_candidate,
)


def encounter(game, metadata, mechanic="fixture"):
    return SimpleNamespace(game=game, metadata=metadata, mechanic=mechanic)


class ArcadeStructuralFingerprintTests(unittest.TestCase):
    def test_graph_color_caches_preserve_shape_and_reuse_refinements(self):
        _initial_graph_color.cache_clear()
        _refined_graph_color.cache_clear()
        first = encounter("paradox", {
            "graph": {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []},
        })
        relabeled = encounter("paradox", {
            "graph": {"W": [], "Z": ["W"], "Y": ["W"], "X": ["Y", "Z"]},
        })
        first_fingerprint = structural_fingerprint(first)
        initial_after_first = _initial_graph_color.cache_info()
        refined_after_first = _refined_graph_color.cache_info()
        second_fingerprint = structural_fingerprint(relabeled)

        self.assertEqual(first_fingerprint, second_fingerprint)
        self.assertGreater(refined_after_first.hits, 0)
        self.assertGreater(_initial_graph_color.cache_info().hits, initial_after_first.hits)
        self.assertLessEqual(_initial_graph_color.cache_info().currsize, 512)
        self.assertLessEqual(_refined_graph_color.cache_info().currsize, 16384)

    def test_paradox_graph_ignores_event_labels_and_mapping_order(self):
        left = encounter("paradox", {
            "graph": {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []},
            "witness_depth": 2,
        })
        right = encounter("paradox", {
            "graph": {"X": [], "Z": ["X"], "Y": ["X"], "W": ["Y", "Z"]},
            "witness_depth": 2,
        })
        self.assertEqual(structural_fingerprint(left), structural_fingerprint(right))

    def test_paradox_branching_change_changes_structural_bucket(self):
        chain = encounter("paradox", {"graph": {"A": ["B"], "B": ["C"], "C": []}})
        fork = encounter("paradox", {"graph": {"A": ["B", "C"], "B": [], "C": []}})
        self.assertNotEqual(structural_fingerprint(chain), structural_fingerprint(fork))

    def test_fracture_ignores_raw_numbers_but_keeps_limit_relationships(self):
        first = encounter("fracture", {
            "variant": "dual_capacity_bus", "capacity": 100,
            "loads": [100, 80, 112], "effective_loads": [100, 80, 112],
            "bus_caps": [100, 90, 105], "phases": [],
        })
        second = encounter("fracture", {
            "variant": "dual_capacity_bus", "capacity": 200,
            "loads": [200, 160, 224], "effective_loads": [200, 160, 224],
            "bus_caps": [200, 180, 210], "phases": [],
        })
        self.assertEqual(structural_fingerprint(first), structural_fingerprint(second))

    def test_fracture_distinguishes_global_and_dual_limit_models(self):
        metadata = {
            "capacity": 100, "loads": [100, 80, 112],
            "effective_loads": [100, 80, 112], "bus_caps": [100, 100, 100],
        }
        global_model = encounter("fracture", {**metadata, "variant": "global_reactor_limit"})
        dual_model = encounter("fracture", {**metadata, "variant": "dual_capacity_bus"})
        self.assertNotEqual(structural_fingerprint(global_model), structural_fingerprint(dual_model))

    def test_cipher_distinguishes_single_and_layered_decoding(self):
        caesar = encounter("cipher", {"cipher_mode": "caesar_only", "key_length": 0})
        layered = encounter("cipher", {"cipher_mode": "classic_layers", "key_length": 6})
        self.assertNotEqual(structural_fingerprint(caesar), structural_fingerprint(layered))

    def test_raid_ignores_boss_identity_but_keeps_turn_order_and_doctrine(self):
        first = encounter("raid", {
            "intents": ["CHARGE", "GUARD", "CHANNEL"],
            "solution": {"CHARGE": "defend", "GUARD": "attack", "CHANNEL": "skill"},
            "doctrine": "Fortress Counter", "energy_rule": "standard",
        })
        same_shape = encounter("raid", {
            "intents": ["CHARGE", "GUARD", "CHANNEL"],
            "solution": {"CHARGE": "defend", "GUARD": "attack", "CHANNEL": "skill"},
            "doctrine": "Fortress Counter", "energy_rule": "standard",
        })
        changed_order = encounter("raid", {
            "intents": ["GUARD", "CHARGE", "CHANNEL"],
            "solution": {"CHARGE": "defend", "GUARD": "attack", "CHANNEL": "skill"},
            "doctrine": "Fortress Counter", "energy_rule": "standard",
        })
        self.assertEqual(structural_fingerprint(first), structural_fingerprint(same_shape))
        self.assertNotEqual(structural_fingerprint(first), structural_fingerprint(changed_order))

    def test_reasoning_archetype_overlays_change_structural_profiles(self):
        paradox_base = encounter("paradox", {
            "graph": {"A": ["B"], "B": ["C"], "C": []},
        })
        paradox_intervention = encounter("paradox", {
            "graph": {"A": ["B"], "B": ["C"], "C": []},
            "reasoning_archetype": "causal_intervention",
            "intervention_edge": ["A", "B"],
            "intervention_affected": ["B", "C"],
        })
        self.assertNotEqual(
            structural_fingerprint(paradox_base),
            structural_fingerprint(paradox_intervention),
        )

        fracture_base = encounter("fracture", {
            "variant": "dual_capacity_bus", "capacity": 100,
            "loads": [100, 80], "effective_loads": [100, 80],
            "bus_caps": [100, 90],
        })
        fracture_cut = encounter("fracture", {
            "variant": "dual_capacity_bus", "capacity": 100,
            "loads": [100, 80], "effective_loads": [100, 80],
            "bus_caps": [100, 90],
            "reasoning_archetype": "minimum_cut",
            "minimum_cut_edges": ["L1", "L4"],
            "minimum_cut_network": [
                {"id": "L1", "source": "S", "target": "A", "cost": 3},
                {"id": "L2", "source": "S", "target": "B", "cost": 7},
                {"id": "L3", "source": "A", "target": "T", "cost": 15},
                {"id": "L4", "source": "B", "target": "T", "cost": 31},
            ],
        })
        self.assertNotEqual(
            structural_fingerprint(fracture_base),
            structural_fingerprint(fracture_cut),
        )

        cipher_base = encounter("cipher", {
            "cipher_mode": "classic_layers", "key_length": 6,
        })
        cipher_crib = encounter("cipher", {
            "cipher_mode": "classic_layers", "key_length": 6,
            "reasoning_archetype": "known_plaintext_checksum",
            "known_plaintext_crib": "ORIO",
            "integrity_checksum": 317,
        })
        self.assertNotEqual(
            structural_fingerprint(cipher_base),
            structural_fingerprint(cipher_crib),
        )

        raid_base = encounter("raid", {
            "intents": ["CHARGE", "GUARD", "CHANNEL"],
            "solution": {"CHARGE": "defend", "GUARD": "attack", "CHANNEL": "skill"},
            "doctrine": "Fortress Counter",
        })
        raid_carryover = encounter("raid", {
            "intents": ["CHARGE", "GUARD", "CHANNEL"],
            "solution": {"CHARGE": "defend", "GUARD": "attack", "CHANNEL": "skill"},
            "doctrine": "Fortress Counter",
            "reasoning_archetype": "turn_order_carryover",
            "carryover_rule": "interrupt_stagger",
            "carryover_damage": 12,
        })
        self.assertNotEqual(
            structural_fingerprint(raid_base),
            structural_fingerprint(raid_carryover),
        )

    def test_profiles_are_deterministic_and_expose_reasonable_features(self):
        item = generate_paradox_encounter("structural-determinism", 0, "expert")
        first = structural_profile(item)
        second = structural_profile(item)
        self.assertEqual(first, second)
        self.assertEqual(first["game"], "paradox")
        self.assertGreaterEqual(first["shape"]["nodes"], 5)

    def test_all_four_generators_have_nonempty_structural_profiles(self):
        generated = (
            generate_paradox_encounter("structural-all", 0, "expert"),
            generate_fracture_encounter("structural-all", 0, "expert"),
            generate_cipher_encounter("structural-all", 0, "expert"),
            generate_raid_encounter("structural-all", 0, "expert"),
        )
        for item in generated:
            with self.subTest(game=item.game):
                profile = structural_profile(item)
                self.assertEqual(len(profile["fingerprint"]), 20)
                self.assertTrue(profile["shape"])

    def test_soft_structural_selector_prefers_least_used_and_is_deterministic(self):
        used = ("used", 1, None, "p1", "s1", set())
        fresh = ("fresh", 4, None, "p2", "s2", set())
        later = ("used", 7, None, "p3", "s3", set())
        self.assertIs(
            _select_structurally_novel_candidate([used, fresh, later], {"used": 2}),
            fresh,
        )
        self.assertIs(
            _select_structurally_novel_candidate([later, fresh], {}),
            fresh,
        )

    def test_session_generation_and_answer_contract_are_unchanged(self):
        session = build_session("cipher", "adept", "structural-no-side-effects")
        for item in session.encounters:
            item.validate()
            self.assertTrue(item.answer)
            self.assertIn(item.answer, item.options)


if __name__ == "__main__":
    unittest.main()
