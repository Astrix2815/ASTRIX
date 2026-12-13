import json
import os
from pathlib import Path
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from museum.storage import SaveStorage


class PersistentSaveMigrationTests(unittest.TestCase):
  def test_migrates_existing_save_and_backup_to_data_directory(self):
    with tempfile.TemporaryDirectory() as tmp:
      root = Path(tmp) / "source"
      data = Path(tmp) / "volume"
      root.mkdir()
      data.mkdir()
      source = root / "museum_saves.json"
      backup = root / "museum_saves.json.bak"
      source.write_text('{"123": {"coins": 99}}', encoding="utf-8")
      backup.write_text('{"123": {"coins": 98}}', encoding="utf-8")
      with patch.dict(os.environ, {"ASTRIX_DATA_DIR": str(data)}, clear=False):
        storage = SaveStorage(str(source))
      self.assertEqual(Path(storage.save_file).read_text(encoding="utf-8"), source.read_text(encoding="utf-8"))
      self.assertEqual(Path(storage.backup_file).read_text(encoding="utf-8"), backup.read_text(encoding="utf-8"))

  def test_migrates_from_legacy_volume_before_source_tree(self):
    with tempfile.TemporaryDirectory() as tmp:
      source_root = Path(tmp) / "source"
      old_volume = Path(tmp) / "old-volume"
      new_volume = Path(tmp) / "new-volume"
      source_root.mkdir()
      old_volume.mkdir()
      new_volume.mkdir()
      source = source_root / "museum_saves.json"
      source.write_text('{"123": {"coins": 1}}', encoding="utf-8")
      old_save = old_volume / "museum_saves.json"
      old_backup = old_volume / "museum_saves.json.bak"
      old_save.write_text('{"123": {"coins": 99}}', encoding="utf-8")
      old_backup.write_text('{"123": {"coins": 98}}', encoding="utf-8")
      with patch.dict(os.environ, {
          "ASTRIX_DATA_DIR": str(new_volume),
          "ASTRIX_LEGACY_DATA_DIR": str(old_volume),
      }, clear=False):
        storage = SaveStorage(str(source))
      self.assertEqual(Path(storage.save_file).read_text(encoding="utf-8"), old_save.read_text(encoding="utf-8"))
      self.assertEqual(Path(storage.backup_file).read_text(encoding="utf-8"), old_backup.read_text(encoding="utf-8"))
      self.assertEqual(json.loads(old_save.read_text(encoding="utf-8"))["123"]["coins"], 99)

  def test_does_not_overwrite_existing_volume_save(self):
    with tempfile.TemporaryDirectory() as tmp:
      root = Path(tmp) / "source"
      data = Path(tmp) / "volume"
      root.mkdir()
      data.mkdir()
      source = root / "museum_saves.json"
      source.write_text('{"123": {"coins": 1}}', encoding="utf-8")
      target = data / "museum_saves.json"
      target.write_text('{"123": {"coins": 2}}', encoding="utf-8")
      with patch.dict(os.environ, {"ASTRIX_DATA_DIR": str(data)}, clear=False):
        storage = SaveStorage(str(source))
      self.assertEqual(Path(storage.save_file).read_text(encoding="utf-8"), '{"123": {"coins": 2}}')

  def test_github_backup_path_is_repository_relative_when_volume_path_is_absolute(self):
    with tempfile.TemporaryDirectory() as tmp:
      data = Path(tmp) / "volume"
      with patch.dict(os.environ, {"ASTRIX_DATA_DIR": str(data), "GITHUB_REPO": "owner/private-saves"}, clear=False):
        storage = SaveStorage("museum_saves.json")
      self.assertEqual(storage.save_file, str(data / "museum_saves.json"))
      self.assertEqual(storage.github_save_path, "museum_saves.json")

  def test_public_source_repository_is_never_used_for_save_sync(self):
    with patch.dict(os.environ, {"GITHUB_REPO": "Astrix2815/ASTRIX"}, clear=False):
      storage = SaveStorage("museum_saves.json")
    self.assertEqual(storage.github_repo, "")


  def test_live_player_save_is_not_committed_in_source_tree(self):
    repository_root = Path(__file__).resolve().parents[1]
    self.assertFalse((repository_root / "museum_saves.json").exists())


if __name__ == "__main__":
  unittest.main()
