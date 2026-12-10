import os
import tempfile
import unittest
from unittest.mock import patch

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
