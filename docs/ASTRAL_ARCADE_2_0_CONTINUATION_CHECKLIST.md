# ASTRAL ARCADE 2.0 — Continuation Checklist

Last audited: 2026-12-18
Production baseline audited: `fddbefd23822a0fa05f49a26d746c25ecc8bbe3e`
Latest verified branch head: `46ae8264ae4dc62a96e1e2a468c708244ea55335`
Working branch: `fix/arcade-fairness-resume-validation-20261218`
Draft PR: [#368](https://github.com/Astrix2815/ASTRIX/pull/368)
Base branch: `main`

## Latest verification

- [x] ASTRIX CI passed on `46ae8264`: **1,419 unit tests passed** in 53.399 seconds; the workflow completed successfully.
- [x] ASTRIX performance benchmarks passed on `46ae8264`, including player-save read/write and Pillow artwork-renderer benchmark jobs.
- [x] Community benchmark passed. It measures the offline Community Assistant, not Arcade question-generation latency.
- [x] The CI multilingual repository retrieval evaluation passed and its JSON artifact was uploaded.
- [x] The final branch-head CI is green; earlier failures on older commits were investigated and fixed before this verification.
- [x] Production remains on `fddbefd23822a0fa05f49a26d746c25ecc8bbe3e`, deployment `67cfeb67`; Railway reports the ASTRIX service online with 1/1 replica and no recent failures.
- [x] No Railway deployment was triggered from this branch.
- [ ] PR #368 remains Draft. Reconcile its renderer work with open PR #363 before marking it ready to merge.
- [ ] Branch is 3 commits behind current `main` (`754aa296`), which adds Dig/Museum/Index catalog search and integrity work; sync and rerun CI after PR #363 is resolved.

## Working rules for future sessions

Before doing more ASTRAL ARCADE work:

1. Fetch the current `main` commit and confirm the live Railway deployment commit.
2. List open Arcade PRs and branches; check whether another PR already covers the same files or behavior.
3. Read this checklist, the active PR description and the current branch diff before editing anything.
4. Check the newest CI runs and their failure logs. Do not repeat work already completed on this branch.
5. Continue on this branch while PR #368 is still the active workstream; otherwise create a new branch from the latest `main`.
6. Keep gameplay, player-save, economy, localization and renderer changes covered by focused regression tests.
7. Do not push to `main`, merge, or deploy production unless the user explicitly asks.

## Implemented and CI-verified on this branch — not merged

### Gameplay fairness and question validation

- [x] Raid Phone presents the same meaningful tactical choices as PC instead of revealing only the generated doctrine answer. Attack remains unavailable outside GUARD.
- [x] Impossible Paradox accepts any valid directed PATH through the generated causal graph, not only the generator's canonical witness path.
- [x] Paradox proof prose must explain the intermediate events from the submitted valid path.
- [x] Impossible Fracture, Cipher and Raid certificates are checked against generated ground truth; tampered audit/decryption/protocol data is rejected by tests.
- [x] Question fingerprints now include the complete answer-choice set while retaining the legacy digest for existing player anti-repeat history.
- [x] A deterministic multi-seed generator sweep runs 16 seeds across all four games and all six tiers (384 game/tier/seed sessions). It checks repeat detection, determinism, answer validity, proof/certificate ground truth and selected difficulty signals.
- [x] Checkpoint/session and anti-repeat regression coverage includes Paradox, Fracture, Cipher and Raid.

### Resumable sessions, persistence and rewards

- [x] `ArcadeSession` serializes and restores generated encounters, progress, attempts, hints, scoring state and metadata.
- [x] `ArcadeSessionView` serializes and restores game-specific UI state, including Fracture connection/angle/undo history, Cipher lab state and Raid turn/HP/energy/target/action/log.
- [x] Active sessions are saved in player data and exposed through the localized Resume Session control. Saved language and Phone Mode preferences are applied when a view is restored.
- [x] Checkpoints expire after 24 hours. Malformed, expired, wrong-owner or game-mismatched checkpoints fail closed.
- [x] State-changing actions checkpoint their state. Scored reward credit and checkpoint removal share one save transaction.
- [x] A start reservation prevents concurrent double-starts for one player.
- [x] Resume claims are guarded under the per-player save lock. Concurrent Resume requests in the same process create only one live view; stale views release the matching claim on timeout.
- [x] A checkpoint write returning false or raising an exception pauses the view, disables its controls, reports the save failure in the player's language and preserves the last confirmed checkpoint where possible.
- [x] A failed resume is not recorded as a successful resume. Successful resume events are stored in bounded telemetry without resetting the original session clock.
- [x] Concurrent duplicate result writes are tested to award daily AP only once.
- [x] Integration-style tests rebuild a saved checkpoint and restore current state/eligibility for all four games, including a partially progressed Raid and Fracture history.

### Shop, cosmetics and AP economy UI

- [x] Cosmetic gallery replaced by a Discord-native browse → details → confirm purchase flow, available from the Arcade hub and the cosmetics command.
- [x] Categories cover Profile Frames, Badges, Player Titles and Seasonal Cosmetics.
- [x] Item details show rarity, ownership, equipped state, price, Spendable AP, Season Score gate and availability.
- [x] Shop shows Resource Exchange AP remaining out of the weekly 800 AP cap and explicitly states that cosmetic purchases do not consume that cap.
- [x] Purchase confirmation re-reads the live player save and re-checks ownership, Spendable AP and seasonal score under the per-player save lock.
- [x] Duplicate clicks and two separate shop views cannot charge for the same item twice.
- [x] Equip also re-checks live ownership under the save lock.
- [x] Recent transaction history is shown in the shop overview.
- [x] Prefix-command shop entry uses a DM; slash-command entry is ephemeral, so balance and ownership are not exposed in the public channel.
- [x] PC action buttons share a row; Phone Mode stacks them into separate rows using the saved preference.
- [x] Seasonal frame, badge and title expiry restores the previously equipped permanent item. Permanent ownership remains in the collection.
- [x] If a rejected purchase/equip expires a seasonal item and restores a permanent item, that normalization is still saved even though the transaction itself is rejected.
- [x] Shop controls, purchase states, seasonal labels and status messages have translations for VI/JA/ZH-CN/HI/KO, with regression coverage.
- [x] Cosmetic purchases use Spendable AP and remain separate from Lifetime AP and the weekly resource-exchange cap.

### Localization, proof budgets and banner text

- [x] Vietnamese proof-length policy is explicit: count whitespace-delimited `tiếng` (syllables), not linguistic words; localized prompts explain this unit.
- [x] Proof-length boundary tests cover EN/VI/HI/KO whitespace units and JA/ZH-CN CJK character budgets.
- [x] Long PC Arcade banners can expand vertically while retaining 1200px width and the ordinary 1200×770 canvas for normal content.
- [x] Achievements description uses real line breaks rather than literal backslash-n text.
- [x] Resume and Shop controls/statuses are localized across all five non-English Arcade locales.

## Remaining work

### P1 — Live reliability and deployment confidence

- [ ] Run a live-like Discord end-to-end test against an actual bot instance: slash and prefix entry, ephemeral/DM visibility, component ACK timing, timeout, process restart and successful resume.
- [ ] Test two or more bot replicas against the same production-like save backend. The current resume claim is process-aware and protected by the per-process player lock; cross-replica coordination still needs a distributed lock/lease or a verified single-replica deployment constraint.
- [ ] Verify interaction-token expiry/recovery and Discord message-edit failures in a running bot, not only mocked unit tests.
- [ ] Review PR #363 and reconcile its changes before merging #368. The overlap is in `museum/activities.py`, `museum/stitch_renderers.py` and `tests/test_stitch_renderers.py`.

### P1 — Puzzle quality and difficulty depth

- [ ] Deepen Fracture with multiple interacting constraint families (capacity, routing, dependency and fault isolation), not only a larger number of links.
- [ ] Add more genuinely distinct Cipher variants and evidence chains; longer phrases or numeric suffixes alone are not a sufficient difficulty increase.
- [ ] Diversify Raid phase mechanics, resource trade-offs and state transitions beyond the current three-turn doctrine cycle.
- [ ] Expand solver-effort evaluation beyond the current seed sweep: measured branching/dependency depth, solution steps, generation failures and human solve-time samples.
- [ ] Keep generator/answer-contract versions in checkpoint metadata before changing puzzle rules, so old active checkpoints remain interpretable or can be safely expired.

### P2 — Localization, accessibility and PC/Phone visual QA

- [ ] Human language QA all six locales for generated prompts, clues, hints, rules, modals, errors, results, Shop and Season wording.
- [ ] Render maximum-length real generated Paradox, Fracture, Cipher and Raid prompts on PC and Phone for every locale. Verify text fit, certificate readability, contrast and font fallback.
- [ ] Test long unbroken IDs/ciphertext and certificate lines on Phone Mode; ensure no clipping or silent truncation.
- [ ] Keep all puzzle prompts and proof instructions selectable as native text alongside the artwork for copying and assistive technology.

### P2 — Economy and Shop balancing

- [ ] Simulate weekly AP faucets/sinks and worst-case resource acquisition using the live catalog, resource costs, fragment requirements and current weekly caps before changing exchange rates.
- [ ] Validate seasonal loan restoration against anonymized saved-player fixtures spanning permanent-only, seasonal-only and mixed equipment states.
- [ ] Review shop price/rarity pacing and seasonal score thresholds from actual player behavior rather than arbitrary targets.

### P3 — Retention and operations

- [ ] Establish a baseline from aggregate telemetry: starts, successful completions, abandonment, timeouts, average duration, score distribution and Phone/PC completion rates by game/tier.
- [ ] Add owner-only diagnostics for active checkpoints, expired runs, generation failures and resume failures without exposing player answers or private puzzle content.
- [ ] Add daily/weekly challenge rotations only after question variety and economy simulations are stable.
- [ ] Define season goals and cosmetic reward pacing from observed player activity.

## Merge/deploy acceptance gates

- [ ] Final branch head has all CI jobs green.
- [ ] PR #363 renderer changes are reconciled with this branch and the final diff is reviewed against the latest `main`.
- [ ] Live Discord E2E and restart/resume checks pass.
- [ ] No duplicate AP reward or cosmetic purchase can result from retries, concurrent interactions or resume.
- [ ] Every accepted Impossible certificate is validated against generated ground truth.
- [ ] PC and Phone present equivalent puzzle information and answer validation.
- [ ] No tested prompt, proof instruction, clue or result is silently truncated.
- [ ] Shop transactions are atomic and preserve the separation between Lifetime AP, Spendable AP, Season Score and weekly resource-exchange AP.
- [ ] Production deployment remains a separate, explicit step after review and merge.
