import unittest
from pathlib import Path
from unittest.mock import patch

import discord
from PIL import Image, ImageStat

from museum.catalog import ASTRIX_CURIO_ARCHIVE
from museum.interaction_ui import AstrixLayoutView
from museum import stitch_renderers
from museum.views import MuseumView, SectionedMuseumView


class _RenderMuseumCog:
    def __init__(self, artifact_pool):
        self.artifact_pool = artifact_pool

    def _compute_synergy(self, player):
        return 1.25

    def _has_active_item(self, player, item_id):
        return False

    def _item_toggle_default(self, item_id):
        return False


class SectionedMuseumTests(unittest.TestCase):
    def _build_real_view(self, phone_mode, language="vi"):
        root = Path(__file__).resolve().parents[1]
        curio_dir = root / "Curio"
        archive = list(ASTRIX_CURIO_ARCHIVE[:4])
        art_paths = {}
        pool = {}
        for item in archive:
            matches = sorted(curio_dir.glob(f"{item['id']}*.webp"))
            self.assertEqual(
                len(matches), 1,
                f"expected one checked-in artwork for {item['id']}",
            )
            art_paths[item["name"]] = matches[0]
            pool[item["name"]] = {
                **item,
                "game": "ASTRIX",
                "section": "Curios",
                "rarity": "Legendary",
                "description": (
                    "An original ASTRIX discovery preserved in the "
                    "Multiverse Archive for generations."
                ),
                "local_image": str(matches[0]),
            }

        names = [item["name"] for item in archive]
        player = {
            "language": language,
            "phone_mode": phone_mode,
            "museum_name": "Silver",
            "museum_lv": 4,
            "completed": names,
            "displayed": names[:1],
            "owned_items": [],
            "item_toggles": {},
        }
        cog = _RenderMuseumCog(pool)

        # Exercise the production MuseumView + Pillow renderers with the actual
        # CUR-### WebP files checked into the repository, not a mocked payload
        # or a synthetic image fixture.
        with patch(
            "museum.stitch_renderers._paste_art",
            wraps=stitch_renderers._paste_art,
        ) as paste_art:
            logic = MuseumView(cog, 42, player, display_name="Silver")
            initial_payload = logic.build_payload(player)
            view = SectionedMuseumView(
                cog, 42, player, display_name="Silver",
                initial_payload=initial_payload,
            )
            self.assertIsInstance(view, AstrixLayoutView)
            self.assertTrue(view.banner_files)
            self.assertGreater(paste_art.call_count, 0)
            rendered_paths = {
                str(path)
                for path in art_paths.values()
                if any(str(path) in repr(call.args) for call in paste_art.call_args_list)
            }
            self.assertIn(
                str(art_paths[names[0]]), rendered_paths,
                "the featured Museum artwork must be a real CUR-### WebP",
            )
            if not phone_mode:
                self.assertEqual(
                    rendered_paths, {str(path) for path in art_paths.values()},
                    "the desktop 2×2 gallery must render all four Curio artworks",
                )

        rendered_file = view.banner_files[0]
        rendered_file.fp.seek(0)
        with Image.open(rendered_file.fp) as rendered:
            rendered.load()
            self.assertEqual(rendered.width, 1200)
            self.assertGreater(rendered.height, 500)
            self.assertGreater(
                sum(ImageStat.Stat(rendered.convert("RGB")).var), 0
            )
            dimensions = rendered.size

        names_in_view = [type(child).__name__ for child in view.children]
        self.assertIn("MediaGallery", names_in_view)
        self.assertIn("TextDisplay", names_in_view)
        text_displays = [
            child for child in view.children
            if isinstance(child, discord.ui.TextDisplay)
        ]
        self.assertTrue(text_displays)
        self.assertLessEqual(len(text_displays[0].content), 3900)
        action_rows = [
            child for child in view.children
            if isinstance(child, discord.ui.ActionRow)
        ]
        self.assertLessEqual(len(action_rows), 4)
        return dimensions

    def test_desktop_museum_uses_components_v2_and_renders_real_2x2_artwork(self):
        dimensions = self._build_real_view(False, language="ja")
        self.assertEqual(dimensions, (1200, 770))

    def test_phone_museum_uses_components_v2_and_renders_compact_artwork(self):
        dimensions = self._build_real_view(True, language="hi")
        self.assertEqual(dimensions[0], 1200)
        # The Phone Mode hero is composed above a vertically stacked gallery.
        self.assertGreaterEqual(dimensions[1], 1200)

    def test_stitch_museum_references_are_curio_only_and_use_archive_art(self):
        root = Path(__file__).resolve().parents[1]
        desktop = (root / "ASTRIX_STITCH_UI" / "museum.html").read_text(encoding="utf-8")
        phone = (root / "ASTRIX_STITCH_UI" / "museum_phone.html").read_text(encoding="utf-8")

        for reference in (desktop, phone):
            self.assertIn("CUR-001", reference)
            self.assertIn("The Atlas of Dying Stars", reference)
            self.assertIn("CUR-002", reference)
            self.assertIn("The Celestial Meridian", reference)
            self.assertNotIn("Acheron", reference)
            self.assertNotIn("Jinhsi", reference)
            self.assertNotIn("Zhongli", reference)
            self.assertNotIn("102 / 102", reference)

        self.assertIn("width:1200px; height:770px", desktop)
        self.assertIn("../Curio/CUR-001_the_atlas_of_dying_stars.webp", desktop)
        self.assertIn("../Curio/CUR-001_the_atlas_of_dying_stars.webp", phone)


if __name__ == "__main__":
    unittest.main()
