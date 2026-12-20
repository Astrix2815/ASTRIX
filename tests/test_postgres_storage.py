import asyncio
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from _loader import load

SaveStorage = load("storage").SaveStorage


class FakeCursor:
    def __init__(self, rows):
        self.rows = rows
        self.statements = []
        self.records = dict(rows)
        self.conflicts = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def execute(self, query, params=None):
        self.statements.append((query, params))
        if "SELECT payload FROM astrix_player_saves" in query:
            key = str(params[0])
            self.rows = [(self.records[key],)] if key in self.records else []
        elif "INSERT INTO astrix_player_save_conflicts" in query and params:
            self.conflicts.append(params)
        elif "INSERT INTO astrix_player_saves" in query and params:
            self.records[str(params[0])] = params[1]
        elif "DELETE FROM astrix_player_saves" in query:
            if params:
                self.records.pop(str(params[0]), None)
            else:
                self.records.clear()
        elif "SELECT record_key, payload FROM astrix_player_saves" in query:
            self.rows = list(self.records.items())

    async def fetchone(self):
        return self.rows[0] if self.rows else None

    async def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, rows):
        self.fake_cursor = FakeCursor(rows)
        self.committed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def cursor(self):
        return self.fake_cursor

    async def commit(self):
        self.committed = True


def install_fake_psycopg(rows):
    connection = FakeConnection(rows)
    psycopg = types.ModuleType("psycopg")
    psycopg.__path__ = []

    class AsyncConnection:
        @staticmethod
        async def connect(*args, **kwargs):
            return connection

    psycopg.AsyncConnection = AsyncConnection
    types_module = types.ModuleType("psycopg.types")
    types_module.__path__ = []
    json_module = types.ModuleType("psycopg.types.json")
    json_module.Jsonb = lambda value: value
    psycopg.types = types_module
    types_module.json = json_module
    return connection, {
        "psycopg": psycopg,
        "psycopg.types": types_module,
        "psycopg.types.json": json_module,
    }


class PostgresStorageRestoreTests(unittest.TestCase):
    def test_restores_neon_records_into_local_json_working_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_path = os.path.join(tmp, "museum_saves.json")
            rows = [("123", {"coins": 75, "fragments": {}})]
            connection, modules = install_fake_psycopg(rows)
            storage = SaveStorage(save_path)
            storage.database_url = "postgresql://test.invalid/db"

            with patch.dict(sys.modules, modules):
                ready = asyncio.run(storage.initialize_postgres())

            self.assertTrue(ready)
            self.assertTrue(storage.postgres_ready)
            self.assertTrue(connection.committed)
            with open(save_path, "r", encoding="utf-8") as handle:
                restored = json.load(handle)
            self.assertEqual(restored["123"]["coins"], 75)

    def test_migrates_existing_local_json_into_empty_neon_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_path = os.path.join(tmp, "museum_saves.json")
            with open(save_path, "w", encoding="utf-8") as handle:
                json.dump({"123": {"coins": 90}}, handle)
            connection, modules = install_fake_psycopg([])
            storage = SaveStorage(save_path)
            storage.database_url = "postgresql://test.invalid/db"

            with patch.dict(sys.modules, modules):
                ready = asyncio.run(storage.initialize_postgres())

            self.assertTrue(ready)
            self.assertTrue(storage.postgres_ready)
            self.assertTrue(connection.committed)
            inserts = [
                params for query, params in connection.fake_cursor.statements
                if "INSERT INTO astrix_player_saves" in query
            ]
            self.assertEqual(len(inserts), 1)
            self.assertEqual(inserts[0][0], "123")
            self.assertEqual(inserts[0][1]["coins"], 90)

    def test_divergent_local_and_neon_snapshots_are_archived_and_merged_safely(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_path = os.path.join(tmp, "museum_saves.json")
            local = {
                "123": {"coins": 10, "profile": {"title": "local-title"}},
                "456": {"coins": 5},
            }
            neon = {
                "123": {"coins": 20, "profile": {"banner": "neon-banner"}},
                "789": {"coins": 30},
            }
            with open(save_path, "w", encoding="utf-8") as handle:
                json.dump(local, handle)
            connection, modules = install_fake_psycopg(list(neon.items()))
            storage = SaveStorage(save_path)
            storage.database_url = "postgresql://test.invalid/db"

            with patch.dict(sys.modules, modules):
                ready = asyncio.run(storage.initialize_postgres())

            expected = {
                "123": {
                    "coins": 10,
                    "profile": {"title": "local-title", "banner": "neon-banner"},
                },
                "456": {"coins": 5},
                "789": {"coins": 30},
            }
            expected = storage._normalize_loaded_dict(expected)
            self.assertTrue(ready)
            self.assertTrue(storage.postgres_ready)
            self.assertTrue(connection.committed)
            self.assertEqual(connection.fake_cursor.records, expected)
            self.assertEqual(connection.fake_cursor.conflicts[0][0], "railway_local_before_reconciliation")
            self.assertEqual(connection.fake_cursor.conflicts[1][0], "neon_before_reconciliation")
            with open(save_path, "r", encoding="utf-8") as handle:
                self.assertEqual(json.load(handle), expected)

    def test_snapshot_merge_prefers_local_only_for_same_leaf_conflicts(self):
        local = {
            "123": {
                "coins": 10,
                "profile": {"title": "local", "badge": "gold"},
                "team": ["a", "b"],
            }
        }
        neon = {
            "123": {
                "coins": 20,
                "profile": {"title": "neon", "banner": "cosmic"},
                "team": ["c"],
            },
            "789": {"coins": 30},
        }

        merged, conflicts = SaveStorage._merge_startup_snapshots(local, neon)

        self.assertEqual(merged["123"]["coins"], 10)
        self.assertEqual(merged["123"]["profile"], {
            "title": "local",
            "badge": "gold",
            "banner": "cosmic",
        })
        self.assertEqual(merged["123"]["team"], ["a", "b"])
        self.assertEqual(merged["789"]["coins"], 30)
        self.assertEqual(conflicts, 3)



class PostgresConcurrentWriteTests(unittest.TestCase):
    def _storage(self, tmp, remote):
        save_path = os.path.join(tmp, "museum_saves.json")
        connection, modules = install_fake_psycopg(list(remote.items()))
        storage = SaveStorage(save_path)
        storage.database_url = "postgresql://test.invalid/db"
        storage.postgres_ready = True
        return storage, connection, modules

    def test_merges_disjoint_player_fields_from_two_replicas(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = {"coins": 100, "museum_lv": 1}
            storage, connection, modules = self._storage(
                tmp, {"123": {"coins": 100, "museum_lv": 1}}
            )
            snapshot = {"123": {"coins": 125, "museum_lv": 1}}
            with patch.dict(sys.modules, modules):
                result = asyncio.run(storage._persist_postgres(
                    json.dumps(snapshot), {"123": base}
                ))
            self.assertEqual(result["123"], {"coins": 125, "museum_lv": 1})
            player_locks = [
                (query, params)
                for query, params in connection.fake_cursor.statements
                if "pg_advisory_xact_lock" in query
            ]
            self.assertEqual(len(player_locks), 1)
            self.assertEqual(
                player_locks[0][1],
                ("astrix_player_saves_v1", "123"),
            )
            connection.fake_cursor.records["123"] = {
                "coins": 125, "museum_lv": 1
            }
            snapshot2 = {"123": {"coins": 100, "museum_lv": 2}}
            with patch.dict(sys.modules, modules):
                result2 = asyncio.run(storage._persist_postgres(
                    json.dumps(snapshot2),
                    {"123": {"coins": 100, "museum_lv": 1}},
                ))
            self.assertEqual(result2["123"], {"coins": 125, "museum_lv": 2})

    def test_merges_overlapping_coin_deltas_without_losing_balance(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage, connection, modules = self._storage(
                tmp, {"123": {"coins": 110, "museum_lv": 1}}
            )
            snapshot = {"123": {"coins": 120, "museum_lv": 1}}
            with patch.dict(sys.modules, modules):
                result = asyncio.run(storage._persist_postgres(
                    json.dumps(snapshot),
                    {"123": {"coins": 100, "museum_lv": 1}},
                ))
            self.assertEqual(result["123"]["coins"], 130)
            self.assertEqual(connection.fake_cursor.records["123"]["coins"], 130)


    def test_merges_concurrent_fragment_increments_without_losing_either(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage, connection, modules = self._storage(
                tmp, {"123": {"coins": 100, "fragments": {"CUR-001": 3}}}
            )
            snapshot = {"123": {"coins": 100, "fragments": {"CUR-001": 4}}}
            base = {"123": {"coins": 100, "fragments": {"CUR-001": 2}}}
            with patch.dict(sys.modules, modules):
                result = asyncio.run(storage._persist_postgres(
                    json.dumps(snapshot), base
                ))
            self.assertEqual(result["123"]["fragments"]["CUR-001"], 5)
            self.assertEqual(
                connection.fake_cursor.records["123"]["fragments"]["CUR-001"], 5
            )

    def test_merges_fragment_delta_when_legacy_remote_row_omits_fragments(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage, connection, modules = self._storage(
                tmp, {"123": {"coins": 100}}
            )
            snapshot = {"123": {"coins": 100, "fragments": {"CUR-002": 1}}}
            base = {"123": {"coins": 100, "fragments": {}}}
            with patch.dict(sys.modules, modules):
                result = asyncio.run(storage._persist_postgres(
                    json.dumps(snapshot), base
                ))
            self.assertEqual(result["123"]["fragments"], {"CUR-002": 1})

    def test_duplicate_concurrent_fragment_unlock_remains_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage, connection, modules = self._storage(
                tmp, {"123": {"coins": 100, "fragments": {}}}
            )
            snapshot = {"123": {"coins": 100, "fragments": {}}}
            base = {"123": {"coins": 100, "fragments": {"CUR-003": 2}}}
            with patch.dict(sys.modules, modules):
                result = asyncio.run(storage._persist_postgres(
                    json.dumps(snapshot), base
                ))
            self.assertEqual(result["123"]["fragments"], {})

    def test_invalid_concurrent_fragment_values_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage, connection, modules = self._storage(
                tmp, {"123": {"coins": 100, "fragments": {"CUR-004": "legacy-b"}}}
            )
            snapshot = {"123": {"coins": 100, "fragments": {"CUR-004": "legacy-a"}}}
            base = {"123": {"coins": 100, "fragments": {"CUR-004": "legacy-base"}}}
            with patch.dict(sys.modules, modules):
                with self.assertRaisesRegex(Exception, "field fragments changed concurrently"):
                    asyncio.run(storage._persist_postgres(json.dumps(snapshot), base))


    def test_merges_concurrent_fragment_updates_on_disjoint_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = {"123": {"coins": 100, "fragments": {"Alpha": 1, "Beta": 1}}}
            storage, connection, modules = self._storage(tmp, base)
            alpha_update = {"123": {"coins": 100, "fragments": {"Alpha": 2, "Beta": 1}}}
            with patch.dict(sys.modules, modules):
                asyncio.run(storage._persist_postgres(json.dumps(alpha_update), base))
            beta_update = {"123": {"coins": 100, "fragments": {"Alpha": 1, "Beta": 2}}}
            with patch.dict(sys.modules, modules):
                result = asyncio.run(storage._persist_postgres(json.dumps(beta_update), base))
            self.assertEqual(result["123"]["fragments"], {"Alpha": 2, "Beta": 2})

    def test_rejects_identical_concurrent_increment_of_same_fragment(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = {"123": {"coins": 100, "fragments": {"Alpha": 1}}}
            remote = {"123": {"coins": 100, "fragments": {"Alpha": 2}}}
            storage, connection, modules = self._storage(tmp, remote)
            mine = {"123": {"coins": 100, "fragments": {"Alpha": 2}}}
            with patch.dict(sys.modules, modules):
                with self.assertRaisesRegex(Exception, "field fragments changed concurrently"):
                    asyncio.run(storage._persist_postgres(json.dumps(mine), base))
            self.assertEqual(connection.fake_cursor.records["123"]["fragments"]["Alpha"], 2)

    def test_rejects_fragment_unlock_removal_if_remote_incremented_concurrently(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = {"123": {"coins": 100, "fragments": {"Alpha": 2}}}
            remote = {"123": {"coins": 100, "fragments": {"Alpha": 3}}}
            storage, connection, modules = self._storage(tmp, remote)
            mine = {"123": {"coins": 100, "fragments": {}}}
            with patch.dict(sys.modules, modules):
                with self.assertRaisesRegex(Exception, "field fragments changed concurrently"):
                    asyncio.run(storage._persist_postgres(json.dumps(mine), base))
            self.assertEqual(connection.fake_cursor.records["123"]["fragments"]["Alpha"], 3)

    def test_rejects_identical_concurrent_coin_delta_as_ambiguous(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = {"123": {"coins": 100}}
            remote = {"123": {"coins": 110}}
            storage, connection, modules = self._storage(tmp, remote)
            mine = {"123": {"coins": 110}}
            with patch.dict(sys.modules, modules):
                with self.assertRaisesRegex(Exception, "field coins changed concurrently"):
                    asyncio.run(storage._persist_postgres(json.dumps(mine), base))
            self.assertEqual(connection.fake_cursor.records["123"]["coins"], 110)



if __name__ == "__main__":
    unittest.main()
