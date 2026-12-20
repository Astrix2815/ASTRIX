# ASTRIX Global Localization Audit — 2026-12-20

## Repository baseline

- Repository: `Astrix2815/ASTRIX`
- Default branch: `main`
- Current repository HEAD at this refresh: `5a1372755c2f8edd9f04336cb2a4745638adbff5` (`main`).
- Audit branch: `audit/global-localization-remediation-20261220` (historical; PR merged).
- Audit PR: #433 merged on 2026-12-20 at `2c78d90029e679537ca597cbd19b99460db5e58c`.
- This document began as a branch audit; original baseline and pre-merge findings below are historical unless explicitly refreshed.

## Locale policy

Active player-facing locales for this release: `en`, `vi`, `ja`, `zh-CN`, `hi`, `ko`.

`es`, `fr`, and `de` remain recognized in legacy metadata for compatibility and future work. They are not selectable, must not receive new translations in this audit, and must not be included in active locale parity gates.

## Confirmed architecture risks

- `museum/i18n.py::ui_text()` is phrase-registry based and returns the original source string when no registered phrase/template matches. Missing translations therefore fail open to English.
- `language_text()` uses a separate `TEXT` registry and falls back to the English entry/key when a key is missing.
- `localize_embed()`, `localize_modal()`, and `localize_view()` operate on existing Discord content; they cannot guarantee that newly authored strings or arbitrary dynamic concatenations are translated.
- `museum/language_policy.py` already limits selectable UI locales to the six active languages. The new `FUTURE_LANGUAGE_CODES` constant makes the exclusion explicit.
- `tests/test_i18n.py` contains broad UI checks, but the cross-command timezone/community/report matrix previously iterated over every key in `i18n.LANGUAGES`, thereby treating future locales as active. This matrix is now restricted to the six active locales.

## Source areas requiring full audit

- Core translation: `museum/i18n.py`, `museum/language_policy.py`, `museum/extra_ui_i18n.py`.
- Command/help metadata: `museum/help_i18n.py`, `museum/build_i18n.py`, `museum/extra_cog.py`, `museum/cog.py`.
- Player views and controls: Profile, Index/Codex, Unlock, Museum, Inventory, Team/Synergy, Build/Armament, Geode/Crack, Shop/Summon, Quest/Achievement, Expedition/Rewards, Leaderboard.
- Arcade: `museum/arcade_i18n.py`, `museum/activities.py`, `museum/arcade_discord.py`, plus generated prompts, hints, answer feedback, status, errors, Resume and checkpoint recovery.
- Artwork/rendering: `museum/stitch_renderers.py`, `museum/stitch_ui.py`, `museum/extra_ui_i18n.py`; audit text painted into banners independently of Discord embeds/components.
- Discord controls: buttons, select options and descriptions, modal titles/labels/placeholders, disabled states, permission/storage errors, notifications and announcement copy.

## PR and branch triage — refreshed 2026-12-20

- #433 — merged; this is the six-locale localization audit foundation in the current main baseline.
- #234 — still open as Draft. It adds Spanish/French/German UI translations; keep it isolated from the active six-locale release until the user explicitly approves expanding supported locales.
- #377, #392, #267, #265, #306, #237, #290, #296, #328, #256, #255 and #219 — all closed without merge on 2026-12-20. They are historical workstreams, not open PRs. Their branches must not be merged wholesale; inspect individual commits against current main only if a concrete missing feature is identified.
- #239 — merged (Help Center / six-locale localization baseline).
- #360 — merged (Summon, pity and Stitch/banner localization baseline).
- #288 — merged (WebP optimization pipeline); runtime derivative delivery is still a separate unfinished task.
- #445 — current Museum desktop/phone UI parity PR; all three required checks are green on its latest head, but one approving review is still required.
- #446 — current documentation-only localization status refresh; checks must be green on its latest head and one approving review is still required.
- #447 — current Field Guide correction: Museum is Curios-only, with six-locale player-facing scope; CI is running on its latest head.

Do not delete historical branches automatically. Some closed branches are hundreds of commits behind or based on obsolete stacks; branch cleanup requires checking unique commits and confirming that no still-needed work exists.

## Remaining audit gates

1. Inventory every player-facing source string and record file/line/callsite plus active locale coverage.
2. Introduce stable translation IDs for new UI copy without breaking existing phrase compatibility.
3. Add placeholder parity checks and dynamic-template tests.
4. Add AST/static checks for direct UI literals and calls that bypass localization; classify canonical game data, user-generated text and proper names as intentional exclusions.
5. Exercise Discord embeds, Components V2, buttons, select labels/descriptions, modals, errors and callbacks in all six active locales.
6. Exercise every banner renderer in PC and saved Phone Mode, checking clipping/overflow with longer translations and non-Latin glyphs.
7. Run focused tests, full ASTRIX CI and performance benchmarks; only then request review and consider merge.

## Current change set (refreshed 2026-12-20)

PR #433 is merged. GitHub reports 34 changed files (10,519 additions and 1,050 deletions) in the merged pull request. The original audit branch was a broad remediation change set, not a small guardrail-only change.

Recent remediation commits on this branch:
- Add saved-locale handling to inventory/team/build/phone/community and command error paths.
- Add six-locale copy for inventory, team, Build Archive and Index UI.
- Preserve `Mythic Chosen` as a canonical title rather than translating part of the proper name.
- Extend the static scanner to include visible text fields and a defensive AST pass for decorated components and embed metadata.
- Normalize Hindi/Chinese/Korean dynamic Arcade count and diagnostic labels.
- Add regression assertions for PhoneTextPager, saved locale routing and component copy.

## Latest observed validation

A historical pre-remediation CI run ran 1,627 unit tests and failed with 37 failures. Those results are not the current main-branch status. The latest observed main CI run (#4148, head `5a1372755c2f8edd9f04336cb2a4745638adbff5`) completed successfully on 2026-12-20; the latest performance benchmark run for that head also succeeded. This confirms the current required CI gates, not complete manual runtime parity in every locale. The historical failure groups included:
- Inventory category wording and wallet/state dynamic templates.
- The canonical `Mythic Chosen` title in UI and Build banner text.
- Static scanner coverage for visible component text, footer/author metadata and command/option metadata.
- Hindi/Chinese/Korean Arcade dynamic count and phase diagnostic formatting.
- Hindi rasterized Index banner heading.

The historical performance benchmark passed on that earlier head. The newer main-branch success above supersedes the old 'no workflow run' status, but manual locale-by-locale Discord UI checks remain outstanding.

## Remaining release gates

1. Re-run the complete 1,627+ test suite on the current HEAD and fix every product defect and valid regression assertion failure.
2. Re-run the localization scanner; classify intentional canonical identifiers/data separately and remediate every player-facing finding.
3. Verify all six locales in runtime-generated Discord embeds, Components V2, buttons, selects, modals, error paths and callbacks.
4. Render and inspect all PC and saved Phone Mode banners, especially Hindi glyph coverage, clipping and long translated text.
5. Run full ASTRIX CI and Performance Benchmarks on the exact final HEAD.
6. Update this report with the final audit findings and evidence, then request review. Merge and production deployment remain separate release decisions.

PR #433 is merged and its code is included in the current main baseline. This audit is still not a declaration that every locale is fully verified in Discord; keep the remaining runtime and visual gates open. The latest Railway deployment observed for main was successful, but this document does not authorize a new production deployment.
## Historical localization work and outstanding branch hygiene

- #239 (Help Center and six active locales) is already merged; do not duplicate its changes.
- #360 (Summon, pity and Stitch/banner localization for VI/JA/zh-CN/HI/KO) is already merged; use it as existing baseline.
- `fix/full-ui-localization-audit` still compares as 1 commit ahead / 30 behind `main`, while its related PR #360 is merged. Treat the remaining branch-only commit as untriaged; do not merge the stale branch wholesale.
- `fix/full-localization-audit` is 1 commit ahead / 30 behind `main`; inspect its single remaining commit before any selective reuse.
- `feature/astrix-full-upgrade-2026-12` is 29 commits ahead / 1,896 behind and touches core gameplay/UI plus `museum_saves.json`. It is not safe to merge wholesale; preserve it and cherry-pick only independently verified work if still needed.
- `feat/neon-postgres-player-storage` is 7 ahead / 567 behind. The storage migration remains a separate release gate; do not merge without reconciling schema, save compatibility, backup/restore and concurrency work against current `main`.
- PR #288 (artwork WebP optimization pipeline) is merged. It currently produces review artifacts and a manifest; the bot's runtime artwork resolver has not been migrated to consume those derivatives. Do not claim runtime storage or bandwidth savings until that migration and artifact delivery path are implemented and verified.
- `chore/release-process-main-2026-12-16` is 297 commits behind with no unique commits ahead; treat as stale and do not merge.
- `website/hardening-accessibility` is 41 ahead / 5 behind. It is a separate website workstream; retain it for dedicated rebase, CI and deployment review rather than mixing it into bot localization.

These are compare results against `main` at the audit baseline, not proof that every feature is production-ready. No branch was deleted, force-pushed, merged or deployed during this audit.
## Concrete hardcoded-copy candidates confirmed on the baseline

These are audit candidates, not yet all proven user-visible in every invocation path; each needs call-chain and locale-context review before editing:

- `museum/cog.py:2207-2208` — cooldown embed title and description authored directly in English.
- `museum/cog.py:4208-4211` — redeem-success title, description and Rewards field name authored directly in English before `_send_localized()`; the current phrase registry must be checked for complete coverage.
- `museum/cog.py:4711-4712` — leaderboard title and description authored directly in English.
- `museum/extra_cog.py:414-?` — Field Guide embed copy and PhoneTextPager copy authored as complete English paragraphs/rows; `_send()` routes through `_send_localized()`, but each full phrase needs a registered translation.
- `museum/activities.py:3664-3670` — progression-sync context, loading and Manage Roles permission responses sent directly with `ctx.send()` before the language is loaded.
- `museum/activities.py:3794-3839` — owner/server/role-management denial and recovery responses contain direct English sends.
- `museum/activities.py:4664-4673` and `4730-4736` — owner-only and unavailable telemetry diagnostics contain direct English sends.
- `museum/activities.py:5299-5322` — empty leaderboard states are direct English fallback strings.
- `museum/stitch_renderers.py:919, 1444, 1751, 1845-1893, 2027, 2228, 3050` — renderer fallback labels/default headings need review for localization versus intentional canonical names/data.

Command metadata is a separate surface: hybrid command `description=` literals in `museum/cog.py` and `museum/activities.py` must be audited independently from runtime embed localization.

---

## Latest remediation update — 2026-12-20

- Latest code HEAD at the time this addendum was written: `a55996a0574201df43f687a09feea682fcb7fa6f`; the subsequent report/PR metadata updates are separate documentation commits.
- PR #433 remains Draft/Open, targeting `main`; no merge or production deployment has been performed.
- The latest completed CI run available for this branch was on predecessor HEAD `46f807eb8e9d8aff07e127309fb8647eb8a80782`: 1,637 unit tests ran and exactly two assertions failed. Both failures were the untranslated `Automation` label in zh-CN and Hindi. The two locale entries have since been added on the current HEAD; this fix has not yet been validated by a new CI run.
- The predecessor run passed Python compilation, catalog integrity enforcement, localization audit generation and the artwork checks reached by the unit-test suite. Performance Benchmarks passed on that predecessor HEAD only; do not treat it as proof for the current HEAD.
- Fixed the Special Bond phrase override in all five non-English active locales and the Japanese Community Pulse guild-name template collision.
- The AST scanner now checks dynamic templates against the merged phrase registries rather than treating every f-string as missing in every locale. The leaderboard regression now checks for a Discord mention embedded in the rendered row.
- Fixed the duplicate assignment that overwrote the localized Astral Shards name during Crack result generation.
- Geode balance now uses a 60% base full-item unlock chance for each stone and purchase prices of 1,000,000 / 3,000,000 / 5,000,000 Coins for Rough / Astral / Primordial. Luck Charm can still apply its existing bonus. Added focused economy tests and six-locale rate-description coverage.
- The initial Museum banner payload is now built with `asyncio.to_thread` before constructing the Components V2 view, including the command and Museum hub navigation entry paths.
- The latest commits were written to the PR branch, but the GitHub Actions connector has not returned a workflow run for the exact current HEAD. Therefore the current changes remain unverified by full CI and Performance Benchmarks.

### Current release gates

1. Trigger and pass the full CI suite on exact HEAD `a55996a0574201df43f687a09feea682fcb7fa6f` (or a newer commit).
2. Confirm the new Geode balance and locale regression tests pass, along with the complete suite.
3. Regenerate and review the localization audit artifact; verify no remaining player-facing findings are incorrectly classified.
4. Run Performance Benchmarks on the same final HEAD.
5. Inspect PC and Phone Museum output and actual Curio/Geode artwork on a deployed preview before merge.
6. Refresh this report with exact run IDs and results before changing the PR from Draft.

Until all gates pass, keep PR #433 Draft and do not merge or deploy.

## Final validation update — 2026-12-20

Validated code HEAD: `48b69d07701cecac1d6063dfc3e8700910ea001f`.

- ASTRIX CI run #4104 (`50577175207`): **success**.
  - `python -m compileall`: passed.
  - Catalog integrity enforcement: passed.
  - UI localization audit generation: passed; artifact reported **0 findings** across the six active locales (EN, VI, JA, zh-CN, HI, KO).
  - Full unit suite: **1,640 tests passed**, zero failures/errors.
  - Multilingual repository retrieval evaluation: passed.
  - Offline community benchmark: passed.
- Performance Benchmarks run #4149 (`50577175185`): **success**, including player-save and Pillow artwork-renderer benchmarks.
- Catalog artifact: 463 entries across HSR, GI, WUWA, ZZZ and AE; `integrity_issues=[]`.
- The catalog audit command intentionally uses `--skip-artwork` because the checkout is sparse. Artwork was nevertheless checked by passing tests: all 30 CUR-### WebP files and all three Geode WebP files are present and decodable, and the PC/Phone Museum renderer tests exercised real Curio artwork.
- The first post-balance CI run exposed 49 failures and two Museum constructor errors. These were corrected: Community AI/retrieval tests now read live Geode values from `GEODE_STONES`, localized comparisons assert the numeric 60% rate without requiring English wording, and `SectionedMuseumView` accepts its pre-rendered `initial_payload`. The final run above is green after these fixes.
- The final code HEAD was 219 commits ahead of `main`, zero commits behind, with no merge conflict reported. PR #433 remains Draft/Open and unmerged. No production deployment has been performed.

The audit/PR metadata update following this validation is documentation-only. If code changes are made after this point, rerun CI and Performance Benchmarks before release.

## Crack localization closure and final rerun — 2026-12-20

Validated code HEAD: `ebce5db34eefeea6cd04d108ebe95312ace25917`.

- Fixed a remaining Crack result bug: `_crack_cmd_locked` localized the Astral Shards reward name, then overwrote it with the English config name. The duplicate assignment is removed.
- Added a regression test that verifies the localized shard label is retained through the Crack handler.
- Final ASTRIX CI run #4109 (`50578180490`): **success** — `1,641 tests passed`, zero failures/errors; compile, catalog integrity, localization audit generation, multilingual retrieval and community benchmark all passed.
- Final Performance Benchmarks run #4154 (`50578180538`): **success** — save and Pillow renderer benchmarks passed.
- Crack price/rate test expectations now read from the authoritative `GEODE_STONES` config; no stale 600 / 1,800 / 4,500 Coins or 25 / 45 / 75% expectations remain in the affected community tests.
- No runtime code changes are pending on this validated code HEAD. PR #433 remains Draft/Open and unmerged; production was not deployed.


## Production deployment and merge review — 2026-12-20

This section supersedes earlier statements in this report that said no production deployment had been performed.

- Runtime commit deployed to the ASTRIX Railway production service: `ebce5db34eefeea6cd04d108ebe95312ace25917`.
- Railway deployment `0174f8d2-7b70-4fef-91ab-35121dde91c9`: **SUCCESS**.
- Production environment status after deployment: ASTRIX Online, 1/1 replica running, 0 crashed replicas, 0 active warnings, 0 active critical notifications, 0 recent failed deployments, and no pending Railway work.
- Startup logs confirm Discord Gateway connected, 53 slash commands synchronized, Museum and Community extensions loaded, Neon PostgreSQL ready, and the persistent `/data` save file parsed successfully.
- Save reconciliation reported 3 archived source snapshots, 12 merged records and 108 local-preferred field conflicts. The original snapshots remain in the conflict archive. This is not evidence of data loss, but a separate isolated Neon restore drill is still required before claiming disaster-recovery verification.
- ASTRIX CI on current PR HEAD `4f5a0b3696b529ae3d966756ab4cb587ab33eccd`: run #4116 (`50578586173`) **success**. The tests job and community benchmark job both completed successfully.
- Performance Benchmarks on the same PR HEAD: run #4161 (`50578586203`) **success**, including player-save and Pillow renderer benchmarks.
- The validated runtime-code HEAD remains `ebce5db34eefeea6cd04d108ebe95312ace25917`; the subsequent PR-head change is documentation-only.
- Source and renderer tests cover Museum PC/Phone artwork and Components V2 structure. A complete live Discord acceptance pass for button/menu/modal behavior, all six locales, and visual comparison against the final Stitch UI specification has not been recorded; do not claim this was completed.
- The localization audit's zero findings is a result of the configured static scanner over its supported call patterns, not a formal proof that every possible dynamically generated UI path is translated.
- Current ASTRIX runtime remains on one Railway replica. No multi-replica concurrency/load test or isolated Neon backup/restore drill is claimed.
- PR #433 is still Draft/Open at this report update. The GitHub repository rulesets endpoint returned an empty list; the branch-protection endpoint was not accessible to this connection, so branch protection could not be independently verified.

### Merge decision

The code change set passed the latest full CI and performance workflows, has no unresolved PR review threads, and the matching runtime commit is live and healthy on Railway. It is suitable to merge as the consolidated six-locale/Museum/Crack remediation. The live Discord visual acceptance and Neon restore drill remain follow-up operational checks, not test results to imply as passed. Older overlapping PRs must be reviewed individually; do not merge stale/conflicting branches wholesale.

## Operational status refresh — 2026-12-20 08:00 UTC

This section is the current operational snapshot and supersedes older branch/PR/deployment statements in the historical addenda above.

- PR #433 is merged; its merge commit is `2c78d90029e679537ca597cbd19b99460db5e58c`.
- Current `main` is `5a1372755c2f8edd9f04336cb2a4745638adbff5`. Its required CI and benchmark checks are green.
- Railway production deployment `b427543f-4c6a-4484-bbae-12d0c26038a1` is `SUCCESS` on that same `5a13727` commit.
- Six locales remain active in production: EN, VI, JA, zh-CN, HI and KO. The stale PR #234 was closed after its safe translation changes were ported to current `main` in PR #449, which adds ES/FR/DE coverage for the current Stitch UI without importing stale Museum wording.
- PR #445 (Museum desktop/phone parity) remains open. Its latest head `a2a9d039998f817ff0d0fc6436516eb57bd5fadc` shortens localized Curio count chips and tests the visible prefix of intentionally ellipsized phone subtitles. Performance Benchmarks passed; the latest full CI run is still running after an earlier run exposed three brittle assertions about clipped display text. Do not merge until the new CI run passes and one approval is recorded.
- PR #446 is this documentation-only status refresh. Its latest head `b3a801017bec3a5e8a0be7ded8b28ad821568dce` passed ASTRIX CI and performance benchmarks; one approving review is still required.
- PR #447 corrects stale Field Guide copy that incorrectly described the Museum as containing Armaments. It localizes Curio-only guidance across VI, JA, zh-CN, HI and KO and adds regression coverage. All three required checks passed on its latest head.
- PR #448 raises the default Cloudflare Workers AI fallback cap from 10 to 25 calls per UTC day while preserving the free-only provider chain. Its `tests`, `community-benchmark` and `benchmarks` checks all passed; one approving review is still required.
- PR #449 ports the nine-language Stitch localization onto current `main`; both ASTRIX CI and Performance Benchmarks passed. PR #450 adds privacy-safe Groq/Cloudflare provider success heartbeats; both checks passed. PR #451 adds an assertion for the existing per-player PostgreSQL advisory lock; both checks passed. PRs #447 and #448 also have all required checks green. None of these PRs has an approving review yet.
- Live Discord acceptance is still outstanding: verify PC and saved Phone Mode, all six production locales (and ES/FR/DE once #449 is released), component callbacks, buttons, selects, modals, and real Curio/Geode artwork.
- Neon snapshot recovery: the only manual snapshot remains dated 2026-12-16; no automatic schedule is available on the current free plan and the manual snapshot limit was reached. A fresh isolated branch `astrix-backup-restore-drill-2026-12-20` (`br-blue-king-bj2qd8bz`) was created from the current production branch. Inside it, a new empty database `astrix_restore_drill` was created and the private GitHub `museum_saves.json` backup was restored from scratch. SQL JSONB equality verified 12/12 records and payloads, 0 mismatches. Production was not modified. This validates a clean logical restore of the player-save table, but does not recover a lost Neon project or test the separate conflict archive.
- Groq → Cloudflare Workers AI → Offline Assistant code and fallback tests are present. Railway variable names exist, but secret values are not readable through this connection. The checked logs contain no provider-specific success events (successful calls are not currently logged), so they cannot prove which provider served recent requests. Live provider connectivity remains unverified; use an owner-visible aggregate provider metrics check or a safe live test before claiming it is verified.
- Runtime WebP derivative delivery is not complete: PR #288's pipeline still creates seven-day review artifacts only, and `find_local_artwork` does not consume a derivative manifest. Railway has a 500 MB volume, and the Neon project region `aws-eu-west-2` does not support Neon Object Storage. No R2 bucket/credentials or other durable CDN destination is configured; do not point runtime paths at an expiring artifact or copy the ~1.6 GB corpus into `/data`.
- Distributed locking is already implemented in `museum/storage.py` using transaction-scoped `pg_advisory_xact_lock` and row-level `FOR UPDATE`. PR #451 makes the per-player lock namespace/key a CI regression assertion. A live multi-replica deployment/load test is still outstanding; keep production at one replica until that is completed.
- `museum/storage.py` already uses PostgreSQL transaction-scoped advisory locks (`pg_advisory_xact_lock`) plus `SELECT ... FOR UPDATE` on player rows, and `tests/test_postgres_storage.py` contains cross-replica merge/conflict regression tests. The distributed-lock mechanism is therefore present in code. Keep Railway at one replica until a real multi-replica deployment/load test validates lock behavior under live Discord command concurrency.

These are explicit remaining release/operations gates, not completed work. Do not infer their completion from unit tests or a healthy Railway deployment.
