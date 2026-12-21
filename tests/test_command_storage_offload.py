import ast
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


def _parents(tree):
    result = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            result[child] = parent
    return result


class CommandStorageOffloadTests(unittest.TestCase):
    def test_async_museum_methods_do_not_call_sync_save_loader_directly(self):
        source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        parents = _parents(tree)
        violations = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not isinstance(func, ast.Attribute) or func.attr != "_load_saves":
                continue
            current = parents.get(node)
            enclosing_function = None
            while current is not None:
                if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                    enclosing_function = current
                    break
                current = parents.get(current)
            if not isinstance(enclosing_function, ast.AsyncFunctionDef):
                continue
            # Quest claim is separately converted in the interaction-storage
            # PR; this branch keeps that independent change isolated.
            if enclosing_function.name == "_claim_all":
                continue
            violations.append(
                f"{enclosing_function.name}:{node.lineno}"
            )
        self.assertEqual(violations, [])

    def test_read_only_phone_and_menu_commands_use_player_snapshots(self):
        source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")

        menu = source.split("async def menu_cmd", 1)[1].split(
            "\n  @commands.hybrid_command", 1
        )[0]
        self.assertIn("_load_player_snapshot", menu)
        self.assertNotIn("self._load_saves", menu)
        self.assertIn("_language=player.get(\\"language\\", \\"en\\")", menu)

        phone = source.split("async def phone_cmd", 1)[1].split(
            "\n  @commands.hybrid_command", 1
        )[0]
        self.assertIn("if selected in enable_modes | disable_modes:", phone)
        self.assertIn("_load_player_snapshot", phone)
        self.assertIn("await self._save_data(data)", phone)

        bot_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        for method_name, next_method in (
            ("async def _open_language", "async def _open_hub"),
            ("async def _open_hub", "async def _open_suggestion"),
        ):
            method = bot_source.split(method_name, 1)[1].split(
                next_method, 1
            )[0]
            self.assertIn("_astrix_player_snapshot_for_async", method)
            self.assertNotIn("cog._load_saves", method)
    def test_phone_and_help_hubs_receive_the_loaded_player_locale(self):
        bot_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        help_hub = bot_source.split("async def _open_hub", 1)[1].split(
            "async def _open_suggestion", 1
        )[0]
        self.assertIn('language=player.get("language", "en")', help_hub)

        cog_source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        phone_command = cog_source.split("async def phone_cmd", 1)[1].split(
            "\n  @commands.hybrid_command", 1
        )[0]
        self.assertIn("language=language", phone_command)
        self.assertIn("_language=language", phone_command)

        phone_source = (ROOT / "museum" / "phone_mode.py").read_text(encoding="utf-8")
        self.assertIn("language=locale", phone_source)
        self.assertIn("language=self.language", phone_source)
        open_hub = phone_source.split("async def open_visual_hub", 1)[1].split(
            '@discord.ui.button(label="Turn Phone Mode ON"', 1
        )[0]
        self.assertLess(
            open_hub.index("locale = normalize_language"),
            open_hub.index("hub = MuseumHubView"),
        )
        self.assertIn("self.cog._load_player_snapshot", open_hub)
        self.assertNotIn("self.cog._load_saves", open_hub)

    def test_shop_open_uses_the_player_snapshot_already_loaded_by_command_or_hub(self):
        cog_source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        shop_command = cog_source.split("async def shop_cmd", 1)[1].split(
            "\n  @commands.hybrid_command", 1
        )[0]
        self.assertIn("view.build_embed(refresh=False)", shop_command)

        views_source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        shop_route = views_source.split('elif destination == "shop":', 1)[1].split(
            'elif destination == "team":', 1
        )[0]
        self.assertIn("target_view.build_embed(refresh=False)", shop_route)

    def test_phone_mode_view_callbacks_offload_sync_save_reads(self):
        source = (ROOT / "museum" / "phone_mode.py").read_text(encoding="utf-8")
        tree = ast.parse(source, filename="museum/phone_mode.py")
        parents = _parents(tree)
        violations = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not isinstance(func, ast.Attribute) or func.attr != "_load_saves":
                continue
            current = parents.get(node)
            owner = None
            offloaded = False
            while current is not None:
                if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) and owner is None:
                    owner = current
                if (
                    isinstance(current, ast.Call)
                    and isinstance(current.func, ast.Attribute)
                    and current.func.attr == "to_thread"
                    and isinstance(current.func.value, ast.Name)
                    and current.func.value.id == "asyncio"
                ):
                    offloaded = True
                current = parents.get(current)
            if isinstance(owner, ast.AsyncFunctionDef) and not offloaded:
                violations.append(f"{owner.name}:{node.lineno}")
        self.assertEqual(violations, [])

    def test_search_modals_reuse_parent_locale_without_storage_lookups(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        for class_name in (
            "_MuseumSearchModal",
            "_InventorySearchModal",
            "_TeamArmamentSearchModal",
            "_TeamCharacterSearchModal",
        ):
            modal = next(
                node for node in ast.walk(tree)
                if isinstance(node, ast.ClassDef) and node.name == class_name
            )
            init = next(
                node for node in modal.body
                if isinstance(node, ast.FunctionDef) and node.name == "__init__"
            )
            self.assertNotIn("_saved_locale", ast.unparse(init), class_name)
        team = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.ClassDef) and node.name == "SectionedTeamView"
        )
        init = next(
            node for node in team.body
            if isinstance(node, ast.FunctionDef) and node.name == "__init__"
        )
        self.assertNotIn("_saved_locale", ast.unparse(init))

    def test_geode_command_reuses_existing_snapshot_when_building_view(self):
        views_source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        views_tree = ast.parse(views_source)
        geode = next(
            node for node in ast.walk(views_tree)
            if isinstance(node, ast.ClassDef) and node.name == "GeodeSectionView"
        )
        init = next(
            node for node in geode.body
            if isinstance(node, ast.FunctionDef) and node.name == "__init__"
        )
        rendered = ast.unparse(init)
        self.assertIn("self._render(data)", rendered)
        self.assertIn("normalize_language(self.player.get('language', 'en'))", rendered)
        self.assertNotIn("_saved_locale", rendered)
        cog_source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        self.assertEqual(cog_source.count("GeodeSectionView(self, ctx.author.id, player, data=data)"), 2)

    def test_museum_hub_uses_loaded_locale_without_constructor_save_reads(self):
        views_source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        views_tree = ast.parse(views_source)
        hub = next(
            node for node in ast.walk(views_tree)
            if isinstance(node, ast.ClassDef) and node.name == "MuseumHubView"
        )
        rebuild = next(
            node for node in ast.walk(hub)
            if isinstance(node, ast.FunctionDef) and node.name == "_rebuild_controls"
        )
        self.assertNotIn("self.cog._load_saves()", ast.unparse(rebuild))
        cog_source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        self.assertIn("language=player.get(\"language\", \"en\")", cog_source)

    def test_application_command_error_ack_precedes_runtime_telemetry(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        handler = next(
            node for node in tree.body
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "on_app_command_error"
        )
        rendered = ast.unparse(handler)
        self.assertLess(
            rendered.index("await defer_interaction"),
            rendered.index("await _record_runtime_error"),
        )
        self.assertIn("interaction.followup.send", rendered)


    def test_extra_team_commands_offload_registry_and_save_io(self):
        source = (ROOT / "museum" / "extra_cog.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        parents = _parents(tree)
        violations = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Attribute):
                continue
            if node.attr not in {"_load_saves", "_sync_character_registry"}:
                continue
            current = parents.get(node)
            offloaded = False
            while current is not None:
                if (
                    isinstance(current, ast.Call)
                    and isinstance(current.func, ast.Attribute)
                    and current.func.attr == "to_thread"
                    and isinstance(current.func.value, ast.Name)
                    and current.func.value.id == "asyncio"
                ):
                    offloaded = True
                    break
                current = parents.get(current)
            if not offloaded:
                violations.append(f"{node.attr}:{node.lineno}")
        self.assertEqual(violations, [])

    def test_help_render_and_navigation_never_block_on_sync_save_reads(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        help_view = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.ClassDef) and node.name == "HelpMenuView"
        )
        methods = {
            node.name: node for node in help_view.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        for method_name in ("__init__", "_render"):
            rendered = ast.unparse(methods[method_name])
            self.assertNotIn("_load_saves", rendered)
            self.assertNotIn("_locale(", rendered)
        switch = ast.unparse(methods["_switch"])
        self.assertLess(switch.index("defer_interaction(interaction)"), switch.index("_astrix_locale_for_async"))
        self.assertIn("interaction.edit_original_response", switch)
        self.assertIn('aliases=["guide", "manual"]', source)
        guide_slash = next(
            node for node in tree.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "guide_slash_cmd"
        )
        guide_slash_source = ast.unparse(guide_slash)
        self.assertLess(
            guide_slash_source.index("defer_interaction(interaction, thinking=True)"),
            guide_slash_source.index("_astrix_locale_for_async"),
        )
        self.assertIn("wait=True", guide_slash_source)


    def test_resonance_commands_prepare_registry_off_loop_before_catalog_lookups(self):
        source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        for method_name, lookup in (
            ("equipweapon_cmd", "self._find_pool_entry"),
            ("unequipweapon_cmd", "self._find_pool_entry"),
            ("recommend_cmd", "self.get_unlocked_armaments"),
        ):
            with self.subTest(command=method_name):
                method = source.split(f"async def {method_name}", 1)[1].split(
                    "\n  @commands.", 1
                )[0]
                self.assertIn("await asyncio.to_thread(self._sync_character_registry)", method)
                self.assertIn(lookup, method)
                self.assertLess(
                    method.index("await asyncio.to_thread(self._sync_character_registry)"),
                    method.index(lookup),
                )

        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        hub = views.split("async def _open_destination", 1)[1].split(
            "async def _open_language", 1
        )[0]
        self.assertIn("await asyncio.to_thread(self.cog._sync_character_registry)", hub)
        self.assertLess(
            hub.index("await asyncio.to_thread(self.cog._sync_character_registry)"),
            hub.index("self.cog.get_unlocked_characters(player)"),
        )

    def test_async_registry_rebuilds_are_always_offloaded(self):
        violations = []
        for relative in ("museum/cog.py", "museum/extra_cog.py"):
            source = (ROOT / relative).read_text(encoding="utf-8")
            tree = ast.parse(source, filename=relative)
            parents = _parents(tree)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Attribute) or node.attr != "_sync_character_registry":
                    continue
                current = parents.get(node)
                owner = None
                offloaded = False
                while current is not None:
                    if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) and owner is None:
                        owner = current
                    if (
                        isinstance(current, ast.Call)
                        and isinstance(current.func, ast.Attribute)
                        and current.func.attr == "to_thread"
                        and isinstance(current.func.value, ast.Name)
                        and current.func.value.id == "asyncio"
                    ):
                        offloaded = True
                    current = parents.get(current)
                if isinstance(owner, ast.AsyncFunctionDef) and not offloaded:
                    violations.append(f"{relative}:{owner.name}:{node.lineno}")
        self.assertEqual(violations, [])

    def test_async_bot_save_and_backup_file_reads_are_offloaded(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        parents = _parents(tree)
        violations = []
        watched = {"_load_saves", "admin_make_backup_file"}
        for node in ast.walk(tree):
            if not isinstance(node, ast.Attribute) or node.attr not in watched:
                continue
            current = parents.get(node)
            owner = None
            offloaded = False
            while current is not None:
                if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) and owner is None:
                    owner = current
                if (
                    isinstance(current, ast.Call)
                    and isinstance(current.func, ast.Attribute)
                    and current.func.attr == "to_thread"
                    and isinstance(current.func.value, ast.Name)
                    and current.func.value.id == "asyncio"
                ):
                    offloaded = True
                current = parents.get(current)
            if isinstance(owner, ast.AsyncFunctionDef) and not offloaded:
                violations.append(f"{owner.name}:{node.attr}:{node.lineno}")
        self.assertEqual(violations, [])


    def test_team_dashboard_skips_save_when_opening_is_read_only(self):
        source = (ROOT / "museum" / "extra_cog.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        helper = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "_build_team_dashboard"
        )
        rendered = ast.unparse(helper)
        self.assertIn("before_player = copy.deepcopy(data.get(player_key))", rendered)
        self.assertIn("if data.get(player_key) != before_player", rendered)
        self.assertLess(
            rendered.index("if data.get(player_key) != before_player"),
            rendered.index("await cog._save_data(data)"),
        )


    def test_build_and_weapon_reuse_the_loaded_player_locale(self):
        source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        for command in ("weapon_cmd", "build_cmd"):
            with self.subTest(command=command):
                method = source.split(f"async def {command}", 1)[1].split(
                    "\n  @commands.", 1
                )[0]
                self.assertIn("player_locale =", method)
                self.assertIn("_language=player_locale", method)


    def test_build_archive_reuses_snapshot_and_offloads_artwork_lookup(self):
        cog_source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        for command in ("weapon_cmd", "build_cmd"):
            with self.subTest(command=command):
                method = cog_source.split(f"async def {command}", 1)[1].split(
                    "\n  @commands.", 1
                )[0]
                self.assertIn("player_snapshot =", method)
                self.assertIn("await asyncio.to_thread(", method)
                self.assertIn("_resolve_build_artwork", method)
                self.assertIn("player_snapshot=player_snapshot", method)

        view_source = (ROOT / "museum" / "build_view.py").read_text(encoding="utf-8")
        view_tree = ast.parse(view_source)
        build_view = next(
            node for node in ast.walk(view_tree)
            if isinstance(node, ast.ClassDef) and node.name == "BuildGuideView"
        )
        init = next(
            node for node in build_view.body
            if isinstance(node, ast.FunctionDef) and node.name == "__init__"
        )
        payload = next(
            node for node in build_view.body
            if isinstance(node, ast.FunctionDef) and node.name == "build_payload"
        )
        self.assertIn("player_snapshot", ast.unparse(init))
        self.assertIn("self._pending_player_snapshot", ast.unparse(init))
        self.assertIn("self._pending_player_snapshot", ast.unparse(payload))
        self.assertNotIn("_load_saves()", ast.unparse(init))
        self.assertIn("_load_player_snapshot", ast.unparse(payload))

        picker_init = next(
            node for node in ast.walk(view_tree)
            if isinstance(node, ast.ClassDef) and node.name == "BuildCharacterPickerView"
        )
        picker_init_method = next(
            node for node in picker_init.body
            if isinstance(node, ast.FunctionDef) and node.name == "__init__"
        )
        self.assertNotIn("_load_saves()", ast.unparse(picker_init_method))
        self.assertIn("player_snapshot", ast.unparse(picker_init_method))

        bot_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        lookup = bot_source.split("async def _send_character_lookup", 1)[1].split(
            '@bot.hybrid_command(', 1
        )[0]
        self.assertIn("await asyncio.to_thread(\n        get_recommendations", lookup)
        self.assertIn("await asyncio.to_thread(\n      _resolve_build_artwork", lookup)
        self.assertIn("await asyncio.to_thread(\n      _find_character_file", lookup)
        self.assertIn("_astrix_player_snapshot_for_async", bot_source)
        self.assertIn("player_snapshot=player_snapshot", lookup)
        self.assertIn("await asyncio.to_thread(\n                    _resolve_build_artwork", view_source)
        self.assertIn("await asyncio.to_thread(\n                    self.cog._load_player_snapshot", view_source)


    def test_read_only_commands_reuse_loaded_locale(self):
        source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")

        def command(name):
            return source.split(f"async def {name}", 1)[1].split(
                "\n  @commands.", 1
            )[0]

        language = command("language_cmd")
        self.assertIn("_language=language", language)

        timezone = command("timezone_command")
        now_branch = timezone.split('if parts and parts[0].casefold() in {"now", "time", "show"}:', 1)[1].split(
            "if not parts:", 1
        )[0]
        self.assertEqual(now_branch.count("self._load_saves"), 1)
        self.assertIn("_language=language", now_branch)

        geode = command("geode_cmd")
        self.assertIn("_language=player.get(\"language\", \"en\")", geode)

        event = command("event_cmd")
        self.assertIn("_language=language", event)

        recommend = command("recommend_cmd")
        self.assertIn("_language=language", recommend)

        synergy = command("synergy_cmd")
        self.assertIn("_language=normalize_language(viewer_player.get(\"language\"))", synergy)


if __name__ == "__main__":
    unittest.main()
