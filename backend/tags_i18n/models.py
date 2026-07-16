from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(timezone.utc)

class Base(DeclarativeBase):
    pass


class Locale(Base):
    __tablename__ = "locales"

    code: Mapped[str] = mapped_column(String, primary_key=True)
    display_name: Mapped[str] = mapped_column(String, nullable=False)
    native_name: Mapped[str] = mapped_column(String, nullable=False)
    direction: Mapped[str] = mapped_column(String, default="ltr", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fallback_locale_code: Mapped[str | None] = mapped_column(ForeignKey("locales.code"))
    date_locale: Mapped[str | None] = mapped_column(String)
    number_locale: Mapped[str | None] = mapped_column(String)
    version: Mapped[int] = mapped_column(BigInteger, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class TranslationKey(Base):
    __tablename__ = "translation_keys"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    namespace: Mapped[str] = mapped_column(String, nullable=False)
    source_locale_code: Mapped[str] = mapped_column(ForeignKey("locales.code"), nullable=False)
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_hash: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    context: Mapped[str | None] = mapped_column(Text)
    message_format: Mapped[str] = mapped_column(String, default="plain", nullable=False)
    placeholder_schema: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    deprecated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(BigInteger, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class TranslationValue(Base):
    __tablename__ = "translation_values"
    __table_args__ = (UniqueConstraint("translation_key_id", "locale_code"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    translation_key_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("translation_keys.id"), nullable=False)
    locale_code: Mapped[str] = mapped_column(ForeignKey("locales.code"), nullable=False)
    value: Mapped[dict | str] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String, default="draft", nullable=False)
    source_hash: Mapped[str] = mapped_column(String, nullable=False)
    version: Mapped[int] = mapped_column(BigInteger, default=1, nullable=False)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    published_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TranslationValueVersion(Base):
    __tablename__ = "translation_value_versions"
    __table_args__ = (UniqueConstraint("translation_value_id", "version"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    translation_value_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("translation_values.id"), nullable=False)
    version: Mapped[int] = mapped_column(BigInteger, nullable=False)
    previous_value: Mapped[dict | str | None] = mapped_column(JSONB)
    new_value: Mapped[dict | str] = mapped_column(JSONB, nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String)
    new_status: Mapped[str] = mapped_column(String, nullable=False)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str | None] = mapped_column(Text)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class TranslationRelease(Base):
    __tablename__ = "translation_releases"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    release_code: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    locale_code: Mapped[str | None] = mapped_column(ForeignKey("locales.code"))
    namespace: Mapped[str | None] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="draft", nullable=False)
    catalog_hash: Mapped[str | None] = mapped_column(String)
    bundle_hash: Mapped[str | None] = mapped_column(String)
    bundle_path: Mapped[str | None] = mapped_column(String)
    base_release_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("translation_releases.id"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    published_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    failed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    failure_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    frozen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TranslationReleaseItem(Base):
    __tablename__ = "translation_release_items"

    release_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("translation_releases.id"), primary_key=True)
    translation_value_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("translation_values.id"), primary_key=True)
    translation_value_version: Mapped[int] = mapped_column(BigInteger, nullable=False)


class UserLocalePreference(Base):
    __tablename__ = "user_locale_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    interface_locale_code: Mapped[str] = mapped_column(ForeignKey("locales.code"), nullable=False)
    content_locale_codes: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    timezone: Mapped[str | None] = mapped_column(String)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class NotificationMessageSnapshot(Base):
    __tablename__ = "notification_message_snapshots"

    notification_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notifications.id"), primary_key=True)
    locale_code: Mapped[str] = mapped_column(ForeignKey("locales.code"), nullable=False)
    translation_release_code: Mapped[str | None] = mapped_column(String)
    message_key: Mapped[str] = mapped_column(String, nullable=False)
    message_params: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    rendered_subject: Mapped[str | None] = mapped_column(Text)
    rendered_body: Mapped[str | None] = mapped_column(Text)
    rendered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class PublicationTranslation(Base):
    __tablename__ = "publication_translations"

    publication_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("publications.id"), primary_key=True)
    locale_code: Mapped[str] = mapped_column(ForeignKey("locales.code"), primary_key=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String, default="draft", nullable=False)
    translation_type: Mapped[str] = mapped_column(String, default="human", nullable=False)
    source_publication_version: Mapped[int] = mapped_column(BigInteger, nullable=False)
    translated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    version: Mapped[int] = mapped_column(BigInteger, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class TranslationReleaseAudit(Base):
    __tablename__ = "translation_release_audit"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    release_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("translation_releases.id", ondelete="SET NULL")
    )
    translation_value_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("translation_values.id", ondelete="SET NULL")
    )
    action: Mapped[str] = mapped_column(String, nullable=False)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    before_state: Mapped[dict | None] = mapped_column(JSONB)
    after_state: Mapped[dict | None] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
