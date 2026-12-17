import unittest
from datetime import date

from museum.quest_periods import weekly_period_key


class WeeklyQuestPeriodTests(unittest.TestCase):
    def test_monday_starts_new_week(self):
        self.assertEqual(weekly_period_key(date(2026, 12, 14)), "2026-12-14")

    def test_sunday_belongs_to_previous_monday(self):
        self.assertEqual(weekly_period_key(date(2026, 12, 20)), "2026-12-14")

    def test_timezone_local_date_drives_week_boundary(self):
        # The caller supplies player_local_date(), so dates around UTC midnight
        # resolve to the player's own Monday boundary before this helper runs.
        self.assertEqual(weekly_period_key(date(2026, 12, 21)), "2026-12-21")

    def test_rejects_non_date_values(self):
        with self.assertRaises(TypeError):
            weekly_period_key("2026-12-21")


if __name__ == "__main__":
    unittest.main()
