import io
import unittest
from unittest.mock import Mock, patch

import discord
from PIL import Image

from museum.interaction_ui import AstrixLayoutView
from museum.views import SectionedMuseumView


class _FakeMuseumLogic:
    def __init__(self, cog, user_id, player, display_name="Curator"):
        self.cog = cog
        self.uid = str(user_id)
        self.player = dict(player)
        self.display_name = display_name
        self.language = player.get("language", "en")
        self.phone_mode = bool(player.get("phone_mode", False))
        self.PER_PAGE = 2 if self.phone_mode else 4
        self.category_filter = "All"
        self.sort_order = "az"
        self.search_query = ""
        self.page = 0
        self.message = None

    def clear_items(self):
        return None

    def _get_displayed(self, player=None):
        return ["Curio A", "Curio B", "Curio C", "Curio D", "Curio E"]

    def _get_active_displayed(self, player=None):
        return ["Curio A"]

    async def _check_owner(self, interaction):
        return True

    def build_payload(self, player=None):
        embed = discord.Embed(title="ASTRIX Curio Museum",
                              description="Restored Curios and display status.")
        if not self.phone_mode:
            embed.add_field(name="Collection", value="5 Curios · All")
            embed.add_field(name="Exhibition", value="1 / 3 displayed")
        image = Image.new("RGB", (1200, 360), (20, 22, 36))
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        return embed, [discord.File(io.BytesIO(buffer.getvalue()), filename="museum.jpg")]


class SectionedMuseumTests(unittest.TestCase):
    def _build(self, phone_mode):
        cog = Mock()
        cog._has_active_item.return_value = True
        cog._item_toggle_default.return_value = False
        player = {
            "language": "vi", "phone_mode": phone_mode,
            "owned_items": ["auto_curate", "auto_upgrade"],
            "item_toggles": {"auto_curate": True, "auto_upgrade": False},
        }
        with patch("museum.views.MuseumView", _FakeMuseumLogic):
            return SectionedMuseumView(cog, 42, player, display_name="Curator")

    def test_desktop_museum_uses_components_v2_and_curio_actions(self):
        view = self._build(False)
        self.assertIsInstance(view, AstrixLayoutView)
        names = [type(child).__name__ for child in view.children]
        self.assertIn("MediaGallery", names)
        self.assertIn("TextDisplay", names)
        self.assertGreaterEqual(names.count("ActionRow"), 4)
        self.assertTrue(view.banner_files)
        labels = [
            str(getattr(child, "label", ""))
            for row in view.children if isinstance(row, discord.ui.ActionRow)
            for child in row.children
        ]
        self.assertTrue(any("Search" in label or "Tìm" in label for label in labels))
        self.assertTrue(any("Upgrades" in label or "Nâng" in label for label in labels))

    def test_phone_museum_keeps_visual_art_and_compact_controls(self):
        view = self._build(True)
        self.assertIsInstance(view, AstrixLayoutView)
        self.assertTrue(view.phone_mode)
        self.assertTrue(view.banner_files)
        names = [type(child).__name__ for child in view.children]
        self.assertIn("MediaGallery", names)
        self.assertIn("TextDisplay", names)
        action_rows = [child for child in view.children if isinstance(child, discord.ui.ActionRow)]
        self.assertLessEqual(len(action_rows), 4)
