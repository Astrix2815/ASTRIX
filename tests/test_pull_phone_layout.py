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
        self.assertEqual(len(selects), 2)
        self.assertEqual(len(view.children), 7)

    def test_combined_filter_keeps_game_and_tier_filters_in_one_select(self):
        with patch("museum.views._saved_phone_mode", return_value=True):
            view = PullBannerView(
                cog=None,
                user_id=123,
                results=[{"name": "Acheron", "game": "HSR", "rarity": "Mythic"}],
            )
        filter_select = next(
            item for item in view.children
            if item.__class__.__name__ == "Select" and item.row == 1
        )
        values = {option.value for option in filter_select.options}
        self.assertIn("game|HSR", values)
        self.assertIn("tier|Mythic", values)
        self.assertIn("game|All", values)
        self.assertIn("tier|All", values)
        self.assertEqual(sum(bool(option.default) for option in filter_select.options), 0)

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
        self.assertEqual(len(selects), 3)


    def test_phone_pull_is_compact_and_uses_full_artwork(self):
        import os
        import tempfile
        from unittest.mock import patch

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as image:
            image.write(b"not-a-real-image-but-an-existing-attachment")
            image_path = image.name
        try:
            with patch("museum.views._saved_phone_mode", return_value=True):
                view = PullBannerView(cog=None, user_id=123, results=[])
            entries = [{
                "name": "Acheron",
                "game": "HSR",
                "rarity": "Mythic",
                "section": "Characters",
                "tag": "",
                "local_image": image_path,
                "image_url": None,
            }]
            with patch.object(view, "_normalized_entries", return_value=entries), \
                 patch("museum.views._panel_discord_file") as panel:
                embed, files = view.build_payload()
            self.assertLess(len(embed.description), 140)
            self.assertFalse(any("Summon Rates" in field.name for field in embed.fields))
            self.assertEqual(embed.image.url, f"attachment://{os.path.basename(image_path)}")
            self.assertEqual(len(files), 1)
            panel.assert_not_called()
            for attachment in files:
                attachment.close()
        finally:
            os.unlink(image_path)
