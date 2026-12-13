# ASTRIX AI 6.0 — Conversation Reasoning v1

**Implementation:** `feat/astrix-ai-6-clarification-resolution-v1`  
**Repository:** `Astrix2815/ASTRIX`

## Problem found

The context frame already distinguishes a new topic, follow-up, correction and answer to clarification. However, it did not preserve enough information to resolve one important clarification pattern:

1. A player asks for a build for "Lucy".
2. The roster resolver finds the same display name in more than one game and asks which game.
3. The player replies "HSR".
4. The previous parser treated the short game name as a new topic and lost the original character.

This is not a knowledge-base problem. It is a missing state transition.

## Change

The parser now exposes:
- candidate game IDs for an ambiguous same-name character;
- the shared ambiguous character name when all top candidates refer to the same display name;
- whether the current message explicitly names a game.

When a short follow-up explicitly selects one of the candidate games, the parser reattaches the pending character and prior intent to the answer. The context frame then records the turn as `answer_to_clarification`, updates the active game/entity, and clears the pending clarification.

A game name that is not one of the pending candidates does not resolve the ambiguity. Ordinary short new topics continue to start a fresh thread.

## Safety

- No fuzzy guess is used to select an entity.
- Only an explicit game alias matching a candidate resolves the slot.
- A topic switch still clears old context.
- A different explicit character/item continues to take precedence.
- Context remains scoped to the existing guild/channel/user session and TTL.
- No player data, save files, provider configuration or external services are changed.

## Tests

- Ambiguous character detection returns candidate games and shared entity name.
- A candidate game reply resolves the character and preserves the previous intent.
- A non-ambiguous short game request remains a new topic.
- Context frame transitions from pending clarification to resolved entity/game.

## Next reasoning milestones

1. Multi-slot clarification: independently track missing game, entity, item, timeframe and other required arguments.
2. Explicit corrections: replace only the corrected slot and retain unrelated valid context.
3. Multi-intent turns: split questions into ordered sub-questions and merge grounded answers.
4. Topic-switch scoring: distinguish explicit topic changes from short follow-ups without relying on a single phrase.
5. Runtime golden set: evaluate real multi-turn traces across all nine response locales, including slang and code-switching.

This v1 is deterministic context-state improvement, not open-ended model reasoning. Open-ended reasoning still depends on a generative model when one is configured.
