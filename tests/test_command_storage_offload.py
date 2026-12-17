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


if __name__ == "__main__":
    unittest.main()
