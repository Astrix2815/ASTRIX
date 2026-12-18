# ASTRAL ARCADE — Mixed Rules and Budgeted AI Assist

Status: partial implementation on branch `feat/arcade-mixed-rules-budgeted-assist-20261219`.
Base: PR #377 head `c919f63ccfe310d552f35490ca4e3d82d8d36bda`.
Implemented in this branch: Paradox source-reliability decoys, Cipher Rail Fence transposition, Raid Interrupt energy refund, versioned mix metadata, advanced-session profile balancing, locale copy, Phone Mode decoding and deterministic regression coverage. AI review runtime and full solver/diversity telemetry remain planned; do not treat them as implemented.

## Audit: what already exists

The current generators already contain meaningful mixed mechanics:

| Engine | Existing core | Existing modifier(s) | Gap |
|---|---|---|---|
| Paradox | branching causal DAG | weighted edges / bounded relay window; optional unverified reversed reports that conflict with verified paths | evidence provenance now creates a second reasoning layer; still needs more task archetypes than reversed-claim identification |
| Fracture | reactor + local bus limits | dual-capacity variant + phase surcharge | phase and bus-cap can interact, but routing/dependency/fault-isolation families are not yet mixed |
| Cipher | Vigenere then Caesar | key offset; higher-tier numeric suffix; seeded 3-rail Rail Fence applied last and reversed first | transform order now varies; checksum and known-plaintext reasoning remain future compatible families |
| Raid | three-turn doctrine | response exchange; Impossible encoded doctrine; optional successful-Interrupt energy refund | a stateful resource rule now changes the next-turn budget; turn-order and environmental carry-over remain future families |

This is not yet a full mixed-rule engine. Several features are tier-gated, and variety often comes from different values rather than a different reasoning structure. The current branch additionally balances both sides of each new optional profile across Adept+ Paradox/Cipher and Expert+ Fracture/Raid sessions, so a run cannot accidentally repeat one profile in every encounter. The previous continuation checklist explicitly leaves multi-family Fracture, distinct Cipher variants, Raid state transitions and solver-effort evaluation open.

## Implemented rule variants in this branch

- **Paradox — source reliability:** some Adept+ encounters include one or two reversed claims explicitly marked unverified. Each conflicts with an opposite direction supported by the verified causal graph. The intended deduction is to evaluate provenance before using a report as an edge.
- **Cipher — transform-order inversion:** some Adept+ signals receive a 3-rail Rail Fence transposition after the Vigenere/Caesar layers. Players must undo Rail Fence first, then Vigenere, then Caesar. The inverse is used by deterministic validation, Impossible certificates, and Phone Mode Key Lab.
- **Raid — resource feedback:** some Expert+ encounters refund one skill-energy point after a successful Interrupt, up to the initial cap. This changes resource planning on later turns.
- **Session-level mixing:** the deterministic seeded session builder requires both sides of the available profile in sessions of at least two encounters: verified-only/source-filter Paradox, classic/transposed Cipher, both Fracture capacity families, and standard/refund Raid.

These additions are intentionally optional and seeded. The next expansion should focus on genuinely different task archetypes (e.g. causal intervention, minimum cut, evidence selection, checksum verification and multi-turn state prediction), but each must have an independent validator/solver witness before it is placed in the compatibility matrix.

## Target rule-composition model

Each encounter should be generated from:

1. **Core rule** — the engine's main problem (causal graph, network diagnosis, cipher, tactical encounter).
2. **1–3 compatible modifiers** — chosen deterministically from the seed and difficulty budget.
3. **Interaction rule** — at least one modifier must change how another rule is interpreted at higher tiers; avoid merely placing unrelated modifiers side by side.
4. **Ground-truth state** — canonical solution, accepted alternatives, evidence graph and solver witness stored privately in metadata.
5. **Validation** — solve the generated instance independently; reject ambiguity, multiple intended answers, unreachable states, contradictions and modifier combinations with no valid solution.
6. **Fingerprinting** — include normalized rule profile and semantic puzzle identity, not just presentation order or changed numbers.

Suggested progression:
- Initiate: core rule only, one clear inference.
- Adept: core + one light modifier.
- Expert: core + two interacting modifiers.
- Master: two or three modifiers, with a dependency chain.
- Nightmare: three modifiers, at least two interactions, no hidden formatting requirements.
- Impossible: three modifiers plus a multi-stage solver witness; never add complexity by making the prompt longer.

Rule families to add:
- Paradox: bounded weighted paths, evidence reliability / corroboration, one decoy record that is explicitly marked as unverified, temporal windows, competing valid paths.
- Fracture: dual capacities, phase surcharge, directed routing, dependency constraints, one fault-isolation action, resource/repair budget.
- Cipher: Vigenere/Caesar, key alignment, transposition, checksum, known-plaintext clue, transform-order inference. Only combine transforms whose inverse is explicit and tested.
- Raid: response exchange, encoded doctrine, energy budget, turn-order dependency, carry-over damage, environmental state that changes a later turn.

Do not activate every family on every encounter. A seeded compatibility matrix should rule out combinations that create accidental ambiguity or impossible states.

## Small, quota-safe AI assistance

Reuse the already-existing optional `CommunityAI` provider; do not create a second provider, key, paid fallback, embedding service or always-on model call.

- Deterministic local solver and answer normalizer remain authoritative.
- AI is an **assist**, never the source of the answer key and never the final scoring authority.
- Call it only when the player submits a non-empty free-form explanation that the deterministic multilingual parser marks ambiguous; never call it for exact answer matches, button actions, ordinary wrong multiple-choice answers, hints by default, or every turn.
- Hard cap: at most **one AI review per encounter** and at most **two per session**; add a process-wide token/request budget and cooldown using the existing provider admission controls.
- Default to off unless the existing provider is explicitly configured and an Arcade-specific opt-in flag is enabled. Never silently switch provider or incur paid billing.
- Send only the short prompt, submitted explanation, locale, and a minimal ground-truth rubric. Do not send player identity, inventory, chat history, guild context or saves.
- Request a compact structured verdict: supported facts, contradiction, confidence, and abstain. Low confidence, malformed output, timeout, quota exhaustion or provider failure falls back to the deterministic evaluator; AI must never turn an unsupported answer into a correct one.
- Cache by encounter fingerprint + normalized answer + locale + rubric version. Keep cache bounded and short-lived.
- Add counters for calls, cache hits, abstentions, fallbacks, latency and token estimates without logging answer text or user identifiers.

If the free provider quota is unavailable, Arcade must behave exactly as it does with AI disabled.

## Answer evaluation contract

- Answer Mode: accept the correct answer without requiring prose, PATH/AUDIT/JSON or hidden metadata.
- Optional Explanation: may improve feedback, but cannot make a correct core answer wrong unless the player explicitly enters a separate Proof Challenge.
- Proof Challenge: if explicitly requested by the encounter, evaluate semantic facts and relations against the generated ground-truth graph. Accept equivalent wording, valid alternate paths and different sentence order. Do not compare against one reference sentence.
- If semantic extraction is ambiguous, ask for a short clarification or let the deterministic answer stand; do not falsely reject a valid paraphrase.
- All nine locales (EN, VI, JA, ZH-CN, HI, KO, ES, FR, DE) need regression fixtures.

## Required validation before merge

1. Unit tests for every modifier alone and every supported pair/triple.
2. Property/seed sweep proving unique solutions, no impossible generated states and deterministic replay.
3. Diversity report: unique rule profiles, reasoning archetypes, graph/topology signatures and answer forms across a large seed sample.
4. Difficulty report: solver steps, branching factor, dependency depth, candidate ambiguity and generation rejection rate. Do not equate more links or larger numbers with higher difficulty.
5. AI budget tests: exact-match zero calls, max one per encounter/two per session, cache hit zero extra calls, timeout/quota fallback, malformed/low-confidence abstention, provider-off identical behavior.
6. Prompt length and localization checks for all nine locales, including PC/Phone maximum-content rendering.
7. Preserve checkpoint/generator version compatibility; never rewrite active player saves as part of this change.

## Current blocker

PR #377 is still open and its latest CI has failed: the community benchmark passes, but the unit-test job fails on stale proof-required assertions and localization expectations. Fix that baseline before merging or deploying. This branch is based on the PR head so the new work can proceed without touching `main` or production.
