import unittest

from museum.config import GEODE_STONES
from museum.economy import geode_full_unlock_chance


class GeodeEconomyBalanceTests(unittest.TestCase):
    def test_character_full_unlock_chance_increases_by_stone_tier(self):
        expected = {"rough": 0.40, "astral": 0.50, "primordial": 0.60}
        self.assertEqual(set(GEODE_STONES), set(expected))
        for stone_key, chance in expected.items():
            with self.subTest(stone=stone_key):
                config = GEODE_STONES[stone_key]
                self.assertAlmostEqual(config["full_character_chance"], chance)
                self.assertAlmostEqual(
                    geode_full_unlock_chance(config, {"section": "Characters"}),
                    chance,
                )
                self.assertIn(f"{chance:.0%}", config["desc"])

    def test_other_entry_unlock_chance_remains_sixty_percent_for_all_stones(self):
        for stone_key, config in GEODE_STONES.items():
            with self.subTest(stone=stone_key):
                self.assertAlmostEqual(config["full_item_chance"], 0.60)
                for section in ("Armaments", "Curios"):
                    self.assertAlmostEqual(
                        geode_full_unlock_chance(config, {"section": section}),
                        0.60,
                    )

    def test_luck_charm_bonus_applies_without_changing_base_rates(self):
        self.assertAlmostEqual(
            geode_full_unlock_chance(
                GEODE_STONES["rough"], {"section": "Characters"}, has_luck_charm=True
            ),
            0.50,
        )
        self.assertAlmostEqual(
            geode_full_unlock_chance(
                GEODE_STONES["rough"], {"section": "Armaments"}, has_luck_charm=True
            ),
            0.70,
        )

    def test_geode_purchase_prices_and_progression_rewards_are_unchanged(self):
        expected = {
            "rough": (1_000_000, "Rare", 1, False),
            "astral": (3_000_000, "Epic", 2, False),
            "primordial": (5_000_000, "Legendary", 3, True),
        }
        actual = {
            key: (
                config["cost"],
                config["min_tier"],
                config["bonus_fragments"],
                config["event_only"],
            )
            for key, config in GEODE_STONES.items()
        }
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
