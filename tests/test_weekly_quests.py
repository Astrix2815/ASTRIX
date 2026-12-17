import unittest
from datetime import date

from museum.quest_periods import weekly_period_key
from museum.config import WEEKLY_QUESTS


class WeeklyQuestPeriodTests(unittest.TestCase):
    def test_monday_starts_new_week(self):
        self.assertEqual(weekly_period_key(date(2026, 12, 14)), "2026-12-14")

    def test_sunday_belongs_to_previous_monday(self):
        self.assertEqual(weekly_period_key(date(2026, 12, 20)), "2026-12-14")

    def test_weekly_quest_ids_and_rewards_are_stable(self):
        self.assertEqual(len(WEEKLY_QUESTS), 3)
        self.assertEqual(len({quest["id"] for quest in WEEKLY_QUESTS}), 3)
        self.assertEqual(sum(quest["reward_coins"] for quest in WEEKLY_QUESTS), 3000)
        self.assertEqual(sum(quest["reward_shards"] for quest in WEEKLY_QUESTS), 9)

    def test_rejects_non_date_values(self):
        with self.assertRaises(TypeError):
            weekly_period_key("2026-12-21")


if __name__ == "__main__":
    unittest.main()
