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
| `museum/community_reasoning.py` | Auditable, config-grounded comparisons and calculations with explicit caveats |
| `museum/community_memory.py` | Bounded process-local conversation sessions, TTL, eviction, isolation and explicit forgetting |
| `museum/community.py` | Discord event boundary, cooldowns, orchestration and safe message delivery |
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

The community assistant delegates session lifecycle to `museum.community_memory.ConversationMemory`:
- up to 8 recent user messages for topic/entity resolution;
- up to 6 completed user/assistant dialogue turns;
- a 15-minute inactivity TTL;
- at most 2,000 active sessions per process, evicting the least recently active session before admitting another;
- user and assistant text clipped to fixed character limits;
- session keys are exactly (guild ID, channel ID, user ID);
- an explicit `forget_context(message)` operation clears only that session.

This is volatile conversational context, not durable player memory. It exists only in the bot process and resets on restart or redeploy. It is intentionally never serialized to disk or written to player save files. This avoids accidental retention and guarantees that chat-memory changes cannot mutate player progress. Durable cross-restart memory is not enabled; it would require a separate opt-in design, retention policy and storage review.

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
- Centralize session lifecycle, TTL, bounded capacity, text limits and explicit forgetting.
- Verify strict guild/channel/user isolation and that forgetting one session leaves other sessions intact.
- Keep memory volatile and outside player saves; do not add disk persistence without a separate privacy and retention review.

### Phase 4 — Knowledge and reasoning
- Reuse authoritative ASTRIX config, catalogue and reviewed guide indexes rather than maintaining duplicate constants.
- Keep the source visible in reasoning outputs and distinguish configured facts from live-game facts.
- Support multi-part questions only when every answer clause is independently grounded.
- Add composable rule-based calculations and comparisons with explicit input validation.
- First implemented comparison: Geode cost, guaranteed rarity floor, full-unlock chance, and fallback fragments; show cost per percentage point only as a descriptive ratio, never as expected value or universal "best" advice.

### Phase 5 — Response composition and operations
- Compose responses from verified facts, intent, language and recent context rather than one generic fallback.
- Vary phrasing without changing factual payloads.
- Add latency, match-confidence, clarification, cache and memory-size metrics without logging private message contents.
- Run regression, concurrency, load and production smoke tests before deployment.

## Phase 5 — Response composition and operations (first increment)

- Keep the existing verified-answer-first composition path and language-specific social/clarification responses.
- Add thread-safe aggregate operational metrics for request outcomes, coarse latency buckets, maximum response length, bounded conversation-memory size and the cached character-index hit/miss counts.
- Metrics deliberately exclude message text, response text, user IDs, guild IDs and channel IDs. No telemetry is sent outside the process.
- Keep the character roster cache bounded to one immutable index; expose only its aggregate cache counters for diagnostics.
- The existing per-session cooldown and bounded memory admission remain the first-line load controls.
- Conversation memory checks the active session TTL on every turn, while global expiry scans run at most once per 30 seconds. The hard 2,000-session cap remains enforced for every new session. Metrics make later capacity testing evidence-based; they do not imply a million-request/day capacity guarantee.

## Verification

Run:

```bash
python -m compileall -q bot.py museum tests tools
python -m unittest discover -s tests -v
```

A change is not production-ready until both CI workflows pass on its pull request and the production deployment is explicitly checked. Do not merge or deploy a failing or unverified change.


## Offline assistant benchmark

Run the synthetic, in-process assistant benchmark from the repository root:

```bash
PYTHONPATH=. python tools/bench/bench_community.py --users 1,10,50,100,200 --rounds 3 --json community-benchmark.json
```

It measures synchronous response-path latency (p50/p95/p99), throughput, event-loop lag, Python allocation peak and process RSS. The CI benchmark uses synthetic Discord-like messages and never contacts Discord, Railway, external APIs or player storage. It is useful for comparing code changes on the same CI runner, but it excludes gateway/network latency and does not establish production capacity. The CI job publishes the JSON report as a short-lived artifact.


## Event-loop responsiveness

The Discord message listener calls the assistant through `respond_async()`. NLU and knowledge lookup run in a worker thread rather than blocking the Discord event loop. A bounded set of striped thread locks preserves ordering for each session while allowing unrelated sessions to compute in parallel. A short-lived memory-index lock protects shared session dictionaries; it is not held during NLU/knowledge computation. This preserves deterministic conversation-memory updates while allowing the gateway and unrelated bot commands to continue being scheduled. The benchmark reports end-to-end queueing latency separately from the internal processing counters.
