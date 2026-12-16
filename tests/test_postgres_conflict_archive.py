import asyncio
import json
import os
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from _loader import load

storage = load("storage")


class _FakeCursor:
  def __init__(self):
    self.statements = []

  async def __aenter__(self):
    return self

  async def __aexit__(self, *exc):
    return False

  async def execute(self, query, params=None):
    self.statements.append((query, params))

  async def fetchall(self):
    return []


class _FakeConnection:
  def __init__(self):
    self.fake_cursor = _FakeCursor()
    self.committed = False

  async def __aenter__(self):
    return self

  async def __aexit__(self, *exc):
    return False

  def cursor(self):
    return self.fake_cursor

  async def commit(self):
    self.committed = True


class PostgresConflictArchiveTests(unittest.TestCase):

  def test_snapshot_digest_is_order_independent_and_content_sensitive(self):
    first = {"1": {"coins": 10}, "2": {"coins": 20}}
    reordered = {"2": {"coins": 20}, "1": {"coins": 10}}
    changed = {"1": {"coins": 11}, "2": {"coins": 20}}
    self.assertEqual(
        storage.SaveStorage._snapshot_digest(first),
        storage.SaveStorage._snapshot_digest(reordered),
    )
    self.assertNotEqual(
        storage.SaveStorage._snapshot_digest(first),
        storage.SaveStorage._snapshot_digest(changed),
    )

  def test_conflicting_snapshots_are_archived_before_neon_activation(self):
    with tempfile.TemporaryDirectory() as tmp:
      local_path = os.path.join(tmp, "museum_saves.json")
      remote_path = local_path + ".remote-conflict-20261213-204801"
      backup_path = local_path + ".bak"
      local = {"1001": {"coins": 500, "completed": ["Sunday"]}}
      remote = {"1001": {"coins": 300, "completed": []}, "1002": {"coins": 80}}
      backup = {"1001": {"coins": 450, "completed": []}}
      with open(local_path, "w", encoding="utf-8") as handle:
        json.dump(local, handle)
      with open(remote_path, "w", encoding="utf-8") as handle:
        json.dump(remote, handle)
      with open(backup_path, "w", encoding="utf-8") as handle:
        json.dump(backup, handle)

      st = storage.SaveStorage(local_path)
      st.database_url = "postgresql://test.invalid/db"
      st.remote_conflict_detected = True
      st.remote_conflict_path = remote_path
      st.push_blocked = True
      queued = []
      st._schedule_github_sync = queued.append

      connection = _FakeConnection()
      psycopg = types.ModuleType("psycopg")
      psycopg.__path__ = []
      class _AsyncConnection:
        @staticmethod
        async def connect(*args, **kwargs):
          return connection
      psycopg.AsyncConnection = _AsyncConnection
      types_module = types.ModuleType("psycopg.types")
      types_module.__path__ = []
      json_module = types.ModuleType("psycopg.types.json")
      json_module.Jsonb = lambda value: value
      psycopg.types = types_module
      types_module.json = json_module

      with patch.dict(sys.modules, {
          "psycopg": psycopg,
          "psycopg.types": types_module,
          "psycopg.types.json": json_module,
      }):
        result = asyncio.run(st.initialize_postgres())

      self.assertTrue(result)
      self.assertTrue(st.postgres_ready)
      self.assertFalse(st.remote_conflict_detected)
      self.assertFalse(st.push_blocked)
      self.assertTrue(connection.committed)

      statements = connection.fake_cursor.statements
      archive_inserts = [
          params for query, params in statements
          if "INSERT INTO astrix_player_save_conflicts" in query
      ]
      self.assertEqual(len(archive_inserts), 3)
      self.assertEqual(
          {params[0] for params in archive_inserts},
          {"railway_local_before_reconciliation", "github_remote_conflict", "railway_local_backup_before_reconciliation"},
      )
      active_inserts = [
          params for query, params in statements
          if "INSERT INTO astrix_player_saves" in query
      ]
      self.assertEqual({params[0] for params in active_inserts}, set(local) | set(remote))
      self.assertEqual(len(queued), 1)
      expected_active = {
          "1001": st.normalize_player(local["1001"]),
          "1002": st.normalize_player(remote["1002"]),
      }
      self.assertEqual(json.loads(queued[0]), expected_active)


if __name__ == "__main__":
  unittest.main()
