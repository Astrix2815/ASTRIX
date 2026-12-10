"""Single-message dropdown navigation for the Profile and the Museum hub.

Uses fake interaction objects; the renderer is patched so each test also records
which banner tab was requested. Needs discord.py (skipped where it is missing).
"""
import asyncio
import unittest
from types import SimpleNamespace
from unittest import mock

from PIL import Image

try:
    import discord
    from museum import views
    HAVE_DISCORD = True
except ImportError:  # pragma: no cover
    HAVE_DISCORD = False

OWNER, STRANGER = 111, 222


class FakeInteraction:
    def __init__(self, uid=OWNER, values=None):
        self.calls = []
        self.user = SimpleNamespace(id=uid, display_name="Tester")
        self.data = {"values": values or []}
        self.message = SimpleNamespace(edit=self._noop)
        me = self

        class _Resp:
            async def defer(self, **kw):
                me.calls.append("defer")

            async def send_message(self, *a, **kw):
                me.calls.append("send_message")
                me.denied = kw.get("ephemeral")

            async def edit_message(self, **kw):
                me.calls.append("edit_message")

        class _Follow:
            async def send(self, *a, **kw):
                me.calls.append("followup.send")

        self.response, self.followup = _Resp(), _Follow()
        self.edits = []

    async def _noop(self, **kw):
        return None

    async def edit_original_response(self, **kw):
        self.calls.append("edit_original_response")
        self.edits.append(kw)


def _cog():
    return SimpleNamespace(
        artifact_pool={}, _shard_key=lambda: "astral_shards",
        _compute_synergy=lambda p: 1.0, _get_title_buff=lambda p: (None, 0),
        _get_team_buffs=lambda p: {},
    )


@unittest.skipUnless(HAVE_DISCORD, "discord.py not installed")
class ProfileDropdownTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tabs_requested = []

        def fake_render(**kw):
            self.tabs_requested.append(kw.get("tab"))
            return Image.new("RGBA", (8, 8))

        p = mock.patch.object(views._stitch_renderers, "render_profile_dashboard", fake_render)
        p.start()
        self.addCleanup(p.stop)

    def _view(self):
        return views.CuratorProfileView(
            _cog(), OWNER, SimpleNamespace(display_name="Tester", id=OWNER),
            discord.Embed(), [], {"coins": 5})

    def _nav(self, view):
        return view.children[0]

    async def test_row0_is_one_single_choice_dropdown_with_icons_and_descriptions(self):
        v = self._view()
        nav = self._nav(v)
        self.assertEqual(nav.row, 0)
        self.assertEqual((nav.min_values, nav.max_values), (1, 1))
        self.assertEqual([o.value for o in nav.options], ["overview", "team", "resources", "progression"])
        for o in nav.options:
            self.assertTrue(o.emoji)
            self.assertTrue(o.description)
            self.assertLessEqual(len(o.label), 100)
        # no arrow buttons are left
        self.assertFalse([c for c in v.children if isinstance(c, discord.ui.Button)])

    async def test_current_tab_is_the_only_default_for_every_tab(self):
        v = self._view()
        for tab in ("overview", "team", "resources", "progression"):
            v.active_section = tab
            v._rebuild_controls()
            defaults = [o.value for o in self._nav(v).options if o.default]
            self.assertEqual(defaults, [tab])

    async def test_discord_limits_hold_with_every_detail_enabled(self):
        v = self._view()
        v.selected_details = [k for k, *_ in v.DETAIL_OPTIONS]
        v._rebuild_controls()
        self.assertLessEqual(len(self._nav(v).options), 25)
        self.assertLessEqual(len(v.children), 5)
        self.assertEqual(v.children[1].row, 1)

    async def test_switching_tab_defers_first_then_edits_same_message_with_that_banner(self):
        v = self._view()
        for tab in ("team", "resources", "progression", "overview"):
            it = FakeInteraction(values=[tab])
            await self._nav(v).callback(it)
            self.assertEqual(it.calls, ["defer", "edit_original_response"], tab)
            self.assertEqual(self.tabs_requested[-1], tab)
            self.assertEqual(v.active_section, tab)
            self.assertIs(it.edits[0]["view"], v)
            self.assertEqual(len(it.edits[0]["attachments"]), 1)
            self.assertEqual([o.value for o in self._nav(v).options if o.default], [tab])

    async def test_banner_is_cached_per_tab(self):
        v = self._view()
        for _ in range(2):
            await self._nav(v).callback(FakeInteraction(values=["team"]))
        self.assertEqual(self.tabs_requested.count("team"), 1)

    async def test_only_the_command_author_can_use_the_menus(self):
        v = self._view()
        it = FakeInteraction(uid=STRANGER, values=["team"])
        await self._nav(v).callback(it)
        self.assertEqual(it.calls, ["send_message"])
        self.assertTrue(it.denied)
        self.assertEqual(v.active_section, "overview")
        self.assertEqual(self.tabs_requested, [])
        it2 = FakeInteraction(uid=STRANGER, values=["buffs"])
        await v.children[1].callback(it2)
        self.assertEqual(it2.calls, ["send_message"])
        self.assertEqual(v.selected_details, [])

    async def test_selected_tab_survives_enabling_details_and_extras_get_a_menu_entry(self):
        v = self._view()
        await self._nav(v).callback(FakeInteraction(values=["team"]))
        it = FakeInteraction(values=["buffs", "team"])
        await v.children[1].callback(it)
        self.assertEqual(it.calls, ["defer", "edit_original_response"])
        self.assertEqual(v.active_section, "team")
        values = [o.value for o in self._nav(v).options]
        self.assertIn("buffs", values)
        self.assertEqual(values.count("team"), 1)  # a detail that is also a tab is not duplicated
        # the extra section is reachable and uses the overview banner
        await self._nav(v).callback(FakeInteraction(values=["buffs"]))
        self.assertEqual(v.active_section, "buffs")
        self.assertEqual(self.tabs_requested[-1], "overview")

    async def test_disabling_the_active_extra_section_falls_back_to_profile(self):
        v = self._view()
        v.selected_details = ["buffs"]
        v.active_section = "buffs"
        v._rebuild_controls()
        await v.children[1].callback(FakeInteraction(values=[]))
        self.assertEqual(v.active_section, "overview")
        self.assertEqual([o.value for o in self._nav(v).options if o.default], ["overview"])

    async def test_render_failure_is_reported_not_swallowed(self):
        v = self._view()
        with mock.patch.object(views._stitch_renderers, "render_profile_dashboard",
                               side_effect=RuntimeError("boom")):
            it = FakeInteraction(values=["resources"])
            await self._nav(v).callback(it)
        self.assertEqual(it.calls, ["defer", "followup.send"])

    async def test_timeout_disables_the_menus_and_edits_the_message(self):
        v = self._view()
        edited = []

        async def edit(**kw):
            edited.append(kw)
        v.message = SimpleNamespace(edit=edit)
        await v.on_timeout()
        self.assertTrue(all(c.disabled for c in v.children))
        self.assertEqual(len(edited), 1)


@unittest.skipUnless(HAVE_DISCORD, "discord.py not installed")
class HubDropdownTests(unittest.IsolatedAsyncioTestCase):
    async def test_hub_has_one_destination_dropdown_and_a_language_shortcut(self):
        hub = views.MuseumHubView(_cog(), OWNER)
        selects = [child for child in hub.children if isinstance(child, discord.ui.Select)]
        buttons = [child for child in hub.children if isinstance(child, discord.ui.Button)]
        self.assertEqual(len(selects), 1)
        self.assertEqual(len(buttons), 1)
        sel = selects[0]
        self.assertEqual(sel.row, 0)
        self.assertEqual([o.value for o in sel.options],
                         [k for k, *_ in views.MuseumHubView.MENU_OPTIONS])
        self.assertTrue(all(o.emoji and o.description for o in sel.options))
        self.assertEqual(buttons[0].row, 1)
        self.assertEqual(buttons[0].emoji.name, "🌐")

    async def test_hub_rejects_other_users_without_deferring(self):
        hub = views.MuseumHubView(_cog(), OWNER)
        it = FakeInteraction(uid=STRANGER, values=["profile"])
        await hub.children[0].callback(it)
        self.assertEqual(it.calls, ["send_message"])

    async def test_hub_timeout_disables_the_menu(self):
        hub = views.MuseumHubView(_cog(), OWNER)
        edited = []

        async def edit(**kw):
            edited.append(kw)
        hub.message = SimpleNamespace(edit=edit)
        await hub.on_timeout()
        self.assertTrue(hub.children[0].disabled)
        self.assertEqual(len(edited), 1)


if __name__ == "__main__":
    unittest.main()
