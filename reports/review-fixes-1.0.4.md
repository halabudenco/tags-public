# Review fixes — TAGS Localization Platform 1.0.4

## Closed findings

1. **Release enforcement is now end-to-end.** `TranslationReleaseManager` installs a mutation guard directly into `TranslationService`. Direct calls to `set_value`, `register_key` and `add_locale` are blocked after an immutable snapshot is created.
2. **Explicit next-release workflow.** After publication, editing requires `begin_next_release()`. The next snapshot records `base_release_id`; unfinished draft/approved releases prevent a second parallel release.
3. **Deep snapshot immutability.** Release payloads are stored as canonical JSON strings. Access returns a fresh copy, so nested dict/list mutation cannot alter the release.
4. **ORM/SQL drift eliminated.** `TranslationRelease`, `TranslationReleaseAudit`, approval/freeze fields and foreign keys match `i18n-schema-v2.sql`.
5. **Full parity gate.** The regression test compares every localization table and every column exactly, plus critical foreign keys. It is no longer a three-table `issubset()` check.
6. **Coverage tool corrected.** Only JSON documents containing both `locale` and `messages` are treated as locale catalogs. `registry.json` and `catalog.schema.json` cannot appear as false locales.
7. **Release API lifecycle exposed.** FastAPI and OpenAPI both include create, approve, publish, supersede and next-edit-cycle endpoints.
8. **Manifest ambiguity removed.** The package ships one canonical `manifest.json` only.
9. **Validator drift removed.** Runtime, Chromium and admin tests target the actual 1.0.4 artifact.

## Regression results

- Backend pytest: 18 passed.
- Chromium: 17/17.
- Validation gates: all passed.
- Console errors: 0.
- Page errors: 0.
