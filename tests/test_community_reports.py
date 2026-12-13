import os
import tempfile
import unittest
from museum.community_reports import CommunityReportStore,ReportRateLimited,ReportUnavailable

class CommunityReportStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=CommunityReportStore(os.path.join(self.tmp.name,"reports.sqlite3"))
    def tearDown(self):
        self.tmp.cleanup()
    def test_store_is_disabled_without_persistent_volume(self):
        store=CommunityReportStore("")
        self.assertFalse(store.available)
        with self.assertRaises(ReportUnavailable):
            store.list_reports(1)
    def test_reports_are_isolated_between_guilds(self):
        self.store.submit(10,100,1000,"bug","Command crashes","It crashes when I use a menu.",now=1000)
        self.store.submit(20,200,2000,"server","Channel issue","The channel is not visible.",now=1000)
        self.assertEqual(len(self.store.list_reports(10)),1)
        self.assertEqual(len(self.store.list_reports(20)),1)
        self.assertEqual(self.store.list_reports(10)[0]["category"],"bug")
    def test_duplicate_reports_are_grouped_and_counted(self):
        first=self.store.submit(10,100,1000,"bug","Command crashes","It crashes when I use a menu.",now=1000)
        second=self.store.submit(10,101,1001,"bug","Command crashes","It crashes when I use a menu.",now=1001)
        self.assertFalse(first["duplicate"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(first["id"],second["id"])
        self.assertEqual(second["duplicate_count"],1)
        self.assertEqual(len(self.store.list_reports(10)),1)
    def test_rate_limit_prevents_report_spam(self):
        self.store.submit(10,100,1000,"bug","First report","This is a sufficiently detailed report.",now=1000)
        self.store.submit(10,100,1000,"bug","Second report","This is another sufficiently detailed report.",now=1001)
        with self.assertRaises(ReportRateLimited):
            self.store.submit(10,100,1000,"bug","Third report","This is one more sufficiently detailed report.",now=1002)
    def test_status_changes_are_guild_scoped_and_audited(self):
        item=self.store.submit(10,100,1000,"bug","Command crashes","It crashes when I use a menu.",now=1000)
        self.assertFalse(self.store.set_status(20,item["id"],"resolved",900,now=1001))
        self.assertTrue(self.store.set_status(10,item["id"],"investigating",900,now=1001))
        self.assertEqual(self.store.list_reports(10,status="investigating")[0]["id"],item["id"])
        with self.store._connection() as conn:
            events=conn.execute("SELECT * FROM community_report_events").fetchall()
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]["old_status"],"open")
        self.assertEqual(events[0]["new_status"],"investigating")
    def test_channel_configuration_isolated_by_guild(self):
        self.store.set_channel(10,1234)
        self.store.set_channel(20,5678)
        self.assertEqual(self.store.get_channel(10),1234)
        self.assertEqual(self.store.get_channel(20),5678)
    def test_runtime_errors_are_aggregated_without_user_or_exception_text(self):
        self.store.record_runtime_error(10, "pull", "ValueError", now=86400 * 20)
        self.store.record_runtime_error(10, "pull", "ValueError", now=86400 * 20 + 1)
        self.store.record_runtime_error(10, "unlock", "KeyError", now=86400 * 20 + 2)
        self.store.record_runtime_error(20, "pull", "ValueError", now=86400 * 20 + 3)
        rows = self.store.runtime_error_summary(10, days=7, now=86400 * 20 + 5)
        self.assertEqual(rows[0]["command_name"], "pull")
        self.assertEqual(rows[0]["error_type"], "ValueError")
        self.assertEqual(rows[0]["occurrences"], 2)
        self.assertNotIn("user_id", repr(rows))
        self.assertNotIn("password", repr(rows))
        self.assertEqual(len(self.store.runtime_error_summary(20, days=7, now=86400 * 20 + 5)), 1)

    def test_runtime_error_summary_respects_time_window(self):
        self.store.record_runtime_error(10, "pull", "ValueError", now=86400 * 1)
        self.store.record_runtime_error(10, "pull", "ValueError", now=86400 * 20)
        rows = self.store.runtime_error_summary(10, days=7, now=86400 * 20 + 5)
        self.assertEqual(rows[0]["occurrences"], 1)

    def test_invalid_category_and_short_content_are_rejected(self):
        with self.assertRaises(ValueError):
            self.store.submit(10,100,1000,"unknown","A title","Long enough description.")
        with self.assertRaises(ValueError):
            self.store.submit(10,100,1000,"bug","Bad","Short")

if __name__=="__main__":
    unittest.main()
