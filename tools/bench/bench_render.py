"""Time every Pillow renderer: mean / P50 / P95 and peak memory over N runs.

Run from the repo root:
    PYTHONPATH=. python3 tools/bench/bench_render.py [--runs 50] [--json out.json]

Needs only Pillow (no discord.py). Memory is reported two ways because
tracemalloc cannot see Pillow's C buffers: ``py_peak`` is the Python-level peak
from tracemalloc, ``rss_peak`` is the process max-RSS after the renderer ran
(a high-water mark for the whole process, so read it as an upper bound).
"""
import argparse
import json
import resource
import statistics
import sys
import time
import tracemalloc

from museum.stitch_renderers import (
    render_index_detail_banner, render_index_grid, render_museum_gallery,
    render_profile_dashboard, render_team_banner, render_unlock_grid,
)

LONG = "Hu Tao of the Wangsheng Funeral Parlor"
LORE = ("The 77th Director of the Wangsheng Funeral Parlor keeps the balance between "
        "the living and the dead with a cheerful grin. ") * 3
RARITY = ["Mythic", "Legendary", "Epic", "Rare", "Uncommon", "Common", "Legendary", "Epic"]


def items(n=8):
    return [{"name": LONG if i == 0 else f"Unit {i}", "rarity": RARITY[i % 8], "game": "HSR",
             "section": "Characters", "subtitle": "Director", "lore": LORE,
             "fragments": i % 4, "is_unlocked": i % 2 == 0, "level": 10 ** (i % 9),
             "effects": LORE} for i in range(n)]


def player():
    names = [f"Unit {i}" for i in range(1, 5)]
    return {"coins": 123456789, "astral_shards": 3000, "completed": names,
            "museum_lv": 7, "team": names, "displayed": names, "achievements": []}


def cases():
    its, pl = items(8), player()
    pool = {f"Unit {i}": {"game": "HSR", "rarity": RARITY[i % 8]} for i in range(1, 9)}
    entries = [{"empty": False, "name": f"Unit {i}", "game": "HSR", "rarity": RARITY[i],
                "selected": i == 0, "armament": "Before Dawn"} for i in range(4)]
    none = lambda *a, **k: None  # noqa: E731  (no art: measures layout cost only)
    yield "index", lambda: render_index_grid(its, "CHARACTERS", ["CATALOG 8", "RESULTS 8"], 0, 1, none)
    yield "detail", lambda: render_index_detail_banner(its[0], none)
    yield "unlock", lambda: render_unlock_grid(its[:6], "Curator", ["OWNED 3", "CATALOG 8"], 0, 1, none)
    yield "museum", lambda: render_museum_gallery(pl, list(pool)[:4], 0, 8, 1.25, pool, none)
    yield "team", lambda: render_team_banner(entries, none)
    for tab in ("overview", "team", "resources", "progression"):
        yield f"profile:{tab}", (lambda t=tab: render_profile_dashboard(
            pl, "Curator", None, pool, 100, 20, "astral_shards", none, tab=t))


def pct(sorted_vals, p):
    return sorted_vals[min(len(sorted_vals) - 1, int(round(p / 100 * (len(sorted_vals) - 1))))]


def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024  # Linux: KiB


def bench(fn, runs):
    fn()  # warm-up (font + gradient caches), excluded from timings
    times = []
    tracemalloc.start()
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t) * 1000)
    _, py_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    s = sorted(times)
    return {"mean_ms": statistics.fmean(times), "p50_ms": pct(s, 50), "p95_ms": pct(s, 95),
            "py_peak_mb": py_peak / 1e6, "rss_peak_mb": rss_mb()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=50)
    ap.add_argument("--json")
    args = ap.parse_args()
    out = {}
    print(f"{'renderer':<22}{'mean ms':>9}{'p50 ms':>9}{'p95 ms':>9}{'py peak MB':>12}{'rss peak MB':>13}")
    for name, fn in cases():
        r = bench(fn, args.runs)
        out[name] = r
        print(f"{name:<22}{r['mean_ms']:>9.1f}{r['p50_ms']:>9.1f}{r['p95_ms']:>9.1f}"
              f"{r['py_peak_mb']:>12.2f}{r['rss_peak_mb']:>13.1f}")
    if args.json:
        with open(args.json, "w") as f:
            json.dump(out, f, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
