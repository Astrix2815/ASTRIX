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
    for var in ("GITHUB_TOKEN_data", "GITHUB_REPO_data", "GITHUB_TOKEN", "astrix_save", "GITHUB_REPO"):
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

  def test_plain_dict_adds_but_never_drops_players(self):
    # A dict that did not come from load() has no snapshot, so it must not
    # replace the existing save with a smaller one (data-integrity guard).
    asyncio.run(self.st.save({"9": {"coins": 9}}))
    self.assertEqual(sorted(self._disk()), ["1", "2", "9"])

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
      for var in ("GITHUB_TOKEN_data", "GITHUB_REPO_data", "GITHUB_TOKEN", "astrix_save", "GITHUB_REPO"):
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
    os.environ["GITHUB_REPO_data"] = "owner/repo"
    os.environ["GITHUB_TOKEN_data"] = "dummy-token"
    self.st = storage.SaveStorage(self.path)

  def tearDown(self):
    for var in ("GITHUB_TOKEN_data", "GITHUB_REPO_data", "GITHUB_TOKEN", "GITHUB_REPO"):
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

  def test_failed_backup_push_keeps_latest_snapshot_queued(self):
    async def fail_push(payload):
      return False

    async def no_wait(_attempt):
      return None

    async def run():
      self.st.github_debounce = 0
      self.st._push_once = fail_push
      self.st._wait_for_github_retry = no_wait
      self.st._pending_serialized = '{"1": {"coins": 150}}'
      await self.st._drain_github_queue()

    asyncio.run(run())
    self.assertEqual(self.st._pending_serialized, '{"1": {"coins": 150}}')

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


def _clear_github_env():
  for var in ("GITHUB_TOKEN_data", "GITHUB_REPO_data", "GITHUB_TOKEN", "astrix_save", "GITHUB_REPO"):
    os.environ.pop(var, None)


class CorruptSaveTests(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.path = os.path.join(self.tmp.name, "saves.json")
    self.bak = self.path + ".bak"
    _clear_github_env()
    self.st = storage.SaveStorage(self.path)
    self.good = {str(i): {"coins": i} for i in range(1, 6)}

  def tearDown(self):
    self.tmp.cleanup()

  def _write(self, path, text):
    with open(path, "w", encoding="utf-8") as f:
      f.write(text)

  def _corrupt_copies(self):
    return [n for n in os.listdir(self.tmp.name) if ".corrupt-" in n]

  def test_missing_files_still_mean_empty(self):
    self.assertEqual(self.st.load(), {})

  def test_corrupt_main_falls_back_to_bak_and_keeps_corrupt_copy(self):
    self._write(self.bak, json.dumps(self.good))
    self._write(self.path, '{"1": {"coins": 1')  # truncated
    loaded = self.st.load()
    self.assertEqual(set(loaded), set(self.good))
    self.assertEqual(len(self._corrupt_copies()), 1)
    # the good backup is still intact and a later save keeps all players
    loaded["1"]["coins"] = 99
    asyncio.run(self.st.save(loaded))
    with open(self.path, encoding="utf-8") as f:
      disk = json.load(f)
    self.assertEqual(len(disk), 5)
    self.assertEqual(disk["1"]["coins"], 99)

  def test_both_corrupt_raises_and_keeps_files(self):
    self._write(self.path, "{broken")
    self._write(self.bak, "[1, 2")
    with self.assertRaises(storage.SaveCorruptError):
      self.st.load()
    self.assertGreaterEqual(len(self._corrupt_copies()), 2)
    with open(self.path, encoding="utf-8") as f:
      self.assertEqual(f.read(), "{broken")  # untouched

  def test_save_refuses_to_overwrite_unreadable_save_with_fresh_data(self):
    self._write(self.path, "{broken")
    self._write(self.bak, "{broken too")
    with self.assertRaises(storage.SaveCorruptError):
      asyncio.run(self.st.save({"1": {"coins": 1}}))
    with open(self.path, encoding="utf-8") as f:
      self.assertEqual(f.read(), "{broken")

  def test_non_object_json_is_treated_as_corrupt(self):
    self._write(self.path, "[1, 2, 3]")
    with self.assertRaises(storage.SaveCorruptError):
      self.st.load()

  def test_dict_without_snapshot_cannot_shrink_the_save(self):
    self._write(self.path, json.dumps(self.good))
    asyncio.run(self.st.save({}))
    asyncio.run(self.st.save({"1": {"coins": 7}}))
    with open(self.path, encoding="utf-8") as f:
      disk = json.load(f)
    self.assertEqual(set(disk), set(self.good))
    self.assertEqual(disk["1"]["coins"], 7)

  def test_truncated_main_does_not_clobber_good_bak(self):
    self._write(self.bak, json.dumps(self.good))
    self._write(self.path, '{"1": {"coins": 1')
    self.st._write_local_atomic(json.dumps({"1": {"coins": 2}}))
    with open(self.bak, encoding="utf-8") as f:
      self.assertEqual(len(json.load(f)), 5)
    self.assertEqual(len(self._corrupt_copies()), 1)


class _FakeResp:
  def __init__(self, status, body=None, text=""):
    self.status, self._body, self._text = status, body, text

  async def json(self):
    return self._body

  async def text(self):
    return self._text

  async def __aenter__(self):
    return self

  async def __aexit__(self, *exc):
    return False


class _FakeSession:
  calls: list = []
  put_calls: list = []
  responses: list = []

  def __init__(self, *a, **kw):
    pass

  async def __aenter__(self):
    return self

  async def __aexit__(self, *exc):
    return False

  def get(self, url, headers=None, **kw):
    type(self).calls.append((url, dict(headers or {})))
    return type(self).responses.pop(0)

  def put(self, url, headers=None, json=None, **kw):
    type(self).put_calls.append((url, dict(headers or {}), json))
    return type(self).responses.pop(0)


class GithubPullFallbackTests(unittest.TestCase):

  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.path = os.path.join(self.tmp.name, "saves.json")
    os.environ["GITHUB_TOKEN_data"] = "t"
    os.environ["GITHUB_REPO_data"] = "o/r"
    self.st = storage.SaveStorage(self.path)
    self._orig = storage.aiohttp
    fake = type("A", (), {})()
    fake.ClientSession = _FakeSession
    fake.ClientTimeout = lambda **kw: None
    storage.aiohttp = fake
    _FakeSession.calls, _FakeSession.put_calls, _FakeSession.responses = [], [], []
    self.payload = {str(i): {"coins": i} for i in range(1, 4)}

  def tearDown(self):
    storage.aiohttp = self._orig
    _clear_github_env()
    self.tmp.cleanup()

  def test_unverified_private_repository_blocks_startup_pushes(self):
    _FakeSession.responses = [
        _FakeResp(503, text="temporarily unavailable"),
    ]
    self.assertIsNone(asyncio.run(self.st.pull_from_github()))
    self.assertTrue(self.st.last_pull_failed)

  def test_private_repo_check_falls_back_to_next_configured_token(self):
    os.environ["GITHUB_TOKEN"] = "fallback-token"
    st = storage.SaveStorage(self.path)
    import base64
    encoded = base64.b64encode(json.dumps(self.payload).encode()).decode()
    _FakeSession.responses = [
        _FakeResp(404, text="Not Found"),
        _FakeResp(200, {"private": True, "default_branch": "main"}),
        _FakeResp(200, {"content": encoded, "size": 10}),
    ]
    result = asyncio.run(st.pull_from_github())
    self.assertEqual(set(result), set(self.payload))
    self.assertEqual(st.github_token, "fallback-token")
    self.assertEqual(st.github_token_source, "GITHUB_TOKEN")
    self.assertEqual(st.github_auth_status, "verified")

  def test_inline_content_still_works(self):
    import base64
    enc = base64.b64encode(json.dumps(self.payload).encode()).decode()
    _FakeSession.responses = [
        _FakeResp(200, {"private": True}),
        _FakeResp(200, {"content": enc, "size": 10}),
    ]
    res = asyncio.run(self.st.pull_from_github())
    self.assertEqual(set(res), set(self.payload))
    self.assertEqual(len(_FakeSession.calls), 2)

  def test_large_file_uses_raw_fallback(self):
    _FakeSession.responses = [
        _FakeResp(200, {"private": True}),
        _FakeResp(200, {"content": "", "size": 2_000_000}),
        _FakeResp(200, text=json.dumps(self.payload)),
    ]
    res = asyncio.run(self.st.pull_from_github())
    self.assertEqual(set(res), set(self.payload))
    self.assertFalse(self.st.last_pull_failed)
    self.assertEqual(
        _FakeSession.calls[2][1]["Accept"], "application/vnd.github.raw")
    with open(self.path, encoding="utf-8") as f:
      self.assertEqual(set(json.load(f)), set(self.payload))

  def test_raw_fallback_failure_marks_pull_failed(self):
    _FakeSession.responses = [
        _FakeResp(200, {"private": True}),
        _FakeResp(200, {"content": "", "size": 2_000_000}),
        _FakeResp(500, text="boom"),
    ]
    self.assertIsNone(asyncio.run(self.st.pull_from_github()))
    self.assertTrue(self.st.last_pull_failed)
    self.assertFalse(os.path.exists(self.path))


  def test_empty_private_repo_is_seeded_from_local_save(self):
    import base64

    with open(self.path, "w", encoding="utf-8") as f:
      json.dump(self.payload, f)
    self.st.github_remote_missing = True
    normalized = self.st._normalize_loaded_dict(json.loads(json.dumps(self.payload)))
    serialized = json.dumps(normalized, ensure_ascii=False, indent=2)
    encoded = base64.b64encode(serialized.encode()).decode()
    _FakeSession.responses = [
        _FakeResp(200, {"private": True, "default_branch": "main"}),
        _FakeResp(404, text="Not Found"),
        _FakeResp(201, {"content": {"sha": "created"}}),
        _FakeResp(200, {"content": encoded, "size": len(serialized)}),
    ]
    self.assertTrue(asyncio.run(self.st.seed_github_backup_from_local()))
    self.assertEqual(len(_FakeSession.put_calls), 1)
    payload = _FakeSession.put_calls[0][2]
    self.assertNotIn("branch", payload)
    decoded = json.loads(base64.b64decode(payload["content"]).decode())
    self.assertEqual(set(decoded), set(self.payload))
    self.assertFalse(self.st.github_remote_missing)
    self.assertEqual(self.st.github_last_push_status, "verified")

  def test_empty_remote_file_is_not_a_failure(self):
    _FakeSession.responses = [
        _FakeResp(200, {"private": True}),
        _FakeResp(200, {"content": "", "size": 0}),
    ]
    self.assertIsNone(asyncio.run(self.st.pull_from_github()))
    self.assertFalse(self.st.last_pull_failed)

  def test_divergent_remote_save_is_preserved_without_overwriting_local(self):
    local_payload = {"1": {"coins": 999}, "local-only": {"coins": 10}}
    with open(self.path, "w", encoding="utf-8") as handle:
      json.dump(local_payload, handle)
    import base64
    encoded = base64.b64encode(json.dumps(self.payload).encode()).decode()
    _FakeSession.responses = [
        _FakeResp(200, {"private": True, "default_branch": "main"}),
        _FakeResp(200, {"content": encoded, "size": 10}),
    ]

    self.assertIsNone(asyncio.run(self.st.pull_from_github()))
    with open(self.path, encoding="utf-8") as handle:
      self.assertEqual(json.load(handle), local_payload)
    self.assertTrue(self.st.remote_conflict_detected)
    self.assertTrue(self.st.push_blocked)
    self.assertTrue(os.path.isfile(self.st.remote_conflict_path))
    with open(self.st.remote_conflict_path, encoding="utf-8") as handle:
      remote_copy = json.load(handle)
    self.assertEqual(set(remote_copy), set(self.payload))


  def test_push_logs_success_only_after_readback_sha256_matches(self):
    import base64
    import contextlib
    import io

    snapshot = {"1": {"coins": 100}, "2": {"coins": 250}}
    serialized = json.dumps(snapshot, ensure_ascii=False, indent=2)
    encoded = base64.b64encode(serialized.encode()).decode()
    _FakeSession.responses = [
        _FakeResp(200, {"private": True, "default_branch": "main"}),
        _FakeResp(200, {"sha": "old-blob"}),
        _FakeResp(200, {"commit": {"sha": "new-commit"}}),
        _FakeResp(200, {"content": encoded, "size": len(serialized)}),
    ]
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
      pushed = asyncio.run(self.st._push_once(serialized))

    self.assertTrue(pushed)
    self.assertEqual(self.st.github_last_push_status, "verified")
    self.assertEqual(self.st.github_last_push_players, 2)
    self.assertEqual(self.st.github_last_push_commit, "new-commit")
    self.assertEqual(
        self.st.github_last_push_sha256,
        self.st._snapshot_digest(self.st._normalize_loaded_dict(snapshot)),
    )
    self.assertIn("Read-after-write verification PASSED", output.getvalue())
    self.assertIn(self.st.github_last_push_sha256, output.getvalue())

  def test_push_does_not_report_success_when_readback_hash_differs(self):
    import base64

    expected = {"1": {"coins": 100}}
    different_remote = {"1": {"coins": 999}}
    serialized = json.dumps(expected, ensure_ascii=False, indent=2)
    encoded = base64.b64encode(
        json.dumps(different_remote, ensure_ascii=False).encode()
    ).decode()
    _FakeSession.responses = [
        _FakeResp(200, {"private": True, "default_branch": "main"}),
        _FakeResp(200, {"sha": "old-blob"}),
        _FakeResp(200, {"commit": {"sha": "new-commit"}}),
        _FakeResp(200, {"content": encoded, "size": 20}),
    ]

    self.assertFalse(asyncio.run(self.st._push_once(serialized)))
    self.assertEqual(self.st.github_last_push_status, "sha256_mismatch")
    self.assertIsNone(self.st.github_last_push_sha256)


class CogSaveLockAuditTests(unittest.TestCase):
  """Static guard: every cog function that saves must hold a player lock.

  Reads museum/cog.py as text (no discord import). Functions in KNOWN_UNLOCKED
  are documented gaps (see the Task B report); a NEW function that calls
  _save_data without a lock fails this test.
  """

  # `*_locked` bodies are only ever called from a wrapper that holds the lock.
  WRAPPED = {
      "_run_supply_pull_locked", "_process_shop_buy_locked", "_quest_cmd_locked",
      "_claim_cmd_locked", "_crack_cmd_locked", "_daily_cmd_locked", "_save_data",
  }
  KNOWN_UNLOCKED = {
      "set_global_event",       # global key only; last-writer-wins is benign
      "grant_full_unlock",      # called from admin flows
      "admin_reset_cooldowns", "admin_ach_cmd", "admin_skip_cmd",
      "admin_reset_cmd",        # owner-only admin tools
      "_cleanup_legacy_curio_saves",  # idempotent startup migration before player commands
  }

  def test_unlocked_savers_match_allowlist(self):
    import ast
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "museum", "cog.py"), encoding="utf-8") as f:
      src = f.read()
    lines = src.splitlines()
    unlocked = set()
    for cls in ast.parse(src).body:
      if not isinstance(cls, ast.ClassDef):
        continue
      for fn in cls.body:
        if not isinstance(fn, ast.AsyncFunctionDef):
          continue
        body = "\n".join(lines[fn.lineno - 1:fn.end_lineno])
        if "_save_data(" in body and "_user_lock(" not in body:
          unlocked.add(fn.name)
    self.assertEqual(unlocked - self.WRAPPED, self.KNOWN_UNLOCKED)

  def test_global_lock_is_taken_before_user_lock(self):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "museum", "cog.py"), encoding="utf-8") as f:
      src = f.read()
    self.assertIn("async with self._global_lock():\n          async with self._user_lock(", src)

class PostgresConcurrentCurrencyMergeTests(unittest.TestCase):
  """Concurrent additive currency changes merge; overdrafts still fail closed."""

  def test_concurrent_coin_reward_and_spend_merge_as_deltas(self):
    ok, merged = storage.SaveStorage._merge_concurrent_player_field(
        "coins", 100, 90, 120
    )
    self.assertTrue(ok)
    self.assertEqual(merged, 110)

  def test_concurrent_fragment_changes_merge_across_keys(self):
    ok, merged = storage.SaveStorage._merge_concurrent_player_field(
        "fragments",
        {"stellar": 10, "lunar": 5},
        {"stellar": 8, "lunar": 5},
        {"stellar": 10, "lunar": 9},
    )
    self.assertTrue(ok)
    self.assertEqual(merged, {"stellar": 8, "lunar": 9})

  def test_concurrent_changes_to_same_fragment_add_together(self):
    ok, merged = storage.SaveStorage._merge_concurrent_player_field(
        "fragments", {"stellar": 10}, {"stellar": 12}, {"stellar": 15}
    )
    self.assertTrue(ok)
    self.assertEqual(merged, {"stellar": 17})

  def test_currency_merge_rejects_negative_balance(self):
    ok, merged = storage.SaveStorage._merge_concurrent_player_field(
        "coins", 100, 10, 20
    )
    self.assertFalse(ok)
    self.assertIsNone(merged)

  def test_non_currency_fields_do_not_use_delta_merge(self):
    ok, merged = storage.SaveStorage._merge_concurrent_player_field(
        "team", ["A"], ["B"], ["C"]
    )
    self.assertFalse(ok)
    self.assertIsNone(merged)


class PlayerContextReadTests(unittest.TestCase):
  def test_player_context_reads_locale_and_guild_timezone_without_exposing_shared_state(self):
    with tempfile.TemporaryDirectory() as tmp:
      path = os.path.join(tmp, "saves.json")
      with open(path, "w", encoding="utf-8") as handle:
        json.dump({
          "42": {"language": "vi", "timezone": None, "coins": 10, "fragments": {"stellar": 2}},
          "99": {"language": "ja", "coins": 20},
          "_guild_timezones": {"700": "Asia/Ho_Chi_Minh"},
        }, handle)
      st = storage.SaveStorage(path)
      player, guild_timezone = st.load_player_context("42", 700)
      self.assertEqual(player["language"], "vi")
      self.assertEqual(guild_timezone, "Asia/Ho_Chi_Minh")
      player["coins"] = 999
      player["fragments"]["stellar"] = 999
      other, _ = st.load_player_context("99", 700)
      self.assertEqual(other["coins"], 20)
      again, _ = st.load_player_context("42", 700)
      self.assertEqual(again["coins"], 10)
      self.assertEqual(again["fragments"]["stellar"], 2)


class DailyProgressMergeTests(unittest.TestCase):
  def test_freshest_neon_record_wins_scalar_conflicts(self):
    local = {"1": {"coins": 100, "team": ["A"]}}
    neon = {"1": {"coins": 250, "team": ["B"]}}
    merged, conflicts = storage.SaveStorage._merge_startup_snapshots_by_freshness(
        [(local, {}, 100.0, 2), (neon, {"1": 200.0}, 0.0, 3)]
    )
    self.assertEqual(merged["1"]["coins"], 250)
    self.assertEqual(merged["1"]["team"], ["B"])
    self.assertGreater(conflicts, 0)

  def test_newer_local_snapshot_wins_when_neon_is_older(self):
    local = {"1": {"coins": 300}}
    neon = {"1": {"coins": 250}}
    merged, _conflicts = storage.SaveStorage._merge_startup_snapshots_by_freshness(
        [(local, {}, 300.0, 2), (neon, {"1": 200.0}, 0.0, 3)]
    )
    self.assertEqual(merged["1"]["coins"], 300)

  def test_daily_claim_date_overrides_snapshot_timestamp_for_streak_pair(self):
    local = {
        "1": {"coins": 100, "last_daily": "2026-12-20", "streak": 1, "daily_streak": 1}
    }
    neon = {
        "1": {"coins": 250, "last_daily": "2026-12-19", "streak": 12, "daily_streak": 12}
    }
    merged, _conflicts = storage.SaveStorage._merge_startup_snapshots_by_freshness(
        [(local, {}, 100.0, 2), (neon, {"1": 200.0}, 0.0, 3)]
    )
    self.assertEqual(merged["1"]["coins"], 250)
    self.assertEqual(merged["1"]["last_daily"], "2026-12-20")
    self.assertEqual(merged["1"]["streak"], 1)

  def test_backup_fills_missing_player_records(self):
    local = {"1": {"coins": 100}}
    neon = {"2": {"coins": 250}}
    backup = {"3": {"coins": 500}}
    merged, _conflicts = storage.SaveStorage._merge_startup_snapshots_by_freshness(
        [
            (local, {}, 100.0, 2),
            (neon, {"2": 200.0}, 0.0, 3),
            (backup, {}, 150.0, 1),
        ]
    )
    self.assertEqual(set(merged), {"1", "2", "3"})

  def test_newer_claim_date_keeps_its_legitimate_reset(self):
    local = {"last_daily": "2026-12-20", "streak": 1, "daily_streak": 1}
    neon = {"last_daily": "2026-12-19", "streak": 12, "daily_streak": 12}
    merged = storage.SaveStorage._merge_daily_progress(local, neon)
    self.assertEqual(merged["last_daily"], "2026-12-20")
    self.assertEqual(merged["streak"], 1)
    self.assertEqual(merged["daily_streak"], 1)

  def test_startup_snapshot_reconciliation_merges_daily_progress_as_a_unit(self):
    local = {
        "1": {"last_daily": "2026-12-20", "streak": 1, "daily_streak": 1}
    }
    neon = {
        "1": {"last_daily": "2026-12-19", "streak": 12, "daily_streak": 12}
    }
    merged, _conflicts = storage.SaveStorage._merge_startup_snapshots(local, neon)
    self.assertEqual(merged["1"]["last_daily"], "2026-12-20")
    self.assertEqual(merged["1"]["streak"], 1)
    self.assertEqual(merged["1"]["daily_streak"], 1)

  def test_same_claim_date_keeps_highest_streak(self):
    local = {"last_daily": "2026-12-20", "streak": 1, "daily_streak": 1}
    neon = {"last_daily": "2026-12-20", "streak": 12, "daily_streak": 12}
    merged = storage.SaveStorage._merge_daily_progress(local, neon)
    self.assertEqual(merged["streak"], 12)
    self.assertEqual(merged["daily_streak"], 12)

  def test_newer_fallback_claim_date_wins(self):
    local = {"last_daily": "2026-12-19", "streak": 12, "daily_streak": 12}
    backup = {"last_daily": "2026-12-20", "streak": 2, "daily_streak": 2}
    merged = storage.SaveStorage._merge_daily_progress(local, backup)
    self.assertEqual(merged["last_daily"], "2026-12-20")
    self.assertEqual(merged["streak"], 2)

