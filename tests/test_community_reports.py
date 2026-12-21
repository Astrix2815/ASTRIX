import os
import tempfile
import unittest
from museum.community_reports import CommunityReportStore,ReportRateLimited,ReportUnavailable

class FakeChannel:
    def __init__(self, channel_id, **permissions):
        self.id = channel_id
        self._permissions = permissions
    def permissions_for(self, _member):
        from types import SimpleNamespace
        return SimpleNamespace(**self._permissions)

class FakeGuild:
    def __init__(self, text_channels, forums=None):
        self.text_channels = text_channels
        self.forums = forums or []

class ServerSnapshotTests(unittest.TestCase):
    def test_snapshot_uses_effective_permissions_and_omits_hidden_channel_names(self):
        from museum.community_reports import inspect_server_snapshot
        guild = FakeGuild([
            FakeChannel(1, view_channel=True, send_messages=True, embed_links=True, read_message_history=True),
            FakeChannel(2, view_channel=True, send_messages=False, embed_links=False, read_message_history=True),
            FakeChannel(3, view_channel=False, send_messages=False, embed_links=False, read_message_history=False),
        ])
        result = inspect_server_snapshot(guild, object(), 120)
        self.assertEqual(result["scanned"], 3)
        self.assertEqual(result["visible"], 2)
        self.assertEqual(result["hidden_cached"], 1)
        self.assertEqual(result["send"], 1)
        self.assertEqual(result["embed"], 1)
        self.assertEqual(result["history"], 2)
        self.assertNotIn("name", result)

    def test_snapshot_deduplicates_channels_and_handles_missing_bot_member(self):
        from museum.community_reports import inspect_server_snapshot
        channel = FakeChannel(1, view_channel=True, send_messages=True, embed_links=True, read_message_history=True)
        guild = FakeGuild([channel], [channel])
        result = inspect_server_snapshot(guild, None, None)
        self.assertEqual(result["scanned"], 1)
        self.assertFalse(result["bot_member_available"])

class CommunityPulseStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = CommunityReportStore(os.path.join(self.tmp.name, "reports.sqlite3"))
    def tearDown(self):
        self.tmp.cleanup()
    def test_pulse_votes_are_guild_scoped_and_only_aggregate_counts_are_returned(self):
        pulse = self.store.create_pulse(10, 1000, 99, "What should we improve?", ["More events", "Better guides"], now=100)
        self.store.cast_pulse_vote(10, pulse["id"], 501, 0)
        self.store.cast_pulse_vote(10, pulse["id"], 502, 1)
        self.store.cast_pulse_vote(10, pulse["id"], 501, 1)
        result = self.store.pulse_results(10, pulse["id"])
        self.assertEqual(result["counts"], [0, 2])
        self.assertEqual(result["total"], 2)
        self.assertNotIn("user_id", repr(result))
        self.assertIsNone(self.store.pulse_results(20, pulse["id"]))
    def test_closed_pulse_rejects_votes_and_is_not_restored(self):
        pulse = self.store.create_pulse(10, 1000, 99, "What should we improve?", ["More events", "Better guides"], now=100)
        self.store.attach_pulse_message(10, pulse["id"], 12345)
        self.assertEqual(len(self.store.list_active_pulses()), 1)
        self.assertTrue(self.store.close_pulse(10, pulse["id"]))
        self.assertEqual(self.store.list_active_pulses(), [])
        with self.assertRaises(ValueError):
            self.store.cast_pulse_vote(10, pulse["id"], 501, 0)
    def test_pulse_validates_options_and_prevents_duplicates(self):
        with self.assertRaises(ValueError):
            self.store.create_pulse(10, 1000, 99, "Short?", ["One"])
        with self.assertRaises(ValueError):
            self.store.create_pulse(10, 1000, 99, "What should we improve?", ["Same", "Same"])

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

class PrivateCommunityReportCommandTests(unittest.TestCase):
    def test_prefix_moderator_inbox_and_error_digests_use_private_delivery(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "community_reports.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("async def _send_private_localized", source)
        for method_name in ("report", "reports", "pulse_results", "runtime_errors", "report_status", "report_channel"):
            with self.subTest(method=method_name):
                block = source.split(f"async def {method_name}(", 1)[1].split("\n    @commands.", 1)[0]
                self.assertIn("_send_private_localized", block)

    def test_prefix_report_form_keeps_guild_context_when_opened_in_dm(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "community_reports.py").read_text(
            encoding="utf-8"
        )
        launch = source.split("class ReportLaunchView", 1)[1].split("class PulseSelect", 1)[0]
        modal = source.split("class ReportModal", 1)[1].split("class ReportLaunchView", 1)[0]
        self.assertIn("guild_id=self.guild_id", launch)
        self.assertIn("channel_id=self.channel_id", launch)
        self.assertIn("self.guild_id or 0", modal)
        self.assertIn("self.channel_id or getattr(interaction, \"channel_id\", 0)", modal)
        self.assertIn("self.bot.get_guild(guild_id)", modal)

    def test_report_inbox_must_be_private_and_report_forwarding_rechecks_privacy(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "community_reports.py").read_text(
            encoding="utf-8"
        )
        modal = source.split("class ReportModal", 1)[1].split("class ReportLaunchView", 1)[0]
        command = source.split("async def report_channel", 1)[1].split("async def setup", 1)[0]
        self.assertIn("private_channel = bool(everyone_permissions and not everyone_permissions.view_channel)", modal)
        self.assertIn("if channel is not None and hasattr(channel,\"send\") and private_channel and bot_can_post:", modal)
        self.assertIn("everyone_perms.view_channel", command)
        self.assertIn("That channel is visible to @everyone", command)

    def test_private_report_content_is_not_fallback_posted_to_a_public_channel(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "community_reports.py").read_text(
            encoding="utf-8"
        )
        helper = source.split("async def _send_private_localized", 1)[1].split("async def cog_load", 1)[0]
        self.assertIn("ctx.author.send", helper)
        self.assertIn("ephemeral=True", helper)
        self.assertIn("private moderator data was not posted here", helper)


if __name__=="__main__":
    unittest.main()
