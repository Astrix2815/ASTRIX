# ASTRIX pre-release audit — 2026-12-14

**Repository:** Astrix2815/ASTRIX  
**Audited baseline:** 32d70c689ab63725bfa859d5e5fe510fec689c60 (after merging PRs #216–#218)  
**Method:** GitHub repository metadata, complete recursive tree (1,561 entries), current source/config/docs, tests, open PRs, branches, Actions runs, and the separate player-data repository. This is a source/repository audit, not a live production penetration test.

## Executive summary

ASTRIX has a substantial feature and test base. The latest mainline includes Neon PostgreSQL player persistence, private GitHub backup, conflict archival, a multilingual offline-first community assistant with an optional configured provider, answer-quality feedback, and a large Discord-native museum UI.

PR #215's private-backup SHA-256 readback, PR #216's Help Center and audit improvements, PR #217's versioning workflow, and PR #218's per-player PostgreSQL concurrency protection are merged. The latest main commit passed unit tests, ASTRIX CI, multilingual retrieval evaluation and the community benchmark. Production was then deployed from commit `32d70c689ab63725bfa859d5e5fe510fec689c60` and reached SUCCESS.

## Verified strengths

- The source repository is public; the separate chillchill1825-png/astrix-player-data repository is private.
- The private data repository contains the runtime save file; the public source tree's museum_save.json is only a 128-byte global-event metadata file, not the player-save database.
- museum/storage.py keeps local JSON recovery, private GitHub backup and Neon PostgreSQL persistence separate. PR #218 adds per-player transaction-scoped advisory locks, optimistic comparison against the caller's base snapshot, safe merging of disjoint top-level fields, and rejection of overlapping stale edits. Neon commits are authoritative before the local JSON snapshot is refreshed.
- GitHub backup writes now perform read-after-write verification and compare canonical SHA-256 digests (PR #215).
- The community assistant instantiates CommunityAI, runs the grounded offline path first, and only uses a generative provider when explicitly configured. Provider capacity is bounded and provider sharing of prior dialogue is opt-in.
- The Discord Help Center is an interactive LayoutView with owner-of-view checks and timeout handling.
- Owner Health reports Neon readiness and safe metadata for the last verified private GitHub backup; README and .env.example document Neon and volume configuration.
- The test tree contains broad coverage for storage, migrations, concurrency, UI, artwork, AI retrieval, answer quality, localization, commands and rendering.
- The current CI workflow compiles Python, runs unit tests, evaluates multilingual retrieval, and benchmarks the offline community assistant.

## Findings and recommended work

### P1 — Artwork repository footprint is unusually large

The recursive tree contains about **1.626 GB of tracked file blobs**. PNG files account for about 1.079 GB and JPEG files about 531 MB. Several individual character artworks are 10–29 MB each.

**Impact:** slower clones, CI checkout, deploy/build time, larger repository history, and slower asset retrieval.  
**Recommendation:** introduce a measured image pipeline: retain high-quality source masters outside the runtime bundle or in an asset archive; generate optimized WebP/AVIF derivatives at display sizes; preserve original aspect ratios; add visual-regression checks for character, armament, Curio and Geode art; migrate in batches. Do not blindly recompress or delete originals.  
**Status:** still open. A fresh tree scan found 1,303 image files totalling 1,615,260,948 bytes (about 1.50 GiB). The Railway build uploaded a source snapshot of about 1.61 GB. The largest individual character assets are about 14–28 MB. No source images were recompressed, deleted or moved. A CDN/object-storage target and visual comparison pipeline are still needed before switching runtime URLs.

### P1 — Production storage and deployment still need a live verification

GitHub source inspection cannot prove that Railway has the correct DATABASE_URL, persistent-volume mount, private-backup credentials, or that the active deployment is connected to the intended Neon database.

**Recommendation:** retain a real isolated Neon restore drill and controlled write/read/restore test using a disposable test account.  
**Status:** Railway production is now verified on deployment `263a5cc3-2091-4b1d-8067-23fd55e36312` (SUCCESS), commit `32d70c68`. Runtime logs show the `/data` volume mounted, valid JSON recovery file, private GitHub backup repository access verified, 7 save entries pulled from the private backup, Neon ready and 7 records restored from Neon, and 50 slash commands synced. The production service remains configured for one replica. Railway has no native database service in this project because Neon is external. No isolated Neon branch or real restore drill was available through the current connections.

### P2 — Help Center did not expose several registered public commands

The Help Center omitted the collection-milestone reward command, timezone selector, quick-start guide, community pulse survey and server connectivity check. Community memory/knowledge controls were also not discoverable from the main Help Center.

**Recommendation:** add those commands and a Community Assistant & Privacy section, then add a regression test that prevents the omissions from returning.  
**Status:** implemented on the audit branch; awaiting CI.

### P2 — Historical audit documents need a current companion

docs/AUDIT.md, docs/ARCHITECTURE.md and docs/AI_ARCHITECTURE_REVIEW.md describe earlier commits and contain findings that have since changed. The AI review in particular predates the current CommunityAI runtime integration. They are useful historical snapshots but should not be treated as current operational status.

**Recommendation:** maintain this dated audit as the current pre-release checklist and refresh it after major storage, AI or UI changes.

### P1 — Main branch is not protected

The GitHub branch metadata reports main with protected=false. The branch-protection details endpoint was not accessible through this connection, and no repository ruleset was verified.

**Impact:** a direct push or accidental force update could bypass pull-request review and CI gates.  
**Recommendation:** configure a ruleset for main that requires pull requests and successful ASTRIX CI / ASTRIX tests checks, blocks force pushes and branch deletion, and keeps an emergency administrator bypass only if needed. For a solo-maintainer project, required status checks are still valuable even if review count is zero.  
**Status:** still open. `main` remains unprotected and no ruleset is configured. The available GitHub connection has no branch-protection mutation operation; this must be enabled in repository Settings.

### P2 — Versioning workflow exists, but no GitHub Release has been published

PR #217 added `VERSION` (`0.1.0-alpha.1`), `docs/RELEASING.md`, and a tag-verified GitHub Actions workflow that creates a GitHub Release when a matching version tag is pushed. The Releases endpoint still returns no published releases and no version tag has been created.

**Recommendation:** after the remaining release gates are satisfied, push `v0.1.0-alpha.1` to create a prerelease. Do not publish a stable release yet.

### P2 — Cross-replica concurrency needs a real Neon integration/load test

PR #218 implements per-player transaction advisory locks and optimistic stale-write handling. Disjoint top-level player fields can merge; overlapping edits raise a save conflict rather than silently overwriting a newer value. The code commits to Neon before refreshing the local JSON cache. Unit tests cover disjoint merges and overlapping conflicts, and all CI checks pass.

**Recommendation:** keep exactly one active replica per bot token until a real isolated Neon concurrency test and Discord duplicate-session test are completed. The existing `admin_instance` diagnostic helps identify duplicate processes.  
**Status:** implementation merged and deployed; production remains at one replica. No real multi-replica load test was run.

### P2 — Branch inventory needs maintenance

The first two branch listing pages returned 200 branches. In the same sample, at least 155 branch heads exactly matched the head SHA of a merged PR. This is not a runtime defect, but it makes active work harder to distinguish from historical branches.

**Recommendation:** after confirming all merged work is present on main, archive/delete only branches whose PRs are merged or whose commits are already contained in main. Keep active feature branches and any branch containing unmerged work.  
**Status:** no branches were deleted. The available GitHub connection exposes branch creation/ref updates but no branch-delete operation; candidates were identified but not removed.

## Help Center additions in this pass

- a guide in Start & Daily.
- a collection in Collection.
- a pulse and a servercheck in Events & Community.
- a timezone in Interactive & Accessibility.
- A Community Assistant & Privacy category with discoverability for a community, a community memory, a community knowledge, a community setup, and a community roles.

## Not claimed / not verified

- No live Discord button/menu interaction test was performed after the latest deploy.
- No live Neon isolated restore drill or controlled production test-account write/read/restore was performed.
- No concurrent multi-replica load test was run; production remains at one replica.
- Railway app-volume backup listing is empty. A manual Railway volume backup was unavailable because the connected workspace is not on the Pro plan; nothing was backed up or changed by that attempt.
- Artwork files were not bulk downloaded or visually inspected one by one, and no image was changed.
- No branch was deleted and no GitHub Release/tag was published.
- No player data was intentionally modified or deleted.

## Release gate

Before inviting real users: enable main branch protection; complete a real Neon restore drill using an isolated copy; establish an external artwork CDN/object-storage pipeline and visually validate optimized derivatives; test the full Help Center and core flows in Discord; and run an isolated concurrency/load test. Keep production at one replica until the concurrency gate passes. Publish the prerelease only after these gates are addressed.
