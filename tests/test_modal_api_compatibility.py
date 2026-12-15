"""Guard against deprecated discord.py TextInput.label usage in runtime modules."""
import ast
from pathlib import Path
import unittest


class ModalApiCompatibilityTests(unittest.TestCase):
    def test_runtime_text_inputs_use_label_components(self):
        root = Path(__file__).resolve().parents[1]
        sources = sorted(
            path for path in root.rglob("*.py")
            if not any(part in {".git", ".venv", "__pycache__"} for part in path.parts)
        )
        deprecated = []

        for source in sources:
            if not source.is_file():
                continue
            tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                function = node.func
                if not isinstance(function, ast.Attribute) or function.attr != "TextInput":
                    continue
                if any(keyword.arg == "label" for keyword in node.keywords):
                    deprecated.append(
                        f"{source.relative_to(root)}:{node.lineno}"
                    )

        self.assertEqual(
            deprecated,
            [],
            "Use discord.ui.Label(text=..., component=discord.ui.TextInput(...)) "
            "instead of the deprecated TextInput(label=...) argument.",
        )


if __name__ == "__main__":
    unittest.main()
