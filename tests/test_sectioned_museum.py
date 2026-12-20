import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import discord
from PIL import Image, ImageDraw, ImageStat

from museum.catalog import ASTRIX_CURIO_ARCHIVE
from museum.interaction_ui import AstrixLayoutView
from museum import stitch_renderers
from museum.views import SectionedMuseumView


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
        with tempfile.TemporaryDirectory() as directory:
            art_path = Path(directory) / "curio-artwork.png"
            artwork = Image.new("RGB", (420, 560), (54, 32, 104))
            draw = ImageDraw.Draw(artwork)
            draw.ellipse((90, 80, 330, 320), fill=(225, 178, 88))
            draw.polygon(
                [(210, 25), (365, 420), (210, 520), (55, 420)],
                outline=(92, 225, 230), width=12,
            )
            artwork.save(art_path, format="PNG")

            archive = list(ASTRIX_CURIO_ARCHIVE[:4])
            pool = {
                item["name"]: {
                    **item,
                    "game": "ASTRIX",
                    "section": "Curios",
                    "rarity": "Legendary",
                    "description": (
                        "An original ASTRIX discovery preserved in the "
                        "Multiverse Archive for generations."
                    ),
                    "local_image": str(art_path),
                }
                for item in archive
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

            # Exercise the production MuseumView + Pillow renderers, not a
            # mocked payload. The spy proves item artwork is actually opened
            # and composited for both desktop and saved Phone Mode.
            with patch(
                "museum.stitch_renderers._paste_art",
                wraps=stitch_renderers._paste_art,
            ) as paste_art:
                view = SectionedMuseumView(
                    cog, 42, player, display_name="Silver"
                )
                self.assertIsInstance(view, AstrixLayoutView)
                self.assertTrue(view.banner_files)
                self.assertGreater(paste_art.call_count, 0)
                self.assertTrue(
                    any(str(art_path) in repr(call.args)
                        for call in paste_art.call_args_list),
                    "the rendered Museum must use the Curio artwork file",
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
        self.assertEqual(dimensions, (1200, 560))

    def test_phone_museum_uses_components_v2_and_renders_compact_artwork(self):
        dimensions = self._build_real_view(True, language="hi")
        self.assertEqual(dimensions[0], 1200)
        # The Phone Mode hero is composed above a vertically stacked gallery.
        self.assertGreaterEqual(dimensions[1], 1200)


if __name__ == "__main__":
    unittest.main()
