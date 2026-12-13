import tempfile
import unittest
from pathlib import Path

from museum.community_answer_quality import AnswerQualityStore


class CommunityAnswerQualityStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.store = AnswerQualityStore(str(Path(self.temp_dir.name) / "quality.sqlite3"))

    def test_feedback_votes_and_owner_summary(self):
        self.assertTrue(self.store.record_answer(10, 100, "How does pity work?", "Pity increases after each pull."))
        self.assertTrue(self.store.record_answer(
            10, 101, "How many Geodes?", "You get 99 Geodes.",
            {"risk_score": 80, "risk_level": "high", "verification_status": "no_evidence",
             "risk_reasons": ["No source evidence."]},
        ))
        self.assertTrue(self.store.vote(10, 100, "incorrect"))
        summary = self.store.summary()
        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["incorrect"], 1)
        flagged = self.store.list_flagged()
        self.assertEqual({item["response_id"] for item in flagged}, {100, 101})
        automatic = next(item for item in flagged if item["response_id"] == 101)
        self.assertEqual(automatic["risk_level"], "high")
        flagged_incorrect = next(item for item in flagged if item["response_id"] == 100)
        self.assertEqual(flagged_incorrect["question"], "How does pity work?")

    def test_feedback_isolated_by_guild_and_resolvable(self):
        self.store.record_answer(10, 200, "Question", "Answer")
        self.assertFalse(self.store.vote(11, 200, "incorrect"))
        self.assertTrue(self.store.vote(10, 200, "incomplete"))
        self.assertEqual(self.store.summary(11)["total"], 0)
        self.assertTrue(self.store.resolve(10, 200))
        self.store.record_answer(
            10, 201, "How many days?", "Always 7 days.",
            {"risk_score": 75, "risk_level": "high", "verification_status": "no_evidence"},
        )
        self.assertTrue(self.store.resolve(10, 201))
        self.assertEqual(self.store.list_flagged(guild_id=10), [])

    def test_invalid_votes_are_rejected(self):
        self.store.record_answer(10, 300, "Question", "Answer")
        self.assertFalse(self.store.vote(10, 300, "maybe"))
        self.assertEqual(self.store.summary(10)["pending"], 1)

    def test_unconfigured_storage_is_safe(self):
        store = AnswerQualityStore("")
        self.assertFalse(store.available)
        self.assertFalse(store.summary()["available"])
        self.assertEqual(store.list_flagged(), [])


if __name__ == "__main__":
    unittest.main()
