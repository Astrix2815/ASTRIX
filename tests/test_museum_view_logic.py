import unittest

import discord

from museum.cog import MuseumGame
from museum.i18n import ui_text
from museum.views import (
    AchievementsView, GeodeSectionView, InventoryView, MuseumProgressionView,
    MuseumShopView, MuseumUpgradeConfirmView, MuseumView,
    MuseumIndexView, UnlockedCollectionView, SectionedIndexView, SectionedUnlockView,
    SectionedTeamView, TeamView,
    build_upgrade_confirmation_embed,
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

  def test_upgrade_center_is_compact_on_pc_and_stacked_on_phone(self):
    class FakeCog:
      artifact_pool = {}

    player = {
        "museum_lv": 4,
        "dig_lv": 1,
        "coins": 9000,
        "completed": [],
        "displayed": [],
        "owned_items": [],
        "item_toggles": {},
        "language": "en",
    }
    gallery = MuseumView(FakeCog(), 123, player, display_name="Tester")
    gallery_labels = {item.label for item in gallery.children if getattr(item, "label", None)}
    self.assertIn("Upgrades", gallery_labels)
    self.assertFalse(any(label.startswith("Excavation ·") for label in gallery_labels))
    self.assertFalse(any(label.startswith("Upgrade ·") for label in gallery_labels))
    self.assertFalse(any("LOCKED" in label for label in gallery_labels))
    gallery_buttons = {
        item.label: item
        for item in gallery.children
        if isinstance(item, discord.ui.Button) and isinstance(item.label, str)
    }
    self.assertEqual(gallery_buttons["Upgrades"].row, 3)
    pc_menu = next(
        item for item in gallery.children
        if isinstance(item, discord.ui.Select)
        and item.placeholder == "More Actions"
    )
    self.assertEqual(pc_menu.row, 4)
    self.assertIn("refresh", {option.value for option in pc_menu.options})
    self.assertFalse(any(
        isinstance(item, discord.ui.Button) and item.label == "Reset"
        for item in gallery.children
    ))

    phone_gallery = MuseumView(
        FakeCog(), 123, {**player, "phone_mode": True}, display_name="Tester"
    )
    phone_gallery_buttons = {
        item.label: item
        for item in phone_gallery.children
        if isinstance(item, discord.ui.Button) and isinstance(item.label, str)
    }
    self.assertEqual(phone_gallery_buttons["Search"].row, 2)
    phone_next = next(
        item for item in phone_gallery.children
        if isinstance(item, discord.ui.Button) and str(item.emoji).rstrip("\\ufe0f") == "▶"
    )
    self.assertEqual(phone_next.row, 2)
    self.assertEqual(phone_gallery_buttons["Upgrades"].row, 3)
    phone_menu = next(
        item for item in phone_gallery.children
        if isinstance(item, discord.ui.Select)
        and item.placeholder == "More Actions"
    )
    self.assertEqual(phone_menu.row, 4)
    self.assertIn("refresh", {option.value for option in phone_menu.options})
    self.assertNotIn("reset_filters", {option.value for option in phone_menu.options})

    phone_gallery.search_query = "star"
    phone_gallery._rebuild_controls()
    phone_menu = next(
        item for item in phone_gallery.children
        if isinstance(item, discord.ui.Select)
        and item.placeholder == "More Actions"
    )
    self.assertIn("reset_filters", {option.value for option in phone_menu.options})

    pc = MuseumProgressionView(FakeCog(), 123, player)
    pc_buttons = {item.label: item for item in pc.children if isinstance(item, discord.ui.Button)}
    self.assertIn("Upgrade Museum · 4,000 Coins", pc_buttons)
    self.assertIn("Upgrade Excavation · 800 Coins", pc_buttons)
    self.assertEqual(pc_buttons["Upgrade Museum · 4,000 Coins"].row, 0)
    self.assertEqual(pc_buttons["Upgrade Excavation · 800 Coins"].row, 0)
    self.assertEqual(pc_buttons["Refresh"].row, 0)
    self.assertEqual(pc_buttons["Close"].row, 0)
    self.assertIs(pc_buttons["Upgrade Museum · 4,000 Coins"].style, discord.ButtonStyle.secondary)
    self.assertIs(pc_buttons["Upgrade Excavation · 800 Coins"].style, discord.ButtonStyle.secondary)
    pc_embed = pc.build_embed()
    self.assertTrue(pc_embed.fields[0].inline)
    self.assertTrue(pc_embed.fields[1].inline)
    self.assertFalse(pc_embed.fields[2].inline)

    phone_player = {**player, "phone_mode": True}
    phone = MuseumProgressionView(FakeCog(), 123, phone_player)
    phone_buttons = {
        item.label: item
        for item in phone.children
        if isinstance(item, discord.ui.Button)
    }
    self.assertIn("Upgrade Museum", phone_buttons)
    self.assertIn("Upgrade Excavation", phone_buttons)
    self.assertEqual(phone_buttons["Upgrade Museum"].row, 0)
    self.assertEqual(phone_buttons["Upgrade Excavation"].row, 1)
    self.assertEqual(phone_buttons["Refresh"].row, 2)
    self.assertEqual(phone_buttons["Close"].row, 3)
    phone_embed = phone.build_embed()
    self.assertFalse(phone_embed.fields[0].inline)
    self.assertFalse(phone_embed.fields[1].inline)

  def test_upgrade_confirmation_embed_shows_cost_balance_and_no_charge(self):
    museum = build_upgrade_confirmation_embed("en", "museum", 4, 9000)
    self.assertEqual(museum.fields[0].name, "Upgrade Cost")
    self.assertEqual(museum.fields[0].value, "🪙 **4,000 Coins**")
    self.assertEqual(museum.fields[1].name, "Balance After")
    self.assertEqual(museum.fields[1].value, "**5,000 Coins**")
    self.assertEqual(museum.fields[2].name, "Upgrade Benefit")
    self.assertIn("6 → 7 Curios", museum.fields[2].value)
    self.assertIn("No Coins are spent until you confirm.", museum.footer.text)

    excavation = build_upgrade_confirmation_embed(
        "en", "excavation", 2, 6000
    )
    self.assertEqual(excavation.fields[0].value, "🪙 **1,600 Coins**")
    self.assertEqual(excavation.fields[1].value, "**4,400 Coins**")
    self.assertIn("expedition", excavation.fields[2].value.lower())

    bulk = build_upgrade_confirmation_embed(
        "en", "museum", 2, 20000, target_level=5
    )
    self.assertEqual(bulk.fields[0].value, "🪙 **9,000 Coins**")
    self.assertEqual(bulk.fields[1].value, "**11,000 Coins**")
    self.assertIn("4 → 7 Curios", bulk.fields[2].value)

  def test_upgrade_action_labels_are_localized_and_compact(self):
    source = "Upgrade Excavation · 79,200 Coins"
    for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
      translated = ui_text(locale, source)
      self.assertNotEqual(translated, source, locale)
      self.assertLessEqual(len(translated), 34, (locale, translated))
      self.assertNotEqual(ui_text(locale, "Upgrade Museum"), "Upgrade Museum", locale)

  def test_upgrade_confirmation_respects_saved_phone_layout_and_owner(self):
    class FakeCog:
      artifact_pool = {}

    desktop = MuseumUpgradeConfirmView(
        FakeCog(), 123, "en", expected_level=4
    )
    self.assertEqual(desktop.timeout, 600)
    self.assertEqual(
        {item.label for item in desktop.children},
        {"Confirm Upgrade", "Cancel"},
    )
    self.assertEqual(desktop.expected_level, 4)
    self.assertEqual({item.row for item in desktop.children}, {None})

    phone = MuseumUpgradeConfirmView(
        FakeCog(), 123, "en", expected_level=4, phone_mode=True
    )
    phone_rows = {item.label: item.row for item in phone.children}
    self.assertIsNone(phone_rows["Confirm Upgrade"])
    self.assertEqual(phone_rows["Cancel"], 1)

    excavation = MuseumUpgradeConfirmView(
        FakeCog(), 123, "en", expected_level=2, upgrade_type="excavation"
    )
    self.assertEqual(excavation.upgrade_type, "excavation")


  def test_upgrade_confirm_and_cancel_share_single_flight_protection(self):
    self.assertTrue(hasattr(MuseumUpgradeConfirmView.confirm_upgrade, "__wrapped__"))
    self.assertTrue(hasattr(MuseumUpgradeConfirmView.cancel_upgrade, "__wrapped__"))


class ResponsiveSecondaryScreenTests(unittest.TestCase):
  def test_shop_actions_use_distinct_pc_and_phone_rows(self):
    class FakeCog:
      def _item_toggle_default(self, item_id):
        return False

      def _shard_key(self):
        return "astral_shards"

    player = {
        "owned_items": ["afk_radar", "auto_curate", "auto_upgrade", "auto_equip_best"],
        "consumables": {},
        "item_toggles": {},
        "coins": 100000,
        "astral_shards": 100000,
        "language": "en",
    }
    pc = MuseumShopView(FakeCog(), 123, player)
    phone = MuseumShopView(FakeCog(), 123, {**player, "phone_mode": True})

    def rows(view):
      return {
          item.label: item.row
          for item in view.children
          if isinstance(item, discord.ui.Button)
      }

    pc_rows = rows(pc)
    phone_rows = rows(phone)
    pc_automation = [label for label in pc_rows if label.startswith(("Auto Curate:", "Auto Upgrade:", "Equip Best:"))]
    phone_automation = [label for label in phone_rows if label.startswith(("Auto Curate:", "Auto Upgrade:", "Equip Best:"))]
    self.assertEqual(len(pc_automation), 3)
    self.assertEqual(len(phone_automation), 3)
    self.assertEqual({pc_rows[label] for label in pc_automation}, {2})
    self.assertEqual({phone_rows[label] for label in phone_automation}, {3})
    self.assertEqual(phone_rows[next(label for label in phone_rows if label.startswith("Buy ("))], 1)
    self.assertTrue(any(row == 2 for label, row in phone_rows.items() if label.startswith(("Toggle:", "Use Item"))))

  def test_open_shop_refreshes_saved_phone_mode_before_rebuilding(self):
    class FakeCog:
      def __init__(self):
        self.player = {
            "owned_items": ["afk_radar", "auto_curate", "auto_upgrade", "auto_equip_best"],
            "consumables": {}, "item_toggles": {}, "coins": 100000,
            "astral_shards": 100000, "language": "en", "phone_mode": False,
        }

      def _item_toggle_default(self, item_id):
        return False

      def _shard_key(self):
        return "astral_shards"

      def _load_player_snapshot(self, user_id):
        return dict(self.player)

    cog = FakeCog()
    view = MuseumShopView(cog, 123, dict(cog.player))
    self.assertFalse(view.phone_mode)

    cog.player["phone_mode"] = True
    view._refresh_player()
    view._rebuild_controls()

    rows = {
        item.label: item.row
        for item in view.children
        if isinstance(item, discord.ui.Button)
    }
    self.assertTrue(view.phone_mode)
    self.assertEqual(rows[next(label for label in rows if label.startswith("Buy ("))], 1)
    automation = [
        row for label, row in rows.items()
        if label.startswith(("Auto Curate:", "Auto Upgrade:", "Equip Best:"))
    ]
    self.assertEqual(len(automation), 3)
    self.assertEqual(set(automation), {3})

  def test_open_geode_refreshes_saved_phone_mode_before_render(self):
    from museum.views import GeodeSectionView

    class FakeCog:
      def _load_saves(self):
        return {}

      def _get_player(self, user_id, data):
        return {"language": "en", "phone_mode": True, "stones": {}}

    from types import SimpleNamespace
    view = SimpleNamespace(cog=FakeCog(), uid="123", phone_mode=False)

    GeodeSectionView._load_player(view)

    self.assertTrue(view.phone_mode)

  def test_profile_phone_mode_uses_one_complete_navigation_select(self):
    from types import SimpleNamespace
    from museum.views import CuratorProfileView

    phone = CuratorProfileView(
        None, 123, SimpleNamespace(display_name="Tester"),
        discord.Embed(), [], {"phone_mode": True, "language": "en"},
    )
    phone_selects = [
        item for item in phone.children
        if isinstance(item, discord.ui.Select)
    ]
    self.assertEqual(len(phone_selects), 1)
    self.assertEqual(phone_selects[0].max_values, 1)
    phone_values = [option.value for option in phone_selects[0].options]
    self.assertEqual(len(phone_values), len(set(phone_values)))
    self.assertEqual(
        set(phone_values),
        {"overview", "team", "resources", "progression", "buffs", "stats", "collection", "achievements"},
    )

    desktop = CuratorProfileView(
        None, 123, SimpleNamespace(display_name="Tester"),
        discord.Embed(), [], {"phone_mode": False, "language": "en"},
    )
    desktop_selects = [
        item for item in desktop.children
        if isinstance(item, discord.ui.Select)
    ]
    self.assertEqual(len(desktop_selects), 2)
    self.assertEqual(desktop_selects[0].max_values, 1)
    self.assertEqual(desktop_selects[1].max_values, len(desktop.DETAIL_OPTIONS))

  def test_achievements_phone_layout_uses_compact_page_size(self):
    desktop = AchievementsView(123, [], None)
    phone = AchievementsView(123, [], None, phone_mode=True)
    self.assertEqual(desktop.PER_PAGE, 5)
    self.assertEqual(phone.PER_PAGE, 3)

  def test_shop_hides_unowned_automation_switches(self):
    class FakeCog:
      def _item_toggle_default(self, item_id):
        return False

      def _shard_key(self):
        return "astral_shards"

    view = MuseumShopView(FakeCog(), 123, {
        "owned_items": [],
        "consumables": {},
        "item_toggles": {},
        "coins": 100000,
        "astral_shards": 100000,
        "language": "en",
        "phone_mode": True,
    })
    labels = [
        item.label for item in view.children
        if isinstance(item, discord.ui.Button)
    ]
    self.assertFalse(any("LOCKED" in label for label in labels))
    self.assertFalse(any(label.startswith(("Auto Curate:", "Auto Upgrade:", "Equip Best:")) for label in labels))
    self.assertFalse(any(label.startswith(("Toggle:", "Use Item")) for label in labels))

  def test_geode_crack_five_requires_five_owned_stones(self):
    class FakeCog:
      def __init__(self, player):
        self.player = player

      def _load_saves(self):
        return {"123": self.player}

      def _get_player(self, uid, data):
        return data[str(uid)]

      def _get_active_event(self, data):
        return None

    def crack_five_button(count):
      player = {
          "coins": 100000,
          "stones": {"rough": count, "astral": 0, "primordial": 0},
          "language": "en",
          "phone_mode": True,
      }
      view = GeodeSectionView(FakeCog(player), 123, player)
      buttons = []
      for child in view.children:
        if isinstance(child, discord.ui.ActionRow):
          buttons.extend(
              item for item in child.children
              if isinstance(item, discord.ui.Button)
          )
        elif isinstance(child, discord.ui.Button):
          buttons.append(child)
      return next(button for button in buttons if button.label == "Crack 5")

    self.assertTrue(crack_five_button(1).disabled)
    self.assertTrue(crack_five_button(4).disabled)
    self.assertFalse(crack_five_button(5).disabled)


class PhoneCatalogActionLayoutTests(unittest.TestCase):
  class FakeCog:
    artifact_pool = {}

    def __init__(self, phone_mode):
      self.phone_mode = phone_mode

    def _load_player_snapshot(self, user_id):
      return {"phone_mode": self.phone_mode, "language": "en"}

  def test_phone_index_keeps_three_primary_actions_and_moves_reset_to_filter_menu(self):
    view = MuseumIndexView(self.FakeCog(True), 123)
    buttons = [item for item in view.children if isinstance(item, discord.ui.Button)]
    self.assertEqual(
        [(item.label, str(item.emoji)) for item in buttons],
        [(None, "◀️"), (None, "▶️"), ("Name", "🔎")],
    )
    self.assertEqual({item.row for item in buttons}, {4})
    tier_select = next(item for item in view.children if isinstance(item, discord.ui.Select) and item.row == 2)
    self.assertIn("__RESET__", {option.value for option in tier_select.options})
    rows = {item.row for item in view.children}
    self.assertLessEqual(len(rows), 5)
    for row in rows:
      self.assertLessEqual(sum(item.row == row for item in view.children), 5)

  def test_phone_unlock_keeps_three_primary_actions_and_moves_reset_to_filter_menu(self):
    from types import SimpleNamespace
    view = UnlockedCollectionView(
        self.FakeCog(True), 123, SimpleNamespace(id=123, display_name="Tester"),
        entries=[], unlocked_chars=[], unlocked_arms=[], fragments={},
    )
    buttons = [item for item in view.children if isinstance(item, discord.ui.Button)]
    self.assertEqual(
        [(item.label, str(item.emoji)) for item in buttons],
        [(None, "◀️"), (None, "▶️"), ("Search", "🔎")],
    )
    self.assertEqual({item.row for item in buttons}, {4})
    status_select = next(item for item in view.children if isinstance(item, discord.ui.Select) and item.row == 1)
    self.assertIn("__RESET__", {option.value for option in status_select.options})
    rows = {item.row for item in view.children}
    self.assertLessEqual(len(rows), 5)
    for row in rows:
      self.assertLessEqual(sum(item.row == row for item in view.children), 5)

  def test_catalog_and_achievement_page_arrows_are_icon_only(self):
    from types import SimpleNamespace
    views = [
        MuseumIndexView(self.FakeCog(False), 123),
        UnlockedCollectionView(
            self.FakeCog(False), 123, SimpleNamespace(id=123, display_name="Tester"),
            entries=[], unlocked_chars=[], unlocked_arms=[], fragments={},
        ),
    ]
    views.append(AchievementsView(123, [], None, phone_mode=False))
    views.append(AchievementsView(123, [], None, phone_mode=True))
    for view in views:
      arrows = [
          item for item in view.children
          if isinstance(item, discord.ui.Button)
          and str(item.emoji) in {"◀", "▶", "◀️", "▶️"}
      ]
      self.assertEqual(len(arrows), 2)
      self.assertTrue(all(item.label is None for item in arrows))
      self.assertTrue(all(item._astrix_icon_only for item in arrows))

  def test_pc_catalogs_keep_explicit_detail_and_reset_buttons(self):
    from types import SimpleNamespace
    index = MuseumIndexView(self.FakeCog(False), 123)
    unlock = UnlockedCollectionView(
        self.FakeCog(False), 123, SimpleNamespace(id=123, display_name="Tester"),
        entries=[], unlocked_chars=[], unlocked_arms=[], fragments={},
    )
    for view in (index, unlock):
      labels = {
        item.label for item in view.children
        if isinstance(item, discord.ui.Button) and item.label is not None
    }
      self.assertTrue(any("Detail" in label for label in labels))
      self.assertIn("Clear Filters", labels)
      self.assertEqual(sum(isinstance(item, discord.ui.Button) and item.row == 4 for item in view.children), 5)

class LiveSectionedCatalogPhoneTests(unittest.TestCase):
  class FakeCog:
    artifact_pool = {}
    index_entries = []

    def _load_player_snapshot(self, user_id):
      return {"phone_mode": True, "language": "en"}

  def test_phone_index_uses_full_width_search_and_menu_reset(self):
    logic = MuseumIndexView(self.FakeCog(), 123)
    view = SectionedIndexView(logic)
    rows = [child for child in view.children if isinstance(child, discord.ui.ActionRow)]
    search_row = next(row for row in rows if any(
        isinstance(item, discord.ui.Button) and item.label == "Search"
        for item in row.children
    ))
    self.assertEqual(sum(isinstance(item, discord.ui.Button) for item in search_row.children), 1)
    selects = [item for item in view.walk_children() if isinstance(item, discord.ui.Select)]
    self.assertTrue(any(option.value == "reset:all" for select in selects for option in select.options))
    self.assertFalse(any(
        isinstance(item, discord.ui.Button) and item.label == "Reset"
        for row in rows for item in row.children
    ))

  def test_phone_unlock_uses_full_width_search_and_menu_reset(self):
    from types import SimpleNamespace
    logic = UnlockedCollectionView(
        self.FakeCog(), 123, SimpleNamespace(id=123, display_name="Tester"),
        entries=[], unlocked_chars=[], unlocked_arms=[], fragments={},
    )
    view = SectionedUnlockView(logic)
    rows = [child for child in view.children if isinstance(child, discord.ui.ActionRow)]
    search_row = next(row for row in rows if any(
        isinstance(item, discord.ui.Button) and item.label == "Search"
        for item in row.children
    ))
    self.assertEqual(sum(isinstance(item, discord.ui.Button) for item in search_row.children), 1)
    selects = [item for item in view.walk_children() if isinstance(item, discord.ui.Select)]
    self.assertTrue(any(option.value == "reset:all" for select in selects for option in select.options))
    self.assertFalse(any(
        isinstance(item, discord.ui.Button) and item.label == "Reset"
        for row in rows for item in row.children
    ))
class PhoneInventoryMuseumActionTests(unittest.TestCase):
  def test_phone_inventory_moves_clear_search_to_filter_menu(self):
    class FakeCog:
      artifact_pool = {}

    player = {"phone_mode": True, "completed": [], "coins": 0, "astral_shards": 0,
              "stones": {}, "fragments": {}, "owned_items": [], "consumables": {}}
    view = InventoryView(FakeCog(), 123, player)
    view.search_query = "test"
    view._rebuild_controls()
    buttons = [item for item in view.children if isinstance(item, discord.ui.Button)]
    self.assertEqual(
        [(item.label, str(item.emoji)) for item in buttons],
        [("Search", "🔎"), (None, "◀"), (None, "▶")],
    )
    selector = next(item for item in view.children if isinstance(item, discord.ui.Select))
    self.assertIn("clear:search", {option.value for option in selector.options})

  def test_pc_inventory_keeps_explicit_clear_search_button(self):
    class FakeCog:
      artifact_pool = {}

    player = {"phone_mode": False, "completed": [], "coins": 0, "astral_shards": 0,
              "stones": {}, "fragments": {}, "owned_items": [], "consumables": {}}
    view = InventoryView(FakeCog(), 123, player)
    view.search_query = "test"
    view._rebuild_controls()
    labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
    self.assertIn("Clear Search", labels)
    self.assertEqual(len(labels), 3)
    self.assertIn(None, labels)
    self.assertEqual(
        sum(
            isinstance(item, discord.ui.Button) and str(item.emoji).rstrip("\ufe0f") in {"◀", "▶"}
            for item in view.children
        ),
        2,
    )

  def test_phone_museum_removes_redundant_page_button(self):
    class FakeCog:
      artifact_pool = {}

    player = {"phone_mode": True, "museum_lv": 1, "completed": [], "displayed": [],
              "owned_items": [], "item_toggles": {}, "coins": 0}
    view = MuseumView(FakeCog(), 123, player, display_name="Tester")
    row_two = [item for item in view.children if isinstance(item, discord.ui.Button) and item.row == 2]
    self.assertEqual(
        {(item.label, str(item.emoji)) for item in row_two},
        {("Search", "🔎"), (None, "◀"), (None, "▶")},
    )
    self.assertFalse(any(item.label == "1/1" for item in view.children if isinstance(item, discord.ui.Button)))

  def test_pc_museum_keeps_page_button(self):
    class FakeCog:
      artifact_pool = {}

    player = {"phone_mode": False, "museum_lv": 1, "completed": [], "displayed": [],
              "owned_items": [], "item_toggles": {}, "coins": 0}
    view = MuseumView(FakeCog(), 123, player, display_name="Tester")
    self.assertTrue(any(item.label == "1/1" for item in view.children if isinstance(item, discord.ui.Button)))
class PhoneTeamNavigationTests(unittest.TestCase):
  def test_phone_team_uses_three_controls_and_moves_page_count_into_header(self):
    from unittest.mock import patch

    class FakeCog:
      artifact_pool = {}
      def _load_player_snapshot(self, user_id):
        return {"phone_mode": True, "language": "en"}

    player = {"phone_mode": True, "team": [], "equipped_armaments": {},
              "owned_items": [], "item_toggles": {}, "museum_lv": 1}
    with patch.object(TeamView, "_get_team_slots", return_value=["", "", "", ""]), \
         patch.object(TeamView, "build_payload", return_value=(None, [])):
      view = SectionedTeamView(FakeCog(), 123, player, display_name="Tester")
    rows = [child for child in view.children if isinstance(child, discord.ui.ActionRow)]
    self.assertEqual(len(rows), 2)
    first_row_labels = {item.label for item in rows[0].children if isinstance(item, discord.ui.Button)}
    self.assertEqual(first_row_labels, {"Show details", "Previous", "Next"})
    self.assertNotIn("1/2", first_row_labels)

  def test_pc_team_layout_does_not_add_phone_pagination_controls(self):
    from unittest.mock import patch

    class FakeCog:
      artifact_pool = {}
      def _load_player_snapshot(self, user_id):
        return {"phone_mode": False, "language": "en"}

    player = {"phone_mode": False, "team": [], "equipped_armaments": {},
              "owned_items": [], "item_toggles": {}, "museum_lv": 1}
    with patch.object(TeamView, "_get_team_slots", return_value=["", "", "", ""]), \
         patch.object(TeamView, "build_payload", return_value=(None, [])):
      view = SectionedTeamView(FakeCog(), 123, player, display_name="Tester")
    self.assertFalse(any(isinstance(child, discord.ui.ActionRow) for child in view.children))




class MuseumMoreActionsMenuTests(unittest.TestCase):
  class FakeCog:
    artifact_pool = {}

    def _has_active_item(self, player, item_id):
      return (
          item_id in player.get("owned_items", [])
          and bool(player.get("item_toggles", {}).get(item_id, False))
      )

    def _item_toggle_default(self, item_id):
      return False

  def _more_actions(self, view):
    return next(
        item for item in view.children
        if isinstance(item, discord.ui.Select)
        and item.placeholder == ui_text(view.language, "More Actions")
    )

  def test_pc_keeps_primary_curate_button_and_consolidates_secondary_actions(self):
    player = {
        "language": "en",
        "phone_mode": False,
        "museum_lv": 1,
        "owned_items": ["auto_curate", "auto_upgrade"],
        "item_toggles": {"auto_curate": True, "auto_upgrade": False},
        "completed": [],
        "displayed": [],
    }
    view = MuseumView(self.FakeCog(), 123, player, display_name="Tester")
    menu = self._more_actions(view)
    values = {option.value for option in menu.options}
    self.assertEqual(values, {
        "toggle_auto_curate", "toggle_auto_upgrade", "refresh",
    })
    self.assertEqual(menu.row, 4)
    self.assertTrue(any(
        isinstance(item, discord.ui.Button) and item.label == "Curate Now"
        for item in view.children
    ))
    self.assertFalse(any(
        isinstance(item, discord.ui.Button)
        and isinstance(item.label, str)
        and item.label.startswith(("Auto-Curate:", "Auto-Upgrade:"))
        for item in view.children
    ))
    self.assertTrue(any(
        isinstance(item, discord.ui.Button) and item.label == "Upgrades"
        for item in view.children
    ))

  def test_phone_moves_curate_and_filter_reset_into_more_actions_menu(self):
    player = {
        "language": "en",
        "phone_mode": True,
        "museum_lv": 1,
        "owned_items": ["auto_curate", "auto_upgrade"],
        "item_toggles": {"auto_curate": True, "auto_upgrade": False},
        "completed": [],
        "displayed": [],
    }
    view = MuseumView(self.FakeCog(), 123, player, display_name="Tester")
    view.search_query = "star"
    view._rebuild_controls()
    menu = self._more_actions(view)
    values = {option.value for option in menu.options}
    self.assertEqual(values, {
        "toggle_auto_curate", "toggle_auto_upgrade", "curate",
        "reset_filters", "refresh",
    })
    self.assertEqual(menu.row, 4)
    self.assertFalse(any(
        isinstance(item, discord.ui.Button) and item.label == "Curate Now"
        for item in view.children
    ))
    self.assertTrue(any(
        isinstance(item, discord.ui.Button) and item.label == "Upgrades"
        for item in view.children
    ))

  def test_more_actions_labels_are_localized_in_every_active_non_english_locale(self):
    phrases = (
        "More Actions",
        "Auto-Curate: ON",
        "Auto-Curate: OFF",
        "Auto-Upgrade Engine: ON",
        "Auto-Upgrade Engine: OFF",
        "Open More Actions to manage automation passes.",
    )
    for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
      for phrase in phrases:
        with self.subTest(locale=locale, phrase=phrase):
          self.assertNotEqual(ui_text(locale, phrase), phrase)



class MuseumUpgradeConfirmationCardTests(unittest.TestCase):
  def test_museum_upgrade_confirmation_has_separate_cost_balance_and_benefit(self):
    embed = build_upgrade_confirmation_embed("en", "museum", 4, 50000)
    self.assertEqual(embed.title, "Confirm Museum Upgrade")
    self.assertEqual([field.name for field in embed.fields], [
        "Upgrade Cost", "Balance After", "Upgrade Benefit",
    ])
    self.assertEqual(embed.fields[0].value, "🪙 **4,000 Coins**")
    self.assertEqual(embed.fields[1].value, "**46,000 Coins**")
    self.assertIn("6 → 7 Curios", embed.fields[2].value)
    self.assertTrue(all(not field.inline for field in embed.fields))
    self.assertIn("No Coins are spent", embed.footer.text)

  def test_bulk_museum_upgrade_shows_total_cost_and_new_capacity(self):
    embed = build_upgrade_confirmation_embed(
        "en", "museum", 4, 50000, target_level=7
    )
    self.assertEqual(embed.title, "Confirm Bulk Museum Upgrade")
    self.assertEqual(embed.fields[0].value, "🪙 **15,000 Coins**")
    self.assertEqual(embed.fields[1].value, "**35,000 Coins**")
    self.assertIn("6 → 9 Curios", embed.fields[2].value)

  def test_excavation_upgrade_uses_its_own_price_and_benefit(self):
    embed = build_upgrade_confirmation_embed("en", "excavation", 1, 1200)
    self.assertEqual(embed.title, "Confirm Excavation Upgrade")
    self.assertEqual(embed.fields[0].value, "🪙 **800 Coins**")
    self.assertEqual(embed.fields[1].value, "**400 Coins**")
    self.assertIn("expedition", embed.fields[2].value.lower())
    self.assertEqual(embed.color.value, 0x5CE1E6)

  def test_upgrade_card_labels_and_dynamic_benefits_are_localized(self):
    template = "Museum display capacity: {current} → {next} Curios."
    for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
      with self.subTest(locale=locale):
        for label in ("Upgrade Cost", "Balance After", "Upgrade Benefit"):
          self.assertNotEqual(ui_text(locale, label), label)
        benefit = ui_text(locale, template).format(current=6, next=9)
        self.assertNotEqual(benefit, template.format(current=6, next=9))
        self.assertIn("6", benefit)
        self.assertIn("9", benefit)


  def test_upgrade_level_and_cost_values_are_localized_for_all_supported_locales(self):
    from museum.i18n import LANGUAGES

    level_source = "**Lv. {current}**  →  **Lv. {target}**"
    cost_source = "🪙 **{cost} Coins**"
    balance_source = "**{balance} Coins**"
    for locale in LANGUAGES:
      if locale == "en":
        continue
      with self.subTest(locale=locale):
        level = ui_text(locale, level_source.format(current=4, target=5))
        cost = ui_text(locale, cost_source.format(cost="4,000"))
        balance = ui_text(locale, balance_source.format(balance="5,000"))
        self.assertNotEqual(level, level_source.format(current=4, target=5))
        self.assertNotEqual(cost, cost_source.format(cost="4,000"))
        self.assertNotEqual(balance, balance_source.format(balance="5,000"))
        self.assertIn("4", level)
        self.assertIn("5", level)
        self.assertIn("4,000", cost)
        self.assertIn("5,000", balance)


if __name__ == "__main__":
  unittest.main()
