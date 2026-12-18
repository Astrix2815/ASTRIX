# Dig / Museum / Index catalog data workflow

## Supported scope

The canonical catalog covers **HSR, GI, WUWA, ZZZ and AE**. Honkai Impact 3rd is intentionally excluded. The Index includes the verified Arknights: Endfield Version 1.7 roster (36 operators and 87 armaments); optional lore, rarity and artwork fields can be enriched later without blocking CI. ASTRIX Curios (CUR-001 through CUR-030) are original ASTRIX collection entries and are not third-party game relic sets.

## Data ownership and storage

- Player progression and player saves remain in the existing Neon-backed save layer.
- The cross-game catalog remains version-controlled source data and bundled artwork. Updating the JSON roster/description files or adding artwork under the supported asset folders changes the registry signature; the shared catalog is rebuilt on the next registry refresh (and is also loaded on Railway restart). Do not migrate it into the player-save database or introduce a second catalog store without a separate architecture review.
- Catalog IDs are metadata for stable cross-game references. Existing player-save dictionary keys and explicit ASTRIX Curio IDs remain unchanged.
- A catalog update must not rewrite ownership, fragments, displayed exhibits, pity, currencies or reward history.

## Safe update procedure

1. Update the relevant curated catalog data and artwork in a dedicated branch.
2. Give every new entry a game code, canonical display name, category, rarity where applicable, concise verified description and artwork path.
3. Add known aliases and localized names as data fields; do not replace canonical display names with translations.
4. For game rosters, update `museum/data/game_rosters.json` with the game's version, character names and armament names. For verified weapon descriptions, update `museum/data/weapon_descriptions.json`. Missing descriptions, rarity and artwork are allowed while the names are known.
6. Preserve existing CUR-### IDs. For game entries, the registry derives a game/category-scoped `canonical_id`.
7. Run the complete test suite and the offline catalog audit: python scripts/audit_dig_museum_index.py
8. Review duplicate IDs/names and entry counts. Missing artwork and optional descriptive metadata are reported for later enrichment but do not block CI. Use --strict-artwork only when every item in the changed scope is expected to have local artwork.
9. Verify Index and Museum on desktop and saved Phone Mode, including long names, localized text, search aliases, no-result states and artwork fallbacks.
10. Merge only after CI and performance benchmarks pass. Deploy separately and verify Railway health and logs.

## Catalog audit output

The offline audit reports per-game/category counts, duplicate/missing metadata findings and missing artwork. It does not scrape third-party APIs or silently invent data. New game patches should be reconciled against authoritative in-game or official publisher information before adding entries. The Endfield roster and weapon list are versioned explicitly; after the next catalog/code deployment, the new source data is loaded into the shared Index automatically.

## Search behavior

Index and Museum share one offline search implementation. Exact and prefix matches rank first, followed by substring, token and typo-tolerant matches. Search metadata may include aliases, localized names, tags and search terms. A–Z / Z–A remains the default ordering when no search query is active.
