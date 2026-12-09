import unittest

from museum.build_guides import (
    GAME_GUIDE_SOURCES,
    GUIDE_ROSTERS,
    list_game_guides,
    resolve_build_guide,
)


class BuildGuideDirectoryTests(unittest.TestCase):
    def test_all_supported_games_have_indexed_rosters(self):
        self.assertEqual(set(GUIDE_ROSTERS), {"HSR", "GI", "WUWA", "ZZZ", "AE"})
        self.assertEqual(
            {game: len(names) for game, names in GUIDE_ROSTERS.items()},
            {"HSR": 94, "GI": 129, "WUWA": 61, "ZZZ": 66, "AE": 36},
        )
        self.assertEqual(sum(map(len, GUIDE_ROSTERS.values())), 386)

    def test_each_game_has_a_source_and_index(self):
        guides = {item["game"]: item for item in list_game_guides()}
        self.assertEqual(set(guides), set(GAME_GUIDE_SOURCES))
        for game, guide in guides.items():
            self.assertTrue(guide["index_url"].startswith("https://"))
            self.assertTrue(guide["profile_base"].startswith("https://"))
            self.assertGreater(guide["character_count"], 0, game)

    def test_resolves_direct_character_profiles(self):
        expected = {
            "Acheron": ("HSR", "acheron"),
            "Furina": ("GI", "furina"),
            "Zhongli": ("GI", "zhongli"),
            "Aalto": ("WUWA", "aalto"),
            "Miyabi": ("ZZZ", "miyabi"),
            "Endministrator": ("AE", "endministrator"),
        }
        for query, (game, slug) in expected.items():
            with self.subTest(query=query):
                guide = resolve_build_guide(query)
                self.assertIsNotNone(guide)
                self.assertEqual(guide["game"], game)
                self.assertTrue(guide["guide_url"].endswith("/" + slug))

    def test_game_prefix_disambiguates_duplicate_names(self):
        self.assertIsNone(resolve_build_guide("Lucy"))
        wuwa = resolve_build_guide("WUWA Lucy")
        zzz = resolve_build_guide("ZZZ Lucy")
        self.assertEqual(wuwa["game"], "WUWA")
        self.assertEqual(zzz["game"], "ZZZ")
        self.assertTrue(wuwa["guide_url"].endswith("/lucy"))
        self.assertTrue(zzz["guide_url"].endswith("/lucy"))

    def test_astrix_aliases_resolve(self):
        self.assertEqual(resolve_build_guide("Hoshimi Miyabi")["game"], "ZZZ")
        self.assertEqual(resolve_build_guide("Silver Wolf Lv.999")["game"], "HSR")
        self.assertEqual(resolve_build_guide("Dan Heng • Imbibitor Lunae")["game"], "HSR")

    def test_unknown_names_do_not_create_fabricated_urls(self):
        self.assertIsNone(resolve_build_guide("Definitely Not A Playable Character"))


if __name__ == "__main__":
    unittest.main()
