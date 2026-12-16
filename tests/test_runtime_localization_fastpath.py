import ast
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


def _module(path):
  return ast.parse(path.read_text(encoding="utf-8"))


def _function(tree, name):
  return next(
      node for node in ast.walk(tree)
      if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
  )


def _calls(node):
  return [
      call.func.id if isinstance(call.func, ast.Name)
      else call.func.attr if isinstance(call.func, ast.Attribute)
      else ""
      for call in ast.walk(node) if isinstance(call, ast.Call)
  ]


class RuntimeLocalizationFastPathTests(unittest.TestCase):
  def test_interaction_locale_lookup_is_offloaded_and_context_reused(self):
    tree = _module(ROOT / "bot.py")
    resolver = _function(tree, "_astrix_locale_for_async")
    self.assertIn("to_thread", _calls(resolver))
    sync_resolver = _function(tree, "_astrix_locale_for")
    self.assertIn("get", _calls(sync_resolver))  # ContextVar.get fast path

    install = _function(tree, "_install_interaction_localization")
    nested = {
        node.name: node
        for node in ast.walk(install)
        if isinstance(node, ast.AsyncFunctionDef)
    }
    for name in (
        "_send_message",
        "_edit_message",
        "_send_modal",
        "_edit_original_response",
        "_scheduled_task",
        "_modal_scheduled_task",
    ):
      self.assertIn(name, nested)
    # Every initial ACK route must be storage-free, including send_message,
    # edit_message and send_modal. Original-response edits happen after defer.
    for name in ("_send_message", "_edit_message", "_send_modal",
                 "_scheduled_task", "_modal_scheduled_task"):
      self.assertNotIn("_astrix_locale_for_async", _calls(nested[name]))
    self.assertIn("_astrix_locale_for_async", _calls(nested["_edit_original_response"]))
    self.assertIn("_astrix_locale_from_object", _calls(nested["_scheduled_task"]))
    self.assertIn("_astrix_locale_from_object", _calls(nested["_modal_scheduled_task"]))

  def test_context_send_avoids_duplicate_save_read(self):
    tree = _module(ROOT / "bot.py")
    context = _function(tree, "send")
    self.assertIn("to_thread", _calls(context))
    self.assertIn("getattr", _calls(context))
    self.assertIn("_astrix_language", {
        node.value for node in ast.walk(context)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    })

  def test_localized_command_response_resolves_locale_once(self):
    tree = _module(ROOT / "museum" / "cog.py")
    method = _function(tree, "_send_localized")
    self.assertIn("to_thread", _calls(method))
    attributes = {
        node.attr for node in ast.walk(method) if isinstance(node, ast.Attribute)
    }
    self.assertIn("_astrix_language", attributes)


if __name__ == "__main__":
  unittest.main()
