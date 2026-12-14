# ASTRIX release process

The repository uses [Semantic Versioning](https://semver.org/). The current
release candidate version is recorded in the root `VERSION` file.

## Before the first public release

1. Review the current pre-release audit and close all release-blocking items.
2. Confirm the production Neon restore procedure with a real, isolated restore
   test. Unit tests with mocked PostgreSQL are not a production restore test.
3. Confirm that the artwork optimization plan preserves the original masters
   and verifies every generated derivative before changing runtime references.
4. Confirm the bot's one-replica deployment constraint remains enforced until
   cross-replica concurrency control is implemented.
5. Run the full GitHub Actions checks and verify the production deployment.

## Publishing a version

1. Update `VERSION` on a reviewed pull request.
2. Merge the version change to `main` after all required checks pass.
3. Create and push an annotated tag whose name is exactly `v<VERSION>`.
4. The `ASTRIX Release` workflow verifies the tag against `VERSION` and
   creates a GitHub Release with generated notes. Versions containing a hyphen
   (for example, `0.1.0-alpha.1`) are marked as prereleases.

Do not tag an unreviewed commit or publish a stable version while any
release-blocking audit item remains open. This workflow creates the release
only after a matching version tag is pushed; adding the workflow does not
publish a release by itself.
