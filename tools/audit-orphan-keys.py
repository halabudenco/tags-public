#!/usr/bin/env python3
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path

KEY_RE = re.compile(
    r"""(?<![A-Za-z0-9_])(?:I18n|TagsI18n|i18n)\.t\(\s*['"]([A-Za-z0-9_.-]+)['"]"""
)

parser = argparse.ArgumentParser()
parser.add_argument("root")
parser.add_argument("--registry", required=True)
parser.add_argument("--output")
args = parser.parse_args()

root = Path(args.root)
registry = json.loads(Path(args.registry).read_text(encoding="utf-8"))
registered = {
    key for key, entry in registry["entries"].items()
    if entry.get("translate") is not False
}
used = set()
for path in sorted(root.rglob("*")):
    if path.suffix.lower() not in {".html", ".js", ".mjs", ".py"}:
        continue
    if path.name.endswith(".test.mjs") or path.name.startswith("test-") or path.name.startswith("test_"):
        continue
    if any(part in {"bundles", "locales", "reports", ".pytest_cache", "__pycache__"} for part in path.parts):
        continue
    text = path.read_text(encoding="utf-8", errors="ignore")
    used.update(KEY_RE.findall(text))

unknown_used = sorted(used - registered)
orphan_registered = sorted(
    key for key in registered - used
    if not key.startswith("legacy.") and not key.startswith("discovered.")
)
result = {
    "ok": not unknown_used,
    "used": len(used),
    "registered": len(registered),
    "unknown_used": unknown_used,
    "orphan_registered": orphan_registered,
}
payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
if args.output:
    Path(args.output).write_text(payload, encoding="utf-8")
print(payload, end="")
raise SystemExit(0 if result["ok"] else 1)
