from dataclasses import FrozenInstanceError

from tags_i18n.release import TranslationReleaseManager
from tags_i18n.service import TranslationError, TranslationService


def build_manager() -> TranslationReleaseManager:
    service = TranslationService(source_locale="ru")
    service.add_locale("en", fallback=("ru",))
    service.register_key("common.save", "Сохранить", namespace="common")
    service.register_key("site.search.empty", "Ничего не найдено", namespace="site.search")
    service.set_value("common.save", "en", "Save", status="published")
    return TranslationReleaseManager(service)


def publish_first_release(manager: TranslationReleaseManager):
    release = manager.create_release(actor_id="author")
    manager.approve_release(release.release_id, actor_id="reviewer")
    return manager.publish_release(release.release_id, actor_id="publisher")


def test_release_hash_is_deterministic() -> None:
    first = build_manager().create_release(actor_id="u1")
    second = build_manager().create_release(actor_id="u1")
    assert first.bundle_hash == second.bundle_hash
    assert first.items == second.items


def test_release_payload_is_deeply_immutable() -> None:
    service = TranslationService(source_locale="ru")
    service.add_locale("en", fallback=("ru",))
    service.register_key("count", "{count}", namespace="common", placeholders=("count",))
    service.set_value(
        "count",
        "en",
        {"one": "One {count}", "other": "Many {count}"},
        status="published",
    )
    manager = TranslationReleaseManager(service)
    release = manager.create_release(actor_id="u1")
    item = next(item for item in release.items if item.key == "count" and item.locale == "en")
    mutated_copy = item.value
    mutated_copy["one"] = "HACKED"
    assert item.value["one"] == "One {count}"
    try:
        item.value_json = '"HACKED"'
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("ReleaseItem must be frozen")


def test_service_mutations_are_blocked_after_snapshot_creation() -> None:
    manager = build_manager()
    manager.create_release(actor_id="author")
    for mutate in (
        lambda: manager.service.set_value("common.save", "en", "Changed"),
        lambda: manager.service.register_key("new.key", "Новый", namespace="common"),
        lambda: manager.service.add_locale("es", fallback=("ru",)),
    ):
        try:
            mutate()
        except TranslationError as error:
            assert str(error) == "TRANSLATION_RELEASE_FROZEN"
        else:
            raise AssertionError("Mutation must be blocked while release is frozen")


def test_next_release_cycle_is_required_before_editing() -> None:
    manager = build_manager()
    first = publish_first_release(manager)
    try:
        manager.service.set_value("common.save", "en", "Save v2", status="published")
    except TranslationError as error:
        assert str(error) == "TRANSLATION_RELEASE_FROZEN"
    else:
        raise AssertionError("Direct set_value must be guarded")

    manager.begin_next_release(actor_id="author")
    manager.service.set_value("common.save", "en", "Save v2", status="published")
    second = manager.create_release(actor_id="author")
    assert second.bundle_hash != first.bundle_hash
    assert second.base_release_id == first.release_id
    assert manager.export_release(first.release_id)["bundle_hash"] == first.bundle_hash


def test_published_release_is_immutable_and_frozen() -> None:
    manager = build_manager()
    published = publish_first_release(manager)
    assert published.status == "published"
    assert published.approved_by == "reviewer"
    assert published.published_by == "publisher"
    assert published.frozen_at is not None
    try:
        manager.assert_edit_allowed()
    except TranslationError as error:
        assert str(error) == "TRANSLATION_RELEASE_FROZEN"
    else:
        raise AssertionError("Published release must be frozen")


def test_release_audit_tracks_complete_workflow() -> None:
    manager = build_manager()
    first = publish_first_release(manager)
    manager.begin_next_release(actor_id="author")
    assert [item.action for item in manager.audit] == [
        "translation.release_created",
        "translation.release_approved",
        "translation.release_published",
        "translation.release_edit_cycle_opened",
    ]
    assert manager.frozen_release_id == first.release_id


def test_coverage_by_namespace() -> None:
    manager = build_manager()
    service = manager.service
    assert service.coverage("en", namespace="common") == {
        "total": 1,
        "translated": 1,
        "missing": 0,
    }
    assert service.coverage("en", namespace="site.search") == {
        "total": 1,
        "translated": 0,
        "missing": 1,
    }


def test_production_application_binds_guard() -> None:
    from tags_i18n.application import LocalizationApplication

    application = LocalizationApplication.create(source_locale="ru")
    application.service.register_key("common.save", "Сохранить", namespace="common")
    application.releases.create_release(actor_id="author")
    try:
        application.service.set_value("common.save", "ru", "Сберечь", status="published")
    except TranslationError as error:
        assert str(error) == "TRANSLATION_RELEASE_FROZEN"
    else:
        raise AssertionError("Production composition must enforce release freeze")


def test_failed_release_can_open_next_edit_cycle() -> None:
    manager = build_manager()
    release = manager.create_release(actor_id="author")
    failed = manager.fail_release(
        release.release_id,
        actor_id="publisher",
        reason="Object storage unavailable",
    )
    assert failed.status == "failed"
    assert failed.failed_by == "publisher"
    assert failed.failure_reason == "Object storage unavailable"
    manager.begin_next_release(actor_id="author")
    manager.service.set_value("common.save", "en", "Save retry", status="published")
    retry = manager.create_release(actor_id="author")
    assert retry.base_release_id is None
    assert retry.status == "draft"


def test_release_contains_precompiled_immutable_bundles() -> None:
    manager = build_manager()
    release = manager.create_release(actor_id="author")
    bundle = manager.get_bundle(release.release_id, locale="en", namespace="common")
    assert bundle["release"] == release.release_id
    assert bundle["messages"]["common.save"] == "Save"
    original_etag = bundle["etag"]
    bundle["messages"]["common.save"] = "HACKED"
    fresh = manager.get_bundle(release.release_id, locale="en", namespace="common")
    assert fresh["messages"]["common.save"] == "Save"
    assert fresh["etag"] == original_etag


def test_release_in_progress_is_reported_before_freeze_error() -> None:
    manager = build_manager()
    manager.create_release(actor_id="author")
    try:
        manager.create_release(actor_id="author")
    except TranslationError as error:
        assert str(error) == "RELEASE_IN_PROGRESS"
    else:
        raise AssertionError("Parallel release must be rejected")
