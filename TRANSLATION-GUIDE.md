# Руководство по переводам

## Ключи

Новый код обязан использовать семантические ключи:

```text
nav.overview
common.save
notification.media_application.approved
error.permission_denied
```

`legacy.*` используется только для постепенной миграции текущего HTML-прототипа.

## Переменные

Используются именованные параметры:

```text
Публикация {publicationId} восстановлена.
```

Перевод обязан сохранить тот же набор параметров. Редактор блокирует сохранение, если параметры потеряны или добавлены.

## Pluralization

Каталог может хранить объект ICU-категорий:

```json
{"one":"{count} публикация","few":"{count} публикации","many":"{count} публикаций","other":"{count} публикации"}
```

Категория выбирается через `Intl.PluralRules`.

## Уведомления и ошибки

Backend возвращает:

```json
{"message_key":"notification.publication.restored","message_params":{"publicationId":"..."}}
```

Готовая локализованная строка не должна быть единственным источником сообщения.

## Workflow

```text
draft -> reviewed -> published
```

Публичные приложения получают только published-переводы. При отсутствии значения используется fallback chain.

## Контент

Тексты материалов, публикаций и источников не переводятся автоматически интерфейсным каталогом. Их язык хранится как content language. Автоперевод контента — отдельная будущая функция.


## Пустой перевод

Явное значение `""` считается опубликованным переводом и означает намеренно не показывать текст. Оно не заменяется fallback. Использовать только для необязательных UI-элементов. Для сообщений с юридическим, security- или validation-смыслом пустой перевод должен блокироваться продуктовой политикой конкретного namespace.

## Plural messages

Plural dictionaries may use CLDR categories:

```text
zero | one | two | few | many | other
```

Do not assume that every language uses only `one` and `other`. The backend and public runtime select categories using locale-specific rules.
