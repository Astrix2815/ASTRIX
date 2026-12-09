import asyncio
import unittest
from types import SimpleNamespace

from museum import views


class _Order:
  """Records the order of awaited calls on a fake interaction."""

  def __init__(self, uid="1"):
    self.calls = []
    self.user = SimpleNamespace(id=int(uid), display_name="T")
    self.channel = None
    self.message = SimpleNamespace(edit=self._edit)
    order = self

    class _Resp:
      def __init__(self):
        self._done = False

      def is_done(self):
        return self._done

      async def defer(self, **kw):
        order.calls.append("defer")
        self._done = True

      async def send_message(self, *a, **kw):
        order.calls.append("send_message")
        self._done = True

      async def edit_message(self, **kw):
        order.calls.append("edit_message")
        self._done = True

    class _Follow:
      async def send(self, *a, **kw):
        order.calls.append("followup.send")

    self.response = _Resp()
    self.followup = _Follow()

  async def _edit(self, **kw):
    self.calls.append("message.edit")

  async def edit_original_response(self, **kw):
    self.calls.append("edit_original_response")


class PlayerLockTests(unittest.IsolatedAsyncioTestCase):
  async def test_noop_without_cog_lock(self):
    async with views._player_lock(SimpleNamespace(), "1"):
      pass

  async def test_uses_cog_lock_when_present(self):
    lock = asyncio.Lock()
    cog = SimpleNamespace(_user_lock=lambda uid: lock)
    async with views._player_lock(cog, "1"):
      self.assertTrue(lock.locked())
    self.assertFalse(lock.locked())

  async def test_bad_lock_getter_falls_back(self):
    cog = SimpleNamespace(_user_lock=lambda uid: object())
    async with views._player_lock(cog, "1"):
      pass


class DeferFirstTests(unittest.IsolatedAsyncioTestCase):
  async def test_pull_defers_before_pull_runs(self):
    inter = _Order()
    events = inter.calls

    class Cog:
      async def run_pull_action(self, uid, **kw):
        events.append("run_pull_action")
        return {"error": "nope"}

    view = views.PullBannerView.__new__(views.PullBannerView)
    view.cog, view.uid, view.currency = Cog(), "1", "coins"
    await view._do_pull_count(inter, 1)
    self.assertEqual(events[:2], ["defer", "run_pull_action"])
    self.assertEqual(events[-1], "followup.send")

  async def test_shop_toggle_defers_before_load(self):
    inter = _Order()
    events = inter.calls

    class Cog:
      def _load_saves(self):
        events.append("load")
        return {}

      def _get_player(self, uid, data):
        return {"owned_items": []}

    view = views.MuseumShopView.__new__(views.MuseumShopView)
    view.cog, view.uid, view.selected_id = Cog(), "1", "afk_radar"
    await view._on_toggle(inter)
    self.assertEqual(events[:2], ["defer", "load"])

  async def test_upgrade_reloads_after_defer(self):
    inter = _Order()
    events = inter.calls
    saved = {}

    class Cog:
      def _load_saves(self):
        events.append("load")
        return {"u": {"coins": 5000, "museum_lv": 1}}

      def _get_player(self, uid, data):
        return data["u"]

      async def _save_data(self, data):
        saved.update(data)
        events.append("save")

    view = views.MuseumView.__new__(views.MuseumView)
    views.discord.ui.View.__init__(view, timeout=None)
    view.cog, view.uid, view.player = Cog(), "1", {}
    view.page, view.search_query, view._gallery_cache = 0, "", {}
    view.display_name = "T"
    view._rebuild_controls = lambda: None
    view.build_payload = lambda player=None: (None, [])
    # Grab the upgrade callback by rebuilding controls with the real method.
    views.MuseumView._rebuild_controls(view)
    upgrade_btn = [i for i in view.children if getattr(i, "label", "") == "Upgrade Museum"][0]
    await upgrade_btn.callback(inter)
    self.assertEqual(events[0], "defer")
    self.assertLess(events.index("defer"), events.index("load"))
    self.assertEqual(saved["u"]["coins"], 4000)
    self.assertEqual(saved["u"]["museum_lv"], 2)


if __name__ == "__main__":
  unittest.main()
