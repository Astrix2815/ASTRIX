# ASTRIX AI 9.0 — Cross-Lingual Semantic Memory

## Scope
This first AI 9.0 increment improves retrieval of explicitly saved user preferences across ASTRIX's nine supported languages. It adds no embedding model, network dependency, paid API, database migration, or player-save change.

## Concept bridge
A bounded, curated lexicon maps clear preference phrases to stable concept identifiers, including:
- concise vs. detailed responses;
- preferred reply language;
- casual vs. formal tone;
- examples and step-by-step explanations;
- avoiding emoji.

The same concept extractor runs against both the current query and saved note. This lets an English memory such as "Prefer concise answers" match a Vietnamese request such as "hãy trả lời ngắn gọn", without relying on a shared surface word.

## Retrieval scoring
Existing IDF-weighted lexical ranking remains intact. A concept match adds a separate, bounded relevance signal. A concept is never inferred from a generic single word; phrases must match curated variants. If neither lexical terms nor a supported concept match, retrieval still returns no memory.

## Privacy
- Long-term memory remains explicit opt-in.
- Provider sharing remains separately consent-gated and off by default.
- Memory remains isolated by guild and user.
- No conversation transcript is automatically ingested.
- Existing per-user limits, context bounds, secret rejection and selective deletion remain unchanged.
- No player-save schema or game progression is modified.

## User-directed correction
A player can replace one saved note without deleting unrelated memories:
- `a community memory update <id> <kind> <new note>`
- The operation is scoped to the caller's own (guild, user) memory namespace, requires memory opt-in, applies the same length and secret checks as saving, and updates only the selected row.
- A different user's memory ID cannot be used to edit their note. The bot does not automatically overwrite contradictory memories.

## Evaluation
Regression tests cover cross-language matches for the concise-answer concept in all nine supported locales, English/Vietnamese, English/Spanish, English/Korean, English/French and English/Japanese pairs, plus concept separation and unrelated-query rejection.

## Limitations
This is a deterministic concept lexicon, not general semantic understanding or a multilingual embedding model. It only bridges phrases represented in the curated vocabulary. It does not translate arbitrary sentences or infer unstated preferences. Future expansion must be driven by anonymized aggregate test failures and reviewed phrase additions, not by collecting player transcripts.
