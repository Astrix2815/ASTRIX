# ASTRIX AI 6.0 — Code-Switch Retrieval v1

## Research basis

The ACL 2026 Findings paper "Code-Switching Information Retrieval: Benchmarks, Analysis, and the Limits of Current Retrievers" (Zeng et al.) evaluates mixed-language retrieval and reports that code-switching can reduce retrieval effectiveness by up to 27% across its CS-MTEB benchmark. It attributes part of the problem to divergence between embeddings for monolingual and code-switched text. This is direct evidence that "nine supported locales" is not the same as "mixed-language understanding".

Reference: https://aclanthology.org/2026.findings-acl.636/

Anthropic's context-engineering guidance recommends selecting a small, high-signal context rather than indiscriminately expanding prompts:
https://www.anthropic.com/research/effective-context-engineering-for-ai-agents

OWASP's 2026 prompt-injection guidance treats retrieved content and persistent memory as untrusted inputs and recommends architectural controls around what downstream actions model outputs may reach:
https://genai.owasp.org/llm2026/llm012026-prompt-injection/

## Change in this PR

ASTRIX repository retrieval previously normalized a query using only one locale. That assumes the detected or saved locale is a reliable proxy for every word in a message. It is not true for everyday Discord language such as:
- "cho minh biet astral geode cost bao nhieu"
- "how much la astral geode vay"
- "cuanto cuesta astral geode rn"
- "Astral Geode の price はいくら"

The retrieval tokenizer now creates a bounded set of normalization views:
1. detected language of the current message;
2. player's configured reply locale;
3. the nine supported locale normalizers.

It merges the resulting token streams and deduplicates terms before BM25 scoring. Deduplication matters: one concept recognized by several normalizers must not artificially multiply its term frequency. Original game/entity terms are retained; no machine translation or external service is called.

## Performance and safety boundaries

- No network access, API key, model download, embedding model, new dependency or external vector database.
- The existing bounded BM25 index cache remains in use.
- Query normalization is bounded to nine short locale views.
- Existing source labels and abstention threshold remain unchanged.
- Retrieval output is still repository-grounded evidence, not proof that a generated answer is correct.
- Retrieved content remains untrusted data; it must never override system policy or authorize tools.

## Evaluation

The deterministic golden set now includes mixed-language examples in addition to one-language-per-locale cases. Regression tests check that the retrieval result remains the authoritative Astral Geode config entry and that alias expansion does not duplicate BM25 term frequency.

The retrieval benchmark measures ranking and abstention only. It does not claim to measure answer faithfulness or general reasoning. Next evaluation work should add:
- multi-turn conversational queries with pronouns and corrections;
- slang/typo variants collected from opt-in synthetic test cases;
- adversarial prompt-injection documents;
- answer-level faithfulness checks against cited source facts;
- latency and memory overhead budgets.

## Important limitation

This is a retrieval robustness improvement, not a generative language model. It helps the offline assistant find relevant facts when a query mixes supported languages; it does not create open-ended reasoning or fluent generation by itself.
