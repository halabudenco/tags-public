# Bundle compilation and delivery

Release snapshots precompile deterministic bundles grouped by locale and namespace.

Production flow:

```text
create release snapshot
→ validate placeholders and coverage
→ compile immutable bundles
→ approve
→ upload artifacts to object storage
→ publish release pointer
→ serve through CDN with immutable cache headers
```

Public bundle requests must not iterate over the full translation catalog. They should read the precompiled artifact identified by release, locale and namespace.

Recommended headers:

```text
ETag: <sha256>
Cache-Control: public, max-age=31536000, immutable
```

The mutable `current release` pointer must use a short cache lifetime or explicit invalidation.
