import json
import os
import tempfile
import time
import unittest

from museum.storage import SaveStorage


class SaveStorageReadCacheTests(unittest.TestCase):

  def test_load_player_returns_isolated_record_without_mutating_cached_snapshot(self):
    with tempfile.TemporaryDirectory() as directory:
      path = os.path.join(directory, "saves.json")
      with open(path, "w", encoding="utf-8") as handle:
        json.dump({
            "1": {"coins": 10, "language": "vi"},
            "2": {"coins": 20, "language": "ja"},
        }, handle)

      storage = SaveStorage(path)
      first = storage.load_player("1")
      first["coins"] = 999
      second = storage.load_player("1")

      self.assertEqual(second["coins"], 10)
      self.assertEqual(second["language"], "vi")
      self.assertEqual(storage._load_cache_data["2"]["coins"], 20)

  def test_unchanged_snapshot_is_parsed_once_and_callers_are_isolated(self):
    with tempfile.TemporaryDirectory() as directory:
      path = os.path.join(directory, "saves.json")
      with open(path, "w", encoding="utf-8") as handle:
        json.dump({"1": {"coins": 10}}, handle)

      storage = SaveStorage(path)
      original_read = storage._read_disk
      reads = 0

      def counted_read():
        nonlocal reads
        reads += 1
        return original_read()

      storage._read_disk = counted_read
      first = storage.load()
      self.assertIs(first._astrix_base, storage._load_cache_data)
      first["1"]["coins"] = 999
      self.assertEqual(first._astrix_base["1"]["coins"], 10)
      second = storage.load()

      self.assertEqual(reads, 1)
      self.assertEqual(second["1"]["coins"], 10)
      self.assertIs(second._astrix_base, storage._load_cache_data)

  def test_external_file_change_invalidates_cached_snapshot(self):
    with tempfile.TemporaryDirectory() as directory:
      path = os.path.join(directory, "saves.json")
      with open(path, "w", encoding="utf-8") as handle:
        json.dump({"1": {"coins": 10}}, handle)

      storage = SaveStorage(path)
      first = storage.load()
      self.assertEqual(first["1"]["coins"], 10)

      with open(path, "w", encoding="utf-8") as handle:
        json.dump({"1": {"coins": 20}}, handle)
      now = time.time_ns()
      os.utime(path, ns=(now, now))

      second = storage.load()
      self.assertEqual(second["1"]["coins"], 20)

  def test_atomic_save_invalidates_cached_snapshot(self):
    with tempfile.TemporaryDirectory() as directory:
      path = os.path.join(directory, "saves.json")
      with open(path, "w", encoding="utf-8") as handle:
        json.dump({"1": {"coins": 10}}, handle)

      storage = SaveStorage(path)
      self.assertEqual(storage.load()["1"]["coins"], 10)
      storage._write_local_atomic(json.dumps({"1": {"coins": 25}}))

      updated = storage.load()
      self.assertEqual(updated["1"]["coins"], 25)


if __name__ == "__main__":
  unittest.main()
