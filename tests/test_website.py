import unittest
from unittest.mock import patch
from aiohttp.test_utils import TestClient, TestServer
from aiohttp import web

from museum.website import register_routes
import museum.website as website


class WebsiteRouteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = web.Application()
        register_routes(self.app)
        self.client = TestClient(TestServer(self.app))
        with patch.object(website, "_oauth_configured", return_value=False):
            await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()

    async def test_public_pages(self):
        for path, expected in (
            ("/", "Multiverse Museum"),
            ("/terms", "Terms of Service"),
            ("/privacy", "Privacy Policy"),
        ):
            response = await self.client.get(path)
            self.assertEqual(response.status, 200)
            body = await response.text()
            self.assertIn(expected, body)
            self.assertIn("ASTRIX", body)

    async def test_linked_roles_requires_credentials(self):
        with patch.object(website, "_oauth_configured", return_value=False):
            response = await self.client.get("/verify-user")
        self.assertEqual(response.status, 503)
        self.assertIn("being configured", await response.text())


if __name__ == "__main__":
    unittest.main()
