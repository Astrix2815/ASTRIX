import os
import unittest

from museum.catalog import (
    KNOWN_CHAR_DATA,
    SLUG_ALIASES,
    find_local_character_art,
    resolve_character_art_url,
)


class CharacterArtworkResolutionTests(unittest.TestCase):
  def test_every_registered_short_name_resolves_to_existing_art(self):
    for alias in SLUG_ALIASES:
      with self.subTest(alias=alias):
        path = find_local_character_art(alias, {"game": "HSR"})
        self.assertIsNotNone(path, f"No artwork resolved for alias: {alias}")
        self.assertTrue(os.path.isfile(path), path)

  def test_level_variants_fall_back_to_base_character_art(self):
    cases = {
        "Silver Wolf LV.999": "silverwolf",
        "SilverWolfLV999": "silverwolf",
        "Silver Wolf Level999": "silverwolf",
        "sw999": "sw999",
    }
    for name, expected_stem in cases.items():
      with self.subTest(name=name):
        path = find_local_character_art(name, {"game": "HSR"})
        self.assertIsNotNone(path, f"No artwork resolved for {name}")
        self.assertTrue(os.path.isfile(path), path)
        self.assertEqual(
            "".join(ch for ch in os.path.splitext(os.path.basename(path))[0].lower()
                    if ch.isalnum()),
            expected_stem,
        )

  def test_curated_display_name_maps_to_real_asset_stem(self):
    display_name = next(
        str(record[0]) for record in KNOWN_CHAR_DATA.values()
        if record and "danheng" in str(record[0]).lower()
        and "imbibitor" in str(record[0]).lower()
    )
    path = find_local_character_art(display_name, {"game": "HSR"})
    self.assertIsNotNone(path)
    self.assertTrue(os.path.isfile(path))
    self.assertIn("danhengil", os.path.basename(path).lower())

  def test_fallback_url_uses_real_filename_and_extension(self):
    url = resolve_character_art_url("Silver Wolf LV.999", {"game": "HSR"})
    self.assertIsNotNone(url)
    self.assertTrue(url.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))
    self.assertNotIn("silverwolflv999.png", url.lower())


if __name__ == "__main__":
  unittest.main()
