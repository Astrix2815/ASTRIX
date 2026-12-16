import unittest
from _loader import load

progression = load("progression")


class AstralApTests(unittest.TestCase):
    def test_legacy_lifetime_is_preserved_but_not_spendable(self):
        player = {"astral_activity_points": 125}
        progression.ensure_ap_wallet(player)
        self.assertEqual(player["astral_ap_lifetime"], 125)
        self.assertEqual(player["astral_ap_balance"], 0)

    def test_record_result_adds_lifetime_and_spendable_ap(self):
        player = {}
        newly = progression.record_arcade_result(player, "memory", 30, True)
        self.assertEqual(player["astral_ap_lifetime"], 30)
        self.assertEqual(player["astral_ap_balance"], 30)
        self.assertIn("arcade_first_clear", [x["id"] for x in newly])
        self.assertIn("arcade_memory_master", [x["id"] for x in newly] if False else [])

    def test_exchange_is_atomic_and_weekly_cap_is_enforced(self):
        player = {"astral_ap_balance": 500, "coins": 0}
        first = progression.exchange_ap(player, "coins", 30, "2026-W51")
        self.assertTrue(first["ok"])
        self.assertEqual(player["coins"], 3000)
        self.assertEqual(player["astral_ap_balance"], 200)
        blocked = progression.exchange_ap(player, "coins", 1, "2026-W51")
        self.assertEqual(blocked["reason"], "weekly_cap")
        self.assertEqual(player["astral_ap_balance"], 200)

    def test_shard_exchange_cap_and_week_rollover(self):
        player = {"astral_ap_balance": 250, "astral_shards": 0}
        self.assertTrue(progression.exchange_ap(player, "shards", 5, "2026-W51")["ok"])
        self.assertEqual(player["astral_shards"], 5)
        self.assertEqual(
            progression.exchange_ap(player, "shards", 1, "2026-W51")["reason"],
            "weekly_cap",
        )
        self.assertTrue(progression.exchange_ap(player, "shards", 1, "2026-W52")["ok"])

    def test_role_delta_replaces_only_old_level_roles(self):
        add, remove = progression.level_role_delta(
            {"role-1", "role-2", "achievement-role", "event-role"},
            25, {1: "role-1", 10: "role-2", 20: "role-3"},
        )
        self.assertEqual(add, {"role-3"})
        self.assertEqual(remove, {"role-1", "role-2"})

    def test_invalid_exchange_does_not_mutate_wallet(self):
        player = {"astral_ap_balance": 20, "coins": 5}
        result = progression.exchange_ap(player, "coins", 1, "2026-W51")
        self.assertEqual(result["reason"], "insufficient_ap")
        self.assertEqual(player["coins"], 5)
        self.assertEqual(player["astral_ap_balance"], 20)


if __name__ == "__main__":
    unittest.main()
