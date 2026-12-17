import ast
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class OwnerCommandFeedbackTests(unittest.TestCase):
    def test_owner_bypasses_only_the_gameplay_category_gate(self):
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
        calls = [
            ast.unparse(node)
            for node in ast.walk(check)
            if isinstance(node, ast.Call)
        ]
        owner_check = next(
            index for index, call in enumerate(calls)
            if call == "self.bot.is_owner(ctx.author)"
        )
        category_check = next(
            index for index, call in enumerate(calls)
            if call == "is_allowed_gameplay_channel(ctx.channel)"
        )
        self.assertLess(owner_check, category_check)
        rendered = ast.unparse(check)
        self.assertIn("command_name.startswith('admin_')", rendered)
        self.assertIn("await self.bot.is_owner(ctx.author)", rendered)
        self.assertIn("return False", rendered)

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
