# ASTRIX Offline Cognitive Engine

## Goal

Provide a useful, multilingual conversational assistant without loading a language model or calling an external AI provider. The engine is deterministic, repository-grounded, bounded in resource use, and isolated from player-save data.

This is not an LLM replacement. It should be conversational and helpful within the coverage of its language rules and verified knowledge, and ask a focused clarification when it cannot safely infer the request.

## Runtime invariants

1. Community chat must not create an AI-provider client, read provider API keys, or make outbound inference requests.
2. No model weights, vector database service, or new paid infrastructure are required.
3. Player economy, inventory, progression, catalogues, artwork, commands, and save schemas are outside the write path.
4. Chat context is scoped by guild, channel, and user; it is bounded and expires.
5. A fact not present in reviewed repository data must not be presented as verified.
6. Live banners, current patches, event schedules, and live tier lists must be identified as unavailable unless a trusted live source is deliberately added later.
7. Discord response length and per-session memory are bounded.

## Current module boundaries

| Module | Responsibility |
| --- | --- |
| `museum/community_nlu.py` | Unicode normalization, language detection, accent folding, teencode and shorthand aliases |
| `museum/community_intelligence.py` | Intent scoring, game/entity resolution, conservative typo recovery, follow-up resolution |
| `museum/community_knowledge.py` | Answers derived from ASTRIX configuration and reviewed guide indexes; social dialogue |
| `museum/community.py` | Discord event boundary, per-user session state, cooldowns, orchestration and safe message delivery |
| `museum/community_ai.py` | Legacy optional provider implementation retained temporarily for isolated compatibility/tests; it is not part of the community runtime path |

## Request flow

1. Receive a mention; ignore bot messages and command-prefix messages.
2. Determine the response language from the current message, falling back to the player's configured language for ambiguous text.
3. Normalize text without discarding original-script terms.
4. Find the newest meaningful user topic in the bounded session history.
5. Parse intent, game, character/item entities, ambiguity and short follow-up references.
6. Query reviewed ASTRIX knowledge and configuration.
7. If the query is unsupported or ambiguous, ask one concise clarification or state the limitation.
8. Store the completed turn in bounded in-memory dialogue context and reply with mentions disabled.

## Memory policy

The existing community assistant keeps:
- up to 8 recent user messages for topic/entity resolution;
- up to 6 completed user/assistant dialogue turns;
- a 15-minute inactivity TTL;
- at most 2,000 active sessions per process.

This is conversational context, not durable player memory. It is intentionally not written to player save files. A future durable chat-memory layer must use a separate, versioned file or store, with atomic writes, retention limits, per-user isolation, and migration/backup tests. It must never change the player-save schema as a side effect.

## Resource and safety policy

- Prefer Python standard-library operations and small bounded dictionaries/deques.
- Keep fuzzy matching restricted to known entity candidates and conservative thresholds; never autocorrect arbitrary prose.
- Avoid unbounded scans over chat history or catalogues on every message; cache immutable indexes.
- Do not silently infer a player's private inventory, profile, team, pull result, or progress.
- Do not claim that a rule-based response has LLM-level understanding.
- If load grows, apply bounded admission/cooldowns and cheap early exits before expensive matching.

## Delivery phases

### Phase 1 — Offline-only runtime boundary
- Remove provider-client initialization from the Discord community cog.
- Move language detection into the dependency-free NLU module.
- Keep the legacy provider module isolated from the live community event path.
- Add regression tests that assert the runtime has no provider client.

### Phase 2 — NLU quality
- Build a versioned alias/normalization test corpus for Vietnamese, English, Japanese, Simplified Chinese, Korean, and Hindi.
- Add typo tests, mixed-language tests, negation tests, ambiguous entity tests, and false-positive tests.
- Separate intent confidence from entity confidence and clarify below safe thresholds.
- Prevent short, explicit new requests from inheriting unrelated entities from the previous topic.
- Expose entity confidence and a clarification flag independently from intent confidence.

### Phase 3 — Context and memory
- Test follow-up resolution across social filler and topic changes.
- Add strict session isolation, TTL, capacity and restart behavior tests.
- Only add durable memory in a separate store after privacy, retention and atomicity design is reviewed.

### Phase 4 — Knowledge and reasoning
- Index authoritative ASTRIX config, catalogue and reviewed guides.
- Attach provenance and freshness to retrieved facts.
- Support multi-part questions only when every answer clause is independently grounded.
- Add composable rule-based calculations and comparisons with explicit input validation.

### Phase 5 — Response composition and operations
- Compose responses from verified facts, intent, language and recent context rather than one generic fallback.
- Vary phrasing without changing factual payloads.
- Add latency, match-confidence, clarification, cache and memory-size metrics without logging private message contents.
- Run regression, concurrency, load and production smoke tests before deployment.

## Verification

Run:

```bash
python -m compileall -q bot.py museum tests tools
python -m unittest discover -s tests -v
```

A change is not production-ready until both CI workflows pass on its pull request and the production deployment is explicitly checked. Do not merge or deploy a failing or unverified change.
