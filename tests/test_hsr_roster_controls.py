import ast
import unittest
from pathlib import Path


class HSRRosterControlTests(unittest.TestCase):
    def test_roster_buttons_do_not_send_custom_emoji_payloads(self):
        bot_path = Path(__file__).resolve().parents[1] / "bot.py"
        tree = ast.parse(bot_path.read_text(encoding="utf-8"))
        roster = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "RosterPaginatorView"
        )

        emoji_buttons = []
        for method in roster.body:
            if not isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in method.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                if not (
                    isinstance(decorator.func, ast.Attribute)
                    and decorator.func.attr == "button"
                ):
                    continue
                if any(keyword.arg == "emoji" for keyword in decorator.keywords):
                    emoji_buttons.append(method.name)

        self.assertEqual(
            emoji_buttons,
            [],
            "HSR roster buttons must not include emoji payloads that can make "
            "Discord reject the entire message.",
        )


if __name__ == "__main__":
    unittest.main()
