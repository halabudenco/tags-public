#!/usr/bin/env python3
from pathlib import Path
import argparse
import json
import re
import sys

rx = re.compile(r'\{([A-Za-z_][A-Za-z0-9_]*)\}')
parser = argparse.ArgumentParser()
parser.add_argument('--source', required=True)
parser.add_argument('locales', nargs='+')
args = parser.parse_args()
source = json.loads(Path(args.source).read_text(encoding='utf-8')).get('messages', {})
errors: list[str] = []

def placeholders(value):
    values = value.values() if isinstance(value, dict) else [value]
    non_empty = [message for message in values if message != ""]
    if not non_empty:
        return None
    return {item for message in non_empty for item in rx.findall(str(message))}

for path in args.locales:
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    locale = data.get('locale', path)
    messages = data.get('messages', {})
    for key, value in messages.items():
        actual = placeholders(value)
        expected = placeholders(source[key]) if key in source else None
        if key in source and actual is not None and actual != expected:
            errors.append(f'{locale}:{key}: {actual} != {expected}')
if errors:
    print('\n'.join(errors))
    sys.exit(1)
print('OK: placeholders match source catalog')
