import unittest
from types import SimpleNamespace

from museum.config import is_allowed_gameplay_channel


class PublicCommandChannelAccessTests(unittest.TestCase):
    def test_commands_are_not_bound_to_developer_guild_category_ids(self):
        channels = (
            SimpleNamespace(id=1, category_id=1582431406850834674),
            SimpleNamespace(id=2, category_id=1576850144614289548),
            SimpleNamespace(id=3, category_id=999999999999999999),
            SimpleNamespace(id=4, category_id=None),
            SimpleNamespace(
                id=5,
                category_id=None,
                parent=SimpleNamespace(category_id=999999999999999999),
            ),
        )
        for channel in channels:
            with self.subTest(channel_id=channel.id):
                self.assertTrue(is_allowed_gameplay_channel(channel))

    def test_commands_remain_available_when_discord_channel_context_is_missing(self):
        # Some interaction checks run before Discord has hydrated channel data.
        # Missing optional channel metadata must not turn public commands into
        # an installation-specific feature.
        self.assertTrue(is_allowed_gameplay_channel(None))


if __name__ == "__main__":
    unittest.main()
