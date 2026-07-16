# Rich-text localization security policy

Current runtimes write translations through `textContent`, `placeholder` and `title`. Arbitrary translation HTML is not supported.

If rich messages are introduced later:

1. Do not add a generic `data-i18n-html` that assigns `innerHTML`.
2. Use a constrained token/component format such as `<link>...</link>`.
3. Validate tokens at write and release time.
4. Render only application-owned components.
5. If external HTML must ever be accepted, sanitize with a reviewed allowlist implementation such as DOMPurify and enforce CSP.
6. Translation authors must never be able to inject script, event-handler, style or arbitrary URL attributes.
