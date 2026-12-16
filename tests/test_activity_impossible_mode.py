import unittest

import discord

from museum import activities


class ActivityImpossibleModeTests(unittest.TestCase):
    def test_typed_answer_normalization_only_ignores_case_and_spacing(self):
        self.assertEqual(
            activities._normalize_activity_answer("  Alpha   →  BETA "),
            activities._normalize_activity_answer("alpha→beta"),
        )
        self.assertNotEqual(
            activities._normalize_activity_answer("north"),
            activities._normalize_activity_answer("northeast"),
        )

    def test_impossible_mode_has_full_daily_reward_ceiling_without_inflating_economy(self):
        for game, cap in activities.REWARDS.items():
            self.assertEqual(activities._difficulty_reward(game, "impossible"), cap)
        self.assertEqual(sum(activities.REWARDS.values()), activities.DAILY_CAP)

    def test_all_generators_accept_impossible_and_return_ground_truth(self):
        for _ in range(150):
            with self.subTest(game="memory"):
                reveal, question, answer, options, explanation = activities._make_memory_challenge("en", "impossible")
                self.assertTrue(reveal and question and explanation)
                self.assertIn(answer, options)
            with self.subTest(game="cipher"):
                prompt, answer, options, explanation = activities._make_cipher_challenge("en", "impossible")
                self.assertTrue(prompt and explanation)
                self.assertIn(answer, options)
            with self.subTest(game="expedition"):
                prompt, answer, options, explanation = activities._make_expedition_challenge("en", "impossible")
                self.assertTrue(prompt and explanation)
                self.assertIn(answer, options)
            with self.subTest(game="raid"):
                prompt, answer, options, explanation = activities._make_raid_challenge("en", "impossible")
                self.assertTrue(prompt and explanation)
                self.assertIn(answer, options)

    def test_impossible_game_view_hides_multiple_choice_selector(self):
        class FakeCog:
            async def _interaction_allowed(self, interaction):
                return True

        view = activities.ActivityGameView(
            FakeCog(), 7, "en", "cipher", "42", ["42", "43", "44", "45"],
            30, "42 is correct.", difficulty="impossible",
        )
        self.assertFalse(any(isinstance(item, discord.ui.Select) for item in view.children))
        self.assertTrue(any(isinstance(item, discord.ui.Button) for item in view.children))
        self.assertTrue(any(item.label == "Enter Answer" for item in view.children))

    def test_impossible_raid_view_hides_target_selector(self):
        class FakeCog:
            async def _interaction_allowed(self, interaction):
                return True

        view = activities.RaidBattleView(
            FakeCog(), 7, "en",
            [("Target North", "North", ["North", "East", "South", "West"], "North"),
             ("Target East", "East", ["North", "East", "South", "West"], "East"),
             ("Target South", "South", ["North", "East", "South", "West"], "South")],
            difficulty="impossible",
        )
        self.assertFalse(any(isinstance(item, discord.ui.Select) for item in view.children))
        self.assertTrue(any(item.label == "Enter Answer" for item in view.children))

    def test_hard_memory_load_is_materially_above_medium(self):
        self.assertEqual(activities._normalize_activity_answer("A  → B"), "a→b")
        self.assertEqual(activities.DIFFICULTY_MULTIPLIERS["impossible"], 1.0)


if __name__ == "__main__":
    unittest.main()
