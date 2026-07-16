# Migration Plan

1. Зафиксировать русский source catalog.
2. Постепенно заменить `legacy.*` на семантические ключи.
3. Перевести notifications/errors на `message_key + params` в backend.
4. Подключить database tables и Localization API.
5. Публиковать versioned catalog с ETag и CDN cache.
6. Подключить тот же runtime к публичному сайту.
7. Добавить translation review workflow и audit.
8. Запретить новые видимые literal strings линтером/CI.
