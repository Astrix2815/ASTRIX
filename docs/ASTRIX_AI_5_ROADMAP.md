# ASTRIX AI 5.0 — Research, Architecture and Upgrade Program

**Research reviewed:** 13 December 2026  
**Implementation branch:** `feat/astrix-ai-5-context-engine-v2`  
**Repository:** `Astrix2815/ASTRIX`

## 1. Why ASTRIX needs a 5.0 architecture change

The current system has useful individual components, but its conversational state is too shallow and fragmented. A single list of recent messages is not enough to reliably represent:
- which game, character, or item is currently being discussed;
- whether the user is asking about design, story, gameplay, build, voice, or another aspect;
- whether a short message is a follow-up, correction, or a new topic;
- which clarification the assistant is waiting for;
- which facts are verified and which are unknown.

The new design treats the assistant as one orchestrated conversational system with explicit state, retrieval, tools, validation, and evaluation. It does not add multiple agents just for complexity.

## 2. Findings from current technical references

### Agent orchestration

OpenAI's agent guidance describes the core system as a model with instructions, tools, guardrails, and an execution loop. Its practical guide recommends starting with a single agent and adding tools incrementally; multiple agents are justified when evaluation shows the single-agent design is struggling with complex logic or overlapping tool choices.

Anthropic's engineering guidance similarly emphasizes simple, composable building blocks and evaluation before adding orchestration complexity.

**ASTRIX decision:** one conversational orchestrator, with separate components for context, retrieval, read-only tools, and answer validation. Do not build a multi-agent swarm yet.

References:
- https://developers.openai.com/tracks/building-agents
- https://openai.com/business/guides-and-resources/a-practical-guide-to-building-agents/
- https://www.anthropic.com/engineering/building-effective-agents

### Context engineering and memory

Anthropic's 2026 context-engineering material distinguishes:
- **compaction:** compress an overgrown active conversation while preserving high-value facts;
- **tool-result clearing:** remove bulky, re-fetchable tool output;
- **memory:** structured notes stored outside the active context and retrieved when needed.

It also warns that more context is not automatically better: long contexts can become noisy and degrade retrieval of relevant details. LangGraph distinguishes thread-scoped short-term state from cross-session long-term memory.

**ASTRIX decision:** make context a typed object, not a raw transcript dump. Keep current working state isolated by guild/channel/user. Later add opt-in long-term memory in a separate store, never inside player saves. Use summaries and just-in-time retrieval rather than injecting every past message.

References:
- https://www.anthropic.com/research/effective-context-engineering-for-ai-agents
- https://platform.claude.com/cookbook/tool-use-context-engineering-context-engineering-tools
- https://www.anthropic.com/research/components-of-agent-memory
- https://langchain-ai.github.io/langgraph/concepts/memory/

### Multilingual retrieval / RAG

The BGE-M3 project describes a multilingual embedding model supporting dense, sparse and multi-vector retrieval, 100+ languages and inputs up to 8,192 tokens. Its own retrieval guidance recommends hybrid retrieval followed by reranking. However, the published model is 569M parameters and about 2.27 GB, which is not a sensible model to load into the existing Discord bot process on a constrained Railway service.

pgvector documents combining Postgres full-text search with vector search and merging rankings through Reciprocal Rank Fusion or a cross-encoder.

**ASTRIX decision:** start with a low-resource hybrid baseline:
1. exact entity/command alias lookup;
2. lexical search (SQLite/Postgres full-text/BM25, depending on infrastructure already available);
3. optional multilingual embeddings as a separately measured service or offline index, not loaded into the bot worker;
4. reranking only if the benchmark proves a quality gain worth the latency and cost.

Do not add a vector database until the corpus and measured retrieval failures justify it.

References:
- https://github.com/FlagOpen/FlagEmbedding
- https://github.com/FlagOpen/FlagEmbedding/blob/master/research/BGE_M3/README.md
- https://github.com/pgvector/pgvector

### Evaluation

OpenAI's evaluation guidance calls for representative test cases and separate evaluation of instruction following, functional correctness, tool selection, argument precision, handoffs, multilingual input, multi-intent questions, short follow-ups, long context, and prompt injection. Ragas exposes RAG metrics such as context precision/recall, response relevancy and faithfulness, plus agent/tool metrics.

**ASTRIX decision:** create a versioned golden set across all nine supported locales. Evaluate the runtime pipeline end-to-end, not just isolated helper functions. Every confirmed user-facing failure becomes a regression case.

**Implementation in PR #168:** ranked repository documents are exposed with source IDs; a deterministic nine-locale golden set measures Hit@1, Recall@K, MRR, Precision@K, nDCG@K and abstention accuracy. CI publishes a JSON report and blocks regressions. This is a retrieval-only benchmark; answer faithfulness, multi-turn intent, context isolation and tool selection need separate eval suites.

References:
- https://developers.openai.com/api/docs/guides/evaluation-best-practices
- https://developers.openai.com/api/docs/guides/agent-evals
- https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/
- https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_precision/

### Memory governance and security boundaries

Microsoft's agent architecture guidance separates short-term working state from long-term semantic, episodic and procedural memory, and distinguishes memory from authoritative knowledge sources. LangGraph similarly scopes short-term memory to a thread and long-term memory to explicit namespaces.

ASTRIX currently has **process-local, bounded, 15-minute conversation memory**, scoped by guild/channel/user. It is not durable across restarts and should not be described as cross-day personal memory. The next memory layer must be a separate, opt-in store with user-visible inspection/deletion, retention limits, strict namespace isolation and no writes to player saves.

OWASP's prompt-injection guidance requires retrieved documents and tool output to remain untrusted data, server-side permission checks for every action, strict tool argument validation, least privilege and privacy-safe monitoring.

**ASTRIX decision:** do not allow a model to mutate player saves, manage Discord permissions or perform other privileged actions directly. Start with read-only tools; every future write action must pass deterministic authorization and explicit confirmation outside the model.

References:
- https://github.com/microsoft/multi-agent-reference-architecture/blob/main/docs/memory/Memory.md
- https://github.com/microsoft/multi-agent-reference-architecture/blob/main/docs/memory/Memory-Architecture-Patterns.md
- https://langchain-ai.github.io/langgraph/concepts/memory/
- https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html

### Free inference reality

Provider free tiers are capped and can change. Official Groq documentation shows separate RPM, RPD, TPM and TPD limits; the currently documented free-model examples include 1,000 requests/day and 200,000 tokens/day for several models. OpenRouter's official free-model page currently states 20 requests/minute and 50 requests/day for free accounts. Gemini's official pricing page states that free-tier content may be used to improve Google products, while paid-tier content is not used for that purpose.

**ASTRIX decision:**
- no provider is unlimited or a guarantee of million-request/day capacity;
- use offline exact answers and caches for deterministic facts;
- provider routing must have quota-aware backoff, concurrency caps, circuit breakers and a clear offline fallback;
- never silently upgrade to a paid tier or enable billing;
- do not send full raw channel history or player save data to providers;
- review each provider's data terms before enabling it for real users.

References:
- https://console.groq.com/docs/rate-limits
- https://openrouter.ai/collections/free-models/
- https://ai.google.dev/gemini-api/docs/pricing

## 3. Target architecture

```text
Discord message
    |
    v
Input boundary
  - ignore bots / commands
  - detect input language separately from saved reply locale
  - normalize shorthand without destroying proper names
    |
    v
Context Engine
  - typed active game / entity / topic / aspect
  - follow-up vs correction vs topic switch
  - pending clarification slots
  - private session isolation and TTL
    |
    v
Orchestrator
  - exact command/game action routes
  - high-confidence ASTRIX fact route
  - model reasoning for open-ended / compound dialogue
  - ask one clarification when genuinely ambiguous
    |
    +-------------------------+
    |                         |
    v                         v
Hybrid Knowledge RAG      Read-only tools
  - exact aliases           - command help
  - lexical search          - game config
  - multilingual vectors    - player-owned data
  - metadata filters          only when authorized
  - measured reranker
    |                         |
    +------------+------------+
                 |
                 v
        Answer composition
          - saved locale
          - verified facts
          - natural conversational tone
                 |
                 v
        Validation / safety gate
          - relevance
          - groundedness
          - locale and syntax
          - user/session isolation
          - abstain on missing facts
                 |
                 v
              Discord
                 |
                 v
         Golden-set evaluation
         and privacy-safe metrics
```

## 4. 5.0 upgrade phases

### 5.0.1 — Context Engine (this PR)

- Structured per-session context frame.
- Active game, character/item, topic, aspect and clarification state.
- Follow-up continuity across multiple short turns.
- Explicit topic switch and correction handling.
- Context frame included in the optional model prompt and cache key.
- Existing TTL, session caps and isolation remain in place.

### 5.0.2 — Conversation state machine

- Represent each turn as `NEW_TOPIC`, `FOLLOW_UP`, `CORRECTION`, `ANSWER_TO_CLARIFICATION`, `MULTI_INTENT`, or `AMBIGUOUS`.
- Keep pending slots for the last clarification question.
- Make state transitions inspectable and unit-testable.
- Never use a stale entity if the parser reports ambiguity.

### 5.0.3 — Knowledge RAG v2

- Build a source registry for commands, configuration, game rules, characters, items and documented features.
- Add lexical search first; benchmark before introducing embeddings.
- Add multilingual dense/sparse retrieval only if it improves all-nine-locale recall.
- Store source identifiers, freshness and confidence with every retrieved fact.
- Answer from retrieved facts and abstain when no source supports the claim.

**Implementation started in PR #167:** a dependency-free BM25 retriever indexes repository-owned pull rules, rarity, currencies, Geode Stones, shop items, quests, achievements, game guide catalogs and the runtime command catalogue. It uses Unicode-aware tokenization, multilingual aliases, source IDs and game metadata filters. It is only used as model grounding when the existing direct knowledge answer does not cover the question; it does not override verified direct answers.

**Quality gates in PR #168 and PR #170:** the nine-locale retrieval golden set reports Hit@1, Recall@K, MRR, Precision@K, nDCG@K and abstention accuracy in CI. End-to-end runtime cases cover entity follow-up, saved reply locale vs input language, explicit topic switches and user isolation. A test caught and fixed the natural-language "tell me about the Astral Geode" routing gap.

### 5.0.4 — Memory v2

- Short-term working state: current thread, bounded and expiring.
- Episodic summaries: optional, user-scoped, compact and deletable.
- Semantic preferences: explicit and user-controlled, never inferred from sensitive data.
- No cross-user or cross-channel memory leakage.
- Separate AI memory storage from player save files and game progression.

### 5.0.5 — Safe tools

- Start with read-only tools: command catalogue, game config, public knowledge, and explicit user-owned information.
- Tool outputs must be schema-validated and size-bounded.
- Mutating actions remain behind existing command permission and confirmation logic.
- The model never writes directly to player saves.

### 5.0.6 — Evaluation and operations

- Golden dataset: all nine locales, multi-turn cases, slang, typos, code-switching, topic switches, corrections, ambiguous entities, multi-intent, unsupported questions and provider failures.
- Metrics: intent/entity accuracy, follow-up resolution, retrieval recall@k, context precision/recall, faithfulness, answer relevance, abstention correctness, latency and quota fallback.
- Privacy-safe traces: no raw message contents or user identifiers in aggregate metrics.
- Shadow evaluation before rollout; compare candidate behavior to the current production baseline.

### 5.0.7 — Scale

- Measure actual concurrency and p95 latency before adding workers.
- Use shared cache/rate limiting if and only if multi-process deployment is introduced.
- Separate inference, bot process, and storage resource budgets.
- Do not claim million requests/day until a load test and provider quota prove it.

## 5. Non-negotiable constraints

1. Preserve every player's existing save and progression.
2. No migration or rewrite of the player-save schema as part of AI upgrades.
3. No new paid API, subscription, billing method or paid tier without explicit approval.
4. No claim that free hosted inference is unlimited.
5. Keep offline answers available if all providers are unavailable.
6. The configured player locale controls the response; the actual input language controls parsing.
7. Never invent commands, mechanics, prices, live banners or player inventory.
8. Do not expose raw private chat history in logs or analytics.

## 6. Definition of done for ASTRIX AI 5.0

The version is not "done" because code was merged. It is done only when:
- all CI and community benchmark checks pass;
- multi-turn golden cases improve without increasing cross-topic leakage;
- all nine locales meet agreed thresholds;
- retrieval facts are traceable to repository sources;
- provider-disabled and quota-exhausted modes remain useful;
- load tests match the declared traffic target;
- production rollout passes health checks and leaves player data unchanged.
