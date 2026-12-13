# ASTRIX Art Production Library

This directory tracks the original ASTRIX Astral Fantasy Hybrid art production.

## Art direction
- Style: Astral Fantasy Hybrid.
- Palette: #10111B, #191B2B, #9B7BFF, #55C8E8, #C9A45C, #C6D0E2, #F3F1FF.
- One asset per image; no production collages.
- Curios and Geodes: square 1:1.
- Equipment key art: 4:3 or 16:9.
- Individual equipment pieces: square 1:1.
- No text, logos, signatures, or watermarks in artwork.

## Runtime integration
- The Museum Index now includes the 30 original ASTRIX Curios in the existing Relics & Curios tab.
- Index grid/detail and the shared Curio artwork resolver use the exact item names and ID-prefixed filenames under `images/curios/`.
- The Geode Archive panel and Crack selection UI already resolve three fixed assets under `images/geodes/`:
  - `rough_geode.webp`
  - `astral_geode.webp`
  - `primordial_geode.webp`
- These catalogue entries are not inserted into the live reward pool. No drop rates, fragment logic, player saves, or purchase logic are changed.

## Asset import
The binary images are prepared in the companion `ASTRIX_GitHub_Artwork_Import.zip` package. Upload its `images/curios/` and `images/geodes/` folders to the repository root, preserving filenames. See `IMPORT_ARTWORK.md`.

The package images are concept-sheet crops, not final high-resolution approved artwork. Keep their registry status as concept imports until reviewed.

## Structure
- `curios/`: Curio production metadata, IDs CUR-001–CUR-030.
- `equipment-sets/`: 30 set concepts, IDs EQS-001–EQS-030.
- `geodes/`: Geode collection, GEO-001 onward.
- `registry/`: asset tracking and approval state.
