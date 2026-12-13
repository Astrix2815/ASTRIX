# Render migration runbook

This runbook is intentionally manual. ASTRIX must remain on its current host until the new instance has been restored and verified. Do not attach the same writable save file to two live bot instances.

## Hosting requirements

ASTRIX is a continuously connected Discord Gateway bot, not a request-driven web app. Choose a Render service/plan that stays running continuously and supports a persistent disk. A sleeping web instance is not a safe production host for a Discord bot. Keep exactly one active bot process during cutover to avoid duplicate commands, scheduled events, and conflicting save writes.

The repository Dockerfile is the supported build path. It installs the Python dependencies and Unicode fonts and starts `python bot.py`. Render should build from the repository root with that Dockerfile.

## Persistent data

Mount a Render persistent disk at `/data` and set:

- `ASTRIX_DATA_DIR=/data`
- `PORT` is supplied by the platform; the app binds to `0.0.0.0`.
- `DISCORD_TOKEN` and `OWNER_ID` as secrets/configuration.
- Optional private GitHub save-backup variables only if the dedicated backup repository is confirmed private: `GITHUB_TOKEN_data`, `GITHUB_REPO_data`, and `GITHUB_BRANCH`.

Never put a player save, Discord token, or GitHub token in the source repository or build image. Never point the player-save sync variables at the public ASTRIX source repository.

## Safe cutover checklist

1. Keep Railway online and unchanged while preparing Render.
2. Verify a fresh independent copy of both `museum_saves.json` and `museum_saves.json.bak` from the mounted Railway `/data` directory. Preserve file permissions and UTF-8 bytes; do not edit player records during transfer.
3. Record file size, SHA-256 checksum, JSON validity, and top-level player-record count for the source copy. Store the backup outside the application image.
4. Create the Render persistent disk, mount it at `/data`, and set `ASTRIX_DATA_DIR=/data` before the first start. Do not let the app initialize a blank save in place of the copied save.
5. Restore the files to `/data`; verify checksums and JSON validity before starting the bot.
6. Configure the same Discord application token only after stopping the Railway bot process. Never run both production instances with the same token.
7. Start Render and verify `/live` returns HTTP 200 and `/health` returns HTTP 200. The readiness endpoint returns HTTP 503 until Discord Gateway is connected and the `MuseumGame` cog is loaded.
8. Verify a known test account's profile, inventory, currencies, collection, and recent progression against the source snapshot. Run a harmless read-only command first; do not test with destructive admin/reset commands.
9. Verify backup sync points to the private save repository and that the first post-cutover backup contains the same player-record count.
10. Keep Railway's disk and last known-good deployment intact as rollback material. Only decommission Railway after sustained operation and a separately verified backup/restore test.

## Save-sync conflict handling

At startup, if both the persistent local save and the private GitHub backup are valid but differ, ASTRIX now keeps the local file active, writes the remote snapshot to a separate `museum_saves.json.remote-conflict-<timestamp>` file beside it, and pauses automatic GitHub pushes. This is deliberate: the data format has no cross-host revision counter, so choosing either snapshot automatically could discard newer player progress.

Do not delete either copy or resume automatic pushes until an operator has compared the snapshots and reconciled the player records. Keep the conflict copy outside the source repository and application image. A successful pull with identical local/remote content is treated as already synchronized. Failed backup pushes retain the newest pending snapshot in memory and retry a bounded number of times; the persistent local save remains the source of recovery if the process restarts.

## Rollback

1. Stop the Render instance first so only one bot process can write.
2. Confirm the last known-good Railway persistent volume is intact.
3. Start the Railway deployment with its original `/data` volume. Do not recreate, detach, or format that volume.
4. Check the bot reconnects, the save JSON parses, and player records remain present.
5. Preserve any newer Render save separately before attempting to reconcile it. Never overwrite one side blindly.

## Health endpoints

- `GET /live`: process liveness; returns HTTP 200 while the web event loop responds.
- `GET /health`: application readiness; returns HTTP 200 only after Discord Gateway is ready and the core `MuseumGame` cog is loaded, otherwise HTTP 503.

A green HTTP check is not a substitute for comparing player data or testing actual Discord commands.
