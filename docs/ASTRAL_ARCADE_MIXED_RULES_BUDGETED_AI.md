# ASTRAL ARCADE — Mixed Rules and Budgeted AI Assist

Status: partial implementation on branch `feat/arcade-mixed-rules-budgeted-assist-20261219`.
Base: PR #377 head `c919f63ccfe310d552f35490ca4e3d82d8d36bda`.
Implemented in this branch: Paradox source-reliability decoys, Cipher Rail Fence transposition, Raid Interrupt energy refund, versioned mix metadata, advanced-session profile balancing, locale copy, Phone Mode decoding and deterministic regression coverage. AI hint polishing is implemented as an opt-in, free-provider-only rewrite of a deterministic hint; answer review/scoring integration and full solver/diversity telemetry remain unimplemented.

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

**Implemented in this branch:** the existing `CommunityAI` can optionally rephrase the deterministic Observation hint after a player explicitly presses the existing **Hint** button.

- Enable only with `ASTRIX_ARCADE_AI_HINT_POLISH=true`. Default is off.
- Reuse the existing Community AI instance; only the configured Groq and Cloudflare Workers AI free-tier providers are eligible. No new key, provider, paid fallback or model is configured.
- Hard caps: one AI hint per encounter, two per session (saved in the player checkpoint), and twelve calls per process per rolling hour. Existing provider admission, cache, timeout and cooldown controls still apply.
- The AI receives only the deterministic hint text and locale. It does not receive the answer key, player identity, inventory, chat history, guild context or saves.
- The result can only replace the wording of the hint. Grounding/quality rejection, timeout, quota exhaustion or unavailable providers fall back to the original offline hint.
- Deterministic validation, answer normalization, reward calculation and scoring are unchanged. AI never grades a response or creates the correct answer.

**Not implemented:** AI interpretation of ambiguous free-form player answers. Do not add this by reusing generic chat as a grading authority. A future implementation would need a dedicated structured review contract, low-confidence abstention, tests for multilingual ambiguity and a separate opt-in budget.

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

PR #377 remains open and the answer-first/localization baseline has passed the current CI validation. This branch is based on the stacked feature head so follow-up work can proceed without touching `main` or production.

## Follow-up implementation — new reasoning archetypes

Branch `feat/arcade-new-reasoning-archetypes-20261219` layers four task families on top of the mixed-rule stack:

- **Paradox / causal intervention:** remove one verified edge and recompute reachability. The generated answer is the exact set of events that lose every admissible path from the source; weighted relay limits are applied when present.
- **Fracture / minimum cut:** generate a compact directed network from S to T. Exhaustive subset evaluation finds the minimum isolation cost; ambiguous equal-cost cuts are rejected and regenerated. The player must return the cut links and total cost.
- **Cipher / known-plaintext integrity:** provide a short known-plaintext crib and a weighted character checksum modulo 997. The Discord transform reverses the configured Rail Fence layer before Vigenère/Caesar and checks both plaintext and checksum.
- **Raid / turn-order carry-over:** a successful Interrupt schedules delayed damage that resolves before the following turn's action. Pending damage is included in the resumable Discord view checkpoint.

The new families are seeded from Expert upward. Every Expert+ session with at least two encounters is required to include at least one new archetype and one legacy profile. The first encounter remains on the familiar engine path; the new task appears later in the run, and the remaining encounters still vary by seed. This prevents a full session from accidentally missing the new reasoning style while avoiding a forced identical archetype on every encounter. The generated task prompts and hint copy are localized for VI, JA, ZH-CN, HI, KO, ES, FR and DE.

The follow-up branch bumps the generator version to 8. It does not rewrite serialized active encounters or change reward/scoring rules. Validation is tracked by stacked PR #380; temporary main-targeted CI PR #381 is validation-only and must never be merged.


## Stack synchronization — 2026-12-19

- The reasoning-archetype branch now carries the latest answer-first and mixed-rule localization fixes from PRs #377 and #378.
- Answer modal labels are complete across all nine supported locales; Spanish, French and German Paradox claim relations are localized without changing canonical answer IDs.
- The four solver-backed reasoning archetypes and their Phone/PC controls remain included.
- No production configuration or Railway deployment was changed.


## Adaptive difficulty and anti-pattern generation — 2026-12-19

Branch `feat/arcade-adaptive-difficulty-antipattern-20261219` adds deterministic session pacing without changing generated answers, evidence, scoring, reward eligibility or proof contracts.

- **Adaptive support:** when an encounter is solved after retries or with a hint used, the next encounter displays a localized observation cue. The cue is derived from that encounter's existing verified hint; no model call is required.
- **Optional stretch:** after two consecutive first-try, no-hint solves, the next encounter displays an optional independent-verification lens. It is not a new requirement and has no score or reward impact.
- **Safe resume:** per-encounter attempt counts, the current adaptive mode and the clean-solve streak are serialized in checkpoints. Old checkpoints default to steady pacing.
- **Anti-pattern cooldown:** a deterministic cognitive-profile signature combines archetype/variant, primary question type and rule mix. Advanced sessions avoid adjacent repeats; Master and above also limit a profile to two appearances where alternatives exist. A late deterministic fallback prevents a narrow legacy profile pool from blocking session creation.
- **Localization:** adaptive support/stretch labels are provided for VI, JA, ZH-CN, HI, KO, ES, FR and DE. The support cue itself uses the already-localized encounter observation hint.
- **Generator version:** bumped to 9. Existing serialized encounters are not regenerated when resumed.

Tests cover retry-based support, clean-streak stretch, checkpoint restoration, all eight non-English locales, and deterministic anti-pattern seed sweeps. The feature is offline and does not consume AI quota.


## Semantic answer validation — 2026-12-19

Branch `feat/arcade-semantic-answer-validation-20261219` stacks on PR #384.

- The answer engine now accepts explicit `semantic_answer_aliases` and `answer_equivalence_groups` alongside the existing canonical and accepted-answer fields.
- Matching remains deterministic: Unicode compatibility normalization, harmless dash/quote variants, terminal punctuation and whitespace are normalized. It does not use fuzzy similarity, an LLM, or probabilistic grading.
- Paradox and Fracture generators now publish additional human-readable equivalents for the same underlying conclusion.
- First-line validation accepts only a full diagnosis or an explicitly listed full semantic equivalent when a proof-bearing explanation is supplied. Short answer-only aliases (for example, a link letter) remain valid as standalone answers but cannot be used to evade the diagnosis line.
- Explanation length, required evidence, path certificates and impossible-tier proof validation still run unchanged when an explanation is supplied. A semantic alias cannot bypass those checks.
- Alias matching is bounded and deduplicated to keep per-attempt work predictable.

Regression tests cover semantic aliases, punctuation/dash normalization, required-evidence enforcement, near-miss rejection and bounded alias lists. No AI quota, reward logic or production configuration is involved.


## Cross-engine semantic answers and localized phrasing — 2026-12-19

The follow-up semantic-answer branch extends explicit matching to Cipher and Raid:
- Cipher accepts a small set of authored decoded-message phrasings. The recovered ciphertext payload remains unchanged and exact; localized labels such as “Decoded message” are stripped before validation in all nine supported locales.
- Raid accepts deterministic natural-language equivalents only when they preserve both victory conditions: the Warden falls and the party survives. A partial claim that the Warden was defeated is not sufficient. Localized full-outcome conclusions in EN, VI, JA, ZH-CN, HI, KO, ES, FR and DE normalize to the canonical result.
- No fuzzy matching, translation model, embedding lookup or AI grading is used. Localized normalization changes only known labels/outcome phrases; it does not translate arbitrary answer content.
- Regression tests cover Cipher/Raid aliases and localized input handling across all nine locales.
