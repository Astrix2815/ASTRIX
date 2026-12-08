import unittest

from museum.stitch_renderers import (
    render_index_grid, render_unlock_grid, render_museum_gallery,
    render_team_banner, render_profile_dashboard,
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
        self.assertEqual(unlock.size, (1200, 790))
        self.assertEqual(museum.size, (1200, 820))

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
        self.assertEqual(team.size, (1200, 760))
        self.assertEqual(profile.size, (1200, 820))
        for tab in ("overview", "team", "resources", "progression"):
            page = render_profile_dashboard(
                player={"coins": 1200, "astral_shards": 30,
                        "completed": ["A"], "museum_lv": 2,
                        "team": ["Silver Wolf"], "achievements": []},
                display_name="Curator", avatar_bytes=None, pool={"A": {}},
                total=10, achievement_total=20, shard_key="astral_shards",
                find_image=lambda name, info: None, tab=tab,
            )
            self.assertEqual(page.size, (1200, 820), tab)


if __name__ == "__main__":
    unittest.main()
