import unittest

from museum.progression_simulation import (
    build_progression_upgrade_report,
    upgrade_cost,
)


class ProgressionUpgradeSimulationTests(unittest.TestCase):
    def test_upgrade_cost_matches_live_linear_formula(self):
        self.assertEqual(upgrade_cost(1, 800), 800)
        self.assertEqual(upgrade_cost(5, 800, 8), (5 + 6 + 7) * 800)
        self.assertEqual(upgrade_cost(99, 1000, 100), 99_000)

    def test_report_uses_incremental_expedition_income_not_total_income(self):
        report = build_progression_upgrade_report(max_level=3)
        first = report["excavation"][0]
        self.assertEqual(first["next_upgrade_cost"], 800)
        self.assertEqual(first["base_coins_per_expedition_before"], 1_078)
        self.assertEqual(first["base_coins_per_expedition_after"], 2_086)
        self.assertEqual(first["incremental_coins_per_full_expedition"], 1_008)
        self.assertEqual(
            first["full_expedition_claims_to_recover_upgrade_cost"],
            round(800 / 1_008, 4),
        )

    def test_museum_is_not_assigned_speculative_coin_return(self):
        report = build_progression_upgrade_report(max_level=2)
        first = report["museum"][0]
        self.assertEqual(first["display_slots_before"], 3)
        self.assertEqual(first["display_slots_after"], 4)
        self.assertIsNone(first["direct_coin_return"])

    def test_cumulative_cost_to_max_matches_arithmetic_series(self):
        report = build_progression_upgrade_report(max_level=100)
        self.assertEqual(report["total_cost_to_max"]["excavation"], sum(range(1, 100)) * 800)
        self.assertEqual(report["total_cost_to_max"]["museum"], sum(range(1, 100)) * 1_000)

    def test_invalid_parameters_are_rejected(self):
        with self.assertRaises(ValueError):
            upgrade_cost(100, 800)
        with self.assertRaises(ValueError):
            build_progression_upgrade_report(expedition_hours=0)


if __name__ == "__main__":
    unittest.main()
