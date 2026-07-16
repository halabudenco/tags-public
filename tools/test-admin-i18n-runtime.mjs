import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const html = await readFile(new URL('../TAGS-Admin-Prototype-1.1.5-i18n.html', import.meta.url), 'utf8');
const scripts = [...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/gi)].map((match) => match[1]);
const appScript = scripts.find((script) => script.includes('const I18n={'));
assert.ok(appScript, 'admin script not found');
const start = appScript.indexOf('const escapeHtml=');
const marker = 'window.I18n=I18n;';
const end = appScript.indexOf(marker) + marker.length;
const snippet = appScript.slice(start, end);

const storage = new Map();
globalThis.window = globalThis;
globalThis.localStorage = {
  getItem: (key) => storage.has(key) ? storage.get(key) : null,
  setItem: (key, value) => storage.set(key, value),
};
const nodes = new Map();
globalThis.document = {
  documentElement: { lang: 'ru', dir: 'ltr' },
  getElementById: (id) => nodes.get(id) || null,
};

eval(snippet);

nodes.set('tags-i18n-bootstrap', { textContent: '{' });
assert.doesNotThrow(() => I18n.init());
assert.ok(I18n._bootstrapError);
assert.equal(I18n.currentLocale, 'ru');

nodes.set('tags-i18n-bootstrap', {
  textContent: JSON.stringify({
    schemaVersion: 'test', sourceLocale: 'ru', defaultLocale: 'ru',
    fallbacks: { ru: [], en: ['ru'] },
    locales: { ru: { name: 'Русский', nativeName: 'Русский', dir: 'ltr', enabled: true }, en: { name: 'English', nativeName: 'English', dir: 'ltr', enabled: true } },
    entries: { 'common.empty': { source: 'Непусто', translate: true, placeholders: [] } },
    translations: { ru: { 'common.empty': 'Непусто' }, en: {} },
  }),
});
I18n.init();
assert.equal(I18n.setTranslation('en', 'common.empty', '', 'published'), true);
assert.equal(I18n.value('en', 'common.empty'), '');
assert.equal(I18n.coverage('en').translated, 1);
const first = I18n.allEntries();
assert.equal(first, I18n.allEntries(), 'allEntries must be memoized');
I18n.capture('Новая строка', 'test');
assert.notEqual(first, I18n.allEntries(), 'discovery must invalidate entries cache');

console.log('admin i18n runtime: ok');
