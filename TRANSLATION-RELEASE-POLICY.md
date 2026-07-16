# Translation Release and Freeze Policy

## Workflow

```text
editing cycle open
→ draft snapshot
→ approved
→ published/frozen
→ begin next editing cycle
```

## Enforcement

`TranslationReleaseManager` binds a mutation guard directly into `TranslationService`.
After a release snapshot is created, these methods are blocked automatically:

- `set_value()`;
- `register_key()`;
- `add_locale()`.

A caller cannot bypass the freeze by invoking the service directly. After publication, an authorized command must call `begin_next_release()` before any new translation edit.

## Immutability

- Release items are deep immutable JSON snapshots.
- Draft and approved snapshots never change after creation.
- Published snapshots never change.
- Corrections are made through a new release based on `base_release_id`.
- Deterministic input produces the same bundle hash.

## Audit

The system records separately:

- value changes;
- review and approval;
- editing-cycle opening;
- release creation;
- release approval;
- release publication;
- release superseding;
- actor, reason, timestamp and immutable bundle hash.

## Release gates

1. placeholder validation;
2. fallback graph validation;
3. unknown-key check;
4. deterministic bundle check;
5. namespace coverage report;
6. OpenAPI/route alignment;
7. exact ORM/SQL parity;
8. immutable snapshot creation;
9. backend and runtime regression tests.


## Failed publication

A failed release remains immutable and records actor, timestamp and reason. The next edit cycle must be opened explicitly and is based on the last successfully published release.
