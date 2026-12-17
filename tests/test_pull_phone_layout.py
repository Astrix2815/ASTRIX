import asyncio
import unittest
from unittest.mock import patch

from museum.views import PullBannerView
from museum.cog import MuseumGame


class PullPhoneLayoutTests(unittest.TestCase):

    def test_supply_pool_excludes_legacy_game_curios_but_includes_astrix_archive(self):
        cog = MuseumGame.__new__(MuseumGame)
        cog.artifact_pool = {
            "Acheron": {"game": "HSR", "section": "Characters", "rarity": "Mythic"},
            "Signature Armament": {"game": "HSR", "section": "Light Cones", "rarity": "Legendary"},
            "Ruan Mei's Oddity": {"game": "HSR", "section": "Curios", "rarity": "Mythic"},
            "Cosmic Big Lotto": {"game": "HSR", "section": "Curios", "rarity": "Legendary"},
            "Old Relic Set": {"game": "HSR", "section": "Relics", "rarity": "Epic"},
            "The Celestial Meridian": {
                "id": "CUR-002", "game": "ASTRIX", "section": "Curios",
                "rarity": "Common",
            },
        }
        cog._tier_cache_key = None
        cog._refresh_tier_cache()
        self.assertEqual(
            set(cog._all_pool_keys),
            {"Acheron", "Signature Armament", "The Celestial Meridian"},
        )
        self.assertNotIn("Ruan Mei's Oddity", cog._all_pool_keys)
        self.assertNotIn("Cosmic Big Lotto", cog._all_pool_keys)
        self.assertIn("The Celestial Meridian", cog._by_tier["Common"])

    def test_pull_page_arrows_are_icon_only_on_phone_and_pc(self):
        for phone_mode in (True, False):
            with self.subTest(phone_mode=phone_mode):
                with patch("museum.views._saved_phone_mode", return_value=phone_mode):
                    view = PullBannerView(
                        cog=None,
                        user_id=123,
                        results=[{"name": "Acheron", "game": "HSR", "rarity": "Mythic"}],
                    )
                arrows = [
                    item for item in view.children
                    if getattr(item, "_astrix_icon_only", False)
                ]
                self.assertEqual(len(arrows), 2)
                self.assertEqual({str(item.emoji) for item in arrows}, {"◀️", "▶️"})
                self.assertTrue(all(item.label is None for item in arrows))

    def test_open_pull_refreshes_saved_phone_mode_and_language(self):
        class FakeCog:
            def __init__(self):
                self.player = {"phone_mode": False, "language": "en"}

            def _load_player_snapshot(self, user_id):
                return dict(self.player)

        cog = FakeCog()
        view = PullBannerView(
            cog=cog,
            user_id=123,
            results=[{"name": "Acheron", "game": "HSR", "rarity": "Mythic"}],
        )
        self.assertFalse(view.phone_mode)
        self.assertEqual(view.per_page, 4)

        cog.player.update({"phone_mode": True, "language": "vi"})
        self.assertTrue(asyncio.run(view._refresh_saved_preferences()))
        self.assertTrue(view.phone_mode)
        self.assertEqual(view.per_page, 1)
        self.assertEqual(view.language, "vi")
        self.assertTrue(view.show_detail)
        self.assertEqual(view.page, 0)

    def test_pull_view_reuses_preferences_supplied_by_command(self):
        class NoReadCog:
            def _load_saves(self):
                raise AssertionError("Pull constructor performed an unnecessary save read")

            def _load_player_snapshot(self, user_id):
                raise AssertionError("Pull constructor performed an unnecessary snapshot read")

        view = PullBannerView(
            cog=NoReadCog(),
            user_id=123,
            results=[{"name": "Acheron", "game": "HSR", "rarity": "Mythic"}],
            phone_mode=True,
            language="vi",
        )
        self.assertTrue(view.phone_mode)
        self.assertEqual(view.language, "vi")
        self.assertEqual(view.per_page, 1)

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

        from PIL import Image
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as image:
            image_path = image.name
        Image.new("RGB", (2400, 1600), (80, 70, 120)).save(image_path, format="PNG")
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
            self.assertEqual(embed.image.url, "attachment://astrix_pull_discovery.webp")
            self.assertEqual(len(files), 1)
            panel.assert_not_called()
            for attachment in files:
                attachment.close()
        finally:
            os.unlink(image_path)
