# TAGS Localization Platform 1.0.5

## Correctness

- Backend plural selection now uses Unicode CLDR rules through Babel.
- Plural rules follow the locale of the selected fallback translation.
- Source-text changes automatically mark non-source translations `stale`.
- Release failure is a first-class transition and no longer blocks the next explicit edit cycle.
- Parallel release creation reports `RELEASE_IN_PROGRESS` before the generic freeze error.

## Reliability and production boundary

- All ORM timestamp defaults are timezone-aware.
- The in-memory domain service is protected by a process-local `RLock`.
- In-memory application construction is blocked in production by default.
- Admin API routes are deny-by-default and require explicit localization permissions.
- Bundle payloads are precompiled into immutable release artifacts.

## Frontend

- Public runtime exposes `prefetch(locale)` with in-flight request deduplication.
- Invalid `data-i18n-params` JSON is observable through the error callback/logging.
- Demo prefetches locale catalogs when the language selector is focused or hovered.

## Database

- Added automatic stale-propagation trigger.
- Added trigram/search indexes for source and translated values.
- Added release failure actor, reason and timestamp fields.
- Removed all `datetime.utcnow` defaults from SQLAlchemy models.
