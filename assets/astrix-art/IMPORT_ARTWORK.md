# Import ASTRIX artwork into the repository

The companion package contains the exact binary files expected by the runtime.

1. Download and extract `ASTRIX_GitHub_Artwork_Import.zip`.
2. In the `Astrix2815/ASTRIX` repository, upload the extracted `images/curios/` and `images/geodes/` folders to the repository root.
3. Preserve all filenames and folder paths exactly.
4. Commit the files to the same branch as this PR, or to `main` after merging the code.
5. Verify the raw URLs for one Curio and each Geode return HTTP 200.

The Curio Index integration is catalogue-only. It does not add these 30 Curios to the live Geode reward pool and does not modify user saves or economy logic.

The Geode panel already requests:
- `images/geodes/rough_geode.webp`
- `images/geodes/astral_geode.webp`
- `images/geodes/primordial_geode.webp`

Until the binary assets are uploaded, the code integration can be reviewed but the new artwork will not render in the deployed bot.
