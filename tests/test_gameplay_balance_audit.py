import unittest

from museum.gameplay_balance_audit import (
    build_economy_sources_sinks_report,
    build_excavation_scenario_report,
    build_gameplay_balance_report,
    build_museum_capacity_synergy_report,
    simulate_collection_completion,
)


POOL = {
    "A": {"section": "Curios", "game": "ASTRIX", "id": "CUR-001", "rarity": "Common", "category": "Alpha"},
    "B": {"section": "Curios", "game": "ASTRIX", "id": "CUR-002", "rarity": "Rare", "category": "Beta"},
    "C": {"section": "Curios", "game": "ASTRIX", "id": "CUR-003", "rarity": "Epic", "category": "Gamma"},
    "Curio": {"section": "Curios", "game": "ASTRIX", "id": "CUR-001", "rarity": "Rare", "category": "Alpha"},
    "Excluded": {"section": "Curios", "game": "HSR", "id": "HSR-CURIO-1", "rarity": "Epic", "category": "Other"},
}


class GameplayBalanceAuditTests(unittest.TestCase):
    def test_excavation_compares_24h_and_36h_radar_caps_with_one_hour_recovery(self):
        report = build_excavation_scenario_report(excavation_level=10)
        self.assertEqual(report["standard_24h"]["base_coins"], 10_150)
        self.assertEqual(report["radar_36h"]["base_coins"], 15_190)
        self.assertEqual(report["radar_36h"]["coins_with_configured_multiplier"], 18_228)
        self.assertEqual(report["standard_24h"]["cycle_hours_including_rest"], 25.0)

    def test_economy_report_has_configured_sources_and_sinks(self):
        report = build_economy_sources_sinks_report()
        self.assertEqual(report["coin_sources"][2]["max_coins"], 1_200)
        self.assertEqual(report["coin_sources"][3]["max_coins"], 3_000)
        self.assertIn("museum_upgrade", {row["id"] for row in report["coin_sinks"]})
        self.assertIn("afk_radar", {row["id"] for row in report["shard_sinks"]})

    def test_museum_capacity_and_category_synergy(self):
        report = build_museum_capacity_synergy_report(
            POOL, completed_names=["A", "B", "C"], displayed_names=["A", "B", "C"], museum_level=1
        )
        self.assertEqual(report["display_slots"], 3)
        self.assertEqual(report["base_synergy"], 1.5)
        self.assertEqual(report["archive_category_count"], 3)

    def test_collection_simulation_uses_only_live_eligible_entry_types(self):
        report = simulate_collection_completion(POOL, currency="coins", trials=3)
        self.assertEqual(report["entry_count"], 4)
        self.assertGreater(report["total_required_fragments"], 0)
        self.assertIn("estimated_total_pulls_p90", report["by_rarity"]["Common"])

    def test_full_report_contains_all_balance_sections(self):
        report = build_gameplay_balance_report(POOL, trials=3)
        self.assertEqual(set(report), {
            "pool_entries", "economy", "excavation", "museum",
            "collection", "supply_crate_config", "generated_method",
        })
        self.assertEqual(report["pool_entries"], 4)

    def test_invalid_excavation_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            build_excavation_scenario_report(excavation_level=101)
        with self.assertRaises(ValueError):
            build_excavation_scenario_report(radar_hours=40)


if __name__ == "__main__":
    unittest.main()
