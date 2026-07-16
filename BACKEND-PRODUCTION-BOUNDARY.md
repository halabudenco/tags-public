# Backend Production Boundary

## In-memory reference

`TranslationService` and `TranslationReleaseManager` are reference domain implementations for:

- unit tests;
- deterministic bundle compilation;
- offline tooling;
- single-process diagnostics.

They use an `RLock` and are safe against concurrent threads inside one process. They are **not** a distributed source of truth across multiple Uvicorn/Gunicorn workers.

`LocalizationApplication.create()` refuses to construct the in-memory application when:

```text
TAGS_ENV=production
```

unless an explicit diagnostic override is passed.

## Production implementation

Production routes must use PostgreSQL-backed repositories with:

- transactions;
- optimistic version checks;
- `SELECT ... FOR UPDATE` for release transitions;
- structured audit;
- immutable release items;
- outbox events;
- precompiled bundle artifacts in object storage;
- deny-by-default authorization dependencies.

The reference FastAPI routes remain explicit integration contracts. They return `501` after authorization until repository wiring is implemented.
