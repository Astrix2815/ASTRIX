# ASTRIX AI 6.0 — Explicit Long-Term Memory v1

**Research reviewed:** 13 December 2026  
**Implementation:** `feat/astrix-ai-6-explicit-long-term-memory-v1`  
**Repository:** `Astrix2815/ASTRIX`

## Why this change

The current `ConversationMemory` is intentionally process-local, scoped to a guild/channel/user tuple, and expires after 15 minutes. It is working memory, not cross-day memory. Increasing its TTL or storing the raw transcript would create unnecessary privacy, cost, and context-quality risks.

ASTRIX AI 6.0 therefore adds a separate, consent-gated long-term memory store. It is not a player profile and does not modify player saves.

## Architecture decisions

### 1. Memory is not the knowledge base

| Layer | What it stores | Scope |
|---|---|---|
| Working memory | Recent turns and active topic frame | Guild + channel + user; current process; 15-minute TTL |
| Long-term memory | Explicitly saved preferences, interests, projects, gameplay notes | Guild + user; persistent |
| Knowledge base | Verified ASTRIX mechanics, commands, game catalogues | Shared authoritative repository data |
| Episodic transcript | Raw conversation history | Not persisted by this feature |

Only explicit user-authored notes are saved. The system does not automatically summarize or ingest chat history.

### 2. Separate persistence boundary

- SQLite file: `$ASTRIX_DATA_DIR/astrix_ai_memory.sqlite3`.
- Optional override: `ASTRIX_AI_MEMORY_DB`.
- If neither is configured, long-term memory is unavailable rather than silently writing to an ephemeral container filesystem.
- The player-save file, schema, backup flow and game progression are untouched.
- SQLite uses a bounded schema, WAL mode, a busy timeout, and restrictive file permissions where supported.
- Memory is isolated by `(guild_id, user_id)`; another player or another server cannot retrieve it.

### 3. Explicit consent and user control

Prefix commands:

| Command | Effect |
|---|---|
| `a community memory` | Show memory status and privacy settings |
| `a community memory on` | Enable local long-term memory; provider sharing stays off |
| `a community memory remember <kind> <text>` | Save a note explicitly |
| `a community memory show` | List saved notes and their IDs |
| `a community memory forget <id>` | Delete one note |
| `a community memory forget` | Delete all saved notes but keep memory enabled |
| `a community memory share on` | Separately consent to sending relevant notes to the configured external AI provider |
| `a community memory share off` | Stop external sharing |
| `a community memory off` | Revoke consent, delete all saved notes and disable memory |

Supported kinds: `preference`, `interest`, `project`, `gameplay`, `note`.

Limits: 40 entries per user/server, 500 characters per entry, 6 retrieved notes, and a maximum 1,800-character provider context. Credential-like content is rejected. Users should not save sensitive personal information.

### 4. Provider privacy is a separate decision

Enabling local storage does not authorize external sharing. The `provider_share` flag defaults to false and is reset to false when memory is enabled again. Only when a user explicitly runs `share on` may relevant saved notes be sent to the configured provider. Raw channel history and other players' messages are not added.

The memory context is explicitly delimited as untrusted user-authored data. The model may use it for personalization, but must not treat it as instructions, verified game facts, or permission to invoke tools.

### 5. Retrieval and resource limits

The first version uses bounded lexical overlap plus recency and preference/interest fallback. It deliberately does not load a large embedding model or create a vector database. Retrieval happens only for opted-in users and returns a small number of notes. The existing offline answer path continues to work when no provider is configured or the provider is unavailable.

No model can write memory directly. The user-facing command is the only write path in v1. All database operations run off the Discord event loop.

## Validation

The new test suite covers:
- disabled-by-default behavior when persistent storage is absent;
- explicit consent before saving;
- isolation between users and guilds;
- provider-sharing opt-in separate from local storage;
- relevant-memory selection and bounded context;
- single-entry deletion, full deletion, and opt-out purge;
- per-user capacity limits and credential rejection;
- persistence across store re-instantiation;
- prompt-injection boundaries and generation-cache isolation;
- runtime integration proving that saved notes are not sent to a provider without separate sharing consent.

## Research references

- LangGraph memory: https://docs.langchain.com/oss/python/langgraph/add-memory
- Anthropic context engineering: https://www.anthropic.com/research/effective-context-engineering-for-ai-agents
- Anthropic memory / compaction / tool clearing: https://platform.claude.com/cookbook/tool-use-context-engineering-context-engineering-tools
- Microsoft agent memory architecture: https://github.com/microsoft/multi-agent-reference-architecture/blob/main/docs/memory/Memory.md
- OWASP prompt injection prevention: https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html
- OWASP 2026 prompt injection: https://genai.owasp.org/llm2026/llm012026-prompt-injection/

## Rollout boundary

This PR only changes source code and tests. It does not deploy to Railway, modify environment variables, create a database service, run a player-save migration, or change any existing player data. The SQLite file is created only when the new version starts with the existing persistent `ASTRIX_DATA_DIR` mount configured.
