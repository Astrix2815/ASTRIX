# ASTRIX Release and Operations Status — 2026-12-20

**Repository:** `Astrix2815/ASTRIX`  
**Audited main HEAD:** `761b19a8672cd9936efaceee3754e572d474c0a6`  
**Scope:** merged code, current CI, Railway production state, remaining operational release gates.

## Changes now on main

The following reviewed changes are merged:

- **#433** — six-locale localization, Museum/Curio UI remediation, Crack balance and related regression coverage.
- **#436** — repository-evidence grounding, explicit no-evidence guardrails, conservative plain-language command verification and answer-quality CI benchmark.
- **#437** — structured Museum/Excavation upgrade confirmation with separate cost, remaining balance and benefit fields, plus five non-English locale translations.
- **#438** — refreshed mini-game announcement and Squad Raid design proposal, with the 400 AP economy. Squad Raid remains a proposal, not a live feature.
- **#439** — localized Museum More Actions menu for PC/Phone Mode, with Auto-Curate, Auto-Upgrade, Curate, Reset Filters and Refresh grouped while preserving primary upgrade controls.
- **#440** — prevent offline heuristic drafts from being passed into provider prompts or used in the generative request cache key; preserve the local fallback path.

Older PRs #255, #267, #290, #306 and #265 were closed after their useful, non-conflicting parts were selectively ported or preserved separately. Their stale runtime branches were not merged wholesale.

## Validation

- Mainline ASTRIX CI run #4134 (`50582816421`): **success** — tests and community benchmark jobs passed on runtime commit `d8cbcf3`.
- Mainline Performance Benchmarks run #4179 (`50582816435`): **success**.
- Museum More Actions PR #439 exact-head CI: **1,666 tests passed**, community benchmark passed, Performance Benchmarks passed.
- AI no-offline-draft PR #440 exact-head CI and Performance Benchmarks passed.
- Activities Stitch reference PR #441 exact-head CI and Performance Benchmarks passed; the merged commit is documentation-only and did not alter the deployed runtime.
- The current active player-setting localization set remains EN, VI, JA, zh-CN, HI and KO. The nine-language expansion PR #234 remains Draft and is not part of this release scope.

## Production deployment

- Previous successful Railway release was superseded by current runtime deployment: `db3e4bc4-0a6e-4471-a0be-ade649d4adb6`, commit `d8cbcf3c69802cce1075f53eef418a8bbb670efc`: **SUCCESS**.
- Railway environment after deployment: ASTRIX **Online**, 0 active warning/critical notifications, 0 recent failures; the separate ASTRIX Website service also remains Online.
- Startup logs confirm:
  - `/data` volume mounted; save JSON valid (310,406 bytes), six local player records and backup file present.
  - Private GitHub backup repository access verified; 12 save entries read from the private backup.
  - Neon connected and restored 12 records; PostgreSQL readiness reported true.
  - Museum, Activities, Community Reports, Community and extra Museum extensions loaded.
  - Discord Gateway connected; **53 slash commands synchronized**.
- Runtime verifier `e8ebb14b-8eaf-443d-b171-745cb8e776d3` remains **ACTIVE** in Railway's verifier interface at the time of this audit; it has not yet reported a final VERIFIED result. A manual scan of 22 retrieved startup/runtime log rows showed no Traceback, ModuleNotFoundError, ImportError or CommandInvokeError entries. Do not represent the verifier itself as passed until it resolves.
- Production remains configured for a single bot replica with the existing 500 MB `/data` volume mounted at `/data`. The website deployment is separate and was not changed.
- The newer release is live, but the outstanding Neon restore drill and live Discord PC/Phone acceptance remain separate gates.

## Operational release gates still open

### P1 — Production deployment and post-deploy verification
Confirm the deployment of `d8cbcf3` reaches SUCCESS. Then verify the Discord Gateway, slash-command synchronization, Museum and Community extension loading, Neon readiness and valid persistent save recovery. Run a short runtime-log check for unhandled exceptions after startup.

### P1 — Neon restore drill
A production startup/reconciliation check is not a disaster-recovery test. Use an isolated Neon branch or disposable test copy to perform a controlled backup/restore and verify record counts and checksums. Do not alter live player records for this drill.

### P1 — Artwork library size
The previous repository audit measured 1,303 image files totalling about 1.615 GB (about 1.50 GiB), with several individual character artworks in the 14–28 MB range. This still increases clone, CI and deployment cost. Establish an asset/CDN or object-storage pipeline and a visual comparison process before changing runtime image URLs; do not bulk recompress or delete source masters blindly.

### P1 — Protect main
GitHub branch metadata reports `main` as unprotected. The available connection could not apply branch-protection settings. Configure repository rules in GitHub Settings to require pull requests and successful CI checks, block force-pushes and branch deletion, and retain only a deliberate administrator bypass if needed.

### P2 — Discord visual/interaction acceptance
Unit and renderer tests do not replace a real Discord acceptance pass. Inspect Museum, Activities, Profile, Team and Unlock on PC and saved Phone Mode; exercise buttons, selects, modals, pagination, upgrade confirmations and all six active locales. Compare the results to the current Stitch references.

### P2 — Single-replica constraint
Production remains at one active bot replica. Process-local locks are not a distributed coordination strategy. Keep the service at one replica until cross-replica player-write and duplicate-session behavior has been tested against an isolated Neon copy.

### P2 — Branch hygiene and release artifact
No broad branch deletion was performed. Remove only branches whose merged or obsolete status is individually verified. Review the current version/tag/release state before publishing a formal prerelease.

## Open pull requests kept intentionally

- **#234** — nine-language localization expansion. Kept Draft because current release gates six active player-setting locales; expanding active language support requires an explicit scope and exact-head validation.
- **#441** — merged; 18 static Stitch Activities desktop/phone design references now reside in main. They are visual references only and are not loaded as live Discord pages.

## Important distinction

A green CI suite confirms the tested source paths and regression cases; it does not prove every possible dynamic Discord interaction, live visual state, Neon restore path or multi-replica scenario. The open operational gates above remain explicitly unverified until performed.
