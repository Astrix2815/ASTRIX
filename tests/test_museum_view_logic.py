import unittest

from museum.cog import MuseumGame
from museum.views import (
    InventoryView, MuseumUpgradeConfirmView, MuseumView,
    build_upgrade_confirmation_embed,
)
from museum.i18n import ui_text




class MuseumUpgradeLocalizationTests(unittest.TestCase):
  def test_upgrade_action_menu_is_localized_for_every_supported_ui_language(self):
    for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
      with self.subTest(locale=locale):
        self.assertNotEqual(ui_text(locale, "More Actions"), "More Actions")
        self.assertNotEqual(ui_text(locale, "Auto-Curate: ON"), "Auto-Curate: ON")
        self.assertNotEqual(
            ui_text(locale, "Auto-Upgrade Engine: OFF"),
            "Auto-Upgrade Engine: OFF",
        )
        self.assertNotEqual(ui_text(locale, "Reset filters"), "Reset filters")
        self.assertNotEqual(
            ui_text(locale, "Open More Actions to manage automation passes."),
            "Open More Actions to manage automation passes.",
        )


class MuseumViewFilteringTests(unittest.TestCase):
  def test_gallery_and_display_count_only_include_curios(self):
    class FakeCog:
      artifact_pool = {
          "A Character": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
          "A Standalone Relic": {"section": "Relics", "game": "GI", "rarity": "Legendary"},
          "A Curio": {"id": "CUR-001", "category": "The Starbound Atlas", "section": "Curios", "game": "ASTRIX", "rarity": "Common"},
          "An Armament": {"section": "Armaments", "game": "HSR", "rarity": "Legendary"},
      }

    player = {
        "completed": [
            "A Character", "A Standalone Relic", "A Curio", "An Armament"
        ],
        "displayed": ["A Character", "A Curio"],
    }
    view = MuseumView(FakeCog(), 123, player, display_name="Tester")

    self.assertEqual(view._get_displayed(), ["A Curio"])
    self.assertEqual(view._get_active_displayed(), ["A Curio"])
    selectors = [
        item for item in view.children
        if hasattr(item, "options") and item.row in {0, 1}
    ]
    self.assertEqual(len(selectors), 2)
    for selector in selectors:
      self.assertLessEqual(
          sum(bool(option.default) for option in selector.options),
          selector.max_values,
      )


  def test_displayed_curios_are_prioritized_on_the_first_gallery_page(self):
    class FakeCog:
      artifact_pool = {
          "A Restored Curio": {
              "id": "CUR-001", "category": "The Starbound Atlas",
              "section": "Curios", "game": "ASTRIX",
          },
          "Z Displayed Curio": {
              "id": "CUR-002", "category": "The Starbound Atlas",
              "section": "Curios", "game": "ASTRIX",
          },
          "B Restored Curio": {
              "id": "CUR-003", "category": "The Starbound Atlas",
              "section": "Curios", "game": "ASTRIX",
          },
      }
    player = {
        "completed": ["A Restored Curio", "B Restored Curio", "Z Displayed Curio"],
        "displayed": ["Z Displayed Curio"],
    }
    view = MuseumView(FakeCog(), 123, player, display_name="Tester")
    self.assertEqual(
        view._get_displayed(),
        ["Z Displayed Curio", "A Restored Curio", "B Restored Curio"],
    )
    view.sort_order = "za"
    self.assertEqual(
        view._get_displayed(),
        ["Z Displayed Curio", "B Restored Curio", "A Restored Curio"],
    )

  def test_phone_banner_features_the_curio_the_player_actually_displays(self):
    class FakeCog:
      artifact_pool = {
          "The Atlas of Dying Stars": {
              "id": "CUR-001", "category": "The Starbound Atlas",
              "section": "Curios", "game": "ASTRIX", "rarity": "Common",
              "description": "The first archive Curio.",
          },
          "The Celestial Meridian": {
              "id": "CUR-002", "category": "The Starbound Atlas",
              "section": "Curios", "game": "ASTRIX", "rarity": "Rare",
              "description": "The Curio selected for this exhibition.",
          },
      }

    player = {
        "museum_lv": 1,
        "completed": ["The Atlas of Dying Stars", "The Celestial Meridian"],
        "displayed": ["The Celestial Meridian"],
        "language": "en",
    }
    view = MuseumView(FakeCog(), 123, player, display_name="Tester")
    view.phone_mode = True
    from museum import stitch_renderers as R
    original = R.render_museum_banner
    captured = {}
    def capture(*args, **kwargs):
      captured["name"] = args[1]
      captured["info"] = args[2]
      return original(*args, **kwargs)
    R.render_museum_banner = capture
    try:
      artwork = view._build_museum_banner(player, view._get_displayed(), 3, 1.0)
      self.assertEqual(captured["name"], "The Celestial Meridian")
      self.assertEqual(captured["info"]["id"], "CUR-002")
      artwork.close()
    finally:
      R.render_museum_banner = original

  def test_phone_banner_falls_back_to_first_restored_curio_when_none_is_displayed(self):
    class FakeCog:
      artifact_pool = {
          "The Celestial Meridian": {
              "id": "CUR-002", "category": "The Starbound Atlas",
              "section": "Curios", "game": "ASTRIX", "rarity": "Rare",
              "description": "A restored archive Curio.",
          },
      }
    player = {
        "museum_lv": 1, "completed": ["The Celestial Meridian"],
        "displayed": [], "language": "en",
    }
    view = MuseumView(FakeCog(), 123, player, display_name="Tester")
    view.phone_mode = True
    from museum import stitch_renderers as R
    original = R.render_museum_banner
    captured = {}
    def capture(*args, **kwargs):
      captured["name"] = args[1]
      return original(*args, **kwargs)
    R.render_museum_banner = capture
    try:
      artwork = view._build_museum_banner(player, view._get_displayed(), 3, 1.0)
      self.assertEqual(captured["name"], "The Celestial Meridian")
      artwork.close()
    finally:
      R.render_museum_banner = original

  def test_museum_payload_composes_banner_and_gallery_into_one_image(self):
    class FakeCog:
      artifact_pool = {
          "The Atlas of Dying Stars": {
              "id": "CUR-001", "category": "The Starbound Atlas",
              "section": "Curios", "game": "ASTRIX", "rarity": "Common",
              "description": "A map of vanished constellations.",
          }
      }

    player = {
        "museum_lv": 1, "completed": ["The Atlas of Dying Stars"],
        "displayed": ["The Atlas of Dying Stars"], "language": "en",
        "owned_items": [],
    }
    view = MuseumView(FakeCog(), 123, player, display_name="Tester")
    embed, files = view.build_payload()

    self.assertEqual([item.filename for item in files], ["astrix_museum_exhibition.jpg"])
    self.assertIsNone(embed.image.url)
    self.assertEqual(len(files), 1)
    item = files[0]
    from PIL import Image
    item.fp.seek(0)
    with Image.open(item.fp) as composed:
      self.assertEqual(composed.width, 1200)
      self.assertGreater(composed.height, 360)
    item.close()

  def test_museum_filters_by_type_game_and_rarity(self):
    class FakeCog:
      artifact_pool = {
          "Curio Alpha": {"id": "CUR-001", "category": "The Starbound Atlas", "section": "Curios", "game": "ASTRIX", "rarity": "Common"},
          "Weapon Beta": {"section": "Armaments", "game": "HSR", "rarity": "Legendary"},
          "Character Gamma": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
      }

    view = MuseumView(
        FakeCog(), 123,
        {"completed": ["Curio Alpha", "Weapon Beta", "Character Gamma"], "displayed": []},
    )
    view.category_filter = "The Starbound Atlas"
    self.assertEqual(view._get_displayed(), ["Curio Alpha"])
    view.category_filter = "All"
    self.assertEqual(view._get_displayed(), ["Curio Alpha"])

  def test_inventory_groups_owned_armaments_curios_and_geodes(self):
    class FakeCog:
      artifact_pool = {
          "Curio Alpha": {"id": "CUR-001", "category": "The Starbound Atlas", "section": "Curios", "game": "ASTRIX", "rarity": "Common"},
          "Weapon Beta": {"section": "Armaments", "game": "HSR", "rarity": "Legendary"},
          "Character Gamma": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
          "Relic Delta": {"section": "Relics", "game": "GI", "rarity": "Mythic"},
          "Old Game Curio": {"id": "HSR-CURIO-OLD", "section": "Curios", "game": "HSR", "rarity": "Legendary"},
      }

    player = {
        "completed": ["Curio Alpha", "Weapon Beta", "Character Gamma", "Relic Delta", "Old Game Curio"],
        "coins": 100,
        "astral_shards": 5,
        "stones": {"rough": 2, "astral": 1, "primordial": 0},
        "fragments": {"Curio Alpha": 2, "Character Gamma": 1, "Old Game Curio": 1},
        "owned_items": [],
        "consumables": {},
    }
    view = InventoryView(FakeCog(), 123, player)
    self.assertEqual([x["name"] for x in view._get_category_entries()], ["Weapon Beta"])
    view.category = "curios"
    self.assertEqual([x["name"] for x in view._get_category_entries()], ["Curio Alpha"])
    view.category = "fragments"
    self.assertEqual(
        {x["name"] for x in view._get_category_entries()},
        {"Curio Alpha", "Character Gamma"},
    )
    view.category = "geodes"
    geodes = view._get_category_entries()
    self.assertEqual({x["quantity"] for x in geodes}, {1, 2})
    self.assertIn("Rough Geode Stone", {x["name"] for x in geodes})

  def test_museum_auto_curate_and_synergy_exclude_characters_and_standalone_relics(self):
    cog = object.__new__(MuseumGame)
    cog.artifact_pool = {
        "Curio Alpha": {"id": "CUR-001", "category": "The Starbound Atlas", "section": "Curios", "game": "ASTRIX", "rarity": "Common"},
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
    self.assertEqual(set(player["displayed"]), {"Curio Alpha"})
    self.assertNotIn("Weapon Beta", player["displayed"])
    self.assertNotIn("Character Gamma", player["displayed"])
    self.assertNotIn("Relic Delta", player["displayed"])

  def test_museum_rejects_legacy_game_relics_even_when_section_is_curios(self):
    cog = object.__new__(MuseumGame)
    cog.artifact_pool = {
        "Old Game Relic": {"section": "Curios", "game": "HSR", "rarity": "Legendary"},
        "ASTRIX Curio": {
            "id": "CUR-001", "category": "The Starbound Atlas",
            "section": "Curios", "game": "ASTRIX", "rarity": "Common",
        },
    }
    self.assertEqual(
        cog._museum_eligible_names(["Old Game Relic", "ASTRIX Curio"]),
        ["ASTRIX Curio"],
    )

  def test_museum_upgrade_requires_owner_confirmation_and_shows_price(self):
    class FakeCog:
      artifact_pool = {}

      def _has_active_item(self, player, item_id):
        return bool(player.get("item_toggles", {}).get(item_id, False))

    player = {
        "museum_lv": 4,
        "coins": 9000,
        "completed": [],
        "displayed": [],
        "language": "en",
    }
    gallery = MuseumView(FakeCog(), 123, player, display_name="Tester")
    upgrade = next(
        item for item in gallery.children
        if getattr(item, "label", "").startswith("Upgrade")
    )
    self.assertIn("4,000 Coins", upgrade.label)
    excavation = next(
        item for item in gallery.children
        if getattr(item, "label", "").startswith("Excavation")
    )
    self.assertIn("800 Coins", excavation.label)
    self.assertEqual(upgrade.row, excavation.row)
    self.assertEqual(upgrade.row, 3)
    self.assertEqual(upgrade.style, __import__("discord").ButtonStyle.secondary)
    self.assertEqual(excavation.style, __import__("discord").ButtonStyle.secondary)
    desktop_row_four = [item for item in gallery.children if item.row == 4]
    self.assertEqual(len(desktop_row_four), 1)
    self.assertTrue(hasattr(desktop_row_four[0], "options"))
    self.assertEqual(
        {option.value for option in desktop_row_four[0].options},
        {"refresh"},
    )
    self.assertEqual(
        len([item for item in gallery.children if item.row == 2]),
        4,
    )
    self.assertEqual(
        len([item for item in gallery.children if item.row == 3]),
        3,
    )

    phone_gallery = MuseumView(
        FakeCog(), 123, {**player, "phone_mode": True}, display_name="Tester"
    )
    phone_upgrades = [
        item for item in phone_gallery.children
        if getattr(item, "label", "").startswith(("Upgrade", "Excavation"))
    ]
    self.assertEqual(len(phone_upgrades), 2)
    self.assertEqual({item.row for item in phone_upgrades}, {3})
    self.assertTrue(all(item.style == __import__("discord").ButtonStyle.secondary for item in phone_upgrades))
    phone_row_four = [item for item in phone_gallery.children if item.row == 4]
    self.assertEqual(len(phone_row_four), 1)
    more_menu = phone_row_four[0]
    self.assertTrue(hasattr(more_menu, "options"))
    self.assertEqual(
        {option.value for option in more_menu.options},
        {"refresh"},
    )
    managed_player = {
        **player,
        "phone_mode": True,
        "owned_items": ["auto_curate", "auto_upgrade"],
        "item_toggles": {"auto_curate": True, "auto_upgrade": False},
    }
    managed_phone = MuseumView(
        FakeCog(), 123, managed_player, display_name="Tester"
    )
    managed_menu = next(
        item for item in managed_phone.children
        if hasattr(item, "options") and item.row == 4
    )
    self.assertEqual(
        {option.value for option in managed_menu.options},
        {"toggle_auto_curate", "toggle_auto_upgrade", "curate", "refresh"},
    )
    self.assertEqual(
        len([item for item in managed_phone.children if item.row == 2]),
        4,
    )

    embed = build_upgrade_confirmation_embed("en", "museum", 4, 5, 4000, 9000)
    self.assertEqual(embed.title, "Confirm Museum Upgrade")
    self.assertIn("Lv. 4", embed.description)
    self.assertEqual([field.name for field in embed.fields], [
        "Upgrade Cost", "Balance After", "Upgrade Benefit",
    ])
    self.assertIn("7 Curios", embed.fields[2].value)
    self.assertFalse(embed.fields[0].inline)
    self.assertFalse(embed.fields[1].inline)
    self.assertIn("No Coins are spent", embed.footer.text)
    bulk_embed = build_upgrade_confirmation_embed(
        "en", "museum", 4, 7, 18000, 50000
    )
    self.assertEqual(bulk_embed.title, "Confirm Bulk Museum Upgrade")
    self.assertIn("Lv. 7", bulk_embed.description)
    self.assertIn("9 Curios", bulk_embed.fields[2].value)

    excavation_embed = build_upgrade_confirmation_embed(
        "en", "excavation", 1, 2, 800, 1200
    )
    self.assertEqual(excavation_embed.color.value, 0x5CE1E6)

    confirmation = MuseumUpgradeConfirmView(
        FakeCog(), 123, "en", expected_level=4
    )
    self.assertEqual(confirmation.timeout, 600)
    self.assertEqual(
        {item.label for item in confirmation.children},
        {"Confirm Upgrade", "Cancel"},
    )
    self.assertEqual(confirmation.expected_level, 4)
    excavation_confirmation = MuseumUpgradeConfirmView(
        FakeCog(), 123, "en", expected_level=2, upgrade_type="excavation"
    )
    self.assertEqual(excavation_confirmation.upgrade_type, "excavation")

if __name__ == "__main__":
  unittest.main()
