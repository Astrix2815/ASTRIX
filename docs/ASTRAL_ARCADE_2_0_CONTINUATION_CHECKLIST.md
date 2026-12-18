# ASTRAL ARCADE 2.0 — Continuation Checklist

Last audited: 2026-12-18
Production baseline audited: `fddbefd23822a0fa05f49a26d746c25ecc8bbe3e`
Verified branch head: `45b4d3f56d8483945a12795ba156b69206e6672f`
Working branch: `fix/arcade-fairness-resume-validation-20261218`
Draft PR: `#368`
Base branch: `main`

## Latest branch verification

- [x] ASTRIX CI passed on `45b4d3f`: 1,365 unit tests passed in 33.979 seconds; Python module compilation passed; multilingual repository retrieval evaluation passed.
- [x] ASTRIX performance benchmarks passed on `45b4d3f`: player-save read/write and Pillow artwork-renderer benchmark steps completed successfully.
- [x] Community benchmark workflow passed. This benchmark covers the offline community assistant, not Arcade question-generation latency.
- [x] Production was not changed; the PR remains a draft and no deployment was triggered.
- [ ] Reconcile the renderer diff with the still-open PR #363 before marking #368 ready to merge.

## Working rules for future sessions

Before making any further Arcade changes:

1. Fetch the current repository default-branch commit and confirm the production deployment commit.
2. List open Arcade PRs and branches. Inspect the active branch and any PR already covering the requested work.
3. Read this checklist and the current PR diff. Do not redo a completed item or overwrite a newer implementation.
4. Check the latest CI run and relevant test logs before changing code.
5. Continue on the existing Arcade work branch when it is still the active branch; otherwise create a new branch from the latest `main`.
6. Keep gameplay, player-save, economy and UI changes covered by focused regression tests.
7. Do not push directly to `main`, merge, or deploy production as part of branch-only work.

## Implemented and CI-verified on this branch — not merged

- [x] Raid Phone no longer reveals the generated doctrine answer by showing only the correct action. Phone keeps the same meaningful tactical choices as PC; Attack remains unavailable outside GUARD.
- [x] Paradox Impossible accepts any submitted PATH whose endpoints and adjacent directed edges are valid in the generated graph, rather than requiring the single generator witness path.
- [x] The Paradox proof prose must explain every intermediate node in the submitted alternative path.
- [x] ArcadeSession can serialize and restore generated encounters, progress, attempts, hint usage, scoring counters and metadata.
- [x] ArcadeSessionView can serialize and restore game-specific mutable state for Fracture, Cipher and Raid.
- [x] Player saves hold a versioned active-session checkpoint. A Resume Session action is shown only when a valid checkpoint exists.
- [x] Checkpoints expire after 24 hours without activity. Malformed, expired, wrong-owner or game-mismatched checkpoints fail closed.
- [x] State-changing interactions persist checkpoints. Completing a scored run clears its checkpoint in the same player-save write that records the reward; practice completion also clears it.
- [x] A short-lived start reservation prevents concurrent double-starts from creating competing active runs.
- [x] A Discord View timeout no longer silently turns a still-valid run into an abandoned run; the saved run can be resumed from the Arcade hub.
- [x] Long PC Arcade prompts, briefings, result text and detail panels can expand vertically while retaining the 1200px width and the normal 1200×770 canvas for ordinary content.
- [x] Achievements description uses real line breaks rather than displaying literal backslash-n sequences.
- [x] Resume Session label is translated for Vietnamese, Japanese, Simplified Chinese, Hindi and Korean.
- [x] Added regression coverage for alternative Paradox routes, all-game session checkpoint round-trips, Phone Raid choices, desktop text expansion, hub resume layout and checkpoint expiry/validation.

## Remaining work

### P1 — Reliability and correctness

- [x] Run CI on this branch and fix the stale Phone Raid expectation. The current head passes all 1,365 tests and all CI jobs.
- [ ] Add an integration-style test that saves a real player checkpoint, reconstructs the view after a simulated bot restart, and verifies the same encounter, score eligibility, state and reward outcome.
- [ ] Exercise restart/resume for all four games, including a partially completed Raid and a Fracture state with undo history.
- [ ] Verify simultaneous button/modal submissions and simultaneous resume attempts cannot overwrite a checkpoint or issue duplicate rewards.
- [ ] Verify a checkpoint write failure does not silently claim the player has a resumable run; surface a safe retry path.
- [ ] Verify old active-session telemetry is reconciled correctly when a player resumes, abandons, expires or completes a run.
- [ ] Review all PC/Phone render states against real generated maximum-length Paradox, Fracture, Cipher and Raid prompts, not only synthetic long strings.
- [ ] Inspect the open banner-localization/text-fit PR #363 separately and avoid duplicating its scope.

### P1 — Puzzle quality and difficulty

- [ ] Build a deterministic multi-seed evaluation for every game and every tier. Record uniqueness, answer validity, variant diversity, solver steps, branching/dependency depth and generation failures.
- [ ] Require monotonic increases in substantive solver effort where intended; do not treat more rows, longer ciphertext or more typing as sufficient evidence of a harder tier.
- [ ] Fracture: add more distinct constraint families (for example, interacting capacity, routing, dependency and fault-isolation rules) instead of only increasing the number of links.
- [ ] Cipher: add genuinely different cryptographic/logic variants and evidence chains, not just longer phrases or numeric suffixes. Keep each variant independently invertible and test the transform order.
- [ ] Raid: diversify tactical phase mechanics, resource choices and encounter state transitions. Test that no UI mode leaks the doctrine solution.
- [ ] Validate alternative valid explanations and reject tampered certificates for every Impossible game.
- [ ] Keep a versioned generator/answer-contract identifier in checkpoint metadata before changing puzzle rules, so old active checkpoints remain interpretable or can be safely expired.

### P2 — Localization and accessibility

- [ ] Decide and document the Vietnamese proof-length unit. Current proof validation uses whitespace splitting for Vietnamese; this is not equivalent to linguistic word segmentation.
- [ ] Add boundary tests for all proof-length rules in VI/EN/HI/KO and character budgets in JA/ZH-CN.
- [ ] Perform human language QA for all six locales on generated prompts, clues, hints, rules, modals, errors, results, Season and Shop surfaces.
- [ ] Test every locale on both PC and Phone using maximum-length prompts and unbroken IDs/ciphertext. Check clipping, contrast, font fallback and certificate readability.
- [ ] Keep the prompt available as selectable text alongside the artwork so players can copy long clues/certificates and assistive technology can read them.

### P2 — Shop and economy experience

- [ ] Replace the cosmetic gallery's command-string purchase instructions with a Discord-native browse → details → confirm flow.
- [ ] Show ownership, equipped state, price, season requirement, current AP balance and weekly cap before a transaction.
- [ ] Re-check balance, ownership, season gates and duplicate transaction protection under the per-player save lock at purchase confirmation.
- [ ] Verify permanent and seasonal cosmetic expiry/restoration with saved player fixtures. Do not remove permanent ownership when a seasonal loan expires.
- [ ] Keep Lifetime AP, Spendable AP, Season Score and Performance Score distinct in every UI and transaction.
- [ ] Simulate weekly AP faucets/sinks and worst-case resource acquisition using current live catalog supply and fragment requirements before changing exchange rates.

### P3 — Retention and operations

- [ ] Use existing aggregate telemetry to establish baseline starts, completions, abandonment, timeout, average duration, score distribution and Phone/PC completion rates by game and tier.
- [ ] Add daily/weekly challenge rotations only after question variety and economy simulations are stable.
- [ ] Define season goals and cosmetic reward pacing from observed player activity, not arbitrary targets.
- [ ] Add owner-only diagnostics for active checkpoints, expired runs, generation failures and resume failures without exposing user answers or private puzzle content.

## Acceptance gates before merge/deploy

- [ ] All CI jobs pass on the final branch head.
- [ ] Focused Arcade/session/progression/renderer/localization tests pass.
- [ ] No duplicate reward can be issued by retries, concurrent interactions or resume.
- [ ] Every accepted Impossible proof is independently validated against generated ground truth.
- [ ] PC and Phone present equal puzzle information and equal answer validation.
- [ ] No tested prompt, proof instruction, clue or result is silently truncated.
- [ ] Shop transactions are atomic and do not alter competitive score or Lifetime AP incorrectly.
- [ ] PR diff has been reviewed against the latest `main`; production deployment remains a separate, explicit step.
