"""Regression tests for the Index/Museum content boundaries."""
import unittest
from types import SimpleNamespace

try:
    import discord  # noqa: F401
    from museum import views, stitch_renderers
    from museum.catalog import filter_catalog_items
    from museum.cog import MuseumGame
    from museum.extra_cog import ExtraMuseumCommands
    HAVE_DISCORD = True
except ImportError:  # pragma: no cover
    HAVE_DISCORD = False


@unittest.skipUnless(HAVE_DISCORD, "discord.py not installed")
class MuseumScopeTests(unittest.TestCase):
    def setUp(self):
        self.pool = {
            "Character Alpha": {"section": "Characters", "game": "HSR", "rarity": "Mythic"},
            "Curio Alpha": {"section": "Curios", "game": "HSR", "rarity": "Epic"},
            "Armament Alpha": {"section": "Armaments", "game": "HSR", "rarity": "Legendary"},
            "Weapon Alias": {"section": "Weapons", "game": "GI", "rarity": "Rare"},
            "Geode Alpha": {"section": "Geodes", "game": "CORE", "rarity": "Rare"},
        }

    def test_museum_gallery_view_excludes_playable_characters(self):
        view = views.MuseumView.__new__(views.MuseumView)
        view.cog = SimpleNamespace(artifact_pool=self.pool)
        view.player = {"completed": list(self.pool)}
        view.search_query = ""
        self.assertEqual(
            view._get_displayed(),
            ["Curio Alpha", "Armament Alpha", "Weapon Alias"],
        )

    def test_cog_curator_never_puts_characters_on_pedestals(self):
        cog = object.__new__(MuseumGame)
        cog.artifact_pool = self.pool
        player = {"completed": list(self.pool), "museum_lv": 1}
        exhibits = cog._museum_exhibit_names(player)
        self.assertEqual(exhibits, ["Curio Alpha", "Armament Alpha", "Weapon Alias"])
        selected = cog._curate_museum_displays(player)
        self.assertEqual(len(selected), 3)
        self.assertNotIn("Character Alpha", selected)
        self.assertNotIn("Geode Alpha", selected)

    def test_index_relic_tab_does_not_fall_back_to_character_entries(self):
        view = views.MuseumIndexView.__new__(views.MuseumIndexView)
        view.cog = SimpleNamespace(
            index_entries=[{"name": "Character Alpha", "section": "Characters"}],
            artifact_pool={},
        )
        view.cat_key = "relics"
        self.assertEqual(view._build_category_items_uncached(), [])

    def test_index_pool_fallback_is_scoped_to_requested_tab(self):
        view = views.MuseumIndexView.__new__(views.MuseumIndexView)
        view.cog = SimpleNamespace(index_entries=[], artifact_pool=self.pool)
        view.cat_key = "relics"
        self.assertEqual(view._build_category_items_uncached(), [
            {
                "name": "Curio Alpha", "game": "HSR", "section": "Curios",
                "rarity": "Epic", "subtitle": "Curios",
                "lore": "Restorable HSR entry.", "local_image": None, "image_url": None,
            }
        ])

    def test_catalog_filter_returns_empty_for_empty_category(self):
        result = filter_catalog_items(
            cat_key="armaments",
            index_entries=[{"name": "Character Alpha", "section": "Characters", "game": "HSR"}],
        )
        self.assertEqual(result, [])

    def test_index_and_equip_guide_commands_are_registered(self):
        self.assertEqual(ExtraMuseumCommands.guide_cmd.name, "guide")
        self.assertEqual(ExtraMuseumCommands.equip_cmd.name, "equip")
        self.assertEqual(ExtraMuseumCommands.unequip_cmd.name, "unequip")


if __name__ == "__main__":
    unittest.main()