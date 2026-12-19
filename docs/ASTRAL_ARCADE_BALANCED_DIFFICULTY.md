# ASTRAL ARCADE — Balanced Difficulty Contract

This contract defines the workload each tier must create across Paradox,
Fracture, Cipher and Raid. Difficulty must come from the reasoning operation,
not dense prompts, unexplained exceptions or proof-length padding.

## Tier intent

| Tier | Player workload |
|---|---|
| Initiate (Easy) | A first-time player can understand the rule from the prompt, solve one clear step, and answer without a written proof. |
| Adept | Introduces one additional inference, a simple exception or a second constraint. |
| Expert | Combines several clues and starts checking interacting rules. |
| Master | Coordinates multiple rules and verifies intermediate results. |
| Nightmare | Longer dependency chains and deliberate decoys; all rules remain explicit. |
| Impossible | Full multi-layer reasoning with a complete, solver-checkable certificate. |

The progression must be visible inside each engine, not just in the session length
or its displayed tier label. Easy is an onboarding experience, not a shortened
version of an advanced puzzle. A clean streak does not add an optional
stretch challenge at Initiate; retries and requested hints can still activate
support.

## Generator changes

- **Paradox:** Initiate uses four events and a single three-node causal chain.
  It does not add branching-edge noise, weighted relay windows or unverified
  reports, and it does not require a written explanation. The graph still has a
  unique false claim and a valid path so the core mechanic is taught. Event count
  and proof depth then increase by one at every tier; weighted relay constraints
  and source-reliability decoys appear only at higher tiers.

- **Fracture:** Initiate begins with three links, one shared reactor limit and
  only two direct-answer tasks: identify the overloaded link or check one marked
  link as SAFE/OVERLOADED. All bus caps equal the reactor limit, safe readings
  stay at least ten units below it, and there are no equality traps, second
  limits, phase bonuses or mandatory engineering simulation. Adept introduces
  the local BUS CAP, a binding-limit diagnosis and the first exact-boundary
  checks. Link count then increases by one per tier (3 through 8), while
  Expert+ adds phase interference and can introduce a solver-verified minimum-cut
  network. The session builder requires both Initiate task forms across a run.

- **Cipher:** Initiate decodes a four-to-seven-letter phrase using exactly one
  disclosed method: a small Caesar shift (one to three places) or a
  repeating-key Vigenere cipher with the key printed in the prompt. No Rail Fence
  transposition, hidden key clue, key offset or multi-layer reversal appears at
  this tier. PC and Phone Mode both use the already-disclosed key without an
  unnecessary key-entry step. Adept uses eight-to-twelve letters and bridges
  from a hidden Vigenere key clue to an optional second Caesar layer; Expert+
  lengthens signals and restores alignment, transposition and checksum/route-
  recovery challenges in stages.

- **Raid:** Initiate uses only the two most direct doctrine families, shows a
  beginner response key for CHARGE/GUARD/CHANNEL, omits the environmental
  anomaly and lowers the Warden to 56 HP. Two correct responses are sufficient
  to win. Adept raises the Warden to 88–90 HP, so the two strongest responses
  still cannot finish it; the player must match all three telegraphed intents.
  HP then increases by four per tier while later tiers introduce the remaining
  doctrine families, response exchanges, energy rules, carry-over effects and
  the encoded doctrine protocol progressively.

## Compatibility and verification

The generator version increments from 17 to 18. The answer-contract and
Fracture proof-contract versions remain unchanged: the accepted core answers and
higher-tier proof requirements are not relaxed. Existing checkpoints retain
their serialized encounters and remain resumable; new sessions use the updated
generator. The Cipher variant-space estimate now uses the same tier-specific
phrase pool as the generator.

Deterministic seed-matrix tests cover all four engines and all six tiers. The
Initiate regression checks multiple seeds for event/link counts, mechanic
exclusions, disclosed Cipher keys, Raid's two-hit win condition and localized
beginner guidance. These tests prove generator invariants, not actual human
success rates: Easy still needs playtesting with first-time players before its
difficulty can be described as empirically validated.

No scoring, rewards, player records, production settings or deployment behavior
are changed by this branch.
