# ASTRIX architecture

Written from a read-only pass over `main` at commit `0535942` (Dec 2026). Facts below
were read from the code; anything not checked is marked **unverified**.

## Modules

| File | Role |
|---|---|
| `bot.py` | Entry point. Builds the `commands.Bot` subclass (owner check honours `OWNER_ID`), global `before_invoke` (defers slash commands), help menu, character lookup (`a hsr`, `a gi`, ...), owner-only `a owner` (DM) / `a reload` / `a sync`, `on_command_error`, a 24 h `tasks.loop`, `bot.run(token)`. |
| `museum/cog.py` (`MuseumGame`) | Economy and museum commands: pull, dig/claim, daily, quest, crack, shop, team, profile, index, unlock, vote, `admin_*`. Holds the per-player and global asyncio locks. |
| `museum/extra_cog.py` | Extra commands (**unverified in detail**). |
| `museum/views.py` | `discord.ui.View` classes (Pull, Museum, Shop, Index, Achievements, Team, UnlockedCollection, CuratorProfile, MuseumHub), modals, payload builders. Renders run in worker threads. |
| `museum/stitch_renderers.py`, `stitch_ui.py`, `ui_assets.py` | Pillow renderers for index / detail / unlock / museum / team / profile pages and the shared design tokens and fonts (`assets/fonts/`). |
| `museum/storage.py` (`SaveStorage`) | JSON save file, `.bak`, atomic write, merge-into-latest, debounced GitHub backup, `SaveCorruptError`. |
| `museum/catalog.py`, `abilities.py`, `config.py` | Character / item catalogs, ability data, tunables (pull costs, shard currency). `catalog.py` and `abilities.py` build `raw.githubusercontent.com` URLs for remote data. |
| `museum/economy.py`, `pity.py`, `runtime_config.py` | Pure helpers: streaks, expedition time, pity, runtime flags. |
| `tools/bench/` | Benchmarks (render, storage, commands). Not imported by the bot. |

## Data flow (a command)

1. Discord event -> `before_invoke` defers slash commands.
2. The command takes `cog._user_lock(uid)` (one `asyncio.Lock` per player; shared data such as events uses `_global_lock()`, always taken **before** a user lock).
3. `_load_saves()` -> `SaveStorage.load()` returns a `SaveDict` that remembers a snapshot.
4. The command mutates the player dict, then `await _save_data(data)`.
5. `SaveStorage.save()` takes its own save lock, runs `save_sync` in a thread: merge only the keys this caller changed into the newest file, write temp + atomic replace, keep `.bak`.
6. The serialized text is handed to the debounced GitHub sync task (`GITHUB_SYNC_DEBOUNCE`).
7. The reply is sent; banners are rendered with `asyncio.to_thread`.

## Save / backup flow

- Startup (`cog_load`): `pull_from_github()` restores the save. If the contents API returns empty `content` for a large file, it re-requests the raw bytes. A failed pull sets `last_pull_failed`, which blocks backup pushes so an empty local file cannot overwrite the remote copy.
- Reads: if the save is unreadable the `.bak` is tried; if both are unreadable but data existed, `SaveCorruptError` is raised and the bad file is kept as `.corrupt-<timestamp>` instead of starting empty.
- Writes: atomic local write, then queued GitHub push (`PUT contents`) using `Authorization: token <GITHUB_TOKEN>`.
- The file `museum_saves.json` is tracked in git and an automatic commit updates it.

## Rendering flow

`view._build_payload()` / `_build_tab_payload()` -> `asyncio.to_thread` -> `stitch_renderers.render_*` (Pillow, returns an image) -> `to_png_bytes` -> `discord.File` -> `edit`/`send`. Art comes from `images/<game>/...`; remote art (`image_url`) is fetched by `_fetch_remote_bytes` (4 s timeout, small caches). Banner sizes are a contract with the views: index 1200x770, unlock 1200x850, museum 1200x820, team 1200x850, profile and detail 1200x900.

## Environment variables

| Variable | Used for |
|---|---|
| `DISCORD_TOKEN` | Bot login (`bot.py`; the loader prints only the *source* of the token, not its value). |
| `OWNER_ID`, `BOT_OWNER_ID` | Bot owner for `is_owner` and owner-only commands. Both names are read; only `OWNER_ID` is in `.env.example`. |
| `GITHUB_TOKEN` (alias `astrix_save`), `GITHUB_REPO`, `GITHUB_BRANCH` | Save backup/restore. Optional. |
| `GITHUB_RAW_BASE` | Raw-download base for remote data/art. |
| `GITHUB_SYNC_DEBOUNCE` | Seconds to coalesce backup pushes. |
| `EVENT_CHANNEL_ID` | Channel for global events. |
| `PORT` | Port read in `bot.py` (default 10000). |

## Tests and CI

`PYTHONPATH=. python3 -m unittest discover -s tests`. CI (`ci.yml`, `tests.yml`) runs on Python 3.11 after `pip install -r requirements.txt`. Tests that import `museum.views`/`museum.cog` need `discord.py` and are skipped or fail on machines without it.
