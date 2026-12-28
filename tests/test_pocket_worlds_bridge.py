import copy
import unittest

from museum.pocket_worlds_bridge import (
    build_pocket_worlds_museum_snapshot,
    verify_pocket_worlds_museum_snapshot,
)


TOKEN = "unit-test-pocket-worlds-bridge-token-with-strong-entropy"
USER = "123456789012345678"
ARCHIVE = [
    {"id": "CUR-001", "name": "The Atlas of Dying Stars", "category": "The Starbound Atlas"},
    {"id": "CUR-002", "name": "The Celestial Meridian", "category": "The Starbound Atlas"},
    {"id": "CUR-003", "name": "The Quiet Hourglass", "category": "Chronicles Beyond Time"},
    {"id": "BAD-004", "name": "Not a Curio", "category": "Characters"},
    {"id": "CUR-006", "name": "Unknown Curio Group", "category": "Characters"},
    {"id": "CUR-005", "name": "Unowned Curio", "category": "Relics of the Abyss"},
]


def describe(name, _item):
    return "Description of " + name


class PocketWorldsMuseumBridgeTests(unittest.TestCase):
    def build(self, completed):
        return build_pocket_worlds_museum_snapshot(
            USER,
            completed,
            TOKEN,
            ARCHIVE,
            describe,
            generated_at="2026-12-29T00:00:00+00:00",
            snapshot_id="snapshot-test-0001",
        )

    def test_snapshot_contains_only_completed_canonical_curios(self):
        payload = self.build(["the atlas of dying stars", "THE QUIET HOURGLASS", "ignored", "Unknown Curio Group"])
        self.assertEqual(
            [item["id"] for item in payload["ownedItems"]],
            ["CUR-001", "CUR-003"],
        )
        for item in payload["ownedItems"]:
            self.assertEqual(item["canonicalId"], "ASTRIX:" + item["id"])
            self.assertEqual(item["kind"], "curio")
            self.assertEqual(item["game"], "ASTRIX")
            self.assertEqual(item["quantity"], 1)
            self.assertLessEqual(len(item["description"]), 4000)

    def test_snapshot_is_stable_signed_and_verifiable(self):
        first = self.build(["The Atlas of Dying Stars"])
        second = self.build(["The Atlas of Dying Stars"])
        self.assertEqual(first, second)
        self.assertTrue(verify_pocket_worlds_museum_snapshot(first, TOKEN))
        self.assertFalse(verify_pocket_worlds_museum_snapshot(first, TOKEN + "-wrong"))
        mutated = copy.deepcopy(first)
        mutated["ownedItems"][0]["name"] = "Forged Curio"
        self.assertFalse(verify_pocket_worlds_museum_snapshot(mutated, TOKEN))

    def test_account_pseudonym_is_stable_per_user_but_not_reversible(self):
        first = self.build(["The Atlas of Dying Stars"])
        other = build_pocket_worlds_museum_snapshot(
            "916666884201189377", ["The Atlas of Dying Stars"], TOKEN,
            ARCHIVE, describe,
            generated_at="2026-12-29T00:00:00+00:00",
            snapshot_id="snapshot-test-0001",
        )
        self.assertEqual(len(first["accountLinkId"]), 24)
        self.assertNotEqual(first["accountLinkId"], other["accountLinkId"])

    def test_invalid_identity_or_weak_secret_is_rejected(self):
        with self.assertRaises(ValueError):
            build_pocket_worlds_museum_snapshot(
                "not-a-discord-id", [], TOKEN, ARCHIVE, describe
            )
        with self.assertRaises(ValueError):
            build_pocket_worlds_museum_snapshot(
                USER, [], "short", ARCHIVE, describe
            )

    def test_input_collection_is_not_mutated(self):
        completed = ["The Atlas of Dying Stars"]
        before = list(completed)
        self.build(completed)
        self.assertEqual(completed, before)


if __name__ == "__main__":
    unittest.main()
