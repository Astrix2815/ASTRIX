import unittest

from museum.abilities import compute_team_loadout_buffs, get_character_ability
from museum.astral_resonance import active_character_bonds
from museum.build_guides import GUIDE_ROSTERS
from museum.buff_research import (
    PAIR_SYNERGIES,
    CROSS_GAME_BONDS,
    BOND_MEMBER_ALIASES,
    PAIR_SYNERGY_CAPS,
    get_active_pair_synergies,
    get_active_cross_game_bonds,
)


class MuseumResearchBuffTests(unittest.TestCase):
    def test_pair_requires_every_member_and_ignores_slot_order(self):
        active = get_active_pair_synergies(["sw999", "firefly", "aha"])
        self.assertEqual([rule["id"] for rule in active], ["hsr_aha_silver_wolf_999"])
        self.assertEqual(
            get_active_pair_synergies(["sw999", "firefly"]),
            [],
        )

    def test_pair_buffs_are_applied_to_museum_team_totals(self):
        result = compute_team_loadout_buffs(["Aha", "Silver Wolf Lv.999"], {})
        self.assertGreaterEqual(result["synergy_flat"], 0.12)
        self.assertGreaterEqual(result["luck_mult"], 0.08)
        self.assertEqual(
            [rule["id"] for rule in result["pair_synergies"]],
            ["hsr_aha_silver_wolf_999"],
        )

    def test_multi_pair_bonuses_obey_pair_only_caps(self):
        # A four-slot team can activate overlapping rules only when all
        # required members are present; the pair-only total remains bounded.
        result = compute_team_loadout_buffs(
            ["Laevatain", "Wulfgard", "Akekuri", "Ardelia"], {}
        )
        self.assertLessEqual(result["pair_bonus"]["coin_mult"], PAIR_SYNERGY_CAPS["coin_mult"])
        self.assertLessEqual(result["pair_bonus"]["extra_drop"], PAIR_SYNERGY_CAPS["extra_drop"])

    def test_every_rule_has_a_source_and_explicit_astrix_effect(self):
        for rule in PAIR_SYNERGIES:
            self.assertTrue(rule["source_url"].startswith("https://"))
            self.assertTrue(rule["source_note"])
            self.assertTrue(rule["buff"])
            self.assertIn("museum_effect", rule)

    def test_shared_mechanics_can_discover_new_cross_game_collection_bonds(self):
        bonds = get_active_cross_game_bonds(["acheron", "zhongli"])
        discovered = next(item for item in bonds if item.get("discovered"))
        self.assertEqual(discovered["name"], "Nullspace Accord")
        self.assertEqual(discovered["effect_type"], "collection_visual")
        self.assertFalse(discovered["combat_effect"])
        self.assertIn("debuff", discovered["id"])

    def test_multiverse_bond_catalog_reaches_one_tenth_of_the_character_directory(self):
        total_characters = sum(len(names) for names in GUIDE_ROSTERS.values())
        self.assertGreaterEqual(len(CROSS_GAME_BONDS), total_characters // 10)
        self.assertEqual(len({bond["id"] for bond in CROSS_GAME_BONDS}), len(CROSS_GAME_BONDS))

    def test_every_bond_uses_real_roster_members_and_keeps_combat_effects_disabled(self):
        roster_keys = {
            game: {
                "".join(ch for ch in name.lower() if ch.isalnum())
                for name in names
            }
            for game, names in GUIDE_ROSTERS.items()
        }
        for bond in CROSS_GAME_BONDS:
            self.assertGreaterEqual(len(bond["members"]), 2, bond["id"])
            self.assertEqual(len(bond["members"]), len(bond["games"]), bond["id"])
            self.assertFalse(bond.get("combat_effect", False), bond["id"])
            for member, game in zip(bond["members"], bond["games"]):
                slug = BOND_MEMBER_ALIASES.get(member, member)
                self.assertIn(slug, roster_keys[game], bond["id"])

    def test_bond_archive_supports_same_world_squads_and_five_world_discoveries(self):
        self.assertTrue(any(
            len(bond["members"]) >= 4 and len(set(bond["games"])) == 1
            for bond in CROSS_GAME_BONDS
        ))
        self.assertTrue(any(
            len(set(bond["games"])) == len(GUIDE_ROSTERS)
            for bond in CROSS_GAME_BONDS
        ))

    def test_four_member_same_world_bond_resolves_canonical_kazuha_name(self):
        active = get_active_cross_game_bonds(
            ["Raiden Shogun", "Kujou Sara", "Kazuha", "Bennett"]
        )
        self.assertIn(
            "Shogun's Grand Formation",
            [bond["name"] for bond in active],
        )

    def test_active_multiverse_bonds_gain_archaeology_only_rewards(self):
        bonds = get_active_cross_game_bonds(["Hook", "Klee"])
        bond = next(item for item in bonds if item["name"] == "Tiny Demolition Committee")
        self.assertEqual(bond["reward_type"], "archaeology")
        self.assertEqual(bond["effect_type"], "collection_visual")
        self.assertFalse(bond["combat_effect"])
        self.assertGreater(bond["archaeology_buff"].get("luck_mult", 0), 0)
        self.assertGreater(bond["archaeology_buff"].get("coin_mult", 0), 0)

    def test_archaeology_bond_bonuses_flow_into_expedition_team_buffs(self):
        result = compute_team_loadout_buffs(["Hook", "Klee"], {})
        self.assertGreater(result["luck_mult"], 0)
        self.assertGreater(result["coin_mult"], 0)
        self.assertGreater(result["bond_bonus"]["luck_mult"], 0)
        self.assertGreater(result["bond_bonus"]["coin_mult"], 0)
        self.assertTrue(
            any(
                bond["name"] == "Tiny Demolition Committee"
                for bond in result["cross_game_bonds"]
            )
        )
        self.assertFalse(
            next(
                bond for bond in result["cross_game_bonds"]
                if bond["name"] == "Tiny Demolition Committee"
            )["combat_effect"]
        )

    def test_archaeology_bond_effects_are_capped_independently(self):
        result = compute_team_loadout_buffs(
            ["Hook", "Klee", "Asta", "Dori"], {}
        )
        self.assertLessEqual(result["bond_bonus"]["coin_mult"], 0.10)
        self.assertLessEqual(result["bond_bonus"]["luck_mult"], 0.12)
        self.assertLessEqual(result["bond_bonus"]["geode_chance"], 0.10)
        self.assertLessEqual(result["bond_bonus"]["bonus_fragment_chance"], 0.10)
        self.assertLessEqual(result["bond_bonus"]["synergy_flat"], 0.10)

    def test_playful_bonds_are_labelled_and_visible_from_character_lookup(self):
        playful = next(
            bond for bond in CROSS_GAME_BONDS
            if bond["id"] == "cross_tiny_demolition_committee"
        )
        self.assertEqual(playful["bond_style"], "playful")
        self.assertIn(
            "Tiny Demolition Committee",
            [bond["name"] for bond in active_character_bonds("HSR Hook")],
        )
        self.assertIn(
            "Klee",
            next(
                bond["partner"] for bond in active_character_bonds("HSR Hook")
                if bond["name"] == "Tiny Demolition Committee"
            ),
        )

    def test_unknown_characters_keep_the_safe_default_ability(self):
        self.assertEqual(
            get_character_ability("an_unresearched_character")["name"],
            "Multiverse Resonance",
        )

    def test_armament_archaeology_rewards_are_applied_and_capped_separately(self):
        result = compute_team_loadout_buffs(
            ["Silver Wolf Lv.999", "Acheron", "Kafka", "Sampo"],
            {
                "Silver Wolf Lv.999": "Admin Overflow Override",
                "Acheron": "Along the Passing Shore",
                "Kafka": "Reforged Remembrance",
                "Sampo": "Incessant Rain",
            },
        )
        self.assertTrue(result["armament_bonus"])
        self.assertLessEqual(result["armament_bonus"]["coin_mult"], 0.12)
        self.assertLessEqual(result["armament_bonus"]["luck_mult"], 0.12)
        self.assertLessEqual(result["armament_bonus"]["synergy_flat"], 0.08)
        self.assertLessEqual(result["armament_bonus"]["geode_chance"], 0.08)
        self.assertLessEqual(result["armament_bonus"]["bonus_fragment_chance"], 0.08)
        self.assertLessEqual(result["armament_bonus"]["extra_drop"], 2)
        self.assertTrue(result["slots"][0]["loadout"]["archaeology_buff"])
        self.assertFalse(result["slots"][0]["loadout"]["combat_effect"])

    def test_incompatible_armament_receives_no_archaeology_rewards(self):
        result = compute_team_loadout_buffs(
            ["Acheron"], {"Acheron": "Engulfing Lightning"}
        )
        self.assertEqual(result["armament_bonus"]["luck_mult"], 0.0)
        self.assertEqual(result["armament_bonus"]["geode_chance"], 0.0)
        self.assertEqual(result["armament_bonus"]["bonus_fragment_chance"], 0.0)

if __name__ == "__main__":
    unittest.main()
