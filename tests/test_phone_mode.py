import unittest
import re
from unittest.mock import patch

import discord

from museum import abilities, pity
from museum.phone_mode import (
    PhoneTextPager, build_phone_overview_embed,
    build_phone_overview_content, is_phone_mode, set_phone_mode,
    get_saved_phone_mode,
)
from museum.config import DAILY_QUESTS, PULL_CONFIG
from museum.i18n import ui_text


class PhoneOverviewTests(unittest.TestCase):
    def test_overview_uses_text_labels_for_status_and_rarity_context(self):
        embed = build_phone_overview_embed(
            display_name="Tester",
            player={
                "coins": 1200,
                "astral_shards": 4,
                "stones": {"rough": 1, "astral": 2, "primordial": 0},
                "completed": ["Silver Wolf Lv.999"],
                "fragments": {"Acheron": 2},
                "team": ["Silver Wolf Lv.999"],
                "museum_lv": 2,
                "dig_lv": 3,
                "streak": 5,
                "daily_quests": {
                    "progress": {"claim_expedition": 1},
                    "claimed": [],
                },
            },
            total_entries=100,
            daily_quests=DAILY_QUESTS,
        )
        rendered = " ".join([embed.title, embed.description] + [
            f"{field.name} {field.value}" for field in embed.fields
        ])
        self.assertIn("Coins: 1,200", rendered)
        self.assertIn("Silver Wolf Lv.999", rendered)
        self.assertIn("In progress", rendered)
        self.assertIn("color alone", embed.description)

    def test_plain_text_overview_is_linear_and_phone_friendly(self):
        content = build_phone_overview_content(
            display_name="Tester",
            player={
                "phone_mode": True,
                "coins": 2500,
                "astral_shards": 7,
                "completed": ["Acheron"],
                "fragments": {"Robin": 2},
                "team": ["Acheron"],
                "museum_lv": 4,
                "dig_lv": 2,
                "streak": 3,
                "equipped_title": "Astral Curator",
            },
            total_entries=100,
            daily_quests=DAILY_QUESTS,
        )
        self.assertIn("Resources.", content)
        self.assertIn("Coins: 2,500", content)
        self.assertIn("Collection.", content)
        self.assertIn("Acheron", content)
        self.assertIn("Active Team.", content)
        self.assertLessEqual(len(content), 2000)



class PhonePagerTests(unittest.TestCase):
    def test_navigation_labels_are_translated_in_all_supported_locales(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(ui_text(locale, "Previous page"), "Previous page")
                self.assertNotEqual(ui_text(locale, "Next page"), "Next page")
                self.assertNotEqual(ui_text(locale, "Game:"), "Game:")
                self.assertNotEqual(ui_text(locale, "Status:"), "Status:")
                self.assertNotEqual(ui_text(locale, "Entry 4"), "Entry 4")
                self.assertNotEqual(ui_text(locale, "Page 2 of 5"), "Page 2 of 5")
                self.assertNotEqual(
                    ui_text(locale, "Showing 9-16/40"),
                    "Showing 9-16/40",
                )

    def test_phone_pager_state_callbacks_are_single_flight(self):
        from museum.phone_mode import PhoneTextPager

        for callback_name in ("previous_page", "next_page", "toggle_details"):
            with self.subTest(callback=callback_name):
                callback = getattr(PhoneTextPager, callback_name)
                self.assertTrue(hasattr(callback, "__wrapped__"))


    def test_default_phone_page_size_is_compact(self):
        pager = PhoneTextPager(
            requester_id=123,
            title="Phone catalogue",
            description="Short mobile pages.",
            entries=[f"Entry {index}" for index in range(1, 13)],
        )
        self.assertEqual(pager.per_page, 5)
        self.assertEqual(pager.total_pages, 3)
        self.assertEqual({item.label for item in pager.children} & {"Previous", "Next"}, {"Previous", "Next"})

    def test_long_lists_are_paginated_without_truncating_the_catalogue(self):
        entries = [f"Entry {index} — Game: HSR — Rarity: Mythic — Status: Locked" for index in range(1, 20)]
        pager = PhoneTextPager(
            requester_id=123,
            title="Phone catalogue",
            description="Compact phone entries.",
            entries=entries,
            per_page=8,
        )
        self.assertEqual(pager.total_pages, 3)
        first_page = pager.build_embed()
        first_text = " ".join(field.value for field in first_page.fields)
        self.assertIn("Entry 1", first_text)
        self.assertIn("Entry 8", first_text)
        self.assertNotIn("Entry 9", first_text)
        self.assertLessEqual(max(len(field.value) for field in first_page.fields), 1024)
        pager.page = 1
        second_page = pager.build_embed()
        second_text = " ".join(field.value for field in second_page.fields)
        self.assertIn("Entry 9", second_text)
        self.assertIn("Entry 16", second_text)
        self.assertIn("Page 2 of 3", second_page.footer.text)

    def test_plain_text_pager_exposes_all_pages_without_exceeding_discord_limit(self):
        entries = [f"Entry {index} — " + ("Readable details. " * 24) for index in range(1, 19)]
        pager = PhoneTextPager(
            requester_id=123,
            title="Phone catalogue",
            description="Long text entries must remain reachable without overflowing a Discord message.",
            entries=entries,
            per_page=8,
        )
        rendered = []
        for page in range(pager.total_pages):
            pager.page = page
            content = pager.build_content()
            self.assertLessEqual(len(content), 2000)
            rendered.append(content)
        combined = "\\n".join(rendered)
        for index in range(1, 19):
            self.assertIn(f"Entry {index}:", combined)
        labels = {item.label for item in pager.children}
        self.assertTrue({"Previous", "Next"}.issubset(labels))
        self.assertFalse({"First page", "Last page"}.intersection(labels))

    def test_long_header_and_oversized_entry_are_split_without_losing_tail(self):
        long_entry = "START-CONTENT " + ("accessible details " * 180) + "TAIL-CONTENT"
        pager = PhoneTextPager(
            requester_id=123,
            title="Phone catalogue " * 8,
            description="Long description. " * 35,
            entries=[long_entry],
            per_page=8,
        )
        rendered = []
        for page in range(pager.total_pages):
            pager.page = page
            content = pager.build_content()
            self.assertLessEqual(len(content), 2000)
            rendered.append(content)
        combined = "\\n".join(rendered)
        self.assertIn("START-CONTENT", combined)
        self.assertIn("TAIL-CONTENT", combined)
        self.assertIn("Continued:", combined)

    def test_compact_leaderboard_keeps_rank_and_clickable_member_mention(self):
        pager = PhoneTextPager(
            requester_id=123,
            title="Leaderboard",
            description="Top curators.",
            entries=["#1 <@456789> — 120 relics — 5,000 Coins"],
        )
        compact = pager._display_entry(pager.entries[0])
        self.assertIn("#1 <@456789>", compact)
        self.assertNotIn("120 relics", compact)

    def test_compact_quest_summary_keeps_claim_status_visible(self):
        pager = PhoneTextPager(
            requester_id=123,
            title="Daily quests",
            description="Quest progress.",
            entries=["Excavate · Ready to claim — Complete two digs — Reward: 500 Coins"],
        )
        compact = pager._display_entry(pager.entries[0])
        self.assertIn("Excavate · Ready to claim", compact)
        self.assertNotIn("Complete two digs", compact)


    def test_phone_pager_search_filters_and_can_be_cleared(self):
        pager = PhoneTextPager(
            requester_id=123,
            title="Phone catalogue",
            description="Searchable entries.",
            entries=["Acheron — HSR — Mythic", "Jane Doe — ZZZ — Epic", "Kafka — HSR — Legendary"],
        )
        self.assertFalse(pager.show_details)
        pager.apply_search("hsr")
        self.assertEqual(pager.entries, ["Acheron — HSR — Mythic", "Kafka — HSR — Legendary"])
        self.assertEqual(pager.page, 0)
        self.assertIn("Showing results for", pager.build_content())
        pager.apply_search("")
        self.assertEqual(len(pager.entries), 3)

    def test_empty_phone_list_has_an_explicit_empty_state(self):
        pager = PhoneTextPager(
            requester_id=123,
            title="Accessible inventory",
            description="Your items.",
            entries=[],
            empty_message="Your inventory is empty.",
        )
        embed = pager.build_embed()
        self.assertIn("Your inventory is empty.", embed.fields[0].value)
        self.assertEqual(pager.total_pages, 1)


class PullOddsTests(unittest.TestCase):
    def test_base_tier_probabilities_are_normalized(self):
        weights = PULL_CONFIG["coins"]["tier_weights"]
        odds = pity.adjusted_tier_probabilities(weights, 1.0)
        self.assertAlmostEqual(sum(odds.values()), 1.0)
        self.assertAlmostEqual(odds["Mythic"], 0.01)

    def test_luck_changes_weights_not_percentage_points(self):
        weights = PULL_CONFIG["coins"]["tier_weights"]
        base = pity.adjusted_tier_probabilities(weights, 1.0)
        boosted = pity.adjusted_tier_probabilities(weights, 1.5)
        self.assertGreater(boosted["Mythic"], base["Mythic"])
        self.assertLess(boosted["Common"], base["Common"])
        self.assertAlmostEqual(sum(boosted.values()), 1.0)

    def test_currency_does_not_create_separate_pity_counters(self):
        player = {"pity_tiers": {"Epic": 4, "Legendary": 12, "Mythic": 70}}
        caps = pity.clean_caps(PULL_CONFIG["coins"]["pity_caps"])
        counters = pity.read_counters(player, caps)
        floor = pity.step(counters, caps)
        self.assertEqual(floor, "Common")
        pity.write_counters(player, counters)
        # The same player field is what either currency reads; no currency key exists.
        self.assertEqual(player["pity_tiers"]["Epic"], 5)
        self.assertNotIn("pity_coins", player)
        self.assertNotIn("pity_shards", player)


class TeamBuffCapTests(unittest.TestCase):
    def test_character_team_layer_is_capped_without_amplifying_weapon_layer(self):
        fake_ability = {
            "name": "Test Ability",
            "type": "Support",
            "desc": "test",
            "buff": {
                "coin_mult": 0.50,
                "luck_mult": 0.50,
                "synergy_flat": 0.50,
                "extra_drop": 2,
                "team_amp": 0.50,
            },
        }
        fake_loadout = {
            "buff": {
                "coin_mult": 0.08,
                "luck_mult": 0.06,
                "synergy_flat": 0.05,
                "extra_drop": 0,
            },
            "archaeology_buff": {
                "coin_mult": 0.0,
                "luck_mult": 0.0,
                "synergy_flat": 0.0,
                "extra_drop": 0,
                "geode_chance": 0.0,
                "bonus_fragment_chance": 0.0,
            },
        }
        with (
            patch.object(abilities, "get_character_ability", return_value=fake_ability),
            patch.object(abilities, "evaluate_slot_loadout", return_value=fake_loadout),
            patch.object(abilities, "get_active_pair_synergies", return_value=[]),
            patch.object(abilities, "get_active_cross_game_bonds", return_value=[]),
        ):
            result = abilities.compute_team_loadout_buffs(
                ["one", "two", "three", "four"],
                {"one": "Weapon", "two": "Weapon", "three": "Weapon", "four": "Weapon"},
            )
        self.assertEqual(result["team_amp"], 0.35)
        self.assertEqual(result["character_bonus"]["coin_mult"], 0.60)
        self.assertEqual(result["character_bonus"]["luck_mult"], 0.60)
        self.assertEqual(result["character_bonus"]["synergy_flat"], 0.50)
        self.assertEqual(result["character_bonus"]["extra_drop"], 3)
        self.assertAlmostEqual(result["loadout_bonus"]["coin_mult"], 0.32)
        self.assertAlmostEqual(result["loadout_bonus"]["luck_mult"], 0.24)
        self.assertAlmostEqual(result["coin_mult"], 0.92)


class DailyQuestBalanceTests(unittest.TestCase):
    def test_daily_pull_quest_is_accessible_to_new_players(self):
        quest = next(q for q in DAILY_QUESTS if q["id"] == "astral_pulls")
        self.assertEqual(quest["target"], 1)
        self.assertIn("1 Supply Crate pull", quest["desc"])

    def test_excavation_quest_target_matches_claim_and_geode_progress_events(self):
        quest = next(q for q in DAILY_QUESTS if q["id"] == "dig_or_geode")
        self.assertEqual(quest["target"], 2)
        self.assertIn("2", quest["desc"])


class ComponentContextRegressionTests(unittest.TestCase):
    def test_component_callbacks_do_not_build_command_contexts(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "views.py").read_text(encoding="utf-8")
        self.assertNotIn(
            "commands.Context.from_interaction(interaction)",
            source,
            "Discord component interactions have no application-command payload.",
        )


class InteractiveViewMessageTests(unittest.TestCase):
    def test_localized_sender_attaches_sent_message_to_interactive_view(self):
        from pathlib import Path
        import ast

        root = Path(__file__).resolve().parents[1]
        tree = ast.parse((root / "museum" / "cog.py").read_text(encoding="utf-8"))
        method = next(
            node for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "_send_localized"
        )
        assignments = [
            node for node in ast.walk(method)
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Attribute)
                and target.attr == "message"
                and isinstance(target.value, ast.Name)
                and target.value.id == "view"
                for target in node.targets
            )
        ]
        self.assertTrue(assignments, "Interactive views must retain their sent message for timeout cleanup.")


class PhoneInteractionAcknowledgementTests(unittest.TestCase):
    def test_phone_callbacks_defer_before_building_or_saving(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "phone_mode.py").read_text(encoding="utf-8")
        pager = source.split("class PhoneTextPager", 1)[1].split(
            "def build_phone_overview_embed", 1
        )[0]
        overview = source.split("class PhoneOverviewView", 1)[1]
        for method in ("previous_page", "next_page", "toggle_details"):
            body = pager.split(f"async def {method}", 1)[1].split("\n    @discord.ui.button", 1)[0]
            with self.subTest(method=method):
                self.assertIn("await defer_interaction(interaction)", body)
                self.assertIn("await interaction.edit_original_response", body)
        for method, expensive_call in (
            ("toggle_details", "self.build_embed()"),
            ("open_visual_hub", "self.cog._load_player_snapshot"),
            ("toggle_mode", "await self.cog._save_data(data)"),
        ):
            body = overview.split(f"async def {method}", 1)[1]
            body = body.split("\n    @discord.ui.button", 1)[0] if "\n    @discord.ui.button" in body else body
            with self.subTest(method=method):
                self.assertIn("await defer_interaction(interaction)", body)
                self.assertLess(body.index("await defer_interaction(interaction)"), body.index(expensive_call))


class PhoneModeNavigationTests(unittest.TestCase):
    def test_phone_off_command_opens_visual_hub_without_second_command(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "cog.py").read_text(encoding="utf-8")
        command = source.split("async def phone_cmd", 1)[1].split(
            "@commands.hybrid_command", 1
        )[0]
        self.assertIn("await ctx.defer()", command)
        self.assertIn('disable_modes = {"off", "disable", "visual"}', command)
        self.assertIn("set_phone_mode(player, selected in enable_modes)", command)
        self.assertIn("if selected in disable_modes:", command)
        self.assertIn("self, ctx.author.id, ctx.author.display_name,", command)
        self.assertIn("language=language", command)
        self.assertIn("embed=hub.build_home_embed(player), view=hub", command)


    def test_disabling_phone_mode_returns_to_visual_hub_immediately(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "phone_mode.py").read_text(encoding="utf-8")
        overview = source.split("class PhoneOverviewView", 1)[1]
        toggle = overview.split("async def toggle_mode", 1)[1]
        self.assertIn("if not is_phone_mode(self.player):", toggle)
        self.assertIn("from museum.views import MuseumHubView", toggle)
        self.assertIn("hub.build_home_embed(self.player)", toggle)
        self.assertIn("view=hub", toggle)


class PhoneViewTimeoutTests(unittest.TestCase):
    def test_phone_and_build_views_disable_controls_after_timeout(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        checks = {
            root / "museum" / "phone_mode.py": ("PhoneTextPager", "PhoneOverviewView"),
            root / "museum" / "build_view.py": ("BuildGuideView", "BuildCharacterPickerView"),
        }
        for path, class_names in checks.items():
            source = path.read_text(encoding="utf-8")
            for class_name in class_names:
                with self.subTest(file=path.name, view=class_name):
                    match = re.search(
                        rf"^class\s+{class_name}\([^\n]+\):([\s\S]*?)(?=^class\s+|\Z)",
                        source,
                        re.MULTILINE,
                    )
                    self.assertIsNotNone(match, f"Missing view {class_name}")
                    self.assertRegex(match.group(1), r"async def on_timeout\(")
                    helper_name = "_disable_phone_view_on_timeout" if path.name == "phone_mode.py" else "_disable_build_view_on_timeout"
                    self.assertIn(f"await {helper_name}(self)", match.group(1))
                    self.assertIn("disable_view(view)", source)
                    if class_name == "BuildGuideView":
                        self.assertIn("await message.edit(view=view)", source)
                    if class_name == "BuildCharacterPickerView":
                        self.assertIn("disable_view(view)", source)

class PhoneCommandAcknowledgementCoverageTests(unittest.TestCase):
    def test_slow_hybrid_commands_defer_before_blocking_work(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "cog.py").read_text(encoding="utf-8")
        commands = {
            "cooldowns_cmd": "await asyncio.to_thread(self._load_saves)",
            "profile_cmd": "await asyncio.to_thread(self._sync_character_registry)",
            "quest_cmd": "self._user_lock(ctx.author.id)",
            "menu_cmd": "await asyncio.to_thread(self._sync_character_registry)",
            "inv_cmd": "await asyncio.to_thread(self._sync_character_registry)",
            "pull_cmd": "await asyncio.to_thread(self._sync_character_registry)",
            "geode_cmd": "self._user_lock(ctx.author.id)",
            "crack_cmd": "self._user_lock(ctx.author.id)",
            "collection_cmd": "self._user_lock(ctx.author.id)",
            "ach_cmd": "self._user_lock(ctx.author.id)",
            "top_cmd": "await asyncio.to_thread(self._load_saves)",
        }
        for name, expensive_call in commands.items():
            block = source.split(f"async def {name}", 1)[1].split(
                "\n  @commands.", 1
            )[0]
            with self.subTest(command=name):
                self.assertIn("await ctx.defer()", block)
                self.assertLess(block.index("await ctx.defer()"), block.index(expensive_call))

        extra = (root / "museum" / "extra_cog.py").read_text(encoding="utf-8")
        team = extra.split("async def team_cmd", 1)[1].split(
            "\n  @discord.app_commands.command", 1
        )[0]
        self.assertIn("await ctx.defer()", team)
        self.assertLess(team.index("await ctx.defer()"), team.index("await self._build_team_dashboard("))

    def test_phone_guide_uses_the_unified_help_center(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "bot.py").read_text(encoding="utf-8")
        guide = source.split("async def guide_slash_cmd", 1)[1].split(
            '@bot.command(name="feedback_digest"', 1
        )[0]
        self.assertIn("HelpMenuView", guide)
        self.assertIn("defer_interaction(interaction, thinking=True)", guide)
        self.assertIn("view=view", guide)
        self.assertIn("wait=True", guide)
class FullPhoneModeCoverageTests(unittest.TestCase):
    def test_interactive_shop_and_geode_views_read_saved_phone_mode(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        views = (root / "museum" / "views.py").read_text(encoding="utf-8")
        shop = views.split("class MuseumShopView", 1)[1].split(
            "class _IndexNameSearchModal", 1
        )[0]
        geode = views.split("class GeodeSectionView", 1)[1].split(
            "class _TeamSlotSectionModal", 1
        )[0]
        self.assertIn("self.phone_mode = is_phone_mode(player)", shop)
        self.assertIn("inline=not self.phone_mode", shop)
        self.assertIn("self.phone_mode = is_phone_mode(self.player)", geode)
        self.assertIn("if self.phone_mode:", geode)
        self.assertIn("self._buy(interaction, stone)", geode)
        self.assertIn("self._crack(interaction, 1)", geode)

    def test_build_guide_uses_one_tab_selector_on_phone(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "build_view.py").read_text(encoding="utf-8")
        guide = source.split("class BuildGuideView", 1)[1].split(
            "class _BuildSearchModal", 1
        )[0]
        self.assertIn("player_snapshot: dict | None = None", guide)
        self.assertIn("self.phone_mode = is_phone_mode(self.player_snapshot)", guide)
        self.assertIn("self.phone_mode = is_phone_mode(latest)", guide)
        self.assertIn('if self.phone_mode and self.archive_mode == "build":', guide)
        self.assertIn("discord.ui.Select(", guide)
        self.assertIn("self._refresh(interaction)", guide)

    def test_legacy_accessibility_preference_never_enables_phone_layout(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "cog.py").read_text(encoding="utf-8")
        player_init = source.split("def _get_player", 1)[1].split(
            "def _is_completed_item", 1
        )[0]
        self.assertIn('p.pop("accessible_mode", None)', player_init)
        self.assertIn('p.setdefault("phone_mode", False)', player_init)
        self.assertIn('if not p.get("phone_mode_choice_v1"):', player_init)
        self.assertIn("set_phone_mode(p, False)", player_init)
        self.assertNotIn(
            'p.setdefault("phone_mode", bool(p.pop("accessible_mode", False)))',
            player_init,
        )

    def test_slow_hybrid_commands_acknowledge_before_player_io(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "cog.py").read_text(encoding="utf-8")
        commands = {
            "shop_cmd": "await asyncio.to_thread(self._load_saves)",
            "start_cmd": "self._user_lock(ctx.author.id)",
            "dig_cmd": "self._user_lock(ctx.author.id)",
            "claim_cmd": "self._user_lock(ctx.author.id)",
            "language_cmd": "self._load_saves",
            "museum_cmd": "self._user_lock(ctx.author.id)",
            "event_cmd": "await asyncio.to_thread(self._load_saves)",
            "title_cmd": "self._user_lock(ctx.author.id)",
            "bal_cmd": "await asyncio.to_thread(self._load_saves)",
            "daily_cmd": "self._user_lock(ctx.author.id)",
            "vote_cmd": "await asyncio.to_thread(self._load_saves)",
            "equipweapon_cmd": "self._user_lock(ctx.author.id)",
            "unequipweapon_cmd": "self._user_lock(ctx.author.id)",
        }
        for name, expensive_call in commands.items():
            block = source.split(f"async def {name}", 1)[1].split(
                "\n  @commands.", 1
            )[0]
            with self.subTest(command=name):
                self.assertIn("await ctx.defer()", block)
                self.assertLess(block.index("await ctx.defer()"), block.index(expensive_call))

    def test_team_and_catalog_edits_preserve_current_artwork_attachments(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "views.py").read_text(encoding="utf-8")
        team = source.split("class _TeamSlotSectionModal", 1)[1].split(
            "class _SectionedCatalogSearchModal", 1
        )[0]
        catalog = source.split("class _SectionedCatalogSearchModal", 1)[1].split(
            "class SectionedUnlockView", 1
        )[0]
        self.assertIn("attachments=parent.banner_files", team)
        self.assertIn("attachments=self.banner_files", team)
        self.assertIn("attachments=parent.banner_files + parent.render_files", catalog)
        self.assertIn("attachments=self.banner_files + self.render_files", catalog)

class PhoneComponentRenderAcknowledgementTests(unittest.TestCase):
    def test_slow_phone_component_renders_defer_before_disk_or_artwork_work(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "views.py").read_text(encoding="utf-8")
        checks = [
            ("async def _select_stone(self, interaction: discord.Interaction):", "await asyncio.to_thread(self.cog._load_saves)"),
            ("async def _previous_slots(self, interaction):", "self._render()"),
            ("async def _next_slots(self, interaction):", "self._render()"),
            ("async def _toggle_details(self, interaction):", "self._render()"),
            ("async def _update(self, interaction):", "self._render()"),
            ("async def _on_select(self, interaction: discord.Interaction):", "await asyncio.to_thread(self._refresh_player)"),
        ]
        for signature, expensive_call in checks:
            block = source.split(signature, 1)[1].split("\n  async def ", 1)[0]
            with self.subTest(callback=signature):
                self.assertIn("await defer_interaction(interaction)", block)
                self.assertLess(
                    block.index("await defer_interaction(interaction)"),
                    block.index(expensive_call),
                )

    def test_inventory_search_modal_acknowledges_before_rebuilding_embed(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "views.py").read_text(encoding="utf-8")
        modal = source.split("class _InventorySearchModal", 1)[1].split(
            "class InventoryView", 1
        )[0]
        self.assertLess(modal.index("await defer_interaction(interaction)"), modal.index("embed = view.build_embed()"))


    def test_legacy_index_and_collection_detail_renderers_receive_phone_mode(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "views.py").read_text(encoding="utf-8")
        index = source.split("class MuseumIndexView", 1)[1].split(
            "class ", 1
        )[0]
        self.assertIn("phone_mode=self.phone_mode", index)
        self.assertIn("self.per_page = 2 if self.phone_mode else 8", index)
        self.assertIn("self.phone_mode", index.split("cache_key =", 1)[1][:200])
        unlock = source.split("class UnlockedCollectionView", 1)[1].split(
            "class RestorationProgressView", 1
        )[0]
        self.assertIn("phone_mode=self.phone_mode", unlock)
        restoration = source.split("class RestorationProgressView", 1)[1].split(
            "class CuratorProfileView", 1
        )[0]
        self.assertIn("phone_mode=self.phone_mode", restoration)

if __name__ == "__main__":
    unittest.main()


class RemainingPhoneModeCoverageTests(unittest.TestCase):
    def test_phone_index_and_unlock_banners_match_the_two_entry_list(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "views.py").read_text(encoding="utf-8")
        section = source.split("class _SectionedCatalogView", 1)[1].split(
            "class SectionedUnlockView", 1
        )[0]
        self.assertIn("self.logic.per_page = 2 if self.phone_mode else 4", section)
        self.assertIn("banner_chunk = chunk", section)
        self.assertIn("phone_mode=self.phone_mode", section)
        self.assertNotIn("banner_page = page // 3", section)
        self.assertNotIn("banner_chunk = items[banner_page * 6:banner_page * 6 + 6]", section)

    def test_phone_restoration_progress_uses_two_large_cards(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "views.py").read_text(encoding="utf-8")
        progress = source.split("class RestorationProgressView", 1)[1].split(
            "class CuratorProfileView", 1
        )[0]
        self.assertIn("self.per_page = 2", progress)
        self.assertIn("phone_mode=self.phone_mode", progress)
        self.assertIn("self._rebuild_controls()", progress)

    def test_phone_profile_uses_one_complete_section_selector(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "views.py").read_text(encoding="utf-8")
        profile = source.split("class CuratorProfileView", 1)[1].split(
            "class LanguageSettingsView", 1
        )[0]
        self.assertIn("if self.phone_mode:", profile)
        self.assertIn("return tabs + [k for k, *_ in self.DETAIL_OPTIONS if k not in tabs]", profile)
        self.assertIn("# Phone uses one complete navigation menu", profile)
        self.assertIn("PHONE SECTION NAVIGATION", profile)

    def test_geode_phone_mode_uses_one_selected_stone_buy_and_crack_panel(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "views.py").read_text(encoding="utf-8")
        section = source.split("class GeodeSectionView", 1)[1].split(
            "class _TeamSlotSectionModal", 1
        )[0]
        self.assertIn("if self.phone_mode:", section)
        self.assertIn("selected_cfg = GEODE_STONES[self.selected_stone]", section)
        self.assertIn("self._buy(interaction, stone)", section)
        self.assertIn('label="Crack 1"', section)
        self.assertIn('label="Crack 5"', section)
        self.assertIn("Choose which stone to crack...", section)

    def test_synergy_archive_has_compact_phone_pages_and_controls(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "cog.py").read_text(encoding="utf-8")
        archive = source.split("class BondArchiveView", 1)[1].split(
            "class ", 1
        )[0]
        self.assertIn("phone_mode: bool = False", source)
        self.assertIn("page_limit = 2 if self.phone_mode else 4", archive)
        self.assertIn('entry.get("phone_rendered", entry["rendered"])', archive)
        self.assertIn('label="Search" if self.phone_mode else "Search Character"', archive)

    def test_redundant_loadout_command_and_help_entry_are_removed(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        cog = (root / "museum" / "cog.py").read_text(encoding="utf-8")
        help_source = (root / "bot.py").read_text(encoding="utf-8")
        self.assertNotIn("async def loadout_cmd", cog)
        self.assertNotIn('"loadout", True', help_source)


class ExplicitModePreferenceTests(unittest.TestCase):
    def test_phone_mode_is_explicit_and_never_inferred_from_legacy_flags(self):
        self.assertFalse(is_phone_mode({}))
        self.assertFalse(is_phone_mode({"accessible_mode": True}))
        self.assertTrue(is_phone_mode({"phone_mode": True}))
        self.assertFalse(is_phone_mode({"phone_mode": False, "accessible_mode": True}))
        self.assertFalse(is_phone_mode(None))

    def test_set_phone_mode_marks_the_choice_as_explicit(self):
        player = {"accessible_mode": True}
        self.assertTrue(set_phone_mode(player, True))
        self.assertTrue(player["phone_mode"])
        self.assertTrue(player["phone_mode_choice_v1"])
        self.assertFalse(set_phone_mode(player, False))
        self.assertFalse(player["phone_mode"])
        self.assertTrue(player["phone_mode_choice_v1"])

    def test_saved_mode_uses_the_lightweight_player_snapshot(self):
        class FakeCog:
            def __init__(self):
                self.requested = None

            def _load_player_snapshot(self, user_id):
                self.requested = user_id
                return {"phone_mode": True}

            def _load_saves(self):
                raise AssertionError("full save file should not be loaded")

        cog = FakeCog()
        self.assertTrue(get_saved_phone_mode(cog, 12345))
        self.assertEqual(cog.requested, "12345")

    def test_activity_views_receive_the_current_saved_mode(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "activities.py").read_text(encoding="utf-8")
        hub = source.split("class ActivitiesHub", 1)[1].split(
            "class ActivityIntroView", 1
        )[0]
        difficulty = source.split("class ActivityDifficultyView", 1)[1].split(
            "class ActivityAnswerModal", 1
        )[0]
        self.assertIn("phone_mode=False", hub)
        self.assertIn("self.phone_mode = bool(phone_mode)", hub)
        self.assertIn("phone_mode=phone_mode", source.split("async def open_hub", 1)[1].split("async def open_intro", 1)[0])
        self.assertIn("phone_mode=phone_mode", source.split("async def open_difficulty", 1)[1].split("async def open_game", 1)[0])
        self.assertIn("self.phone_mode = bool(phone_mode)", difficulty)
        self.assertIn("set_phone_mode(saved, not current)", hub)

    def test_all_primary_render_modules_use_the_canonical_mode_reader(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        for relative in (
            "museum/views.py", "museum/cog.py", "museum/activities.py",
            "museum/build_view.py",
        ):
            source = (root / relative).read_text(encoding="utf-8")
            self.assertNotIn('bool(player.get("phone_mode"))', source, relative)
            self.assertNotIn('bool(self.player.get("phone_mode"))', source, relative)
            self.assertNotIn('bool(latest.get("phone_mode"))', source, relative)
            self.assertNotIn('bool(saved_player.get("phone_mode"))', source, relative)


    def test_phone_text_pager_keeps_saved_language_for_embeds_and_controls(self):
        locale = "vi"
        pager = PhoneTextPager(
            requester_id=123,
            title="ASTRIX — Phone Overview",
            description=(
                "Compact phone view for {display_name}. Phone Mode: {mode_label}. "
                "Rarity and completion are stated in text, not by color alone."
            ).format(display_name="Curator", mode_label="Enabled"),
            entries=["Status: Restored"],
            language=locale,
        )

        self.assertEqual(pager.language, locale)
        self.assertEqual(pager.search_entries.label, ui_text(locale, "Search"))
        self.assertNotEqual(pager.search_entries.label, "Search")

        embed = pager.build_embed()
        self.assertEqual(embed.title, ui_text(locale, "ASTRIX — Phone Overview"))
        self.assertNotEqual(embed.title, "ASTRIX — Phone Overview")
        self.assertIn(ui_text(locale, "Page 1 of 1"), embed.footer.text)
        self.assertNotIn("Page 1 of 1", embed.footer.text)

    def test_phone_text_pager_defaults_to_english_without_a_saved_locale(self):
        pager = PhoneTextPager(
            requester_id=123,
            title="Phone catalogue",
            description="Short mobile pages.",
            entries=["Entry 1"],
        )
        self.assertEqual(pager.language, "en")
        self.assertEqual(pager.search_entries.label, "Search")
