# ASTRIX Phone / PC Mode Architecture

## Contract

Discord does not expose a reliable mobile-versus-desktop client signal to bot interactions. ASTRIX must never infer a layout from a user agent, channel, guild, interaction type, or other indirect clue. The only source of truth is the player's explicit `phone_mode` preference.

## Preference API

- `museum.phone_mode.is_phone_mode(player)` reads the normalized preference from a player snapshot.
- `museum.phone_mode.set_phone_mode(player, enabled)` changes the preference and sets `phone_mode_choice_v1` so the legacy migration cannot overwrite a deliberate choice.
- `museum.phone_mode.get_saved_phone_mode(cog, user_id)` reads the lightweight player snapshot and is used by view constructors that need to recover the preference.
- `a phone on` and `a phone off` are the user-facing controls. The choice is stored in the player's persistent record and follows the player across channels and servers.

Do not write `player["phone_mode"]` directly. Always call `set_phone_mode` so the explicit-choice migration marker is preserved.

## View and callback rules

1. Read the mode from the saved player record when a command or new screen is opened.
2. Pass `phone_mode` explicitly to every child view and renderer. Never rely on a default for a child screen when the parent already knows the preference.
3. Callbacks that reopen a screen should reload the current saved preference, so a mode change takes effect immediately.
4. A running challenge may keep its current layout until it transitions; any newly opened screen must use the latest preference.
5. Include the mode in image/render cache keys whenever the rendered output differs by layout.
6. Keep the phone layout vertical and touch-friendly; keep the PC layout information-dense. Use short localized labels and Discord Action Rows within platform limits.

## Interaction lifecycle

Acknowledge/defer component interactions before database reads, artwork rendering, or other slow work. A handler must send one initial response or defer once, then edit the deferred response or use follow-ups. Confirmation flows must revalidate state before charging and prevent duplicate submissions.

## Regression checklist

- Explicit ON/OFF survives player reloads and works in a new channel/server.
- Legacy accessibility preferences never enable Phone Mode.
- Every hub, child view, modal return, and cross-module destination uses the saved mode.
- PC and Phone renderers have distinct expected layouts and cache entries.
- Every Action Row and message stays within Discord component limits.
- All supported locales fit compact controls and embed fields.
- Production verification is performed against the deployed Railway revision, not merely a merged PR.
