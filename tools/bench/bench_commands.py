"""Wall time and event-loop lag of the main cog commands with 1 / 5 / 20 simultaneous users.

Run from the repo root (needs discord.py + Pillow):
    PYTHONPATH=. python3 tools/bench/bench_commands.py [--rounds 5] [--json out.json]

Each command is called through fake Context objects (tools/bench/fakes.py) against a
throw-away save directory; nothing touches the network or the real save file.
Event-loop lag is measured by a background task that sleeps 10 ms and records how
late it wakes up (max and P95 overrun). A command that raises with the fakes is
reported as ``not measured (<error>)`` instead of being skipped silently or
given an invented number. ``lookup`` lives in bot.py (not the cog) and is
reported as not measured.
"""
import argparse
import asyncio
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakes  # noqa: E402  (needs discord.py)

COMMANDS = ["pull", "claim", "daily", "profile", "index", "museum", "team", "unlock"]


def command_callable(cogs, name):
    """Return a callable running the raw callback of ``<name>_cmd`` on whichever cog has it."""
    for cog in cogs:
        cb = getattr(getattr(cog, f"{name}_cmd", None), "callback", None)
        if cb is not None:
            return lambda ctx, cog=cog, cb=cb: cb(cog, ctx)
    return None


async def lag_monitor(stop, samples):
    while not stop.is_set():
        t = time.perf_counter()
        await asyncio.sleep(0.010)
        samples.append(max(0.0, (time.perf_counter() - t - 0.010) * 1000))


async def run_once(call, users):
    ctxs = [fakes.FakeCtx(uid=9000 + i, name=f"User{i}") for i in range(users)]
    samples, stop = [], asyncio.Event()
    mon = asyncio.create_task(lag_monitor(stop, samples))
    t0 = time.perf_counter()
    results = await asyncio.gather(*(call(c) for c in ctxs), return_exceptions=True)
    wall = (time.perf_counter() - t0) * 1000
    stop.set()
    await mon
    errors = [r for r in results if isinstance(r, BaseException)]
    return wall, samples, errors


async def bench(cogs, name, users, rounds):
    call = command_callable(cogs, name)
    if call is None:
        return {"status": "not measured (command not found on any cog)"}
    walls, lags = [], []
    for _ in range(rounds):
        wall, samples, errors = await run_once(call, users)
        if errors:
            e = errors[0]
            return {"status": f"not measured ({type(e).__name__}: {str(e)[:80]})"}
        walls.append(wall)
        lags += samples
    lags.sort()
    return {"status": "ok", "wall_mean_ms": statistics.fmean(walls), "wall_max_ms": max(walls),
            "lag_p95_ms": lags[int(0.95 * (len(lags) - 1))] if lags else 0.0,
            "lag_max_ms": lags[-1] if lags else 0.0}


async def main_async(rounds):
    from museum.extra_cog import ExtraMuseumCommands  # `team` lives here
    cog, tmp, old = fakes.make_cog()
    cog.bot.get_cog = lambda n: cog if n == "MuseumGame" else None  # ExtraMuseumCommands._get_museum()
    cogs = [cog, ExtraMuseumCommands(cog.bot)]
    out = {}
    try:
        for name in COMMANDS:
            for users in (1, 5, 20):
                out[f"{name}@{users}"] = await bench(cogs, name, users, rounds)
        out["lookup"] = {"status": "not measured (lives in bot.py, not the cog)"}
    finally:
        fakes.cleanup(tmp, old)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--json")
    args = ap.parse_args()
    out = asyncio.run(main_async(args.rounds))
    print(f"{'command@users':<16}{'wall mean ms':>14}{'wall max ms':>13}{'lag p95 ms':>12}{'lag max ms':>12}")
    for k, v in out.items():
        if v["status"] != "ok":
            print(f"{k:<16}{v['status']}")
        else:
            print(f"{k:<16}{v['wall_mean_ms']:>14.1f}{v['wall_max_ms']:>13.1f}"
                  f"{v['lag_p95_ms']:>12.1f}{v['lag_max_ms']:>12.1f}")
    if args.json:
        with open(args.json, "w") as f:
            json.dump(out, f, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
