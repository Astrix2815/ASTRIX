# ASTRIX AI 7.0 — Relevant Personal Memory

## Research basis

MemoryAgentBench (ICLR 2026) argues that memory-agent quality should be measured across four distinct capabilities: accurate retrieval, test-time learning, long-range understanding, and selective forgetting. Static long-context QA does not adequately represent an interactive agent that incrementally learns and updates information across turns.

Paper: https://proceedings.iclr.cc/paper_files/paper/2026/hash/fd1eff9dd295df50a41f2521942fa31d-Abstract.html

State-Aware RAG (Findings of ACL 2026) identifies coherent intermediate working memory as a central challenge for multi-hop reasoning and proposes filtering, consolidation and updating a compact working workspace rather than retaining every intermediate detail.

Paper: https://aclanthology.org/2026.findings-acl.1834/

Multilingual RAG research (Findings of ACL 2026) separately identifies language preference in retrieval and surface-language bias in reasoning. The paper motivates language-controllable retrieval and language-agnostic reasoning as separate design concerns.

Paper: https://aclanthology.org/2026.findings-acl.374/

## Problem found in ASTRIX

The durable memory store already enforces opt-in, user/guild isolation, bounded storage, provider-sharing consent and deletion. However, its retrieval implementation used raw exact token overlap. It could fail on accented text and mixed-language queries; it also fell back to unrelated preference/interest notes when no term matched. That fallback could inject irrelevant personal context into a conversation.

## Change

- Reuse ASTRIX's bounded multilingual tokenizer for both the current query and each stored note.
- Rank notes using inverse-document-frequency-weighted overlap, query coverage and exact-phrase evidence.
- Prefer specific rare-term matches over generic notes and use recency only as a tie-breaker.
- Return no notes when there is no meaningful match; never inject unrelated preferences just because the query found nothing.
- Preserve explicit user opt-in, guild/user isolation, the existing maximum note count, context size limits, and provider-sharing consent.
- Do not auto-ingest conversation transcripts or silently create new memories.

## Regression coverage

Tests cover:
- retrieval after a mixed Spanish/English query for an English note;
- retrieval after a Vietnamese/English query for an English gameplay note;
- no unrelated memory injection for an unrelated question;
- ranking a specific gameplay note above a generic interest;
- provider context still bounded and consent-gated;
- existing durable persistence, user isolation, and selective deletion.

## Limitations

This is lexical multilingual retrieval, not cross-lingual semantic understanding. Shared entity and concept terms can match across languages, but it will not reliably infer that two unrelated-language paraphrases mean the same thing. A multilingual embedding model could improve that later, but only after measuring its RAM, CPU, latency, licensing and deployment cost against this deterministic baseline.

This change improves memory selection. It does not add a generative model, claim autonomous reasoning, or alter player-save data.
