from __future__ import annotations

from pathlib import Path
import re

from tags_i18n.models import Base

CREATE_TABLE_RE = re.compile(
    r"CREATE TABLE IF NOT EXISTS\s+([a-z_][a-z0-9_]*)\s*\((.*?)\n\);",
    re.IGNORECASE | re.DOTALL,
)


def split_top_level(body: str) -> list[str]:
    parts: list[str] = []
    start = 0
    depth = 0
    in_single = False
    for index, char in enumerate(body):
        if char == "'":
            in_single = not in_single
        elif not in_single:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            elif char == "," and depth == 0:
                parts.append(body[start:index].strip())
                start = index + 1
    parts.append(body[start:].strip())
    return [part for part in parts if part]


def sql_columns() -> dict[str, set[str]]:
    root = Path(__file__).resolve().parents[2]
    sql = (root / "database/i18n-schema-v2.sql").read_text(encoding="utf-8")
    result: dict[str, set[str]] = {}
    for table, body in CREATE_TABLE_RE.findall(sql):
        columns: set[str] = set()
        for segment in split_top_level(body):
            first = segment.split(None, 1)[0].strip('"').lower()
            if first.startswith(("primary", "unique", "check", "constraint", "foreign", "--")):
                continue
            columns.add(first)
        result[table.lower()] = columns
    return result


def orm_columns() -> dict[str, set[str]]:
    return {
        table.name: set(table.columns.keys())
        for table in Base.metadata.tables.values()
    }


def test_all_localization_tables_match_schema_v2_exactly() -> None:
    sql = sql_columns()
    orm = orm_columns()
    assert set(orm) == set(sql), {
        "only_in_orm": sorted(set(orm) - set(sql)),
        "only_in_sql": sorted(set(sql) - set(orm)),
    }
    mismatches = {
        table: {
            "only_in_orm": sorted(orm[table] - sql[table]),
            "only_in_sql": sorted(sql[table] - orm[table]),
        }
        for table in sorted(sql)
        if orm[table] != sql[table]
    }
    assert not mismatches, mismatches


def test_critical_foreign_keys_are_declared() -> None:
    translation_values = Base.metadata.tables["translation_values"]
    assert {str(fk._colspec) for fk in translation_values.c.updated_by.foreign_keys} == {"users.id"}
    release_audit = Base.metadata.tables["translation_release_audit"]
    assert {str(fk._colspec) for fk in release_audit.c.actor_user_id.foreign_keys} == {"users.id"}


def test_release_failure_foreign_key_is_declared() -> None:
    releases = Base.metadata.tables["translation_releases"]
    assert {str(fk._colspec) for fk in releases.c.failed_by.foreign_keys} == {"users.id"}


def test_models_do_not_use_naive_datetime_utcnow() -> None:
    root = Path(__file__).resolve().parents[1]
    source = (root / "tags_i18n" / "models.py").read_text(encoding="utf-8")
    assert "datetime.utcnow" not in source
    assert "datetime.now(timezone.utc)" in source
