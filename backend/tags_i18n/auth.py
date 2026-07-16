from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Callable

from fastapi import Depends, HTTPException, status


@dataclass(frozen=True, slots=True)
class LocalizationActor:
    user_id: str
    permissions: frozenset[str]


async def get_localization_actor() -> LocalizationActor:
    """Deny-by-default integration hook.

    The TAGS core backend must override this dependency with its authenticated
    actor resolver. Keeping the default closed prevents the reference module
    from accidentally exposing admin routes when copied into an application.
    """
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="LOCALIZATION_AUTH_NOT_CONFIGURED",
    )


def require_permission(permission: str) -> Callable[..., LocalizationActor]:
    async def dependency(
        actor: Annotated[LocalizationActor, Depends(get_localization_actor)],
    ) -> LocalizationActor:
        if permission not in actor.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="PERMISSION_DENIED",
            )
        return actor

    dependency.__name__ = f"require_{permission.replace('.', '_')}"
    return dependency


LocalizationViewer = Annotated[
    LocalizationActor,
    Depends(require_permission("localization.view")),
]
LocalizationManager = Annotated[
    LocalizationActor,
    Depends(require_permission("localization.manage")),
]
LocalizationReviewer = Annotated[
    LocalizationActor,
    Depends(require_permission("localization.review")),
]
LocalizationPublisher = Annotated[
    LocalizationActor,
    Depends(require_permission("localization.publish")),
]
