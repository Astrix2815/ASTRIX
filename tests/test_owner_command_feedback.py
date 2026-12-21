import ast
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class OwnerCommandFeedbackTests(unittest.TestCase):
    def test_public_museum_cog_check_is_channel_agnostic_and_admin_commands_keep_owner_guards(self):
        source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        museum_game = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "MuseumGame"
        )
        check = next(
            node for node in museum_game.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "cog_check"
        )
        rendered = ast.unparse(check)
        self.assertIn("return True", rendered)
        self.assertNotIn("is_allowed_gameplay_channel", rendered)
        admin_methods = [
            node for node in museum_game.body
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name.startswith("admin_")
            and any(
                "command" in ast.unparse(decorator.func)
                for decorator in node.decorator_list
                if isinstance(decorator, ast.Call)
            )
        ]
        self.assertTrue(admin_methods, "Expected registered owner-only Museum admin commands")
        for method in admin_methods:
            with self.subTest(command=method.name):
                decorators = [ast.unparse(item) for item in method.decorator_list]
                self.assertIn("commands.is_owner()", decorators)

    def test_owner_only_prefix_denial_is_not_silently_swallowed(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        handler = next(
            node for node in tree.body
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "on_command_error"
        )
        code = ast.unparse(handler)
        self.assertIn("commands.CommandNotFound", code)
        self.assertIn("commands.NotOwner", code)
        self.assertIn("This command is restricted to the ASTRIX bot owner", code)
        self.assertIn("OWNER_ID", code)
        self.assertIn("BOT_OWNER_ID", code)
        self.assertNotIn("(commands.CommandNotFound, commands.NotOwner)", code)


if __name__ == "__main__":
    unittest.main()
