# ASTRAL ARCADE soft structural anti-repeat

## Purpose

Use the structural fingerprints introduced by the calibration work to make
encounters within one session less likely to reuse the same reasoning template.
This is a preference during candidate selection, not a rule that rejects a
valid encounter.

## Selection behavior

- The first encounter keeps the existing seed-first behavior.
- For each later slot, session assembly inspects up to six deterministic,
  valid candidates from the existing generator reroll sequence.
- Candidates must still pass the existing saved-question and within-session
  question fingerprint checks, profile-mix requirements, and anti-pattern
  cooldowns.
- Among the valid candidates, the selector prefers the structural fingerprint
  used least often in the current session. The original reroll attempt number
  is the deterministic tie-breaker.
- If only one valid candidate is available, it is accepted. Structural
  fingerprints never invalidate an encounter and never change answer,
  validation, scoring, rewards, checkpoints, or player history.

## Scope and limitations

The preference is session-local and deterministic for a given seed and code
version. It does not add persistent player tracking, cross-session history,
AI calls, or database writes. Structural fingerprints are heuristic similarity
buckets; a match does not prove two puzzles are mathematically equivalent.

This change does not create new reasoning archetypes. Calibration showed that
Fracture Initiate/Adept and several Cipher tiers still have narrow structural
pools. Those require separate generator-design work rather than pretending
that candidate selection can create variety that the generator does not offer.

## Validation

The regression suite checks least-used selection, deterministic tie-breaking,
and repeatable session construction. The all-engine/all-tier seed calibration
workflow should be used to measure whether within-session structural repeats
decrease without increasing exact question duplicates or solver failures.
