#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import argparse
import hashlib
import json
import shutil

parser = argparse.ArgumentParser()
parser.add_argument('--registry', required=True)
parser.add_argument('--locales-dir', required=True)
parser.add_argument('--output', required=True)
args = parser.parse_args()
registry = json.loads(Path(args.registry).read_text(encoding='utf-8'))
entries = registry['entries']
out = Path(args.output)
if out.exists():
    shutil.rmtree(out)
out.mkdir(parents=True, exist_ok=True)

for locale_file in Path(args.locales_dir).glob('*.json'):
    payload = json.loads(locale_file.read_text(encoding='utf-8'))
    locale = payload.get('locale')
    messages = payload.get('messages')
    if not locale or not isinstance(messages, dict):
        continue
    grouped: dict[str, dict] = {}
    for key, value in messages.items():
        entry = entries.get(key)
        if not entry or entry.get('translate') is False:
            continue
        namespace = entry.get('namespace') or (key.split('.', 1)[0] if '.' in key else 'legacy')
        grouped.setdefault(namespace, {})[key] = value
    for namespace, bundle_messages in grouped.items():
        bundle = {
            'schemaVersion': registry.get('schemaVersion', '1.0.0'),
            'locale': locale,
            'namespace': namespace,
            'messages': dict(sorted(bundle_messages.items())),
        }
        canonical = json.dumps(bundle, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        bundle['etag'] = hashlib.sha256(canonical.encode()).hexdigest()
        dest = out / locale / f'{namespace}.json'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
