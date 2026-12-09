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

    def test_curated_signature_beats_higher_rarity_alternative(self):
        def lookup(name):
            if name == "Aster":
                return {
                    "game": "HSR",
                    "signature": "Aster Signature",
                    "alternatives": ["Aster Alternative"],
                }
            return None

        result = automation.build_best_armament_loadout(
            ["Aster"],
            ["Aster Signature", "Aster Alternative", "Aster Owner Weapon"],
            self.pool, lookup, self.tier_order,
        )
        self.assertEqual(result, {"Aster": "Aster Signature"})

    def test_curated_fallback_is_selected_per_game(self):
        def lookup(name):
            if name == "Luna":
                return {
                    "game": "GI",
                    "signature": "Luna Signature",
                    "alternatives": [],
                }
            return None

        result = automation.build_best_armament_loadout(
            ["Luna"],
            ["Luna Signature", "Wrong Game"],
            self.pool, lookup, self.tier_order,
        )
        self.assertEqual(result, {"Luna": "Luna Signature"})

    def test_owner_fallback_uses_highest_owned_rarity(self):
        result = automation.build_best_armament_loadout(
            ["Rook"],
            ["Rook Owner Epic", "Rook Owner Mythic"],
            self.pool, lambda _name: None, self.tier_order,
        )
        self.assertEqual(result, {"Rook": "Rook Owner Mythic"})

    def test_unowned_and_cross_game_armaments_are_never_selected(self):
        result = automation.build_best_armament_loadout(
            ["Aster"],
            ["Wrong Game"],
            self.pool, lambda _name: None, self.tier_order,
        )
        self.assertEqual(result, {})

    def test_one_owned_copy_is_never_assigned_to_two_characters(self):
        pool = {
            "Aster": {"game": "HSR", "section": "Characters", "rarity": "Legendary"},
            "Nova": {"game": "HSR", "section": "Characters", "rarity": "Mythic"},
            "Shared": {
                "game": "HSR", "section": "Light Cones",
                "rarity": "Mythic", "owners": ["Aster", "Nova"],
            },
        }
        result = automation.build_best_armament_loadout(
            ["Aster", "Nova"], ["Shared"], pool, lambda _name: None,
            self.tier_order,
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(len(set(result.values())), 1)

    def test_valid_existing_equip_is_preserved_when_no_better_option_exists(self):
        result = automation.build_best_armament_loadout(
            ["Aster"], ["Aster Signature"], self.pool,
            lambda _name: None, self.tier_order,
            current_equipped={"Aster": "Aster Signature"},
        )
        self.assertEqual(result, {"Aster": "Aster Signature"})

    def test_curated_signature_is_allocated_before_stale_existing_equip(self):
        pool = {
            "Aster": {"game": "HSR", "section": "Characters", "rarity": "Mythic"},
            "Beryl": {"game": "HSR", "section": "Characters", "rarity": "Epic"},
            "Aster Signature": {
                "game": "HSR", "section": "Light Cones", "rarity": "Legendary",
            },
        }
        def lookup(name):
            if name == "Aster":
                return {"game": "HSR", "signature": "Aster Signature", "alternatives": []}
            return None
        result = automation.build_best_armament_loadout(
            ["Aster", "Beryl"],
            ["Aster Signature"],
            pool, lookup, self.tier_order,
            current_equipped={"Beryl": "Aster Signature"},
        )
        self.assertEqual(result, {"Aster": "Aster Signature"})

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
