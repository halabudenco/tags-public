# TAGS Localization Platform 1.0.5

## Результат

Пакет добавляет единый i18n-слой для админки и контракт для публичного сайта.

- язык интерфейса отделён от языка публикаций и материалов;
- встроены RU, EN, ES и PT-BR;
- все 386 обязательных интерфейсных ключей переведены на четыре языка;
- 326 runtime/data строк зарегистрированы для ручной классификации и не подменяют редакционный контент автоматически;
- новые видимые строки автоматически обнаруживаются;
- пользовательские переводы сохраняются, импортируются и экспортируются;
- новые языки добавляются через интерфейс без изменения кода;
- placeholders и plural forms поддерживаются и валидируются;
- notifications/errors поддерживают `message_key + message_params`;
- подготовлены PostgreSQL schema, Localization API и adapter для публичного сайта.

## Админка

В `TAGS-Admin-Prototype-1.1.5-i18n.html` добавлены:

- переключатель языка в верхней панели;
- редактор в разделе `Система → Языки и локализация`;
- поиск и фильтры;
- draft/published status;
- import/export JSON;
- добавление locale;
- coverage scan;
- fallback chain;
- runtime translation of newly rendered modals, notifications and messages.

## Состав

- `TAGS-Admin-Prototype-1.1.5-i18n.html`
- `locales/registry.json`
- `locales/ru.json`
- `locales/en.json`
- `locales/es.json`
- `locales/pt-BR.json`
- `locales/catalog.schema.json`
- `translations-template.csv`
- `public-site/tags-i18n.js`
- `public-site/example.html`
- `database/i18n-schema.sql`
- `api/openapi-i18n.yaml`
- `I18N-ARCHITECTURE.md`
- `TRANSLATION-GUIDE.md`
- `MIGRATION-PLAN.md`
- `tools/i18n-lint.py`
- `tools/extract-source-catalog.py`
- `reports/coverage-report.json`
- `reports/chromium-report.json`
- `reports/validation-report.md`

## Правило контента

Переключение `interface_locale` не переводит тексты публикаций, материалов, источников и имена. Для контента используются отдельные `content_languages`; будущий автоперевод контента должен быть отдельным модулем.


## Дополнения Localization Platform

- `backend/` — reference FastAPI/SQLAlchemy module и unit tests.
- `database/i18n-schema-v2.sql` — release/version/content translation schema.
- `bundles/` — compiled locale/namespace bundles с ETag.
- `releases/` — immutable release manifest.
- `xliff/` — пример XLIFF 1.2.
- `locales/zz-ZZ.json` — pseudo-locale для UI QA.
- `public-site/Public-Site-I18n-Demo.html` — отделение UI locale от content language.
- `reports/full-validation-report.*` — итоговая проверка.


## Translation releases

See `TRANSLATION-RELEASE-POLICY.md` for immutable releases, approval audit and freeze rules.


## 1.0.5 backend correctness and production boundary

The production composition root binds the immutable release guard directly into all translation write methods. The package contains one canonical `manifest.json`; suffixed historical manifests are not shipped.


## 1.0.5 backend hardening

This release adds CLDR plural rules, timezone-aware ORM defaults, stale propagation, failed-release recovery, route-level RBAC, precompiled release bundles and production in-memory safeguards.

See:

- `BACKEND-PRODUCTION-BOUNDARY.md`
- `BUNDLE-DELIVERY.md`
- `RICH-TEXT-SECURITY.md`
- `RELEASE-NOTES-1.0.5.md`
