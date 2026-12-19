# ASTRAL ARCADE Generator Performance

## Purpose

Reduce session-generation latency without lowering puzzle difficulty, weakening
solver/proof validation, relaxing anti-repeat rules, or changing player-facing
answer contracts. All generation remains deterministic for a given seed.

## Baseline

The 2026-12-19 calibration artifact from PR #423 covered 4 engines, 6 tiers,
and 64 seeds per cell (8,448 encounters). It recorded zero exact duplicate
questions. Cipher Nightmare measured mean 928.100 ms / p95 1,175.795 ms;
Cipher Impossible measured mean 1,240.201 ms / p50 1,214.033 ms / p95
1,483.572 ms. Impossible averaged 7.188 unique structures per eight-encounter
session, with 52 within-session structural repeats across 64 sessions.

These are baseline measurements from the GitHub Actions runner, not a promise
that local or production hardware will report identical wall-clock values.

## Implemented optimizations

- Cache tier-specific immutable Cipher phrase and key pools. They were
  previously rebuilt for every deterministic reroll.
- Hoist the static Cipher key-clue dictionary out of the generator.
- In route recovery, decrypt the three candidate rail counts once each
  instead of repeating all three decryptions for every crib-prefix length.
- Cache pure Caesar/Vigenere intermediate text and the weighted integrity
  checksum. The cache is bounded to avoid unbounded process memory growth.
- Pre-plan the three advanced reasoning profiles required after the first
  base-decode encounter in Nightmare/Impossible. The plan is seed-deterministic,
  continues to rotate the omitted method, and explicitly requests the required
  archetype from the generator instead of repeatedly accepting/rejecting random
  profile draws. The rail-recovery profile also requests its required 3-rail
  foundation. Solver and route-crib checks still decide whether a proposal is
  valid.
- Replace structure-only ranking with a deterministic quality-diversity score:
  structural reuse, profile reuse, signature reuse, then attempt order.
- Add a branch-and-bound early stop for Nightmare and Impossible. The search
  retains the previous maximum budgets (10 and 12), but can stop after 4 and 6
  accepted candidates respectively only when a candidate reaches the
  theoretical lower bound of the quality-diversity objective. Otherwise it
  continues to the original maximum budget.
- Run a component-level profile using
  `scripts/arcade_profile_generation.py` in the calibration workflow. It
  records generator, archetype, fingerprint, validation, and selection timings
  without modifying production generation behavior.


## Measured results

The latest generator-v17 + structural-cache calibration (workflow run
[50494263764](https://github.com/Astrix2815/ASTRIX/actions/runs/50494263764))
covered 4 engines × 6 tiers × 64 seeds (8,448 encounters) and reported zero
exact duplicate questions. The comparison baseline is PR #423 run
[50488266828](https://github.com/Astrix2815/ASTRIX/actions/runs/50488266828),
using the same seed matrix and GitHub Actions runner class.

- Overall session-generation mean: 185.775 ms → 21.679 ms; p50:
  72.312 ms → 11.369 ms; p95: 1,004.477 ms → 71.764 ms.
- Cipher Nightmare mean/p95: 928.100/1,175.795 ms → 5.342/7.153 ms.
- Cipher Impossible mean/p95: 1,240.201/1,483.572 ms → 9.911/11.365 ms.
- Nightmare unique structures/session: 6.781 → 6.906; within-session
  structural repeats: 14 → 6.
- Impossible unique structures/session: 7.188 → 7.219; within-session
  structural repeats: 52 → 50.
- Across all cells, within-session structural repeats fell from 110 to 101
  and mean unique structures/session rose from 5.428 to 5.434. The total
  number of structural fingerprints across the full matrix is 3,685 versus
  3,732 at baseline; session-level uniqueness and repeat counts are therefore
  shown separately rather than claiming every diversity measure increased.

Component profiling records 52.961 Cipher candidate-generation calls and
51.961 archetype-overlay calls per profiled Cipher session, compared with
85.188 and 84.188 before profile planning. Stage timings are nested and overlap;
do not sum them. The profiling wrapper also adds overhead, so use seed-sweep
latency for end-to-end comparisons and same-call-count stage profiles for
attribution.

Cipher Master has a small structural-diversity regression (10 within-session
repeats versus 9 at baseline; 5.844 versus 5.859 unique structures/session).
It remains visible in the calibration report rather than being hidden by the
Nightmare/Impossible improvements.
## Parallel candidate evaluation decision

Candidate evaluation remains serial and deterministic. In the latest profile,
mean pure-Python candidate-generation time was 0.065 ms for Cipher, 0.093 ms
for Fracture, 0.229 ms for Paradox, and 0.038 ms for Raid. These workloads are
too small to justify executor scheduling or process serialization in the
measured path. Thread pools do not provide CPU parallelism for these Python
sections under the standard CPython GIL, while process pools add startup and
serialization overhead. Parallel eager generation would also spend work on
candidates that deterministic branch-and-bound can avoid generating.

This is an evidence-based deferral, not a missing optimization: retain serial
candidate order and deterministic early stopping. Reconsider concurrency only
if future profiling shows materially larger candidate tasks and an end-to-end
benchmark demonstrates a net gain without changing deterministic selection.

## Structural fingerprint color caching

The graph-shape fingerprint uses repeated Weisfeiler-Lehman color refinement.
Its initial degree colors and refined neighborhood colors are pure functions of
small immutable signatures, and the same signatures recur across generated
graphs. Bounded LRU caches now reuse those digests across candidates while
preserving the exact serialized color values and fingerprint output. Cache
bounds prevent unbounded process memory growth. Regression tests verify
isomorphic relabelings retain the same fingerprint and that repeated
refinements hit the bounded caches.

## Paradox weighted reachability

Paradox graphs are generated as directed acyclic graphs. The generator already
knows their hidden topological event order, so weighted shortest paths within
the relay window can be computed with one forward dynamic-programming pass
instead of heap-based Dijkstra. The causal-intervention archetype derives one
deterministic topological order and reuses it for the original graph and each
single-edge-removed graph. Generic callers without a DAG order retain the
Dijkstra fallback. Regression tests compare both paths against pairwise
Dijkstra over all generated sources and verify every edge respects the order.

This changes only the implementation of reachability; graph topology, delays,
relay-window decisions, candidate statements, answers, and proof checks stay
the same.

## Fracture minimum-cut search

The generated Fracture minimum-cut topology has eight directed edges and four
intermediate vertices. Its exact solver now enumerates the 16 possible
source-side vertex partitions instead of all 256 edge-removal subsets. A cut
is still the exact set of directed edges crossing from the source side to the
sink side, and ties remain rejected. Sparse generic inputs retain the smaller
edge-subset fallback. Regression tests compare the new solver with the original
exhaustive edge-removal reference over 64 deterministic capacity assignments,
including tied and disconnected cases.

This is an implementation-only optimization: it does not change generated
capacities, selected cut, answers, accepted solutions, or proof requirements.

## Invariants

- No candidate can bypass answer, proof, solver, or exact-duplicate checks.
- The profile-mix and anti-pattern constraints are unchanged.
- No parallel scheduling or nondeterministic completion-order selection is used.
- The first encounter and all previously serialized session encounters remain
  unchanged. New sessions use generator version 17.
- Search optimization never treats a repeated structure as an invalid answer;
  it remains a soft preference.

## Acceptance gates

1. All Arcade regression and Discord interaction tests pass.
2. All-engine × all-tier × 64-seed calibration reports zero exact duplicate
   questions.
3. Nightmare and Impossible diversity do not regress against the baseline:
   unique structures/session and within-session repeats are compared per cell.
4. Cipher Nightmare and Impossible mean and p95 generation latency improve on
   the same runner.
5. Deterministic generation is identical across repeated runs for each seed.
6. Solver/proof acceptance and all six language packs remain unchanged.

A faster build is not accepted if it weakens puzzle correctness or the
quality/diversity acceptance gates.
