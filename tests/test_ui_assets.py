import os
import unittest

from museum.ui_assets import ensure_ui_assets, render_panel_image


class UIAssetTests(unittest.TestCase):
  def test_all_versioned_panels_are_generated(self):
    paths = ensure_ui_assets()
    self.assertEqual(set(paths), {"profile", "index", "museum", "unlock", "team", "shop", "pull"})
    for path in paths.values():
      self.assertIn("_v8-stitch.png", path)
      self.assertTrue(os.path.isfile(path))
      self.assertGreater(os.path.getsize(path), 1000)

  def test_panel_renders_at_requested_width(self):
    for kind in ("profile", "index", "museum", "unlock", "team", "shop", "pull"):
      image = render_panel_image(kind, "TEST CURATOR", "UI TEST", ["ONE", "TWO"], width=760)
      self.assertEqual(image.width, 760)
      self.assertGreater(image.height, 200)

  def test_unknown_panel_kind_falls_back_to_index(self):
    image = render_panel_image("unknown-panel", "TEST", width=600)
    self.assertEqual(image.width, 600)


if __name__ == "__main__":
  unittest.main()
