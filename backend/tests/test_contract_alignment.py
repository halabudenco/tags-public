from pathlib import Path

import yaml

from tags_i18n.routes import router


def test_fastapi_routes_match_openapi_paths() -> None:
    package_root = Path(__file__).resolve().parents[2]
    contract = yaml.safe_load((package_root / "api" / "openapi-i18n.yaml").read_text(encoding="utf-8"))
    openapi_paths = set(contract["paths"])
    route_paths = {route.path for route in router.routes}
    assert route_paths == openapi_paths


def test_operation_ids_are_unique() -> None:
    package_root = Path(__file__).resolve().parents[2]
    contract = yaml.safe_load((package_root / "api" / "openapi-i18n.yaml").read_text(encoding="utf-8"))
    operation_ids = [
        operation["operationId"]
        for path_item in contract["paths"].values()
        for method, operation in path_item.items()
        if method.lower() in {"get", "post", "put", "patch", "delete"}
    ]
    assert len(operation_ids) == len(set(operation_ids))


def test_every_admin_operation_declares_required_permission() -> None:
    package_root = Path(__file__).resolve().parents[2]
    contract = yaml.safe_load((package_root / "api" / "openapi-i18n.yaml").read_text(encoding="utf-8"))
    missing = []
    for path, path_item in contract["paths"].items():
        if not path.startswith("/v1/admin/"):
            continue
        for method, operation in path_item.items():
            if method.lower() not in {"get", "post", "put", "patch", "delete"}:
                continue
            if not operation.get("x-required-permission"):
                missing.append((method.upper(), path))
    assert not missing, missing
