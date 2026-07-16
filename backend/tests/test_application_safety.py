from __future__ import annotations

from tags_i18n.application import LocalizationApplication


def test_in_memory_application_is_blocked_in_production(monkeypatch) -> None:
    monkeypatch.setenv("TAGS_ENV", "production")
    try:
        LocalizationApplication.create()
    except RuntimeError as error:
        assert str(error) == "IN_MEMORY_LOCALIZATION_DISABLED_IN_PRODUCTION"
    else:
        raise AssertionError("In-memory localization must be denied in production")


def test_in_memory_application_can_be_explicitly_enabled_for_diagnostics(monkeypatch) -> None:
    monkeypatch.setenv("TAGS_ENV", "production")
    app = LocalizationApplication.create(allow_in_memory_in_production=True)
    assert app.service.source_locale == "ru"
