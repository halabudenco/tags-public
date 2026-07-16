# TAGS Localization Platform 1.0.4

## Fixed

- Release freeze is enforced inside `TranslationService` write methods.
- `LocalizationApplication` provides the production-safe composition root.
- A new editing cycle must be opened explicitly after publication.
- SQL and SQLAlchemy models match exactly for all localization tables.
- `TranslationReleaseAudit`, `bundle_hash`, `approved_*` and `frozen_at` are present in ORM and SQL.
- Schema parity regression now compares every table and every column exactly.
- Namespace coverage processes only real locale catalogs and ignores `registry.json` and `catalog.schema.json`.
- The package ships one canonical `manifest.json`.
- Internal validators target the actual admin artifact.

## Compatibility

The translation content release remains `1.0.2`; platform code version is `1.0.4`. Bundles are unchanged.
