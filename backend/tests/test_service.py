from tags_i18n.service import TranslationError, TranslationService


def build_service() -> TranslationService:
    service = TranslationService(source_locale="ru")
    service.add_locale("en", fallback=("ru",))
    service.add_locale("ro", fallback=("ru",))
    service.register_key(
        "notification.tag.rejected",
        "Тег «{tagName}» отклонён",
        namespace="notifications",
    )
    service.register_key(
        "search.results_count",
        "Найдено {count} публикаций",
        namespace="site.search",
    )
    return service


def test_fallback_and_interpolation() -> None:
    service = build_service()
    assert service.resolve("notification.tag.rejected", "en", {"tagName": "AI"}) == "Тег «AI» отклонён"
    service.set_value(
        "notification.tag.rejected",
        "en",
        "Tag “{tagName}” was rejected",
        status="published",
    )
    assert service.resolve("notification.tag.rejected", "en", {"tagName": "AI"}) == "Tag “AI” was rejected"


def test_placeholder_mismatch_is_rejected() -> None:
    service = build_service()
    try:
        service.set_value("notification.tag.rejected", "en", "Tag rejected", status="draft")
    except TranslationError as error:
        assert str(error) == "PLACEHOLDER_MISMATCH"
    else:
        raise AssertionError("Expected placeholder mismatch")


def test_bundle_contains_etag() -> None:
    service = build_service()
    bundle = service.compile_bundle("en", namespace="notifications")
    assert bundle["locale"] == "en"
    assert len(bundle["etag"]) == 64


def test_fallback_cycle_is_rejected() -> None:
    service = TranslationService(source_locale="ru")
    service.add_locale("en", fallback=("ru",))
    try:
        service.add_locale("ru", fallback=("en",))
    except TranslationError as error:
        assert str(error) == "FALLBACK_CYCLE"
    else:
        raise AssertionError("Expected fallback cycle")


def test_explicit_empty_translation_is_preserved() -> None:
    service = build_service()
    service.set_value(
        "notification.tag.rejected",
        "en",
        "",
        status="published",
    )
    assert service.resolve("notification.tag.rejected", "en", {"tagName": "AI"}) == ""
    bundle = service.compile_bundle("en", namespace="notifications")
    assert bundle["messages"]["notification.tag.rejected"] == ""
    assert service.coverage("en", namespace="notifications")["translated"] == 1


def test_cldr_plural_rules_for_russian_polish_and_arabic() -> None:
    service = TranslationService(source_locale="ru")
    service.add_locale("pl", fallback=("ru",))
    service.add_locale("ar", fallback=("ru",))
    service.register_key(
        "items.count",
        "{count} товар",
        namespace="common",
        placeholders=("count",),
    )
    service.set_value(
        "items.count",
        "ru",
        {"one": "{count} товар", "few": "{count} товара", "many": "{count} товаров", "other": "{count} товара"},
        status="published",
    )
    service.set_value(
        "items.count",
        "pl",
        {"one": "{count} element", "few": "{count} elementy", "many": "{count} elementów", "other": "{count} elementu"},
        status="published",
    )
    service.set_value(
        "items.count",
        "ar",
        {
            "zero": "صفر {count}",
            "one": "واحد {count}",
            "two": "اثنان {count}",
            "few": "قليل {count}",
            "many": "كثير {count}",
            "other": "آخر {count}",
        },
        status="published",
    )

    assert service.resolve("items.count", "ru", {"count": 1}) == "1 товар"
    assert service.resolve("items.count", "ru", {"count": 2}) == "2 товара"
    assert service.resolve("items.count", "ru", {"count": 5}) == "5 товаров"
    assert service.resolve("items.count", "ru", {"count": 21}) == "21 товар"
    assert service.resolve("items.count", "pl", {"count": 2}) == "2 elementy"
    assert service.resolve("items.count", "pl", {"count": 5}) == "5 elementów"
    assert service.resolve("items.count", "ar", {"count": 0}) == "صفر 0"
    assert service.resolve("items.count", "ar", {"count": 2}) == "اثنان 2"
    assert service.resolve("items.count", "ar", {"count": 11}) == "كثير 11"


def test_plural_rules_follow_the_selected_fallback_locale() -> None:
    service = TranslationService(source_locale="ru")
    service.add_locale("en", fallback=("ru",))
    service.register_key(
        "items.count",
        "{count} запись",
        namespace="common",
        placeholders=("count",),
    )
    service.set_value(
        "items.count",
        "ru",
        {"one": "{count} запись", "few": "{count} записи", "many": "{count} записей", "other": "{count} записи"},
        status="published",
    )
    assert service.resolve("items.count", "en", {"count": 2}) == "2 записи"


def test_source_update_marks_non_source_values_stale() -> None:
    service = build_service()
    service.set_value(
        "notification.tag.rejected",
        "en",
        "Tag “{tagName}” was rejected",
        status="published",
    )
    service.update_source(
        "notification.tag.rejected",
        "Тег «{tagName}» был отклонён",
    )
    entry = service.entries["notification.tag.rejected"]
    assert entry.statuses["ru"] == "published"
    assert entry.statuses["en"] == "stale"
    assert entry.values["ru"] == "Тег «{tagName}» был отклонён"


def test_bundle_cache_is_invalidated_by_mutation() -> None:
    service = build_service()
    first = service.compile_bundle("en", namespace="notifications")
    second = service.compile_bundle("en", namespace="notifications")
    assert first == second
    assert first is not second
    service.set_value(
        "notification.tag.rejected",
        "en",
        "Tag “{tagName}” was rejected",
        status="published",
    )
    third = service.compile_bundle("en", namespace="notifications")
    assert third["etag"] != first["etag"]


def test_in_memory_service_serializes_concurrent_mutations() -> None:
    from concurrent.futures import ThreadPoolExecutor

    service = TranslationService(source_locale="ru")
    service.add_locale("en", fallback=("ru",))
    for index in range(20):
        service.register_key(
            f"concurrent.key_{index}",
            "Значение",
            namespace="test.concurrent",
        )

    def write(index: int) -> None:
        service.set_value(
            f"concurrent.key_{index}",
            "en",
            f"Value {index}",
            status="published",
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(write, range(20)))

    assert all(
        service.entries[f"concurrent.key_{index}"].values["en"] == f"Value {index}"
        for index in range(20)
    )
