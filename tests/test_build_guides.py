import unittest

from museum.build_guides import (
    GAME_GUIDE_SOURCES,
    GAME_BUILD_SOURCES,
    GUIDE_ROSTERS,
    get_all_build_records,
    list_game_guides,
    resolve_build_guide,
)


class BuildGuideDirectoryTests(unittest.TestCase):
    def test_all_supported_games_have_386_indexed_name_or_form_entries(self):
        self.assertEqual(set(GUIDE_ROSTERS), {"HSR", "GI", "WUWA", "ZZZ", "AE"})
        self.assertEqual(
            {game: len(names) for game, names in GUIDE_ROSTERS.items()},
            {"HSR": 94, "GI": 129, "WUWA": 61, "ZZZ": 66, "AE": 36},
        )
        self.assertEqual(sum(map(len, GUIDE_ROSTERS.values())), 386)
        self.assertEqual(len(get_all_build_records()), 386)

    def test_every_game_has_multiple_independent_reference_sites(self):
        guides = {item["game"]: item for item in list_game_guides()}
        self.assertEqual(set(guides), set(GAME_GUIDE_SOURCES))
        for game, guide in guides.items():
            self.assertTrue(guide["index_url"].startswith("https://"))
            self.assertGreaterEqual(len(GAME_BUILD_SOURCES[game]), 3)
            self.assertGreaterEqual(len(guide["sources"]), 3)
            self.assertGreater(guide["character_count"], 0, game)

    def test_every_index_entry_has_character_specific_source_searches(self):
        records = get_all_build_records()
        self.assertEqual(len(records), 386)
        for record in records:
            with self.subTest(game=record["game"], name=record["name"]):
                self.assertGreaterEqual(len(record["sources"]), 3)
                self.assertTrue(
                    all(source["url"].startswith("https://www.google.com/search?q=")
                        for source in record["sources"])
                )
                self.assertTrue(
                    all(source["index_url"].startswith("https://")
                        for source in record["sources"])
                )

    def test_resolves_example_characters_for_every_game(self):
        expected = {
            "Acheron": "HSR",
            "Furina": "GI",
            "Zhongli": "GI",
            "Aalto": "WUWA",
            "Miyabi": "ZZZ",
            "Endministrator": "AE",
        }
        for query, game in expected.items():
            with self.subTest(query=query):
                guide = resolve_build_guide(query)
                self.assertIsNotNone(guide)
                self.assertEqual(guide["game"], game)
                self.assertGreaterEqual(len(guide["sources"]), 3)
                self.assertIn(query.lower().split()[0], guide["sources"][0]["url"].lower())

    def test_game_prefix_disambiguates_duplicate_names(self):
        self.assertIsNone(resolve_build_guide("Lucy"))
        wuwa = resolve_build_guide("WUWA Lucy")
        zzz = resolve_build_guide("ZZZ Lucy")
        self.assertEqual(wuwa["game"], "WUWA")
        self.assertEqual(zzz["game"], "ZZZ")
        self.assertEqual(wuwa["name"], "Lucy")
        self.assertEqual(zzz["name"], "Lucy")

    def test_astrix_aliases_resolve(self):
        self.assertEqual(resolve_build_guide("Hoshimi Miyabi")["game"], "ZZZ")
        self.assertEqual(resolve_build_guide("Silver Wolf Lv.999")["game"], "HSR")
        self.assertEqual(resolve_build_guide("Dan Heng • Imbibitor Lunae")["game"], "HSR")

    def test_unknown_names_do_not_create_fabricated_guides(self):
        self.assertIsNone(resolve_build_guide("Definitely Not A Playable Character"))


if __name__ == "__main__":
    unittest.main()
