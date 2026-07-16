from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Mapping

from .service import TranslationError, TranslationService


@dataclass(frozen=True, slots=True)
class ReleaseItem:
    key: str
    locale: str
    namespace: str
    value_json: str
    value_hash: str

    @property
    def value(self) -> Any:
        """Return a fresh copy, keeping the frozen snapshot deeply immutable."""
        return json.loads(self.value_json)


@dataclass(frozen=True, slots=True)
class ReleaseBundle:
    locale: str
    namespace: str
    payload_json: str
    etag: str

    @property
    def payload(self) -> dict[str, Any]:
        return json.loads(self.payload_json)


@dataclass(frozen=True, slots=True)
class TranslationRelease:
    release_id: str
    sequence: int
    status: str
    created_by: str
    created_at: str
    approved_by: str | None
    approved_at: str | None
    published_by: str | None
    published_at: str | None
    failed_by: str | None
    failed_at: str | None
    failure_reason: str | None
    frozen_at: str | None
    base_release_id: str | None
    items: tuple[ReleaseItem, ...]
    bundles: tuple[ReleaseBundle, ...]
    bundle_hash: str


@dataclass(frozen=True, slots=True)
class TranslationAuditRecord:
    action: str
    actor_id: str
    occurred_at: str
    release_id: str | None = None
    key: str | None = None
    locale: str | None = None
    before: Any = None
    after: Any = None
    reason: str | None = None


@dataclass(slots=True)
class TranslationReleaseManager:
    """Immutable release workflow with write-path enforcement.

    Snapshot creation precompiles deterministic locale/namespace bundles. In a
    production implementation those bundle artifacts are persisted to object
    storage by the publish transaction/worker and served directly through CDN.
    """

    service: TranslationService
    releases: list[TranslationRelease] = field(default_factory=list)
    audit: list[TranslationAuditRecord] = field(default_factory=list)
    frozen_release_id: str | None = None
    edit_cycle_open: bool = True
    editing_base_release_id: str | None = None

    def __post_init__(self) -> None:
        self.service.set_mutation_guard(self._guard_service_mutation)

    def begin_next_release(self, *, actor_id: str) -> None:
        with self.service.mutation_lock:
            if any(release.status in {"draft", "approved"} for release in self.releases):
                raise TranslationError("RELEASE_IN_PROGRESS")
            if self.edit_cycle_open:
                raise TranslationError("RELEASE_EDITING_ALREADY_OPEN")
            latest = self.releases[-1] if self.releases else None
            if latest is None or latest.status not in {"published", "superseded", "failed"}:
                raise TranslationError("RELEASE_STATE_CONFLICT")
            now = _now()
            self.edit_cycle_open = True
            self.editing_base_release_id = self.frozen_release_id
            self.audit.append(
                TranslationAuditRecord(
                    action="translation.release_edit_cycle_opened",
                    actor_id=actor_id,
                    occurred_at=now,
                    release_id=self.frozen_release_id,
                    after={"base_release_id": self.editing_base_release_id},
                )
            )

    def create_release(self, *, actor_id: str) -> TranslationRelease:
        with self.service.mutation_lock:
            if any(release.status in {"draft", "approved"} for release in self.releases):
                raise TranslationError("RELEASE_IN_PROGRESS")
            self.assert_edit_allowed()

            sequence = len(self.releases) + 1
            release_id = f"tr_{sequence:06d}"
            items = self._snapshot_items()
            bundles = self._compile_bundles(release_id, items)

            canonical = json.dumps(
                [
                    {
                        "key": item.key,
                        "locale": item.locale,
                        "namespace": item.namespace,
                        "value_json": item.value_json,
                        "value_hash": item.value_hash,
                    }
                    for item in items
                ],
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            bundle_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            now = _now()
            release = TranslationRelease(
                release_id=release_id,
                sequence=sequence,
                status="draft",
                created_by=actor_id,
                created_at=now,
                approved_by=None,
                approved_at=None,
                published_by=None,
                published_at=None,
                failed_by=None,
                failed_at=None,
                failure_reason=None,
                frozen_at=now,
                base_release_id=self.editing_base_release_id,
                items=items,
                bundles=bundles,
                bundle_hash=bundle_hash,
            )
            self.releases.append(release)
            self.edit_cycle_open = False
            self.audit.append(
                TranslationAuditRecord(
                    action="translation.release_created",
                    actor_id=actor_id,
                    occurred_at=now,
                    release_id=release_id,
                    after={
                        "bundle_hash": bundle_hash,
                        "items": len(items),
                        "bundles": len(bundles),
                        "base_release_id": self.editing_base_release_id,
                        "frozen_at": now,
                    },
                )
            )
            return release

    def approve_release(self, release_id: str, *, actor_id: str) -> TranslationRelease:
        with self.service.mutation_lock:
            release = self._require_release(release_id)
            if release.status != "draft":
                raise TranslationError("RELEASE_STATE_CONFLICT")
            now = _now()
            updated = _replace_release(
                release,
                status="approved",
                approved_by=actor_id,
                approved_at=now,
            )
            self._replace(updated)
            self.audit.append(
                TranslationAuditRecord(
                    action="translation.release_approved",
                    actor_id=actor_id,
                    occurred_at=now,
                    release_id=release_id,
                )
            )
            return updated

    def publish_release(self, release_id: str, *, actor_id: str) -> TranslationRelease:
        with self.service.mutation_lock:
            release = self._require_release(release_id)
            if release.status != "approved":
                raise TranslationError("RELEASE_STATE_CONFLICT")
            now = _now()
            updated = _replace_release(
                release,
                status="published",
                published_by=actor_id,
                published_at=now,
            )
            self._replace(updated)
            self.frozen_release_id = release_id
            self.edit_cycle_open = False
            self.audit.append(
                TranslationAuditRecord(
                    action="translation.release_published",
                    actor_id=actor_id,
                    occurred_at=now,
                    release_id=release_id,
                    after={
                        "bundle_hash": release.bundle_hash,
                        "bundle_etags": [bundle.etag for bundle in release.bundles],
                    },
                )
            )
            return updated

    def fail_release(self, release_id: str, *, actor_id: str, reason: str) -> TranslationRelease:
        """Mark a draft/approved release failed and keep editing explicitly frozen.

        A translator must call ``begin_next_release`` before making corrections.
        The next cycle bases itself on the last successfully published release.
        """
        with self.service.mutation_lock:
            release = self._require_release(release_id)
            if release.status not in {"draft", "approved"}:
                raise TranslationError("RELEASE_STATE_CONFLICT")
            if not reason.strip():
                raise TranslationError("REASON_REQUIRED")
            now = _now()
            updated = _replace_release(
                release,
                status="failed",
                failed_by=actor_id,
                failed_at=now,
                failure_reason=reason.strip(),
            )
            self._replace(updated)
            self.edit_cycle_open = False
            self.audit.append(
                TranslationAuditRecord(
                    action="translation.release_failed",
                    actor_id=actor_id,
                    occurred_at=now,
                    release_id=release_id,
                    reason=reason.strip(),
                )
            )
            return updated

    def supersede_release(self, release_id: str, *, actor_id: str, reason: str) -> TranslationRelease:
        with self.service.mutation_lock:
            release = self._require_release(release_id)
            if release.status not in {"draft", "approved"}:
                raise TranslationError("RELEASE_STATE_CONFLICT")
            if not reason.strip():
                raise TranslationError("REASON_REQUIRED")
            now = _now()
            updated = _replace_release(release, status="superseded")
            self._replace(updated)
            self.edit_cycle_open = True
            self.audit.append(
                TranslationAuditRecord(
                    action="translation.release_superseded",
                    actor_id=actor_id,
                    occurred_at=now,
                    release_id=release_id,
                    reason=reason,
                )
            )
            return updated

    def assert_edit_allowed(self) -> None:
        if not self.edit_cycle_open:
            raise TranslationError("TRANSLATION_RELEASE_FROZEN")

    def get_bundle(self, release_id: str, *, locale: str, namespace: str) -> dict[str, Any]:
        release = self._require_release(release_id)
        for bundle in release.bundles:
            if bundle.locale == locale and bundle.namespace == namespace:
                return bundle.payload
        raise TranslationError("BUNDLE_NOT_FOUND")

    def export_release(self, release_id: str) -> dict[str, Any]:
        release = self._require_release(release_id)
        return {
            "release_id": release.release_id,
            "sequence": release.sequence,
            "status": release.status,
            "created_by": release.created_by,
            "created_at": release.created_at,
            "approved_by": release.approved_by,
            "approved_at": release.approved_at,
            "published_by": release.published_by,
            "published_at": release.published_at,
            "failed_by": release.failed_by,
            "failed_at": release.failed_at,
            "failure_reason": release.failure_reason,
            "frozen_at": release.frozen_at,
            "base_release_id": release.base_release_id,
            "bundle_hash": release.bundle_hash,
            "bundles": [
                {
                    "locale": bundle.locale,
                    "namespace": bundle.namespace,
                    "etag": bundle.etag,
                }
                for bundle in release.bundles
            ],
            "items": [
                {
                    "key": item.key,
                    "locale": item.locale,
                    "namespace": item.namespace,
                    "value": item.value,
                    "value_hash": item.value_hash,
                }
                for item in release.items
            ],
        }

    def _snapshot_items(self) -> tuple[ReleaseItem, ...]:
        items: list[ReleaseItem] = []
        for key, entry in sorted(self.service.entries.items()):
            for locale in sorted(self.service.locales):
                if locale == self.service.source_locale:
                    value = entry.source
                    status = "published"
                else:
                    if entry.statuses.get(locale) != "published":
                        continue
                    value = entry.values.get(locale)
                    status = entry.statuses.get(locale)
                if status != "published":
                    continue
                value_json = json.dumps(
                    value,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
                items.append(
                    ReleaseItem(
                        key=key,
                        locale=locale,
                        namespace=entry.namespace,
                        value_json=value_json,
                        value_hash=hashlib.sha256(value_json.encode("utf-8")).hexdigest(),
                    )
                )
        return tuple(items)

    def _compile_bundles(
        self,
        release_id: str,
        items: tuple[ReleaseItem, ...],
    ) -> tuple[ReleaseBundle, ...]:
        grouped: dict[tuple[str, str], dict[str, Any]] = {}
        for item in items:
            grouped.setdefault((item.locale, item.namespace), {})[item.key] = item.value

        bundles: list[ReleaseBundle] = []
        for (locale, namespace), messages in sorted(grouped.items()):
            payload = {
                "schemaVersion": "1.0.0",
                "locale": locale,
                "namespace": namespace,
                "release": release_id,
                "messages": dict(sorted(messages.items())),
            }
            canonical = json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            etag = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            payload["etag"] = etag
            bundles.append(
                ReleaseBundle(
                    locale=locale,
                    namespace=namespace,
                    payload_json=json.dumps(
                        payload,
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    ),
                    etag=etag,
                )
            )
        return tuple(bundles)

    def _guard_service_mutation(self, action: str, context: Mapping[str, Any]) -> None:
        del action, context
        self.assert_edit_allowed()

    def _require_release(self, release_id: str) -> TranslationRelease:
        for release in self.releases:
            if release.release_id == release_id:
                return release
        raise TranslationError("RELEASE_NOT_FOUND")

    def _replace(self, updated: TranslationRelease) -> None:
        self.releases = [
            updated if release.release_id == updated.release_id else release
            for release in self.releases
        ]


def _replace_release(release: TranslationRelease, **changes: Any) -> TranslationRelease:
    values = {
        "release_id": release.release_id,
        "sequence": release.sequence,
        "status": release.status,
        "created_by": release.created_by,
        "created_at": release.created_at,
        "approved_by": release.approved_by,
        "approved_at": release.approved_at,
        "published_by": release.published_by,
        "published_at": release.published_at,
        "failed_by": release.failed_by,
        "failed_at": release.failed_at,
        "failure_reason": release.failure_reason,
        "frozen_at": release.frozen_at,
        "base_release_id": release.base_release_id,
        "items": release.items,
        "bundles": release.bundles,
        "bundle_hash": release.bundle_hash,
    }
    values.update(changes)
    return TranslationRelease(**values)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
