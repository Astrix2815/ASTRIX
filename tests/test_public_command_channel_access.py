import unittest
from types import SimpleNamespace

from museum.config import is_allowed_gameplay_channel


class PublicCommandChannelAccessTests(unittest.TestCase):
    def test_commands_are_not_bound_to_developer_guild_category_ids(self):
        channels = (
            SimpleNamespace(id=1, category_id=1582431406850834674),
            SimpleNamespace(id=2, category_id=1576850144614289548),
            SimpleNamespace(id=3, category_id=999999999999999999),
            SimpleNamespace(id=4, category_id=None),
            SimpleNamespace(
                id=5,
                category_id=None,
                parent=SimpleNamespace(category_id=999999999999999999),
            ),
        )
        for channel in channels:
            with self.subTest(channel_id=channel.id):
                self.assertTrue(is_allowed_gameplay_channel(channel))

    def test_commands_remain_available_when_discord_channel_context_is_missing(self):
        # Some interaction checks run before Discord has hydrated channel data.
        # Missing optional channel metadata must not turn public commands into
        # an installation-specific feature.
        self.assertTrue(is_allowed_gameplay_channel(None))

    def test_missing_bot_permissions_and_server_only_errors_have_actionable_feedback(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "bot.py").read_text(encoding="utf-8")
        self.assertIn("ASTRIX is missing required permissions: {permissions}", source)
        self.assertIn("This command must be used inside a server, not in a DM.", source)
        self.assertIn("missing_permissions", source)

    def test_unknown_prefix_command_returns_localized_public_suggestions(self):
        from pathlib import Path
        from museum.i18n import ui_text
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        source = (Path(__file__).resolve().parents[1] / "bot.py").read_text(
            encoding="utf-8"
        )
        handler = source.split("@bot.event\nasync def on_command_error", 1)[1].split(
            "if __name__ == \"__main__\":", 1
        )[0]
        block = handler.split("if isinstance(error, commands.CommandNotFound):", 1)[1].split(
            "if isinstance(error, commands.NotOwner):", 1
        )[0]
        self.assertIn("bot.walk_commands()", block)
        self.assertIn("get_close_matches", block)
        self.assertIn('getattr(current, "hidden", False)', block)
        self.assertIn("discord.AllowedMentions.none()", block)
        self.assertIn("a help", block)
        self.assertNotIn("return\n", block[:120])
        import ast
        tree = ast.parse(source)
        error_handler = next(
            node for node in tree.body
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "on_command_error"
        )
        suggestion_append = next(
            node for node in ast.walk(error_handler)
            if isinstance(node, ast.AugAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "message"
        )
        self.assertIsInstance(suggestion_append.value, ast.BinOp)
        self.assertEqual(suggestion_append.value.left.value, "\n")
        lookup_function = next(
            node for node in tree.body
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "_send_character_lookup"
        )
        hint_assignment = next(
            node for node in ast.walk(lookup_function)
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "hint"
                    for target in node.targets)
        )
        self.assertEqual(hint_assignment.value.body.left.value, "\n")
        self.assertEqual(hint_assignment.value.orelse.left.value, "\n")

        unknown = "❓ I don't recognize `a {command}`. Run `a help` to browse available commands."
        closest = "Closest matches: {suggestions}"
        for locale in SELECTABLE_LANGUAGE_CODES[1:]:
            with self.subTest(locale=locale):
                self.assertNotEqual(ui_text(locale, unknown), unknown)
                self.assertNotEqual(ui_text(locale, closest), closest)

    def test_museum_and_arcade_cogs_have_no_developer_category_gate(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        for relative in ("museum/cog.py", "museum/extra_cog.py", "museum/activities.py"):
            source = (root / relative).read_text(encoding="utf-8")
            with self.subTest(module=relative):
                self.assertNotIn("is_allowed_gameplay_channel", source)
                self.assertNotIn(
                    "Gameplay commands are only available in the designated ASTRIX game categories.",
                    source,
                )
                self.assertNotIn("two gameplay categories", source)

    def test_prefix_and_slash_check_errors_are_never_silently_dropped(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "bot.py").read_text(encoding="utf-8")
        app_handler = source.split("@bot.tree.error\nasync def on_app_command_error", 1)[1].split(
            "@bot.event\nasync def on_command_error", 1
        )[0]
        prefix_handler = source.split("@bot.event\nasync def on_command_error", 1)[1].split(
            "if __name__ == \"__main__\":", 1
        )[0]

        self.assertIn("app_commands.TransformerError", app_handler)
        self.assertIn("app_commands.CheckFailure", app_handler)
        self.assertIn('error.__class__.__name__ == "BotMissingPermissions"', app_handler)
        self.assertIn('error.__class__.__name__ == "NoPrivateMessage"', app_handler)
        self.assertIn("❌ Invalid input. See", app_handler)
        self.assertIn("❌ You don't have permission to use this command.", app_handler)
        self.assertIn("commands.CheckFailure", prefix_handler)
        self.assertIn('error.__class__.__name__ == "BotMissingPermissions"', prefix_handler)
        self.assertIn('error.__class__.__name__ == "NoPrivateMessage"', prefix_handler)
        self.assertIn("❌ You don't have permission to use this command.", prefix_handler)
        self.assertNotIn("if isinstance(error, commands.CheckFailure):\n    return", prefix_handler)


if __name__ == "__main__":
    unittest.main()
