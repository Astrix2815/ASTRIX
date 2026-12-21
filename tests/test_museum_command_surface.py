import ast
import pathlib
import unittest

from museum.build_guides import GAME_BUILD_SOURCES, GUIDE_ROSTERS, get_all_build_records, resolve_build_guide


ROOT = pathlib.Path(__file__).resolve().parents[1]


class MuseumCommandSurfaceTests(unittest.TestCase):

    def test_stateful_auxiliary_views_guard_duplicate_submissions(self):
        community = (ROOT / "museum" / "community.py").read_text(encoding="utf-8")
        feedback = community.split("class AnswerFeedbackView", 1)[1].split(
            "GAME_ROLES", 1
        )[0]
        self.assertIn("self._voting_users: set[str] = set()", feedback)
        self.assertIn("if user_key in self._voting_users:", feedback)
        self.assertIn("self._voting_users.add(user_key)", feedback)
        self.assertIn("self._voting_users.discard(user_key)", feedback)
        self.assertNotIn("@single_flight_view_callback", feedback)
        self.assertIn("async def _vote", feedback)

        reports = (ROOT / "museum" / "community_reports.py").read_text(encoding="utf-8")
        report_modal = reports.split("class ReportModal", 1)[1].split(
            "class ReportLaunchView", 1
        )[0]
        self.assertIn("@single_flight_view_callback", report_modal)
        self.assertIn("async def on_submit", report_modal)

        timezone = (ROOT / "museum" / "timezone_view.py").read_text(encoding="utf-8")
        self.assertIn("@single_flight_view_callback\n    async def _save", timezone)
        self.assertIn("@single_flight_view_callback\n    async def _clear", timezone)

        self.assertIn("@single_flight_view_callback\n    async def _open_search", timezone)
        self.assertIn("@single_flight_view_callback\n    async def on_submit", timezone.split(
            "class TimezoneSearchModal", 1
        )[1])

        reports_launch = reports.split("class ReportLaunchView", 1)[1].split(
            "class PulseSelect", 1
        )[0]
        self.assertIn("@single_flight_view_callback", reports_launch)
        self.assertIn("async def submit_report", reports_launch)

        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        automation = views.split("async def toggle_automation", 1)[1].split(
            "search_btn.callback = search", 1
        )[0]
        self.assertIn("claim_view_interaction(self)", automation)
        self.assertIn("release_view_interaction(self)", automation)
        curate = views.split("async def auto_curate", 1)[1].split(
            "async def _toggle_automation_impl", 1
        )[0]
        self.assertIn("claim_view_interaction(self)", curate)
        self.assertIn("release_view_interaction(self)", curate)


    def test_team_auto_equip_toggle_is_single_flight(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        wrapper = source.split("async def _on_auto_equip_toggle(interaction", 1)[1].split(
            "auto_equip_btn.callback = _on_auto_equip_toggle", 1
        )[0]
        implementation = source.split("async def _on_auto_equip_toggle_impl", 1)[1].split(
            "async def _on_auto_equip_toggle(interaction", 1
        )[0]
        self.assertIn("claim_view_interaction(self)", wrapper)
        self.assertIn("release_view_interaction(self)", wrapper)
        self.assertIn("finally:", wrapper)
        self.assertIn("async with _player_lock(self.cog, self.uid)", implementation)


    def test_activities_layout_toggle_is_single_flight(self):
        source = (ROOT / "museum" / "activities.py").read_text(encoding="utf-8")
        hub = source.split("class ActivitiesHub", 1)[1].split(
            "class ActivityIntroView", 1
        )[0]
        self.assertIn("self._layout_toggle_processing = False", hub)
        self.assertIn("if self._layout_toggle_processing:", hub)
        self.assertIn("self._layout_toggle_processing = True", hub)
        self.assertIn("finally:", hub)
        self.assertIn("self._layout_toggle_processing = False", hub)


    def test_index_search_modal_edits_the_full_embed_list(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        modal = source.split("class _IndexNameSearchModal", 1)[1].split(
            "class MuseumIndexView", 1
        )[0]
        self.assertIn("_localized_message_edit(message, _view_locale(self), embeds=emb", modal)
        self.assertNotIn("_localized_message_edit(message, _view_locale(self), embed=emb", modal)


    def test_index_search_scans_all_categories_and_matches_keyword_tokens(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        index = source.split("class MuseumIndexView", 1)[1].split(
            "class AchievementsView", 1
        )[0]
        self.assertIn("def apply_search(self, query: str)", index)
        self.assertIn("for tab_key, _, _ in self.CATEGORY_TABS", index)
        self.assertIn("rank_catalog_entries(self.search_query, base_items)", index)
        self.assertIn("def rank_catalog_entries", (ROOT / "museum" / "catalog_search.py").read_text(encoding="utf-8"))
        self.assertIn("view.apply_search(self.query_input.component.value)", source)

    def test_slash_command_and_option_descriptions_respect_discord_limits(self):
        sources = [
            ROOT / "bot.py",
            ROOT / "museum" / "cog.py",
            ROOT / "museum" / "extra_cog.py",
            ROOT / "museum" / "community.py",
            ROOT / "museum" / "community_reports.py",
        ]
        violations = []
        for path in sources:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for decorator in node.decorator_list:
                    if not isinstance(decorator, ast.Call):
                        continue
                    func = decorator.func
                    is_hybrid = isinstance(func, ast.Attribute) and func.attr == "hybrid_command"
                    is_app_command = (
                        isinstance(func, ast.Attribute)
                        and func.attr == "command"
                        and isinstance(func.value, ast.Name)
                        and func.value.id == "app_commands"
                    )
                    if is_hybrid or is_app_command:
                        for keyword in decorator.keywords:
                            if keyword.arg == "description" and isinstance(keyword.value, ast.Constant):
                                value = keyword.value.value
                                if isinstance(value, str) and len(value) > 100:
                                    violations.append(f"{path.name}:{node.lineno} command description ({len(value)})")
                    if (
                        isinstance(func, ast.Attribute)
                        and func.attr == "describe"
                        and isinstance(func.value, ast.Name)
                        and func.value.id == "app_commands"
                    ):
                        for keyword in decorator.keywords:
                            if isinstance(keyword.value, ast.Constant) and isinstance(keyword.value.value, str):
                                if len(keyword.value.value) > 100:
                                    violations.append(f"{path.name}:{node.lineno} option {keyword.arg} ({len(keyword.value.value)})")
        self.assertEqual(violations, [], "Discord application-command descriptions must be 100 characters or fewer.")

    def test_build_buttons_defer_before_stitch_rendering(self):
        source = (ROOT / "museum" / "build_view.py").read_text(encoding="utf-8")
        refresh = source.split("async def _refresh", 1)[1].split(
            "def _rebuild", 1
        )[0]
        self.assertLess(
            refresh.index("defer_interaction(interaction)"),
            refresh.index("asyncio.to_thread(self.build_payload)"),
        )
        picker = source.split("async def choose_character", 1)[1].split(
            "character_select.callback", 1
        )[0]
        self.assertLess(
            picker.index("defer_interaction(interaction, thinking=True)"),
            picker.index("asyncio.to_thread(get_recommendations, query)"),
        )
        self.assertIn("asyncio.to_thread(guide.build_payload)", picker)

    def test_upgrade_center_uses_responsive_action_row_planning(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        progression = source.split("class MuseumProgressionView", 1)[1].split(
            "class MuseumUpgradeConfirmView", 1
        )[0]
        self.assertIn('("museum", "excavation", "refresh", "close")', progression)
        for action in ("museum", "excavation", "refresh", "close"):
            self.assertIn(f'row=action_rows["{action}"]', progression)

    def test_achievement_navigation_uses_phone_and_pc_action_row_plans(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        achievements = source.split("class AchievementsView", 1)[1].split(
            "class _TeamArmamentSearchModal", 1
        )[0]
        self.assertIn('plan_action_rows(', achievements)
        self.assertIn('("previous", "next"), phone_mode=self.phone_mode', achievements)
        self.assertIn('row=action_rows["previous"]', achievements)
        self.assertIn('row=action_rows["next"]', achievements)

    def test_sectioned_team_state_mutations_are_single_flight_guarded(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        team = source.split("class SectionedTeamView", 1)[1].split(
            "class _SectionedCatalogSearchModal", 1
        )[0]
        modal = source.split("class _TeamSlotSectionModal", 1)[1].split(
            "def build_upgrade_confirmation_embed", 1
        )[0]
        self.assertIn(
            "@single_flight_view_callback",
            modal.split("async def on_submit", 1)[0][-180:],
            "Team slot modal must reject duplicate submissions",
        )
        for method in ("_toggle_auto_equip", "_clear_team"):
            guarded_method = team.split(f"async def {method}", 1)[0]
            self.assertIn(
                "@single_flight_view_callback",
                guarded_method[-180:],
                f"SectionedTeamView.{method} must reject overlapping state mutations",
            )

    def test_interaction_acknowledgement_checks_are_centralized(self):
        paths = (
            "bot.py",
            "museum/views.py",
            "museum/activities.py",
            "museum/cog.py",
            "museum/phone_mode.py",
            "museum/build_view.py",
            "museum/timezone_view.py",
            "museum/community.py",
            "museum/community_reports.py",
            "museum/extra_cog.py",
        )
        for relative_path in paths:
            source = (ROOT / relative_path).read_text(encoding="utf-8")
            self.assertNotIn(
                "response.is_done()",
                source,
                f"{relative_path} should use the safe shared acknowledgement check",
            )
            self.assertNotIn(
                ".response.defer(",
                source,
                f"{relative_path} should use the shared defer helper for raw interactions",
            )

    def test_pull_transactions_are_single_flight_guarded(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        pull_view = source.split("class PullBannerView", 1)[1].split(
            "class _MuseumSearchModal", 1
        )[0]
        pull_handler = pull_view.split("async def _do_pull_count", 1)[0]
        self.assertIn(
            "@single_flight_view_callback",
            pull_handler[-180:],
            "Pull spends currency and grants items; duplicate callbacks must be rejected",
        )

    def test_index_and_unlock_use_full_width_phone_category_selectors(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        index = source.split("class MuseumIndexView", 1)[1].split(
            "class AchievementsView", 1
        )[0]
        unlock = source.split("class UnlockedCollectionView", 1)[1].split(
            "class RestorationProgressView", 1
        )[0]
        self.assertIn("if self.phone_mode:", index)
        self.assertIn('ui_text(self.language, "Choose Index category...")', index)
        self.assertIn("options=category_options", index)
        self.assertIn("else:", index)
        self.assertIn("for tab_key, label, emoji in self.CATEGORY_TABS", index)
        self.assertIn("if self.phone_mode:", unlock)
        self.assertIn('ui_text(self.language, "Choose collection type...")', unlock)
        self.assertIn("options=type_options", unlock)
        self.assertIn("for t_key, t_label, t_emoji in self.TYPE_FILTERS", unlock)

    def test_economy_and_geode_mutations_are_single_flight_guarded(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        guarded = (
            ("MuseumUpgradeConfirmView", "confirm_upgrade", "MuseumView"),
            ("MuseumShopView", "_on_select", "GeodeView"),
            ("MuseumShopView", "_on_buy", "MuseumView"),
            ("MuseumShopView", "_toggle_item", "MuseumView"),
            ("MuseumShopView", "_on_use", "MuseumView"),
            ("GeodeView", "_on_stone_select", "GeodeSectionView"),
            ("GeodeView", "_on_count_select", "GeodeSectionView"),
            ("GeodeView", "_on_buy", "GeodeSectionView"),
            ("GeodeView", "_on_crack", "GeodeSectionView"),
            ("GeodeSectionView", "_select_stone", "_TeamSlotSectionModal"),
            ("GeodeSectionView", "_buy", "_TeamSlotSectionModal"),
            ("GeodeSectionView", "_crack", "_TeamSlotSectionModal"),
        )
        for class_name, method_name, next_class in guarded:
            region = source.split(f"class {class_name}", 1)[1].split(
                f"class {next_class}", 1
            )[0]
            method = region.split(f"async def {method_name}", 1)[0]
            self.assertIn(
                "@single_flight_view_callback",
                method[-250:],
                f"{class_name}.{method_name} must reject overlapping clicks",
            )

    def test_build_synergy_renderer_has_every_referenced_ui_color(self):
        ui = (ROOT / "museum" / "stitch_ui.py").read_text(encoding="utf-8")
        renderer = (ROOT / "museum" / "stitch_renderers.py").read_text(encoding="utf-8")
        import re
        defined = set(re.findall(r"^([A-Z][A-Z0-9_]*)\s*=", ui, re.MULTILINE))
        used = set(re.findall(r"\bui\.([A-Z][A-Z0-9_]*)", renderer))
        self.assertFalse(used - defined, f"Missing Stitch UI colors: {sorted(used - defined)}")

    def test_hub_recovers_when_original_menu_message_is_not_found(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        hub = source.split("class MuseumHubView", 1)[1].split(
            "def build_home_embed", 1
        )[0]
        self.assertIn("except discord.NotFound:", hub)
        self.assertIn("_localized_followup_send(interaction, _view_locale(self), **payload)", hub)
        self.assertIn("if source_message is None:", hub)

    def test_external_build_lookup_commands_are_not_registered(self):
        sources = {
            "bot.py": (ROOT / "bot.py").read_text(encoding="utf-8"),
            "museum/cog.py": (ROOT / "museum" / "cog.py").read_text(encoding="utf-8"),
        }
        forbidden = {"characterbuild"}
        for filename, source in sources.items():
            tree = ast.parse(source, filename=filename)
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for decorator in node.decorator_list:
                    if not isinstance(decorator, ast.Call):
                        continue
                    name = None
                    if isinstance(decorator.func, ast.Attribute):
                        name = decorator.func.attr
                    if name not in {"command", "hybrid_command"}:
                        continue
                    for keyword in decorator.keywords:
                        if keyword.arg == "name" and isinstance(keyword.value, ast.Constant):
                            self.assertNotIn(
                                keyword.value.value,
                                forbidden,
                                f"{filename} still registers removed lookup command",
                            )

    def test_per_game_build_data_commands_are_registered_outside_museum(self):
        bot_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        museum_source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")

        def registered_hybrid_commands(source, filename):
            tree = ast.parse(source, filename=filename)
            names = set()
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for decorator in node.decorator_list:
                    if not isinstance(decorator, ast.Call):
                        continue
                    func = decorator.func
                    if not (isinstance(func, ast.Attribute) and func.attr == "hybrid_command"):
                        continue
                    for keyword in decorator.keywords:
                        if keyword.arg == "name" and isinstance(keyword.value, ast.Constant):
                            names.add(keyword.value.value)
            return names

        per_game = {"hsr", "gi", "wuwa", "zzz", "ae"}
        self.assertTrue(per_game.issubset(registered_hybrid_commands(bot_source, "bot.py")))
        self.assertTrue(per_game.isdisjoint(registered_hybrid_commands(museum_source, "museum/cog.py")))
        self.assertIn("resolve_build_guide(clean_query, preferred_game=game_key)", bot_source)
        self.assertIn("GUIDE_ROSTERS.get(game_key", bot_source)
        # Per-game Build Data must attach the original image from its game
        # folder. Structured Museum profile data alone must never select the
        # four-page Archive renderer when no Build Data card exists.
        self.assertIn("await asyncio.to_thread(", bot_source)
        self.assertIn('get_recommendations, f"{game_key} {canonical_name}"', bot_source)
        self.assertIn("BuildGuideView(", bot_source)
        self.assertIn("if art_path:", bot_source)
        self.assertNotIn("has_local_build_data", bot_source)
        self.assertNotIn("bool(art_path) or bool(", bot_source)
        self.assertIn('build_data.setdefault("name", canonical_name)', bot_source)
        self.assertIn("build_data_mode=True", bot_source)
        self.assertNotIn("_send_character_image_archive", museum_source)

    def test_modal_search_edits_the_stored_catalog_message(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        modal = source.split("class _SectionedCatalogSearchModal", 1)[1].split(
            "class _SectionedCatalogView", 1
        )[0]
        self.assertIn('message = getattr(parent, "message", None)', modal)
        self.assertIn("_localized_message_edit(", modal)
        self.assertNotIn("interaction.response.edit_message(", modal)
        self.assertIn("parent.image_message.edit(attachments=parent.banner_files)", modal)
        self.assertIn("attachments=parent.render_files", modal)

    def test_help_center_uses_right_aligned_museum_sections(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn("class HelpMenuView(AstrixLayoutView)", source)
        self.assertIn("MUSEUM_CATEGORIES", source)
        self.assertIn("MUSEUM_COMMANDS", source)
        for category in (
            "museum_start", "museum_collection", "museum_expedition",
            "museum_economy", "museum_team", "museum_events", "museum_controls",
        ):
            self.assertIn(category, source)
        self.assertIn("Per-game Build Data", source)
        self.assertIn("Open ASTRIX's curated cross-game Build Archive.", source)
        self.assertIn("Browse the {game} roster, or add a character name to open its Build Data entry with artwork and source links.", source)
        self.assertNotIn("Character Build Directory", source)
        self.assertNotIn("Build & Weapon Archive", source)
        self.assertIn("Suggestions & Feedback", source)
        help_view = source.split("class HelpMenuView", 1)[1].split(
            '@bot.hybrid_command(', 1
        )[0]
        self.assertIn("discord.ui.Section(", help_view)
        self.assertIn("accessory=button", help_view)
        self.assertIn("MuseumHubView", help_view)
        self.assertNotIn("Owner Panel", help_view)

    def test_help_actions_open_the_existing_museum_hub_and_commands(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        help_view = source.split("class HelpMenuView", 1)[1].split(
            '@bot.hybrid_command(', 1
        )[0]
        self.assertIn("from museum.views import MuseumHubView", help_view)
        self.assertIn("cog, self.uid, interaction.user.display_name,", help_view)
        self.assertIn('language=player.get("language", "en")', help_view)
        for command in ("index", "unlock", "team", "crack", "menu"):
            self.assertIn(f'"{command}"', help_view)
        self.assertIn("async def _run_command", help_view)
        self.assertIn("discord.ui.Section(", help_view)
        self.assertNotIn("Owner Panel", help_view)

    def test_long_prefix_commands_have_short_aliases_and_help_documents_them(self):
        cog = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        extra = (ROOT / "museum" / "extra_cog.py").read_text(encoding="utf-8")
        help_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        for alias in (
            'aliases=["ttl"]',
            'aliases=["dy"]',
            'aliases=["vt"]',
            'aliases=["eqw", "equiparmament", "equipcone"]',
            'aliases=["uqw", "unequiparmament", "unequipcone"]',
            'aliases=["syn", "resonance"]',
        ):
            self.assertIn(alias, cog)
        self.assertNotIn('name="stats"', extra)
        self.assertNotIn('name="alias"', cog)
        for shortcut in ("a dy", "a ttl", "a eqw", "a uqw", "a syn", "a vt", "a dex", "a pro", "a cd", "a mobile", "a phone", "a lang", "a charbuild", "a armament"):
            self.assertIn(shortcut, help_source)
        self.assertNotIn("a stats", help_source)
        self.assertNotIn("a alias", help_source)


    def test_museum_hub_reuses_loaded_player_for_geode_and_pull_preferences(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        hub = source.split("async def _open_destination", 1)[1].split(
            "class _SectionedCatalogSearchModal", 1
        )[0]
        pull = hub.split('elif destination == "pull":', 1)[1].split(
            'elif destination == "museum":', 1
        )[0]
        self.assertIn("phone_mode=is_phone_mode(player)", pull)
        self.assertIn('language=player.get("language", "en")', pull)
        geode = hub.split('elif destination == "geode":', 1)[1].split(
            'elif destination == "achievements":', 1
        )[0]
        self.assertIn("data=data", geode)
        self.assertNotIn("GeodeSectionView(self.cog, int(self.uid), player)", geode)

    def test_sectioned_catalog_artwork_renders_off_loop_for_index_and_unlock(self):
        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        catalog = views.split("class _SectionedCatalogView", 1)[1].split(
            "class SectionedUnlockView", 1
        )[0]
        init = catalog.split("def __init__", 1)[1].split(
            "async def _render_async", 1
        )[0]
        self.assertIn("self._render()", init)
        self.assertNotIn("self._make_banner", init)
        render_async = catalog.split("async def _render_async", 1)[1].split(
            "def _local_art", 1
        )[0]
        self.assertIn("asyncio.to_thread", render_async)
        self.assertIn("self._make_banner", render_async)
        render = catalog.split("def _render(self, banner_component=None)", 1)[1].split(
            "async def _update", 1
        )[0]
        self.assertNotIn("self._make_banner(", render)
        update = catalog.split("async def _update", 1)[1].split(
            "async def _show_detail", 1
        )[0]
        self.assertIn("await self._render_async()", update)

        modal = views.split("class _SectionedCatalogSearchModal", 1)[1].split(
            "class _SectionedCatalogView", 1
        )[0]
        self.assertIn("await parent._render_async()", modal)

        cog = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        index = cog.split("async def index_cmd", 1)[1].split(
            "@commands.hybrid_command", 1
        )[0]
        unlock = cog.split("async def unlock_cmd", 1)[1].split(
            "async def _claim_quest_rewards", 1
        )[0]
        self.assertIn("await section_view._render_async()", index)
        self.assertIn("await section_view._render_async()", unlock)
        self.assertIn("language=player.get(", index)
        self.assertIn("phone_mode=is_phone_mode(player)", unlock)

        hub = views.split("async def _open_destination", 1)[1].split(
            "class _SectionedCatalogSearchModal", 1
        )[0]
        self.assertIn("await target_view._render_async()", hub)
        self.assertNotIn("_saved_phone_mode(getattr(logic", catalog)

    def test_curio_museum_initial_render_is_always_prepared_off_loop(self):
        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        museum = views.split("class SectionedMuseumView", 1)[1].split(
            "class ", 1
        )[0]
        render = museum.split("def _render(self, payload=None)", 1)[1].split(
            "def _page_count", 1
        )[0]
        self.assertIn("self._pending_payload", render)
        self.assertIn("raise RuntimeError(", render)
        self.assertNotIn("self.logic.build_payload(", render)

        cog = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        command = cog.split("async def museum_cmd", 1)[1].split(
            "@commands.hybrid_command", 1
        )[0]
        self.assertIn("await asyncio.to_thread(museum_logic.build_payload, player)", command)
        self.assertIn("initial_payload=initial_payload", command)

        hub = views.split("async def _open_destination", 1)[1].split(
            "async def _open_language", 1
        )[0]
        museum_route = hub.split('elif destination == "museum":', 1)[1].split(
            'elif destination == "team":', 1
        )[0]
        self.assertIn("await asyncio.to_thread(", museum_route)
        self.assertIn("museum_logic.build_payload, player", museum_route)
        self.assertIn("initial_payload=initial_payload", museum_route)

    def test_sectioned_team_artwork_renders_off_loop_and_navigation_reuses_it(self):
        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        team = views.split("class SectionedTeamView", 1)[1].split(
            "class _SectionedCatalogSearchModal", 1
        )[0]
        init = team.split("def __init__", 1)[1].split(
            "async def _render_async", 1
        )[0]
        self.assertIn("self._render(banner_files=[])", init)
        self.assertNotIn("self.logic.build_payload", init)
        render_async = team.split("async def _render_async", 1)[1].split(
            "def _team_slots", 1
        )[0]
        self.assertIn("asyncio.to_thread(self.logic.build_payload, self.player)", render_async)
        render = team.split("def _render(self, banner_files=None)", 1)[1].split(
            "async def _previous_slots", 1
        )[0]
        self.assertIn("banner_files = self.banner_files", render)
        self.assertNotIn("self.logic.build_payload", render)

        extra = (ROOT / "museum" / "extra_cog.py").read_text(encoding="utf-8")
        dashboard = extra.split("async def _build_team_dashboard", 1)[1].split(
            "@commands.hybrid_group", 1
        )[0]
        self.assertIn("await view._render_async()", dashboard)
        hub_team = views.split('elif destination == "team":', 1)[1].split(
            'elif destination == "geode":', 1
        )[0]
        self.assertIn("await target_view._render_async()", hub_team)

    def test_legacy_teamview_slash_route_shares_the_async_team_dashboard(self):
        source = (ROOT / "museum" / "extra_cog.py").read_text(encoding="utf-8")
        self.assertIn('@discord.app_commands.command(', source)
        self.assertIn('name="teamview"', source)
        self.assertIn("async def teamview_slash_cmd", source)
        helper = source.split("async def _build_team_dashboard", 1)[1].split(
            '@commands.hybrid_group(', 1
        )[0]
        self.assertIn("asyncio.to_thread(cog._sync_character_registry)", helper)
        self.assertIn("asyncio.to_thread(cog._load_saves)", helper)
        slash = source.split("async def teamview_slash_cmd", 1)[1].split(
            "  @team_cmd.command(", 1
        )[0]
        self.assertIn("defer_interaction(interaction, thinking=True)", slash)
        self.assertIn("self._build_team_dashboard(", slash)
        self.assertIn("wait=True", slash)
        self.assertNotIn("interaction.original_response()", slash)
        self.assertNotIn("cog._load_saves()", slash)
        self.assertNotIn("cog._sync_character_registry()", slash)

    def test_duplicate_teamview_is_merged_into_team_and_guide_uses_help_center(self):
        bot_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        cog_source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        extra_source = (ROOT / "museum" / "extra_cog.py").read_text(encoding="utf-8")
        self.assertIn('aliases=["guide", "manual"]', bot_source)
        self.assertIn('aliases=["party", "squad", "teamview", "teamui"]', extra_source)
        self.assertNotIn('name="teamview"', cog_source)
        self.assertNotIn('name="guide"', extra_source)
        self.assertNotIn("async def guide_cmd", extra_source)
        self.assertIn('@bot.tree.command(name="guide"', bot_source)
        self.assertNotIn('"a help (a guide / a manual)"', bot_source)

    def test_hsr_roster_pagination_buttons_omit_problematic_arrow_emojis(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        roster = source.split("class RosterPaginatorView", 1)[1].split(
            "async def _send_character_lookup", 1
        )[0]
        for custom_id, callback in (
            ('custom_id="roster_prev"', "async def on_prev"),
            ('custom_id="roster_next"', "async def on_next"),
        ):
            marker = roster.index(custom_id)
            decorator_start = roster.rfind("@discord.ui.button", 0, marker)
            callback_end = roster.index(callback, marker)
            decorator = roster[decorator_start:callback_end]
            self.assertNotIn("emoji=", decorator)

    def test_armament_recommendations_are_astrix_native_and_separate_from_source_builds(self):
        source = (ROOT / "museum" / "resonance.py").read_text(encoding="utf-8")
        engine = (ROOT / "museum" / "astral_resonance.py").read_text(encoding="utf-8")
        self.assertIn("museum.astral_resonance", source)
        self.assertNotIn("KNOWN_CHAR_DATA", source)
        self.assertIn("ASTRAL_CHARACTER_PROFILES", engine)
        self.assertIn("SCORE_WEIGHTS", engine)
        self.assertIn("weapon_class", engine)
        self.assertIn("rank_compatible_weapons", source)
        self.assertIn("External game guides are references only", source)
        guide_sources = (ROOT / "museum" / "build_guides.py").read_text(encoding="utf-8")
        for domain in ("starrailpedia.com", "genshin-build.com", "wavekit.net", "zenless-builds.com", "gachakits.com/zzz", "enfieldbuild.com", "endfieldtools.dev"):
            self.assertIn(domain, guide_sources)

    def test_weapon_help_explains_cross_game_channel_scope_in_all_locales(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        phrase = "Browse cross-game Armament recommendations for all five supported games. Works in any channel; no per-game Build channel is required."
        self.assertIn(f'("a weapon (a armament)", "{phrase}", "weapon", False)', source)

        from museum.help_i18n import help_text
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            translated = help_text(locale, phrase)
            self.assertNotEqual(translated, phrase, locale)
            self.assertTrue(translated.strip(), locale)

    def test_weapon_armament_archive_is_cross_game_and_not_build_channel_gated(self):
        cog = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        command = cog.split(
            '  @commands.hybrid_command(\n      name="weapon"', 1
        )[1].split('\n\n  @commands.hybrid_command(', 1)[0]
        self.assertIn('aliases=["armament", "lightcone", "wengine"]', command)
        self.assertNotIn("get_build_game_for_channel", command)
        self.assertNotIn("This Build Archive is only available in its assigned game channel", command)
        self.assertIn("get_recommendations, character", command)
        self.assertIn("if not character.strip()", command)
        self.assertLess(
            command.index("if not character.strip()"),
            command.index("defer_interaction(ctx.interaction, thinking=True)"),
        )

        # Public per-game Build Data commands are also available in any
        # channel; the command name selects the game.
        bot = (ROOT / "bot.py").read_text(encoding="utf-8")
        lookup = bot.split("async def _send_character_lookup", 1)[1].split(
            "@bot.hybrid_command", 1
        )[0]
        self.assertNotIn("is_build_game_channel", lookup)
        self.assertNotIn("assigned game channel", lookup)

    def test_all_388_game_name_forms_have_multiple_source_links(self):
        self.assertEqual(sum(len(names) for names in GUIDE_ROSTERS.values()), 388)
        records = get_all_build_records()
        self.assertEqual(len(records), 388)
        for game, sources in GAME_BUILD_SOURCES.items():
            self.assertGreaterEqual(len(sources), 3, game)
        self.assertTrue(all(len(record["sources"]) >= 3 for record in records))

    def test_build_guide_lookup_handles_game_prefixes_and_aliases(self):
        self.assertEqual(resolve_build_guide("ZZZ Lucy")["game"], "ZZZ")
        self.assertEqual(resolve_build_guide("WUWA Lucy")["game"], "WUWA")
        self.assertEqual(resolve_build_guide("Silver Wolf Lv.999")["game"], "HSR")
    def test_auto_equip_keeps_local_recommendation_lookup_wired(self):
        source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        self.assertIn("get_recommendations,", source)
        self.assertIn("recommendation_lookup=get_recommendations", source)
        self.assertIn("build_recommendation_embed", source)

    def test_ashveil_signature_matches_current_reference(self):
        source = (ROOT / "museum" / "catalog.py").read_text(encoding="utf-8")
        self.assertIn('"The Finale of a Lie", "Baptism of Pure Thought"', source)
        self.assertNotIn("Ashveil's Signature Light Cone", source)

    def test_mortenax_blade_uses_nihility_light_cones(self):
        source = (ROOT / "museum" / "catalog.py").read_text(encoding="utf-8")
        mblade = source.split('"mblade": (', 1)[1].split("    ),", 1)[0]
        self.assertIn("Lies Dance on the Breeze", mblade)
        self.assertNotIn("The Unreachable Side", mblade)
        self.assertIn("Divine-Querying Master Smith", mblade)

    def test_silver_wolf_lv999_uses_elation_cones_and_relics(self):
        source = (ROOT / "museum" / "catalog.py").read_text(encoding="utf-8")
        sw999 = source.split('"sw999": (', 1)[1].split('    ),', 1)[0]
        self.assertIn("Welcome to the Cosmic City", sw999)
        self.assertIn("Today's Good Luck", sw999)
        self.assertIn("Mushy Shroomy's Adventures", sw999)
        self.assertIn("Ever-Glorious Magical Girl", sw999)
        self.assertNotIn("Before the Tutorial Mission Starts", sw999)
        self.assertNotIn("Genius of Brilliant Stars", sw999)

    def test_signature_and_relic_pairings_match_verified_guides(self):
        source = (ROOT / "museum" / "catalog.py").read_text(encoding="utf-8")
        gilgamesh = source.split('"gilamesh": (', 1)[1].split('    ),', 1)[0]
        self.assertIn("I Am As You Behold", gilgamesh)
        saber = source.split('"saber": (', 1)[1].split('    ),', 1)[0]
        self.assertIn("A Thankless Coronation", saber)
        self.assertIn("Cosmic Life Sciences Institute", saber)
        waveflair = source.split('"waveflair": (', 1)[1].split('    ),', 1)[0]
        self.assertIn("Summer Rides the Surf", waveflair)
        self.assertIn("Ever-Glorious Magical Girl", waveflair)
        robin = source.split('"robinsummer": (', 1)[1].split('    ),', 1)[0]
        self.assertIn("World-Remaking Deliverer", robin)
        mblade = source.split('"mblade": (', 1)[1].split('    ),', 1)[0]
        self.assertIn("Divine-Querying Master Smith", mblade)
        self.assertIn("Bone Collection's Serene Demesne", mblade)
        self.assertLess(mblade.index("Sprightly Vonwacq"), mblade.index("Bone Collection's Serene Demesne"))
        himeko_nova = source.split('\"himekonova\": (', 1)[1].split('    ),', 1)[0]
        self.assertIn("As Navigator Isee Sees It", himeko_nova)
        self.assertIn("Fallen Star Anchorage", himeko_nova)
        anaxa = source.split('"anaxa": (', 1)[1].split('"archer": (', 1)[0]
        self.assertIn("Scholar Lost in Erudition", anaxa)
        self.assertIn("Izumo Gensei and Takama Divine Realm", anaxa)
        self.assertNotIn("As Navigator Isee Sees It", anaxa)
        waveflair = source.split('\"waveflair\": (', 1)[1].split('    ),', 1)[0]
        self.assertIn("Until the Flowers Bloom Again", waveflair)

    def test_phone_progress_uses_artwork_grid_and_detail_view(self):
        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        cog = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        progress_view = views.split("class RestorationProgressView", 1)[1].split(
            "class CuratorProfileView", 1
        )[0]
        progress_command = cog.split("async def progress_cmd", 1)[1].split(
            '@commands.hybrid_command(\n      name="inv"', 1
        )[0]
        self.assertIn("render_unlock_grid", progress_view)
        self.assertIn("fragments", progress_view)
        self.assertIn('heading="RESTORATION PROGRESS"', progress_view)
        self.assertIn('empty_text="No partial entries to restore"', progress_view)
        self.assertIn("render_index_detail_banner", progress_view)
        self.assertIn("status_filter = \"All\"", progress_view)
        self.assertIn("RestorationProgressView(", progress_command)
        self.assertIn("embeds=embeds, files=files, view=progress_view", progress_command)
        self.assertNotIn("PhoneTextPager(", progress_command)
        self.assertLess(
            progress_command.index("await ctx.defer()"),
            progress_command.index("await asyncio.to_thread(self._load_saves)"),
        )


    def test_redundant_loadout_command_is_removed(self):
        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        cog = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        help_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertNotIn("async def loadout_cmd", cog)
        self.assertNotIn("class ArmamentLoadoutView", views)
        self.assertNotIn('"loadout", True', help_source)
        self.assertNotIn('"a lo"', help_source)


    def test_profile_refresh_does_not_override_discord_view_internal_method(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        self.assertIn("async def _refresh_profile(", source)
        self.assertNotIn("async def _refresh(", source)
        self.assertNotIn("self._refresh(interaction)", source)
        self.assertIn("detail_file = self._build_detail_banner(selected)", source)
        self.assertNotIn("_build_index_detail_file(cur_item)", source)
    def test_owner_check_helper_remains_available(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn("async def _is_bot_owner(", source)


    def test_sectioned_catalog_reuploads_stitch_and_detail_artwork_on_interaction_edits(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        sectioned = source.split("class _SectionedCatalogView", 1)[1].split(
            "class MuseumShopView", 1
        )[0]
        self.assertIn("self.banner_files: list[discord.File] = []", sectioned)
        self.assertIn("self.render_files: list[discord.File] = []", sectioned)
        self.assertIn("self.render_files.append(detail_file)", sectioned)
        self.assertIn("attachments=self.banner_files + self.render_files", sectioned)
        self.assertIn("attachments=parent.banner_files + parent.render_files", source)

    def test_sectioned_team_reuploads_banner_on_initial_send_and_edits(self):
        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        extra = (ROOT / "museum" / "extra_cog.py").read_text(encoding="utf-8")
        self.assertIn("files=view.banner_files, view=view", extra)
        team = views.split("class SectionedTeamView", 1)[1].split(
            "class _SectionedCatalogSearchModal", 1
        )[0]
        self.assertIn("attachments=self.banner_files", team)
        modal = views.split("class _TeamSlotSectionModal", 1)[1].split(
            "class SectionedTeamView", 1
        )[0]
        self.assertIn("attachments=parent.banner_files", modal)

    def test_help_center_component_actions_build_a_context_without_command_payload(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        help_view = source.split("class HelpMenuView", 1)[1].split(
            '@bot.hybrid_command(', 1
        )[0]
        self.assertIn('StringView("")', help_view)
        self.assertNotIn("interaction=interaction", help_view)
        self.assertIn("Keep Context.interaction unset", help_view)
        self.assertIn("synthetic_message.author = interaction.user", help_view)
        self.assertIn("await command.invoke(ctx)", help_view)
        self.assertNotIn("await command.prepare(ctx)", help_view)
        self.assertNotIn("Context.from_interaction(interaction)", help_view)
        self.assertNotIn("ctx.invoke(command)", help_view)

    def test_catalog_reset_filter_uses_a_supported_unicode_emoji(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        self.assertNotIn('emoji="↺"', source)
        self.assertIn('emoji="🔄"', source)


    def test_view_timeout_helper_uses_view_argument_for_localization(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        helper = source.split("async def _disable_view_on_timeout", 1)[1].split(
            "class PullBannerView", 1
        )[0]
        self.assertIn("_view_locale(view)", helper)
        self.assertNotIn("_view_locale(self)", helper)


    def test_view_timeouts_do_not_reupload_consumed_file_objects(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        team = source.split("class SectionedTeamView", 1)[1].split(
            "class _SectionedCatalogSearchModal", 1
        )[0]
        catalog = source.split("class _SectionedCatalogView", 1)[1].split(
            "class MuseumShopView", 1
        )[0]
        self.assertIn("await _disable_view_on_timeout(self)", team)
        self.assertIn("await _disable_view_on_timeout(self)", catalog)
        helper = source.split("async def _disable_view_on_timeout", 1)[1].split(
            "class PullBannerView", 1
        )[0]
        self.assertIn("_localized_message_edit(message, _view_locale(view), view=view)", helper)
        self.assertNotIn("attachments=", helper)


    def test_docker_build_context_excludes_live_player_saves(self):
        ignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")
        for pattern in (
            "museum_saves.json",
            "museum_saves.json.bak",
            "museum_saves.json.tmp",
            "data/",
            "*.corrupt-*",
        ):
            self.assertIn(pattern, ignore)


    def test_cooldown_dashboard_uses_saved_localization_in_both_modes(self):
        source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        command = source.split("async def cooldowns_cmd", 1)[1].split(
            "@commands.hybrid_command", 1
        )[0]
        self.assertIn("self._send_localized(ctx, embed=embed)", command)
        self.assertIn("self._send_localized(", command)
        self.assertNotIn("await ctx.send(embed=embed)", command)

    def test_phone_leaderboard_uses_discord_mentions_instead_of_raw_user_ids(self):
        source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        command = source.split("async def top_cmd", 1)[1].split(
            "@commands.hybrid_command", 1
        )[0]
        self.assertIn('f"#{index} — <@{uid}> — {_collection_count(relics)} — {coins:,} Coins"', command)
        # A Discord mention may be embedded in the full leaderboard row; it
        # does not need to be a standalone f-string expression.
        self.assertIn("<@{uid}>", command)
        self.assertNotIn('f"#{index} — {uid} —', command)


    def test_museum_search_modal_timeout_does_not_edit_gallery_with_modal(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        modal = source.split("class _MuseumSearchModal", 1)[1].split(
            "def build_upgrade_confirmation_embed", 1
        )[0]
        timeout = modal.split("async def on_timeout", 1)[1]
        self.assertIn("must not attempt to edit a message with a Modal as its View", timeout)
        self.assertNotIn("_localized_message_edit(", timeout)

    def test_search_modal_timeouts_never_pass_a_modal_as_a_message_view(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        modal_names = (
            "_MuseumSearchModal", "_InventorySearchModal",
            "_IndexNameSearchModal", "_TeamCharacterSearchModal",
            "_UnlockNameSearchModal",
        )
        for index, name in enumerate(modal_names):
            start = source.index(f"class {name}")
            later = [source.find(f"class {other}", start + 1) for other in modal_names[index + 1:]]
            ends = [position for position in later if position >= 0]
            block = source[start:min(ends)] if ends else source[start:]
            self.assertNotIn("_localized_message_edit(message, _view_locale(self), view=self)", block)

    def test_build_search_modal_reports_missing_or_expired_picker_message(self):
        source = (ROOT / "museum" / "build_view.py").read_text(encoding="utf-8")
        modal = source.split("class _BuildSearchModal", 1)[1].split(
            "class BuildCharacterPickerView", 1
        )[0]
        self.assertIn('message = getattr(self.picker, "message", None)', modal)
        self.assertIn("The character picker is no longer available.", modal)
        self.assertIn("The character picker could not be refreshed.", modal)
        self.assertIn("await interaction.followup.send(", modal)


if __name__ == "__main__":
    unittest.main()


    def test_owner_panel_exposes_runtime_and_knowledge_diagnostics(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        owner_view = source.split("class OwnerSecretView", 1)[1].split(
            "async def _build_owner_health_embed", 1
        )[0]
        self.assertIn("async def runtime_health", owner_view)
        self.assertIn("async def knowledge_intelligence", owner_view)
        self.assertIn('label="Runtime Health"', owner_view)
        self.assertIn('label="Knowledge Intelligence"', owner_view)
        self.assertIn('name="🩺 Operations & Knowledge Intelligence"', source)
        for command_name in ("admin_health", "admin_knowledge"):
            self.assertIn(f'name="{command_name}"', source)
        self.assertIn("if not await _is_bot_owner(ctx.author):", source)
        health = source.split("async def _build_owner_health_embed", 1)[1].split(
            "async def _build_owner_knowledge_embed", 1
        )[0]
        self.assertIn("remote_conflict_detected", health)
        self.assertIn("push_blocked", health)
        knowledge = source.split("async def _build_owner_knowledge_embed", 1)[1].split(
            "def _build_owner_secret_embed", 1
        )[0]
        self.assertIn("integrity_audit", knowledge)
        self.assertIn("list_proposals", knowledge)
        self.assertNotIn('item["question"]', knowledge)


    def test_owner_panel_exposes_read_only_maintenance_audit_and_watchdog(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        owner_view = source.split("class OwnerSecretView", 1)[1].split(
            "async def _collect_owner_maintenance_report", 1
        )[0]
        self.assertIn("async def maintenance_audit", owner_view)
        self.assertIn('label="Maintenance Audit"', owner_view)
        self.assertIn('name="admin_maintenance"', source)
        self.assertIn("maintenance_watchdog.start()", source)
        self.assertIn("audit_runtime", source)
        maintenance = (ROOT / "museum" / "maintenance.py").read_text(encoding="utf-8")
        self.assertIn("def audit_runtime(", maintenance)
        self.assertNotIn("os.remove(", maintenance)
        self.assertNotIn("os.replace(", maintenance)
        self.assertNotIn("shutil.copy", maintenance)
