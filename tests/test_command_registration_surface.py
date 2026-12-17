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
        self.assertIn('name="teamview"', main)
        self.assertIn('name="team"', extra)
        for child in ("set", "equip", "unequip", "clear"):
            self.assertIn(f'@team_cmd.command(\n      name="{child}"', extra)
        self.assertIn("cog._auto_equip_best_armaments(player, team_only=True)", extra)

    def test_core_museum_commands_remain_prefix_and_slash_hybrid_commands(self):
        main = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        extra = (ROOT / "museum" / "extra_cog.py").read_text(encoding="utf-8")
        for command in ("unlock", "index", "crack", "profile", "redeem"):
            self.assertIn(f'name="{command}"', main)
        self.assertIn('name="guide"', extra)
        self.assertIn("@commands.hybrid_command(", main)
        self.assertIn("@commands.hybrid_command(", extra)

    def test_museum_guide_uses_section_accessory_actions(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        help_view = source.split("class HelpMenuView", 1)[1].split(
            '@bot.hybrid_command(name="help"', 1
        )[0]
        self.assertIn("class HelpMenuView(AstrixLayoutView):", source)
        self.assertIn("discord.ui.Section(", help_view)
        self.assertIn("accessory=button", help_view)
        self.assertIn("MUSEUM_CATEGORIES", help_view)
        self.assertIn("museum_collection", help_view)
        self.assertIn("museum_team", help_view)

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
            '@bot.hybrid_command(name="help"', 1
        )[0]
        for command in (
            '"guide"', '"collection"', '"timezone"', '"pulse"',
            '"servercheck"', '"community"',
        ):
            self.assertIn(command, help_view)
        self.assertIn('"museum_community"', help_view)
        self.assertIn("Community Assistant & Privacy", help_view)
        self.assertIn("Untagged messages are answered only in the configured assistant channel", help_view)
        self.assertIn("external AI sharing requires separate consent", help_view)
        self.assertEqual(help_view.count('"a vote (a vt)"'), 1)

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


if __name__ == "__main__":
    unittest.main()
