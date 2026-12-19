import ast
import pathlib
import re
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class ViewTimeoutCoverageTests(unittest.TestCase):
  def test_every_discord_view_disables_controls_on_timeout(self):
    source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
    classes = list(re.finditer(r"^class\s+(\w+)\((?:discord\.ui\.View|discord\.ui\.LayoutView|AstrixView|AstrixLayoutView)\):", source, re.MULTILINE))
    self.assertGreaterEqual(len(classes), 11)
    missing = []
    for index, match in enumerate(classes):
      end = classes[index + 1].start() if index + 1 < len(classes) else len(source)
      body = source[match.start():end]
      if not re.search(r"^  async def on_timeout\(", body, re.MULTILINE):
        missing.append(match.group(1))
    self.assertEqual(missing, [], f"Views without timeout cleanup: {missing}")


class BotViewTimeoutCoverageTests(unittest.TestCase):
  def test_roster_and_owner_panels_disable_controls_on_timeout(self):
    source = (ROOT / "bot.py").read_text(encoding="utf-8")
    for class_name in ("RosterPaginatorView", "OwnerSecretView"):
      with self.subTest(view=class_name):
        match = re.search(
            rf"^class\s+{class_name}\([^\n]+\):([\s\S]*?)(?=^class\s+|^def\s+|^async def\s+|\Z)",
            source,
            re.MULTILINE,
        )
        self.assertIsNotNone(match, f"Missing view {class_name}")
        self.assertRegex(match.group(1), r"async def on_timeout\(")
        self.assertIn("await _disable_bot_view_on_timeout(self)", match.group(1))
        self.assertIn("disable_view(view)", source)
        self.assertIn("await message.edit(view=view)", source)


class ActivitiesSessionReliabilityTests(unittest.TestCase):
  def test_activity_views_have_human_friendly_session_windows(self):
    source = (ROOT / "museum" / "activities.py").read_text(encoding="utf-8")
    expected = {
      # Every user-facing Arcade screen stays interactive for one hour.
      # Modals keep their own shorter submission window.
      "ActivitiesHub": 3600,
      "ActivityIntroView": 3600,
      "ActivityDifficultyView": 3600,
      "ActivityAnswerModal": 900,
      "ActivityGameView": 3600,
      "ActivityResultView": 3600,
      "RaidAnswerModal": 900,
      "RaidBattleView": 3600,
      "MemoryReadyView": 3600,
      "CosmeticShopView": 3600,
    }
    for class_name, seconds in expected.items():
      with self.subTest(view=class_name):
        match = re.search(
          rf"^class\s+{class_name}\([^\n]+\):([\s\S]*?)(?=^class\s+|^def\s+|^async def\s+|\Z)",
          source, re.MULTILINE,
        )
        self.assertIsNotNone(match, f"Missing view {class_name}")
        self.assertIn(f"timeout={seconds}", match.group(1))

  def test_raid_acknowledges_before_persisting_and_edits_deferred_response(self):
    source = (ROOT / "museum" / "activities.py").read_text(encoding="utf-8")
    raid = source.split("class RaidBattleView", 1)[1].split("class MemoryReadyView", 1)[0]
    self.assertIn("await defer_interaction(interaction, update_source=True)", raid)
    self.assertIn("await interaction.edit_original_response(", raid)


class DailyQuestInteractionReliabilityTests(unittest.TestCase):
  def test_claim_all_rejects_overlapping_callbacks(self):
    source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
    claim = source.split("async def _claim_all(self, interaction):", 1)[0]
    self.assertIn("@single_flight_view_callback", claim[-180:])
    self.assertIn("single_flight_view_callback", source)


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
