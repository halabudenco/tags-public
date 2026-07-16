from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tags_i18n.auth import LocalizationActor, get_localization_actor
from tags_i18n.routes import router


def build_client(actor: LocalizationActor | None = None) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    if actor is not None:
        app.dependency_overrides[get_localization_actor] = lambda: actor
    return TestClient(app)


def test_admin_route_is_deny_by_default() -> None:
    response = build_client().get("/v1/admin/i18n/coverage")
    assert response.status_code == 503
    assert response.json()["detail"] == "LOCALIZATION_AUTH_NOT_CONFIGURED"


def test_admin_route_requires_specific_permission() -> None:
    actor = LocalizationActor(user_id="u1", permissions=frozenset({"localization.view"}))
    response = build_client(actor).post(
        "/v1/admin/i18n/locales",
        json={
            "code": "ro",
            "display_name": "Romanian",
            "native_name": "Română",
            "direction": "ltr",
        },
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "PERMISSION_DENIED"


def test_authorized_admin_reaches_reference_handler() -> None:
    actor = LocalizationActor(user_id="u1", permissions=frozenset({"localization.manage"}))
    response = build_client(actor).post(
        "/v1/admin/i18n/locales",
        json={
            "code": "ro",
            "display_name": "Romanian",
            "native_name": "Română",
            "direction": "ltr",
        },
    )
    assert response.status_code == 501
