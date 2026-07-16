/* TAGS shared public-site i18n adapter. */
export class TagsI18n {
  constructor({
    defaultLocale = 'ru',
    fallbackLocale = 'ru',
    baseUrl = '/locales',
    onError = null,
    storage = null,
  } = {}) {
    this.locale = defaultLocale;
    this.defaultLocale = defaultLocale;
    this.fallbackLocale = fallbackLocale;
    this.baseUrl = baseUrl;
    this.onError = typeof onError === 'function' ? onError : null;
    this.storage = storage;
    this.catalogs = new Map();
    this._inflight = new Map();
    this._localeRequestId = 0;
    this.lastError = null;
  }

  _reportError(error, context = {}) {
    const normalized = error instanceof Error ? error : new Error(String(error));
    this.lastError = { error: normalized, context, at: new Date().toISOString() };
    if (this.onError) {
      try {
        this.onError(normalized, context);
      } catch (callbackError) {
        console.error('TAGS_I18N_ERROR_HANDLER_FAILED', callbackError);
      }
    } else {
      console.error('TAGS_I18N_ERROR', context, normalized);
    }
  }

  _storageGet(key) {
    try {
      const target = this.storage ?? globalThis.localStorage;
      return target?.getItem(key) ?? null;
    } catch (error) {
      this._reportError(error, { phase: 'storage_read', key });
      return null;
    }
  }

  _storageSet(key, value) {
    try {
      const target = this.storage ?? globalThis.localStorage;
      target?.setItem(key, value);
    } catch (error) {
      this._reportError(error, { phase: 'storage_write', key });
    }
  }

  async load(locale) {
    if (this.catalogs.has(locale)) return this.catalogs.get(locale);
    if (this._inflight.has(locale)) return this._inflight.get(locale);

    const task = (async () => {
      const response = await fetch(`${this.baseUrl}/${locale}.json`, {
        headers: { Accept: 'application/json' },
      });
      if (!response.ok) throw new Error(`LOCALE_LOAD_FAILED:${locale}:${response.status}`);
      const payload = await response.json();
      const messages = payload.messages || payload;
      if (!messages || typeof messages !== 'object' || Array.isArray(messages)) {
        throw new Error(`LOCALE_PAYLOAD_INVALID:${locale}`);
      }
      this.catalogs.set(locale, messages);
      return messages;
    })();

    this._inflight.set(locale, task);
    try {
      return await task;
    } finally {
      this._inflight.delete(locale);
    }
  }

  async prefetch(locale) {
    try {
      await this.load(locale);
      return true;
    } catch (error) {
      this._reportError(error, { phase: 'prefetch', locale });
      return false;
    }
  }

  async setLocale(locale) {
    const requestId = ++this._localeRequestId;
    try {
      await this.load(locale);
    } catch (error) {
      if (requestId === this._localeRequestId) {
        this._reportError(error, { phase: 'set_locale', locale });
      }
      return false;
    }

    if (requestId !== this._localeRequestId) return false;

    this.locale = locale;
    document.documentElement.lang = locale;
    this.apply();
    this._storageSet('tags_ui_locale', locale);
    return true;
  }

  async init() {
    const saved = this._storageGet('tags_ui_locale') || this.locale;
    const requested = [...new Set([this.fallbackLocale, saved])];
    const results = await Promise.allSettled(requested.map((locale) => this.load(locale)));
    const loaded = new Set();

    results.forEach((result, index) => {
      const locale = requested[index];
      if (result.status === 'fulfilled') {
        loaded.add(locale);
      } else {
        this._reportError(result.reason, { phase: 'init_load', locale });
      }
    });

    const selected = loaded.has(saved)
      ? saved
      : loaded.has(this.fallbackLocale)
        ? this.fallbackLocale
        : this.defaultLocale;

    this.locale = selected;
    document.documentElement.lang = selected;
    this.apply();
    return loaded.size > 0;
  }

  _own(catalog, key) {
    return Object.prototype.hasOwnProperty.call(catalog, key);
  }

  t(key, params = {}) {
    const active = this.catalogs.get(this.locale) || {};
    const fallback = this.catalogs.get(this.fallbackLocale) || {};
    let value;

    if (this._own(active, key)) value = active[key];
    else if (this._own(fallback, key)) value = fallback[key];
    else value = key;

    if (value && typeof value === 'object') {
      const count = Number(params.count ?? 0);
      const category = new Intl.PluralRules(this.locale).select(count);
      value = Object.prototype.hasOwnProperty.call(value, category)
        ? value[category]
        : Object.prototype.hasOwnProperty.call(value, 'other')
          ? value.other
          : Object.values(value)[0] ?? key;
    }

    return String(value ?? '').replace(
      /\{([A-Za-z_][A-Za-z0-9_]*)\}/g,
      (match, name) => Object.prototype.hasOwnProperty.call(params, name) ? params[name] : match,
    );
  }

  apply(root = document) {
    root.querySelectorAll('[data-i18n]').forEach((element) => {
      element.textContent = this.t(element.dataset.i18n, this.readParams(element));
    });
    root.querySelectorAll('[data-i18n-placeholder]').forEach((element) => {
      element.placeholder = this.t(element.dataset.i18nPlaceholder, this.readParams(element));
    });
    root.querySelectorAll('[data-i18n-title]').forEach((element) => {
      element.title = this.t(element.dataset.i18nTitle, this.readParams(element));
    });
  }

  readParams(element) {
    try {
      return JSON.parse(element.dataset.i18nParams || '{}');
    } catch (error) {
      this._reportError(error, {
        phase: 'params_parse',
        key: element.dataset.i18n || element.dataset.i18nPlaceholder || element.dataset.i18nTitle || null,
        raw: element.dataset.i18nParams || '',
      });
      return {};
    }
  }

  notificationText(item) {
    return this.t(item.message_key, item.message_params || {});
  }

  errorText(error) {
    return this.t(
      error.message_key || `error.${String(error.code || 'unknown').toLowerCase()}`,
      error.params || {},
    );
  }
}
