import os
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image

from museum import catalog


class CatalogArtworkIsolationTests(unittest.TestCase):

  def test_character_lookup_never_falls_back_to_another_game(self):
    self.assertEqual(catalog._candidate_games({"game": "AE"}), ["AE"])
    self.assertEqual(catalog._candidate_games({"game": "ZZZ"}), ["ZZZ"])
    self.assertEqual(catalog._candidate_games({"game": "unknown"}), [])

  def test_character_lookup_does_not_use_legacy_game_root_build_asset(self):
    with tempfile.NamedTemporaryFile(suffix=".png") as build_asset:
      image_index = {
          ("AE", "ember"): build_asset.name,
          ("AE:build", "ember"): build_asset.name,
      }
      with patch.object(catalog, "build_image_index", return_value=image_index):
        with patch.object(catalog.os.path, "isfile", return_value=True):
          self.assertIsNone(
              catalog.find_local_character_art("Ember", {"game": "AE"})
          )

  def test_legacy_game_root_is_classified_as_build_not_character(self):
    with tempfile.TemporaryDirectory() as root:
      game_root = os.path.join(root, "ae")
      character_root = os.path.join(game_root, "character")
      os.makedirs(character_root)
      root_build = os.path.join(game_root, "ember.png")
      character_art = os.path.join(character_root, "ember.png")
      Image.new("RGB", (1200, 675)).save(root_build)
      Image.new("RGB", (600, 900)).save(character_art)
      with patch.object(catalog, "_image_search_roots", return_value=[(game_root, "AE")]):
        with patch.object(catalog, "_images_dir_signature", return_value=("test",)):
          with patch.object(catalog, "_IMG_INDEX_CACHE", None):
            image_index = catalog.build_image_index()
      self.assertEqual(image_index[("AE:build", "ember")], root_build)
      self.assertEqual(image_index[("AE:character", "ember")], character_art)

  def test_index_does_not_trust_legacy_local_image_pointer(self):
    with tempfile.NamedTemporaryFile(suffix=".png") as build_asset:
      with patch.object(catalog, "find_local_character_art", return_value=None):
        self.assertIsNone(
            catalog.find_local_artwork(
                "Ember",
                {
                    "game": "AE",
                    "section": "Characters",
                    "local_image": build_asset.name,
                },
            )
        )


if __name__ == "__main__":
  unittest.main()
