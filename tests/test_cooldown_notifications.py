import asyncio
import copy
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from museum.cog import MuseumGame
from museum.i18n import ui_text


class CooldownNotificationTests(unittest.TestCase):
    def test_due_daily_vote_expedition_and_recovery_timers_are_detected(self):
        now = datetime(2026, 12, 21, 12, 0, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
        player = {
            "language": "vi",
            "timezone": "Asia/Ho_Chi_Minh",
            "last_daily": "2026-12-20",
            "last_vote": "2026-12-20T22:00:00+07:00",
            "expedition_end": "2026-12-21T11:55:00+07:00",
            "_dig_rest_until": "2026-12-21T11:30:00+07:00",
        }
        due = MuseumGame._due_cooldown_notifications(None, player, now)
        keys = {key for key, _message in due}
        self.assertEqual(
            keys,
            {
                "daily:2026-12-20",
                "vote:2026-12-20T22:00:00+07:00",
                "claim:2026-12-21T11:55:00+07:00",
                "dig:2026-12-21T11:30:00+07:00",
            },
        )

    def test_legacy_naive_cooldown_timestamps_are_interpreted_as_utc(self):
        now = datetime(2026, 12, 21, 12, 0, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
        player = {
            "timezone": "Asia/Ho_Chi_Minh",
            "last_daily": "2026-12-20",
            "last_vote": "2026-12-20T16:00:00",
            "expedition_end": "2026-12-21T04:57:00",
            "_dig_rest_until": "2026-12-21T04:30:00",
        }
        due = MuseumGame._due_cooldown_notifications(None, player, now)
        self.assertEqual(
            {key for key, _message in due},
            {
                "daily:2026-12-20",
                "vote:2026-12-20T16:00:00",
                "claim:2026-12-21T04:57:00",
                "dig:2026-12-21T04:30:00",
            },
        )

    def test_future_cooldowns_do_not_notify_early(self):
        now = datetime(2026, 12, 21, 12, 0, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
        player = {
            "timezone": "Asia/Ho_Chi_Minh",
            "last_daily": "2026-12-21",
            "last_vote": "2026-12-21T11:30:00+07:00",
            "expedition_end": "2026-12-21T11:59:00+07:00",
            "_dig_rest_until": "2026-12-21T13:00:00+07:00",
        }
        self.assertEqual(
            MuseumGame._due_cooldown_notifications(None, player, now),
            [],
        )

    def test_sent_marker_prevents_duplicate_daily_notification(self):
        now = datetime(2026, 12, 21, 12, 0, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
        player = {
            "timezone": "Asia/Ho_Chi_Minh",
            "last_daily": "2026-12-20",
            "_cooldown_dm_notified": {"daily:2026-12-20": "2026-12-21T00:00:01+07:00"},
        }
        self.assertEqual(
            MuseumGame._due_cooldown_notifications(None, player, now),
            [],
        )

    def test_cooldown_dm_and_pity_copy_are_translated_for_all_active_locales(self):
        phrases = (
            "Private cooldown reminders are now **{status}**.",
            "⏰ **ASTRIX Cooldown Update**",
            "Your Daily Check-In cooldown has ended. Claim your next reward with a daily.",
            "Coin Full Character: **{current}/{cap}**",
            "Soft pity at {start}",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
        self.assertIn(
            "Thông báo hồi chiêu",
            ui_text("vi", "Private cooldown reminders are now **{status}**."),
        )

    def test_players_can_disable_private_cooldown_notifications(self):
        now = datetime(2026, 12, 21, 12, 0, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
        player = {
            "cooldown_dm_notifications": False,
            "timezone": "Asia/Ho_Chi_Minh",
            "last_daily": "2026-12-20",
        }
        self.assertEqual(
            MuseumGame._due_cooldown_notifications(None, player, now),
            [],
        )


    def test_transient_dm_failure_can_release_only_its_own_marker(self):
        class MarkerStore:
            def __init__(self, data):
                self.data = copy.deepcopy(data)
                self.locks = {}

            def _user_lock(self, user_id):
                return self.locks.setdefault(str(user_id), asyncio.Lock())

            def _global_lock(self):
                return self.locks.setdefault("__global__", asyncio.Lock())

            def _load_saves(self):
                return copy.deepcopy(self.data)

            async def _save_data(self, data):
                self.data = copy.deepcopy(data)

        marker = "2026-12-21T12:00:00+00:00"
        key = "daily:2026-12-20"
        store = MarkerStore({
            "42": {"_cooldown_dm_notified": {key: marker, "vote:old": "older"}}
        })
        asyncio.run(
            MuseumGame._release_cooldown_notification_markers(
                store, 42, (key,), marker
            )
        )
        self.assertNotIn(key, store.data["42"]["_cooldown_dm_notified"])
        self.assertEqual(store.data["42"]["_cooldown_dm_notified"]["vote:old"], "older")

    def test_transient_fissure_dm_failure_releases_only_matching_marker(self):
        class MarkerStore:
            def __init__(self, data):
                self.data = copy.deepcopy(data)
                self.locks = {}

            def _user_lock(self, user_id):
                return self.locks.setdefault(str(user_id), asyncio.Lock())

            def _global_lock(self):
                return self.locks.setdefault("__global__", asyncio.Lock())

            def _load_saves(self):
                return copy.deepcopy(self.data)

            async def _save_data(self, data):
                self.data = copy.deepcopy(data)

        store = MarkerStore({
            "_fissure_cooldown_notified": "2026-12-21T12:00:00+00:00",
            "42": {},
        })
        asyncio.run(
            MuseumGame._release_cooldown_notification_markers(
                store, 42, ("__fissure__",), "2026-12-21T12:00:00+00:00"
            )
        )
        self.assertNotIn("_fissure_cooldown_notified", store.data)

    def test_transient_dm_failure_does_not_clear_a_newer_marker(self):
        class MarkerStore:
            def __init__(self, data):
                self.data = copy.deepcopy(data)
                self.locks = {}

            def _user_lock(self, user_id):
                return self.locks.setdefault(str(user_id), asyncio.Lock())

            def _global_lock(self):
                return self.locks.setdefault("__global__", asyncio.Lock())

            def _load_saves(self):
                return copy.deepcopy(self.data)

            async def _save_data(self, data):
                self.data = copy.deepcopy(data)

        key = "daily:2026-12-20"
        store = MarkerStore({"42": {"_cooldown_dm_notified": {key: "newer"}}})
        asyncio.run(
            MuseumGame._release_cooldown_notification_markers(
                store, 42, (key,), "older"
            )
        )
        self.assertEqual(store.data["42"]["_cooldown_dm_notified"][key], "newer")


if __name__ == "__main__":
    unittest.main()
