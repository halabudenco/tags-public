from __future__ import annotations

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import socket
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'reports' / 'chromium-report-1.0.5.json'


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


@contextmanager
def serve(root: Path):
    handler = partial(QuietHandler, directory=str(root))
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_address[1]}'
    finally:
        server.shutdown()
        thread.join(timeout=5)


def add(results: list[dict], name: str, ok: bool, details: object = None) -> None:
    results.append({'name': name, 'ok': bool(ok), 'details': details})


def main() -> None:
    results: list[dict] = []
    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            executable_path='/usr/bin/chromium',
            args=['--no-sandbox', '--disable-dev-shm-usage', '--allow-file-access-from-files', '--disable-web-security'],
        )
        context = browser.new_context()
        context.set_default_timeout(10000)
        page = context.new_page()
        page.on('console', lambda message: console_errors.append(message.text) if message.type == 'error' else None)
        page.on('pageerror', lambda error: page_errors.append(str(error)))

        page.add_init_script("""
          (() => {
            const store = new Map();
            Object.defineProperty(window, 'localStorage', {value: {
              getItem: key => store.has(key) ? store.get(key) : null,
              setItem: (key, value) => store.set(key, String(value)),
              removeItem: key => store.delete(key),
              clear: () => store.clear(),
            }});
          })();
        """)
        admin_html = (ROOT / 'TAGS-Admin-Prototype-1.1.5-i18n.html').read_text(encoding='utf-8')
        admin_html = admin_html.replace('<link rel="preconnect" href="https://fonts.googleapis.com">', '').replace('<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>', '')
        admin_html = admin_html.replace('<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">', '')
        print('chromium: set admin content', flush=True)
        page.set_content(admin_html, wait_until='domcontentloaded', timeout=30000)
        print('chromium: admin content loaded', flush=True)
        page.wait_for_timeout(500)

        print('chromium: admin checks', flush=True)
        architecture = page.evaluate('window.__TAGS_ARCHITECTURE_AUDIT__')
        integrity = page.evaluate('window.__TAGS_RUNTIME_INTEGRITY__')
        permission_qa = page.evaluate('window.__TAGS_PERMISSION_QA__')
        add(results, 'ArchitectureAudit passes', architecture.get('ok') is True, architecture)
        add(results, 'RuntimeIntegrity passes', integrity.get('ok') is True, integrity)
        add(results, 'Permission QA passes', permission_qa.get('ok') is True, permission_qa)
        add(results, 'Bootstrap parsed normally', page.evaluate('window.__TAGS_I18N_BOOTSTRAP_ERROR__ || null') is None)

        print('chromium: localization view', flush=True)
        page.click('[data-v="langs"]')
        page.wait_for_timeout(250)
        status_header = page.locator('#v-system th').nth(3).inner_text()
        draft_option = page.locator('#v-system [data-i18n-status] option[value="draft"]').first.inner_text()
        add(results, 'Localization status header translated', status_header.casefold() == 'статус', status_header)
        add(results, 'Localization draft option translated', draft_option == 'Черновик', draft_option)
        add(results, 'Localization UI marked managed', page.locator('#v-system [data-i18n-managed="true"]').count() == 1)

        empty_result = page.evaluate('''() => {
          const key = 'common.none';
          const before = I18n.directValue('en', key);
          const beforeStatus = I18n.status('en', key);
          I18n.setTranslation('en', key, '', 'published');
          const result = {
            value: I18n.value('en', key),
            translated: I18n.coverage('en').translated,
            hasValue: I18n.hasTranslation('en', key),
          };
          I18n.setTranslation('en', key, before ?? '', beforeStatus);
          return result;
        }''')
        add(results, 'Explicit empty translation preserved', empty_result['value'] == '' and empty_result['hasValue'] is True, empty_result)

        memo = page.evaluate('''() => {
          const first = I18n.allEntries();
          const same = first === I18n.allEntries();
          I18n.capture('Тестовая новая строка для cache invalidation', 'chromium-test');
          const changed = first !== I18n.allEntries();
          return {same, changed};
        }''')
        add(results, 'Entries memoization and invalidation', memo['same'] and memo['changed'], memo)

        debounce = page.evaluate('''async () => {
          let calls = 0;
          const original = I18nAdmin.renderTable.bind(I18nAdmin);
          I18nAdmin.renderTable = () => { calls += 1; };
          I18nAdmin.search('a');
          I18nAdmin.search('ab');
          I18nAdmin.search('abc');
          await new Promise(resolve => setTimeout(resolve, 180));
          I18nAdmin.renderTable = original;
          return calls;
        }''')
        add(results, 'Search is debounced', debounce == 1, debounce)

        # Public-site reference runtime smoke test.
        public_page = context.new_page()
        public_console_errors: list[str] = []
        public_page_errors: list[str] = []
        public_page.on('console', lambda message: public_console_errors.append(message.text) if message.type == 'error' else None)
        public_page.on('pageerror', lambda error: public_page_errors.append(str(error)))
        public_html = (ROOT / 'public-site/Public-Site-I18n-Demo.html').read_text(encoding='utf-8')
        public_html = public_html.split('<script type="module">', 1)[0] + '</body></html>'
        print('chromium: public content', flush=True)
        public_page.set_content(public_html, wait_until='domcontentloaded', timeout=30000)
        runtime_source = (ROOT / 'public-site/tags-i18n.js').read_text(encoding='utf-8').replace('export class TagsI18n', 'class TagsI18n') + '\nwindow.TagsI18n = TagsI18n;'
        print('chromium: public runtime', flush=True)
        public_page.add_script_tag(content=runtime_source)
        catalogs = {
            locale: json.loads((ROOT / 'locales' / f'{locale}.json').read_text(encoding='utf-8'))['messages']
            for locale in ('ru', 'en')
        }
        public_page.evaluate('''async (catalogs) => {
          const memory = new Map();
          const storage = {getItem: key => memory.has(key) ? memory.get(key) : null, setItem: (key, value) => memory.set(key, String(value))};
          const i18n = new TagsI18n({defaultLocale: 'ru', fallbackLocale: 'ru', storage});
          i18n.catalogs.set('ru', catalogs.ru);
          i18n.catalogs.set('en', catalogs.en);
          window.__PUBLIC_I18N__ = i18n;
          await i18n.init();
          const selector = document.getElementById('ui-language');
          selector.value = i18n.locale;
          selector.addEventListener('change', event => i18n.setLocale(event.target.value));
        }''', catalogs)
        add(results, 'Public demo loads Russian', public_page.locator('[data-i18n="site.feed.title"]').inner_text() == 'Лента')
        original_content = public_page.locator('article').inner_text()
        public_page.select_option('#ui-language', 'en')
        public_page.wait_for_function("document.documentElement.lang === 'en'")
        add(results, 'Public demo switches to English', public_page.locator('[data-i18n="site.feed.title"]').inner_text() == 'Feed')
        add(results, 'Editorial content remains unchanged', public_page.locator('article').inner_text() == original_content)
        add(results, 'Public demo has no console errors', not public_console_errors, public_console_errors)
        add(results, 'Public demo has no page errors', not public_page_errors, public_page_errors)

        add(results, 'Admin has no console errors', not console_errors, console_errors)
        add(results, 'Admin has no page errors', not page_errors, page_errors)
        print('chromium: closing', flush=True)
        browser.close()

    report = {
        'package': 'TAGS Localization Platform 1.0.5',
        'tests': results,
        'console_errors': console_errors,
        'page_errors': page_errors,
        'passed': sum(1 for item in results if item['ok']),
        'total': len(results),
        'ok': all(item['ok'] for item in results),
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report['ok'] else 1)


if __name__ == '__main__':
    main()
