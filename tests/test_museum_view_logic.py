import unittest

from museum.cog import MuseumGame
from museum.views import InventoryView, MuseumView


class MuseumViewFilteringTests(unittest.TestCase):
  def test_gallery_and_display_count_only_include_curios_and_armaments(self):
    class FakeCog:
      artifact_pool = {
          "A Character": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
          "A Standalone Relic": {"section": "Relics", "game": "GI", "rarity": "Legendary"},
          "A Curio": {"section": "Curios", "game": "GI", "rarity": "Epic"},
          "An Armament": {"section": "Armaments", "game": "HSR", "rarity": "Legendary"},
      }

    player = {
        "completed": [
            "A Character", "A Standalone Relic", "A Curio", "An Armament"
        ],
        "displayed": ["A Character", "A Curio"],
    }
    view = MuseumView(FakeCog(), 123, player, display_name="Tester")

    self.assertEqual(view._get_displayed(), ["A Curio", "An Armament"])
    self.assertEqual(view._get_active_displayed(), ["A Curio"])


  def test_museum_filters_by_type_game_and_rarity(self):
    class FakeCog:
      artifact_pool = {
          "Curio Alpha": {"section": "Curios", "game": "GI", "rarity": "Epic"},
          "Weapon Beta": {"section": "Armaments", "game": "HSR", "rarity": "Legendary"},
          "Character Gamma": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
      }

    view = MuseumView(
        FakeCog(), 123,
        {"completed": ["Curio Alpha", "Weapon Beta", "Character Gamma"], "displayed": []},
    )
    view.category_filter = "Armaments"
    self.assertEqual(view._get_displayed(), ["Weapon Beta"])
    view.category_filter = "All"
    view.game_filter = "GI"
    self.assertEqual(view._get_displayed(), ["Curio Alpha"])
    view.game_filter = "All"
    view.tier_filter = "Epic"
    self.assertEqual(view._get_displayed(), ["Curio Alpha"])

  def test_inventory_groups_owned_armaments_curios_and_geodes(self):
    class FakeCog:
      artifact_pool = {
          "Curio Alpha": {"section": "Curios", "game": "GI", "rarity": "Epic"},
          "Weapon Beta": {"section": "Armaments", "game": "HSR", "rarity": "Legendary"},
          "Character Gamma": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
          "Relic Delta": {"section": "Relics", "game": "GI", "rarity": "Mythic"},
      }

    player = {
        "completed": ["Curio Alpha", "Weapon Beta", "Character Gamma", "Relic Delta"],
        "coins": 100,
        "astral_shards": 5,
        "stones": {"rough": 2, "astral": 1, "primordial": 0},
        "fragments": {},
        "owned_items": [],
        "consumables": {},
    }
    view = InventoryView(FakeCog(), 123, player)
    self.assertEqual([x["name"] for x in view._get_category_entries()], ["Weapon Beta"])
    view.category = "curios"
    self.assertEqual([x["name"] for x in view._get_category_entries()], ["Curio Alpha"])
    view.category = "geodes"
    geodes = view._get_category_entries()
    self.assertEqual({x["quantity"] for x in geodes}, {1, 2})
    self.assertIn("Rough Geode Stone", {x["name"] for x in geodes})

  def test_museum_auto_curate_and_synergy_exclude_characters_and_standalone_relics(self):
    cog = object.__new__(MuseumGame)
    cog.artifact_pool = {
        "Curio Alpha": {"section": "Curios", "game": "GI", "rarity": "Epic"},
        "Weapon Beta": {"section": "Armaments", "game": "HSR", "rarity": "Legendary"},
        "Character Gamma": {"section": "Characters", "game": "AE", "rarity": "Mythic"},
        "Relic Delta": {"section": "Relics", "game": "ZZZ", "rarity": "Mythic"},
    }
    cog._get_team_buffs = lambda player: {"synergy_flat": 0.0}
    cog._has_active_item = lambda player, item_id: True
    player = {
        "museum_lv": 1,
        "completed": ["Curio Alpha", "Weapon Beta", "Character Gamma", "Relic Delta"],
        "displayed": ["Curio Alpha", "Character Gamma", "Relic Delta"],
    }

    self.assertEqual(cog._compute_synergy(player), 1.0)
    cog._auto_curate_displays(player)
    self.assertEqual(set(player["displayed"]), {"Curio Alpha", "Weapon Beta"})
    self.assertNotIn("Character Gamma", player["displayed"])
    self.assertNotIn("Relic Delta", player["displayed"])

if __name__ == "__main__":
  unittest.main()
