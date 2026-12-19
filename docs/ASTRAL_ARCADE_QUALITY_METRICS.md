# ASTRAL ARCADE quality, diversity and calibration metrics

## Scope and safety

The metrics are offline and deterministic. They do not alter generated answers,
accepted-answer contracts, scoring, rewards, checkpoints, or AI usage. Seed sweeps
report aggregate properties only and do not collect player IDs, message text, or
per-player histories.

## Cognitive diversity

The cognitive diversity score combines family coverage (45%), normalized entropy
(35%), and the transition rate between adjacent reasoning families (20%). A high
score is evidence of varied authored archetypes, not proof that every question
feels different to a human. The family distribution is included for inspection.

## Structural difficulty calibration

The cognitive-load estimate is a transparent 0–100 heuristic with estimated
reasoning steps, active rule count, and a coarse band. Features are engine-specific:
graph reachability/branching for Paradox, links/cut size for Fracture, cipher
layers/key alignment for Cipher, and turn count/rule interactions for Raid.

This is a QA signal, not a live adaptive difficulty switch. It must not silently
change tier, rewards, answer rules, or encounter selection. Before live use,
compare it with consented aggregate completion, retry, hint, and solve-time data.

## Full engine/tier seed matrix

`run_calibration_matrix` evaluates all four engines across all six tiers by
default. It reports each cell separately plus aggregate duplicate rate, cognitive
family distribution, and estimated-load distribution. It intentionally does not
fail a cell based on unvalidated thresholds; inspect the per-cell reports before
setting release gates.

Run a 64-seed baseline (8,448 generated encounters across 24 cells):

```bash
python scripts/arcade_seed_sweep.py --seeds 64 --start-seed 0 --output arcade-seed-sweep.json
```

Use the same seed range before and after generator changes. For a broader sample,
increase `--seeds` to 256 or 512. Keep generated reports as CI artifacts or
review attachments; do not attach player identifiers or answer text.

Zero duplicate fingerprints only means no identical normalized fingerprints
appeared; it does not guarantee semantic uniqueness.

## Aggregate player analytics

The aggregate function accepts session summary mappings and returns completion,
answer accuracy, retry, hint, and first-try solve rates. Callers should supply only
consented aggregate inputs and avoid Discord IDs, usernames, raw answers, or
message content. This helper is not wired to production storage or automatic
player-data collection.

## Suggested release gates

1. Zero duplicate fingerprints in the release seed corpus.
2. No single reasoning family dominates advanced sessions without a design reason.
3. No outlier load estimate is released without review against the intended tier.
4. Every semantic alias has a negative near-miss test; proof-bearing answers retain
   evidence and certificate validation.
5. Human playtests confirm the intended reasoning shift; metrics alone are not enough.
