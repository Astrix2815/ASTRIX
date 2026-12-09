import unittest

from museum.views import MuseumView


class MuseumViewFilteringTests(unittest.TestCase):
  def test_gallery_and_display_count_only_include_curios_and_armaments(self):
    class FakeCog:
      artifact_pool = {
          "A Character": {"section": "Characters"},
          "A Standalone Relic": {"section": "Relics"},
          "A Curio": {"section": "Curios"},
          "An Armament": {"section": "Armaments"},
      }

    player = {
        "completed": [
            "A Character", "A Standalone Relic", "A Curio", "An Armament"
        ],
        "displayed": ["A Character", "A Curio"],
    }
    view = MuseumView(FakeCog(), 123, player, display_name="Tester")

    self.assertEqual(view._get_displayed(), ["A Curio", "An Armament"])
    self.assertEqual(view._get_active_displayed(), ["A Curio"])


if __name__ == "__main__":
  unittest.main()
