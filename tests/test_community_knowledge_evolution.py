import os
import tempfile
import unittest

from museum.community_knowledge_evolution import KnowledgeEvolutionStore


class KnowledgeEvolutionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "knowledge.sqlite3")
        self.store = KnowledgeEvolutionStore(self.path)
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("""CREATE TABLE community_knowledge_entries (
                id INTEGER PRIMARY KEY, guild_id INTEGER, question_hash TEXT, question TEXT,
                answer TEXT, language TEXT, game TEXT, approved_at REAL)""")
            db.execute("""CREATE TABLE knowledge_entry_source_links (
                guild_id INTEGER, entry_id INTEGER, url TEXT, needs_review INTEGER DEFAULT 0,
                last_change_at REAL, PRIMARY KEY(guild_id,entry_id,url))""")
            db.execute("""CREATE TABLE knowledge_source_snapshots (
                guild_id INTEGER, url TEXT, freshness TEXT, PRIMARY KEY(guild_id,url))""")
            db.execute("INSERT INTO community_knowledge_entries VALUES(1,10,'hash','What is ASTRIX?','ASTRIX is a game museum.','en',NULL,1000)")
            db.commit()

    def tearDown(self):
        self.tmp.cleanup()

    def test_proposal_does_not_change_trusted_answer_before_approval(self):
        proposal = self.store.create_proposal(10, 1, "ASTRIX is a searchable game museum.", created_by=5)
        self.assertGreater(proposal, 0)
        item = self.store.get_proposal(10, proposal)
        self.assertEqual(item["status"], "pending")
        import sqlite3
        with sqlite3.connect(self.path) as db:
            answer = db.execute("SELECT answer FROM community_knowledge_entries WHERE guild_id=10 AND id=1").fetchone()[0]
        self.assertEqual(answer, "ASTRIX is a game museum.")

    def test_approval_creates_version_and_updates_only_same_guild(self):
        proposal = self.store.create_proposal(10, 1, "ASTRIX is a searchable game museum.", created_by=5)
        result = self.store.review_proposal(10, proposal, reviewer_id=7, approve=True)
        self.assertTrue(result["ok"])
        self.assertEqual(result["status"], "approved")
        history = self.store.history(10, 1)
        self.assertEqual([row["version"] for row in history], [2, 1])
        self.assertIn("searchable", history[0]["answer"])
        self.assertEqual(self.store.history(11, 1), [])

    def test_stale_proposal_cannot_overwrite_a_changed_base_answer(self):
        proposal = self.store.create_proposal(10, 1, "New wording for the entry.")
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE community_knowledge_entries SET answer='A newer answer.' WHERE guild_id=10 AND id=1")
            db.commit()
        result = self.store.review_proposal(10, proposal, reviewer_id=7, approve=True)
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "base_changed")
        with sqlite3.connect(self.path) as db:
            answer = db.execute("SELECT answer FROM community_knowledge_entries WHERE guild_id=10 AND id=1").fetchone()[0]
        self.assertEqual(answer, "A newer answer.")

    def test_rejection_never_changes_approved_entry(self):
        proposal = self.store.create_proposal(10, 1, "Candidate answer.")
        result = self.store.review_proposal(10, proposal, reviewer_id=7, approve=False)
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(self.store.history(10, 1)[0]["answer"], "ASTRIX is a game museum.")

    def test_rollback_appends_new_version_instead_of_deleting_history(self):
        first = self.store.create_proposal(10, 1, "Version two answer.")
        self.store.review_proposal(10, first, reviewer_id=7, approve=True)
        result = self.store.rollback(10, 1, 1, reviewer_id=7)
        self.assertTrue(result["ok"])
        history = self.store.history(10, 1)
        self.assertEqual([row["version"] for row in history], [3, 2, 1])
        self.assertEqual(history[0]["answer"], "ASTRIX is a game museum.")

    def test_credentials_and_identical_proposals_are_rejected(self):
        with self.assertRaises(ValueError):
            self.store.create_proposal(10, 1, "My API key is abc")
        with self.assertRaises(ValueError):
            self.store.create_proposal(10, 1, "ASTRIX is a game museum.")

    def test_changed_registered_source_is_attached_as_before_after_evidence(self):
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO knowledge_entry_source_links(guild_id,entry_id,url,needs_review) "
                "VALUES(10,1,'https://official.example/guide',1)"
            )
            db.commit()
        first = {
            "url": "https://official.example/guide", "title": "Official guide",
            "text": "The original official rule says the museum uses a single collection index.",
            "updated_at": "2026-01-01",
        }
        second = {
            "url": "https://official.example/guide", "title": "Official guide",
            "text": "The revised official rule says the museum uses a searchable collection index.",
            "updated_at": "2026-12-01",
        }
        self.assertFalse(self.store.record_source_snapshot(10, first)["changed"])
        self.assertTrue(self.store.record_source_snapshot(10, second)["changed"])
        proposal = self.store.create_proposal(10, 1, "ASTRIX has a searchable collection index.")
        details = self.store.get_proposal(10, proposal)
        self.assertEqual(len(details["evidence_diffs"]), 1)
        self.assertIn("single collection", details["evidence_diffs"][0]["previous_excerpt"])
        self.assertIn("searchable collection", details["evidence_diffs"][0]["current_excerpt"])

    def test_validation_candidates_are_guild_scoped_and_flag_no_sources(self):
        rows = self.store.validation_candidates(10)
        self.assertEqual(len(rows), 1)
        self.assertIn("no linked external evidence", rows[0]["reasons"])
        self.assertEqual(self.store.validation_candidates(11), [])


if __name__ == "__main__":
    unittest.main()
