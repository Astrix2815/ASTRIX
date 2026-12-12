import unittest
from unittest.mock import patch

from museum.views import PullBannerView


class PullPhoneLayoutTests(unittest.TestCase):
    def test_phone_mode_shows_one_artwork_detail_per_page_without_extra_picker(self):
        with patch("museum.views._saved_phone_mode", return_value=True):
            view = PullBannerView(
                cog=None,
                user_id=123,
                results=[{"name": "Acheron", "game": "HSR", "rarity": "Mythic"}],
            )
        self.assertTrue(view.phone_mode)
        self.assertEqual(view.per_page, 1)
        self.assertTrue(view.show_detail)
        selects = [item for item in view.children if item.__class__.__name__ == "Select"]
        self.assertEqual(len(selects), 3)
        self.assertEqual(len(view.children), 8)

    def test_desktop_pull_layout_keeps_the_multi_result_picker(self):
        with patch("museum.views._saved_phone_mode", return_value=False):
            view = PullBannerView(
                cog=None,
                user_id=123,
                results=[{"name": "Acheron", "game": "HSR", "rarity": "Mythic"}],
            )
        self.assertFalse(view.phone_mode)
        self.assertEqual(view.per_page, 4)
        self.assertFalse(view.show_detail)
        selects = [item for item in view.children if item.__class__.__name__ == "Select"]
        self.assertEqual(len(selects), 4)
