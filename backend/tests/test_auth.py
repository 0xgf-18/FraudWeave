from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from fastapi.testclient import TestClient

from tests.conftest import make_client


def register(client: TestClient) -> dict[str, Any]:
    response = client.post("/api/v1/devices/register", json={"platform": "android"})
    assert response.status_code == 201, response.text
    return cast(dict[str, Any], response.json())


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_register_and_identity_flow(client: TestClient) -> None:
    tokens = register(client)
    assert tokens["token_type"] == "bearer"
    assert tokens["expires_in"] == 900
    me = client.get("/api/v1/devices/me", headers=auth_header(str(tokens["access_token"])))
    assert me.status_code == 200
    assert me.json()["device_id"] == tokens["device_id"]


def test_missing_and_invalid_token_use_error_envelope(client: TestClient) -> None:
    missing = client.get("/api/v1/devices/me")
    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "missing_token"
    bad = client.get("/api/v1/devices/me", headers=auth_header("not-a-jwt"))
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "invalid_token"
    assert bad.json()["error"]["request_id"]


def test_refresh_rotates_and_reuse_revokes_family(client: TestClient) -> None:
    first = register(client)
    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert rotated.status_code == 200
    second = rotated.json()
    assert second["refresh_token"] != first["refresh_token"]
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "refresh_token_reused"
    after = client.get("/api/v1/devices/me", headers=auth_header(str(second["access_token"])))
    assert after.status_code == 401
    assert after.json()["error"]["code"] == "session_revoked"


def test_revoke_invalidates_access_token(client: TestClient) -> None:
    tokens = register(client)
    headers = auth_header(str(tokens["access_token"]))
    revoked = client.post("/api/v1/auth/revoke", headers=headers)
    assert revoked.status_code == 200
    assert revoked.json()["revoked_sessions"] == 1
    after = client.get("/api/v1/devices/me", headers=headers)
    assert after.status_code == 401
    assert after.json()["error"]["code"] == "session_revoked"


def test_expired_access_token_is_rejected(tmp_path: Path) -> None:
    with make_client(tmp_path, access_ttl_seconds=-1) as client:
        tokens = register(client)
        me = client.get("/api/v1/devices/me", headers=auth_header(str(tokens["access_token"])))
        assert me.status_code == 401
        assert me.json()["error"]["code"] == "invalid_token"


def test_register_validation_is_strict(client: TestClient) -> None:
    bad = client.post(
        "/api/v1/devices/register", json={"platform": "android", "admin": "LEAK_ME_123"}
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "validation_error"
    assert "LEAK_ME_123" not in bad.text


def test_auth_rate_limit_returns_429(tmp_path: Path) -> None:
    with make_client(tmp_path, auth_rate_limit=2) as client:
        assert client.post("/api/v1/devices/register", json={"platform": "test"}).status_code == 201
        assert client.post("/api/v1/devices/register", json={"platform": "test"}).status_code == 201
        blocked = client.post("/api/v1/devices/register", json={"platform": "test"})
        assert blocked.status_code == 429
        body = blocked.json()["error"]
        assert body["code"] == "rate_limited"
        assert body["details"]["retry_after_seconds"] >= 1
