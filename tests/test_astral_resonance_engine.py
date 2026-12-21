import unittest

from museum.astral_resonance import (
    CHARACTER_DIRECTORY,
    SCORE_WEIGHTS,
    evaluate_weapon,
    get_character_profile,
    get_directory_stats,
    rank_compatible_weapons,
    recommend_from_inventory,
    claim_signature_bond,
    active_character_bonds,
    ASTRAL_CHARACTER_PROFILES,
    PROFILE_NAME_ALIASES,
    CHARACTER_DIRECTORY,
)
from museum.abilities import evaluate_slot_loadout


class AstralResonanceEngineTests(unittest.TestCase):
    def test_all_388_roster_entries_are_preserved_with_duplicate_names_scoped_by_game(self):
        stats = get_directory_stats()
        self.assertEqual(stats["total"], 388)
        self.assertEqual(
            stats["by_game"],
            {"HSR": 94, "GI": 131, "WUWA": 61, "ZZZ": 66, "AE": 36},
        )
        self.assertEqual(len(CHARACTER_DIRECTORY), 388)
        self.assertEqual(
            stats["verified_by_game"],
            {"HSR": 94, "GI": 131, "WUWA": 61, "ZZZ": 63, "AE": 36},
        )

    def test_current_curated_profiles_are_separate_from_external_build_directory(self):
        stats = get_directory_stats()
        self.assertEqual(stats["curated"], 53)
        self.assertGreaterEqual(stats["weapon_family_verified"], 383)
        self.assertEqual(stats["signature_assigned"], 52)
        self.assertGreaterEqual(stats["primary_fit_assigned"], 330)
        self.assertEqual(
            stats["weapon_family_pending"] + stats["weapon_family_verified"],
            stats["total"],
        )


    def test_silver_wolf_lv999_uses_her_official_signature_light_cone(self):
        profile = get_character_profile("HSR Silver Wolf Lv.999")
        self.assertEqual(profile["signature"], "Welcome to the Cosmic City")
        signature = evaluate_weapon(
            "HSR Silver Wolf Lv.999", "Welcome to the Cosmic City"
        )
        self.assertTrue(signature["compatible"])
        self.assertTrue(signature["is_signature"])
        self.assertEqual(signature["score"], 100)
        astrix_concept = evaluate_weapon(
            "HSR Silver Wolf Lv.999", "Admin Overflow Override"
        )
        self.assertTrue(astrix_concept["compatible"])
        self.assertFalse(astrix_concept["is_signature"])

    def test_endministrator_uses_grand_vision_as_official_signature(self):
        profile = get_character_profile("AE Endministrator")
        self.assertEqual(profile["signature"], "Grand Vision")
        fit = evaluate_weapon("AE Endministrator", "Grand Vision")
        self.assertTrue(fit["compatible"])
        self.assertTrue(fit["is_signature"])

    def test_perlica_has_an_astrix_primary_fit_not_a_fabricated_signature(self):
        profile = get_character_profile("AE Perlica")
        self.assertIsNone(profile.get("signature"))
        self.assertEqual(profile["primary_fit"], "Stanza of Memorials")
        ranked = rank_compatible_weapons("AE Perlica")
        self.assertEqual(ranked[0]["name"], "Stanza of Memorials")
        self.assertTrue(ranked[0]["is_primary_fit"])
        self.assertFalse(ranked[0]["is_signature"])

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

    def test_curated_signature_is_guaranteed_first_and_alternatives_remain_viable(self):
        ranked = rank_compatible_weapons("Acheron")
        signature = next(item for item in ranked if item["is_signature"])
        alternatives = [item for item in ranked if item["is_alternative"]]
        self.assertEqual(signature["score"], 100)
        self.assertTrue(alternatives)
        self.assertGreaterEqual(alternatives[0]["raw_score"], 80)
        self.assertLess(alternatives[0]["score"], signature["score"])

    def test_every_curated_signature_outranks_all_compatible_weapons_across_five_games(self):
        games = {"HSR", "GI", "WUWA", "ZZZ", "AE"}
        checked = 0
        for slug, profile in ASTRAL_CHARACTER_PROFILES.items():
            if profile.get("game") not in games or not profile.get("signature"):
                continue
            character = PROFILE_NAME_ALIASES.get(slug, slug)
            ranked = rank_compatible_weapons(f"{profile['game']} {character}")
            signature = next((item for item in ranked if item["is_signature"]), None)
            self.assertIsNotNone(signature, character)
            self.assertEqual(signature["score"], 100)
            self.assertTrue(all(item["score"] < 100 for item in ranked if not item["is_signature"]))
            self.assertEqual(ranked[0]["name"], profile["signature"])
            checked += 1
        self.assertEqual(checked, 52)

    def test_score_weights_are_explicit_and_sum_to_one(self):
        self.assertAlmostEqual(sum(SCORE_WEIGHTS.values()), 1.0)

    def test_inventory_recommendation_never_offers_wrong_weapon_family(self):
        good = recommend_from_inventory(
            ["Along the Passing Shore", "Engulfing Lightning"],
            ["Acheron"],
        )[0]
        self.assertFalse(good["missing"])
        self.assertEqual(good["weapon"], "Along the Passing Shore")
        self.assertTrue(good["is_signature"])
        bad = recommend_from_inventory(["Engulfing Lightning"], ["Acheron"])[0]
        self.assertTrue(bad["missing"])
        self.assertEqual(bad["weapon_class"], "Nihility")

    def test_inventory_recommendation_marks_generated_primary_fit_without_calling_it_signature(self):
        generated = next(
            item for item in CHARACTER_DIRECTORY.values()
            if item.get("signature_mode") == "astrix_generated"
        )
        result = recommend_from_inventory(
            [generated["primary_fit"]], [f"{generated['game']} {generated['name']}"]
        )[0]
        self.assertEqual(result["weapon"], generated["primary_fit"])
        self.assertFalse(result["is_signature"])
        self.assertTrue(result["is_primary_fit"])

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

    def test_every_assigned_signature_obeys_the_character_weapon_family(self):
        for item in CHARACTER_DIRECTORY.values():
            if not item.get("signature"):
                continue
            character = f"{item['game']} {item['name']}"
            with self.subTest(character=character, signature=item["signature"]):
                result = evaluate_weapon(character, item["signature"])
                self.assertTrue(result.get("compatible"), result)

    def test_every_curated_signature_and_alternative_matches_character_weapon_family(self):
        for slug, profile in ASTRAL_CHARACTER_PROFILES.items():
            character = PROFILE_NAME_ALIASES.get(slug, slug)
            items = (
                ([profile["signature"]] if profile.get("signature") else [])
                + ([profile["primary_fit"]] if profile.get("primary_fit") else [])
                + list(profile["alternatives"])
            )
            for weapon in items:
                with self.subTest(character=character, weapon=weapon):
                    result = evaluate_weapon(character, weapon)
                    self.assertTrue(result.get("compatible"), result)

    def test_endfield_laevatain_uses_sword_and_rejects_greatsword(self):
        profile = get_character_profile("AE Laevatain")
        self.assertEqual(profile["weapon_class"], "Sword")
        self.assertEqual(profile["signature"], "Forgeborn Scathe")
        self.assertTrue(evaluate_weapon("Laevatain", "Forgeborn Scathe")["compatible"])
        self.assertEqual(
            evaluate_weapon("Laevatain", "Khravengger")["status"],
            "incompatible",
        )

    def test_cross_game_weapon_family_indices_cover_multiple_rosters(self):
        self.assertEqual(get_character_profile("GI Aino")["weapon_class"], "Claymore")
        self.assertEqual(get_character_profile("WUWA Camellya")["weapon_class"], "Sword")
        self.assertEqual(get_character_profile("ZZZ Miyabi")["weapon_class"], "Anomaly")
        self.assertEqual(get_character_profile("AE Perlica")["weapon_class"], "Arts Unit")
        self.assertEqual(get_character_profile("AE Kay")["weapon_class"], "Polearm")
        self.assertEqual(get_character_profile("AE Purrchena")["weapon_class"], "Sword")
        self.assertEqual(get_character_profile("AE Si")["weapon_class"], "Greatsword")

    def test_character_synergy_lookup_shows_cross_game_bond_partner(self):
        bonds = active_character_bonds("Acheron")
        storm = next(item for item in bonds if item["name"] == "Stormbound Blades")
        self.assertEqual(storm["type"], "cross_game_candidate")
        self.assertEqual(storm["partner"], "GI Raiden Shogun")
        self.assertFalse(storm["combat_effect"])

    def test_inventory_recommendations_keep_duplicate_names_scoped_to_their_games(self):
        matches = recommend_from_inventory(
            [],
            ["WUWA Lucy", "ZZZ Lucy"],
        )
        lucy_matches = [item for item in matches if item["name"] == "Lucy"]
        self.assertEqual({item["game"] for item in lucy_matches}, {"WUWA", "ZZZ"})
        self.assertEqual(len(lucy_matches), 2)

    def test_inventory_recommendations_do_not_cross_rank_duplicate_game_weapons(self):
        wuwa = recommend_from_inventory([], ["WUWA Lucy"])
        zzz = recommend_from_inventory([], ["ZZZ Lucy"])
        self.assertEqual({item["game"] for item in wuwa}, {"WUWA"})
        self.assertEqual({item["game"] for item in zzz}, {"ZZZ"})

    def test_character_synergy_lookup_includes_trait_discovered_cross_game_bonds(self):
        bonds = active_character_bonds("HSR Acheron")
        discovered = [
            item for item in bonds
            if item.get("discovered") and item["name"] == "Nullspace Accord"
        ]
        self.assertTrue(discovered)
        self.assertEqual(discovered[0]["partner"], "GI Zhongli")
        self.assertFalse(discovered[0]["combat_effect"])

    def test_generated_family_fit_is_not_mislabeled_as_a_source_signature(self):
        generated = next(
            item for item in CHARACTER_DIRECTORY.values()
            if item.get("signature_mode") == "astrix_generated"
        )
        character = f"{generated['game']} {generated['name']}"
        self.assertNotIn("signature", generated)
        self.assertTrue(generated.get("primary_fit"))
        fit = evaluate_weapon(character, generated["primary_fit"])
        self.assertTrue(fit["compatible"])
        self.assertFalse(fit["is_signature"])
        self.assertTrue(fit["is_primary_fit"])
        loadout = evaluate_slot_loadout(character, generated["primary_fit"])
        self.assertEqual(loadout["match_type"], "primary_fit")
        self.assertEqual(
            loadout["special_bond"]["description"],
            "Character × ASTRIX Primary Fit",
        )

    def test_signature_resonance_exp_is_awarded_once_and_rejects_other_compatible_items(self):
        player = {"resonance_exp": 0, "resonance_bonds": []}
        rejected = claim_signature_bond(player, "Acheron", "Eyes of the Prey")
        self.assertFalse(rejected["awarded"])
        first = claim_signature_bond(player, "Acheron", "Along the Passing Shore")
        second = claim_signature_bond(player, "Acheron", "Along the Passing Shore")
        self.assertTrue(first["awarded"])
        self.assertEqual(first["amount"], 100)
        self.assertFalse(second["awarded"])
        self.assertEqual(player["resonance_exp"], 100)
        self.assertEqual(len(player["resonance_bonds"]), 1)

    def test_robin_and_summeretto_have_distinct_curated_paths_and_signatures(self):
        robin = get_character_profile("HSR Robin")
        summer = get_character_profile("HSR Robin Summeretto")
        self.assertEqual(robin["weapon_class"], "Harmony")
        self.assertEqual(robin["signature"], "Flowing Nightglow")
        self.assertEqual(summer["weapon_class"], "Remembrance")
        self.assertEqual(summer["signature"], "Rise and Sing")
        self.assertTrue(evaluate_weapon("HSR Robin", "Flowing Nightglow")["is_signature"])
        self.assertTrue(evaluate_weapon("HSR Robin Summeretto", "Rise and Sing")["is_signature"])
        self.assertEqual(
            rank_compatible_weapons("HSR Robin Summeretto")[0]["name"],
            "Rise and Sing",
        )

    def test_unverified_zzz_entries_have_no_guessed_weapon_or_signature(self):
        for name in ("Cecilia", "Hugie", "The Storyteller"):
            with self.subTest(name=name):
                query = f"ZZZ {name}"
                profile = get_character_profile(query)
                self.assertIsNotNone(profile)
                self.assertIsNone(profile.get("weapon_class"))
                self.assertFalse(profile.get("signature"))
                self.assertEqual(rank_compatible_weapons(query), [])


if __name__ == "__main__":
    unittest.main()
