from __future__ import annotations

import asyncio
import json
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.services.evidence_vault import BACKEND_ROOT, worker_env
from app.worker.link_analyzer import (
    LinkError,
    Response,
    Target,
    _PinnedHTTPConnection,
    analyze_url,
    is_public_ip,
    resolve_public_ip,
    validate_shape,
)
from tests.conftest import make_client


def register(client: TestClient) -> dict[str, str]:
    response = client.post("/api/v1/devices/register", json={"platform": "test"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def post_link(client: TestClient, headers: dict[str, str], url: str) -> dict[str, Any]:
    response = client.post("/api/v1/checks", headers=headers, json={"kind": "link", "url": url})
    assert response.status_code == 201
    return cast(dict[str, Any], response.json())


def job_id_from(record: dict[str, Any]) -> str:
    assert len(record["pending_jobs"]) == 1
    raw = str(record["pending_jobs"][0])
    assert raw.startswith("analysis:")
    return raw.split(":", 1)[1]


def deep_ok(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "valid": True,
        "ok": True,
        "error": None,
        "final_url": "https://example.com/page",
        "final_host": "example.com",
        "redirect_count": 0,
        "redirect_hosts": [],
        "status_code": 200,
        "content_type": "text/html",
        "title": "Example",
        "has_password_form": False,
        "has_form": False,
        "used_http": False,
        "ip_literal": False,
        "punycode": False,
        "bytes_read": 120,
    }
    base.update(overrides)
    return base


def set_analyzer(client: TestClient, analyzer: Any) -> None:
    cast(Any, client.app).state.link_analyzer = analyzer


def test_link_check_queues_job_and_idor_is_blocked(client: TestClient) -> None:
    owner, other = register(client), register(client)
    record = post_link(client, owner, "https://bit.ly/abc123")
    assert record["status"] == "provisional"
    job_id = job_id_from(record)
    queued = client.get(f"/api/v1/analyses/{job_id}", headers=owner)
    assert queued.status_code == 200
    assert queued.json()["status"] == "queued" and queued.json()["attempts"] == 0
    assert queued.json()["decision_id"] == record["decision_id"]
    assert "target_url" not in queued.json()
    assert client.get(f"/api/v1/analyses/{job_id}", headers=other).status_code == 404
    assert client.post(f"/api/v1/analyses/{job_id}/run", headers=other).status_code == 404
    assert client.get(f"/api/v1/analyses/{job_id}").status_code == 401
    assert client.get("/api/v1/analyses/not-a-uuid", headers=owner).status_code == 404


def test_successful_deep_link_analysis_confirms_high_risk(client: TestClient) -> None:
    owner = register(client)
    record = post_link(client, owner, "https://bit.ly/abc123")
    job_id = job_id_from(record)

    async def analyzer(url: str, **kwargs: Any) -> dict[str, Any]:
        assert kwargs["allowed_hosts"] == []
        return deep_ok(redirect_count=2, has_password_form=True, used_http=True)

    set_analyzer(client, analyzer)
    run = client.post(f"/api/v1/analyses/{job_id}/run", headers=owner)
    assert run.status_code == 200
    body = run.json()
    assert body["status"] == "succeeded" and body["attempts"] == 1
    assert body["error_code"] is None and body["result"]["final_host"] == "example.com"
    decision = client.get(f"/api/v1/checks/{record['decision_id']}", headers=owner).json()
    assert decision["status"] == "confirmed" and decision["risk_band"] == "high"
    assert decision["pending_jobs"] == []
    codes = {reason["code"] for reason in decision["reasons"]}
    assert {"credential_request", "shortener_chain", "url_uses_http"} <= codes
    again = client.post(f"/api/v1/analyses/{job_id}/run", headers=owner).json()
    assert again["status"] == "succeeded" and again["attempts"] == 1
    assert client.get("/api/v1/audit/verify", headers=owner).json()["ok"] is True


def test_neutral_deep_result_on_low_link_is_rejected_not_safe(client: TestClient) -> None:
    owner = register(client)
    record = post_link(client, owner, "https://example.com/page")
    assert record["risk_band"] == "low"
    job_id = job_id_from(record)

    async def analyzer(url: str, **kwargs: Any) -> dict[str, Any]:
        return deep_ok()

    set_analyzer(client, analyzer)
    assert (
        client.post(f"/api/v1/analyses/{job_id}/run", headers=owner).json()["status"] == "succeeded"
    )
    decision = client.get(f"/api/v1/checks/{record['decision_id']}", headers=owner).json()
    assert decision["status"] == "rejected" and decision["risk_band"] == "low"
    assert decision["pending_jobs"] == [] and decision["reasons"] == []
    assert any("cannot guarantee" in item for item in decision["limits"])
    assert "not a guarantee" in decision["recommended_next_step"]


def test_neutral_deep_result_keeps_fast_path_confirmed(client: TestClient) -> None:
    owner = register(client)
    record = post_link(client, owner, "https://bit.ly/abc123")
    job_id = job_id_from(record)

    async def analyzer(url: str, **kwargs: Any) -> dict[str, Any]:
        return deep_ok()

    set_analyzer(client, analyzer)
    client.post(f"/api/v1/analyses/{job_id}/run", headers=owner)
    decision = client.get(f"/api/v1/checks/{record['decision_id']}", headers=owner).json()
    assert decision["status"] == "confirmed" and decision["risk_band"] == "suspicious"
    assert "shortener_chain" in {reason["code"] for reason in decision["reasons"]}


def test_analyzer_failure_downgrades_low_link_to_inconclusive(client: TestClient) -> None:
    owner = register(client)
    record = post_link(client, owner, "https://example.com/page")
    job_id = job_id_from(record)

    async def analyzer(url: str, **kwargs: Any) -> dict[str, Any]:
        return {"valid": False, "ok": False, "error": "timeout"}

    set_analyzer(client, analyzer)
    job = client.post(f"/api/v1/analyses/{job_id}/run", headers=owner).json()
    assert job["status"] == "failed" and job["error_code"] == "timeout"
    decision = client.get(f"/api/v1/checks/{record['decision_id']}", headers=owner).json()
    assert decision["status"] == "inconclusive" and decision["pending_jobs"] == []
    assert "analyzer_unavailable" in {reason["code"] for reason in decision["reasons"]}


def test_analyzer_failure_keeps_provisional_warning_for_high_link(client: TestClient) -> None:
    owner = register(client)
    record = post_link(client, owner, "http://xn--bank-xyz.com@1.2.3.4/login")
    job_id = job_id_from(record)

    async def analyzer(url: str, **kwargs: Any) -> dict[str, Any]:
        return {"valid": False, "ok": False, "error": "ssrf_blocked"}

    set_analyzer(client, analyzer)
    job = client.post(f"/api/v1/analyses/{job_id}/run", headers=owner).json()
    assert job["status"] == "failed" and job["error_code"] == "ssrf_blocked"
    decision = client.get(f"/api/v1/checks/{record['decision_id']}", headers=owner).json()
    assert decision["status"] == "provisional" and decision["risk_band"] == "high"
    assert decision["pending_jobs"] == []
    assert "analyzer_unavailable" in {reason["code"] for reason in decision["reasons"]}


def test_slow_analyzer_times_out_without_hanging(tmp_path: Path) -> None:
    with make_client(tmp_path, deep_job_timeout_seconds=0.2, deep_link_timeout_seconds=0.1) as slow:
        owner = register(slow)
        record = post_link(slow, owner, "https://example.com/page")
        job_id = job_id_from(record)

        async def analyzer(url: str, **kwargs: Any) -> dict[str, Any]:
            await asyncio.sleep(2)
            return deep_ok()

        set_analyzer(slow, analyzer)
        job = slow.post(f"/api/v1/analyses/{job_id}/run", headers=owner).json()
        assert job["status"] == "failed" and job["error_code"] == "timeout"
        decision = slow.get(f"/api/v1/checks/{record['decision_id']}", headers=owner).json()
        assert decision["status"] == "inconclusive" and decision["pending_jobs"] == []


def test_real_worker_blocks_localhost_link_in_subprocess(client: TestClient) -> None:
    owner = register(client)
    record = post_link(client, owner, "http://127.0.0.1/login")
    job_id = job_id_from(record)
    job = client.post(f"/api/v1/analyses/{job_id}/run", headers=owner).json()
    assert job["status"] == "failed" and job["error_code"] == "ssrf_blocked"
    decision = client.get(f"/api/v1/checks/{record['decision_id']}", headers=owner).json()
    assert decision["pending_jobs"] == []
    assert "analyzer_unavailable" in {reason["code"] for reason in decision["reasons"]}


def test_ip_guard_blocks_private_metadata_and_mapped_addresses() -> None:
    blocked = [
        "127.0.0.1",
        "10.0.0.5",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "100.64.0.1",
        "0.0.0.0",  # noqa: S104
        "::1",
        "fe80::1",
        "fc00::1",
        "::ffff:127.0.0.1",
    ]
    assert all(not is_public_ip(item) for item in blocked)
    assert is_public_ip("8.8.8.8") and is_public_ip("2606:4700:4700::1111")


def test_url_shape_guard() -> None:
    target = validate_shape("https://Example.COM./path?q=1")
    assert target.host == "example.com" and target.port == 443 and target.scheme == "https"
    for url, code in (
        ("ftp://example.com/file", "unsupported_scheme"),
        ("file:///etc/passwd", "unsupported_scheme"),
        ("http://user:pass@example.com/", "url_userinfo"),
        ("http://example.com:8080/", "port_not_allowed"),
        ("http://example.com/\x00x", "invalid_url"),
        ("not a url", "unsupported_scheme"),
    ):
        with pytest.raises(LinkError) as caught:
            validate_shape(url)
        assert caught.value.code == code


def test_private_initial_target_never_calls_transport() -> None:
    called: list[int] = []

    def transport(target: Target, ip: str, timeout: float, max_bytes: int) -> Response:
        called.append(1)
        return Response(200, {}, b"ok")

    result = analyze_url(
        "http://intranet.example/", resolver=lambda host, port: "127.0.0.1", transport=transport
    )
    assert result["ok"] is False and result["error"] == "ssrf_blocked" and called == []


def test_redirect_to_private_target_is_blocked_before_second_fetch() -> None:
    calls: list[str] = []

    def resolver(host: str, port: int) -> str:
        return "93.184.216.34" if host == "public.example" else "10.0.0.8"

    def transport(target: Target, ip: str, timeout: float, max_bytes: int) -> Response:
        calls.append(target.host)
        return Response(302, {"location": "http://internal.example/secret"}, b"")

    result = analyze_url("http://public.example/", resolver=resolver, transport=transport)
    assert result["error"] == "ssrf_blocked" and calls == ["public.example"]


def _pub(host: str, port: int) -> str:
    return "93.184.216.34"


def test_redirect_scheme_loop_timeout_size_and_allowlist() -> None:
    def file_redirect(target: Target, ip: str, timeout: float, max_bytes: int) -> Response:
        return Response(302, {"location": "file:///etc/passwd"}, b"")

    assert (
        analyze_url("http://public.example/", resolver=_pub, transport=file_redirect)["error"]
        == "unsupported_scheme"
    )
    loop_calls: list[int] = []

    def loop(target: Target, ip: str, timeout: float, max_bytes: int) -> Response:
        loop_calls.append(1)
        return Response(302, {"location": "https://public.example/next"}, b"")

    assert analyze_url("http://public.example/", resolver=_pub, transport=loop)["error"] == (
        "too_many_redirects"
    )
    assert len(loop_calls) == 6

    def timed_out(target: Target, ip: str, timeout: float, max_bytes: int) -> Response:
        raise TimeoutError

    assert (
        analyze_url("http://public.example/", resolver=_pub, transport=timed_out)["error"]
        == "timeout"
    )

    def huge(target: Target, ip: str, timeout: float, max_bytes: int) -> Response:
        return Response(200, {}, b"x" * 11)

    assert (
        analyze_url("http://public.example/", resolver=_pub, transport=huge, max_bytes=10)["error"]
        == "response_too_large"
    )

    def denied(target: Target, ip: str, timeout: float, max_bytes: int) -> Response:
        raise AssertionError("must not fetch")

    denied_result = analyze_url(
        "http://evil.example/", resolver=_pub, transport=denied, allowed_hosts=["example.com"]
    )
    assert denied_result["error"] == "host_allowlist_denied"


def test_allowed_fetch_extracts_bounded_signals() -> None:
    page = b"<html><title> Hello &amp; welcome </title><form><input type='password'></form></html>"

    def transport(target: Target, ip: str, timeout: float, max_bytes: int) -> Response:
        return Response(200, {"content-type": "text/html; charset=utf-8"}, page)

    result = analyze_url(
        "https://public.example/page?token=secret",
        resolver=_pub,
        transport=transport,
        allowed_hosts=["public.example"],
    )
    assert result["ok"] is True and result["valid"] is True
    assert result["final_url"] == "https://public.example/page"
    assert "token" not in result["final_url"]
    assert result["title"] == "Hello & welcome"
    assert result["has_password_form"] is True and result["has_form"] is True
    assert result["bytes_read"] == len(page)


def test_resolve_public_ip_rejects_private_and_accepts_global(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def private_dns(host: str, port: int, type: int = 0) -> list[Any]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", port))]

    monkeypatch.setattr(socket, "getaddrinfo", private_dns)
    with pytest.raises(LinkError) as blocked:
        resolve_public_ip("metadata.example", 80)
    assert blocked.value.code == "ssrf_blocked"

    def public_dns(host: str, port: int, type: int = 0) -> list[Any]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(socket, "getaddrinfo", public_dns)
    assert resolve_public_ip("public.example", 443) == "93.184.216.34"


def test_pinned_connection_connects_to_validated_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_create(address: tuple[str, int], timeout: Any = None) -> Any:
        captured["address"] = address
        raise OSError("stop")

    monkeypatch.setattr(socket, "create_connection", fake_create)
    connection = _PinnedHTTPConnection("public.example", 80, "93.184.216.34", 2.0)
    with pytest.raises(OSError):
        connection.connect()
    assert captured["address"] == ("93.184.216.34", 80)


def test_link_worker_subprocess_env_and_import_isolation() -> None:
    env = worker_env()
    run = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "app.worker.link_analyzer"],
        cwd=str(BACKEND_ROOT),
        env=env,
        input=json.dumps({"url": "http://127.0.0.1/", "timeout_seconds": 1}),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert run.returncode == 0
    assert json.loads(run.stdout)["error"] == "ssrf_blocked"
    probe = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-c",
            "import sys, app.worker.link_analyzer; print(sorted(m for m in sys.modules if "
            "m.startswith(('sqlalchemy','app.db','app.api','app.services','app.core','redis'))))",
        ],
        cwd=str(BACKEND_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert probe.returncode == 0 and probe.stdout.strip() == "[]"
