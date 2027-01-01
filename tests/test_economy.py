import unittest
from datetime import date, datetime, timedelta, timezone

from _loader import load

economy = load("economy")
redeem = load("redeem")


class RedeemCodeTests(unittest.TestCase):
  def test_first_code_has_shards_coins_and_random_character(self):
    reward = redeem.REDEEM_CODES["ASTRIX100"]
    self.assertEqual(reward["shards"], 100)
    self.assertEqual(reward["coins"], 20_000)
    self.assertTrue(reward["random_character"])
    self.assertFalse(reward["random_geode"])

  def test_second_code_has_coins_character_and_random_geode(self):
    reward = redeem.REDEEM_CODES["MUSEUM50K"]
    self.assertEqual(reward["coins"], 50_000)
    self.assertTrue(reward["random_character"])
    self.assertTrue(reward["random_geode"])

  def test_announcement_targets_and_expiry_window(self):
    self.assertEqual(redeem.ANNOUNCEMENT_CHANNEL_ID, 1582444453182840975)
    self.assertEqual(redeem.ANNOUNCEMENT_ROLE_ID, 1582443927439544390)
    self.assertEqual(redeem.REDEEM_CAMPAIGN_ID, "ASTRIX_HAPPY_NEW_YEAR_2027")
    self.assertEqual(redeem.REDEEM_CAMPAIGN_CODE, "HAPPYNEWYEAR")
    self.assertEqual(redeem.ACTIVE_REDEEM_CODES, ("HAPPYNEWYEAR",))
    self.assertEqual(redeem.REDEEM_EXPIRES_AT, "2027-01-31T23:59:00+07:00")
    reward = redeem.REDEEM_CODES["HAPPYNEWYEAR"]
    self.assertEqual(reward["coins"], 200_000)
    self.assertEqual(reward["shards"], 250)
    self.assertEqual(reward["random_character_count"], 3)

  def test_code_normalization(self):
    self.assertEqual(redeem.normalize_redeem_code(" astrix100 "), "ASTRIX100")
    self.assertEqual(redeem.normalize_redeem_code("museum50k"), "MUSEUM50K")
    self.assertEqual(redeem.normalize_redeem_code(" merrychristmas "), "MERRYCHRISTMAS")
    self.assertEqual(redeem.normalize_redeem_code(" happy new year "), "HAPPYNEWYEAR")


class ExpeditionTimerTests(unittest.TestCase):

  def test_cannot_claim_before_minimum_duration(self):
    now = datetime(2026, 12, 8, 12, 0, 0)
    started = (now - timedelta(seconds=179)).isoformat()
    self.assertIsNone(economy.expedition_elapsed_hours(
        started, max_hours=24, now=now
    ))

  def test_claim_allowed_at_minimum_duration(self):
    now = datetime(2026, 12, 8, 12, 0, 0)
    started = (now - timedelta(seconds=180)).isoformat()
    self.assertAlmostEqual(
        economy.expedition_elapsed_hours(started, max_hours=24, now=now),
        180 / 3600,
    )

  def test_duration_is_capped(self):
    now = datetime(2026, 12, 8, 12, 0, 0)
    started = (now - timedelta(hours=40)).isoformat()
    self.assertEqual(
        economy.expedition_elapsed_hours(started, max_hours=24, now=now),
        24,
    )

  def test_invalid_timestamp_is_rejected(self):
    self.assertIsNone(economy.expedition_elapsed_hours(
        "not-a-timestamp", max_hours=24
    ))


class PullArgumentTests(unittest.TestCase):

  def test_count_then_shards(self):
    self.assertEqual(economy.parse_pull_arguments("50", "shards"), (50, "shards"))

  def test_count_then_coins(self):
    self.assertEqual(economy.parse_pull_arguments("50", "coins"), (50, "coins"))

  def test_currency_then_count(self):
    self.assertEqual(economy.parse_pull_arguments("shards", "50"), (50, "shards"))

  def test_defaults_to_one_coin_pull(self):
    self.assertEqual(economy.parse_pull_arguments("", "coins"), (1, "coins"))

  def test_invalid_count_falls_back_to_one(self):
    self.assertEqual(economy.parse_pull_arguments("many", "shards"), (1, "shards"))

  def test_count_is_capped_at_one_hundred(self):
    self.assertEqual(economy.parse_pull_arguments("500", "coins"), (100, "coins"))


class PlayerLocalDateTests(unittest.TestCase):

  def test_uses_players_timezone_for_calendar_day(self):
    now = datetime(2026, 12, 17, 15, 30, tzinfo=timezone.utc)
    self.assertEqual(economy.player_local_date("Asia/Tokyo", now=now), date(2026, 12, 18))
    self.assertEqual(economy.player_local_date("America/Los_Angeles", now=now), date(2026, 12, 17))

  def test_invalid_or_missing_timezone_falls_back_to_utc_deterministically(self):
    now = datetime(2026, 12, 17, 23, 30, tzinfo=timezone.utc)
    self.assertEqual(economy.player_local_date("not/a-zone", now=now), date(2026, 12, 17))
    self.assertEqual(economy.player_local_date(None, now=now), date(2026, 12, 17))
    self.assertEqual(economy.player_local_date("Asia/Ho_Chi_Minh", now=now), date(2026, 12, 18))


class DailyStreakTests(unittest.TestCase):

  def test_consecutive_day_increments(self):
    today = date(2026, 12, 8)
    self.assertEqual(
        economy.daily_streak_for_claim("2026-12-07", 4, today=today), 5
    )

  def test_missed_day_resets_streak(self):
    today = date(2026, 12, 8)
    self.assertEqual(
        economy.daily_streak_for_claim("2026-12-06", 20, today=today), 1
    )

  def test_first_claim_starts_at_one(self):
    self.assertEqual(economy.daily_streak_for_claim(None, 0, today=date(2026, 12, 8)), 1)

  def test_same_day_does_not_increment(self):
    today = date(2026, 12, 8)
    self.assertEqual(
        economy.daily_streak_for_claim("2026-12-08", 7, today=today), 7
    )

  def test_invalid_previous_date_resets(self):
    self.assertEqual(
        economy.daily_streak_for_claim("broken", 12, today=date(2026, 12, 8)), 1
    )


if __name__ == "__main__":
  unittest.main()


class GeodeDropPoolTests(unittest.TestCase):

  def test_primordial_is_exclusive_to_active_events(self):
    keys, weights = economy.geode_drop_weights(False)
    self.assertEqual(keys, ("rough", "astral"))
    self.assertEqual(weights, (75, 25))
    self.assertNotIn("primordial", keys)

  def test_event_pool_includes_primordial_with_configured_weights(self):
    keys, weights = economy.geode_drop_weights(True)
    self.assertEqual(keys, ("rough", "astral", "primordial"))
    self.assertEqual(weights, (60, 30, 10))
    self.assertEqual(sum(weights), 100)
