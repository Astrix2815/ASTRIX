import unittest

from museum.astral_resonance import (
    CHARACTER_DIRECTORY,
    SCORE_WEIGHTS,
    evaluate_weapon,
    get_character_profile,
    get_directory_stats,
    rank_compatible_weapons,
    recommend_from_inventory,
)
from museum.abilities import evaluate_slot_loadout


class AstralResonanceEngineTests(unittest.TestCase):
    def test_all_386_roster_entries_are_preserved_with_duplicate_names_scoped_by_game(self):
        stats = get_directory_stats()
        self.assertEqual(stats["total"], 386)
        self.assertEqual(
            stats["by_game"],
            {"HSR": 94, "GI": 129, "WUWA": 61, "ZZZ": 66, "AE": 36},
        )
        self.assertEqual(len(CHARACTER_DIRECTORY), 386)

    def test_current_curated_profiles_are_separate_from_external_build_directory(self):
        stats = get_directory_stats()
        self.assertEqual(stats["curated"], 49)
        self.assertGreaterEqual(stats["weapon_family_verified"], 86)
        self.assertEqual(
            stats["weapon_family_pending"] + stats["weapon_family_verified"],
            stats["total"],
        )

    def test_full_hsr_roster_has_verified_light_cone_path_restrictions(self):
        for name in ("Acheron", "Kafka", "Silver Wolf Lv.999", "Aha", "Robin"):
            with self.subTest(name=name):
                self.assertIsNotNone(get_character_profile(f"HSR {name}")["weapon_class"])
        self.assertEqual(
            get_character_profile("HSR Acheron")["weapon_class"],
            "Nihility",
        )
        self.assertEqual(
            get_character_profile("HSR Silver Wolf Lv.999")["weapon_class"],
            "Elation",
        )

    def test_game_prefix_resolves_duplicate_names(self):
        self.assertIsNone(get_character_profile("Lucy"))
        self.assertEqual(get_character_profile("ZZZ Lucy")["game"], "ZZZ")
        self.assertEqual(get_character_profile("WUWA Lucy")["game"], "WUWA")

    def test_legal_weapon_family_is_a_hard_constraint(self):
        fit = evaluate_weapon("Acheron", "Along the Passing Shore")
        self.assertTrue(fit["compatible"])
        mismatch = evaluate_weapon("Acheron", "Engulfing Lightning")
        self.assertFalse(mismatch["compatible"])
        self.assertEqual(mismatch["status"], "incompatible")

    def test_signature_is_not_automatically_a_100_and_alternatives_remain_viable(self):
        ranked = rank_compatible_weapons("Acheron")
        signature = next(item for item in ranked if item["is_signature"])
        alternatives = [item for item in ranked if item["is_alternative"]]
        self.assertLess(signature["score"], 100)
        self.assertTrue(alternatives)
        self.assertGreaterEqual(alternatives[0]["score"], 80)
        self.assertLessEqual(alternatives[0]["score"], signature["score"])

    def test_score_weights_are_explicit_and_sum_to_one(self):
        self.assertAlmostEqual(sum(SCORE_WEIGHTS.values()), 1.0)

    def test_inventory_recommendation_never_offers_wrong_weapon_family(self):
        good = recommend_from_inventory(
            ["Along the Passing Shore", "Engulfing Lightning"],
            ["Acheron"],
        )[0]
        self.assertFalse(good["missing"])
        self.assertEqual(good["weapon"], "Along the Passing Shore")
        bad = recommend_from_inventory(["Engulfing Lightning"], ["Acheron"])[0]
        self.assertTrue(bad["missing"])
        self.assertEqual(bad["weapon_class"], "Nihility")

    def test_wrong_weapon_gets_no_museum_buff_or_special_bond(self):
        result = evaluate_slot_loadout("Acheron", "Engulfing Lightning")
        self.assertEqual(result["match_type"], "incompatible")
        self.assertIsNone(result["special_bond"])
        self.assertEqual(result["buff"]["coin_mult"], 0.0)

    def test_signature_activates_collection_bond_without_claiming_combat_effect(self):
        result = evaluate_slot_loadout("Acheron", "Along the Passing Shore")
        self.assertEqual(result["special_bond"]["name"], "Perfect Synchronization")
        self.assertFalse(result["special_bond"]["combat_effect"])
        self.assertEqual(result["special_bond"]["resonance_exp"], 100)

    def test_unverified_character_has_no_guessed_weapon_suggestions(self):
        profile = get_character_profile("Aino")
        self.assertIsNotNone(profile)
        self.assertIsNone(profile.get("weapon_class"))
        self.assertEqual(rank_compatible_weapons("Aino"), [])


if __name__ == "__main__":
    unittest.main()
