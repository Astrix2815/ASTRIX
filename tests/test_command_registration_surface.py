import ast
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


def _registered_names(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call):
                continue
            func = decorator.func
            if not isinstance(func, ast.Attribute):
                continue
            if func.attr not in {"hybrid_command", "hybrid_group", "command"}:
                continue
            name = next(
                (
                    kw.value.value
                    for kw in decorator.keywords
                    if kw.arg == "name" and isinstance(kw.value, ast.Constant)
                ),
                node.name.removesuffix("_cmd"),
            )
            names.append((name, func.attr, node.name))
    return names


class CommandRegistrationSurfaceTests(unittest.TestCase):
    def test_museum_extensions_do_not_register_duplicate_primary_names(self):
        files = [
            ROOT / "museum" / "cog.py",
            ROOT / "museum" / "extra_cog.py",
        ]
        registered = [entry for path in files for entry in _registered_names(path)]
        by_name = {}
        for name, kind, function in registered:
            by_name.setdefault(name, []).append((kind, function))
        duplicates = {
            name: owners for name, owners in by_name.items() if len(owners) > 1
        }
        self.assertFalse(duplicates, f"Duplicate command registrations: {duplicates}")

    def test_team_parent_owns_the_interactive_view_and_team_subcommands(self):
        main = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        extra = (ROOT / "museum" / "extra_cog.py").read_text(encoding="utf-8")
        self.assertNotIn('name="teamview"', main)
        self.assertIn('name="team"', extra)
        self.assertIn('aliases=["party", "squad", "teamview", "teamui"]', extra)
        self.assertIn('name="teamview"', extra)
        self.assertIn("async def teamview_slash_cmd", extra)
        for child in ("set", "equip", "unequip", "clear"):
            self.assertIn(f'@team_cmd.command(\n      name="{child}"', extra)
        self.assertIn("cog._auto_equip_best_armaments, player, team_only=True", extra)

    def test_core_museum_commands_remain_prefix_and_slash_hybrid_commands(self):
        main = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        extra = (ROOT / "museum" / "extra_cog.py").read_text(encoding="utf-8")
        bot_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        for command in ("unlock", "index", "crack", "profile", "redeem"):
            self.assertIn(f'name="{command}"', main)
        self.assertIn('aliases=["guide", "manual"]', bot_source)
        self.assertIn('@bot.tree.command(name="guide"', bot_source)
        self.assertIn("async def help_cmd", bot_source)
        self.assertNotIn('name="guide"', extra)
        self.assertIn("@commands.hybrid_command(", main)
        self.assertIn("@commands.hybrid_group(", extra)

    def test_museum_guide_uses_section_accessory_actions(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        help_view = source.split("class HelpMenuView", 1)[1].split(
            '@bot.hybrid_command(', 1
        )[0]
        self.assertIn("class HelpMenuView(AstrixLayoutView):", source)
        self.assertIn("discord.ui.Section(", help_view)
        self.assertIn("accessory=button", help_view)
        self.assertIn("MUSEUM_CATEGORIES", help_view)
        self.assertIn("museum_collection", help_view)
        self.assertIn("museum_team", help_view)
        self.assertIn("Quick start", help_view)
        self.assertIn("a start", help_view)
        self.assertIn("a daily", help_view)
        self.assertIn("a quest", help_view)
        self.assertIn("a index", help_view)
        self.assertIn("a unlock", help_view)
        self.assertIn("View syntax", help_view)
        self.assertIn("Command format", help_view)

    def test_owner_health_reports_neon_and_verified_backup_without_secrets(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        health = source.split("async def _build_owner_health_embed", 1)[1].split(
            "async def _build_owner_knowledge_embed", 1
        )[0]
        for field in ("Neon PostgreSQL", "Private Backup Verification",
                      "postgres_ready", "github_last_push_sha256",
                      "github_last_push_players", "github_last_push_at"):
            self.assertIn(field, health)
        self.assertIn('bool(getattr(storage, "database_url", ""))', health)
        self.assertIn("Neon durable store + JSON working snapshot", health)
        self.assertIn("Read source: **Local JSON snapshot**", health)
        self.assertNotIn("database_url}", health)
        self.assertNotIn("postgresql://", health)

    def test_help_center_covers_registered_public_commands_added_in_recent_audit(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        help_view = source.split("class HelpMenuView", 1)[1].split(
            '@bot.hybrid_command(', 1
        )[0]
        for command in (
            '"collection"', '"timezone"', '"pulse"',
            '"servercheck"', '"community"', '"a redeem <code>"',
            '"a rolepanel (a notificationroles)"',
        ):
            self.assertIn(command, help_view)
        self.assertIn('"redeem", False', help_view)
        self.assertIn('aliases=["guide", "manual"]', source)
        self.assertIn('@bot.tree.command(name="guide"', source)
        self.assertIn('"rolepanel", True', help_view)
        self.assertIn('"museum_community"', help_view)
        self.assertIn("Community Assistant & Privacy", help_view)
        self.assertIn("Untagged messages are answered only in the configured assistant channel", help_view)
        self.assertIn("external AI sharing requires separate consent", help_view)
        self.assertEqual(help_view.count('"a vote (a vt)"'), 1)
        self.assertIn(
            '("a recommend", "Compare your owned Armaments with your restored Characters. No character name is needed.", "recommend", True)',
            help_view,
        )

    def test_museum_help_labels_are_unique_and_quest_has_one_home(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        block = source.split("MUSEUM_COMMANDS = {", 1)[1].split(
            "\n  def __init__", 1
        )[0]
        labels = []
        for line in block.splitlines():
            row = line.strip()
            if row.startswith('("') and '",' in row:
                labels.append(row.split('",', 1)[0][2:])
        self.assertEqual(len(labels), len(set(labels)))
        self.assertEqual(block.count('("a quest",'), 1)
        self.assertIn('("a quest", "View daily quests and claim completed rewards.", "quest", True)', block)

    def test_nine_category_museum_guide_is_translated_in_every_active_ui_language(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn(
            "Nine short categories for gameplay, collection, community tools and every Museum system.",
            source,
        )
        from museum.help_i18n import HELP_PHRASES
        phrase = "Nine short categories for gameplay, collection, community tools and every Museum system."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertTrue(HELP_PHRASES.get(locale, {}).get(phrase, "").strip())


    def test_active_language_policy_and_help_navigation_translation_coverage(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES, FUTURE_LANGUAGE_CODES
        from museum.help_i18n import HELP_PHRASES

        self.assertEqual(
            SELECTABLE_LANGUAGE_CODES,
            ("en", "vi", "ja", "zh-CN", "hi", "ko"),
        )
        self.assertEqual(FUTURE_LANGUAGE_CODES, ("es", "fr", "de"))
        phrases = (
            "Quick start",
            "First time here? Follow this path:",
            "Create your profile → claim daily rewards → complete quests → browse the global Index → view your own collection.",
            "Choose a system below. Each section explains its features and opens the relevant commands.",
            "Pick a system to see its commands and what each one does.",
            "Run executes a command that needs no extra input. View syntax shows the exact format for commands that require arguments.",
            "Command format",
            "Replace the placeholders, then send the command in chat.",
            "View syntax",
            "🎮 Game Build Data · 5 games",
            "Open your Curio-only Museum and manage displayed Curios.",
            "Open ASTRIX's curated cross-game Build Archive. For game-specific character data, use a hsr, a gi, a wuwa, a zzz or a ae.",
            "This page is for game-specific character Build Data. Use a build in the Museum Guide for ASTRIX's curated cross-game archive.",
            "07 / Interactive & Phone Mode",
            "Open the Hub, choose language, set your timezone and toggle Phone Mode.",
            "Open Phone Mode settings, or use `a phone on/off` to switch layouts immediately.",
        )
        for locale in SELECTABLE_LANGUAGE_CODES[1:]:
            with self.subTest(locale=locale):
                translations = HELP_PHRASES.get(locale, {})
                for phrase in phrases:
                    self.assertTrue(
                        translations.get(phrase, "").strip(),
                        f"Missing active Help translation: {locale} / {phrase}",
                    )
        for locale in FUTURE_LANGUAGE_CODES:
            self.assertNotIn(locale, SELECTABLE_LANGUAGE_CODES)

    def test_per_game_build_data_help_buttons_run_the_roster_command(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        help_view = source.split("class HelpMenuView", 1)[1].split(
            '@bot.hybrid_command(', 1
        )[0]
        build = help_view.split('if self.mode == "build":', 1)[1].split(
            'if self.mode == "suggestions":', 1
        )[0]
        self.assertIn('f"a {alias} [name]"', build)
        for command in ("hsr", "gi", "wuwa", "zzz", "ae"):
            with self.subTest(command=command):
                self.assertIn(f'("{command}",', build)
        self.assertIn("lambda i, cmd=alias: self._run_command(i, cmd)", build)
        self.assertNotIn('"Usage"', build)
        self.assertIn('"Run"', build)


    def test_private_ai_memory_manager_is_registered_and_discoverable(self):
        community = (ROOT / "museum" / "community.py").read_text(encoding="utf-8")
        bot_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        help_i18n = (ROOT / "museum" / "help_i18n.py").read_text(encoding="utf-8")

        self.assertIn('@app_commands.command(name="memory"', community)
        self.assertIn("class PrivateMemoryModal(AstrixModal)", community)
        self.assertIn("await self._send_private_ui(", community)
        self.assertIn('("/memory", "Open the private /memory manager', bot_source)
        self.assertIn("Use this slash command from Discord's command picker.", bot_source)
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertIn(f'"{locale}":', help_i18n)
        self.assertIn("Open the private /memory manager to view, save, update or delete AI notes and control external AI sharing.", help_i18n)

    def test_help_center_finishes_private_command_button_interactions(self):
        bot_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        help_view = bot_source.split("class HelpMenuView", 1)[1].split(
            '@bot.hybrid_command(', 1
        )[0]
        for command in ("report", "reports", "runtime_errors", "community memory", "community knowledge"):
            with self.subTest(command=command):
                self.assertIn(f'"{command}"', help_view)
        self.assertIn("await defer_interaction(interaction, ephemeral=True, thinking=True)", help_view)
        self.assertIn("interaction.followup.send(", help_view)
        self.assertIn(
            "This command sends private details or a report form to your DMs.",
            help_view,
        )
        self.assertIn("The command was run. See its response in the current channel.", help_view)
        run_block = help_view.split("await command.invoke(ctx)", 1)[1].split(
            "except Exception as exc:", 1
        )[0]
        self.assertIn("if command_name in private_commands:", run_block)
        self.assertIn("else:", run_block)
        self.assertLess(
            run_block.index("else:"),
            run_block.index("await interaction.followup.send("),
        )

    def test_private_help_acknowledgement_is_localized_in_all_ui_languages(self):
        from museum.help_i18n import HELP_PHRASES

        phrase = "This command sends private details or a report form to your DMs. Check your DMs; if they are closed, follow the private-delivery notice in the channel."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertIn(phrase, HELP_PHRASES.get(locale, {}))
                self.assertTrue(HELP_PHRASES[locale][phrase].strip())

    def test_geode_view_exposes_all_stone_types_and_buy_crack_actions(self):
        config = (ROOT / "museum" / "config.py").read_text(encoding="utf-8")
        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        cog = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        for stone in ("rough", "astral", "primordial"):
            self.assertIn(f'"{stone}": {{', config)
        geode_view = views.split("class GeodeView", 1)[1].split(
            "class MuseumShopView", 1
        )[0]
        self.assertIn("def _on_stone_select", geode_view)
        self.assertIn("def _on_count_select", geode_view)
        self.assertIn("def _on_buy", geode_view)
        self.assertIn("def _on_crack", geode_view)
        self.assertIn("Context.from_interaction", geode_view)
        self.assertIn("last_crack_at", geode_view)
        self.assertIn("effective_count = min(self.crack_count, owned)", geode_view)
        self.assertIn("GeodeSectionView(self, ctx.author.id, player, data=data)", cog)

    def test_unlock_places_entry_selection_before_pagination(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        unlock = source.split("class UnlockedCollectionView", 1)[1]
        self.assertIn('"Select an item to view details; select it again to hide"', unlock)
        self.assertIn('"Select unlocked item to view image & detail..."', unlock)
        self.assertIn("options=entry_options,\n          row=3,", unlock)
        self.assertIn("disabled=(self.page <= 0),\n        row=4,", unlock)


    def test_arcade_primary_command_is_a_arcade_and_slash_arcade(self):
        source = (ROOT / "museum" / "activities.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        arcade_groups = []
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                func = decorator.func
                if isinstance(func, ast.Attribute) and func.attr == "hybrid_group":
                    name = next((kw.value.value for kw in decorator.keywords
                                 if kw.arg == "name" and isinstance(kw.value, ast.Constant)), None)
                    aliases = next((kw.value for kw in decorator.keywords if kw.arg == "aliases"), None)
                    if name == "arcade":
                        arcade_groups.append((node.name, aliases))
        self.assertEqual(len(arcade_groups), 1, "Exactly one /arcade hybrid group must be registered.")
        function_name, aliases = arcade_groups[0]
        self.assertEqual(function_name, "activities")
        self.assertIsInstance(aliases, ast.List)
        alias_values = {item.value for item in aliases.elts if isinstance(item, ast.Constant)}
        self.assertIn("ar", alias_values, "The short prefix alias a ar must open the same Arcade hub.")
        self.assertEqual(alias_values, {"ar"}, "Only a ar may remain as a prefix alias; legacy command aliases must be removed.")
        self.assertIn("name=\"arcade\"", source)
        self.assertIn("a arcade", source)
        bot_help = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn("/arcade", bot_help)
        self.assertIn("a arcade", bot_help)
        self.assertNotIn("a activities", bot_help)
        self.assertNotIn("a activity", bot_help)
        self.assertNotIn("a mini", bot_help)


    def test_arcade_help_covers_every_public_player_command(self):
        bot_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        help_view = bot_source.split("class HelpMenuView", 1)[1].split(
            '@bot.hybrid_command(', 1
        )[0]
        expected_rows = (
            '"a arcade (a ar)"',
            '"a arcade top"',
            '"a arcade weekly"',
            '"a arcade exchange"',
            '"a arcade cosmetics"',
            '"a arcade cosmetic_buy"',
            '"a arcade cosmetic_equip"',
            '"a arcade cosmetic_unequip"',
            '"a arcade season"',
            '"a arcade history"',
        )
        for row in expected_rows:
            with self.subTest(row=row):
                self.assertIn(row, help_view)

        # Help's Run buttons resolve qualified command paths through bot.get_command().
        for qualified_name in (
            '"arcade"', '"arcade top"', '"arcade weekly"',
            '"arcade cosmetics"', '"arcade season"', '"arcade history"',
        ):
            with self.subTest(command=qualified_name):
                self.assertIn(qualified_name, help_view)

        self.assertIn(
            "coins|fragments|shards|rough|astral|mythic", help_view
        )
        self.assertIn("Easy / Medium / Hard / Impossible", help_view)
        self.assertIn("a arcade season claim", help_view)
        self.assertIn("a arcade season top", help_view)
        activities_block = help_view.split('"museum_activities": (', 1)[1].split(
            "\n      ),", 1
        )[0]
        arcade_rows = [
            line for line in activities_block.splitlines()
            if line.lstrip().startswith('("a arcade')
        ]
        self.assertLessEqual(
            len(arcade_rows), 10,
            "Keep Arcade Help rows within the Discord Components V2 budget.",
        )
        self.assertIn("Nine short categories for gameplay", bot_source)
        self.assertNotIn('"activities", True)', help_view)
        self.assertNotIn("arcade admin", help_view)

    def test_arcade_help_copy_is_translated_for_all_five_non_english_locales(self):
        from museum.help_i18n import HELP_PHRASES

        phrases = (
            "Nine short categories for gameplay, collection, community tools and every Museum system.",
            "Play four skill games, track daily and weekly scores, earn Astral Points and collect seasonal cosmetics.",
            "Open the private ASTRAL ARCADE: choose Memory, Cipher, Geode Expedition or Astral Raid, then Easy / Medium / Hard / Impossible. Each game has one reward-eligible attempt per day; unlimited Practice Mode gives no rewards. Use /arcade for a private session.",
            "View the lifetime Astral Activities Hall of Explorers leaderboard.",
            "View this week's Astral Activities leaderboard.",
            "Usage: a arcade exchange <coins|fragments|shards|rough|astral|mythic> [amount] [target] — exchange spendable AP for limited weekly resources. Fragment exchanges require an exact Index entry name; weekly AP and resource caps apply.",
            "Browse the Arcade cosmetic shop and preview available frames, badges and titles.",
            "Usage: a arcade cosmetic_buy <item_id> — purchase an available cosmetic with spendable AP.",
            "Usage: a arcade cosmetic_equip <item_id> — equip an owned frame, badge or title.",
            "Usage: a arcade cosmetic_unequip <frame|badge|title> — remove the equipped cosmetic of that type.",
            "View your current four-week Arcade season and Season Score. Use a arcade season claim to collect reached reward milestones, or a arcade season top to view the current season ranking.",
            "Review your recent AP exchanges and cosmetic purchases.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertIn(phrase, HELP_PHRASES.get(locale, {}))


    def test_help_distinguishes_team_equip_from_resonance_equipweapon(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        help_view = source.split("class HelpMenuView", 1)[1].split(
            '@bot.hybrid_command(', 1
        )[0]
        self.assertIn('"a team equip"', help_view)
        self.assertIn('"a team unequip"', help_view)
        self.assertIn('"a equipweapon (a eqw)"', help_view)
        self.assertIn('"a unequipweapon (a uqw)"', help_view)
        self.assertNotIn('"a team equip (a eqw)"', help_view)
        self.assertNotIn('"a team unequip (a uqw)"', help_view)
        self.assertIn('"equipweapon", False', help_view)
        self.assertIn('"unequipweapon", False', help_view)

        from museum.help_i18n import HELP_PHRASES
        phrases = (
            "Equip a restored Armament from your Team editor. Usage: a team equip <character> | <armament>.",
            "Remove an Armament from your Team. Usage: a team unequip <character>.",
            "Equip an owned Armament with ASTRAL RESONANCE compatibility checks. A Signature or Primary Fit may activate a Character Bond. Usage: a equipweapon <character> | <armament>.",
            "Unequip an Armament from a Character. Usage: a unequipweapon <character>.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertTrue(HELP_PHRASES.get(locale, {}).get(phrase, "").strip())

    def test_every_runnable_help_action_resolves_to_a_registered_command(self):
        bot_source = (ROOT / "bot.py").read_text(encoding="utf-8")
        bot_tree = ast.parse(bot_source, filename="bot.py")
        help_class = next(
            node for node in bot_tree.body
            if isinstance(node, ast.ClassDef) and node.name == "HelpMenuView"
        )
        assignment = next(
            node for node in help_class.body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "MUSEUM_COMMANDS"
                for target in node.targets
            )
        )
        registered = set()
        sources = (
            "bot.py",
            "museum/cog.py",
            "museum/extra_cog.py",
            "museum/activities.py",
            "museum/community.py",
            "museum/community_reports.py",
        )
        for relative in sources:
            tree = ast.parse(
                (ROOT / relative).read_text(encoding="utf-8"),
                filename=relative,
            )
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for decorator in node.decorator_list:
                    if not isinstance(decorator, ast.Call):
                        continue
                    func = decorator.func
                    if not isinstance(func, ast.Attribute) or func.attr not in {
                        "command", "hybrid_command", "hybrid_group", "group"
                    }:
                        continue
                    name = next(
                        (
                            keyword.value.value
                            for keyword in decorator.keywords
                            if keyword.arg == "name"
                            and isinstance(keyword.value, ast.Constant)
                            and isinstance(keyword.value.value, str)
                        ),
                        node.name,
                    )
                    registered.add(name)
                    aliases = next(
                        (
                            keyword.value
                            for keyword in decorator.keywords
                            if keyword.arg == "aliases"
                        ),
                        None,
                    )
                    if isinstance(aliases, (ast.List, ast.Tuple)):
                        registered.update(
                            item.value for item in aliases.elts
                            if isinstance(item, ast.Constant)
                            and isinstance(item.value, str)
                        )

        missing = []
        for category in assignment.value.values:
            if not isinstance(category, (ast.Tuple, ast.List)):
                continue
            for row in category.elts:
                if not isinstance(row, (ast.Tuple, ast.List)) or len(row.elts) < 4:
                    continue
                command = row.elts[2]
                runnable = row.elts[3]
                if not (
                    isinstance(command, ast.Constant)
                    and isinstance(command.value, str)
                    and isinstance(runnable, ast.Constant)
                    and runnable.value is True
                ):
                    continue
                leaf = command.value.split()[-1]
                if leaf not in registered:
                    missing.append(command.value)
        self.assertEqual(sorted(set(missing)), [])


if __name__ == "__main__":
    unittest.main()
