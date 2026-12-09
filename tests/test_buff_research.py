import unittest

from museum.abilities import compute_team_loadout_buffs, get_character_ability
from museum.buff_research import (
    PAIR_SYNERGIES,
    PAIR_SYNERGY_CAPS,
    get_active_pair_synergies,
)


class MuseumResearchBuffTests(unittest.TestCase):
    def test_pair_requires_every_member_and_ignores_slot_order(self):
        active = get_active_pair_synergies(["sw999", "firefly", "aha"])
        self.assertEqual([rule["id"] for rule in active], ["hsr_aha_silver_wolf_999"])
        self.assertEqual(
            get_active_pair_synergies(["sw999", "firefly"]),
            [],
        )

    def test_pair_buffs_are_applied_to_museum_team_totals(self):
        result = compute_team_loadout_buffs(["Aha", "Silver Wolf Lv.999"], {})
        self.assertGreaterEqual(result["synergy_flat"], 0.12)
        self.assertGreaterEqual(result["luck_mult"], 0.08)
        self.assertEqual(
            [rule["id"] for rule in result["pair_synergies"]],
            ["hsr_aha_silver_wolf_999"],
        )

    def test_multi_pair_bonuses_obey_pair_only_caps(self):
        # A four-slot team can activate overlapping rules only when all
        # required members are present; the pair-only total remains bounded.
        result = compute_team_loadout_buffs(
            ["Laevatain", "Wulfgard", "Akekuri", "Ardelia"], {}
        )
        self.assertLessEqual(result["pair_bonus"]["coin_mult"], PAIR_SYNERGY_CAPS["coin_mult"])
        self.assertLessEqual(result["pair_bonus"]["extra_drop"], PAIR_SYNERGY_CAPS["extra_drop"])

    def test_every_rule_has_a_source_and_explicit_astrix_effect(self):
        for rule in PAIR_SYNERGIES:
            self.assertTrue(rule["source_url"].startswith("https://"))
            self.assertTrue(rule["source_note"])
            self.assertTrue(rule["buff"])
            self.assertIn("museum_effect", rule)

    def test_unknown_characters_keep_the_safe_default_ability(self):
        self.assertEqual(
            get_character_ability("an_unresearched_character")["name"],
            "Multiverse Resonance",
        )


if __name__ == "__main__":
    unittest.main()
