import unittest

from museum.catalog import get_canonical_character_rarity


class CanonicalCharacterRarityTests(unittest.TestCase):

  def test_acheron_is_always_mythic(self):
    self.assertEqual(get_canonical_character_rarity("Acheron"), "Mythic")

  def test_lookup_is_case_and_format_insensitive(self):
    self.assertEqual(get_canonical_character_rarity("SILVER WOLF"), "Mythic")
    self.assertEqual(get_canonical_character_rarity("Dan Heng • Imbibitor Lunae"), "Mythic")

  def test_known_epic_character_stays_epic(self):
    self.assertEqual(get_canonical_character_rarity("Bronya"), "Epic")

  def test_unknown_character_has_no_curated_override(self):
    self.assertIsNone(get_canonical_character_rarity("Unlisted Character"))


if __name__ == "__main__":
  unittest.main()
