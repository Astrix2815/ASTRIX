import random
import unittest

from _loader import load

pity = load("pity")
CAPS = {"Epic": 10, "Legendary": 50, "Mythic": 100}


class PityTests(unittest.TestCase):

  def test_epic_guaranteed_on_tenth_pull(self):
    c = {t: 0 for t in CAPS}
    floors = [pity.step(c, CAPS) for _ in range(10)]
    self.assertEqual(floors[:9], ["Common"] * 9)
    self.assertEqual(floors[9], "Epic")

  def test_resolve_resets_only_satisfied_tiers(self):
    c = {"Epic": 9, "Legendary": 40, "Mythic": 90}
    pity.resolve(c, CAPS, "Epic")
    self.assertEqual(c, {"Epic": 0, "Legendary": 40, "Mythic": 90})
    pity.resolve(c, CAPS, "Legendary")
    self.assertEqual(c, {"Epic": 0, "Legendary": 0, "Mythic": 90})
    pity.resolve(c, CAPS, "Mythic")
    self.assertEqual(c, {"Epic": 0, "Legendary": 0, "Mythic": 0})

  def test_common_and_rare_reset_nothing(self):
    c = {"Epic": 3, "Legendary": 3, "Mythic": 3}
    pity.resolve(c, CAPS, "Common")
    pity.resolve(c, CAPS, "Rare")
    self.assertEqual(c, {"Epic": 3, "Legendary": 3, "Mythic": 3})

  def test_highest_reached_tier_wins(self):
    c = {"Epic": 9, "Legendary": 49, "Mythic": 99}
    self.assertEqual(pity.step(c, CAPS), "Mythic")
    c = {"Epic": 9, "Legendary": 49, "Mythic": 10}
    self.assertEqual(pity.step(c, CAPS), "Legendary")

  def test_worst_case_never_exceeds_caps(self):
    # Simulate the unluckiest possible player: always rolls the lowest tier
    # allowed by the floor. Mythic must show up by pull 100, Legendary by 50.
    c = {t: 0 for t in CAPS}
    seen = {}
    for n in range(1, 301):
      floor = pity.step(c, CAPS)
      rarity = floor if floor != "Common" else "Common"
      pity.resolve(c, CAPS, rarity)
      if rarity != "Common":
        seen.setdefault(rarity, []).append(n)
    self.assertEqual(seen["Mythic"][0], 100)
    self.assertLessEqual(seen["Legendary"][0], 50)
    gaps = [b - a for a, b in zip(seen["Mythic"], seen["Mythic"][1:])]
    self.assertTrue(all(g <= 100 for g in gaps))

  def test_random_play_respects_caps(self):
    rng = random.Random(1)
    weights = {"Common": 52, "Rare": 26.5, "Epic": 13, "Legendary": 6.5, "Mythic": 2}
    c = {t: 0 for t in CAPS}
    since = {t: 0 for t in CAPS}
    for _ in range(20000):
      floor = pity.step(c, CAPS)
      allowed = pity.TIER_ORDER[pity.TIER_ORDER.index(floor):]
      r = rng.choices(allowed, weights=[weights[t] for t in allowed])[0]
      pity.resolve(c, CAPS, r)
      for t in CAPS:
        since[t] = 0 if pity.TIER_ORDER.index(r) >= pity.TIER_ORDER.index(t) else since[t] + 1
        self.assertLess(since[t], CAPS[t])

  def test_legacy_pity_migrates_to_epic_counter(self):
    player = {"pity": 7}
    c = pity.read_counters(player, CAPS)
    self.assertEqual(c, {"Epic": 7, "Legendary": 0, "Mythic": 0})
    pity.write_counters(player, c)
    self.assertEqual(player["pity"], 7)
    self.assertEqual(player["pity_tiers"]["Epic"], 7)

  def test_bad_values_are_cleaned(self):
    player = {"pity_tiers": {"Epic": "x", "Legendary": -4, "Mythic": 12.0}}
    c = pity.read_counters(player, CAPS)
    self.assertEqual(c, {"Epic": 0, "Legendary": 0, "Mythic": 12})
    self.assertEqual(pity.clean_caps({"Epic": 0}), pity.DEFAULT_PITY_CAPS)
    self.assertEqual(pity.clean_caps(None), pity.DEFAULT_PITY_CAPS)


if __name__ == "__main__":
  unittest.main()
