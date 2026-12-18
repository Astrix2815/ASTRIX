import unittest
from museum.catalog_integrity import canonical_catalog_id, validate_catalog_entries


class CatalogIntegrityTests(unittest.TestCase):
    def test_ids_are_scoped_by_game_and_category(self):
        self.assertEqual(canonical_catalog_id({"name": "Amber", "game": "GI", "section": "Characters"}),
                         "GI:character:amber")
        self.assertNotEqual(
            canonical_catalog_id({"name": "Amber", "game": "GI", "section": "Characters"}),
            canonical_catalog_id({"name": "Amber", "game": "HSR", "section": "Characters"}),
        )

    def test_explicit_curio_id_is_preserved(self):
        self.assertEqual(canonical_catalog_id({"id": "CUR-001", "name": "Atlas", "game": "ASTRIX"}),
                         "CUR-001")

    def test_source_ids_are_namespaced_to_prevent_cross_game_collisions(self):
        self.assertEqual(canonical_catalog_id({"id": "1001", "name": "Amber", "game": "GI"}),
                         "GI:character:amber")

    def test_duplicate_and_missing_metadata_are_reported(self):
        issues = validate_catalog_entries([
            {"name": "Amber", "game": "GI", "section": "Characters"},
            {"name": "Amber", "game": "GI", "section": "Characters"},
            {"name": "Nameless", "section": "Armaments"},
        ])
        self.assertTrue(any(item["code"] == "duplicate_entry" for item in issues))
        self.assertTrue(any(item["code"] == "missing_game" for item in issues))


if __name__ == "__main__":
    unittest.main()
