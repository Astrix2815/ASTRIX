import unittest

from _loader import load

arcade = load("arcade_progression")


class ArcadeProgressionTests(unittest.TestCase):
    def test_lifetime_and_spendable_ap_are_separate(self):
        player = {"astral_activity_points": 120, "astral_activity_spendable_ap": 30}
        arcade.record_arcade_result(player, "memory", 20, True)
        self.assertEqual(player["astral_activity_points"], 140)
        self.assertEqual(player["astral_activity_spendable_ap"], 50)
        result = arcade.exchange_ap(player, "coins", 2, "2026-W50")
        self.assertTrue(result["ok"])
        self.assertEqual(player["astral_activity_points"], 140)
        self.assertEqual(player["astral_activity_spendable_ap"], 30)
        self.assertEqual(player["coins"], 200)

    def test_per_game_and_aggregate_achievements_unlock(self):
        player = {}
        arcade.record_arcade_result(player, "memory", 30, True)
        self.assertIn("arcade_memory_first", player["achievements"])
        self.assertNotIn("arcade_all_four", player["achievements"])
        for game in ("cipher", "expedition", "raid"):
            arcade.record_arcade_result(player, game, 20, True)
        self.assertIn("arcade_all_four", player["achievements"])

    def test_ten_win_and_lifetime_score_achievements(self):
        player = {}
        for _ in range(10):
            arcade.record_arcade_result(player, "cipher", 30, True)
        self.assertIn("arcade_cipher_veteran", player["achievements"])
        for _ in range(40):
            arcade.record_arcade_result(player, "memory", 30, True)
        self.assertIn("arcade_1000_ap", player["achievements"])
        self.assertIn("arcade_50_wins", player["achievements"])

    def test_weekly_caps_prevent_over_exchange(self):
        player = {"astral_activity_spendable_ap": 300}
        first = arcade.exchange_ap(player, "coins", 30, "2026-W50")
        self.assertTrue(first["ok"])
        self.assertEqual(first["reward"], 3000)
        self.assertEqual(first["used"], 3000)
        second = arcade.exchange_ap(player, "coins", 1, "2026-W50")
        self.assertFalse(second["ok"])
        self.assertEqual(second["reason"], "weekly_cap")
        self.assertEqual(player["coins"], 3000)

    def test_exchange_cannot_spend_lifetime_only_points(self):
        player = {"astral_activity_points": 9999, "astral_activity_spendable_ap": 0}
        result = arcade.exchange_ap(player, "shards", 1, "2026-W50")
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "insufficient_ap")
        self.assertEqual(player["astral_activity_points"], 9999)
        self.assertEqual(player.get("astral_shards", 0), 0)

    def test_weekly_ledger_resets_on_new_week(self):
        player = {
            "astral_activity_spendable_ap": 25,
            "astral_activity_exchange_week": {"week": "2026-W49", "shards": 5},
        }
        result = arcade.exchange_ap(player, "shards", 1, "2026-W50")
        self.assertTrue(result["ok"])
        self.assertEqual(player["astral_activity_exchange_week"]["shards"], 1)
        self.assertEqual(player["astral_shards"], 1)

    def test_malformed_legacy_values_do_not_crash(self):
        player = {
            "astral_activity_points": "bad",
            "astral_activity_spendable_ap": None,
            "arcade_game_stats": {"memory": "bad"},
            "achievements": ["legacy_title", None],
        }
        arcade.record_arcade_result(player, "memory", 10, True)
        self.assertEqual(player["astral_activity_points"], 10)
        self.assertEqual(player["astral_activity_spendable_ap"], 10)
        self.assertIn("arcade_memory_first", player["achievements"])
        self.assertIn("legacy_title", player["achievements"])


if __name__ == "__main__":
    unittest.main()
