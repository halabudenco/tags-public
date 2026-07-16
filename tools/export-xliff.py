#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import argparse
import json
import xml.etree.ElementTree as ET

XLIFF_NS = 'urn:oasis:names:tc:xliff:document:1.2'
XML_NS = 'http://www.w3.org/XML/1998/namespace'
ET.register_namespace('', XLIFF_NS)

parser = argparse.ArgumentParser()
parser.add_argument('--source', required=True)
parser.add_argument('--target')
parser.add_argument('--registry', help='Optional registry.json; translate:false entries are excluded')
parser.add_argument('--output', required=True)
args = parser.parse_args()

source = json.loads(Path(args.source).read_text(encoding='utf-8'))
target = (
    json.loads(Path(args.target).read_text(encoding='utf-8'))
    if args.target else {'locale': '', 'messages': {}}
)
registry_entries: dict[str, dict] = {}
if args.registry:
    registry_entries = json.loads(Path(args.registry).read_text(encoding='utf-8')).get('entries', {})

root = ET.Element(f'{{{XLIFF_NS}}}xliff', {'version': '1.2'})
file_el = ET.SubElement(
    root,
    f'{{{XLIFF_NS}}}file',
    {
        'source-language': source.get('locale', 'ru'),
        'target-language': target.get('locale', ''),
        'datatype': 'plaintext',
        'original': 'TAGS localization catalog',
    },
)
body = ET.SubElement(file_el, f'{{{XLIFF_NS}}}body')

for key, source_value in sorted(source.get('messages', {}).items()):
    entry = registry_entries.get(key)
    if entry and entry.get('translate') is False:
        continue
    if isinstance(source_value, dict):
        # ICU/plural objects require a dedicated serializer; do not flatten them silently.
        continue
    target_value = target.get('messages', {}).get(key, '')
    unit = ET.SubElement(body, f'{{{XLIFF_NS}}}trans-unit', {'id': key, 'resname': key})
    source_el = ET.SubElement(unit, f'{{{XLIFF_NS}}}source')
    source_el.set(f'{{{XML_NS}}}lang', source.get('locale', 'ru'))
    source_el.text = str(source_value)
    target_el = ET.SubElement(unit, f'{{{XLIFF_NS}}}target')
    if target.get('locale'):
        target_el.set(f'{{{XML_NS}}}lang', target['locale'])
    target_el.text = str(target_value)

ET.ElementTree(root).write(args.output, encoding='utf-8', xml_declaration=True)
