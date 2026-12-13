import os
import sqlite3
import tempfile
import unittest

from museum.community_knowledge_gaps import KnowledgeGapStore, is_knowledge_question


class KnowledgeGapStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "astrix-ai.sqlite3")
        self.store = KnowledgeGapStore(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_question_detection_ignores_casual_chat(self):
        self.assertTrue(is_knowledge_question("How does the Curio archive work?"))
        self.assertTrue(is_knowledge_question("Astral Geode giá bao nhiêu"))
        self.assertFalse(is_knowledge_question("hello, how are you doing today"))
        self.assertFalse(is_knowledge_question("That was a great pull"))

    def test_capture_is_disabled_until_guild_opt_in(self):
        self.assertFalse(self.store.capture(123, "How does the Curio archive work?", "en"))
        self.assertEqual(self.store.list_pending(123), [])
        self.assertTrue(self.store.enable(123))
        self.assertTrue(self.store.capture(123, "How does the Curio archive work?", "en"))
        self.assertEqual(len(self.store.list_pending(123)), 1)

    def test_repeated_questions_are_aggregated_without_author_or_channel_ids(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en", "hsr")
        self.store.capture(123, "How does the Curio archive work?", "en", "hsr")
        rows = self.store.list_pending(123)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["occurrences"], 2)
        with sqlite3.connect(self.path) as connection:
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(knowledge_gaps)")
            }
        self.assertNotIn("user_id", columns)
        self.assertNotIn("author_id", columns)
        self.assertNotIn("channel_id", columns)

    def test_personal_or_credential_questions_are_not_saved(self):
        self.store.enable(123)
        self.assertFalse(self.store.capture(123, "What is my account balance?", "en"))
        self.assertFalse(self.store.capture(123, "What is my password?", "en"))
        self.assertFalse(self.store.capture(123, "Tôi nên làm gì với tài khoản của tôi?", "vi"))
        self.assertEqual(self.store.list_pending(123), [])

    def test_mentions_emails_and_long_discord_ids_are_sanitized(self):
        self.store.enable(123)
        self.assertTrue(self.store.capture(
            123,
            "How does <@123456789012345678> use this feature? contact me at player@example.com",
            "en",
        ))
        question = self.store.list_pending(123)[0]["question"]
        self.assertNotIn("<@", question)
        self.assertNotIn("player@example.com", question)
        self.assertNotIn("123456789012345678", question)
        self.assertIn("[email]", question)

    def test_collection_isolated_by_guild_and_off_deletes_existing_questions(self):
        self.store.enable(123)
        self.store.enable(456)
        self.store.capture(123, "How does the Curio archive work?", "en")
        self.store.capture(456, "How does the Curio archive work?", "en")
        self.assertEqual(len(self.store.list_pending(123)), 1)
        self.assertEqual(len(self.store.list_pending(456)), 1)
        self.assertTrue(self.store.disable(123))
        self.assertEqual(self.store.list_pending(123), [])
        self.assertEqual(len(self.store.list_pending(456)), 1)
        self.assertFalse(self.store.status(123)["enabled"])

    def test_clear_removes_only_pending_questions(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en")
        self.store.capture(123, "Why is the Geode price different?", "en")
        self.assertEqual(self.store.clear(123), 2)
        self.assertEqual(self.store.list_pending(123), [])


if __name__ == "__main__":
    unittest.main()
