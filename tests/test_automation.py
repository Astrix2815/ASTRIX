import unittest

from _loader import load

automation = load("automation")
config = load("config")


class AutoEquipBestTests(unittest.TestCase):
    def setUp(self):
        self.tier_order = config.TIER_ORDER
        self.pool = {
            "Aster": {"game": "HSR", "section": "Characters", "rarity": "Mythic"},
            "Luna": {"game": "GI", "section": "Characters", "rarity": "Legendary"},
            "Rook": {"game": "ZZZ", "section": "Characters", "rarity": "Epic"},
            "Aster Signature": {
                "game": "HSR", "section": "Light Cones", "rarity": "Epic",
            },
            "Aster Alternative": {
                "game": "HSR", "section": "Light Cones", "rarity": "Mythic",
            },
            "Aster Owner Weapon": {
                "game": "HSR", "section": "Light Cones",
                "rarity": "Legendary", "owners": ["Aster"],
            },
            "Luna Signature": {
                "game": "GI", "section": "Weapons", "rarity": "Legendary",
            },
            "Rook Owner Epic": {
                "game": "ZZZ", "section": "W-Engines",
                "rarity": "Epic", "owners": ["Rook"],
            },
            "Rook Owner Mythic": {
                "game": "ZZZ", "section": "W-Engines",
                "rarity": "Mythic", "owners": ["Rook"],
            },
            "Wrong Game": {
                "game": "GI", "section": "Weapons", "rarity": "Mythic",
                "owners": ["Aster"],
            },
        }

    def _ranked(self, name):
        scores = {
            "Aster": [
                {"name": "Aster Signature", "score": 70, "is_signature": True},
                {"name": "Aster Alternative", "score": 92},
                {"name": "Aster Owner Weapon", "score": 84},
                {"name": "Wrong Game", "score": 999},
            ],
            "Luna": [
                {"name": "Luna Signature", "score": 88, "is_signature": True},
                {"name": "Wrong Game", "score": 999},
            ],
            "Rook": [
                {"name": "Rook Owner Epic", "score": 91},
                {"name": "Rook Owner Mythic", "score": 61},
            ],
        }
        return {"game": self.pool.get(name, {}).get("game", "HSR"),
                "ranked_weapons": scores.get(name, [])}

    def test_highest_astrix_score_wins_over_signature_and_rarity(self):
        result = automation.build_best_armament_loadout(
            ["Aster"],
            ["Aster Signature", "Aster Alternative", "Aster Owner Weapon"],
            self.pool, self._ranked, self.tier_order,
        )
        self.assertEqual(result, {"Aster": "Aster Alternative"})

    def test_scores_are_compared_only_within_the_characters_game(self):
        result = automation.build_best_armament_loadout(
            ["Aster"], ["Aster Signature", "Wrong Game"],
            self.pool, self._ranked, self.tier_order,
        )
        self.assertEqual(result, {"Aster": "Aster Signature"})

    def test_highest_scored_owned_item_wins_not_highest_rarity(self):
        result = automation.build_best_armament_loadout(
            ["Rook"], ["Rook Owner Epic", "Rook Owner Mythic"],
            self.pool, self._ranked, self.tier_order,
        )
        self.assertEqual(result, {"Rook": "Rook Owner Epic"})

    def test_unowned_and_cross_game_armaments_are_never_selected(self):
        result = automation.build_best_armament_loadout(
            ["Aster"], ["Wrong Game"],
            self.pool, self._ranked, self.tier_order,
        )
        self.assertEqual(result, {})

    def test_one_owned_copy_is_never_assigned_to_two_characters(self):
        pool = {
            "Aster": {"game": "HSR", "section": "Characters"},
            "Nova": {"game": "HSR", "section": "Characters"},
            "Shared": {"game": "HSR", "section": "Light Cones"},
        }
        def lookup(name):
            return {"game": "HSR", "ranked_weapons": [
                {"name": "Shared", "score": 80 if name == "Aster" else 90}
            ]}
        result = automation.build_best_armament_loadout(
            ["Aster", "Nova"], ["Shared"], pool, lookup, self.tier_order,
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(list(result.values()), ["Shared"])
        self.assertEqual(list(result.keys()), ["Nova"])

    def test_current_equip_does_not_override_a_higher_astrix_score(self):
        result = automation.build_best_armament_loadout(
            ["Aster"],
            ["Aster Signature", "Aster Alternative"],
            self.pool, self._ranked, self.tier_order,
            current_equipped={"Aster": "Aster Signature"},
        )
        self.assertEqual(result, {"Aster": "Aster Alternative"})

    def test_missing_score_data_does_not_fall_back_to_rarity_or_signature(self):
        result = automation.build_best_armament_loadout(
            ["Aster"], ["Aster Signature", "Aster Alternative"],
            self.pool, lambda _name: {"game": "HSR", "ranked_weapons": []},
            self.tier_order,
        )
        self.assertEqual(result, {})

    def test_every_automation_pass_is_persistent_and_toggleable(self):
        automation_items = {
            key: item for key, item in config.SHOP_ITEMS.items()
            if item.get("category") == "Automation"
        }
        self.assertIn("auto_curate", automation_items)
        self.assertIn("auto_upgrade", automation_items)
        self.assertIn("auto_equip_best", automation_items)
        for item in automation_items.values():
            with self.subTest(item=item["name"]):
                self.assertTrue(item.get("toggleable"))
                self.assertFalse(item.get("consumable"))


if __name__ == "__main__":
    unittest.main()
