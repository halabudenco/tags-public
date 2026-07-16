# TAGS i18n Backend Reference Module 1.0.5

Reference module for TAGS Backend 0.4.

It demonstrates:

- locale registry;
- translation key/value workflow;
- placeholder validation;
- fallback resolution;
- bundle compilation;
- release hashes;
- message-key based notifications/errors;
- FastAPI route contracts.

The pure service and tests run without PostgreSQL. `models.py` and `routes.py` are integration references for FastAPI + SQLAlchemy.


## Production composition

Use `LocalizationApplication.create()` instead of constructing `TranslationService` alone. It binds `TranslationReleaseManager.assert_edit_allowed` into every mutating service method. After a release snapshot is created, edits are frozen until `begin_next_release()` explicitly opens the next cycle.


## 1.0.5 hardening

- CLDR plural categories use Babel.
- Source updates mark dependent translations stale.
- Release bundles are precompiled immutable artifacts.
- Failed releases have an explicit recovery path.
- Admin route dependencies are deny-by-default.
- In-memory application is blocked in production.

See `../BACKEND-PRODUCTION-BOUNDARY.md`.
