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


class SoftPityTests(unittest.TestCase):
  SOFT = {"tier": "Mythic", "start": 80, "step": 3.0}

  def total(self, n, base=0.01):
    c = {"Mythic": n}
    q = pity.soft_force_chance(c, self.SOFT, base)
    return q + (1 - q) * base

  def test_matches_report_numbers(self):
    self.assertEqual(pity.soft_force_chance({"Mythic": 79}, self.SOFT, 0.01), 0.0)
    self.assertAlmostEqual(self.total(80), 0.03)
    self.assertAlmostEqual(self.total(81), 0.06)
    self.assertAlmostEqual(self.total(99), 0.60)
    # shards (base 3.7%): soft pity only matters once it beats the base rate
    self.assertAlmostEqual(self.total(80, 0.037), 0.037)
    self.assertAlmostEqual(self.total(82, 0.037), 0.09)

  def test_clean_soft_rejects_bad_config(self):
    caps = {"Epic": 10, "Legendary": 50, "Mythic": 100}
    self.assertIsNone(pity.clean_soft({"start": 100, "step": 1}, caps))
    self.assertIsNone(pity.clean_soft({"start": 75, "step": 0}, caps))
    self.assertIsNone(pity.clean_soft(None, caps))
    self.assertIsNotNone(pity.clean_soft(self.SOFT, caps))

  def test_simulated_mythic_rate_and_cap(self):
    random.seed(7)
    caps = {"Epic": 10, "Legendary": 50, "Mythic": 100}
    c = {t: 0 for t in caps}
    gaps, since = [], 0
    for _ in range(200000):
      since += 1
      floor = pity.step(c, caps)
      if random.random() < pity.soft_force_chance(c, self.SOFT, 0.01):
        floor = "Mythic"
      got = "Mythic" if floor == "Mythic" or random.random() < 0.01 else "Common"
      pity.resolve(c, caps, got)
      if got == "Mythic":
        gaps.append(since)
        since = 0
    self.assertLessEqual(max(gaps), 100)
    avg = sum(gaps) / len(gaps)
    self.assertTrue(30 < avg < 60, avg)


class ThemeTests(unittest.TestCase):
  def test_progress_bar_and_best_rarity(self):
    th = load("theme")
    self.assertEqual(th.progress_bar(5, 10, 10), "█████░░░░░ 50.0%")
    self.assertEqual(th.progress_bar(0, 0), "░░░░░░░░░░ 0.0%")
    self.assertEqual(th.best_rarity(["Rare", "Mythic", "x"]), "Mythic")
    self.assertIsNone(th.best_rarity([]))
    self.assertEqual(th.rarity_color("Nope"), th.BRAND_COLOR)


if __name__ == "__main__":
  unittest.main()
