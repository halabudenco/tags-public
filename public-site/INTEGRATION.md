# Подключение i18n к публичному сайту

## 1. Подключение runtime

```js
import { TagsI18n } from './tags-i18n.js';

const i18n = new TagsI18n({
  defaultLocale: 'ru',
  fallbackLocale: 'ru',
  baseUrl: '/v1/i18n/bundles'
});

await i18n.init();
```

## 2. Разметка

```html
<a data-i18n="site.navigation.home"></a>
<input data-i18n-placeholder="site.search.placeholder">
```

## 3. Уведомления и ошибки

```js
label.textContent = i18n.notificationText(notification);
errorBox.textContent = i18n.errorText(apiError.error);
```

Backend возвращает `message_key` и `message_params`, а не готовую русскую строку.

## 4. Отдельный язык контента

```text
interface_locale: ro
content_languages: [ru, ro, en]
```

Нельзя использовать interface locale как фильтр контента.

## 5. SEO

Для public routes использовать locale prefix, hreflang, canonical и localized metadata. При отсутствии перевода публикации показывать оригинал с отметкой языка.


## Runtime 1.0.2

- `setLocale()` защищён sequence token: устаревший сетевой ответ не меняет язык.
- `load()` дедуплицирует одновременные запросы одной локали.
- Ошибки доступны через `onError` и `lastError`.
- Явный перевод `""` поддерживается и не заменяется fallback.
- При полном отказе каталогов UI остаётся работоспособным и показывает ключи, а ошибка логируется.
