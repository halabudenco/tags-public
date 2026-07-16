from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys


def test_namespace_coverage_ignores_registry_and_schema_files(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[2]
    output = tmp_path / "coverage.json"
    result = subprocess.run(
        [
            sys.executable,
            str(root / "tools/coverage-by-namespace.py"),
            "--registry",
            str(root / "locales/registry.json"),
            "--locales-dir",
            str(root / "locales"),
            "--output",
            str(output),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(output.read_text(encoding="utf-8"))
    assert "registry" not in report
    assert "catalog.schema" not in report
    assert set(report) == {"ru", "en", "es", "pt-BR", "zz-ZZ"}
