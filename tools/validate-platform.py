#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import yaml
from bs4 import BeautifulSoup

XLIFF_NS = 'urn:oasis:names:tc:xliff:document:1.2'

parser = argparse.ArgumentParser()
parser.add_argument('root')
args = parser.parse_args()
root = Path(args.root).resolve()
html_path = root / 'TAGS-Admin-Prototype-1.1.5-i18n.html'
registry_path = root / 'locales/registry.json'

checks: dict[str, object] = {}
errors: list[str] = []


def require(name: str, condition: bool, details: object | None = None) -> None:
    checks[name] = {'ok': bool(condition), 'details': details}
    if not condition:
        errors.append(name)


# JSON and catalogs
json_files = sorted(root.rglob('*.json'))
json_ok = True
for path in json_files:
    try:
        json.loads(path.read_text(encoding='utf-8'))
    except Exception as exc:
        json_ok = False
        errors.append(f'json:{path.relative_to(root)}:{exc}')
require('json_parse', json_ok, {'files': len(json_files)})

registry = json.loads(registry_path.read_text(encoding='utf-8'))
entries = registry['entries']
required_keys = [key for key, entry in entries.items() if entry.get('translate') is not False]
require('required_key_count', len(required_keys) == 386, {'required': len(required_keys), 'total': len(entries)})
require('source_fallback_explicit', registry.get('fallbacks', {}).get('ru') == [], registry.get('fallbacks'))

coverage: dict[str, dict[str, int | float]] = {}
for locale in ('ru', 'en', 'es', 'pt-BR', 'zz-ZZ'):
    catalog = json.loads((root / f'locales/{locale}.json').read_text(encoding='utf-8'))['messages']
    translated = sum(1 for key in required_keys if key in catalog)
    coverage[locale] = {
        'required': len(required_keys),
        'translated': translated,
        'missing': len(required_keys) - translated,
        'percent': round(translated * 100 / max(1, len(required_keys)), 2),
    }
require('built_in_coverage', all(item['missing'] == 0 for item in coverage.values()), coverage)

# HTML bootstrap consistency and runtime guards
html = html_path.read_text(encoding='utf-8')
soup = BeautifulSoup(html, 'html.parser')
bootstrap = json.loads(soup.find(id='tags-i18n-bootstrap').string)
require('bootstrap_registry_sync', bootstrap['entries'] == entries)
for locale in ('ru', 'en', 'es', 'pt-BR'):
    catalog = json.loads((root / f'locales/{locale}.json').read_text(encoding='utf-8'))['messages']
    require(f'bootstrap_{locale}_sync', bootstrap['translations'][locale] == catalog)
require('content_value_guard', "if(entry?.translate===false)return entry.source||key;" in html)
require('content_dom_guard', "this.entry(key)?.translate===false" in html and "this.entry(key)?.translate!==false" in html)
require('content_editor_filter', ".filter(([,e])=>e.translate!==false)" in html)
require('architecture_i18n_allowlist', "translationKeys=new Set(Object.keys(I18n.bootstrap?.entries||{}))" in html)

# XLIFF
xliff_path = root / 'xliff/ru-en.xlf'
xliff_root = ET.parse(xliff_path).getroot()
units = xliff_root.findall(f'.//{{{XLIFF_NS}}}trans-unit')
require('xliff_namespace', xliff_root.tag == f'{{{XLIFF_NS}}}xliff', xliff_root.tag)
require('xliff_unit_count', len(units) == len(required_keys), {'units': len(units), 'required': len(required_keys)})

# OpenAPI / backend route alignment
contract = yaml.safe_load((root / 'api/openapi-i18n.yaml').read_text(encoding='utf-8'))
openapi_paths = set(contract['paths'])
routes_source = (root / 'backend/tags_i18n/routes.py').read_text(encoding='utf-8')
route_paths = set(re.findall(r'@router\.(?:get|post|put|patch|delete)\(\s*"([^"]+)"', routes_source, re.S))
route_paths = {f'/v1{path}' for path in route_paths}
require('api_route_alignment', openapi_paths == route_paths, {'openapi': sorted(openapi_paths), 'routes': sorted(route_paths)})
operation_ids = [
    operation['operationId']
    for path_item in contract['paths'].values()
    for method, operation in path_item.items()
    if method.lower() in {'get', 'post', 'put', 'patch', 'delete'}
]
require('operation_ids_unique', len(operation_ids) == len(set(operation_ids)), operation_ids)

# SQL dependency note
schema_v1 = (root / 'database/i18n-schema.sql').read_text(encoding='utf-8')
require('schema_v1_dependency_documented', 'Requires users(id)' in schema_v1)

# Placeholder validation
placeholder_cmd = [
    sys.executable,
    str(root / 'tools/check-placeholders.py'),
    '--source', str(root / 'locales/ru.json'),
    str(root / 'locales/en.json'),
    str(root / 'locales/es.json'),
    str(root / 'locales/pt-BR.json'),
    str(root / 'locales/zz-ZZ.json'),
]
placeholder_run = subprocess.run(placeholder_cmd, capture_output=True, text=True)
require('placeholder_validation', placeholder_run.returncode == 0, placeholder_run.stdout + placeholder_run.stderr)

# Static i18n lint
lint_run = subprocess.run([
    sys.executable,
    str(root / 'tools/i18n-lint.py'),
    str(html_path),
    '--registry', str(registry_path),
], capture_output=True, text=True)
require('static_interface_registered', lint_run.returncode == 0, lint_run.stdout + lint_run.stderr)

# Node syntax checks
with tempfile.NamedTemporaryFile('w', suffix='.js', encoding='utf-8', delete=False) as tmp:
    for script in soup.find_all('script'):
        if script.get('type') == 'application/json':
            continue
        tmp.write(script.string or script.get_text())
        tmp.write('\n')
    admin_js = Path(tmp.name)
node_admin = subprocess.run(['node', '--check', str(admin_js)], capture_output=True, text=True)
node_public = subprocess.run(['node', '--check', str(root / 'public-site/tags-i18n.js')], capture_output=True, text=True)
admin_js.unlink(missing_ok=True)
require('node_check_admin', node_admin.returncode == 0, node_admin.stdout + node_admin.stderr)
require('node_check_public', node_public.returncode == 0, node_public.stdout + node_public.stderr)

public_runtime_run = subprocess.run(
    ['node', str(root / 'public-site/tags-i18n.test.mjs')],
    capture_output=True,
    text=True,
)
admin_runtime_run = subprocess.run(
    ['node', str(root / 'tools/test-admin-i18n-runtime.mjs')],
    capture_output=True,
    text=True,
)
require('public_runtime_regression', public_runtime_run.returncode == 0, public_runtime_run.stdout + public_runtime_run.stderr)
require('admin_runtime_regression', admin_runtime_run.returncode == 0, admin_runtime_run.stdout + admin_runtime_run.stderr)

public_demo = (root / 'public-site/Public-Site-I18n-Demo.html').read_text(encoding='utf-8')
require('public_demo_reference_loader', 'i18n.load=' not in public_demo)
require('admin_bootstrap_guard', 'I18n bootstrap unavailable; Russian source UI remains active.' in html)
require('entries_memoization', '_entriesCache' in html and 'if(!this._entriesCache)' in html)
require('search_debounce', '_searchTimer' in html and 'setTimeout(()=>this.renderTable(),120)' in html)
require('managed_dom_guard', 'data-i18n-managed' in html and '_isManaged(node)' in html)
require('shared_escape_helper', 'const esc=escapeHtml;' in html and 'escape(v){return escapeHtml(v);}' in html)

models_source = (root / 'backend/tags_i18n/models.py').read_text(encoding='utf-8')
for field in ('reviewed_by', 'published_by', 'reviewed_at', 'published_at', 'created_by'):
    require(f'orm_field_{field}', field in models_source)

# 1.0.5 release enforcement and tooling regression
release_source = (root / 'backend/tags_i18n/release.py').read_text(encoding='utf-8')
service_source = (root / 'backend/tags_i18n/service.py').read_text(encoding='utf-8')
require('release_guard_bound', 'self.service.set_mutation_guard(self._guard_service_mutation)' in release_source)
require('service_write_guard', service_source.count('self._assert_mutation_allowed(') >= 3)

coverage_output = root / 'reports/coverage-by-namespace-1.0.5.json'
coverage_run = subprocess.run([
    sys.executable,
    str(root / 'tools/coverage-by-namespace.py'),
    '--registry', str(registry_path),
    '--locales-dir', str(root / 'locales'),
    '--output', str(coverage_output),
], capture_output=True, text=True)
coverage_names = set()
if coverage_run.returncode == 0 and coverage_output.exists():
    coverage_names = set(json.loads(coverage_output.read_text(encoding='utf-8')))
require(
    'namespace_coverage_catalog_filter',
    coverage_run.returncode == 0 and coverage_names == {'ru','en','es','pt-BR','zz-ZZ'},
    {'locales': sorted(coverage_names), 'output': coverage_run.stdout + coverage_run.stderr},
)

deterministic_run = subprocess.run([
    sys.executable,
    str(root / 'tools/verify-deterministic-bundles.py'),
    str(root),
], capture_output=True, text=True)
require(
    'deterministic_bundle_build',
    deterministic_run.returncode == 0,
    deterministic_run.stdout + deterministic_run.stderr,
)

orphan_output = root / 'reports/orphan-keys-1.0.5.json'
orphan_run = subprocess.run([
    sys.executable,
    str(root / 'tools/audit-orphan-keys.py'),
    str(root),
    '--registry', str(registry_path),
    '--output', str(orphan_output),
], capture_output=True, text=True)
unknown_keys = []
if orphan_output.exists():
    unknown_keys = json.loads(orphan_output.read_text(encoding='utf-8')).get('unknown_used', [])
require(
    'unknown_translation_keys',
    orphan_run.returncode == 0 and not unknown_keys,
    {'unknown': unknown_keys, 'output': orphan_run.stdout + orphan_run.stderr},
)

manifest_names = sorted(path.name for path in root.glob('manifest*.json'))
require('single_canonical_manifest', manifest_names == ['manifest.json'], manifest_names)

# 1.0.5 correctness and production-boundary hardening
pyproject_source = (root / 'backend/pyproject.toml').read_text(encoding='utf-8')
require('babel_dependency', 'Babel>=' in pyproject_source)
require('cldr_plural_rules', 'Locale.parse' in service_source and 'plural_form' in service_source)
require('source_update_stale_in_service', 'entry.statuses[locale] = "stale"' in service_source)
require('timezone_aware_orm_defaults', 'datetime.utcnow' not in models_source and 'datetime.now(timezone.utc)' in models_source)
routes_hardening = (root / 'backend/tags_i18n/routes.py').read_text(encoding='utf-8')
auth_source = (root / 'backend/tags_i18n/auth.py').read_text(encoding='utf-8')
require('admin_rbac_dependencies', 'LocalizationManager' in routes_hardening and 'LocalizationPublisher' in routes_hardening and 'LOCALIZATION_AUTH_NOT_CONFIGURED' in auth_source)
require('release_failed_path', 'def fail_release(' in release_source and '"failed"' in release_source)
require('precompiled_release_bundles', 'class ReleaseBundle' in release_source and 'def _compile_bundles' in release_source)
require('production_in_memory_guard', 'IN_MEMORY_LOCALIZATION_DISABLED_IN_PRODUCTION' in (root / 'backend/tags_i18n/application.py').read_text(encoding='utf-8'))
schema_v2 = (root / 'database/i18n-schema-v2.sql').read_text(encoding='utf-8')
require('stale_trigger', 'tags_i18n_mark_values_stale' in schema_v2 and "SET status = 'stale'" in schema_v2)
require('translation_search_indexes', 'idx_translation_keys_source_trgm' in schema_v2 and 'idx_translation_values_value_trgm' in schema_v2)
public_runtime_source = (root / 'public-site/tags-i18n.js').read_text(encoding='utf-8')
require('public_prefetch', 'async prefetch(locale)' in public_runtime_source)
require('params_parse_observable', "phase: 'params_parse'" in public_runtime_source)

# Python compile and tests
compile_run = subprocess.run([sys.executable, '-m', 'compileall', '-q', str(root / 'backend'), str(root / 'tools')], capture_output=True, text=True)
require('python_compile', compile_run.returncode == 0, compile_run.stdout + compile_run.stderr)
pytest_run = subprocess.run(['pytest', '-q'], cwd=root / 'backend', capture_output=True, text=True)
require('backend_unit_tests', pytest_run.returncode == 0, pytest_run.stdout + pytest_run.stderr)

# Browser report is produced separately through real Chromium/Playwright.
browser_report_path = root / 'reports/chromium-report-1.0.5.json'
if browser_report_path.exists():
    browser_report = json.loads(browser_report_path.read_text(encoding='utf-8'))
    require('chromium_regression', browser_report.get('ok') is True, browser_report)
else:
    require('chromium_regression', False, 'Missing browser report')

report = {
    'package': 'TAGS Localization Platform 1.0.5',
    'ok': not errors,
    'errors': errors,
    'checks': checks,
    'coverage': coverage,
}
output = root / 'reports/full-validation-report-1.0.5.json'
output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, ensure_ascii=False, indent=2))
sys.exit(0 if report['ok'] else 1)
