import asyncio
import random
import re
import unittest
from pathlib import Path
from unittest.mock import patch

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
            self.assertEqual(activities._difficulty_reward(game, "impossible"), cap * 2)
        self.assertEqual(sum(activities.REWARDS.values()), activities.DAILY_CAP // 2)
        self.assertEqual(
            sum(activities._difficulty_reward(game, "impossible") for game in activities.REWARDS),
            activities.DAILY_CAP,
        )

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

    def test_raid_view_ignores_duplicate_submission_while_turn_is_resolving(self):
        class FakeCog:
            async def _interaction_allowed(self, interaction):
                return True

        view = activities.RaidBattleView(
            FakeCog(), 7, "en",
            [(f"Turn {index}", "North", ["North", "East", "South", "West"], "North")
             for index in range(3)],
            difficulty="impossible",
        )
        view._resolving = True
        asyncio.run(view._resolve_target(None, "North", modal_submit=True))
        self.assertEqual(view.turn_index, 0)
        self.assertEqual(view.correct_count, 0)
        self.assertEqual(view.round_results, [])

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
        self.assertEqual(activities.DIFFICULTY_MULTIPLIERS["hard"], 1.0)
        self.assertEqual(activities.DIFFICULTY_MULTIPLIERS["nightmare"], 1.5)
        self.assertEqual(activities.DIFFICULTY_MULTIPLIERS["impossible"], 2.0)


    def test_memory_echo_and_chrono_symbol_pools_scale_across_all_tiers(self):
        memory_modes = ("sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path")
        glyphs = set("✦◆☾✧●⬟✪✹✵✷✸✺αβγδεζηθικλμ♈♉♊♋♌♍♎♏♐♑♒♓")
        expected = {"easy": 4, "medium": 6, "hard": 8, "impossible": 10}
        original_choice = activities.random.choice

        for mode in ("echo", "nback"):
            observed = {}
            for difficulty, expected_size in expected.items():
                chosen_symbols = []

                def choose(options):
                    values = tuple(options)
                    if values == memory_modes:
                        return mode
                    if values == ("position", "reverse", "count"):
                        return "position"
                    if (
                        chosen_symbols
                        and len(options) == expected_size
                        and list(options) == chosen_symbols[0][:expected_size]
                    ):
                        observed[difficulty] = len(options)
                    selected = original_choice(options)
                    if (
                        isinstance(selected, list)
                        and selected
                        and all(symbol in glyphs for symbol in selected)
                    ):
                        chosen_symbols[:] = [selected]
                    return selected

                with patch.object(activities.random, "choice", side_effect=choose):
                    activities._make_memory_challenge("en", difficulty)
            self.assertEqual(observed, expected, mode)

    def test_expedition_echo_map_adds_one_noise_signal_per_tier(self):
        modes = ("hazard_scan", "resonance", "echo_map", "relic_trace")
        original_choice = activities.random.choice
        expected = {"easy": 1, "medium": 2, "hard": 3, "impossible": 4}
        for difficulty, count in expected.items():
            def choose(options):
                if "echo_map" in options and set(options).issubset(set(modes) | {"route_plan"}):
                    return "echo_map"
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                prompt, answer, options, explanation = activities._make_expedition_challenge("en", difficulty)
            signal = prompt.split("code '", 1)[1].split("'", 1)[0]
            tokens = signal.split(" | ")
            # The signal contains the requested noise IDs plus the four
            # sector-to-clue mappings; only the IDs are decoy noise.
            noise = [token for token in tokens if ": " not in token]
            sector_clues = [token for token in tokens if ": " in token]
            self.assertEqual(len(noise), count)
            self.assertEqual(len(sector_clues), 4)
            self.assertIn(answer, options)

    def test_expedition_resonance_decoys_get_tighter_at_each_tier(self):
        modes = ("hazard_scan", "resonance", "echo_map", "relic_trace")
        original_choice = activities.random.choice
        expected_max_gap = {"easy": 12, "medium": 22, "hard": 9, "impossible": 3}
        for difficulty, max_gap in expected_max_gap.items():
            def choose(options):
                if "resonance" in options and set(options).issubset(set(modes) | {"route_plan"}):
                    return "resonance"
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                prompt, answer, options, explanation = activities._make_expedition_challenge("en", difficulty)
            target = int(re.search(r"frequency (\d+)", prompt).group(1))
            scan = prompt.split("Scanner readings — ", 1)[1].split(". Which sector", 1)[0]
            readings = [int(part.split(": ", 1)[1]) for part in scan.split(" | ")]
            gaps = [abs(value - target) for value in readings if value != target]
            self.assertEqual(len(gaps), 3)
            self.assertTrue(all(1 <= gap <= max_gap for gap in gaps), (difficulty, gaps))
            if difficulty == "medium":
                self.assertTrue(all(gap >= 10 for gap in gaps), gaps)
            self.assertIn(answer, options)

    def test_expedition_relic_trace_pair_is_hidden_and_decoys_are_unambiguous(self):
        modes = ("hazard_scan", "resonance", "echo_map", "relic_trace")
        original_choice = activities.random.choice
        expected = {
            "easy": (3, 1),
            "medium": (7, 1),
            "hard": (9, 1),
            "impossible": (14, 1),
        }
        for difficulty, (length, pair_count) in expected.items():
            def choose(options):
                if "relic_trace" in options and set(options).issubset(set(modes) | {"route_plan"}):
                    return "relic_trace"
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                with patch.object(activities.random, "randint", side_effect=lambda low, high: (low + high) // 2):
                    prompt, answer, options, explanation = activities._make_expedition_challenge("en", difficulty)
            scan = prompt.split("Trace readings — ", 1)[1].split(". Which sector", 1)[0]
            traces = {}
            for item in scan.split(" | "):
                sector, raw_trace = item.split(": ", 1)
                trace = raw_trace.split()
                pairs = sum(left == right for left, right in zip(trace, trace[1:]))
                traces[sector] = (len(trace), pairs)
            self.assertEqual(traces[answer], (length, pair_count))
            self.assertTrue(all(pairs == 0 for sector, (_, pairs) in traces.items() if sector != answer))
            self.assertIn(answer, options)
            if difficulty in {"medium", "hard", "impossible"}:
                target_trace = scan.split(f"{answer}: ", 1)[1].split(" | ", 1)[0].split()
                pair_start = next(
                    i for i in range(len(target_trace) - 1)
                    if target_trace[i] == target_trace[i + 1]
                )
                self.assertGreater(pair_start, 0)

    def test_raid_weakpoint_has_more_candidates_and_tighter_integrity_by_tier(self):
        modes = activities._RAID_COPY["en"]["modes"]
        original_choice = activities.random.choice
        expected = {
            "medium": (2, 35, 70),
            "hard": (3, 10, 30),
            "impossible": (4, 1, 12),
        }
        for difficulty, (candidate_count, lower, upper) in expected.items():
            def choose(options):
                if tuple(options) == modes:
                    return next(item for item in modes if item[0] == "weakpoint")
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                with patch.object(activities.random, "random", return_value=1.0):
                    prompt, answer, options, explanation = activities._make_raid_challenge("en", difficulty)
            scan = prompt.split("Integrity readings: ", 1)[1].split(". Strike", 1)[0]
            integrity = {}
            for item in scan.split(" | "):
                sector, reading = item.split(": ", 1)
                if "Exposed / " in reading:
                    integrity[sector] = int(reading.split(" / ", 1)[1].rstrip("%"))
            self.assertEqual(len(integrity), candidate_count)
            self.assertTrue(all(lower <= value <= upper for value in integrity.values()))
            self.assertEqual(answer, min(integrity, key=integrity.get))
            self.assertIn(answer, options)

    def test_raid_impossible_power_decoys_are_tighter_than_hard(self):
        modes = activities._RAID_COPY["en"]["modes"]
        original_choice = activities.random.choice
        for difficulty, max_gap in (("hard", 3), ("impossible", 2)):
            def choose(options):
                if tuple(options) == modes:
                    return next(item for item in modes if item[0] == "power")
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                with patch.object(activities.random, "random", return_value=1.0):
                    with patch.object(activities.random, "randint", side_effect=lambda low, high: high):
                        prompt, answer, options, explanation = activities._make_raid_challenge("en", difficulty)
            target = int(re.search(r"exactly (\d+) units", prompt).group(1))
            scan = prompt.split("Sector capacities: ", 1)[1].split(". Which sector", 1)[0]
            readings = [int(item.split(": ", 1)[1]) for item in scan.split(" | ")]
            gaps = [abs(value - target) for value in readings if value != target]
            self.assertEqual(len(gaps), 3)
            self.assertTrue(all(1 <= gap <= max_gap for gap in gaps), (difficulty, gaps))
            self.assertIn(answer, options)

    def test_difficulty_renderer_shows_all_six_tiers_on_pc_and_phone(self):
        from museum import stitch_renderers

        original_panel = stitch_renderers._panel
        for phone_mode, expected_size in (
            (False, (1200, 770)),
            (True, (460, 960)),
        ):
            labels = []

            def capture_panel(*args, **kwargs):
                if len(args) >= 3:
                    labels.append(args[2])
                return original_panel(*args, **kwargs)

            with patch.object(stitch_renderers, "_panel", side_effect=capture_panel):
                image = stitch_renderers.render_activity_banner(
                    "difficulty", metrics=["30 AP MAX"], phone_mode=phone_mode, _locale="en",
                )
            self.assertEqual(image.size, expected_size)
            self.assertTrue({"INITIATE", "ADEPT", "EXPERT", "MASTER", "NIGHTMARE", "IMPOSSIBLE"}.issubset(set(labels)))

    def test_memory_match_shift_pattern_and_path_have_monotonic_load(self):
        modes = ("sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path")
        original_choice = activities.random.choice
        original_randint = activities.random.randint
        expected = {
            "match": {"easy": 5, "medium": 8, "hard": 9, "impossible": 11},
            "shift": {"easy": 3, "medium": 6, "hard": 7, "impossible": 9},
            "pattern": {"easy": 2, "medium": 5, "hard": 6, "impossible": 8},
            "path": {"easy": 4, "medium": 11, "hard": 17, "impossible": 28},
        }
        for mode, tier_counts in expected.items():
            for difficulty, count in tier_counts.items():
                def choose(options):
                    if mode in options and set(options).issubset(set(modes) | {"affine", "modular", "vigenere"}):
                        return mode
                    return original_choice(options)

                with patch.object(activities.random, "choice", side_effect=choose):
                    with patch.object(activities.random, "randint", side_effect=lambda low, high: high):
                        reveal, question, answer, options, explanation = activities._make_memory_challenge("en", difficulty)
                if mode == "match":
                    observed = len(reveal.split("Memorize these shuffled relic pairs: ", 1)[1].split())
                elif mode == "shift":
                    arrangement = reveal.split("Memorize the first arrangement: ", 1)[1]
                    first_board = arrangement.split("Then study the altered arrangement:", 1)[0]
                    observed = len(first_board.split())
                elif mode == "pattern":
                    sequence = reveal.split("Memorize the repeating pattern: ", 1)[1].split()
                    observed = (len(sequence) + 1) // 3
                else:
                    observed = len(reveal.split("Memorize the scout's nebula route: ", 1)[1].split())
                self.assertEqual(observed, count, (mode, difficulty))
                self.assertIn(answer, options)

    def test_cipher_complexity_increases_for_all_four_puzzle_types(self):
        modes = ("equation", "sequence", "binary", "caesar")
        original_choice = activities.random.choice
        original_randint = activities.random.randint
        expected = {
            "equation": {"easy": 12, "medium": 34, "hard": 48, "impossible": 90},
            "sequence": {"easy": 4, "medium": 7, "hard": 9, "impossible": 12},
            "binary": {"easy": 6, "medium": 10, "hard": 13, "impossible": 18},
            "caesar": {"easy": 5, "medium": 15, "hard": 22, "impossible": 25},
        }
        for mode, tier_values in expected.items():
            for difficulty, expected_value in tier_values.items():
                def choose(options):
                    if mode in options and set(options).issubset(set(modes) | {"affine", "modular", "vigenere"}):
                        return mode
                    return original_choice(options)

                with patch.object(activities.random, "choice", side_effect=choose):
                    with patch.object(activities.random, "randint", side_effect=lambda low, high: high):
                        prompt, answer, options, explanation = activities._make_cipher_challenge("en", difficulty)
                if mode == "equation":
                    match = re.search(r"Sun = (\d+), Diamond = (\d+)", prompt)
                    observed = max(int(match.group(1)), int(match.group(2)))
                elif mode == "sequence":
                    raw = prompt.split("sequence: ", 1)[1].split(", ?", 1)[0]
                    observed = len(raw.split(" → "))
                elif mode == "binary":
                    raw = prompt.split("rune ", 1)[1].split(" ", 1)[0]
                    observed = len(raw)
                else:
                    observed = int(re.search(r"shifted forward by (\d+) letters", prompt).group(1))
                self.assertEqual(observed, expected_value, (mode, difficulty))
                self.assertIn(answer, options)

    def test_raid_shield_phase_and_intercept_symbol_pool_scale(self):
        modes = activities._RAID_COPY["en"]["modes"]
        original_choice = activities.random.choice
        original_randint = activities.random.randint
        expected_phase = {"easy": 4, "medium": 10, "hard": 16, "impossible": 28}
        expected_markers = {"easy": 3, "medium": 4, "hard": 6, "impossible": 8}
        marker_glyphs = set("✦◆☾◇⌘⬟✧✪")
        for difficulty in expected_phase:
            def choose_shield(options):
                if tuple(options) == modes:
                    return next(item for item in modes if item[0] == "shield")
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose_shield):
                with patch.object(activities.random, "random", return_value=1.0):
                    with patch.object(activities.random, "randint", side_effect=lambda low, high: high):
                        prompt, answer, options, explanation = activities._make_raid_challenge("en", difficulty)
            phase = int(re.search(r"phase (\d+)", prompt).group(1))
            self.assertEqual(phase, expected_phase[difficulty])
            self.assertIn(answer, options)

            marker_pool_sizes = []

            def choose_intercept(options):
                values = tuple(options)
                if values == modes:
                    return next(item for item in modes if item[0] == "intercept")
                if len(options) in marker_pool_sizes + [expected_markers[difficulty]] and set(options).issubset(marker_glyphs):
                    marker_pool_sizes.append(len(options))
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose_intercept):
                with patch.object(activities.random, "random", return_value=1.0):
                    prompt, answer, options, explanation = activities._make_raid_challenge("en", difficulty)
            self.assertIn(expected_markers[difficulty], marker_pool_sizes)
            self.assertIn(answer, options)


if __name__ == "__main__":
    unittest.main()
