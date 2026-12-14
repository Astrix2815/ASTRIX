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

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def execute(self, query, params=None):
        self.statements.append((query, params))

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

    def test_divergent_local_and_neon_snapshots_pause_activation_and_preserve_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_path = os.path.join(tmp, "museum_saves.json")
            with open(save_path, "w", encoding="utf-8") as handle:
                json.dump({"123": {"coins": 10}}, handle)
            connection, modules = install_fake_psycopg([("123", {"coins": 20})])
            storage = SaveStorage(save_path)
            storage.database_url = "postgresql://test.invalid/db"

            with patch.dict(sys.modules, modules):
                ready = asyncio.run(storage.initialize_postgres())

            self.assertFalse(ready)
            self.assertFalse(storage.postgres_ready)
            self.assertEqual(storage.postgres_error, "RuntimeError")
            with open(save_path, "r", encoding="utf-8") as handle:
                preserved = json.load(handle)
            self.assertEqual(preserved["123"]["coins"], 10)
            conflicts = list(Path(tmp).glob("museum_saves.json.remote-conflict-*"))
            self.assertEqual(len(conflicts), 1)
            self.assertFalse(connection.committed)


if __name__ == "__main__":
    unittest.main()
