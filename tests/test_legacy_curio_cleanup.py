import unittest

from museum.cog import MuseumGame


class _FakeStorage:
  def __init__(self, data):
    self.data = data
    self.saved = None

  def load(self):
    return self.data


class LegacyCurioCleanupTests(unittest.IsolatedAsyncioTestCase):
  async def test_cleanup_removes_only_retired_curios_from_collection_fields(self):
    data = {
        "100": {
            "fragments": {
                "Ruan Mei's Oddity": 4,
                "The Atlas of Dying Stars": 2,
                "Firefly": 3,
            },
            "completed": ["Ruan Mei's Oddity", "The Atlas of Dying Stars", "Firefly"],
            "displayed": ["Ruan Mei's Oddity", "The Atlas of Dying Stars"],
            "profile_showcase": ["Ruan Mei's Oddity", "Firefly"],
            "coins": 321,
            "team": ["Firefly"],
        },
        "_global_event": {"name": "Keep this global record"},
    }
    game = object.__new__(MuseumGame)
    game._legacy_curio_names = frozenset({"ruanmeisoddity"})
    game.storage = _FakeStorage(data)
    saved = []

    async def save(snapshot):
      saved.append(snapshot)

    game._save_data = save
    await game._cleanup_legacy_curio_saves()

    player = data["100"]
    self.assertEqual(player["fragments"], {
        "The Atlas of Dying Stars": 2,
        "Firefly": 3,
    })
    self.assertEqual(player["completed"], ["The Atlas of Dying Stars", "Firefly"])
    self.assertEqual(player["displayed"], ["The Atlas of Dying Stars"])
    self.assertEqual(player["profile_showcase"], ["Firefly"])
    self.assertEqual(player["coins"], 321)
    self.assertEqual(player["team"], ["Firefly"])
    self.assertEqual(data["_global_event"]["name"], "Keep this global record")
    self.assertTrue(player["legacy_curio_archive_cleanup_v1"])
    self.assertEqual(len(saved), 1)

  async def test_cleanup_is_idempotent_and_preserves_current_archive(self):
    data = {
        "200": {
            "fragments": {"The Atlas of Dying Stars": 5},
            "completed": ["The Atlas of Dying Stars"],
            "displayed": [],
            "profile_showcase": [],
            "legacy_curio_archive_cleanup_v1": True,
        }
    }
    game = object.__new__(MuseumGame)
    game._legacy_curio_names = frozenset({"ruanmeisoddity"})
    game.storage = _FakeStorage(data)
    saved = []

    async def save(snapshot):
      saved.append(snapshot)

    game._save_data = save
    await game._cleanup_legacy_curio_saves()

    self.assertEqual(data["200"]["fragments"]["The Atlas of Dying Stars"], 5)
    self.assertEqual(data["200"]["completed"], ["The Atlas of Dying Stars"])
    self.assertEqual(saved, [])


if __name__ == "__main__":
  unittest.main()
