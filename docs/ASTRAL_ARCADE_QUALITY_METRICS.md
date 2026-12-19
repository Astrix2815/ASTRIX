# ASTRAL ARCADE quality, diversity and calibration metrics

## Scope and safety

The metrics are offline and deterministic. They do not alter generated answers,
accepted-answer contracts, scoring, rewards, checkpoints, or AI usage. Seed sweeps
report aggregate properties only and do not collect player IDs, message text, or
per-player histories.

## Cognitive diversity

The cognitive diversity score combines composite-profile coverage (45%),
normalized entropy (35%), and the transition rate between adjacent profiles
(20%). A profile retains all mapped reasoning families present in the authored
archetype, rule mix, and variant. This avoids the v1 first-match bug where a
supporting rule such as Raid response exchange hid doctrine and resource skills.

Coverage uses a three-profile target rather than dividing by the number of
encounters. Increasing the seed sample therefore does not mechanically drive
coverage toward zero. The report exposes both unique profile count and encounter
count. Profiles are still heuristic labels: inspect the distribution and validate
it with human playtests rather than treating the score as a quality verdict.

## Structural difficulty calibration

The cognitive-load estimate is a transparent 0–100 heuristic with
engine-normalized structural components and a coarse band. Paradox reports
proof/intervention depth, branch points, and evidence checks; Fracture reports
links to audit and cut size; Cipher reports layers, key length, and alignment;
Raid reports tactical turns, distinct responses, doctrine modifiers, and resource
rules. Component values are included in each estimate so a reviewer can see why
a score was assigned.

The v1 baseline saturated most higher tiers into the advanced band and incorrectly
put introductory Raid encounters there too. The v2 formula reduces raw rule-count
weight and calibrates the four engines against their actual solver-visible
structures. It remains provisional until compared with human solve-time, retry,
hint, and completion data.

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

## Baseline findings and interpretation

The 64-seed baseline checked 8,448 encounters across 24 engine/tier cells and
reported zero identical normalized question fingerprints. This confirms
presentation-level fingerprint uniqueness for that sample only; it does not prove
semantic uniqueness or balanced difficulty.

The v1 report also exposed two metric defects: Raid profiles collapsed to one
family because only the first matching rule was counted, and 7,279/8,448 load
estimates landed in the advanced band. These findings motivated composite
reasoning profiles and engine-normalized load components in v2. Re-run the same
seed range after this change and compare distributions; do not interpret a higher
diversity score alone as proof that the generated puzzles are better.

## 64-seed v2 baseline (before low-tier generator balancing)

The first v2 calibration artifact checked 8,448 encounters with zero duplicate
fingerprints. Aggregate load bands were 384 introductory, 2,662 moderate,
5,006 challenging, and 396 advanced. This is substantially less saturated than
the v1 heuristic, but it is still only a structural estimate.

The per-cell report exposed generator-level concentration:
- Raid Initiate and Adept used only one mapped profile because the metric did not
  distinguish the four existing doctrine mappings.
- Fracture Initiate and Adept used only the global reactor-limit model; dual-bus
  selection was previously reserved for Expert+.
- Raid's estimated load stayed almost flat from Expert through Nightmare because
  its formula counted turn structure but did not reflect tier pressure.

The follow-up generator patch exposes both Fracture capacity models from Adept,
requires a mix of distinct models in Adept sessions, and requires multiple Raid
doctrines in every tier while avoiding adjacent doctrine repeats. The Raid and
Cipher load estimates now include a small explicit tier-pressure component.
These are generator/session-selection changes, not merely relabeling the report.
A fresh matrix run is required before treating the changes as validated.

## Cipher Initiate workload variety

Cipher Initiate now rotates among three reversible, solver-compatible workloads:
a single Caesar shift, a repeating-key Vigenere layer, or the existing two-layer
combination. Sessions require at least two methods and avoid adjacent repeats.
The simpler single-layer modes also use shorter minimum plaintexts. Adept and
higher retain the existing layered progression, rail-fence option, alignment,
crib, checksum, and proof requirements. The quality metric distinguishes these
as different reasoning profiles and counts their actual layer count in the
structural load estimate. This is generator diversity, not randomized answer
logic; every ciphertext is still generated and decoded by the deterministic
offline implementation. The generator version was 11 for this change; existing saved checkpoints
retain their serialized encounters.

## Paradox and Fracture Initiate variety

Initiate sessions now deliberately mix two different entry-level reasoning
profiles in each engine. Paradox alternates the existing causal-claim audit with
a causal-origin scan: identify every event with zero incoming dependencies from
the verified directed graph. The origin answer is derived from graph indegrees,
not inferred from event labels or display order.

Fracture Initiate now samples both the global-reactor threshold model and the
dual-capacity model. The latter introduces a single local bus cap below the
global limit while keeping the four-link board and one-overload proof contract.
Session selection requires both models to appear, so a player is not locked into
one rule interpretation for the whole session.

These changes introduce real task/rule differences rather than only changing
profile labels. They are versioned as generator v12. The new 64-seed matrix and
all proof/answer tests must pass before the new mix is considered validated.
Existing saved checkpoints retain their serialized encounter payloads.

## Generator v10 re-calibration

After the low-tier balancing changes, the 64-seed matrix was rerun on all 24
engine/tier cells. It again produced 8,448 unique normalized fingerprints and
zero duplicates. The new aggregate load distribution is 384 introductory,
1,795 moderate, 4,945 challenging, and 1,324 advanced.

The focused profile results now show:
- Raid Initiate: four doctrine profiles; Raid Adept: four doctrine profiles.
- Fracture Adept: both global-reactor and dual-bus models are present.
- Fracture Expert: four composite profiles in the measured sample.
- Raid estimated mean load rises across tiers from 43 (Initiate) to 72.51
  (Impossible).

These are deterministic generator coverage and heuristic-load observations, not
human difficulty measurements. The full unit-test and multilingual retrieval
checks must pass before this PR is considered validated. The generator version
is now 10; previously saved checkpoints keep their serialized encounter payloads.


## Generator latency telemetry

Every seed sweep times only the synchronous `build_session()` call with
`time.perf_counter_ns()`. The report includes the sample count, mean, nearest-rank
p50 and p95, minimum, and maximum in milliseconds, both per engine/tier cell and
for the full matrix. It includes candidate generation, deterministic rerolls,
solver checks, and session assembly; it excludes Discord interactions, network
calls, optional AI hint providers, and the later metric calculations.

Compare runs on the same CI runner class and seed range. These are generation
latencies, not end-to-end player response times. Treat a latency change as a
profiling signal: inspect generator candidate-window sizes and solver work before
changing the question mix or weakening validation. Timing telemetry is aggregate
and does not retain seed strings or player data in the report.


## Cipher generation profiling and candidate sampling

The latency run showed Cipher was the dominant synchronous generation cost:
Nightmare and Impossible averaged about 2.18–2.47 seconds per session with a
32-candidate structural-selection window. The window is now capped at 12 for
those two tiers and 8 for lower Cipher tiers. This is a sampling budget only:
structural fingerprints remain a soft preference, duplicate-question checks and
all profile/solver/answer-contract validation remain active, and no candidate is
rejected merely because its structure was already used.

Calibration also reports deterministic candidate-attempt counts per session and
per encounter. These counts distinguish work caused by profile/anti-pattern
rejection from the fixed candidate-pool target. Review them alongside p50/p95
generation latency and within-session structural repeats; do not trade away
solver correctness to meet a timing target.


## Cipher Initiate Key Lab interaction fix

Caesar-only and 2-rail-fence-only Initiate encounters do not require a repeating
key. The Key Lab action now routes those methods directly into the existing
validated transform path using the generator's internal sentinel, rather than
asking players to enter a fake key. Vigenere and layered encounters continue to
use the Key Lab modal. The transform output also omits the misleading
"Vigenere intermediate" row for single-layer methods.


## Text fallback when Stitch artwork is unavailable

Active Arcade embeds now retain a bounded copy of the localized question (up to
2,600 characters) together with state and progress details. This copy is used
only when the local banner renderer returns no attachment; when the image is
available, its duplicate text description is removed and the Stitch banner
remains the primary screen. PC and Phone Mode regression tests cover all four
engines, long prompts, and the no-duplication image path.


## Paradox Initiate origin-scan interaction fix

The origin-node identification task has one synthesized answer (all event IDs with
zero incoming dependencies), not a pair of disputed claims. It now uses the same
direct written-answer entry as the causal-intervention task. Both the visible UI
and server-side submission guard recognize this archetype, while normal Paradox
claim audits still require pinning and comparing evidence. PC and Phone Mode
regressions verify the direct control and a real answer submission without
bypassing the normal claim-comparison requirement for other archetypes.
