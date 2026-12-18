import unittest
from unittest.mock import patch
from datetime import datetime, timezone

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
        self.assertEqual(result["weekly_ap_spent"], 20)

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

    def test_extended_achievement_ladder_tracks_mastery_and_long_term_play(self):
        player = {}
        for _ in range(100):
            arcade.record_arcade_result(player, "memory", 10, True)
        self.assertIn("arcade_memory_master", player["achievements"])
        self.assertIn("arcade_memory_legend", player["achievements"])
        self.assertIn("arcade_100_wins", player["achievements"])
        self.assertIn("arcade_1000_ap", player["achievements"])
        for _ in range(150):
            arcade.record_arcade_result(player, "cipher", 10, True)
        self.assertIn("arcade_250_wins", player["achievements"])
        self.assertIn("arcade_cipher_legend", player["achievements"])

    def test_exchange_never_changes_lifetime_or_season_competitive_score(self):
        player = {}
        arcade.record_arcade_result(player, "memory", 100, True, season_points=8000)
        result = arcade.exchange_ap(player, "coins", 1, "2026-W50")
        self.assertTrue(result["ok"])
        self.assertEqual(player["astral_activity_points"], 100)
        self.assertEqual(player["astral_activity_season"]["points"], 8000)
        self.assertEqual(player["astral_activity_spendable_ap"], 90)

    def test_lifetime_only_ap_cannot_be_spent(self):
        player = {"astral_activity_points": 9999, "astral_activity_spendable_ap": 0}
        result = arcade.exchange_ap(player, "shards", 1, "2026-W50")
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "insufficient_ap")
        self.assertEqual(player["astral_activity_points"], 9999)
        self.assertEqual(player.get("astral_shards", 0), 0)

    def test_shared_weekly_resource_budget_caps_total_spend_at_800_ap(self):
        player = {"astral_activity_spendable_ap": 1200}
        first = arcade.exchange_ap(player, "coins", 100, "2026-W50")
        self.assertTrue(first["ok"])
        self.assertEqual(first["reward"], 8000)
        self.assertEqual(first["cost"], 800)
        self.assertEqual(first["weekly_ap_spent"], 800)
        self.assertEqual(first["weekly_ap_remaining"], 0)
        self.assertEqual(player["astral_activity_spendable_ap"], 400)
        second = arcade.exchange_ap(player, "coins", 1, "2026-W50")
        self.assertFalse(second["ok"])
        self.assertEqual(second["reason"], "weekly_ap_cap")
        self.assertEqual(player["coins"], 8000)

    def test_per_resource_caps_and_rates_keep_rare_resources_limited(self):
        player = {"astral_activity_spendable_ap": 500}
        shard = arcade.exchange_ap(player, "shards", 2, "2026-W50")
        rough = arcade.exchange_ap(player, "rough", 2, "2026-W50")
        astral = arcade.exchange_ap(player, "astral", 2, "2026-W51")
        self.assertEqual((shard["reward"], shard["cost"]), (2, 160))
        self.assertEqual((rough["reward"], rough["cost"]), (2, 140))
        self.assertEqual((astral["reward"], astral["cost"]), (1, 180))
        self.assertEqual(player["stones"], {"rough": 2, "astral": 1})
        self.assertEqual(player["astral_shards"], 2)
        self.assertFalse(arcade.exchange_ap(player, "primordial", 1, "2026-W50")["ok"])

    def test_corrupt_weekly_ledger_cannot_increase_exchange_limits(self):
        player = {
            "astral_activity_spendable_ap": 2000,
            "astral_activity_exchange_week": {
                "week": "2026-W50", "ap_spent": -500,
                "coins": -1000, "shards": 999,
            },
        }
        self.assertEqual(arcade.weekly_ap_remaining(player, "2026-W50"), 800)
        result = arcade.exchange_ap(player, "coins", 100, "2026-W50")
        self.assertTrue(result["ok"])
        self.assertEqual(result["cost"], 800)
        self.assertEqual(result["reward"], 8000)
        self.assertEqual(player["astral_activity_exchange_week"]["ap_spent"], 800)

    def test_resource_rates_match_coin_shop_equivalents_and_targeting_premium(self):
        self.assertEqual(arcade.EXCHANGE_RATES["coins"]["ap"], 10)
        self.assertEqual(arcade.EXCHANGE_RATES["coins"]["reward"], 100)
        self.assertEqual(arcade.EXCHANGE_RATES["rough"]["ap"], 70)  # 700 Coins
        self.assertEqual(arcade.EXCHANGE_RATES["astral"]["ap"], 180)  # 1,800 Coins
        self.assertEqual(arcade.EXCHANGE_RATES["fragments"]["ap"], 60)
        self.assertEqual(arcade.EXCHANGE_RATES["shards"]["ap"], 80)
        self.assertEqual(arcade.WEEKLY_RESOURCE_AP_CAP, 800)

    def test_mythic_fragment_exchange_is_expensive_and_weekly_limited(self):
        player = {"astral_activity_spendable_ap": 500}
        result = arcade.exchange_ap(player, "mythic_fragments", 1, "2026-W50")
        self.assertTrue(result["ok"])
        self.assertEqual(result["cost"], 250)
        self.assertEqual(result["reward"], 1)
        self.assertEqual(player["mythic_fragments"], 1)
        self.assertEqual(player["astral_activity_spendable_ap"], 250)
        second = arcade.exchange_ap(player, "mythic_fragments", 1, "2026-W50")
        self.assertFalse(second["ok"])
        self.assertEqual(second["reason"], "weekly_cap")

    def test_seasonal_cosmetics_are_owned_and_equippable_only_during_active_season(self):
        from datetime import datetime, timezone
        week = datetime.now(timezone.utc).strftime("%G-W%V")
        season_id = arcade.season_for_week(week)
        player = {
            "astral_activity_spendable_ap": 500,
            "astral_activity_season": {"season": season_id, "points": 40000, "claimed": []},
        }
        bought = arcade.purchase_cosmetic(player, "seasonal_nebula_frame", week)
        self.assertTrue(bought["ok"])
        self.assertIn("seasonal_nebula_frame", player["astral_arcade_seasonal_cosmetics"][season_id])
        self.assertTrue(arcade.equip_cosmetic(player, "seasonal_nebula_frame")["ok"])
        self.assertEqual(player["astral_arcade_seasonal_equipped_frame"], "seasonal_nebula_frame")
        player["astral_arcade_seasonal_cosmetics"] = {"expired-season": ["seasonal_nebula_frame"]}
        expired = arcade.equip_cosmetic(player, "seasonal_nebula_frame")
        self.assertFalse(expired["ok"])
        self.assertEqual(expired["reason"], "not_owned")

    def test_expired_seasonal_equipment_restores_each_previous_permanent_cosmetic(self):
        class FrozenDateTime(datetime):
            current = datetime.fromisocalendar(2026, 1, 1).replace(tzinfo=timezone.utc)

            @classmethod
            def now(cls, tz=None):
                value = cls.current
                if tz is not None:
                    return value.astimezone(tz)
                return value.replace(tzinfo=None)

        old_week = "2026-W01"
        next_week = "2026-W05"
        old_season = arcade.season_for_week(old_week)
        next_season = arcade.season_for_week(next_week)
        self.assertNotEqual(old_season, next_season)

        player = {
            "astral_activity_spendable_ap": 2000,
            "astral_activity_season": {
                "season": old_season, "points": 300000, "claimed": [],
            },
            "astral_arcade_frames": ["Nebula Halo Frame"],
            "astral_arcade_equipped_frame": "nebula_frame",
            "astral_arcade_badges": ["Astral Arcade Laureate"],
            "astral_arcade_primary_badge": "astral_badge",
            "astral_arcade_titles": ["Astral Wayfarer"],
            "equipped_title": "Astral Wayfarer",
        }

        with patch.object(arcade, "datetime", FrozenDateTime):
            FrozenDateTime.current = datetime.fromisocalendar(2026, 1, 1).replace(tzinfo=timezone.utc)
            for item_id in (
                "seasonal_nebula_frame",
                "seasonal_champion_badge",
                "seasonal_vanguard_title",
            ):
                bought = arcade.purchase_cosmetic(player, item_id, old_week)
                self.assertTrue(bought["ok"], item_id)
                equipped = arcade.equip_cosmetic(player, item_id)
                self.assertTrue(equipped["ok"], item_id)

            self.assertEqual(player["astral_arcade_equipped_frame"], "seasonal_nebula_frame")
            self.assertEqual(player["astral_arcade_primary_badge"], "seasonal_champion_badge")
            self.assertEqual(player["equipped_title"], "Seasonal Vanguard")

            FrozenDateTime.current = datetime.fromisocalendar(2026, 5, 1).replace(tzinfo=timezone.utc)
            expired = arcade.equip_cosmetic(player, "seasonal_nebula_frame")

        self.assertFalse(expired["ok"])
        self.assertEqual(expired["reason"], "not_owned")
        self.assertEqual(player["astral_arcade_equipped_frame"], "nebula_frame")
        self.assertEqual(player["astral_arcade_primary_badge"], "astral_badge")
        self.assertEqual(player["equipped_title"], "Astral Wayfarer")
        self.assertIn("Nebula Halo Frame", player["astral_arcade_frames"])
        self.assertIn("Astral Arcade Laureate", player["astral_arcade_badges"])
        self.assertIn("Astral Wayfarer", player["astral_arcade_titles"])
        for kind in ("frame", "badge", "title"):
            self.assertNotIn(f"astral_arcade_seasonal_equipped_{kind}", player)
            self.assertNotIn(f"astral_arcade_seasonal_equipped_season_{kind}", player)
            self.assertNotIn(f"astral_arcade_seasonal_previous_{kind}", player)

    def test_seasonal_cosmetic_requires_rank_before_ap_can_purchase_it(self):
        from datetime import datetime, timezone
        week = datetime.now(timezone.utc).strftime("%G-W%V")
        season_id = arcade.season_for_week(week)
        player = {
            "astral_activity_spendable_ap": 500,
            "astral_activity_season": {"season": season_id, "points": 39999, "claimed": []},
        }
        result = arcade.purchase_cosmetic(player, "seasonal_nebula_frame", week)
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "season_rank_required")
        self.assertEqual(result["required"], 40000)
        self.assertEqual(player["astral_activity_spendable_ap"], 500)

    def test_season_rank_score_is_separate_from_spendable_and_lifetime_ap(self):
        player = {}
        arcade.record_arcade_result(player, "memory", 80, True, season_points=6400)
        self.assertEqual(player["astral_activity_points"], 80)
        self.assertEqual(player["astral_activity_spendable_ap"], 80)
        self.assertEqual(player["astral_activity_season"]["points"], 6400)
        self.assertEqual(player["astral_activity_season"]["ap_earned"], 80)

    def test_fragment_exchange_targets_entry_and_can_complete_it(self):
        player = {
            "astral_activity_spendable_ap": 60,
            "fragments": {"Kafka": 2},
            "completed": [],
        }
        result = arcade.exchange_ap(
            player, "fragments", 1, "2026-W50",
            target="Kafka", fragment_required=3,
        )
        self.assertTrue(result["ok"])
        self.assertTrue(result["completed"])
        self.assertIn("Kafka", player["completed"])
        self.assertNotIn("Kafka", player["fragments"])
        self.assertEqual(player["astral_activity_spendable_ap"], 0)

    def test_fragment_exchange_clamps_quantity_to_remaining_requirement(self):
        player = {"astral_activity_spendable_ap": 100, "fragments": {"Kafka": 2}}
        result = arcade.exchange_ap(
            player, "fragments", 2, "2026-W50",
            target="Kafka", fragment_required=3,
        )
        self.assertTrue(result["ok"])
        self.assertEqual(result["amount"], 1)
        self.assertEqual(result["cost"], 60)
        self.assertTrue(result["completed"])
        self.assertEqual(player["astral_activity_spendable_ap"], 40)

    def test_fragment_exchange_rejects_missing_or_already_owned_target_without_spending(self):
        player = {"astral_activity_spendable_ap": 100, "completed": ["Kafka"]}
        missing = arcade.exchange_ap(player, "fragments", 1, "2026-W50")
        duplicate = arcade.exchange_ap(player, "fragments", 1, "2026-W50", target="Kafka")
        self.assertEqual(missing["reason"], "target_required")
        self.assertEqual(duplicate["reason"], "already_owned")
        self.assertEqual(player["astral_activity_spendable_ap"], 100)

    def test_cosmetics_use_spendable_ap_and_are_recorded(self):
        player = {"astral_activity_spendable_ap": 600}
        frame = arcade.purchase_cosmetic(player, "celestial_frame", "2026-W50")
        profile_frame = arcade.purchase_cosmetic(player, "eclipse_profile_frame", "2026-W50")
        title = arcade.purchase_cosmetic(player, "starlit_title", "2026-W50")
        badge = arcade.purchase_cosmetic(player, "astral_badge", "2026-W50")
        self.assertTrue(frame["ok"] and profile_frame["ok"] and title["ok"] and badge["ok"])
        self.assertIn("Celestial Display Frame", player["astral_arcade_frames"])
        self.assertIn("Eclipse Profile Frame", player["astral_arcade_frames"])
        self.assertIn("Astral Wayfarer", player["astral_arcade_titles"])
        self.assertIn("Astral Arcade Laureate", player["astral_arcade_badges"])
        self.assertEqual(player["astral_activity_spendable_ap"], 80)
        self.assertEqual(arcade.weekly_ap_remaining(player, "2026-W50"), 800)
        self.assertEqual(len(player["astral_activity_transactions"]), 4)

    def test_expanded_cosmetic_catalog_has_distinct_categories_and_rarity(self):
        self.assertGreaterEqual(len(arcade.COSMETIC_CATALOG), 10)
        categories = {item["category"] for item in arcade.COSMETIC_CATALOG.values()}
        self.assertTrue({"Profile Frames", "Badges", "Player Titles"}.issubset(categories))
        for item_id, item in arcade.COSMETIC_CATALOG.items():
            self.assertGreater(item["cost"], 0, item_id)
            self.assertIn(item["rarity"], {"Common", "Rare", "Epic", "Legendary", "Mythic"})
            self.assertTrue(item.get("icon"), item_id)
            self.assertTrue(item.get("image", "").startswith("images/AP/"), item_id)

    def test_new_cosmetics_are_permanent_and_deduct_spendable_ap(self):
        player = {"astral_activity_spendable_ap": 800}
        frame = arcade.purchase_cosmetic(player, "nebula_frame", "2026-W50")
        badge = arcade.purchase_cosmetic(player, "arcade_champion_badge", "2026-W50")
        title = arcade.purchase_cosmetic(player, "archive_title", "2026-W50")
        self.assertTrue(frame["ok"] and badge["ok"] and title["ok"])
        self.assertIn("Nebula Halo Frame", player["astral_arcade_frames"])
        self.assertIn("Arcade Grand Champion", player["astral_arcade_badges"])
        self.assertIn("Keeper of the Astral Archive", player["astral_arcade_titles"])
        self.assertEqual(player["astral_activity_spendable_ap"], 800 - 220 - 240 - 280)

    def test_cosmetic_equip_and_unequip_are_owned_only_and_persistent(self):
        player = {"astral_activity_spendable_ap": 800}
        self.assertEqual(
            arcade.equip_cosmetic(player, "nebula_frame")["reason"], "not_owned"
        )
        for item_id in ("nebula_frame", "arcade_champion_badge", "archive_title"):
            self.assertTrue(arcade.purchase_cosmetic(player, item_id, "2026-W50")["ok"])
        self.assertTrue(arcade.equip_cosmetic(player, "nebula_frame")["ok"])
        self.assertTrue(arcade.equip_cosmetic(player, "arcade_champion_badge")["ok"])
        self.assertTrue(arcade.equip_cosmetic(player, "archive_title")["ok"])
        self.assertEqual(player["astral_arcade_equipped_frame"], "nebula_frame")
        self.assertEqual(player["astral_arcade_primary_badge"], "arcade_champion_badge")
        self.assertEqual(player["equipped_title"], "Keeper of the Astral Archive")
        self.assertTrue(arcade.unequip_cosmetic(player, "frame")["ok"])
        self.assertTrue(arcade.unequip_cosmetic(player, "badge")["ok"])
        self.assertNotIn("astral_arcade_equipped_frame", player)
        self.assertNotIn("astral_arcade_primary_badge", player)

    def test_legacy_celestial_frame_purchase_is_not_charged_twice(self):
        player = {
            "astral_activity_spendable_ap": 500,
            "owned_items": ["celestial_frame"],
        }
        result = arcade.purchase_cosmetic(player, "celestial_frame", "2026-W50")
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "already_owned")
        self.assertEqual(player["astral_activity_spendable_ap"], 500)
        self.assertIn("Celestial Display Frame", player["astral_arcade_frames"])

    def test_season_progress_and_milestones_are_claimed_once(self):
        player = {}
        arcade.record_arcade_result(player, "memory", 250, True, season_points=40000)
        season_id = arcade.season_for_week(datetime.now(timezone.utc).strftime("%G-W%V"))
        self.assertEqual(player["astral_activity_season"]["points"], 40000)
        self.assertEqual(player["astral_activity_season"]["ap_earned"], 250)
        rewards = arcade.claim_season_rewards(player, season_id)
        self.assertEqual([r["id"] for r in rewards], ["season_40000"])
        self.assertIn("Nebula Scout", player["astral_arcade_titles"])
        self.assertEqual(arcade.claim_season_rewards(player, season_id), [])

    def test_reaching_two_thousand_season_ap_persists_champion_honor(self):
        player = {}
        arcade.record_arcade_result(player, "memory", 2000, True, season_points=600000)
        self.assertTrue(player["astral_activity_season_champion"])
        self.assertIn(
            "Seasonal Champion",
            __import__("_loader").load("player_progression").evaluate_player_roles(player)["special"],
        )

    def test_legacy_season_champion_is_migrated_before_archive_pruning(self):
        player = {
            "astral_activity_season": {
                "season": "2026-S01", "points": 600000, "claimed": [],
            },
            "astral_activity_seasons": {
                f"old-{index}": {"season": f"old-{index}", "points": 0}
                for index in range(5)
            },
        }
        arcade.record_arcade_result(player, "memory", 1, True)
        self.assertTrue(player["astral_activity_season_champion"])
        self.assertIn("Seasonal Champion", __import__("_loader").load("player_progression").evaluate_player_roles(player)["special"])

    def test_four_week_seasons_are_continuous_across_iso_week_53(self):
        same_season = [
            arcade.season_for_week("2026-W53"),
            arcade.season_for_week("2027-W01"),
            arcade.season_for_week("2027-W02"),
            arcade.season_for_week("2027-W03"),
        ]
        self.assertEqual(len(set(same_season)), 1)
        next_season = arcade.season_for_week("2027-W04")
        self.assertNotEqual(next_season, same_season[0])
        self.assertEqual(
            arcade.season_for_week("2027-W07"),
            next_season,
        )
        self.assertNotEqual(arcade.season_for_week("2027-W08"), next_season)

    def test_unclaimed_season_rewards_survive_rollover(self):
        player = {
            "astral_activity_season": {
                "season": "2026-S12", "points": 130000, "claimed": [],
            }
        }
        arcade.record_arcade_result(player, "memory", 20, True, season_points=100)
        self.assertIn("2026-S12", player["astral_activity_seasons"])
        rewards = arcade.claim_season_rewards(player)
        self.assertEqual(
            {(reward["season"], reward["id"]) for reward in rewards},
            {("2026-S12", "season_40000"), ("2026-S12", "season_120000")},
        )
        self.assertEqual(arcade.claim_season_rewards(player), [])

    def test_season_id_groups_four_iso_weeks(self):
        self.assertEqual(arcade.season_for_week("2026-W01"), "2026-S01")
        self.assertEqual(arcade.season_for_week("2026-W04"), "2026-S01")
        self.assertEqual(arcade.season_for_week("2026-W05"), "2026-S02")

    def test_weekly_ledger_resets_on_new_week(self):
        player = {
            "astral_activity_spendable_ap": 100,
            "astral_activity_exchange_week": {"week": "2026-W49", "ap_spent": 200, "coins": 2000},
        }
        result = arcade.exchange_ap(player, "shards", 1, "2026-W50")
        self.assertTrue(result["ok"])
        self.assertEqual(player["astral_activity_exchange_week"]["ap_spent"], 80)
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
