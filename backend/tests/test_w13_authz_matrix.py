from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from tests.conftest import make_client

REVIEWER_KEY = "reviewer-secret-key-0123456789abcdef"
REVIEWER = {"X-Reviewer-Key": REVIEWER_KEY}
PUBLIC_ROUTES = {
    ("POST", "/api/v1/devices/register"),
    ("POST", "/api/v1/auth/refresh"),
}
_SAMPLE_ID = "00000000-0000-0000-0000-000000000000"


def _client(tmp_path: Path) -> TestClient:
    return make_client(tmp_path, reviewer_keys=json.dumps({"rev-1": REVIEWER_KEY}))


def _routes(client: TestClient) -> list[tuple[str, str]]:
    schema = client.get("/openapi.json").json()
    routes: list[tuple[str, str]] = []
    for path, operations in schema["paths"].items():
        if not path.startswith("/api/v1"):
            continue
        for method in operations:
            if method.upper() not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                continue
            concrete = path
            while "{" in concrete:
                start = concrete.index("{")
                end = concrete.index("}", start)
                concrete = concrete[:start] + _SAMPLE_ID + concrete[end + 1 :]
            routes.append((method.upper(), concrete))
    return sorted(routes)


def _is_reviewer_route(path: str) -> bool:
    return path.startswith("/api/v1/security")


def _device_token(client: TestClient) -> dict[str, str]:
    response = client.post("/api/v1/devices/register", json={"platform": "test"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_every_route_is_classified_public_device_or_reviewer(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        routes = _routes(client)
        reviewer = [r for r in routes if _is_reviewer_route(r[1])]
        public = [r for r in routes if r in PUBLIC_ROUTES]
        device = [r for r in routes if r not in public and not _is_reviewer_route(r[1])]
        assert len(routes) == len(set(routes))
        assert routes == sorted(routes)
        assert public == sorted(PUBLIC_ROUTES)
        assert all(method in {"GET", "POST", "PATCH"} for method, _ in reviewer)
        assert {path for _, path in reviewer} >= {
            "/api/v1/security/events",
            "/api/v1/security/detections",
            "/api/v1/security/integrity",
        }
        assert len(device) >= 12
        assert len(reviewer) >= 9


def test_anonymous_requests_never_reach_a_protected_handler(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        for method, path in _routes(client):
            if (method, path) in PUBLIC_ROUTES:
                continue
            response = client.request(method, path)
            assert response.status_code in {401, 403}, (method, path, response.status_code)
            code = response.json()["error"]["code"]
            if _is_reviewer_route(path):
                assert code == "missing_reviewer_key", (method, path)
            else:
                assert code == "missing_token", (method, path)


def test_reviewer_key_is_rejected_on_device_routes(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        for method, path in _routes(client):
            if (method, path) in PUBLIC_ROUTES or _is_reviewer_route(path):
                continue
            response = client.request(method, path, headers=REVIEWER)
            assert response.status_code == 403, (method, path, response.status_code)
            assert response.json()["error"]["code"] == "forbidden_role"
        assert client.get("/api/v1/devices/me", headers=REVIEWER).status_code == 403


def test_device_token_is_rejected_on_reviewer_routes(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        device = _device_token(client)
        reviewer_routes = [r for r in _routes(client) if _is_reviewer_route(r[1])]
        assert reviewer_routes
        for method, path in reviewer_routes:
            response = client.request(method, path, headers=device)
            assert response.status_code == 403, (method, path, response.status_code)
            assert response.json()["error"]["code"] == "forbidden_role"
            bad = client.request(method, path, headers={**device, "X-Reviewer-Key": "wrong-key"})
            assert bad.status_code == 401, (method, path, bad.status_code)
            assert bad.json()["error"]["code"] == "invalid_reviewer_key"


def test_public_routes_work_without_auth_and_dashboard_is_a_data_free_shell(
    tmp_path: Path,
) -> None:
    with _client(tmp_path) as client:
        page = client.get("/dashboard/")
        assert page.status_code == 200
        assert "text/html" in page.headers["content-type"]
        assert "default-src 'self'" in page.headers["content-security-policy"]
        assert page.headers["x-frame-options"] == "DENY"
        assert page.headers["x-content-type-options"] == "nosniff"
        assert client.get("/api/v1/security/events").status_code == 401
