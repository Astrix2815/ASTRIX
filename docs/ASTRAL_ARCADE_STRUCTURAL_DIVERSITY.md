# ASTRAL ARCADE structural diversity

## Purpose

Structural fingerprints detect likely repeated puzzle templates after visible
labels and raw values change. They complement, rather than replace,
`question_fingerprint` and the cognitive-family metrics.

## Engine profiles

- **Paradox:** label-independent directed-graph degree signatures and bounded
  Weisfeiler–Lehman-style neighborhood refinement, plus relay/evidence and
  witness-depth features, and distinct origin/intervention task archetypes.
- **Fracture:** per-link relationships to the governing capacity, capacity model,
  phase-interference presence, overload count, and the separate minimum-cut
  network topology/cut size. Raw load/capacity values and cut costs are omitted.
- **Cipher:** active transformation layers, cipher mode, key-length band, and
  alignment, known-plaintext crib, and integrity-check modifiers.
- **Raid:** ordered intent cycle, response mapping, doctrine, response exchange,
  encoded protocol, energy refund, and turn-order/carry-over archetypes.

## Interpretation and limits

A matching structural fingerprint means two encounters share the same
coarse-grained authored structure. It does not prove that they are mathematically
isomorphic or equally difficult. The Paradox graph fingerprint is a bounded
Weisfeiler–Lehman-style bucket, not a complete graph-isomorphism solver.
Fracture and Raid profiles intentionally retain mechanics that affect player
decisions, while dropping incidental names and numeric magnitudes.

Seed sweeps report exact question repeats and structural repeats within each
engine × difficulty calibration cell. The full matrix separately reports profiles
shared across cells, so a common structure across different tiers is not counted
as an in-cell repeat. These are offline QA metrics only. They do not reject
generation candidates, change encounter selection, affect accepted answers,
scoring, rewards, checkpoints, or player data collection. Human playtests remain
necessary before setting release thresholds.
