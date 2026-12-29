import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from aiohttp import web

from museum.arcade_web_api import (
    _auth_user_id,
    _read_json,
    act_on_arcade_session,
    create_arcade_session,
    register_arcade_web_routes,
)


TOKEN = "unit-test-pocket-worlds-arcade-bridge-secret-with-entropy"
USER_ID = "916666884201189376"


def request_with_headers(headers):
    return SimpleNamespace(headers=headers)


class PocketWorldsArcadeWebApiTests(unittest.TestCase):
    def test_rejects_missing_or_invalid_bridge_credentials(self):
        with patch.dict(os.environ, {"POCKET_WORLDS_BRIDGE_TOKEN": TOKEN}):
            owner_id, error = _auth_user_id(request_with_headers({
                "Authorization": "Bearer wrong-token",
                "X-ASTRIX-Discord-User": USER_ID,
            }))
        self.assertIsNone(owner_id)
        self.assertEqual(error.status, 401)

    def test_rejects_browser_or_malformed_discord_identity(self):
        with patch.dict(os.environ, {"POCKET_WORLDS_BRIDGE_TOKEN": TOKEN}):
            owner_id, error = _auth_user_id(request_with_headers({
                "Authorization": "Bearer " + TOKEN,
                "X-ASTRIX-Discord-User": "not-a-discord-id",
            }))
        self.assertIsNone(owner_id)
        self.assertEqual(error.status, 400)

    def test_accepts_only_the_identity_from_the_trusted_backend_header(self):
        with patch.dict(os.environ, {"POCKET_WORLDS_BRIDGE_TOKEN": TOKEN}):
            owner_id, error = _auth_user_id(request_with_headers({
                "Authorization": "Bearer " + TOKEN,
                "X-ASTRIX-Discord-User": USER_ID,
            }))
        self.assertIsNone(error)
        self.assertEqual(owner_id, int(USER_ID))

    def test_route_registration_is_single_and_complete(self):
        app = web.Application()
        register_arcade_web_routes(app, object())
        route_pairs = [
            (route.method, route.resource.canonical)
            for route in app.router.routes()
        ]
        expected = [
            ("POST", "/v1/pocket-worlds/arcade/session"),
            ("GET", "/v1/pocket-worlds/arcade/session"),
            ("POST", "/v1/pocket-worlds/arcade/action"),
        ]
        for item in expected:
            self.assertEqual(route_pairs.count(item), 1, item)


class PocketWorldsArcadeInputValidationTests(unittest.IsolatedAsyncioTestCase):
    def _request(self, body=b"", *, headers=None, content_length=None):
        async def read():
            return body
        return SimpleNamespace(
            headers={
                "Authorization": "Bearer " + TOKEN,
                "X-ASTRIX-Discord-User": USER_ID,
                **(headers or {}),
            },
            content_length=len(body) if content_length is None else content_length,
            read=read,
        )

    async def test_read_json_accepts_an_empty_or_object_body(self):
        self.assertEqual(await _read_json(self._request(b"")), {})
        self.assertEqual(await _read_json(self._request(b'{"game":"memory"}')), {"game": "memory"})

    async def test_read_json_rejects_malformed_json_and_non_object_values(self):
        with self.assertRaises(web.HTTPBadRequest):
            await _read_json(self._request(b"{"))
        with self.assertRaises(web.HTTPBadRequest):
            await _read_json(self._request(b'["memory"]'))

    async def test_read_json_rejects_declared_or_actual_oversized_payloads(self):
        too_large = b"x" * (64 * 1024 + 1)
        with self.assertRaises(web.HTTPRequestEntityTooLarge):
            await _read_json(self._request(b"", content_length=len(too_large)))
        with self.assertRaises(web.HTTPRequestEntityTooLarge):
            await _read_json(self._request(too_large, content_length=0))

    async def test_session_creation_rejects_invalid_game_and_difficulty_before_engine_access(self):
        with patch.dict(os.environ, {"POCKET_WORLDS_BRIDGE_TOKEN": TOKEN}):
            invalid_game = await create_arcade_session(
                self._request(b'{"game":"unknown","difficulty":"adept"}'),
                None,
            )
            invalid_difficulty = await create_arcade_session(
                self._request(b'{"game":"memory","difficulty":"ultra"}'),
                None,
            )
        self.assertEqual(invalid_game.status, 400)
        self.assertEqual(json.loads(invalid_game.text)["code"], "INVALID_GAME")
        self.assertEqual(invalid_difficulty.status, 400)
        self.assertEqual(json.loads(invalid_difficulty.text)["code"], "INVALID_DIFFICULTY")

    async def test_action_rejects_forged_run_id_before_lookup(self):
        with patch.dict(os.environ, {"POCKET_WORLDS_BRIDGE_TOKEN": TOKEN}):
            response = await act_on_arcade_session(
                self._request(b'{"runId":"not-a-run","type":"control","actionId":"finish"}'),
                None,
            )
        self.assertEqual(response.status, 400)
        self.assertEqual(json.loads(response.text)["code"], "INVALID_RUN")


if __name__ == "__main__":
    unittest.main()
