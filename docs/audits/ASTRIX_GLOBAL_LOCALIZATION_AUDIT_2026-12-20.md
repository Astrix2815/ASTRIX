# ASTRIX Global Localization Audit — 2026-12-20

## Repository baseline

- Repository: `Astrix2815/ASTRIX`
- Default branch: `main`
- Baseline commit: `ccce6748ef11e75ad6d33ab7264992f1ff036257`
- Audit branch: `audit/global-localization-remediation-20261220`
- Audit PR: #433 (draft; intentionally not mergeable/release-ready)
- The audit branch is based directly on the current `main`, with no behind commits.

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

## Open PRs requiring scope-aware triage

- #433 — this audit foundation; draft, not complete.
- #234 — adds Spanish/French/German Stitch UI translations and expands tests to all nine languages. Keep isolated from this release; do not merge as part of the six-locale audit.
- #377 — Arcade answer-first and nine-language coverage; its locale scope includes the three future locales. Review/rebase only after separating six-locale release work from future locale work.
- #392 — semantic answer validation for Cipher/Raid and all locales; stacked on the Arcade semantic-answer branch. Do not merge this stack as part of localization until its locale scope and full CI are independently verified.
- #267 — synchronization into the Stitch UI branch. Explicitly out of scope for this audit; leave branch and PR untouched.
- #265 — Stitch UI rebuild; preserve its work and evaluate independently of localization.
- #306 — Museum upgrade UX; separate UI work, not part of this localization PR.
- #237 — Museum Build command separation; separate command-routing work.
- #290 — AI grounding/factual command verification; separate AI reliability work.
- #296 — Activities Hard/Impossible; separate gameplay balance work.
- #328 — owner-only command feedback; separate error-routing work.
- #256 and #255 — mini-game audit/operations and documentation proposal; separate review tracks.
- #219 — pre-release audit document refresh; verify against current production before relying on its historical deployment statements.

## Remaining audit gates

1. Inventory every player-facing source string and record file/line/callsite plus active locale coverage.
2. Introduce stable translation IDs for new UI copy without breaking existing phrase compatibility.
3. Add placeholder parity checks and dynamic-template tests.
4. Add AST/static checks for direct UI literals and calls that bypass localization; classify canonical game data, user-generated text and proper names as intentional exclusions.
5. Exercise Discord embeds, Components V2, buttons, select labels/descriptions, modals, errors and callbacks in all six active locales.
6. Exercise every banner renderer in PC and saved Phone Mode, checking clipping/overflow with longer translations and non-Latin glyphs.
7. Run focused tests, full ASTRIX CI and performance benchmarks; only then request review and consider merge.

## Current change set

- `museum/language_policy.py`: explicit `FUTURE_LANGUAGE_CODES = ("es", "fr", "de")` while retaining the six selectable locales.
- `tests/test_i18n.py`: active cross-command localization matrix now checks only the six active locales and asserts future locales remain excluded.

No production runtime behavior, gameplay, player data, artwork, website, Neon/Railway configuration or deployment was changed.