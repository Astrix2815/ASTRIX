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

  async def test_upgrade_center_opens_privately_without_charging(self):
    inter = _Order()
    events = inter.calls
    saved = {}

    class Cog:
      artifact_pool = {}

      def _load_saves(self):
        events.append("load")
        return {
            "1": {
                "coins": 5000,
                "museum_lv": 1,
                "dig_lv": 1,
                "completed": [],
                "displayed": [],
                "owned_items": [],
                "item_toggles": {},
                "language": "en",
                "phone_mode": False,
            }
        }

      def _get_player(self, uid, data):
        return data[str(uid)]

      async def _save_data(self, data):
        saved.update(data)
        events.append("save")

    view = views.MuseumView(
        Cog(),
        1,
        {
            "coins": 5000,
            "museum_lv": 1,
            "dig_lv": 1,
            "completed": [],
            "displayed": [],
            "owned_items": [],
            "item_toggles": {},
            "language": "en",
            "phone_mode": False,
        },
        display_name="T",
    )
    upgrades = next(
        item for item in view.children
        if getattr(item, "label", "") == "Upgrades"
    )
    await upgrades.callback(inter)
    self.assertEqual(events, ["defer", "load", "edit_original_response"])
    self.assertEqual(saved, {})
    self.assertEqual(view.player["coins"], 5000)


class FissureBeaconRaceTests(unittest.IsolatedAsyncioTestCase):
  async def test_two_players_cannot_both_use_the_shared_cooldown(self):
    import copy
    from datetime import datetime, timedelta

    store = {
        "1": {"consumables": {"fissure_beacon": 1}},
        "2": {"consumables": {"fissure_beacon": 1}},
    }
    locks = {}
    glock = asyncio.Lock()
    ignited = []

    class Cog:
      def _user_lock(self, uid):
        return locks.setdefault(str(uid), asyncio.Lock())

      def _global_lock(self):
        return glock

      def _load_saves(self):
        return copy.deepcopy(store)

      def _get_player(self, uid, data):
        return data[str(uid)]

      def _get_active_event(self, data):
        return None

      def _get_fissure_cooldown_left(self, data):
        until = data.get("_fissure_cooldown_until")
        if until and datetime.fromisoformat(until) > datetime.now():
          return "6h"
        return None

      async def _save_data(self, data):
        await asyncio.sleep(0.01)  # disk write: lets the other task interleave
        store.clear()
        store.update(copy.deepcopy(data))

      async def set_global_event(self, **kw):
        ignited.append(1)
        return "event"

    def make_view(uid):
      v = views.MuseumShopView.__new__(views.MuseumShopView)
      v.cog, v.uid, v.selected_id = Cog(), uid, "fissure_beacon"
      v._rebuild_controls = lambda: None
      v.build_embed = lambda **kwargs: None
      return v

    i1, i2 = _Order("1"), _Order("2")
    await asyncio.gather(
        make_view("1")._on_use(i1), make_view("2")._on_use(i2)
    )
    self.assertEqual(len(ignited), 1)  # only one player may ignite per cooldown
    self.assertIn("_fissure_cooldown_until", store)


class CatalogActionRowOverflowTests(unittest.TestCase):
  def _assert_rows_fit(self, view):
    widths = {}
    for item in view.children:
      row = int(getattr(item, "row", 0) or 0)
      widths[row] = widths.get(row, 0) + int(getattr(item, "width", 1) or 1)
    self.assertTrue(widths)
    self.assertTrue(
        all(width <= 5 for width in widths.values()),
        f"Discord action row overflow: {widths}",
    )

  def test_unlock_and_index_views_fit_in_phone_and_pc_modes(self):
    from unittest.mock import patch

    cog = SimpleNamespace(index_entries=[], artifact_pool={})
    target = SimpleNamespace(display_name="Tester")
    for phone_mode in (True, False):
      with self.subTest(phone_mode=phone_mode):
        with patch.object(views, "_saved_phone_mode", return_value=phone_mode), \
             patch.object(views, "_saved_locale", return_value="en"):
          unlock = views.UnlockedCollectionView(
              cog, "1", target, entries=[], unlocked_chars=[], unlocked_arms=[]
          )
          index = views.MuseumIndexView(cog, 1)
        self._assert_rows_fit(unlock)
        self._assert_rows_fit(index)


if __name__ == "__main__":
  unittest.main()
