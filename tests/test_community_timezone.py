import unittest
from datetime import datetime, timezone

from museum.community_summary import is_summary_request
from museum.community_timezone import (
    get_timezone,
    parse_history_range,
    validate_timezone,
)


class CommunityTimezoneTests(unittest.TestCase):
    def test_explicit_recap_requests_are_detected(self):
        self.assertTrue(is_summary_request("summarize yesterday"))
        self.assertTrue(is_summary_request("recap last week"))
        self.assertTrue(is_summary_request("tóm tắt tuần trước"))
        self.assertTrue(is_summary_request("summarize 2026-12-01"))

    def test_personal_timezone_validation(self):
        self.assertEqual(validate_timezone("Asia/Ho_Chi_Minh"), "Asia/Ho_Chi_Minh")
        with self.assertRaises(ValueError):
            validate_timezone("Mars/Olympus")

    def test_yesterday_uses_requesters_local_calendar(self):
        now = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)
        hanoi = parse_history_range("summarize yesterday", "Asia/Ho_Chi_Minh", now=now)
        la = parse_history_range("summarize yesterday", "America/Los_Angeles", now=now)
        self.assertEqual(hanoi.local_start.date().isoformat(), "2026-12-12")
        self.assertEqual(la.local_start.date().isoformat(), "2026-12-12")
        self.assertNotEqual(hanoi.start_utc, la.start_utc)

    def test_last_week_is_previous_monday_through_sunday(self):
        now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
        result = parse_history_range("tóm tắt tuần trước", "Asia/Ho_Chi_Minh", now=now)
        self.assertEqual(result.local_start.date().isoformat(), "2026-12-07")
        self.assertEqual((result.local_end.date()).isoformat(), "2026-12-14")
        self.assertEqual((result.local_end - result.local_start).days, 7)

    def test_explicit_iso_and_vietnamese_dates(self):
        now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
        iso = parse_history_range("recap 2026-12-01", "UTC", now=now)
        vi = parse_history_range("tóm tắt từ 01/12/2026 đến 07/12/2026", "UTC", now=now)
        self.assertEqual(iso.local_start.date().isoformat(), "2026-12-01")
        self.assertEqual((vi.local_end.date() - vi.local_start.date()).days, 7)

    def test_dst_transition_uses_local_midnight_not_fixed_24_hours(self):
        now = datetime(2026, 3, 9, 12, 0, tzinfo=timezone.utc)
        result = parse_history_range("yesterday", "America/Los_Angeles", now=now)
        elapsed = (result.end_utc - result.start_utc).total_seconds()
        self.assertEqual(elapsed, 23 * 60 * 60)

    def test_missing_range_is_not_guessed(self):
        self.assertIsNone(parse_history_range("summarize the chat", "UTC"))

    def test_invalid_date_order_and_oversized_range_are_rejected(self):
        with self.assertRaises(ValueError):
            parse_history_range("2026-12-10 to 2026-12-01", "UTC")
        with self.assertRaises(ValueError):
            parse_history_range("2026-10-01 to 2026-12-01", "UTC")

    def test_invalid_saved_timezone_falls_back_safely(self):
        self.assertEqual(get_timezone("not/a-zone").key, "UTC")


if __name__ == "__main__":
    unittest.main()


class RequestedHistoryWindowTests(unittest.TestCase):
    def test_explicit_hours_and_days(self):
        from datetime import timedelta
        from museum.community_timezone import requested_history_window
        self.assertEqual(requested_history_window("summarize last 24 hours"), timedelta(hours=24))
        self.assertEqual(requested_history_window("tóm tắt 7 ngày"), timedelta(days=7))
        self.assertEqual(requested_history_window("last week"), timedelta(days=7))

    def test_windows_are_bounded(self):
        from datetime import timedelta
        from museum.community_timezone import requested_history_window
        self.assertEqual(requested_history_window("last 99 days"), timedelta(days=31))
        self.assertEqual(requested_history_window("last 900 hours"), timedelta(days=31))

    def test_no_window_phrase_returns_none(self):
        from museum.community_timezone import requested_history_window
        self.assertIsNone(requested_history_window("please summarize the conversation"))
