import os
import tempfile
import unittest
from unittest.mock import patch

import museum.catalog as catalog


class CharacterArtworkResolutionTests(unittest.TestCase):
  def setUp(self):
    self.temp_dir = tempfile.TemporaryDirectory()
    self.images_dir = os.path.join(self.temp_dir.name, "images")
    self.character_dir = os.path.join(self.images_dir, "hsr", "character")
    os.makedirs(self.character_dir, exist_ok=True)

    # Mirror the real repository's mix of abbreviated, canonical and mixed-case
    # filenames without depending on CI's sparse checkout of the image assets.
    for filename in (
        "SilverWolf.jpg",
        "sw999.png",
        "DanHengPT.png",
        "HimekoNova.jpg",
        "RobinSummer.png",
        "Waveflair.jpg",
        "mblade.png",
        "DanHengIL.png",
    ):
      with open(os.path.join(self.character_dir, filename), "wb") as image:
        image.write(b"test-image")

    self.root_patch = patch.object(catalog, "_project_root", return_value=self.temp_dir.name)
    self.images_patch = patch.object(catalog, "_images_root_dir", return_value=self.images_dir)
    self.root_patch.start()
    self.images_patch.start()
    self.old_cache = catalog._IMG_INDEX_CACHE
    catalog._IMG_INDEX_CACHE = None

  def tearDown(self):
    catalog._IMG_INDEX_CACHE = self.old_cache
    self.root_patch.stop()
    self.images_patch.stop()
    self.temp_dir.cleanup()

  def test_every_registered_short_name_resolves_to_existing_art(self):
    for alias in catalog.SLUG_ALIASES:
      with self.subTest(alias=alias):
        path = catalog.find_local_character_art(alias, {"game": "HSR"})
        self.assertIsNotNone(path, f"No artwork resolved for alias: {alias}")
        self.assertTrue(os.path.isfile(path), path)

  def test_level_variants_prefer_dedicated_art_and_fall_back_to_base(self):
    cases = {
        "Silver Wolf LV.999": "sw999.png",
        "SilverWolfLV999": "sw999.png",
        "Silver Wolf Level999": "sw999.png",
        "sw999": "sw999.png",
    }
    for name, expected_filename in cases.items():
      with self.subTest(name=name):
        path = catalog.find_local_character_art(name, {"game": "HSR"})
        self.assertIsNotNone(path, f"No artwork resolved for {name}")
        self.assertTrue(os.path.isfile(path), path)
        self.assertEqual(os.path.basename(path).lower(), expected_filename)

  def test_curated_display_name_maps_to_real_asset_stem(self):
    display_name = next(
        str(record[0]) for record in catalog.KNOWN_CHAR_DATA.values()
        if record and "danhengimbibitorlunae" in catalog.norm_key(str(record[0]))
    )
    path = catalog.find_local_character_art(display_name, {"game": "HSR"})
    self.assertIsNotNone(path)
    self.assertTrue(os.path.isfile(path))
    self.assertEqual(os.path.basename(path).lower(), "danhengil.png")

  def test_fallback_url_uses_real_filename_and_extension(self):
    url = catalog.resolve_character_art_url("Silver Wolf LV.999", {"game": "HSR"})
    self.assertIsNotNone(url)
    self.assertTrue(url.lower().endswith("/images/hsr/character/sw999.png"))
    self.assertIn("raw.githubusercontent.com/astrix2815/astrix/", url.lower())
    self.assertNotIn("chillchill1825-png", url.lower())
    self.assertNotIn("silverwolflv999.png", url.lower())

  def test_index_armament_url_uses_exact_local_asset_and_weapon_folder(self):
    weapon_dir = os.path.join(self.images_dir, "gi", "weapon")
    os.makedirs(weapon_dir, exist_ok=True)
    weapon_path = os.path.join(weapon_dir, "Aquila Favonia.png")
    with open(weapon_path, "wb") as image:
      image.write(b"test-image")

    url = catalog.resolve_index_image_url(
        {
            "name": "Aquila Favonia",
            "game": "GI",
            "section": "Armaments",
            "local_image": weapon_path,
        },
        cat_key="armaments",
    )
    self.assertTrue(url.endswith("/images/gi/weapon/Aquila%20Favonia.png"))



if __name__ == "__main__":
  unittest.main()
