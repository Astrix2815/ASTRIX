import unittest
from _loader import load

progress = load("progress")


class CollectionMilestoneTests(unittest.TestCase):
  def test_status_marks_ready_and_claimed(self):
    status = progress.milestone_status(25, [10])
    self.assertTrue(status[0]["claimed"])
    self.assertFalse(status[0]["ready"])
    self.assertTrue(status[1]["claimed"] is False)
    self.assertTrue(status[1]["ready"])
    self.assertFalse(status[2]["ready"])

  def test_claim_pays_each_ready_milestone_once(self):
    player = {"coins": 100, "astral_shards": 3, "collection_claimed": []}
    first = progress.claim_milestones(player, 25, "astral_shards")
    self.assertEqual([item["need"] for item in first], [10, 25])
    self.assertEqual(player["coins"], 3600)
    self.assertEqual(player["astral_shards"], 5)
    second = progress.claim_milestones(player, 25, "astral_shards")
    self.assertEqual(second, [])
    self.assertEqual(player["coins"], 3600)
    self.assertEqual(player["astral_shards"], 5)

  def test_invalid_legacy_claim_list_is_repaired(self):
    player = {"coins": 0, "astral_shards": 0, "collection_claimed": "bad"}
    got = progress.claim_milestones(player, 10, "astral_shards")
    self.assertEqual([item["need"] for item in got], [10])
    self.assertEqual(player["collection_claimed"], [10])

  def test_invalid_restored_count_is_safe(self):
    self.assertFalse(any(item["ready"] for item in progress.milestone_status("bad", [])))


if __name__ == "__main__":
  unittest.main()
