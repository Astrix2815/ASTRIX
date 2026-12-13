import unittest

from museum.catalog import (
    WEAPON_CATALOG_DESCRIPTIONS,
    _parse_weapon_asset_stem,
    get_weapon_desc,
)


class WeaponDescriptionCatalogTests(unittest.TestCase):
  def test_all_supported_games_have_source_backed_catalogs(self):
    minimums = {
        "AE": 85,
        "GI": 250,
        "HSR": 150,
        "WUWA": 125,
        "ZZZ": 105,
    }
    for game, minimum in minimums.items():
      with self.subTest(game=game):
        self.assertGreaterEqual(
            len(WEAPON_CATALOG_DESCRIPTIONS.get(game, {})),
            minimum,
            f"{game} weapon description data did not load completely",
        )

  def test_descriptions_are_item_specific(self):
    cases = (
        ("Lunar Calling", "AE"),
        ("A Thousand Blazing Suns", "GI"),
        ("Abyss Surges", "WUWA"),
        ("In the Name of the World", "HSR"),
        ("Iridescent Starsong", "ZZZ"),
    )
    for name, game in cases:
      with self.subTest(game=game, name=name):
        description = get_weapon_desc(name, [], game)
        self.assertTrue(description)
        self.assertNotIn("associated with", description)
        self.assertNotIn("armament catalog", description)

  def test_owner_tagged_light_cone_assets_keep_the_weapon_title(self):
    title, owners = _parse_weapon_asset_stem(
        "Aventurine • Waveflair - Summer Rides the Surf · Honkai Star Rail"
    )
    self.assertEqual(title, "Summer Rides the Surf")
    self.assertEqual(owners, ["Aventurine"])

    title, owners = _parse_weapon_asset_stem(
        "A Dream Scented in Wheat · Honkai Star Rail"
    )
    self.assertEqual(title, "A Dream Scented in Wheat")
    self.assertEqual(owners, [])

    title, owners = _parse_weapon_asset_stem(
        "Himeko • Nova A Star That Lights the Night", "HSR"
    )
    self.assertEqual(title, "A Star That Lights the Night")
    self.assertEqual(owners, ["Himeko"])

    title, owners = _parse_weapon_asset_stem("a-secret-vow-full", "HSR")
    self.assertEqual(title, "A Secret Vow")
    self.assertEqual(owners, [])

    title, owners = _parse_weapon_asset_stem(
        "Pearl - Colours for Tomorrow · Honkai Star Rail", "HSR"
    )
    self.assertEqual(title, "Colors for Tomorrow")
    self.assertEqual(owners, ["Pearl"])
    self.assertNotEqual(
        get_weapon_desc(title, [], "HSR"),
        "A verified in-game description is not available for this item yet.",
    )

  def test_missing_description_is_not_replaced_with_generic_lore(self):
    self.assertEqual(
        get_weapon_desc("Unverified Test Item", [], "AE"),
        "A verified in-game description is not available for this item yet.",
    )


if __name__ == "__main__":
  unittest.main()
