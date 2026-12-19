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

    def test_missing_artwork_or_optional_metadata_does_not_create_blocking_findings(self):
        issues = validate_catalog_entries([
            {"name": "Future Curio", "game": "ASTRIX", "section": "Curios"},
            {"name": "Future Item", "game": "HSR", "section": "Armaments"},
        ])
        self.assertFalse(any(item["code"] in {"missing_game", "missing_name"} for item in issues))

    def test_duplicate_and_missing_metadata_are_reported(self):
        issues = validate_catalog_entries([
            {"name": "Amber", "game": "GI", "section": "Characters"},
            {"name": "Amber", "game": "GI", "section": "Characters"},
            {"name": "Nameless", "section": "Armaments"},
        ])
        self.assertTrue(any(item["code"] == "duplicate_entry" for item in issues))
        self.assertTrue(any(item["code"] == "missing_game" for item in issues))


    def test_sparse_checkout_skips_artwork_without_false_missing_entries(self):
        from unittest.mock import patch
        from scripts.audit_dig_museum_index import build_report

        entries = [
            {"name": "Astra Curio", "id": "CUR-001", "game": "ASTRIX", "section": "Curios"},
            {"name": "Example Operator", "game": "AE", "section": "Characters"},
        ]
        with patch("scripts.audit_dig_museum_index.build_registry", return_value=({}, entries)), \
             patch("scripts.audit_dig_museum_index.find_local_artwork", side_effect=AssertionError("unexpected artwork lookup")):
            report = build_report(check_artwork=False)
        self.assertIn("skipped", report["artwork_check"])
        self.assertEqual(report["missing_artwork"], [])
        self.assertFalse(report["integrity_issues"])


if __name__ == "__main__":
    unittest.main()
