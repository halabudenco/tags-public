from __future__ import annotations

from dataclasses import dataclass
import os

from .release import TranslationReleaseManager
from .service import TranslationService


@dataclass(slots=True)
class LocalizationApplication:
    """Reference in-memory composition root.

    The reference application is suitable for unit tests, offline compilation
    and single-process tooling. Production API workers must use a PostgreSQL-
    backed implementation. To prevent accidental deployment, construction is
    denied when ``TAGS_ENV=production`` unless explicitly overridden.
    """

    service: TranslationService
    releases: TranslationReleaseManager

    @classmethod
    def create(
        cls,
        *,
        source_locale: str = "ru",
        allow_in_memory_in_production: bool = False,
    ) -> "LocalizationApplication":
        environment = os.getenv("TAGS_ENV", "development").strip().lower()
        if environment == "production" and not allow_in_memory_in_production:
            raise RuntimeError("IN_MEMORY_LOCALIZATION_DISABLED_IN_PRODUCTION")
        service = TranslationService(source_locale=source_locale)
        releases = TranslationReleaseManager(service)
        return cls(service=service, releases=releases)
