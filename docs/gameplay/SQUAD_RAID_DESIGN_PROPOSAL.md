# Squad Raid — Design Proposal (Not Implemented)

> Status: documentation only. This proposal is intentionally NOT wired into the bot, Activities Hub, commands, database, rewards, or production gameplay. The existing Astral Raid remains the solo tactical mini-game.

## Goals
- Add an optional cooperative boss encounter for 3–4 players.
- Preserve a solo path; cooperative play must not become mandatory.
- Make coordination meaningful without creating a large farming advantage over Dig.
- Respect the current Activities economy: a shared 400 AP per-player daily cap and one scored attempt per existing game per player each day.

## Modes
- **Squad Raid (proposed):** 3–4 players form a squad and fight one boss through coordinated phases.
- **Solo Raid (existing):** the current individual tactical encounter remains available and unchanged.

## Proposed squad roles
- **Vanguard:** mitigates an incoming boss attack or protects one teammate.
- **Striker:** deals focused damage when the boss exposes a weak point.
- **Support:** restores a limited team resource or strengthens the next team action.
- **Tactician:** reads encounter clues, identifies shield cycles, or reveals the correct target.

Roles should provide distinct choices, not permanent character-stat advantages. A role can be selected once per raid; duplicate roles may be allowed only if balancing tests support it.

## Encounter flow
1. **Lobby:** leader opens a squad, invites players, and starts when 3–4 members are ready. Define a timeout and safe cancellation path.
2. **Briefing:** show boss identity, phase count, role actions, and the shared team objective.
3. **Phase 1 — Recon:** Tactician interprets clues and identifies the boss's exposed sector.
4. **Phase 2 — Clash:** Striker attacks the exposed weak point while Vanguard handles the telegraphed counterattack.
5. **Phase 3 — Stabilize:** Support manages the team's limited recovery/energy resource; the squad responds to a randomized shield or conduit mechanic.
6. **Resolution:** calculate success from team decisions, remaining integrity, and participation. Give every eligible participant a clear result.

Each phase must have a response deadline, deterministic state transitions, and idempotent resolution so duplicate interactions cannot award twice.

## Fairness and economy guardrails
- Preserve the shared **400 AP per player per day** cap across all Activities games, including any future Squad Raid mode.
- Preserve one scored attempt per existing game per player per day. Any separate Squad Raid attempt rule must be explicitly defined before implementation.
- Proposed Squad Raid reward ceiling: **20 AP per player**, included in the shared daily cap. Do not multiply rewards by squad size.
- No Coins, Fragments, Shards, Geode Stones, Curios, or other rare resources from this mode.
- Dig remains the primary farming route; expected AP per unit of time must not make mini-games superior to Dig.
- Prevent reward duplication from retries, reconnects, simultaneous button presses, or leaving/rejoining a squad.
- Participation rules must prevent carrying inactive accounts for full rewards.

## UX and accessibility
- Clearly show each player's role, phase objective, remaining time, and whether their action is locked in.
- Use short localized prompts and button labels.
- Avoid requiring all members to be online at precisely the same second; allow a reasonable response window.
- Provide localized help for English, Vietnamese, Japanese, Simplified Chinese, Hindi, and Korean.
- Respect the existing allowed-category restriction for mini-games.

## Engineering checklist (before implementation)
- [ ] Confirm 3 vs 4 player target and lobby timeout.
- [ ] Define exact action resolution and tie/timeout rules.
- [ ] Design persistence and concurrency protection for squad state.
- [ ] Add unit tests for phase transitions, disconnects, duplicate clicks, and reward idempotency.
- [ ] Add property tests for randomized encounters and valid answer/action sets.
- [ ] Verify the shared daily AP cap under concurrent completions.
- [ ] Add localization coverage for every player-facing string.
- [ ] Benchmark interaction latency and load.
- [ ] Implement behind a disabled feature flag first.
- [ ] Enable only after CI and production verification.

## Non-goals
- This document does not authorize changing the existing Astral Raid.
- This document does not add commands, UI components, database tables, or rewards.
- This document does not enable Squad Raid in production.
