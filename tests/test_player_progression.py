import unittest

from _loader import load

progression = load("player_progression")


class PlayerProgressionTests(unittest.TestCase):
    def test_dig_specialist_can_progress_without_museum_grind(self):
        player = {"museum_lv": 1, "dig_lv": 100}
        result = progression.evaluate_player_roles(player)
        self.assertEqual(result["main"], "ASTRIX • Explorer")
        self.assertEqual(result["score"]["dimensions"]["museum"], 0)
        self.assertEqual(result["score"]["dimensions"]["dig"], 6)

    def test_collector_progresses_and_keeps_all_collection_roles(self):
        player = {"museum_lv": 1, "dig_lv": 1, "completed": [f"entry-{i}" for i in range(400)]}
        result = progression.evaluate_player_roles(player)
        self.assertEqual(result["main"], "ASTRIX • Explorer")
        self.assertEqual(len(result["collection"]), 6)

    def test_arcade_and_achievement_progress_are_independent(self):
        player = {
            "museum_lv": 1, "dig_lv": 1,
            "arcade_game_stats": {
                "memory": {"wins": 10}, "cipher": {"wins": 10},
                "expedition": {"wins": 10}, "raid": {"wins": 10},
            },
            "achievements": ["arcade_all_four", "arcade_50_wins"],
        }
        result = progression.evaluate_player_roles(player)
        self.assertIn("Arcade Challenger", result["activity"])
        self.assertIn("Memory Keeper", result["activity"])
        self.assertIn("Cipher Master", result["activity"])
        self.assertIn("Expedition Specialist", result["activity"])
        self.assertIn("Raid Conqueror", result["activity"])
        self.assertEqual(result["score"]["dimensions"]["arcade"], 3)

    def test_special_honors_are_earned_without_spending_ap(self):
        player = {
            "museum_lv": 100, "dig_lv": 50,
            "arcade_game_stats": {"memory": {"wins": 50}},
            "astral_activity_season": {"points": 2000},
        }
        result = progression.evaluate_player_roles(player)
        self.assertTrue({"Arcade Champion", "Seasonal Champion", "Museum Curator"}.issubset(result["special"]))

    def test_ap_wallet_does_not_affect_progression(self):
        base = {"museum_lv": 20, "dig_lv": 20, "completed": []}
        rich = {**base, "astral_activity_points": 999999, "astral_activity_spendable_ap": 999999}
        self.assertEqual(
            progression.evaluate_player_roles(base)["main"],
            progression.evaluate_player_roles(rich)["main"],
        )

    def test_bad_legacy_fields_are_safe_and_levels_are_capped(self):
        result = progression.evaluate_player_roles({
            "museum_lv": 999, "dig_lv": "bad", "completed": "bad",
            "achievements": [None, "one", "one"], "arcade_game_stats": {"memory": "bad"},
        })
        self.assertEqual(result["score"]["museum_level"], 100)
        self.assertEqual(result["score"]["dig_level"], 0)
        self.assertEqual(result["score"]["collection_count"], 0)
        self.assertEqual(result["score"]["achievement_count"], 1)

    def test_main_ladder_is_mutually_exclusive_by_contract(self):
        self.assertEqual(len(progression.MAIN_ROLE_LADDER), 7)
        colors = []
        for _, name, color in progression.MAIN_ROLE_LADDER:
            self.assertTrue(name.startswith("ASTRIX • "))
            self.assertGreaterEqual(color, 0)
            self.assertLessEqual(color, 0xFFFFFF)
            colors.append(color)
        self.assertEqual(len(set(colors)), 7, "each progression tier needs its own color")
        # Avoid adjacent shades that are difficult to tell apart in Discord.
        rgb = [((color >> 16) & 255, (color >> 8) & 255, color & 255) for color in colors]
        for index, left in enumerate(rgb):
            for right in rgb[index + 1:]:
                distance = sum(abs(a - b) for a, b in zip(left, right))
                self.assertGreaterEqual(distance, 90)

    def test_all_seven_main_roles_are_reachable_at_the_progression_score_cap(self):
        thresholds = [threshold for threshold, _, _ in progression.MAIN_ROLE_LADDER]
        self.assertEqual(thresholds, [0, 3, 7, 12, 18, 24, 30])
        maxed_player = {
            "museum_lv": 100,
            "dig_lv": 100,
            "completed": [f"entry-{i}" for i in range(400)],
            "achievements": [f"achievement-{i}" for i in range(6)],
            "arcade_game_stats": {
                "memory": {"wins": 200},
                "cipher": {"wins": 200},
                "expedition": {"wins": 200},
                "raid": {"wins": 200},
            },
        }
        score = progression.progression_score(maxed_player)["score"]
        self.assertEqual(score, 30)
        self.assertEqual(progression.earned_main_role(maxed_player), "ASTRIX • Astral Legend")



    def test_sync_targets_include_saved_players_without_roles_and_stale_role_holders(self):
        targets = progression.progression_sync_target_ids(
            {
                "101": {"museum_lv": 30},
                "202": {"dig_lv": 100},
                "_metadata": {"internal": True},
            },
            {
                "101": [],
                "202": ["ASTRIX • Explorer"],
                "303": ["ASTRIX • Lv.10 — Explorer"],
                "404": ["Member"],
            },
            {"ASTRIX • Newcomer", "ASTRIX • Explorer", "ASTRIX • Astral Legend",
             "ASTRIX • Lv.10 — Explorer"},
        )
        self.assertEqual(targets, ["101", "202", "303"])

    def test_sync_targets_include_all_managed_role_families_for_cleanup(self):
        targets = progression.progression_sync_target_ids(
            {},
            {
                "505": ["ASTRIX • Restorer"],
                "606": ["ASTRIX • Founder"],
                "707": ["Unrelated"],
            },
            {"ASTRIX • Restorer", "ASTRIX • Founder"},
        )
        self.assertEqual(targets, ["505", "606"])


if __name__ == "__main__":
    unittest.main()
