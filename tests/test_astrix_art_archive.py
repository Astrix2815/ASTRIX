import os
import tempfile
import unittest
from unittest.mock import patch

from museum import catalog


class AstrixArtArchiveTests(unittest.TestCase):

  def test_curio_archive_has_thirty_unique_ids_and_names(self):
    items = catalog.ASTRIX_CURIO_ARCHIVE
    self.assertEqual(len(items), 30)
    self.assertEqual(len({item["id"] for item in items}), 30)
    self.assertEqual(len({catalog.norm_key(item["name"]) for item in items}), 30)

  def test_id_prefixed_astrix_curio_artwork_resolves_from_category_root(self):
    with tempfile.TemporaryDirectory() as root:
      folder = os.path.join(root, "images", "curios")
      os.makedirs(folder)
      expected = os.path.join(folder, "CUR-001_the_atlas_of_dying_stars.webp")
      with open(expected, "wb") as handle:
        handle.write(b"image")
      with patch.object(catalog, "_project_root", return_value=root):
        with patch.object(catalog, "build_image_index", return_value={}):
          actual = catalog.find_local_artwork(
              "The Atlas of Dying Stars",
              {"game": "ASTRIX", "section": "Curios"},
          )
      self.assertEqual(actual, expected)

  def test_geode_artwork_resolves_for_crack_stone_names(self):
    with tempfile.TemporaryDirectory() as root:
      folder = os.path.join(root, "images", "geodes")
      os.makedirs(folder)
      expected = {}
      for stone_name, filename in (
          ("Rough Geode Stone", "rough_geode.webp"),
          ("Astral Geode Stone", "astral_geode.webp"),
          ("Primordial Relic Core", "primordial_geode.webp"),
      ):
        path = os.path.join(folder, filename)
        with open(path, "wb") as handle:
          handle.write(b"image")
        expected[stone_name] = path
      with patch.object(catalog, "_project_root", return_value=root):
        for stone_name, path in expected.items():
          self.assertEqual(
              catalog.find_local_artwork(
                  stone_name, {"game": "CORE", "section": "Geodes"}
              ),
              path,
          )


if __name__ == "__main__":
  unittest.main()
