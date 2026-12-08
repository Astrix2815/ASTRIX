import unittest
from _loader import load
pity = load("pity")
class CoinPityBoundsTests(unittest.TestCase):
  def test_coin_epic_pity_is_exact_epic(self):
    self.assertEqual(pity.roll_bounds("Epic", "coins"), ("Epic", "Epic"))
  def test_higher_coin_pity_has_priority(self):
    self.assertEqual(pity.roll_bounds("Legendary", "coins"), ("Legendary", None))
    self.assertEqual(pity.roll_bounds("Mythic", "coins"), ("Mythic", None))
  def test_shard_epic_pity_remains_epic_or_higher(self):
    self.assertEqual(pity.roll_bounds("Epic", "shards"), ("Epic", None))
if __name__ == "__main__": unittest.main()
