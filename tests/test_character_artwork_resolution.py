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
    self.lightcone_dir = os.path.join(self.images_dir, "hsr", "lightcone")
    self.weapon_dir = os.path.join(self.images_dir, "gi", "weapon")
    self.wengine_dir = os.path.join(self.images_dir, "zzz", "weapon")
    os.makedirs(self.character_dir, exist_ok=True)
    os.makedirs(self.lightcone_dir, exist_ok=True)
    os.makedirs(self.weapon_dir, exist_ok=True)
    os.makedirs(self.wengine_dir, exist_ok=True)

    # Local fixture assets mirror ASTRIX's real mix of canonical, owner-prefixed,
    # game-suffixed and mixed-case image filenames without depending on CI assets.
    for filename in (
        "SilverWolf.jpg",
        "aha.png",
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

    for filename in (
        "Upon the First Echo of Aha.png",
        "When She Decided to See.png",
        "Tomorrow, Together.png",
        "Colors for Tomorrow.png",
        "Today's Good Luck.png",
        "Rise and Sing.png",
        "Ashveil - The Finale of a Lie · Honkai Star Rail.webp",
        "Gilgamesh - I Am As You Behold · Honkai Star Rail.webp",
        "Silver Wolf LV.999 - Welcome to the Cosmic City · Honkai Star Rail.webp",
        "Aventurine • Waveflair - Summer Rides the Surf · Honkai Star Rail.webp",
    ):
      with open(os.path.join(self.lightcone_dir, filename), "wb") as image:
        image.write(b"test-image")
    with open(os.path.join(self.weapon_dir, "Aquila Favonia.png"), "wb") as image:
      image.write(b"test-image")
    with open(os.path.join(self.wengine_dir, "The Brimstone Engine.webp"), "wb") as image:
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

  def test_stale_game_metadata_recovers_unique_character_art_from_real_game_root(self):
    # Some older roster records default to HSR when GAME_BY_SLUG lacks an
    # entry, while the actual character portrait is stored under another game.
    gi_dir = os.path.join(self.temp_dir.name, "gi", "character")
    os.makedirs(gi_dir, exist_ok=True)
    gi_path = os.path.join(gi_dir, "Furina.png")
    with open(gi_path, "wb") as image:
      image.write(b"test-image")
    catalog._IMG_INDEX_CACHE = None

    resolved = catalog.find_local_character_art("Furina", {"game": "HSR"})
    self.assertEqual(resolved, gi_path)

  def test_missing_roster_game_is_inferred_from_unique_character_directory(self):
    gi_dir = os.path.join(self.temp_dir.name, "gi", "character")
    os.makedirs(gi_dir, exist_ok=True)
    with open(os.path.join(gi_dir, "Furina.png"), "wb") as image:
      image.write(b"test-image")
    catalog._IMG_INDEX_CACHE = None

    self.assertEqual(catalog.infer_character_game("Furina"), "GI")

  def test_cross_game_art_fallback_refuses_ambiguous_duplicate_names(self):
    gi_dir = os.path.join(self.temp_dir.name, "gi", "character")
    zzz_dir = os.path.join(self.temp_dir.name, "zzz", "character")
    os.makedirs(gi_dir, exist_ok=True)
    os.makedirs(zzz_dir, exist_ok=True)
    gi_path = os.path.join(gi_dir, "Astra.png")
    zzz_path = os.path.join(zzz_dir, "Astra.png")
    for path in (gi_path, zzz_path):
      with open(path, "wb") as image:
        image.write(b"test-image")
    catalog._IMG_INDEX_CACHE = None

    resolved = catalog.find_local_character_art("Astra", {"game": "HSR"})
    self.assertIsNone(resolved)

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
    self.assertTrue(url.split("?", 1)[0].lower().endswith("/images/hsr/character/sw999.png"))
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
    self.assertTrue(url.split("?", 1)[0].endswith("/images/gi/weapon/Aquila%20Favonia.png"))



  def test_real_hsr_lightcone_assets_resolve_for_aha_and_recent_names(self):
    cases = {
        'Upon the First Echo of "Aha"': "Upon the First Echo of Aha.png",
        "When She Decided to See": "When She Decided to See.png",
        "Tomorrow, Together": "Tomorrow, Together.png",
        "Colors for Tomorrow": "Colors for Tomorrow.png",
        "Today's Good Luck": "Today's Good Luck.png",
        "Rise and Sing": "Rise and Sing.png",
    }
    catalog._IMG_INDEX_CACHE = None
    for name, expected in cases.items():
      with self.subTest(name=name):
        path = catalog.find_local_artwork(
            name, {"game": "HSR", "section": "Armaments"}
        )
        self.assertIsNotNone(path, f"No HSR Light Cone art resolved for {name}")
        self.assertTrue(os.path.isfile(path), path)
        self.assertEqual(os.path.basename(path), expected)

  def test_special_lightcone_display_names_resolve_to_real_asset_names(self):
    cases = {
        "Ashveil's Signature Light Cone": "Ashveil - The Finale of a Lie",
        "Gate of Babylon": "Gilgamesh - I Am As You Behold",
        "Admin Overflow Override": "Silver Wolf LV.999 - Welcome to the Cosmic City",
        "Tidebreaker Wager": "Aventurine • Waveflair - Summer Rides the Surf",
    }
    catalog._IMG_INDEX_CACHE = None
    for name, expected_stem in cases.items():
      with self.subTest(name=name):
        path = catalog.find_local_artwork(
            name, {"game": "HSR", "section": "Armaments"}
        )
        self.assertIsNotNone(path, f"No mapped artwork resolved for {name}")
        stem = os.path.splitext(os.path.basename(path))[0]
        self.assertIn(catalog.norm_key(expected_stem), catalog.norm_key(stem))

  def test_armament_lookup_never_falls_back_to_same_named_character_art(self):
    character_path = os.path.join(self.character_dir, "aha.png")
    weapon_path = catalog.find_local_artwork(
        "Aha", {"game": "HSR", "section": "Armaments"}
    )
    character_art = catalog.find_local_artwork(
        "Aha", {"game": "HSR", "section": "Characters"}
    )
    self.assertIsNone(weapon_path)
    self.assertEqual(character_art, character_path)

  def test_nonexistent_artwork_does_not_generate_a_phantom_raw_url(self):
    url = catalog.resolve_index_image_url(
        {"name": "Definitely Missing Custom Weapon", "game": "HSR", "section": "Armaments"},
        cat_key="armaments",
    )
    self.assertIsNone(url)

  def test_index_url_uses_local_hsr_lightcone_file_with_spaces(self):
    lightcone_path = os.path.join(self.lightcone_dir, "Rise and Sing.png")
    url = catalog.resolve_index_image_url(
        {
            "name": "Rise and Sing",
            "game": "HSR",
            "section": "Armaments",
            "local_image": lightcone_path,
        },
        cat_key="armaments",
    )
    self.assertIsNotNone(url)
    self.assertIn("/images/hsr/lightcone/Rise%20and%20Sing.png", url)

  def test_legacy_game_root_assets_are_included_in_the_shared_index(self):
    legacy_hsr = os.path.join(self.temp_dir.name, "hsr")
    os.makedirs(legacy_hsr, exist_ok=True)
    legacy_path = os.path.join(legacy_hsr, "JingYuan.png")
    with open(legacy_path, "wb") as image:
      image.write(b"test-image")
    catalog._IMG_INDEX_CACHE = None

    resolved = catalog.find_local_artwork(
        "Jing Yuan", {"game": "HSR", "section": "Characters"}
    )
    self.assertEqual(resolved, legacy_path)

  def test_weapon_and_wengine_resolvers_use_their_own_game_folders(self):
    cases = (
        ("Aquila Favonia", "GI", "Aquila Favonia.png", "weapon"),
        ("The Brimstone Engine", "ZZZ", "The Brimstone Engine.webp", "weapon"),
    )
    for name, game, filename, folder in cases:
      with self.subTest(game=game, name=name):
        path = catalog.find_local_artwork(
            name, {"game": game, "section": "Armaments"}
        )
        self.assertIsNotNone(path)
        self.assertEqual(os.path.basename(path), filename)
        self.assertIn(os.sep + game.lower() + os.sep + folder + os.sep, path)


if __name__ == "__main__":
  unittest.main()
