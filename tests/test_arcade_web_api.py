import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from aiohttp import web

from museum.arcade_web_api import _auth_user_id, register_arcade_web_routes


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


if __name__ == "__main__":
    unittest.main()
