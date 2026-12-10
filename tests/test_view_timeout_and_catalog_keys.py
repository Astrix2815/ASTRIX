import ast
import pathlib
import re
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class ViewTimeoutCoverageTests(unittest.TestCase):
  def test_every_discord_view_disables_controls_on_timeout(self):
    source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
    classes = list(re.finditer(r"^class\\s+(\\w+)\\(discord\\.ui\\.View\\):", source, re.MULTILINE))
    self.assertGreaterEqual(len(classes), 11)
    missing = []
    for index, match in enumerate(classes):
      end = classes[index + 1].start() if index + 1 < len(classes) else len(source)
      body = source[match.start():end]
      if not re.search(r"^  async def on_timeout\\(", body, re.MULTILINE):
        missing.append(match.group(1))
    self.assertEqual(missing, [], f"Views without timeout cleanup: {missing}")


class CharacterDescriptionKeyTests(unittest.TestCase):
  def test_character_description_dictionary_has_no_duplicate_literal_keys(self):
    source = (ROOT / "museum" / "catalog.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    target = next(
        node for node in tree.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(name, ast.Name) and name.id == "CHARACTER_DESCRIPTIONS"
            for name in node.targets
        )
    )
    keys = [
        key.value for key in target.value.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    ]
    duplicates = sorted({key for key in keys if keys.count(key) > 1})
    self.assertEqual(duplicates, [])


if __name__ == "__main__":
  unittest.main()
