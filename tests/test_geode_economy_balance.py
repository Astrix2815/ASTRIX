import unittest

from museum.config import GEODE_STONES


class GeodeEconomyBalanceTests(unittest.TestCase):
    def test_every_geode_has_sixty_percent_base_full_unlock_chance(self):
        self.assertEqual(set(GEODE_STONES), {"rough", "astral", "primordial"})
        for stone_key, config in GEODE_STONES.items():
            with self.subTest(stone=stone_key):
                self.assertAlmostEqual(config["full_item_chance"], 0.60)
                self.assertIn("60%", config["desc"])

    def test_geode_purchase_prices_are_between_one_and_five_million_coins(self):
        expected = {
            "rough": 1_000_000,
            "astral": 3_000_000,
            "primordial": 5_000_000,
        }
        self.assertEqual(
            {key: config["cost"] for key, config in GEODE_STONES.items()},
            expected,
        )
        for stone_key, config in GEODE_STONES.items():
            with self.subTest(stone=stone_key):
                self.assertGreaterEqual(config["cost"], 1_000_000)
                self.assertLessEqual(config["cost"], 5_000_000)


if __name__ == "__main__":
    unittest.main()
