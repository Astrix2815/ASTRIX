import os
import re
import tempfile
import unittest
from unittest.mock import patch

from museum import catalog


class CurioGeodeArtworkTests(unittest.TestCase):
  def _touch(self, root, relative_path):
    path = os.path.join(root, relative_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
      handle.write(b"art")
    return path

  def test_all_original_astrix_curios_resolve_from_top_level_archive(self):
    with tempfile.TemporaryDirectory() as root:
      expected = {}
      for item in catalog.ASTRIX_CURIO_ARCHIVE:
        slug = re.sub(r"[^a-z0-9]+", "_", item["name"].lower()).strip("_")
        relative = os.path.join("Curio", f'{item["id"]}_{slug}.webp')
        expected[item["id"]] = self._touch(root, relative)
      with patch.object(catalog, "build_image_index", return_value={}):
        with patch.object(catalog, "_project_root", return_value=root):
          for item in catalog.ASTRIX_CURIO_ARCHIVE:
            with self.subTest(curio=item["id"]):
              actual = catalog.find_local_artwork(
                  item["name"],
                  {"id": item["id"], "game": "ASTRIX", "section": "Curios"},
              )
              self.assertEqual(actual, expected[item["id"]])

  def test_all_three_uploaded_geodes_resolve_from_top_level_directory(self):
    cases = (
        ("Rough Geode Stone", "rough_geode.webp"),
        ("Astral Geode Stone", "astral_geode.webp"),
        ("Primordial Relic Core", "primordial_geode.webp"),
    )
    with tempfile.TemporaryDirectory() as root:
      for _, filename in cases:
        self._touch(root, os.path.join("geode", filename))
      with patch.object(catalog, "build_image_index", return_value={}):
        with patch.object(catalog, "_project_root", return_value=root):
          for name, filename in cases:
            with self.subTest(geode=name):
              actual = catalog.find_local_artwork(
                  name, {"game": "CORE", "section": "Geodes"}
              )
              self.assertEqual(actual, os.path.join(root, "geode", filename))

  def test_curio_fallback_uses_astral_archive_art(self):
    with tempfile.TemporaryDirectory() as root:
      relative = "images/curios/curio_archive.webp"
      self._touch(root, relative)
      with patch.object(catalog, "find_local_artwork", return_value=None):
        with patch.object(catalog, "_project_root", return_value=root):
          url = catalog.resolve_index_image_url(
              {
                  "name": "Pioneer Diver of Dead Waters",
                  "game": "HSR",
                  "section": "Curios",
              },
              cat_key="relics",
          )
      self.assertTrue(url.split("?", 1)[0].endswith("/" + relative))
      self.assertTrue(url.endswith("?v=20261213-astrix-curio-geode2"))

  def test_geode_fallback_uses_the_matching_stone_artwork(self):
    with tempfile.TemporaryDirectory() as root:
      relative = "images/geodes/rough_geode.webp"
      self._touch(root, relative)
      with patch.object(catalog, "find_local_artwork", return_value=None):
        with patch.object(catalog, "_project_root", return_value=root):
          url = catalog.resolve_index_image_url(
              {
                  "name": "Rough Geode Stone",
                  "game": "CORE",
                  "section": "Geodes",
              },
              cat_key="geodes",
          )
      self.assertTrue(url.split("?", 1)[0].endswith("/" + relative))
      self.assertTrue(url.endswith("?v=20261213-astrix-curio-geode2"))

  def test_crack_geode_resolver_returns_each_fixed_stone_asset(self):
    cases = (
        ("Rough Geode Stone", "rough_geode.webp"),
        ("Astral Geode Stone", "astral_geode.webp"),
        ("Primordial Relic Core", "primordial_geode.webp"),
    )
    with tempfile.TemporaryDirectory() as root:
      for _, filename in cases:
        self._touch(root, os.path.join("images", "geodes", filename))
      with patch.object(catalog, "build_image_index", return_value={}):
        with patch.object(catalog, "_project_root", return_value=root):
          for name, filename in cases:
            with self.subTest(name=name):
              path = catalog.find_local_artwork(
                  name, {"game": "CORE", "section": "Geodes"}
              )
              self.assertEqual(
                  path, os.path.join(root, "images", "geodes", filename)
              )

  def test_curio_artwork_in_category_root_uses_cached_category_index(self):
    with tempfile.TemporaryDirectory() as root:
      relative = "images/curios/Pioneer Diver of Dead Waters.webp"
      expected = self._touch(root, relative)
      self._touch(root, "images/curios/curio_archive.webp")
      with patch.object(catalog, "_project_root", return_value=root):
        actual = catalog.find_local_artwork(
            "Pioneer Diver of Dead Waters",
            {"game": "HSR", "section": "Curios"},
        )
      self.assertEqual(actual, expected)

  def test_nested_relic_artwork_is_found_without_game_scoping(self):
    with tempfile.TemporaryDirectory() as root:
      relative = "images/relics/hsr/PioneerDiver.webp"
      expected = self._touch(root, relative)
      with patch.object(catalog, "_project_root", return_value=root):
        actual = catalog.find_local_artwork(
            "Pioneer Diver",
            {"game": "HSR", "section": "Relics"},
        )
      self.assertEqual(actual, expected)

  def test_curio_section_legacy_and_astrix_collection_labels_normalize_to_curios(self):
    for label in (
        "Curios (Relics)", "Relics & Curios", "The Starbound Atlas",
        "Chronicles Beyond Time", "Relics of the Abyss", "Echoes of Eternity",
        "Genesis Remnants", "Heirlooms of the Firmament",
    ):
      with self.subTest(label=label):
        self.assertEqual(catalog.normalize_section(label), "Curios")

  def test_character_artwork_url_is_cache_busted_too(self):
    with tempfile.TemporaryDirectory() as root:
      relative = "images/hsr/character/acheron.png"
      path = self._touch(root, relative)
      with patch.object(catalog, "find_local_artwork", return_value=path):
        with patch.object(catalog, "_project_root", return_value=root):
          url = catalog.resolve_index_image_url(
              {"name": "Acheron", "game": "HSR", "section": "Characters"},
              cat_key="characters",
          )
      self.assertTrue(url.split("?", 1)[0].endswith("/" + relative))
      self.assertTrue(url.endswith("?v=20261213-astrix-curio-geode2"))


  def test_crack_curio_art_uses_archive_fallback_when_item_art_is_missing(self):
    with tempfile.TemporaryDirectory() as root:
      relative = "images/curios/curio_archive.webp"
      archive = self._touch(root, relative)
      with patch.object(catalog, "build_image_index", return_value={}):
        with patch.object(catalog, "_project_root", return_value=root):
          path = catalog.find_local_artwork(
              "Pioneer Diver of Dead Waters",
              {"game": "HSR", "section": "Curios"},
          )
      self.assertEqual(path, archive)

  def test_unknown_geode_does_not_receive_unrelated_art(self):
    with tempfile.TemporaryDirectory() as root:
      with patch.object(catalog, "find_local_artwork", return_value=None):
        with patch.object(catalog, "_project_root", return_value=root):
          url = catalog.resolve_index_image_url(
              {
                  "name": "Future Stone",
                  "game": "CORE",
                  "section": "Geodes",
              },
              cat_key="geodes",
          )
      self.assertIsNone(url)

  def test_supplied_item_artwork_remains_the_fallback(self):
    supplied = "https://example.invalid/item-art.webp"
    with tempfile.TemporaryDirectory() as root:
      with patch.object(catalog, "find_local_artwork", return_value=None):
        with patch.object(catalog, "_project_root", return_value=root):
          url = catalog.resolve_index_image_url(
              {
                  "name": "Future Curio",
                  "game": "AE",
                  "section": "Curios",
                  "image_url": supplied,
              },
              cat_key="relics",
          )
      self.assertEqual(url, supplied)


  def test_crack_results_pagination_arrows_are_icon_only(self):
    import discord
    from museum.views import GeodeCrackResultsView

    for language in ("en", "vi", "ja", "zh-CN", "hi", "ko"):
      with self.subTest(language=language):
        view = GeodeCrackResultsView(
            owner_id=123,
            stone_name="Rough Geode Stone",
            stone_emoji="🪨",
            results=[{"name": "Acheron", "game": "HSR", "rarity": "Mythic"}],
            language=language,
        )
        arrows = [
            item for item in view.children
            if isinstance(item, discord.ui.Button)
            and str(item.emoji) in {"◀️", "▶️"}
        ]
        self.assertEqual(len(arrows), 2)
        self.assertTrue(all(item.label is None for item in arrows))
        self.assertTrue(all(item._astrix_icon_only for item in arrows))
        self.assertEqual({item.row for item in arrows}, {0})

if __name__ == "__main__":
  unittest.main()
