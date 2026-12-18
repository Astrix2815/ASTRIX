import unittest
from museum.catalog_search import catalog_match_score, normalize_search_text, rank_catalog_entries


class CatalogSearchTests(unittest.TestCase):
    def setUp(self):
        self.entries = [
            {"name": "Kazuha", "game": "GI", "aliases": ["Kaedehara Kazuha", "楓原万葉"]},
            {"name": "Raiden Shogun", "game": "GI", "aliases": ["Ei", "Raiden Ei"]},
            {"name": "Silver Wolf Lv.999", "game": "HSR", "search_terms": ["SW999"]},
            {"name": "The Herta", "game": "HSR"},
        ]

    def test_accent_and_punctuation_normalization(self):
        self.assertEqual(normalize_search_text("Élysia • Herrscher"), "elysia herrscher")

    def test_vietnamese_and_cjk_names_remain_searchable(self):
        self.assertEqual(normalize_search_text("Đặng • Lưu"), "dang luu")
        self.assertEqual(normalize_search_text("楓原万葉"), "楓原万葉")
        self.assertGreater(catalog_match_score("楓原万葉", {"name": "Kazuha", "aliases": ["楓原万葉"]}), 0)

    def test_aliases_match(self):
        self.assertGreater(catalog_match_score("Ei", self.entries[1]), 0)
        self.assertGreater(catalog_match_score("SW999", self.entries[2]), 0)

    def test_typo_tolerant_match(self):
        ranked = rank_catalog_entries("Kazuah", [{"name": "Kazuha"}, {"name": "The Herta"}])
        self.assertEqual(ranked[0]["name"], "Kazuha")

    def test_exact_match_ranks_before_fuzzy_match(self):
        ranked = rank_catalog_entries("Raiden", [{"name": "Raiden Shogun"}, {"name": "Raiden"}])
        self.assertEqual(ranked[0]["name"], "Raiden")

    def test_empty_query_preserves_all_entries(self):
        self.assertEqual(len(rank_catalog_entries("", self.entries)), 4)


if __name__ == "__main__":
    unittest.main()
