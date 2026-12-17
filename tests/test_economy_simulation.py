import unittest

from _loader import load

simulation = load("economy_simulation")


class SupplyCrateEconomySimulationTests(unittest.TestCase):
  COIN_WEIGHTS = {
      "Common": 55.0, "Rare": 28.0, "Epic": 12.0,
      "Legendary": 4.0, "Mythic": 1.0,
  }
  SHARD_WEIGHTS = {
      "Common": 42.0, "Rare": 27.0, "Epic": 17.5,
      "Legendary": 9.8, "Mythic": 3.7,
  }

  def test_simulation_is_reproducible_for_same_seed(self):
    kwargs = dict(
        tier_weights=self.COIN_WEIGHTS, target_tier="Mythic",
        target_share=1.0, fragments_required=1, trials=100, seed=123,
    )
    self.assertEqual(
        simulation.simulate_target_completion(**kwargs),
        simulation.simulate_target_completion(**kwargs),
    )

  def test_coin_mythic_target_is_reached_by_hard_pity(self):
    result = simulation.simulate_target_completion(
        tier_weights=self.COIN_WEIGHTS, target_tier="Mythic",
        target_share=1.0, fragments_required=1, currency="coins",
        trials=250, seed=7,
    )
    self.assertLessEqual(result["p90_pulls"], 100)
    self.assertGreater(result["mean_pulls"], 1)
    self.assertGreater(result["mean_coins_cost"], 500)

  def test_shard_soft_pity_is_reflected_in_target_simulation(self):
    result = simulation.simulate_target_completion(
        tier_weights=self.SHARD_WEIGHTS, target_tier="Mythic",
        target_share=1.0, fragments_required=1, currency="shards",
        pity_caps={"Epic": 10, "Legendary": 50, "Mythic": 100},
        soft_pity={"tier": "Mythic", "start": 80, "step": 3.0},
        trials=250, seed=17,
    )
    self.assertLessEqual(result["p90_pulls"], 100)
    self.assertGreater(result["mean_shards_cost"], 6)
    self.assertGreater(result["observed_target_tier_rate"], 0)

  def test_pool_share_and_fragment_requirement_scale_completion_cost(self):
    small_target = simulation.simulate_target_completion(
        tier_weights=self.COIN_WEIGHTS, target_tier="Mythic",
        target_share=0.5, fragments_required=2, trials=200, seed=29,
    )
    large_target = simulation.simulate_target_completion(
        tier_weights=self.COIN_WEIGHTS, target_tier="Mythic",
        target_share=0.1, fragments_required=5, trials=200, seed=29,
    )
    self.assertGreater(large_target["mean_pulls"], small_target["mean_pulls"])

  def test_invalid_pool_share_is_rejected(self):
    with self.assertRaises(ValueError):
      simulation.simulate_target_completion(
          tier_weights=self.COIN_WEIGHTS, target_tier="Mythic",
          target_share=0, fragments_required=1,
      )


class SupplyPoolWeightAuditTests(unittest.TestCase):
  def setUp(self):
    self.pool = {
        "A": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
        "B": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
        "Weapon": {"section": "Weapons", "game": "HSR", "rarity": "Mythic"},
        "Curio": {"section": "Curios", "game": "ASTRIX", "id": "CUR-001", "rarity": "Mythic"},
        "Legacy Relic": {"section": "Relics", "game": "HSR", "rarity": "Mythic"},
        "Common": {"section": "Characters", "game": "GI", "rarity": "Common"},
    }

  def test_coins_use_uniform_weight_for_eligible_items_only(self):
    summary = simulation.supply_pool_summary(self.pool, "coins")
    self.assertEqual(summary["Mythic"]["count"], 4)
    self.assertEqual(summary["Mythic"]["weight"], 4.0)
    self.assertEqual(summary["Common"]["count"], 1)

  def test_shards_apply_character_and_armament_weight_but_not_curio_weight(self):
    summary = simulation.supply_pool_summary(self.pool, "shards")
    self.assertEqual(summary["Mythic"]["count"], 4)
    self.assertEqual(summary["Mythic"]["weight"], 4.75)
    self.assertAlmostEqual(
        simulation.target_share_from_pool(self.pool, "Curio", "shards"),
        1 / 4.75,
    )
    self.assertAlmostEqual(
        simulation.target_share_from_pool(self.pool, "A", "shards"),
        1.25 / 4.75,
    )


  def test_live_pool_summary_uses_configurable_shard_boosts(self):
    pool = {
        "Character": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
        "Armament": {"section": "Armaments", "game": "HSR", "rarity": "Mythic"},
        "Curio": {"section": "Curios", "game": "ASTRIX", "id": "CUR-001", "rarity": "Mythic"},
    }
    summary = simulation.supply_pool_summary(
        pool, "shards", character_boost=2.0, armament_boost=1.5
    )
    self.assertEqual(summary["Mythic"]["count"], 3)
    self.assertEqual(summary["Mythic"]["weight"], 4.5)
    self.assertAlmostEqual(
        simulation.target_share_from_pool(
            pool, "Character", "shards",
            character_boost=2.0, armament_boost=1.5
        ),
        2.0 / 4.5,
    )

  def test_legacy_relics_are_excluded_from_live_supply_pool(self):
    with self.assertRaises(ValueError):
      simulation.target_share_from_pool(self.pool, "Legacy Relic", "coins")

  def test_unknown_target_is_rejected(self):
    with self.assertRaises(ValueError):
      simulation.target_share_from_pool(self.pool, "Missing", "coins")


class WorstCasePoolReportTests(unittest.TestCase):
  def setUp(self):
    self.pool = {
        "A Character": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
        "B Character": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
        "Archive Curio": {"section": "Curios", "game": "ASTRIX", "id": "CUR-001", "rarity": "Mythic"},
        "Legacy Relic": {"section": "Relics", "game": "HSR", "rarity": "Mythic"},
    }
    self.weights = {
        "coins": SupplyCrateEconomySimulationTests.COIN_WEIGHTS,
        "shards": SupplyCrateEconomySimulationTests.SHARD_WEIGHTS,
    }

  def test_report_selects_worst_target_using_live_currency_weights(self):
    report = simulation.build_worst_case_pool_report(
        self.pool,
        {"A Character": 3, "B Character": 1, "Archive Curio": 3, "Legacy Relic": 999},
        tier_weights_by_currency=self.weights,
        pity_caps={"Epic": 10, "Legendary": 50, "Mythic": 100},
        soft_pity={"tier": "Mythic", "start": 80, "step": 3.0},
        trials=5,
        seed=51,
    )
    self.assertEqual(report["coins:Mythic"]["target"], "A Character")
    self.assertEqual(report["shards:Mythic"]["target"], "Archive Curio")
    self.assertEqual(report["coins:Mythic"]["eligible_count"], 3)
    self.assertNotIn("Legacy Relic", [row["target"] for row in report.values()])
    self.assertGreater(report["coins:Mythic"]["mean_coins_cost"], 0)
    self.assertGreater(report["shards:Mythic"]["mean_shards_cost"], 0)

  def test_report_rejects_nonpositive_fragment_requirements(self):
    with self.assertRaises(ValueError):
      simulation.build_worst_case_pool_report(
          self.pool,
          {"A Character": 0, "B Character": 1, "Archive Curio": 1},
          tier_weights_by_currency=self.weights,
          trials=1,
      )


class LivePoolBalanceReportTests(unittest.TestCase):
  def test_wrapper_uses_production_fragment_requirements_and_pull_config(self):
    pool = {
        "A Character": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
        "Archive Curio": {"section": "Curios", "game": "ASTRIX", "id": "CUR-001", "rarity": "Common"},
        "Legacy Relic": {"section": "Relics", "game": "HSR", "rarity": "Mythic"},
    }
    report = simulation.build_live_supply_crate_balance_report(
        pool,
        trials=3,
        seed=7,
    )
    self.assertIn("coins:Mythic", report)
    self.assertIn("shards:Mythic", report)
    self.assertIn("coins:Common", report)
    self.assertIn("shards:Common", report)
    self.assertEqual(report["coins:Common"]["eligible_count"], 1)
    self.assertEqual(report["coins:Common"]["fragments_required"], 3)
    self.assertEqual(report["coins:Common"]["target"], "Archive Curio")
    self.assertNotIn("Legacy Relic", [row["target"] for row in report.values()])

if __name__ == "__main__":
  unittest.main()
