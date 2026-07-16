#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import argparse
import json
import re

MAP = str.maketrans({
    'а':'á','б':'ƀ','в':'ṽ','г':'ǵ','д':'ď','е':'ë','ё':'ö','ж':'ž','з':'ź','и':'ï','й':'ĵ','к':'ķ','л':'ĺ','м':'ḿ','н':'ń','о':'ô','п':'ṕ','р':'ŕ','с':'š','т':'ť','у':'ü','ф':'ƒ','х':'ĥ','ц':'ç','ч':'č','ш':'ŝ','щ':'ş','ы':'ÿ','э':'ê','ю':'û','я':'ä',
    'А':'Á','Б':'Ɓ','В':'Ṽ','Г':'Ǵ','Д':'Ď','Е':'Ë','Ё':'Ö','Ж':'Ž','З':'Ź','И':'Ï','Й':'Ĵ','К':'Ķ','Л':'Ĺ','М':'Ḿ','Н':'Ń','О':'Ô','П':'Ṕ','Р':'Ŕ','С':'Š','Т':'Ť','У':'Ü','Ф':'Ƒ','Х':'Ĥ','Ц':'Ç','Ч':'Č','Ш':'Ŝ','Щ':'Ş','Ы':'Ÿ','Э':'Ê','Ю':'Û','Я':'Ä'
})
TOKEN = re.compile(r'\{[A-Za-z_][A-Za-z0-9_]*\}')


def pseudo(value):
    if isinstance(value, dict):
        return {key: pseudo(item) for key, item in value.items()}
    text = str(value)
    parts: list[str] = []
    pos = 0
    for match in TOKEN.finditer(text):
        parts.append(text[pos:match.start()].translate(MAP))
        parts.append(match.group(0))
        pos = match.end()
    parts.append(text[pos:].translate(MAP))
    return '⟦' + ''.join(parts) + ' ···⟧'


parser = argparse.ArgumentParser()
parser.add_argument('source')
parser.add_argument('output')
parser.add_argument('--registry')
args = parser.parse_args()
data = json.loads(Path(args.source).read_text(encoding='utf-8'))
entries: dict[str, dict] = {}
if args.registry:
    entries = json.loads(Path(args.registry).read_text(encoding='utf-8')).get('entries', {})
messages = {}
for key, value in data.get('messages', {}).items():
    entry = entries.get(key)
    if entry and entry.get('translate') is False:
        continue
    messages[key] = pseudo(value)
out = {
    'schemaVersion': data.get('schemaVersion', '1.0.0'),
    'locale': 'zz-ZZ',
    'messages': messages,
}
Path(args.output).write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
