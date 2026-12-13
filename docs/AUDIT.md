# ASTRIX audit

Scope: static, read-only review of `main` at `0535942`, plus the benchmark runs in PR `perf-benchmarks`.
**Not done:** a line-by-line review of each open PR diff (the `gh` token in this session was invalid, so PRs could not be read or commented on), a scan of git history for secrets (the clone is shallow, depth 1), and any live Discord run (no `discord.py` in this environment). Those items are listed under "Unverified".

## Findings

| ID | Severity | Module | Finding | Reproduction / evidence | Root cause | Status |
|---|---|---|---|---|---|---|
| AUD-01 | Medium | `museum_saves.json`, `storage.py` | Player save (Discord user IDs, progress) is tracked in git and auto-committed. Exposure depends on whether the repo is public, which this audit could not determine. | `git ls-files` lists `museum_saves.json` (116,813 bytes, 3 numeric player keys in the snapshot). `.gitignore` does not exclude it. | Backup design uses the code repo as the data store. | Open. Task B was asked to write the proposal (private backup repo / separate branch). |
| AUD-02 | Low | `views.py:376-398` | `_fetch_remote_bytes` reads the whole response (`resp.read()`) with no size cap and uses blocking `urlopen`. A very large or slow image URL costs memory and a worker thread for up to 4 s. | Code read. `image_url` values come from catalog data, not directly from Discord users, which limits exposure. | No `Content-Length` / max-bytes check. | Open. |
| AUD-03 | Low | all 9 `View` classes | Views use a 4 h timeout (`timeout=14400`) and none defines `on_timeout`, so components stay visible but dead after expiry ("interaction failed"). | `grep -c on_timeout museum/views.py` -> 0; 9 `discord.ui.View` subclasses. | No disable-on-timeout handler. | Open. Task F covers profile and hub only. |
| AUD-04 | Low | config / docs | Owner id is read from both `OWNER_ID` and `BOT_OWNER_ID`; `.env.example` lists only `OWNER_ID` and omits `BOT_OWNER_ID`, `GITHUB_RAW_BASE`, `GITHUB_SYNC_DEBOUNCE`, `astrix_save`. | `grep getenv` over `bot.py museum/*.py`. | Variables added without updating the example. | Open. |
| AUD-05 | Info | `catalog.py`, `abilities.py` | Catalog data is built from `raw.githubusercontent.com/chillchill1825-png/ASTRIX/<branch>`. Whoever can push to that branch controls that data at runtime. | URL construction at `catalog.py:2257,2278`, `abilities.py:722`. What exactly is fetched and whether it is validated was **not** checked. | Remote data source. | Open, needs a follow-up read. |
| AUD-06 | Info | benchmarks | 20 concurrent saves on a 1,000-player file take about 2.8 s in total, because each reloads and merges a 1.7 MB file under one save lock. | `bench_storage.py`, table below. Saves run in a worker thread, so this does not block the loop by itself; loop lag under load was **not measured** (needs discord.py). | Whole-file JSON merge per save. | Open, acceptable at current size. |

## Checked and found fine

| Check | Evidence |
|---|---|
| Admin commands are owner-only | A script over `museum/cog.py`: 11 `@commands.command(name="admin_*")`, 0 without `@commands.is_owner()` on the next line. |
| Owner panel buttons are owner-only | `bot.py` `OwnerSecretView`: 7 buttons, 7 `_is_bot_owner(interaction.user)` checks. `a owner` is `dm_only` and returns silently for non-owners. `a reload` and `a sync` check `_is_bot_owner`. |
| Command-shortcut editing needs permission | `cog.py` ~1903: requires Manage Server or bot owner. |
| No secrets in the working tree | Regex scan for GitHub/Slack/OpenAI-style keys and Discord-token shape over `*.py *.yml *.md *.json`: no hits. `.env.example` holds placeholders only; `.env` and `.env.*` are git-ignored. |
| GitHub token handling | Used only in `Authorization` headers (`storage.py:143,197`). Error prints show response text or the exception message, not headers. The Discord token is never printed (only its source). |
| User input in file paths | The `os.path.join` calls found build paths from directory walks and catalog keys, not from raw command arguments. Not exhaustively traced. |
| Error handling | `on_command_error` (`bot.py:1256`) answers cooldowns, missing/invalid arguments and missing permissions, logs everything else with traceback, and shows exception detail only to the owner. `CheckFailure` is silent by design (non-owner running an admin command gets no reply). |

## Benchmarks (this session, Pillow 13.0 / Python 3.13, no GitHub env)

Command: `PYTHONPATH=. python3 tools/bench/bench_render.py --runs 50` (no art on disk resolved, so this measures layout and compositing only; real art adds decode/resize time, cached after first use).

| Renderer | mean ms | p50 ms | p95 ms |
|---|---|---|---|
| index | 28.0 | 26.8 | 39.0 |
| detail | 27.6 | 25.7 | 37.0 |
| unlock | 39.1 | 35.8 | 53.3 |
| museum | 30.7 | 28.6 | 41.4 |
| team | 29.4 | 27.0 | 38.4 |
| profile (overview) | 37.7 | 35.3 | 63.4 |
| profile (team / resources / progression) | 22.9 / 29.1 / 28.8 | 22.4 / 27.3 / 27.4 | 27.1 / 40.5 / 40.0 |

Process max-RSS stayed at about 34-38 MB across all renderers; Python-level peak under 0.3 MB (tracemalloc cannot see Pillow's buffers, so RSS is the honest figure).

Command: `PYTHONPATH=. python3 tools/bench/bench_storage.py`

| Players | file | load mean | save mean | 20 concurrent saves (mean of 5) |
|---|---|---|---|---|
| 1 | 2 KB | 0.1 ms | 0.7 ms | 2 ms (1 save) |
| 100 | 176 KB | 4.2 ms | 7.7 ms | 300 ms |
| 1,000 | 1,763 KB | 66.5 ms | 68.8 ms | 2,843 ms |

Not measured: command wall time and event-loop lag with 1/5/20 users (`bench_commands.py`), the same-player concurrency test, and a before/after comparison against pre-#15 / #27 `main`. All need `discord.py`, which could not be installed here; the scripts and `tests/test_concurrency_locks.py` are written but have **not been run**.

## Unverified / blocked

- Diffs of the open PRs were not read; no PR comments were posted.
- Git history was not scanned for secrets (shallow clone).
- Whether the GitHub repo is public.
- `extra_cog.py` was not reviewed.
- Every button/modal response path (success, error, timeout) was not walked through; only `on_command_error` and the view timeout setup were checked.
- Remote catalog data handling (AUD-05).
