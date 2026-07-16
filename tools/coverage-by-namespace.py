#!/usr/bin/env python3
from __future__ import annotations
import argparse
import json
from collections import defaultdict
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--registry", required=True)
parser.add_argument("--locales-dir", required=True)
parser.add_argument("--output")
args = parser.parse_args()

registry = json.loads(Path(args.registry).read_text(encoding="utf-8"))
entries = {
    key: value
    for key, value in registry["entries"].items()
    if value.get("translate") is not False
}
report = {}
for locale_path in sorted(Path(args.locales_dir).glob("*.json")):
    locale_data = json.loads(locale_path.read_text(encoding="utf-8"))
    messages = locale_data.get("messages")
    if not isinstance(messages, dict):
        continue
    by_namespace = defaultdict(lambda: {"total": 0, "translated": 0, "missing": 0})
    for key, entry in entries.items():
        namespace = entry.get("namespace") or key.rsplit(".", 1)[0]
        row = by_namespace[namespace]
        row["total"] += 1
        if key in messages:
            row["translated"] += 1
        else:
            row["missing"] += 1
    for row in by_namespace.values():
        row["percent"] = round(row["translated"] * 100 / max(1, row["total"]), 2)
    report[locale_path.stem] = dict(sorted(by_namespace.items()))

text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
if args.output:
    Path(args.output).write_text(text, encoding="utf-8")
print(text, end="")
