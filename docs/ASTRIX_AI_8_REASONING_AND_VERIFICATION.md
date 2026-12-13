# ASTRIX AI 8.0 — Multi-hop Reasoning, Working Memory and Verification

## Scope
This release strengthens the existing offline-first conversation pipeline. It adds no paid API, model download, database migration, or player-save change.

## Multi-hop evidence retrieval
Compound questions are split into at most three bounded sub-questions using the existing multilingual connector/sentence splitter. Each part is independently parsed and retrieved from the authoritative ASTRIX knowledge router and repository corpus. Evidence remains labelled by sub-question. Missing evidence is explicitly marked so the model cannot silently fill gaps with guesses.

This is retrieval decomposition, not a claim of general-purpose reasoning.

## Dynamic working memory
The existing user/channel-scoped ContextFrame remains ephemeral and bounded by the existing session TTL/cap. Its provider-facing rendering now includes the last user and assistant turn in short bounded form, alongside active entity, game, topic, aspect, clarification state, turn count and topic epoch. It does not persist raw channel history, share context across users, or write to player saves.

## Answer verification
When repository evidence was supplied, a deterministic post-generation gate checks numeric claims with recognized units and explicit ASTRIX command names. If a hard claim is absent from the supplied evidence, the generated response is rejected and the caller keeps the offline answer. This is a conservative guard, not a universal fact checker for arbitrary prose, opinions or lore.

## Privacy and failure behavior
- No provider configured: unchanged offline route.
- Provider timeout, quota failure, invalid output or verification rejection: offline answer remains available.
- Personal memory remains opt-in and user/guild isolated.
- Other members' ephemeral channel messages and player-save data are not added to provider context.
- No gameplay, currency, inventory, progression or save-schema changes.

## Evaluation
New tests cover independent retrieval of compound asks and supported/unsupported numeric and command claims. Full CI is required before merge. Deployment remains separate and is not triggered by this pull request.
