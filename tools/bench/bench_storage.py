"""Time SaveStorage.load, save, and 20 concurrent saves at 1 / 100 / 1000 players.

Run from the repo root:
    PYTHONPATH=. python3 tools/bench/bench_storage.py [--json out.json]

Uses a temp directory and never touches the network (GitHub env vars are removed).
Needs no discord.py. Loads museum/storage.py by path like the unit tests do.
"""
import argparse
import asyncio
import json
import os
import statistics
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from _loader import load  # noqa: E402

storage = load("storage")
for var in ("GITHUB_TOKEN", "astrix_save", "GITHUB_REPO"):
    os.environ.pop(var, None)


def fake_player(i):
    names = [f"Unit {j}" for j in range(40)]
    return {"coins": 1000 + i, "completed": names, "owned": names, "team": names[:4],
            "achievements": [f"a{j}" for j in range(20)], "museum_lv": 3}


def make_file(path, n):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({str(100000 + i): fake_player(i) for i in range(n)}, f, ensure_ascii=False, indent=2)
    return os.path.getsize(path)


def ms(fn, repeat):
    xs = []
    for _ in range(repeat):
        t = time.perf_counter()
        fn()
        xs.append((time.perf_counter() - t) * 1000)
    xs.sort()
    return statistics.fmean(xs), xs[len(xs) // 2], xs[min(len(xs) - 1, int(0.95 * (len(xs) - 1)))]


def bench(n):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "saves.json")
        size = make_file(path, n)
        st = storage.SaveStorage(path)
        repeat = 30 if n <= 100 else 10
        # Cold reads force JSON parsing; cached reads measure the normal
        # unchanged-file path used by repeated command lookups.
        cold_load_t = ms(lambda: (st._invalidate_load_cache(), st.load()), repeat)
        cached_load_t = ms(st.load, repeat)
        data = st.load()
        uid = str(100000)
        counter = {"v": 0}

        def one_save():
            counter["v"] += 1
            data[uid]["coins"] = counter["v"]
            st.save_sync(data, schedule_github=False)

        save_t = ms(one_save, repeat)

        async def twenty():
            async def one(k):
                d = st.load()
                d[str(100000 + k)]["coins"] += 1
                await st.save(d)
            t = time.perf_counter()
            await asyncio.gather(*(one(k) for k in range(min(20, n))))
            return (time.perf_counter() - t) * 1000

        # One loop for all repeats: SaveStorage's asyncio.Lock binds to the first loop it sees.
        loop = asyncio.new_event_loop()
        try:
            conc = [loop.run_until_complete(twenty()) for _ in range(5)]
        finally:
            loop.close()
        return {"players": n, "file_kb": size / 1024, "cold_load_ms": cold_load_t, "cached_load_ms": cached_load_t, "save_ms": save_t,
                "concurrent_saves_ms": (statistics.fmean(conc), min(conc), max(conc)),
                "concurrent_count": min(20, n)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    args = ap.parse_args()
    rows = [bench(n) for n in (1, 100, 1000)]
    print(f"{'players':>8}{'file KB':>9}{'cold load mean/p50/p95 ms':>30}{'cached load mean/p50/p95 ms':>32}{'save mean/p50/p95 ms':>26}"
          f"{'N concurrent mean (min-max) ms':>34}")
    for r in rows:
        cold, cached, s, c = r["cold_load_ms"], r["cached_load_ms"], r["save_ms"], r["concurrent_saves_ms"]
        print(f"{r['players']:>8}{r['file_kb']:>9.0f}{cold[0]:>10.1f}/{cold[1]:.1f}/{cold[2]:.1f}"
              f"{cached[0]:>12.1f}/{cached[1]:.1f}/{cached[2]:.1f}"
              f"{s[0]:>12.1f}/{s[1]:.1f}/{s[2]:.1f}"
              f"{r['concurrent_count']:>6} x {c[0]:.0f} ({c[1]:.0f}-{c[2]:.0f})")
    if args.json:
        with open(args.json, "w") as f:
            json.dump(rows, f, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
