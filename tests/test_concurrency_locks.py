"""One player firing many commands at once must get exactly the sequential result.

Validates the per-player asyncio locks on daily / claim / pull. Needs discord.py
(museum.cog imports it), so it is skipped where discord is not installed (CI
installs it). No network: GitHub env vars are cleared and saves go to a temp dir.
"""
import os
import sys
import unittest
from datetime import datetime, timedelta

try:
    import discord  # noqa: F401
    HAVE_DISCORD = True
except ImportError:  # pragma: no cover
    HAVE_DISCORD = False

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "bench"))

UID = 4242
N = 10


@unittest.skipUnless(HAVE_DISCORD, "discord.py not installed")
class SamePlayerConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        import fakes
        self.fakes = fakes
        self.cog, self._tmp, self._old = fakes.make_cog()

    def tearDown(self):
        self.fakes.cleanup(self._tmp, self._old, self.cog)

    def _player(self):
        return self.cog._load_saves()[str(UID)]

    async def _seed(self, **fields):
        data = self.cog._load_saves()
        player = self.cog._get_player(str(UID), data)
        player.update(fields)
        await self.cog._save_data(data)

    async def test_daily_is_granted_exactly_once(self):
        import asyncio
        await self._seed(coins=1000, last_daily=None, streak=0, daily_streak=0)
        ctxs = [self.fakes.FakeCtx(UID) for _ in range(N)]
        await asyncio.gather(*(self.cog.daily_cmd.callback(self.cog, c) for c in ctxs))
        granted = [c for c in ctxs if "Claimed" in c.text]
        refused = [c for c in ctxs if "already claimed" in c.text]
        self.assertEqual(len(granted), 1)
        self.assertEqual(len(refused), N - 1)
        p = self._player()
        self.assertEqual(p["streak"], 1)  # same as one sequential call
        self.assertEqual(p["last_daily"], datetime.now().date().isoformat())
        self.assertEqual(p["coins"], 1300)  # day-1 reward is 300 in daily_table

    async def test_claim_is_granted_exactly_once(self):
        import asyncio
        start = (datetime.now() - timedelta(hours=5)).isoformat()
        await self._seed(expedition_end=start, dig_start=start, expeditions_claimed=0)
        ctxs = [self.fakes.FakeCtx(UID) for _ in range(N)]
        await asyncio.gather(*(self.cog.claim_cmd.callback(self.cog, c) for c in ctxs))
        self.assertEqual(self._player()["expeditions_claimed"], 1)
        self.assertEqual(sum("No active expedition" in c.text for c in ctxs), N - 1)

    async def test_pulls_never_spend_more_than_the_balance(self):
        import asyncio
        shard_k = self.cog._shard_key()
        cost = self.cog._get_pull_cost("shards", 1)
        affordable = 3
        await self._seed(**{shard_k: cost * affordable})
        results = await asyncio.gather(*(
            self.cog.run_supply_pull(str(UID), count=1, data=None, currency="shards")
            for _ in range(N)
        ))
        ok = [r for r in results if not r.get("error")]
        # Shard pulls never refund shards (duplicates pay Coins), so this is exact:
        self.assertEqual(len(ok), affordable)
        self.assertEqual(self._player()[shard_k], 0)


if __name__ == "__main__":
    unittest.main()
