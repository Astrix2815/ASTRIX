import unittest

from _loader import load

pg = load("progress")
GAME = {"A": "HSR", "B": "GI", "C": "GI"}.get


class ProgressTests(unittest.TestCase):
  def test_derived_quests(self):
    p = {"museum_lv": 1, "completed": ["Z"], "displayed": ["Z"], "fragments": {"A": 1}}
    base = pg.snapshot_base(p)
    p.update(museum_lv=2, completed=["Z", "B"], displayed=["Z", "B"], fragments={"A": 2, "C": 1})
    got = pg.derive_quest_progress(base, p, GAME)
    self.assertEqual(got["museum_upgrade"], 1)
    self.assertEqual(got["restore_relic"], 1)
    self.assertEqual(got["museum_collector"], 1)
    self.assertEqual(got["multiverse_explorer"], 2)  # HSR (A) and GI (B, C)

  def test_nothing_changed_is_zero(self):
    p = {"completed": ["A"], "displayed": ["A"], "fragments": {}}
    got = pg.derive_quest_progress(pg.snapshot_base(p), p, GAME)
    self.assertEqual(sum(got.values()), 0)

  def test_milestones_pay_once(self):
    p = {"coins": 0}
    first = pg.claim_milestones(p, 30, "s")
    self.assertEqual([m["need"] for m in first], [10, 25])
    self.assertEqual((p["coins"], p["s"]), (3500, 2))
    self.assertEqual(pg.claim_milestones(p, 30, "s"), [])
    self.assertEqual([m["need"] for m in pg.claim_milestones(p, 60, "s")], [50])

  def test_showcase_rules(self):
    p = {"completed": list("ABCDEFG")}
    self.assertEqual(pg.showcase_add(p, "Q"), "not_owned")
    for n in "ABCDE":
      self.assertEqual(pg.showcase_add(p, n), "")
    self.assertEqual(pg.showcase_add(p, "A"), "duplicate")
    self.assertEqual(pg.showcase_add(p, "F"), "full")
    p["completed"].remove("B")
    self.assertEqual(pg.showcase_clean(p), list("ACDE"))


if __name__ == "__main__":
  unittest.main()
