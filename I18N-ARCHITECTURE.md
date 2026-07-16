# TAGS i18n Architecture 1.0

## 1. Разделение языков

TAGS хранит и применяет два независимых понятия:

- `interface_locale` — язык кнопок, меню, ошибок, уведомлений и системных сообщений;
- `content_languages` — языки публикаций, материалов и поиска.

Переключение интерфейса не переводит редакционный или пользовательский контент.

## 2. Источник переводов

Новый код использует семантические ключи:

```text
nav.overview
common.save
notification.media_application.approved
error.permission_denied
```

Текущий HTML-прототип поддерживается через `legacy.*`, построенные по исходной русской строке. Это миграционный слой, а не финальная backend-модель.

## 3. Fallback

Порядок разрешения сообщения:

1. пользовательский published/draft override текущего locale;
2. встроенный каталог текущего locale;
3. fallback locale;
4. русский source catalog;
5. сам ключ.

## 4. Параметры и числа

Используются именованные параметры:

```text
Публикация {publicationId} восстановлена.
```

Набор placeholders должен совпадать во всех переводах. Plural categories выбираются через `Intl.PluralRules`.

## 5. Уведомления и ошибки

Backend сохраняет и передаёт:

```json
{
  "message_key": "notification.publication.restored",
  "message_params": {"publicationId": "..."}
}
```

Готовая локализованная строка может присутствовать только как fallback, но не как единственный источник.

## 6. Translation workflow

```text
draft -> reviewed -> published
```

Публичный сайт получает только published values. Админка может предварительно показывать draft для редактора перевода.

## 7. Версионирование и cache

- каждый locale catalog имеет version/ETag;
- catalog может раздаваться через CDN;
- изменение published translation инвалидирует ETag;
- клиенты используют conditional requests;
- старые версии остаются в revision history.

## 8. Безопасность

- переводы по умолчанию являются plain text;
- HTML запрещён, кроме явно помеченных rich-text keys;
- rich text проходит allowlist sanitizer;
- placeholders валидируются;
- изменение/публикация переводов журналируется;
- переводчик не получает права менять исходный русский ключ или бизнес-данные.

## 9. Покрытие

В пакет включено:

- 386 обязательных интерфейсных ключей с RU/EN/ES/PT-BR переводами;
- 326 runtime/data строк, зарегистрированных для ручной классификации;
- автоматическое обнаружение новых видимых строк;
- CI/lint foundation для запрета незарегистрированных интерфейсных литералов.

## Backend plural rules

Server-side message rendering uses Unicode CLDR plural categories through Babel. The category is selected for the locale that supplied the resolved translation, including fallback translations. The supported categories are not limited to `one/other` and may include `zero`, `two`, `few` and `many`.

## Production boundary

The in-memory service is a reference domain implementation only. Production uses PostgreSQL transactions and precompiled release bundles in object storage/CDN. Admin routes are deny-by-default until the TAGS core authentication and repository dependencies are wired.

## Source changes and stale translations

Changing `source_text`/`source_hash` marks every non-source translation value `stale`. This is enforced both in the reference service and through a PostgreSQL trigger.
