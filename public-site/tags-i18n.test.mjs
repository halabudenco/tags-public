import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const source = await readFile(new URL('./tags-i18n.js', import.meta.url), 'utf8');
const moduleUrl = `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`;
const { TagsI18n } = await import(moduleUrl);

const storage = new Map();
globalThis.localStorage = {
  getItem: (key) => storage.has(key) ? storage.get(key) : null,
  setItem: (key, value) => storage.set(key, value),
};
globalThis.document = {
  documentElement: { lang: 'ru' },
  querySelectorAll: () => [],
};

const delays = { en: 80, es: 5, ro: 15 };
const fetchCalls = new Map();
globalThis.fetch = async (url) => {
  const locale = /\/([^/]+)\.json$/.exec(String(url))?.[1] || 'ru';
  fetchCalls.set(locale, (fetchCalls.get(locale) || 0) + 1);
  await new Promise((resolve) => setTimeout(resolve, delays[locale] ?? 0));
  return {
    ok: true,
    status: 200,
    json: async () => ({ messages: { label: locale.toUpperCase(), empty: '' } }),
  };
};

const errors = [];
const i18n = new TagsI18n({
  defaultLocale: 'ru',
  fallbackLocale: 'ru',
  baseUrl: '/locales',
  storage: globalThis.localStorage,
  onError: (error, context) => errors.push([error.message, context]),
});
await Promise.all([i18n.setLocale('en'), i18n.setLocale('es')]);
assert.equal(i18n.locale, 'es', 'latest locale selection must win');
assert.equal(i18n.t('label'), 'ES');
assert.equal(i18n.t('empty'), '', 'explicit empty translation must not fall back');

await Promise.all([i18n.prefetch('ro'), i18n.prefetch('ro')]);
assert.equal(fetchCalls.get('ro'), 1, 'prefetch must reuse the in-flight request');
assert.equal(i18n.catalogs.get('ro').label, 'RO');

const invalidParamsElement = {
  dataset: {
    i18n: 'search.results_count',
    i18nParams: '{invalid-json',
  },
};
assert.deepEqual(i18n.readParams(invalidParamsElement), {});
assert.equal(errors.at(-1)[1].phase, 'params_parse');
assert.equal(errors.at(-1)[1].key, 'search.results_count');

globalThis.fetch = async () => { throw new Error('offline'); };
const offlineErrors = [];
const offline = new TagsI18n({
  onError: (error, context) => offlineErrors.push([error.message, context]),
});
assert.equal(await offline.init(), false);
assert.equal(offline.t('unknown.key'), 'unknown.key');
assert.ok(offlineErrors.length >= 1, 'load failure must be observable');

console.log('public i18n runtime: ok');
