from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
from threading import RLock
from typing import Any, Callable, Mapping

from babel import Locale, UnknownLocaleError

_PLACEHOLDER_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
MutationGuard = Callable[[str, Mapping[str, Any]], None]


class TranslationError(ValueError):
    pass


@dataclass(slots=True)
class LocaleDefinition:
    code: str
    fallback: tuple[str, ...] = ()
    enabled: bool = True
    direction: str = "ltr"


@dataclass(slots=True)
class TranslationEntry:
    key: str
    source: str
    namespace: str
    source_hash: str
    placeholders: tuple[str, ...] = ()
    required: bool = True
    values: dict[str, Any] = field(default_factory=dict)
    statuses: dict[str, str] = field(default_factory=dict)


class TranslationService:
    """Thread-safe, in-memory reference implementation.

    The service is safe for concurrent access inside one Python process. It is
    deliberately *not* a distributed source of truth: production deployments
    with multiple workers must use PostgreSQL-backed repositories and database
    transactions. ``LocalizationApplication`` blocks accidental in-memory use
    when ``TAGS_ENV=production``.

    A release manager may install a mutation guard. The guard is invoked by all
    public catalog mutation methods, so release freeze cannot be bypassed by
    calling ``set_value``, ``register_key``, ``update_source`` or ``add_locale``
    directly.
    """

    def __init__(self, *, source_locale: str = "ru") -> None:
        self.source_locale = source_locale
        self.locales: dict[str, LocaleDefinition] = {
            source_locale: LocaleDefinition(source_locale)
        }
        self.entries: dict[str, TranslationEntry] = {}
        self._mutation_guard: MutationGuard | None = None
        self._lock = RLock()
        self._generation = 0
        self._bundle_cache: dict[tuple[int, str, str | None], dict[str, Any]] = {}

    @property
    def mutation_lock(self) -> RLock:
        return self._lock

    def set_mutation_guard(self, guard: MutationGuard | None) -> None:
        with self._lock:
            self._mutation_guard = guard

    def add_locale(
        self,
        code: str,
        *,
        fallback: tuple[str, ...] = (),
        direction: str = "ltr",
        enabled: bool = True,
    ) -> None:
        with self._lock:
            self._assert_mutation_allowed("locale.add", {"locale": code})
            if direction not in {"ltr", "rtl"}:
                raise TranslationError("INVALID_DIRECTION")
            previous = self.locales.get(code)
            self.locales[code] = LocaleDefinition(code, fallback, enabled, direction)
            try:
                self._validate_fallback_graph()
            except Exception:
                if previous is None:
                    self.locales.pop(code, None)
                else:
                    self.locales[code] = previous
                raise
            self._touch()

    def register_key(
        self,
        key: str,
        source: str,
        *,
        namespace: str,
        placeholders: tuple[str, ...] | None = None,
        required: bool = True,
    ) -> None:
        with self._lock:
            self._assert_mutation_allowed(
                "translation_key.register",
                {"key": key, "namespace": namespace},
            )
            found = tuple(sorted(set(_PLACEHOLDER_RE.findall(source))))
            expected = tuple(sorted(set(placeholders or found)))
            if found != expected:
                raise TranslationError("SOURCE_PLACEHOLDER_MISMATCH")
            self.entries[key] = TranslationEntry(
                key=key,
                source=source,
                namespace=namespace,
                source_hash=_hash_text(source),
                placeholders=expected,
                required=required,
                values={self.source_locale: source},
                statuses={self.source_locale: "published"},
            )
            self._touch()

    def update_source(
        self,
        key: str,
        source: str,
        *,
        placeholders: tuple[str, ...] | None = None,
    ) -> None:
        """Update source text and automatically mark dependent values stale."""
        with self._lock:
            self._assert_mutation_allowed(
                "translation_key.source_update",
                {"key": key},
            )
            entry = self.entries.get(key)
            if entry is None:
                raise TranslationError("UNKNOWN_TRANSLATION_KEY")

            found = tuple(sorted(set(_PLACEHOLDER_RE.findall(source))))
            expected = tuple(sorted(set(placeholders or found)))
            if found != expected:
                raise TranslationError("SOURCE_PLACEHOLDER_MISMATCH")

            new_hash = _hash_text(source)
            if entry.source_hash == new_hash and entry.source == source:
                return

            entry.source = source
            entry.source_hash = new_hash
            entry.placeholders = expected
            entry.values[self.source_locale] = source
            entry.statuses[self.source_locale] = "published"

            for locale in tuple(entry.values):
                if locale != self.source_locale:
                    entry.statuses[locale] = "stale"
            self._touch()

    def set_value(self, key: str, locale: str, value: Any, *, status: str = "draft") -> None:
        with self._lock:
            self._assert_mutation_allowed(
                "translation_value.set",
                {"key": key, "locale": locale, "status": status},
            )
            if key not in self.entries:
                raise TranslationError("UNKNOWN_TRANSLATION_KEY")
            if locale not in self.locales:
                raise TranslationError("UNKNOWN_LOCALE")
            if status not in {"draft", "in_review", "published", "stale"}:
                raise TranslationError("INVALID_TRANSLATION_STATUS")
            self._validate_placeholders(self.entries[key], value)
            self.entries[key].values[locale] = deepcopy(value)
            self.entries[key].statuses[locale] = status
            self._touch()

    def resolve(self, key: str, locale: str, params: Mapping[str, Any] | None = None) -> str:
        with self._lock:
            if key not in self.entries:
                return f"⟦{key}⟧"
            entry = self.entries[key]
            params = params or {}
            value: Any = None
            selected_locale = self.source_locale
            for candidate in self.fallback_chain(locale):
                if candidate in entry.values:
                    value = deepcopy(entry.values[candidate])
                    selected_locale = candidate
                    break
            if value is None:
                value = entry.source
                selected_locale = self.source_locale

            if isinstance(value, dict):
                count = _decimal_count(params.get("count", 0))
                category = _plural_category(selected_locale, count)
                value = value.get(category, value.get("other", next(iter(value.values()), "")))

            return _PLACEHOLDER_RE.sub(
                lambda match: str(params.get(match.group(1), match.group(0))),
                str(value),
            )

    def fallback_chain(self, locale: str) -> tuple[str, ...]:
        with self._lock:
            result: list[str] = []
            seen: set[str] = set()

            def visit(code: str) -> None:
                if code in seen:
                    return
                seen.add(code)
                result.append(code)
                definition = self.locales.get(code)
                if definition:
                    for fallback in definition.fallback:
                        visit(fallback)

            visit(locale)
            visit(self.source_locale)
            return tuple(result)

    def compile_bundle(self, locale: str, *, namespace: str | None = None) -> dict[str, Any]:
        """Compile a deterministic bundle with generation-based memoization."""
        with self._lock:
            cache_key = (self._generation, locale, namespace)
            cached = self._bundle_cache.get(cache_key)
            if cached is not None:
                return deepcopy(cached)

            messages: dict[str, Any] = {}
            for key, entry in sorted(self.entries.items()):
                if namespace and entry.namespace != namespace:
                    continue
                for candidate in self.fallback_chain(locale):
                    if candidate not in entry.values:
                        continue
                    value = entry.values[candidate]
                    status = entry.statuses.get(candidate)
                    if candidate == self.source_locale or status == "published":
                        messages[key] = deepcopy(value)
                        break
                else:
                    messages[key] = entry.source

            payload = {
                "schemaVersion": "1.0.0",
                "locale": locale,
                "namespace": namespace,
                "messages": messages,
            }
            canonical = json.dumps(
                payload,
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            )
            payload["etag"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            self._bundle_cache[cache_key] = deepcopy(payload)
            return deepcopy(payload)

    def coverage(self, locale: str, *, namespace: str | None = None) -> dict[str, int]:
        with self._lock:
            entries = [
                entry for entry in self.entries.values()
                if (not namespace or entry.namespace == namespace) and entry.required
            ]
            translated = sum(1 for entry in entries if locale in entry.values)
            return {
                "total": len(entries),
                "translated": translated,
                "missing": len(entries) - translated,
            }

    def _touch(self) -> None:
        self._generation += 1
        self._bundle_cache.clear()

    def _assert_mutation_allowed(self, action: str, context: Mapping[str, Any]) -> None:
        if self._mutation_guard is not None:
            self._mutation_guard(action, context)

    def _validate_placeholders(self, entry: TranslationEntry, value: Any) -> None:
        values = value.values() if isinstance(value, dict) else (value,)
        for item in values:
            if item == "":
                continue
            actual = tuple(sorted(set(_PLACEHOLDER_RE.findall(str(item)))))
            if actual != entry.placeholders:
                raise TranslationError("PLACEHOLDER_MISMATCH")

    def _validate_fallback_graph(self) -> None:
        visiting: set[str] = set()
        visited: set[str] = set()

        def dfs(code: str) -> None:
            if code in visiting:
                raise TranslationError("FALLBACK_CYCLE")
            if code in visited:
                return
            visiting.add(code)
            for fallback in self.locales.get(code, LocaleDefinition(code)).fallback:
                if fallback not in self.locales:
                    raise TranslationError("UNKNOWN_FALLBACK_LOCALE")
                dfs(fallback)
            visiting.remove(code)
            visited.add(code)

        for code in self.locales:
            dfs(code)


def _hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _decimal_count(value: Any) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return Decimal(0)


def _plural_category(locale: str, count: Decimal) -> str:
    normalized = locale.replace("-", "_")
    try:
        return str(Locale.parse(normalized).plural_form(count))
    except (UnknownLocaleError, ValueError):
        language = normalized.split("_", 1)[0]
        try:
            return str(Locale.parse(language).plural_form(count))
        except (UnknownLocaleError, ValueError):
            return "other"
