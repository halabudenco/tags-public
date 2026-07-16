#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("root")
args = parser.parse_args()
root = Path(args.root).resolve()


def tree_hash(folder: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*.json")):
        digest.update(str(path.relative_to(folder)).encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


with tempfile.TemporaryDirectory() as left_raw, tempfile.TemporaryDirectory() as right_raw:
    left = Path(left_raw)
    right = Path(right_raw)
    command = [
        sys.executable,
        str(root / "tools/compile-bundles.py"),
        "--registry", str(root / "locales/registry.json"),
        "--locales-dir", str(root / "locales"),
        "--output",
    ]
    subprocess.run(command + [str(left)], check=True)
    subprocess.run(command + [str(right)], check=True)
    left_hash = tree_hash(left)
    right_hash = tree_hash(right)
    result = {
        "ok": left_hash == right_hash,
        "left_hash": left_hash,
        "right_hash": right_hash,
    }
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["ok"] else 1)
