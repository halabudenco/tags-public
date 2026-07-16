# Review fixes — TAGS Localization Platform 1.0.5

The second external engineering review was evaluated point by point.

## Fixed

1. CLDR plural categories instead of `one/other` only.
2. Timezone-aware ORM timestamps.
3. Clear `release` variable naming in release-state checks.
4. Explicit failed-release transition and recovery path.
5. Process-local thread safety and production in-memory guard.
6. Automatic stale status after source-text changes.
7. Public locale prefetch and visible parameter parse errors.
8. Deny-by-default RBAC dependencies on every admin route.
9. Precompiled immutable release bundles.
10. PostgreSQL search indexes.

## Classified, not treated as defects

- The compact code style is a maintainability preference, not a runtime defect.
- Rich HTML translations remain intentionally unsupported; the security policy documents the allowed future approach.
- Full PostgreSQL repository wiring remains a separate implementation milestone. Reference routes cannot be deployed accidentally because authorization is closed and handlers remain explicit `501` integration points.
