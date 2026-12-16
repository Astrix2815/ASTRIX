# ASTRIX AI 10 — Evidence-First Quality Routing

## What changed

- Added a conservative factual-prompt classifier shared by the answer audit and runtime.
- Factual questions (including common English and Vietnamese forms, plus any explicit question) do not reach a remote model when repository grounding is empty.
- Casual social conversation remains eligible for the configured generative provider without game evidence.
- Added a second deterministic quality gate after generation. High-risk answers are rejected and the already available offline answer is retained.
- Kept all existing privacy boundaries: raw dialogue history remains opt-in, personal memory sharing remains separately opt-in, channel snapshots and player save data are not sent.
- Aligned `ASTRIX_AI_TIMEOUT` in `.env.example` with the code default of 3 seconds.

## Why two gates

The preflight gate avoids spending provider quota on unsupported factual prompts. The post-generation gate is defense in depth: it catches high-risk factual output even if a future caller bypasses preflight. Existing numeric/command verification remains in place when evidence is present.

## Runtime observability

The provider client retains at most 200 recent latency samples in process memory and reports nearest-rank p50/p95 plus the last sample. These are aggregate measurements only; request text, user IDs, guild IDs, and credentials are never recorded in the latency snapshot. They measure provider-call time, not total Discord end-to-end latency.

## Limits

This is a conservative heuristic gate, not a universal fact checker or full semantic router. Multilingual prompts with no question mark and unfamiliar factual phrasing may still need expanded intent coverage. High-risk means reject to fallback; medium-risk is observable but not automatically rejected to avoid suppressing useful explanations unnecessarily.

## Rollout safety

- No new provider, API key, paid model, database, or embedding model.
- No player-save schema or game-economy changes.
- No automatic external sharing of private conversation or memory.
- CI and performance workflow results are required before merge.
- Railway deployment remains a separate step after the PR is reviewed and merged.
