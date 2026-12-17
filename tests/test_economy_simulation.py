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


if __name__ == "__main__":
  unittest.main()
