import unittest

from PIL import Image

from museum.stitch_renderers import (
    render_index_grid, render_index_detail_banner, render_unlock_grid, render_museum_gallery,
    render_team_banner, render_profile_dashboard, _paste_full_art,
)


class StitchRendererTests(unittest.TestCase):
    def test_index_unlock_and_museum_layouts(self):
        items = [
            {"name": f"Character {i}", "game": "HSR", "rarity": "Epic",
             "section": "Characters", "is_unlocked": i % 2 == 0}
            for i in range(8)
        ]
        index = render_index_grid(items, "CHARACTERS", ["CATALOG 4", "RESULTS 4"],
                                  0, 1, lambda item: None)
        unlock = render_unlock_grid(items[:6], "Curator", ["OWNED 2", "CATALOG 4"],
                                    0, 1, lambda item: None)
        museum = render_museum_gallery(
            {"museum_lv": 1, "displayed": ["Exhibit 1"]},
            ["Exhibit 1", "Exhibit 2"], 0, 3, 1.25,
            {"Exhibit 1": {"game": "HSR", "rarity": "Legendary"},
             "Exhibit 2": {"game": "GI", "rarity": "Rare"}},
            lambda name, info: None,
        )
        self.assertEqual(index.size, (1200, 770))
        self.assertEqual(unlock.size, (1200, 850))
        self.assertEqual(museum.size, (1200, 820))

    def test_index_detail_uses_a_separate_full_resolution_banner(self):
        detail = render_index_detail_banner(
            {"name": "Silver Wolf", "game": "HSR", "rarity": "Legendary",
             "section": "Characters", "lore": "A genius hacker."},
            lambda item: None,
        )
        self.assertEqual(detail.size, (1200, 900))
        index = render_index_grid(
            [{"name": "Silver Wolf", "game": "HSR", "rarity": "Legendary"}],
            "CHARACTERS", ["CATALOG 1"], 0, 1, lambda item: None,
        )
        self.assertEqual(index.size, (1200, 770))

    def test_full_art_is_contained_without_cropping(self):
        canvas = Image.new("RGBA", (140, 140), (0, 0, 0, 255))
        portrait = Image.new("RGBA", (40, 100), (240, 30, 30, 255))
        self.assertTrue(_paste_full_art(canvas, portrait, (20, 20, 120, 120)))
        # Portrait is scaled to 40x100 and centered; side pixels remain slot background.
        self.assertEqual(canvas.getpixel((22, 70)), (13, 17, 26, 255))
        self.assertEqual(canvas.getpixel((70, 70)), (240, 30, 30, 255))

    def test_team_and_profile_layouts(self):
        team = render_team_banner(
            [{"empty": False, "name": "Silver Wolf", "game": "HSR",
              "rarity": "Legendary", "selected": True, "armament": "Before Dawn"}],
            lambda entry: None,
        )
        profile = render_profile_dashboard(
            player={"coins": 1200, "astral_shards": 30, "completed": ["A"],
                    "museum_lv": 2, "team": ["Silver Wolf"], "achievements": []},
            display_name="Curator", avatar_bytes=None, pool={"A": {}},
            total=10, achievement_total=20, shard_key="astral_shards",
            find_image=lambda name, info: None,
        )
        self.assertEqual(team.size, (1200, 850))
        self.assertEqual(profile.size, (1200, 900))
        for tab in ("overview", "team", "resources", "progression"):
            page = render_profile_dashboard(
                player={"coins": 1200, "astral_shards": 30,
                        "completed": ["A"], "museum_lv": 2,
                        "team": ["Silver Wolf"], "achievements": []},
                display_name="Curator", avatar_bytes=None, pool={"A": {}},
                total=10, achievement_total=20, shard_key="astral_shards",
                find_image=lambda name, info: None, tab=tab,
            )
            self.assertEqual(page.size, (1200, 900), tab)


if __name__ == "__main__":
    unittest.main()


class StitchTextFitTests(unittest.TestCase):
    def test_long_names_get_an_ellipsis_instead_of_a_silent_cut(self):
        from PIL import ImageDraw
        from museum.stitch_renderers import _fit_text, _font
        draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        long_name = "Hu Tao of the Wangsheng Funeral Parlor"
        fitted = _fit_text(draw, long_name, _font(16, True), 2000, 30)
        self.assertTrue(fitted.endswith("…"))
        self.assertLessEqual(len(fitted), 30)
        self.assertEqual(_fit_text(draw, "Aino", _font(16, True), 2000, 30), "Aino")

    def test_long_lore_is_wrapped_and_ellipsized_inside_the_panel(self):
        item = {"name": "Silver Wolf", "game": "HSR", "rarity": "Legendary",
                "section": "Characters", "lore": "word " * 400}
        banner = render_index_detail_banner(item, lambda i: None)
        self.assertEqual(banner.size, (1200, 900))
        # Nothing may be drawn over the panel's bottom border row area below it.
        self.assertEqual(banner.getpixel((600, 889)), banner.getpixel((600, 895)))
