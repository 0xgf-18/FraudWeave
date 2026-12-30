from __future__ import annotations

from fastapi.testclient import TestClient


def test_healthz_does_not_touch_dependencies(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "scamstop-api", "version": "0.1.0"}


def test_readyz_reports_ready(client: TestClient) -> None:
    response = client.get("/readyz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert {c["name"] for c in body["checks"]} == {"postgres", "redis"}


def test_readyz_returns_503_when_dependency_down(degraded_client: TestClient) -> None:
    response = degraded_client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert body["error"]["request_id"]


def test_request_id_is_validated_or_replaced(client: TestClient) -> None:
    good = client.get("/healthz", headers={"X-Request-ID": "req-12345678"})
    assert good.headers["X-Request-ID"] == "req-12345678"
    bad = client.get("/healthz", headers={"X-Request-ID": "bad id"})
    assert bad.headers["X-Request-ID"] != "bad id"
    assert len(bad.headers["X-Request-ID"]) == 32
