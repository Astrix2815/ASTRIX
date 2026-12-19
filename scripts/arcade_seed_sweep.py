"""Run a reproducible ASTRAL ARCADE engine/tier seed sweep and emit JSON."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Direct script execution places scripts/ first on sys.path, not the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from museum.arcade_quality import run_calibration_matrix


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=64, help="number of deterministic seeds per engine/tier cell")
    parser.add_argument("--start-seed", type=int, default=0, help="first integer seed")
    parser.add_argument("--output", type=Path, default=Path("arcade-seed-sweep.json"))
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds must be at least 1")
    report = run_calibration_matrix(seeds=range(args.start_seed, args.start_seed + args.seeds))
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "matrix_cells": report["matrix_cells"],
        "seeds_per_cell": report["seeds_per_cell"],
        "encounters_checked": report["encounters_checked"],
        "generation_latency_ms": report["generation_latency_ms"],
        "candidate_generation_effort": report["candidate_generation_effort"],
        "duplicate_question_count": report["duplicate_question_count"],
        "duplicate_rate": report["duplicate_rate"],
        "family_distribution": report["family_distribution"],
        "load_distribution": report["load_distribution"],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
