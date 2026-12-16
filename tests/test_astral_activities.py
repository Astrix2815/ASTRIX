import random
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from _loader import load

activities = load("activities")
config = load("config")
from museum.i18n import ui_text
from museum.help_i18n import help_text


class PracticeModeTests(unittest.IsolatedAsyncioTestCase):
    def test_daily_rewards_expire_without_disabling_practice(self):
        for game in activities.LABELS:
            with self.subTest(game=game):
                self.assertTrue(activities._reward_eligible({"played": [], "points": 0}, game))
                self.assertFalse(activities._reward_eligible({"played": [game], "points": 0}, game))
                self.assertFalse(activities._reward_eligible({"played": [], "points": 100}, game))
                self.assertFalse(activities._reward_eligible({"played": [], "points": 120}, game))

    async def test_practice_completion_never_calls_score_or_save_path(self):
        class FakeCog:
            async def _interaction_allowed(self, interaction):
                return True

            async def finish_activity(self, interaction, key, difficulty, reward, explanation,
                                     correct, reward_eligible, phone_mode=False, score_override=None):
                if reward_eligible:
                    raise AssertionError("Practice Mode must never enter the score path")
                embed = activities.discord.Embed(
                    description="Practice run complete — no Astral Points, Coins or resources were awarded."
                )
                embed.set_footer(text="PRACTICE MODE")
                await interaction.response.edit_message(embed=embed, view=None)

        class FakeResponse:
            def __init__(self):
                self.kwargs = None

            async def edit_message(self, **kwargs):
                self.kwargs = kwargs

        interaction = SimpleNamespace(
            user=SimpleNamespace(id=42),
            response=FakeResponse(),
        )
        view = activities.ActivityGameView(
            FakeCog(), 42, "en", "memory", "✦", ["✦", "◇", "⌘", "⚔"],
            30, "The constellation is aligned.", reward_eligible=False,
        )
        await view._choose("✦")(interaction)
        self.assertIsNotNone(interaction.response.kwargs)
        embed = interaction.response.kwargs["embed"]
        self.assertIn("no Astral Points", embed.description)
        self.assertIn("PRACTICE MODE", embed.footer.text)
        self.assertTrue(all(item.disabled for item in view.children))


class ConstellationMemoryTests(unittest.TestCase):
    def test_all_activities_are_score_only_and_daily_rewards_stay_dig_safe(self):
        self.assertEqual(activities.REWARDS, {
            "memory": 30, "cipher": 30, "expedition": 20, "raid": 20,
        })
        self.assertEqual(sum(activities.REWARDS.values()), activities.DAILY_CAP)
        self.assertEqual(activities.DAILY_CAP, 100)
        for game in activities.LABELS:
            self.assertEqual(activities._activity_coin_reward(game, True), 0)
            self.assertEqual(activities._activity_coin_reward(game, False), 0)

    def test_practice_and_score_copy_is_localized(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            with self.subTest(locale=locale):
                practice = ui_text(locale, "Practice run complete — no Astral Points, Coins or resources were awarded. Your daily reward eligibility is unchanged.")
                self.assertNotEqual(practice, "Practice run complete — no Astral Points, Coins or resources were awarded. Your daily reward eligibility is unchanged.")
                protocol = ui_text(locale, "One reward-eligible attempt per game each day. Daily cap: 100 Astral Points. No Coins, Fragments, Shards or Geode Stones are awarded. Dig remains the primary farming route. After rewards are claimed, every challenge remains playable in Practice Mode with zero rewards.")
                self.assertNotEqual(protocol, "One reward-eligible attempt per game each day. Daily cap: 100 Astral Points. No Coins, Fragments, Shards or Geode Stones are awarded. Dig remains the primary farming route. After rewards are claimed, every challenge remains playable in Practice Mode with zero rewards.")

    def test_help_explains_unlimited_reward_free_practice_in_all_core_locales(self):
        source = "Open the Astral Arcade: eight Memory mechanics, four Cipher puzzles, four Geode scanner encounters and four solo Raid encounters. One reward-eligible attempt per game daily; unlimited Practice Mode afterwards."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(help_text(locale, source, ui_text), source)

    def test_arcade_visual_identity_is_distinct_per_game(self):
        self.assertEqual(set(activities._ACTIVITY_GLYPHS), set(activities.LABELS))
        self.assertEqual(set(activities._ACTIVITY_COLORS), set(activities.LABELS))
        self.assertIn("PRACTICE MODE", activities._activity_footer("en", True))
        self.assertIn("SCORE RUN", activities._activity_footer("en", False))

    def test_each_game_has_distinct_text_art_for_score_and_practice_modes(self):
        banners = {
            key: activities._activity_banner("en", key, False)
            for key in activities.LABELS
        }
        self.assertEqual(len(set(banners.values())), len(activities.LABELS))
        for key in activities.LABELS:
            with self.subTest(game=key):
                self.assertIn("SCORE RUN", banners[key])
                practice = activities._activity_banner("en", key, True)
                self.assertIn("PRACTICE MODE", practice)
                self.assertNotEqual(practice, banners[key])

    def test_arcade_static_visual_labels_are_localized(self):
        labels = (
            "SCORE RUN", "DIG-SAFE REWARDS", "NO REWARDS",
            "HALL OF CHALLENGES", "FAIR-PLAY PROTOCOL", "ARCADE ACCESS",
            "AP TODAY", "CLEARED", "GAME CAP", "AP MAX", "AP AWARDED",
            "TURNS", "MEMORY PHASE", "ANSWER PHASE", "RECALL PHASE",
            "ONE DAILY SCORE", "PERSONAL RECORD", "ALL GAMES",
            "PRIVATE SOLO SESSION", "MISSION / CHALLENGE",
            "SCANNER / INTELLIGENCE", "SESSION STATUS",
            "SCORE RUN COMPLETE", "PRACTICE COMPLETE",
            "CORRECT", "REVIEW", "ACHIEVEMENTS", "WINS", "WIN RATE",
            "PRACTICE", "AVAILABLE", "up to", "DAILY AP BALANCE", "remaining",
            "FAIR-PLAY PROTOCOL",
            "The Museum systems are still loading. Please try again.",
            "The Museum systems are still loading.",
            "Today's reward for this game has already been claimed.",
            "One score-eligible attempt per game each day. Daily cap: 100 AP. Games award both Lifetime AP and Spendable AP. Lifetime AP is permanent leaderboard score; Spendable AP can be exchanged within weekly limits. Mini-games do not directly drop resources. Dig remains the primary farming route. Practice Mode is unlimited and gives no AP.",
            "Lifetime AP is permanent leaderboard score; Spendable AP can be exchanged within weekly limits. Mini-games do not directly drop resources; Dig remains the primary farming route.",
            "Private player record · Spendable AP has weekly exchange limits; Dig remains the primary farming route.",
            "Challenge cleared: +{awarded} AP. Daily total: {total}/{cap}.",
            "Challenge completed: +{awarded} AP. Daily total: {total}/{cap}.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            for label in labels:
                with self.subTest(locale=locale, label=label):
                    self.assertNotEqual(ui_text(locale, label), label)

    def test_each_recall_format_has_four_unique_choices_and_the_answer(self):
        modes = ("sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path")
        original_choice = random.choice
        for mode in modes:
            def choose(options, selected=mode):
                if tuple(options) == modes:
                    return selected
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                reveal, question, answer, options, explanation = (
                    activities._make_memory_challenge("en")
                )

            with self.subTest(mode=mode):
                self.assertTrue(reveal)
                self.assertTrue(question)
                self.assertTrue(explanation)
                self.assertEqual(len(options), 4)
                self.assertEqual(len(set(options)), 4)
                self.assertIn(answer, options)

    def test_nebula_path_keeps_right_arrow_as_a_direction_token(self):
        answer = "↑ · → · ↓ · ←"
        options = activities._memory_options(answer, "path", ["↑", "→", "↓", "←"])
        self.assertEqual(len(options), 4)
        self.assertEqual(len(set(options)), 4)
        self.assertIn(answer, options)
        self.assertTrue(all(" · " in option and "" not in option.split(" · ") for option in options))

    def test_symbol_sets_produce_four_unique_answers(self):
        symbols = ["✦", "◆", "☾", "✧", "●"]
        sequence = "✦ → ◆ → ☾ → ✧ → ●"
        for mode, answer in (
            ("sequence", sequence),
            ("reverse", "● → ✧ → ☾ → ◆ → ✦"),
            ("position", "☾"),
            ("count", "2"),
        ):
            options = activities._memory_options(answer, mode, symbols)
            with self.subTest(mode=mode):
                self.assertEqual(len(options), 4)
                self.assertEqual(len(set(options)), 4)
                self.assertIn(answer, options)

    def test_memory_prompts_and_help_are_localized_for_all_supported_locales(self):
        locales = ("vi", "ja", "zh-CN", "hi", "ko")
        help_source = (
            "Play eight Constellation Memory mechanics: Stellar Sequence, Astral Grid, "
            "Relic Match, Reality Shift, Echo Recall, Chrono Echo, Pattern Forge and Nebula Path. "
            "One scored attempt per game each day."
        )
        for locale in locales:
            with self.subTest(locale=locale):
                self.assertNotEqual(
                    ui_text(locale, "Constellation Memory"),
                    "Constellation Memory",
                )
                question = ui_text(
                    locale, "Which symbol appeared at position {position}?"
                )
                self.assertNotEqual(
                    question, "Which symbol appeared at position {position}?"
                )
                self.assertIn("{position}", question)
                self.assertNotEqual(
                    help_text(locale, help_source, ui_text),
                    help_source,
                )

    def test_new_mechanics_prompts_are_localized(self):
        locales = ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de")
        templates = (
            "Memorize the stellar sequence ({count} symbols): {sequence}",
            "Which numbered square was highlighted?",
            "Which symbol formed a matching pair?",
            "Which symbol disappeared in the reality shift?",
            "Watch this six-beat signal: {sequence}. Remember the symbol two beats before the final beat.",
            "Which symbol appeared two beats before the final beat?",
            "Which symbol completes the repeating pattern?",
            "Which route did the scout travel in order?",
        )
        for locale in locales:
            for template in templates:
                with self.subTest(locale=locale, template=template):
                    self.assertNotEqual(ui_text(locale, template), template)

    def test_help_locales_match_the_selectable_language_policy(self):
        from museum.help_i18n import HELP_PHRASES
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        self.assertEqual(
            set(HELP_PHRASES),
            set(SELECTABLE_LANGUAGE_CODES) - {"en"},
        )

    def test_gameplay_channel_gate_keeps_both_configured_categories(self):
        self.assertTrue(config.is_allowed_gameplay_channel(
            SimpleNamespace(category_id=1582431406850834674)
        ))
        self.assertTrue(config.is_allowed_gameplay_channel(
            SimpleNamespace(category_id=1576850144614289548)
        ))
        self.assertFalse(config.is_allowed_gameplay_channel(
            SimpleNamespace(category_id=123456789)
        ))


    def test_expedition_generates_four_unique_choices_with_one_valid_answer(self):
        for _ in range(500):
            prompt, answer, options, explanation = activities._make_expedition_challenge("en")
            self.assertTrue(prompt)
            self.assertTrue(explanation)
            self.assertIn(answer, options)
            self.assertEqual(len(options), 4)
            self.assertEqual(len(set(options)), 4)
            self.assertEqual(sum(option == answer for option in options), 1)

    def test_all_four_expedition_encounters_are_reachable(self):
        modes = ("hazard_scan", "resonance", "echo_map", "relic_trace")
        original_choice = random.choice
        for mode in modes:
            def choose(options, selected=mode):
                if tuple(options) == modes:
                    return selected
                return original_choice(options)

            with patch.object(activities.random, "choice", side_effect=choose):
                prompt, answer, options, explanation = activities._make_expedition_challenge("en")
            with self.subTest(mode=mode):
                self.assertTrue(prompt)
                self.assertTrue(explanation)
                self.assertIn(answer, options)
                self.assertEqual(len(options), 4)
                self.assertEqual(len(set(options)), 4)

    def test_expedition_scanner_copy_is_localized_for_supported_locales(self):
        locales = ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de")
        templates = (
            "Your geode scanner reports four sectors: {scan}. Which sector is safe to enter?",
            "The {sector} sector has a stable reading and is the safe route.",
            "The geode core resonates at frequency {target}. Scanner readings — {scan}. Which sector matches the core?",
            "The {sector} sector matches the core frequency of {target}.",
            "A scout beacon sends the code '{signal}'. The field journal says the correct trail is marked by {clue}. Which sector should you follow?",
            "The {sector} beacon carries the matching trail marker: {clue}.",
            "The relic's signature is a repeated symbol. Trace readings — {scan}. Which sector contains the matching signature?",
            "The {sector} trace contains the repeated relic signature ({symbol}).",
        )
        for locale in locales:
            for template in templates:
                with self.subTest(locale=locale, template=template):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    for placeholder in ("{scan}", "{sector}", "{target}", "{signal}", "{clue}", "{symbol}"):
                        if placeholder in template:
                            self.assertIn(placeholder, translated)

    def test_expedition_help_is_localized_for_every_selectable_locale(self):
        source = "Play eight Constellation Memory mechanics, four Astral Cipher formats and four Geode Expedition scanner encounters. One scored attempt per game each day."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(help_text(locale, source, ui_text), source)


    def test_raid_reward_keeps_total_daily_ceiling_at_one_hundred(self):
        self.assertEqual(activities.REWARDS["raid"], 20)
        self.assertEqual(sum(activities.REWARDS.values()), activities.DAILY_CAP)
        self.assertEqual(activities.DAILY_CAP, 100)
        self.assertEqual(activities._activity_coin_reward("raid", True), 0)
        self.assertEqual(activities._activity_coin_reward("raid", False), 0)

    def test_raid_name_is_localized_in_the_activities_hub(self):
        expected = {"vi": "Đột Kích Tinh Tú", "ja": "星界レイド", "zh-CN": "星界突袭", "hi": "एस्ट्रल रेड", "ko": "성계 레이드"}
        for locale, label in expected.items():
            with self.subTest(locale=locale):
                self.assertEqual(activities._activity_label(locale, "raid"), label)

    def test_raid_generates_four_unique_choices_and_one_answer(self):
        for locale in ("en", "vi", "ja", "zh-CN", "hi", "ko"):
            for _ in range(100):
                prompt, answer, options, explanation = activities._make_raid_challenge(locale)
                with self.subTest(locale=locale):
                    self.assertTrue(prompt)
                    self.assertTrue(explanation)
                    self.assertIn(answer, options)
                    self.assertEqual(len(options), 4)
                    self.assertEqual(len(set(options)), 4)
                    self.assertEqual(sum(option == answer for option in options), 1)

    def test_all_four_raid_encounters_are_reachable(self):
        original_choice = random.choice
        modes = activities._RAID_COPY["en"]["modes"]
        for selected in modes:
            def choose(options, target=selected):
                if options is modes:
                    return target
                return original_choice(options)
            with patch.object(activities.random, "choice", side_effect=choose):
                prompt, answer, options, explanation = activities._make_raid_challenge("en")
            with self.subTest(mode=selected[0]):
                self.assertTrue(prompt)
                self.assertTrue(explanation)
                self.assertIn(answer, options)
                self.assertEqual(len(options), 4)
                self.assertEqual(len(set(options)), 4)

    def test_raid_help_is_localized_for_every_selectable_locale(self):
        source = "Play eight Constellation Memory mechanics, four Astral Cipher formats, four Geode Expedition scanner encounters and four Astral Raid tactical encounters. One scored attempt per game each day."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(help_text(locale, source, ui_text), source)



    def test_memory_grid_has_exactly_one_valid_target(self):
        modes = ("sequence", "grid", "match", "shift", "echo", "nback", "pattern", "path")
        original_choice = random.choice
        def choose(options):
            if tuple(options) == modes:
                return "grid"
            return original_choice(options)
        with patch.object(activities.random, "choice", side_effect=choose):
            reveal, question, answer, options, explanation = activities._make_memory_challenge("en")
        self.assertEqual(reveal.count("🟪"), 1)
        self.assertIn(answer, options)
        self.assertEqual(len(set(options)), 4)

    def test_echo_map_exposes_all_sector_clues_so_it_is_solvable(self):
        original_choice = random.choice
        modes = ("hazard_scan", "resonance", "echo_map", "relic_trace")
        def choose(options):
            if tuple(options) == modes:
                return "echo_map"
            return original_choice(options)
        with patch.object(activities.random, "choice", side_effect=choose):
            prompt, answer, options, explanation = activities._make_expedition_challenge("en")
        self.assertIn("North:", prompt)
        self.assertIn("East:", prompt)
        self.assertIn("South:", prompt)
        self.assertIn("West:", prompt)
        self.assertIn(answer, options)

    def test_cipher_difficulty_variants_keep_valid_answers(self):
        for _ in range(300):
            prompt, answer, options, explanation = activities._make_cipher_challenge("en")
            self.assertTrue(prompt and explanation)
            self.assertIn(answer, options)
            self.assertEqual(len(options), 4)
            self.assertEqual(len(set(options)), 4)

if __name__ == "__main__":
    unittest.main()



class ProgressionAndExchangeTests(unittest.IsolatedAsyncioTestCase):
    class _Lock:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    class _Game:
        def __init__(self, player=None):
            self.data = {"42": player or {}}
            self.saved = False

        def _user_lock(self, _uid):
            return ProgressionAndExchangeTests._Lock()

        def _load_saves(self):
            return self.data

        def _get_player(self, uid, data):
            return data.setdefault(str(uid), {})

        async def _save_data(self, data):
            self.saved = True

    async def test_arcade_result_tracks_lifetime_and_spendable_ap_separately(self):
        game = self._Game()
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: game))
        result = await cog.record_result(42, "memory", 30, True)
        player = game.data["42"]
        self.assertIn("+30 AP", result)
        self.assertIn("Spendable AP can be exchanged within weekly limits", result)
        self.assertNotIn("leaderboard score only", result)
        self.assertEqual(result.awarded, 30)
        duplicate = await cog.record_result(42, "memory", 30, True)
        self.assertEqual(duplicate.awarded, 0)
        self.assertFalse(duplicate.recorded)
        self.assertEqual(player["astral_activity_points"], 30)
        self.assertEqual(player["astral_activity_spendable_ap"], 30)
        self.assertEqual(player["arcade_game_stats"]["memory"]["wins"], 1)
        self.assertIn("arcade_memory_first", player["achievements"])
        self.assertTrue(game.saved)

    async def test_arcade_result_reports_daily_cap_truncation(self):
        player = {
            "astral_activities": {
                "date": activities._today(), "played": [], "points": 99, "wins": 0,
            }
        }
        game = self._Game(player)
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: game))
        result = await cog.record_result(42, "memory", 30, True)
        self.assertEqual(result.awarded, 1)
        self.assertEqual(result.total, 100)
        self.assertEqual(player["astral_activities"]["points"], 100)

    async def test_ap_exchange_uses_spendable_wallet_and_weekly_resource_cap(self):
        player = {"astral_activity_points": 900, "astral_activity_spendable_ap": 300}
        game = self._Game(player)
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: game))

        class FakeContext:
            author = SimpleNamespace(id=42)

            def __init__(self):
                self.messages = []

            async def send(self, message):
                self.messages.append(message)

        ctx = FakeContext()
        await cog.activities_exchange.callback(cog, ctx, "coins", 30)
        self.assertEqual(player["astral_activity_points"], 900)
        self.assertEqual(player["astral_activity_spendable_ap"], 0)
        self.assertEqual(player["coins"], 3000)
        self.assertEqual(player["astral_activity_exchange_week"]["coins"], 3000)
        self.assertTrue(game.saved)
        await cog.activities_exchange.callback(cog, ctx, "coins", 1)
        self.assertEqual(player["astral_activity_spendable_ap"], 0)
        self.assertIn("Weekly coins exchange cap reached", ctx.messages[-1])

    def test_progression_roles_have_distinct_colors_and_ascending_thresholds(self):
        tiers = activities.AstralActivities._PROGRESSION_ROLE_TIERS
        self.assertEqual([tier[0] for tier in tiers], sorted(tier[0] for tier in tiers))
        self.assertEqual(len({tier[1] for tier in tiers}), len(tiers))
        self.assertEqual(len({tier[2] for tier in tiers}), len(tiers))



    async def test_role_sync_replaces_only_lower_progression_roles(self):
        class FakeRole:
            def __init__(self, role_id, name, position, colour=0):
                self.id, self.name, self.position = role_id, name, position
                self.colour = SimpleNamespace(value=colour)

            def __ge__(self, other):
                return self.position >= other.position

            async def edit(self, colour=None, reason=None):
                if colour is not None:
                    self.colour = colour

        class FakeGuild:
            def __init__(self, roles, bot_member):
                self.roles = roles
                self.me = bot_member
                self._next_role_id = 100

            async def create_role(self, name, colour, reason=None):
                role = FakeRole(self._next_role_id, name, 0, colour.value)
                self._next_role_id += 1
                self.roles.append(role)
                return role

            async def edit_role_positions(self, positions, reason=None):
                for role, position in positions.items():
                    role.position = position

        class FakeMember:
            def __init__(self, guild, roles):
                self.guild, self.roles, self.id = guild, roles, 42

            async def add_roles(self, *roles, reason=None):
                for role in roles:
                    if role not in self.roles:
                        self.roles.append(role)

            async def remove_roles(self, *roles, reason=None):
                self.roles = [role for role in self.roles if role not in roles]

        bot_top = FakeRole(99, "ASTRIX Bot", 20)
        low = FakeRole(1, "ASTRIX • Lv.05 — Wayfinder", 1)
        mid = FakeRole(2, "ASTRIX • Lv.10 — Explorer", 2)
        target = FakeRole(3, "ASTRIX • Lv.20 — Pathfinder", 3)
        achievement = FakeRole(4, "Arcade Champion", 4)
        event = FakeRole(5, "Event Participant", 5)
        guild = FakeGuild([low, mid, target, achievement, event], SimpleNamespace(
            guild_permissions=SimpleNamespace(manage_roles=True), top_role=bot_top
        ))
        member = FakeMember(guild, [low, mid, achievement, event])
        lower_member = FakeMember(guild, [])
        fake_game = SimpleNamespace()
        cog = activities.AstralActivities(SimpleNamespace(get_cog=lambda _name: fake_game))

        with patch.object(activities.discord, "Member", FakeMember):
            await cog._sync_progression_role(member, player={"museum_lv": 20})
            # A lower-level member joining later must not move Lv.05 above
            # the Lv.10/Lv.20 roles already earned by another member.
            await cog._sync_progression_role(lower_member, player={"museum_lv": 5})

        self.assertEqual(len([r for r in guild.roles if r.name in {t[1] for t in cog._PROGRESSION_ROLE_TIERS}]), 7)
        self.assertEqual(
            [next(r for r in guild.roles if r.name == name).colour.value for _, name, _ in cog._PROGRESSION_ROLE_TIERS],
            [colour for _, _, colour in cog._PROGRESSION_ROLE_TIERS],
        )
        self.assertIn(target, member.roles)
        self.assertNotIn(low, member.roles)
        self.assertNotIn(mid, member.roles)
        self.assertIn(achievement, member.roles)
        self.assertIn(event, member.roles)
        self.assertIn(low, lower_member.roles)
        self.assertLess(low.position, mid.position)
        self.assertLess(mid.position, target.position)

    def test_existing_member_reconciliation_and_owner_recovery_are_registered(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "museum" / "activities.py").read_text(encoding="utf-8")
        self.assertIn("async def on_ready(self):", source)
        self.assertIn("async def on_member_join(self, member):", source)
        self.assertIn('name="progression_sync"', source)
        self.assertIn("guild.chunk(cache=True)", source)


    def test_ap_wallet_and_exchange_copy_is_localized_for_all_selectable_locales(self):
        templates = (
            "SPENDABLE AP",
            "LIFETIME AP",
            "Astral Arcade lifetime AP",
            "Spendable Astral Points",
            "Choose coins, shards, or rough.",
            "Weekly {resource} exchange cap reached ({cap}).",
            "Not enough spendable AP: need {cost}, have {balance}. Lifetime AP is leaderboard-only.",
            "Exchanged {cost} AP for {reward} {resource}. Spendable AP: {balance}. Weekly cap used: {used}/{cap}.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            for template in templates:
                with self.subTest(locale=locale, template=template):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    for placeholder in ("{resource}", "{cap}", "{cost}", "{balance}", "{reward}", "{used}"):
                        if placeholder in template:
                            self.assertIn(placeholder, translated)



class DifficultyModeTests(unittest.TestCase):
    def test_difficulty_rewards_respect_each_game_cap(self):
        expected = {
            "memory": (15, 23, 30),
            "cipher": (15, 23, 30),
            "expedition": (10, 15, 20),
            "raid": (10, 15, 20),
        }
        for game, values in expected.items():
            with self.subTest(game=game):
                actual = tuple(
                    activities._difficulty_reward(game, difficulty)
                    for difficulty in ("easy", "medium", "hard")
                )
                self.assertEqual(actual, values)
                self.assertLessEqual(actual[-1], activities.REWARDS[game])

    def test_difficulty_choice_pressure_is_three_four_or_five(self):
        for difficulty, count in (("easy", 3), ("medium", 4), ("hard", 5)):
            with self.subTest(difficulty=difficulty):
                choices = activities._difficulty_options(
                    "CORRECT", ["CORRECT", "WRONG A", "WRONG B", "WRONG C"],
                    difficulty, "en",
                )
                self.assertEqual(len(choices), count)
                self.assertEqual(len(set(choices)), count)
                self.assertIn("CORRECT", choices)

    def test_all_four_generators_keep_a_valid_answer_at_each_difficulty(self):
        for difficulty in ("easy", "medium", "hard"):
            for _ in range(12):
                with self.subTest(difficulty=difficulty):
                    reveal, question, answer, options, explanation = activities._make_memory_challenge("en", difficulty)
                    self.assertIn(answer, options)
                    prompt, answer, options, explanation = activities._make_cipher_challenge("en", difficulty)
                    self.assertIn(answer, options)
                    prompt, answer, options, explanation = activities._make_expedition_challenge("en", difficulty)
                    self.assertIn(answer, options)
                    prompt, answer, options, explanation = activities._make_raid_challenge("en", difficulty)
                    self.assertIn(answer, options)

    def test_difficulty_labels_cover_every_selectable_language(self):
        for locale in ("en", "vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            with self.subTest(locale=locale):
                labels = [activities._difficulty_name(locale, tier) for tier in ("easy", "medium", "hard")]
                self.assertEqual(len(set(labels)), 3)
                self.assertTrue(all(labels))

    def test_stitch_activity_renderer_preserves_memory_grid_rows(self):
        from PIL import Image, ImageDraw, ImageFont
        from museum.stitch_renderers import _wrap_preserving_lines
        draw = ImageDraw.Draw(Image.new("RGB", (360, 160)))
        rows = _wrap_preserving_lines(
            draw, "A1  A2  A3\nB1  B2  B3\nC1  C2  C3",
            ImageFont.load_default(), 320, 6,
        )
        self.assertEqual(rows, ["A1  A2  A3", "B1  B2  B3", "C1  C2  C3"])

    def test_stitch_activity_renderer_has_pc_and_phone_layouts(self):
        from museum.stitch_renderers import render_activity_banner
        desktop = render_activity_banner(
            "memory", "HARD", "SCORE RUN", "Constellation Memory",
            "Observation phase", "✦ ◇ ⌘", "Pattern recall", phone_mode=False,
        )
        phone = render_activity_banner(
            "memory", "HARD", "SCORE RUN", "Constellation Memory",
            "Observation phase", "✦ ◇ ⌘", "Pattern recall", phone_mode=True,
        )
        self.assertEqual(desktop.size, (1200, 770))
        self.assertEqual(phone.size, (720, 1080))


class ArcadeInteractionFlowTests(unittest.IsolatedAsyncioTestCase):
    def test_private_arcade_guidance_is_localized_for_all_supported_locales(self):
        source = "For a private Arcade session, use /activities. Prefix commands cannot open private Discord screens."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            with self.subTest(locale=locale):
                self.assertNotEqual(ui_text(locale, source), source)

    def test_cipher_modal_rechecks_gameplay_category(self):
        self.assertIn("_interaction_allowed", activities.ActivityCipherModal.on_submit.__code__.co_names)

    def test_cipher_uses_private_text_entry_control(self):
        view = activities.ActivityCipherView(
            object(), 123, "en", "NOVA", 30, "The decoded transmission is NOVA.",
            True, "hard", phone_mode=True,
        )
        self.assertEqual(len(view.children), 2)
        self.assertIn("Decode", view.children[0].label)
        self.assertIn("Hub", view.children[1].label)
        self.assertTrue(view.phone_mode)
        self.assertEqual(view.answer, "NOVA")

    def test_raid_is_a_three_turn_solo_encounter(self):
        encounters = [
            {
                "prompt": prompt,
                "answer": answer,
                "options": options,
                "explanation": explanation,
            }
            for prompt, answer, options, explanation in (
                activities._make_raid_challenge("en", "hard") for _ in range(3)
            )
        ]
        view = activities.ActivityRaidView(
            object(), 123, "en", encounters, 20, True, "hard", phone_mode=False
        )
        self.assertEqual(len(view.encounters), 3)
        self.assertEqual(view.round_index, 0)
        self.assertEqual(len(view.children), 5)
        self.assertEqual(view.encounters[0]["answer"] in view.encounters[0]["options"], True)

    async def test_slash_category_gate_denial_is_ephemeral(self):
        class FakeGame:
            def _load_saves(self):
                return {"42": {"language": "en"}}

            def _get_player(self, uid, data):
                return data[str(uid)]

        class FakeBot:
            def get_cog(self, _name):
                return FakeGame()

        class FakeContext:
            author = SimpleNamespace(id=42)
            command = SimpleNamespace(qualified_name="activities")
            channel = SimpleNamespace(category_id=0)
            interaction = object()

            def __init__(self):
                self.calls = []

            async def send(self, *args, **kwargs):
                self.calls.append((args, kwargs))

        bot = FakeBot()
        cog = activities.AstralActivities(bot)
        ctx = FakeContext()
        self.assertFalse(await cog.cog_check(ctx))
        self.assertTrue(ctx.calls[-1][1].get("ephemeral"))

    async def test_owner_activity_admin_bypasses_player_category_gate(self):
        class FakeBot:
            async def is_owner(self, user):
                return user.id == 123

        bot = FakeBot()
        cog = activities.AstralActivities(bot)
        ctx = SimpleNamespace(
            command=SimpleNamespace(qualified_name="activities admin player"),
            author=SimpleNamespace(id=123),
            channel=SimpleNamespace(category_id=0),
            bot=bot,
        )
        self.assertTrue(await cog.cog_check(ctx))

    def test_raid_copy_never_implies_a_squad_or_team(self):
        for locale, copy in activities._RAID_COPY.items():
            prompt = copy["modes"][0][1]
            with self.subTest(locale=locale):
                self.assertNotIn("squad", prompt.casefold())
                self.assertNotIn("小队", prompt)
                self.assertNotIn("दस्ते", prompt)
                self.assertNotIn("Đội", prompt)

    def test_owner_diagnostic_commands_are_registered(self):
        root = next(
            command for command in activities.AstralActivities.__cog_commands__
            if command.name == "activities"
        )
        admin = root.get_command("admin")
        self.assertIsNotNone(admin)
        self.assertIsNotNone(admin.get_command("player"))
        self.assertIsNotNone(admin.get_command("reset"))
        self.assertIsNotNone(admin.get_command("preview"))
