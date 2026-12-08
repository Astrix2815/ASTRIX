import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "assets", "ui")
NEEDED = [
    "banner_help.png", "banner_shop.png", "banner_profile.png",
    "banner_achievements.png", "emblem_index.png", "emblem_unlock.png",
    "emblem_museum.png",
]


class UiAssetTests(unittest.TestCase):
  def test_all_assets_exist_and_are_small(self):
    for name in NEEDED:
      path = os.path.join(UI, name)
      self.assertTrue(os.path.isfile(path), name)
      self.assertLess(os.path.getsize(path), 400_000, name)  # keeps embeds fast

  def test_every_asset_name_is_referenced_by_code(self):
    code = ""
    for rel in ("bot.py", "museum/cog.py", "museum/views.py"):
      with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        code += f.read()
    for key in ("help", "shop", "profile", "achievements"):
      self.assertIn(f'"{key}"', code)
    for key in ("index", "unlock", "museum"):
      self.assertIn(f'add_emblem(embed, files, "{key}")', code)


if __name__ == "__main__":
  unittest.main()
