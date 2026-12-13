# ASTRIX Community Reports

## Player workflow

- Run `a report` in a server to open the private report form.
- Choose one category: bug, exploit, player safety, server issue, suggestion, or other.
- Include what happened and the steps to reproduce it. Do not submit passwords, access tokens, or private credentials.
- The form response is ephemeral. The report is stored for that server's moderators.

## Moderator workflow

1. Choose a private moderator-only text channel.
2. Run `a report_channel #moderator-reports` (requires Manage Server or Administrator).
3. Review new submissions in that channel, or run `a reports` (requires Manage Messages, Manage Server, or Administrator).
4. Change a report's state with `a report_status <ID> investigating`, `resolved`, `wont_fix`, or `open`.

Supported statuses: `open`, `investigating`, `resolved`, `wont_fix`.

## Data and safety

- Reports are stored in `astrix_community_reports.sqlite3`, separate from `museum_saves.json`.
- The database is created under `ASTRIX_DATA_DIR` on the Railway persistent volume, or at the explicit `ASTRIX_REPORTS_DB` path.
- Reports are isolated by Discord server (guild). A moderator in one server cannot query another server's inbox.
- Exact duplicate open reports are grouped and counted; users are rate-limited to two new submissions per ten minutes.
- Status changes are recorded with the moderator ID and timestamp.
- A report is an allegation, not a finding. ASTRIX does not automatically warn, mute, kick, ban, delete messages, or change permissions based on reports.
- The server administrator must ensure the configured report channel is private to the moderation team. ASTRIX checks that it can send messages and embeds, but cannot guarantee the channel's visibility settings.
- If persistent storage is not configured, report intake remains disabled rather than silently writing reports to player-save data.

## Automatic runtime error summaries

Unexpected prefix-command and application-command exceptions are counted in daily aggregates by server, command name and exception class. Raw exception messages, stack traces, command arguments and user IDs are not copied into this aggregate database. Full diagnostics remain in restricted Railway logs.

- Run `a runtime_errors` to see the last seven days.
- Run `a runtime_errors 30` for the last thirty days.
- Requires Manage Messages, Manage Server, or Administrator.
- Expected permission failures, invalid user input and cooldowns are not counted as runtime defects.

## Read-only server snapshot

- Any member can run `a servercheck`; it does not require Administrator or Manage Server.
- It reports gateway latency, the member/role counts Discord has supplied to the bot, and aggregate effective permissions across cached text/forum channels.
- Effective channel permissions include Discord role and member overwrites. ASTRIX does not reveal the names or contents of channels it cannot view.
- The check is read-only. It does not change roles, channel permissions, AutoMod, or server settings.
- It is an operational snapshot, not a full security audit. Channels not present in the bot's cache cannot be assessed.
