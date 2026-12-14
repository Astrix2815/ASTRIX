# ASTRIX AI Architecture Review and Rebuild Plan

> **Historical snapshot — 2026-12-13.** This review predates the later runtime integration. In the current code, LocalContextAssistant instantiates CommunityAI, and CommunityCog calls the asynchronous response path: grounded offline answers run first, while a generative provider is used only when explicitly configured. Treat the findings below as the state observed on the audit date, not as a description of current mainline. See docs/PRE_RELEASE_AUDIT_2026-12-14.md for the newer repository review.

**Audit date:** 2026-12-13  
**Scope:** Discord conversational assistant, knowledge retrieval, context/memory, provider integration, evaluation, and safe production rollout.

## Executive finding

ASTRIX already contains useful pieces: multilingual normalization, intent/entity parsing, repository-backed answers, bounded private dialogue memory, channel-context snapshots, and an optional generative client. The main weakness is not simply missing phrase aliases. The pieces are not yet assembled into one coherent intelligence pipeline.

The most important finding in the current runtime audit:

- `museum/community_ai.py` implements a provider client, but the live `CommunityCog` did not instantiate or call it.
- `museum/community.py` explicitly described the offline engine as the only runtime response path.
- `museum/community_knowledge.py` routes through hand-authored intent and phrase rules over repository configuration. It is useful for known ASTRIX facts, but it is not a semantic/vector RAG retriever.
- `museum/community_intelligence.py` is a deterministic parser, not a general reasoning model.
- `museum/community_memory.py` is process-local RAM only: 8 user messages, 6 completed dialogue turns, 15-minute inactivity TTL, and a 2,000-session cap. Restarting the process clears this conversational state.
- Channel history is fetched for a single request and intentionally discarded. This is a useful privacy boundary, but it should be represented explicitly in the context model.
- The existing tests are strongest around deterministic helpers. The runtime path needs more end-to-end conversational evaluations, especially when a model provider is enabled.

Therefore, the current offline assistant should not be described as equivalent to ChatGPT. It is a deterministic conversational router with repository-grounded answers. A configured generative model is required for flexible open-ended language understanding and generation.

## Target architecture

Keep the system composable and observable. Do not introduce a multi-agent framework just for appearance; use a single conversational orchestrator with specialist components and deterministic gates.

```text
Discord Gateway
    |
    v
Input Boundary
  - mention / command filtering
  - saved response locale
  - detect actual input language
  - privacy and user/session identity
    |
    v
Context Builder
  - current turn
  - private user dialogue
  - active topic / entity / game
  - bounded ephemeral channel context (offline only)
  - explicit topic-switch and correction signals
    |
    v
Planner / Router
  - deterministic command and game-action routing
  - high-confidence ASTRIX fact routing
  - LLM reasoning for open-ended or compound requests
  - focused clarification when evidence is ambiguous
    |
    +--------------------+
    |                    |
    v                    v
Knowledge Retrieval    Read-only Tools
  - ASTRIX source of     - command catalog
    truth                - game config
  - lexical search       - player data only
  - multilingual dense     when explicitly
    search (measured)      authorized
  - metadata filters
  - optional reranking
    |                    |
    +---------+----------+
              |
              v
       Response Composer
         - saved response language
         - source-grounded facts
         - preserve names / numbers / commands
         - concise Discord formatting
              |
              v
       Validation Gate
         - relevance to current question
         - factual support / no invented claims
         - correct locale
         - no leakage across users/channels
         - safe length and command syntax
              |
              v
           Discord
              |
              v
       Feedback / Evaluation
         - aggregate metrics only
         - user feedback signals
         - privacy-safe failure cases
```

## Design principles

### 1. One source of truth, multiple answer styles

ASTRIX mechanics, prices, odds, command syntax, player inventory, and progression must come from authoritative repository code or authorized live player data. The model may explain and reason over those facts, but must not replace them with guesses.

### 2. Separate input language from response language

Detect the language of each message independently from the player's saved locale. Use the input language to normalize and understand slang, typos, and mixed-language messages. Use the saved account language for the reply unless the player explicitly requests a language change.

### 3. Explicit context frame instead of repeatedly guessing from raw history

Represent the current conversation with fields such as:
- active game and character/item;
- active question or aspect (design, story, kit, build, price, etc.);
- last assistant clarification and which information slots it requested;
- unresolved ambiguity;
- last topic-switch/correction event;
- source IDs and timestamps for retrieved facts.

A follow-up such as “what about her design?” should resolve from this frame, not from whichever keyword happens to match in the last eight messages.

### 4. Layered memory with privacy boundaries

- **Working memory:** short-lived turn state for the current user, guild, and channel.
- **Episodic memory:** compact summaries of a user's prior conversation, only if a retention policy is explicitly enabled.
- **Semantic memory:** stable preferences the player explicitly chose to save, separate from raw chat transcripts.
- **Channel context:** ephemeral and request-scoped; do not silently persist other members' messages.
- **Player game saves:** remain separate from conversational memory. Never rewrite or migrate player saves as part of an AI upgrade.

### 5. Retrieval before generation

Start with a low-cost hybrid retrieval baseline:
- exact command/entity matching for deterministic ASTRIX entities;
- BM25/lexical search for exact names, commands, and numbers;
- multilingual dense retrieval for paraphrases and cross-language questions;
- metadata filters for game, language, source, and freshness;
- optional reranking only if benchmarks show an improvement worth its latency and memory cost.

Do not assume embeddings or rerankers are automatically better. Measure them on ASTRIX questions and the actual Railway resource budget.

### 6. Model use should be selective and fail safely

- Deterministic code handles exact game actions and high-confidence configuration lookups.
- A configured free-tier provider can handle open-ended dialogue and explanation.
- No key means no provider call and no external transmission.
- Quota exhaustion, timeouts, or provider failure must return the grounded offline answer.
- Never silently switch to a paid model or enable billing.
- Do not send other users' channel messages or player save files to the model.

### 7. Read-only tools before write-capable tools

The model can first gain safe read-only tools for command help, game rules, guide lookup, and explicit player-owned information. Any action that changes player state must remain behind the existing command permission/confirmation logic; the model must not directly mutate saves.

## Evaluation plan

Build a versioned, deterministic golden dataset before changing routing or prompts. Include all nine supported locales and real conversational patterns:

- normal questions and multi-part questions;
- abbreviations, typos, slang, code-switching, and missing accents;
- named entities and ambiguous character names across games;
- multi-turn follow-ups, pronouns, short replies, corrections, and topic switches;
- questions about how to play ASTRIX and how to use commands;
- general conversation versus factual game questions;
- unsupported/live questions where the correct answer is to abstain;
- saved response locale different from input language;
- user/channel isolation and provider privacy boundaries;
- model-offline, provider-timeout, quota-exhausted, and empty-response paths.

Measure each stage separately:

| Layer | Metrics |
|---|---|
| Language | input-language accuracy; saved-locale compliance |
| Understanding | intent accuracy; entity precision/recall; ambiguity detection |
| Context | follow-up resolution; topic-switch precision; cross-session leakage (must be zero) |
| Retrieval | Recall@k, MRR, nDCG@k, context precision/recall |
| Answer | factual correctness, answer relevancy, faithfulness/groundedness, correct abstention |
| Runtime | p50/p95 latency, provider success, quota fallback, queue rejection |
| Operations | memory/session caps, error rate, restart behavior |

Every real failure should become a regression case. Do not judge quality by a handful of demos or by the number of keyword patterns added.

## Phased implementation

1. **Runtime truth and safe model integration:** connect the existing optional provider to the actual Discord response path; keep offline-first fallback and strict privacy boundaries. (Implemented in PR #164; CI pending.)
2. **Unified context frame:** replace scattered follow-up heuristics with a typed context object and explicit slot-filling for clarification questions.
3. **Knowledge retrieval v2:** build a source registry and benchmark lexical versus multilingual dense versus hybrid retrieval on a labelled ASTRIX dataset.
4. **Memory v2:** introduce compact summaries and opt-in stable preferences, with explicit retention, deletion, and per-user isolation. Do not store raw channel history by default.
5. **Tool interface:** add audited read-only tools for commands, game data, and player information with authorization checks.
6. **Evaluation and observability:** add per-stage metrics, privacy-safe traces, shadow testing, and staged rollout.
7. **Scale:** only after correctness is established, add shared cache/rate limiting, a durable queue, and shard-aware workers. A one-process semaphore or free-tier API quota is not evidence of million-request/day capacity.

## References consulted

- OpenAI, [Building agents](https://developers.openai.com/tracks/building-agents): models, tools, memory, orchestration, guardrails, and evaluation.
- OpenAI, [Agents guide](https://developers.openai.com/api/docs/guides/agents): runtime and state ownership choices.
- OpenAI, [Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices): task-specific datasets, repeatable checks, production feedback, and continuous evaluation.
- Anthropic, [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents): simple composable patterns, retrieval, routing, and when not to add agent complexity.
- LangGraph, [Memory concepts](https://langchain-ai.github.io/langgraph/concepts/memory/): separation of thread-scoped short-term memory and cross-session long-term memory.
- Ragas, [Available metrics](https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/): context precision/recall, response relevancy, faithfulness, and agent/tool-use metrics.
- BEIR, [Retrieval benchmark](https://github.com/beir-cellar/beir): reproducible evaluation across heterogeneous retrieval tasks.
