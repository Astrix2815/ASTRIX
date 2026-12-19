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

The final generator-v17 calibration (workflow run #235) covered 4 engines × 6
tiers × 64 seeds (8,448 encounters) and reported zero exact duplicate
questions. Against the PR #423 baseline artifact:

- Overall generation mean fell from 185.775 ms to 28.342 ms; p95 fell from
  1,004.477 ms to 106.163 ms.
- Cipher Nightmare mean fell from 928.100 ms to 2.782 ms; p95 fell from
  1,175.795 ms to 3.654 ms.
- Cipher Impossible mean fell from 1,240.201 ms to 5.191 ms; p95 fell from
  1,483.572 ms to 6.083 ms.
- Nightmare unique structures/session improved from 6.781 to 6.906 and
  within-session structural repeats fell from 14 to 6 across 64 sessions.
- Impossible unique structures/session improved from 7.188 to 7.219 and
  within-session structural repeats fell from 52 to 50.
- Across all cells, within-session structural repeats fell from 110 to 101
  and mean unique structures/session rose from 5.428 to 5.434.

Component profiling found 52.961 Cipher candidate-generation calls and
51.961 archetype-overlay calls per profiled session, down from 85.188 and
84.188 before profile planning. The profile report includes nested stage
timings; they must not be summed because generator, validation, archetype,
and fingerprint calls overlap. Profiled session latency was mean 4.286 ms and
p95 6.063 ms with instrumentation enabled.

Cipher Master had one small diversity regression (10 within-session structural
repeats versus 9 in baseline, and 5.844 versus 5.859 unique structures/session).
This remains visible in the calibration report and is not hidden by the
Nightmare/Impossible improvements.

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
