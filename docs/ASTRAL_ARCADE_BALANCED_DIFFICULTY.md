# ASTRAL ARCADE — Balanced Difficulty Contract

This change makes the six tiers a consistent reasoning progression across Paradox,
Fracture, Cipher and Raid. Difficulty must come from the reasoning operation, not
from padding prompts, unexplained exceptions or excessive proof length.

## Tier intent

| Tier | Player workload |
|---|---|
| Initiate | One clear core rule; short prompt; answer-first; no mandatory long proof |
| Adept | One additional inference or a simple exception |
| Expert | Combine multiple clues and begin checking interacting rules |
| Master | Coordinate multiple rules and verify intermediate results |
| Nightmare | Longer dependency chains; every rule remains explicit |
| Impossible | Full multi-layer reasoning with a complete, solver-checkable certificate |

## Generator changes

- Paradox Initiate no longer requires a written explanation. Higher tiers retain
  increasing graph size, proof depth, relay constraints and evidence reliability.
- Fracture grows by one link per tier rather than two. Initiate uses one global
  capacity rule and samples four one-step tasks across sessions: identify the
  overload, count safe links, find the link exactly at the threshold, or check
  one marked link as safe/overloaded. Each run still has only three short
  Initiate encounters and samples three of the four tasks. All use direct answers
  without forcing the engineering simulation. Adept always introduces a second
  local BUS CAP limit, rotates between local-bus and global-reactor breaches,
  and samples overload identification, binding-limit diagnosis, or a boundary
  equality check. Expert+ adds phase interference and can introduce a solver-
  verified minimum-cut network. The session builder
  samples a wider candidate pool on Adept and on high-tier Cipher to reduce
  repeated structures without rejecting valid questions.
- Cipher uses explicit minimum and maximum plaintext-length bands per tier, plus
  gradually increasing key and shift constraints. Initiate uses one-step methods
  (Caesar, Vigenere with the key shown, or a 2-rail fence). Adept bridges from
  clue-based single-layer Vigenere to two-layer Vigenere/Caesar. Expert strengthens
  the two-layer solve; Master adds rail-fence transposition; Nightmare rotates
  across five methods: base decoding, hidden key-alignment inference,
  known-plaintext crib plus checksum, checksum-only audit, and rail-fence route
  recovery. Each Nightmare/Impossible session uses at least four methods, so one
  method rotates out instead of every run following a fixed checklist. Route
  recovery infers the 2/3/4-rail path from a short pre-transposition crib, then
  reverses the remaining cipher layers. Discord Key Lab collects the player's
  route choice on both PC and Phone Mode and persists it across checkpoint resume;
  it never silently applies the hidden route. Impossible adds the strict proof
  certificate.
- Raid Initiate omits the atmospheric anomaly and lowers the Warden to 64 HP, so
  any two correct doctrine responses defeat it early. Higher tiers require all
  three responses and progressively add response exchange, energy rules,
  carry-over and encoded doctrine.

## Compatibility and verification

The generator version increments for the route-recovery and Fracture task-pool changes; the
answer-contract version remains unchanged because accepted answers and proof
requirements are not altered. Existing checkpoints retain their serialized
encounters; new sessions use the updated progression. Every generated cipher
remains reversible and each engine's answer contract is checked by the existing
solver/session tests.

The cognitive-load estimator uses observable mechanics: link count and active
limits for Fracture, cipher layers/key disclosure and required proof effort
for Cipher, and tactical turns, response diversity, resource rules, boss
integrity and party integrity pressure for Raid. It no longer adds a bonus merely because metadata says a tier
is higher. Seed-matrix tests still check aggregate
progression and report within-session cognitive-profile coverage separately
from structural repeats, while paired-metadata regressions prove that changing
only a tier label cannot inflate a score. This is a QA heuristic; real difficulty
still requires human playtesting.

No scoring, rewards, player records, production settings or deployment behavior
are changed by this branch.
