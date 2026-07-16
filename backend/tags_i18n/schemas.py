from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class LocaleCreate(BaseModel):
    code: str = Field(pattern=r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})?$")
    display_name: str
    native_name: str
    direction: str = Field(default="ltr", pattern=r"^(ltr|rtl)$")
    fallback_locale_code: str | None = None


class TranslationKeyCreate(BaseModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+$")
    namespace: str
    source_locale_code: str = "ru"
    source_text: str
    description: str | None = None
    context: str | None = None
    message_format: str = Field(default="plain", pattern=r"^(plain|icu|rich)$")
    placeholder_schema: dict[str, Any] = Field(default_factory=dict)
    required: bool = True


class TranslationUpsert(BaseModel):
    value: str | dict[str, str]
    status: str = Field(default="draft", pattern=r"^(draft|in_review|published|stale)$")
    expected_version: int | None = Field(default=None, ge=1)


class TranslationPublish(BaseModel):
    expected_version: int = Field(ge=1)


class ReleaseCreate(BaseModel):
    locale: str | None = None
    namespace: str | None = None


class ReleaseSupersede(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class ReleaseFailure(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class LocalizedMessage(BaseModel):
    message_key: str
    message_params: dict[str, Any] = Field(default_factory=dict)
    fallback_text: str | None = None


class CatalogBundle(BaseModel):
    schemaVersion: str
    locale: str
    namespace: str | None = None
    release: str | None = None
    etag: str
    messages: dict[str, Any]
