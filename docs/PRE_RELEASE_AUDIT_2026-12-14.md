# ASTRIX pre-release audit — 2026-12-14

**Repository:** Astrix2815/ASTRIX  
**Audited baseline:** 12b4a99debc28abee84a0052ab267c209e7547c1 (after merging PR #215)  
**Method:** GitHub repository metadata, complete recursive tree (1,561 entries), current source/config/docs, tests, open PRs, branches, Actions runs, and the separate player-data repository. This is a source/repository audit, not a live production penetration test.

## Executive summary

ASTRIX has a substantial feature and test base. The latest mainline includes Neon PostgreSQL player persistence, private GitHub backup, conflict archival, a multilingual offline-first community assistant with an optional configured provider, answer-quality feedback, and a large Discord-native museum UI.

PR #215, **Verify private GitHub save backups with SHA-256 readback**, was reviewed and merged after its three checks (unit tests, community benchmark, and ASTRIX CI) passed. A backup write is now read back and compared by canonical SHA-256 before the operation is reported as verified.

## Verified strengths

- The source repository is public; the separate chillchill1825-png/astrix-player-data repository is private.
- The private data repository contains the runtime save file; the public source tree's museum_save.json is only a 128-byte global-event metadata file, not the player-save database.
- museum/storage.py keeps local JSON recovery, optional private GitHub backup, and Neon PostgreSQL persistence separate. It uses advisory transaction locking for database writes and archives divergent snapshots before conflict reconciliation.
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
**Status:** identified, not changed in this pass because the correct quality/resolution trade-off needs visual validation and a binary asset migration.

### P1 — Production storage and deployment still need a live verification

GitHub source inspection cannot prove that Railway has the correct DATABASE_URL, persistent-volume mount, private-backup credentials, or that the active deployment is connected to the intended Neon database.

**Recommendation:** run an owner-only production verification that reports backend readiness, player-record count, last verified backup time/checksum, and migration/conflict state without exposing player IDs, names, balances, connection strings or tokens. Then test a controlled write/read/restore using a disposable test account.  
**Status:** Owner Health now reports whether Neon is configured/ready, which backend is active, the initialization error type, and metadata from the latest private-backup write verified by the current process (status, record count, checksum prefix, commit and timestamp; these in-memory diagnostics reset on restart). README and .env.example now document DATABASE_URL and the persistent-volume paths. Live Railway/Neon settings and a production round-trip were not inspected in this audit.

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
**Status:** identified; not changed because this connection supports reading branch metadata but not writing branch-protection settings.

### P2 — No formal GitHub release has been published

The Releases endpoint currently returns no published releases.

**Recommendation:** after the production release gates are satisfied, create a versioned release and changelog so deployments and bug reports can be tied to a known build. Do not tag the current state as production-ready yet.

### P2 — Same-player writes are not distributed across bot replicas

The save layer serializes PostgreSQL transactions and merges changes at the top-level record boundary. However, player locks are process-local. Two live replicas can concurrently load the same player's snapshot and then write competing updates to that same player record; the later write can replace overlapping fields from the earlier one.

**Impact:** running multiple replicas with the same token can both duplicate Discord responses and risk same-player last-write-wins updates.  
**Recommendation:** keep exactly one active replica per bot token until a shared per-player lock or optimistic row-version / conflict-merge strategy is implemented and load-tested. The existing admin_instance diagnostic helps identify duplicate processes.  
**Status:** documented as a release constraint; distributed same-player concurrency is not implemented in this pass.

### P2 — Branch inventory needs maintenance

The repository exposes at least 100 branches in the first listing page, many named as completed feature/fix work. This is not a runtime defect, but it makes active work harder to distinguish from historical branches.

**Recommendation:** after confirming all merged work is present on main, archive/delete only branches whose PRs are merged or whose commits are already contained in main. Keep active feature branches and any branch containing unmerged work.  
**Status:** no branches were deleted in this audit.

## Help Center additions in this pass

- a guide in Start & Daily.
- a collection in Collection.
- a pulse and a servercheck in Events & Community.
- a timezone in Interactive & Accessibility.
- A Community Assistant & Privacy category with discoverability for a community, a community memory, a community knowledge, a community setup, and a community roles.

## Not claimed / not verified

- No live Discord Gateway session or real user interaction test was performed.
- No live Railway environment variables, service settings, volume size, deployment logs or deployment status were read.
- No live Neon query, restore drill, concurrent multi-replica load test or disaster-recovery test was run.
- Artwork files were not bulk downloaded or visually inspected one by one.
- No branch cleanup, destructive data operation, or production deployment was performed.

## Release gate

Before inviting real users: verify Railway + Neon + private backup in production; complete a restore drill; optimize the oversized artwork library with visual checks; test the full Help Center and core flows in Discord; and run a staged concurrency/load test appropriate to the actual hosting plan.
