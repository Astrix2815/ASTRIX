import ast
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class SharedUiErrorCoverageTests(unittest.TestCase):
    def test_core_and_community_discord_surfaces_use_shared_error_bases(self):
        expected = {
            "bot.py": {
                "RosterSearchModal": "AstrixModal",
                "RosterPaginatorView": "AstrixView",
                "OwnerSecretView": "AstrixView",
                "SuggestionModal": "AstrixModal",
                "HelpMenuView": "AstrixLayoutView",
            },
            "museum/community.py": {
                "AnswerFeedbackView": "AstrixView",
                "GameRoleView": "AstrixView",
                "NotificationRoleView": "AstrixView",
            },
            "museum/community_reports.py": {
                "ReportModal": "AstrixModal",
                "ReportLaunchView": "AstrixView",
                "PulseView": "AstrixView",
            },
        }
        for relative_path, classes in expected.items():
            tree = ast.parse((ROOT / relative_path).read_text(encoding="utf-8"))
            declarations = {
                node.name: node
                for node in ast.walk(tree)
                if isinstance(node, ast.ClassDef)
            }
            for class_name, expected_base in classes.items():
                with self.subTest(path=relative_path, class_name=class_name):
                    self.assertIn(class_name, declarations)
                    bases = [ast.unparse(base) for base in declarations[class_name].bases]
                    self.assertIn(expected_base, bases)


if __name__ == "__main__":
    unittest.main()
