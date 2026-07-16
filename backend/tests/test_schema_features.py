from __future__ import annotations

from pathlib import Path


def schema_text() -> str:
    root = Path(__file__).resolve().parents[2]
    return (root / "database" / "i18n-schema-v2.sql").read_text(encoding="utf-8")


def test_source_change_stale_trigger_is_declared() -> None:
    sql = schema_text()
    assert "CREATE OR REPLACE FUNCTION tags_i18n_mark_values_stale()" in sql
    assert "CREATE TRIGGER trg_translation_key_source_stale" in sql
    assert "SET status = 'stale'" in sql


def test_translation_search_indexes_are_declared() -> None:
    sql = schema_text()
    assert "CREATE EXTENSION IF NOT EXISTS pg_trgm" in sql
    assert "idx_translation_keys_source_trgm" in sql
    assert "idx_translation_values_value_trgm" in sql
