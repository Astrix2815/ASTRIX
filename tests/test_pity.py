import unittest
from _loader import load
pity = load("pity")
class PityStateMachineTests(unittest.TestCase):
  def test_each_pull_advances_all_tier_counters(self):
    caps = {"Epic": 3, "Legendary": 5, "Mythic": 7}
    counters = {"Epic": 0, "Legendary": 0, "Mythic": 0}
    self.assertEqual(pity.step(counters, caps), "Common")
    self.assertEqual(counters, {"Epic": 1, "Legendary": 1, "Mythic": 1})

  def test_highest_reached_hard_pity_tier_wins(self):
    caps = {"Epic": 2, "Legendary": 3, "Mythic": 4}
    counters = {"Epic": 1, "Legendary": 2, "Mythic": 3}
    self.assertEqual(pity.step(counters, caps), "Mythic")

  def test_higher_rarity_resets_its_own_and_lower_pity_tiers(self):
    caps = {"Epic": 10, "Legendary": 50, "Mythic": 100}
    counters = {"Epic": 8, "Legendary": 40, "Mythic": 70}
    pity.resolve(counters, caps, "Legendary")
    self.assertEqual(counters, {"Epic": 0, "Legendary": 0, "Mythic": 70})

  def test_common_does_not_reset_any_counter(self):
    caps = {"Epic": 10, "Legendary": 50, "Mythic": 100}
    counters = {"Epic": 8, "Legendary": 40, "Mythic": 70}
    pity.resolve(counters, caps, "Common")
    self.assertEqual(counters, {"Epic": 8, "Legendary": 40, "Mythic": 70})

  def test_legacy_single_pity_counter_migrates_to_epic(self):
    caps = {"Epic": 10, "Legendary": 50, "Mythic": 100}
    self.assertEqual(pity.read_counters({"pity": 6}, caps),
                     {"Epic": 6, "Legendary": 0, "Mythic": 0})

  def test_soft_pity_force_chance_hits_configured_total_probability(self):
    soft = {"tier": "Mythic", "start": 80, "step": 3.0}
    counters = {"Mythic": 81}
    force = pity.soft_force_chance(counters, soft, 0.037)
    self.assertAlmostEqual(1 - (1 - 0.037) * (1 - force), 0.06)

  def test_soft_pity_uses_the_luck_adjusted_natural_rate(self):
    weights = {"Common": 42, "Rare": 27, "Epic": 17.5, "Legendary": 9.8, "Mythic": 3.7}
    adjusted = pity.adjusted_tier_probabilities(weights, 1.15)
    soft = {"tier": "Mythic", "start": 80, "step": 3.0}
    force = pity.soft_force_chance({"Mythic": 81}, soft, adjusted["Mythic"])
    combined = 1 - (1 - adjusted["Mythic"]) * (1 - force)
    self.assertAlmostEqual(combined, 0.06)
    self.assertGreater(adjusted["Mythic"], weights["Mythic"] / sum(weights.values()))

  def test_soft_pity_is_disabled_before_start_and_at_invalid_configs(self):
    soft = {"tier": "Mythic", "start": 80, "step": 3.0}
    self.assertEqual(pity.soft_force_chance({"Mythic": 79}, soft, 0.037), 0.0)
    caps = {"Epic": 10, "Legendary": 50, "Mythic": 100}
    self.assertIsNone(pity.clean_soft({"tier": "Mythic", "start": 100, "step": 3}, caps))

  def test_adjusted_probabilities_are_normalized_and_luck_only_scales_rare_plus(self):
    weights = {"Common": 55, "Rare": 28, "Epic": 12, "Legendary": 4, "Mythic": 1}
    base = pity.adjusted_tier_probabilities(weights, 1.0)
    lucky = pity.adjusted_tier_probabilities(weights, 1.15)
    self.assertAlmostEqual(sum(base.values()), 1.0)
    self.assertAlmostEqual(sum(lucky.values()), 1.0)
    self.assertAlmostEqual(base["Common"], 0.55)
    self.assertLess(lucky["Common"], base["Common"])
    self.assertGreater(lucky["Mythic"], base["Mythic"])


class CoinPityBoundsTests(unittest.TestCase):
  def test_coin_epic_pity_is_exact_epic(self):
    self.assertEqual(pity.roll_bounds("Epic", "coins"), ("Epic", "Epic"))
  def test_higher_coin_pity_has_priority(self):
    self.assertEqual(pity.roll_bounds("Legendary", "coins"), ("Legendary", None))
    self.assertEqual(pity.roll_bounds("Mythic", "coins"), ("Mythic", None))
  def test_shard_epic_pity_remains_epic_or_higher(self):
    self.assertEqual(pity.roll_bounds("Epic", "shards"), ("Epic", None))
if __name__ == "__main__": unittest.main()
