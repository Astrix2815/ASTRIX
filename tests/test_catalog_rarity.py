import unittest

from museum.catalog import get_canonical_character_rarity, required_fragments_for_entry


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


  def test_character_fragment_cost_scales_with_rarity(self):
    self.assertIn(
        required_fragments_for_entry("Yanqing", {"section": "Characters", "rarity": "Common"}),
        range(15, 26),
    )
    self.assertIn(
        required_fragments_for_entry("Bronya", {"section": "Characters", "rarity": "Epic"}),
        range(50, 76),
    )
    self.assertIn(
        required_fragments_for_entry("Acheron", {"section": "Characters", "rarity": "Mythic"}),
        range(150, 221),
    )

  def test_same_tier_characters_can_have_different_stable_costs(self):
    names = ["Acheron", "Castorice", "Sparkle", "Robin", "Jing Yuan"]
    costs = {
        required_fragments_for_entry(name, {"section": "Characters", "rarity": "Mythic"})
        for name in names
    }
    self.assertGreater(len(costs), 1)
    self.assertEqual(
        required_fragments_for_entry("Acheron", {"section": "Characters", "rarity": "Mythic"}),
        required_fragments_for_entry("Acheron", {"section": "Characters", "rarity": "Mythic"}),
    )

  def test_armaments_keep_the_existing_three_fragment_requirement(self):
    self.assertEqual(
        required_fragments_for_entry("Signature Weapon", {"section": "Armaments", "rarity": "Mythic"}),
        3,
    )


if __name__ == "__main__":
  unittest.main()
