"""Smoke tests: the benchmark scripts still import and run on tiny inputs (<5 s total)."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "bench"))


class BenchSmokeTests(unittest.TestCase):
    def test_render_bench_runs_every_renderer(self):
        import bench_render
        names = []
        for name, fn in bench_render.cases():
            r = bench_render.bench(fn, 2)
            self.assertGreater(r["mean_ms"], 0)
            self.assertLessEqual(r["p50_ms"], r["p95_ms"] + 1e-9)
            names.append(name)
        for expected in ("index", "detail", "unlock", "museum", "team", "profile:overview"):
            self.assertIn(expected, names)

    def test_community_assistant_bench_small_burst(self):
        import asyncio
        import bench_community

        from museum.community import LocalContextAssistant
        result = asyncio.run(
            bench_community.run_batch(LocalContextAssistant(), 2, 2, start_id=81000)
        )
        self.assertEqual(result["requests"], 4)
        self.assertEqual(result["errors"], 0)
        self.assertGreater(result["throughput_rps"], 0)
        self.assertLessEqual(result["latency_ms"]["p50"], result["latency_ms"]["p99"])

    def test_storage_bench_single_player(self):
        import bench_storage
        row = bench_storage.bench(1)
        self.assertEqual(row["players"], 1)
        self.assertGreater(row["save_ms"][0], 0)


if __name__ == "__main__":
    unittest.main()
