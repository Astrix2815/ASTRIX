import asyncio
import json
import os
import tempfile
import unittest

from _loader import load

storage = load("storage")


class StorageMergeTests(unittest.TestCase):

  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.path = os.path.join(self.tmp.name, "saves.json")
    with open(self.path, "w", encoding="utf-8") as f:
      json.dump({"1": {"coins": 100}, "2": {"coins": 200}}, f)
    for var in ("GITHUB_TOKEN", "astrix_save", "GITHUB_REPO"):
      os.environ.pop(var, None)
    self.st = storage.SaveStorage(self.path)

  def tearDown(self):
    self.tmp.cleanup()

  def _disk(self):
    with open(self.path, encoding="utf-8") as f:
      return json.load(f)

  def test_other_players_update_is_not_lost(self):
    a = self.st.load()          # command A starts (player 1)
    b = self.st.load()          # command B starts (player 2)
    a["1"]["coins"] = 150
    asyncio.run(self.st.save(a))     # A saves first
    b["2"]["coins"] = 250
    asyncio.run(self.st.save(b))     # B saves a stale snapshot
    disk = self._disk()
    self.assertEqual(disk["1"]["coins"], 150)  # used to be reverted to 100
    self.assertEqual(disk["2"]["coins"], 250)

  def test_caller_dict_sees_merged_state(self):
    a = self.st.load()
    b = self.st.load()
    a["1"]["coins"] = 150
    asyncio.run(self.st.save(a))
    b["2"]["coins"] = 250
    asyncio.run(self.st.save(b))
    self.assertEqual(b["1"]["coins"], 150)

  def test_new_player_and_delete(self):
    a = self.st.load()
    b = self.st.load()
    a["3"] = {"coins": 5}
    asyncio.run(self.st.save(a))
    del b["2"]
    asyncio.run(self.st.save(b))
    disk = self._disk()
    self.assertIn("3", disk)       # added by A, kept
    self.assertNotIn("2", disk)    # deleted by B, honoured
    self.assertIn("1", disk)

  def test_same_player_last_writer_wins(self):
    a = self.st.load()
    b = self.st.load()
    a["1"]["coins"] = 1
    asyncio.run(self.st.save(a))
    b["1"]["coins"] = 2
    asyncio.run(self.st.save(b))
    self.assertEqual(self._disk()["1"]["coins"], 2)

  def test_repeated_saves_keep_working(self):
    a = self.st.load()
    for i in range(3):
      a["1"]["coins"] += 10
      asyncio.run(self.st.save(a))
    self.assertEqual(self._disk()["1"]["coins"], 130)

  def test_plain_dict_falls_back_to_full_write(self):
    asyncio.run(self.st.save({"9": {"coins": 9}}))
    self.assertEqual(list(self._disk()), ["9"])

  def test_missing_file_is_created(self):
    os.remove(self.path)
    for extra in (self.path + ".bak",):
      if os.path.exists(extra):
        os.remove(extra)
    data = self.st.load()
    self.assertEqual(data, {})
    asyncio.run(self.st.save({"1": {"coins": 1}}))
    self.assertEqual(self._disk()["1"]["coins"], 1)


if __name__ == "__main__":
  unittest.main()


class SaveSyncTests(unittest.TestCase):

  def test_save_sync_merges_and_keeps_private_keys(self):
    with tempfile.TemporaryDirectory() as tmp:
      path = os.path.join(tmp, "saves.json")
      with open(path, "w", encoding="utf-8") as f:
        json.dump({"1": {"coins": 1}}, f)
      for var in ("GITHUB_TOKEN", "astrix_save", "GITHUB_REPO"):
        os.environ.pop(var, None)
      st = storage.SaveStorage(path)
      d = st.load()
      d["_assigned_tiers"] = {"HSR|characters|x": "Epic"}
      st.save_sync(d)
      with open(path, encoding="utf-8") as f:
        disk = json.load(f)
      self.assertEqual(disk["_assigned_tiers"], {"HSR|characters|x": "Epic"})
      self.assertEqual(disk["1"]["coins"], 1)


class GithubPushGuardTests(unittest.TestCase):

  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.path = os.path.join(self.tmp.name, "saves.json")
    with open(self.path, "w", encoding="utf-8") as f:
      json.dump({"1": {"coins": 100}}, f)
    os.environ["GITHUB_REPO"] = "owner/repo"
    os.environ["GITHUB_TOKEN"] = "dummy-token"
    self.st = storage.SaveStorage(self.path)

  def tearDown(self):
    for var in ("GITHUB_TOKEN", "GITHUB_REPO"):
      os.environ.pop(var, None)
    self.tmp.cleanup()

  def test_blocked_push_is_not_queued(self):
    self.st.push_blocked = True
    self.st._schedule_github_sync("{}")
    self.assertIsNone(self.st._pending_serialized)

  def test_unblocked_push_is_queued(self):
    async def run():
      self.st.github_debounce = 0
      self.st._schedule_github_sync('{"1": {}}')
      queued = self.st._pending_serialized
      if self.st._gh_sync_task:
        self.st._gh_sync_task.cancel()
      return queued

    self.assertEqual(asyncio.run(run()), '{"1": {}}')

  def test_pull_error_marks_failure(self):
    async def boom(*args, **kwargs):
      raise RuntimeError("network down")

    class _Session:
      def __init__(self, *a, **k):
        pass

      async def __aenter__(self):
        raise RuntimeError("network down")

      async def __aexit__(self, *a):
        return False

    for attr, value in (
        ("ClientTimeout", lambda **k: None),
        ("ClientSession", _Session),
    ):
      original = getattr(storage.aiohttp, attr, None)
      setattr(storage.aiohttp, attr, value)
      if original is None:
        self.addCleanup(delattr, storage.aiohttp, attr)
      else:
        self.addCleanup(setattr, storage.aiohttp, attr, original)
    self.assertIsNone(asyncio.run(self.st.pull_from_github()))
    self.assertTrue(self.st.last_pull_failed)
