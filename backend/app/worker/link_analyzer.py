"""SSRF-safe single-job link analyzer (W7-8).

Isolated process: no DB/auth imports. Fetches only http/https on ports 80/443,
resolves once, rejects non-public IPs, pins the validated IP for connect, and
re-validates every redirect before following it.
"""

from __future__ import annotations

import html
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlsplit

from app.worker.website_intel import analyze_website

MAX_URL_LEN = 2048
MAX_REDIRECTS = 5
MAX_BYTES = 256 * 1024
DEFAULT_TIMEOUT = 5.0
ALLOWED_PORTS = {80, 443}
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_PASSWORD_RE = re.compile(r"<input[^>]+type\s*=\s*[\"']?password", re.IGNORECASE)
_FORM_RE = re.compile(r"<form\b", re.IGNORECASE)


class LinkError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Target:
    scheme: str
    host: str
    port: int
    path_query: str
    is_ip_literal: bool
    is_punycode: bool


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]
    body: bytes


def validate_shape(url: str) -> Target:
    if not isinstance(url, str) or not url or len(url) > MAX_URL_LEN:
        raise LinkError("invalid_url")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in url):
        raise LinkError("invalid_url")
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"}:
        raise LinkError("unsupported_scheme")
    if parts.username is not None or parts.password is not None:
        raise LinkError("url_userinfo")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host or "%" in host:
        raise LinkError("invalid_url")
    try:
        ascii_host = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise LinkError("invalid_url") from exc
    port = parts.port
    if port is None:
        port = 443 if scheme == "https" else 80
    if port not in ALLOWED_PORTS:
        raise LinkError("port_not_allowed")
    is_ip = False
    try:
        ipaddress.ip_address(ascii_host)
        is_ip = True
    except ValueError:
        pass
    path_query = parts.path or "/"
    if parts.query:
        path_query = f"{path_query}?{parts.query}"
    return Target(
        scheme=scheme,
        host=ascii_host,
        port=port,
        path_query=path_query,
        is_ip_literal=is_ip,
        is_punycode=ascii_host.startswith("xn--") or ".xn--" in ascii_host,
    )


def is_public_ip(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return bool(
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def host_allowlist() -> list[str]:
    raw = os.environ.get("SCAMSTOP_DEEP_HOST_ALLOWLIST", "")
    return [item.strip().lower().rstrip(".") for item in raw.split(",") if item.strip()]


def enforce_allowlist(host: str, allowed: list[str] | None = None) -> None:
    allowed = host_allowlist() if allowed is None else allowed
    if not allowed:
        return
    if not any(host == entry or host.endswith("." + entry) for entry in allowed):
        raise LinkError("host_allowlist_denied")


def resolve_public_ip(host: str, port: int) -> str:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise LinkError("dns_failed") from exc
    addresses = sorted({str(info[4][0]) for info in infos})
    if not addresses:
        raise LinkError("dns_failed")
    # Reject if ANY resolved address is non-public (mixed DNS / rebinding guard).
    if not all(is_public_ip(address) for address in addresses):
        raise LinkError("ssrf_blocked")
    return addresses[0]


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, connect_ip: str, timeout: float):
        super().__init__(host, port=port, timeout=timeout)
        self._connect_ip = connect_ip

    def connect(self) -> None:
        self.sock = socket.create_connection((self._connect_ip, self.port), self.timeout)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(
        self, host: str, port: int, connect_ip: str, timeout: float, context: ssl.SSLContext
    ):
        super().__init__(host, port=port, timeout=timeout, context=context)
        self._connect_ip = connect_ip
        self._ssl_context = context

    def connect(self) -> None:
        sock = socket.create_connection((self._connect_ip, self.port), self.timeout)
        self.sock = self._ssl_context.wrap_socket(sock, server_hostname=self.host)


def default_transport(target: Target, connect_ip: str, timeout: float, max_bytes: int) -> Response:
    connection: http.client.HTTPConnection
    if target.scheme == "https":
        connection = _PinnedHTTPSConnection(
            target.host, target.port, connect_ip, timeout, ssl.create_default_context()
        )
    else:
        connection = _PinnedHTTPConnection(target.host, target.port, connect_ip, timeout)
    try:
        connection.request(
            "GET",
            target.path_query,
            headers={"Host": target.host, "User-Agent": "ScamStopLinkSandbox/1.0"},
        )
        response = connection.getresponse()
        body = response.read(max_bytes + 1)
        if len(body) > max_bytes:
            raise LinkError("response_too_large")
        headers = {key.lower(): value for key, value in response.getheaders()}
        return Response(status=response.status, headers=headers, body=body)
    finally:
        connection.close()


Resolver = Callable[[str, int], str]
Transport = Callable[[Target, str, float, int], Response]


def _extract_title(body: bytes) -> str | None:
    text = body[:MAX_BYTES].decode("utf-8", errors="ignore")
    match = _TITLE_RE.search(text)
    if not match:
        return None
    title = re.sub(r"<[^>]+>", " ", match.group(1))
    title = " ".join(html.unescape(title).split())
    return title[:160] or None


def analyze_url(
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = MAX_BYTES,
    max_redirects: int = MAX_REDIRECTS,
    resolver: Resolver = resolve_public_ip,
    transport: Transport = default_transport,
    allowed_hosts: list[str] | None = None,
) -> dict[str, Any]:
    timeout = max(0.5, min(float(timeout), 10.0))
    current = url
    redirect_hosts: list[str] = []
    redirect_chain: list[dict[str, Any]] = []
    used_http = False
    first: Target | None = None
    try:
        for hop in range(max_redirects + 1):
            target = validate_shape(current)
            enforce_allowlist(target.host, allowed_hosts)
            if first is None:
                first = target
            if target.scheme == "http":
                used_http = True
            ip = resolver(target.host, target.port)
            if not is_public_ip(ip):
                raise LinkError("ssrf_blocked")
            try:
                response = transport(target, ip, timeout, max_bytes)
            except LinkError:
                raise
            except TimeoutError as exc:
                raise LinkError("timeout") from exc
            except ssl.SSLError as exc:
                raise LinkError("tls_error") from exc
            except (OSError, http.client.HTTPException) as exc:
                raise LinkError("fetch_failed") from exc
            if len(response.body) > max_bytes:
                raise LinkError("response_too_large")
            redirect_chain.append(
                {
                    "url": current,
                    "host": target.host,
                    "status": response.status,
                    "scheme": target.scheme,
                    "is_punycode": target.is_punycode,
                    "is_ip_literal": target.is_ip_literal,
                }
            )
            location = response.headers.get("location")
            if response.status in {301, 302, 303, 307, 308} and location:
                if hop >= max_redirects:
                    raise LinkError("too_many_redirects")
                current = urljoin(current, location)
                redirect_hosts.append((urlsplit(current).hostname or "").rstrip(".").lower())
                continue
            body = response.body[:max_bytes]
            content_type = response.headers.get("content-type", "").split(";")[0].strip().lower()
            text = body.decode("utf-8", errors="ignore")
            final = urlsplit(current)
            final_url = f"{final.scheme}://{final.netloc}{final.path or '/'}"
            host = (final.hostname or "").lower()
            site_intel = analyze_website(
                current,
                final_url,
                text,
                redirect_chain,
                status_code=response.status,
                content_type=content_type,
            )
            return {
                "valid": True,
                "ok": True,
                "error": None,
                "final_url": final_url,
                "final_host": host,
                "redirect_count": len(redirect_hosts),
                "redirect_hosts": redirect_hosts,
                "redirect_chain": redirect_chain,
                "status_code": response.status,
                "content_type": content_type,
                "title": _extract_title(body),
                "has_password_form": bool(_PASSWORD_RE.search(text)),
                "has_form": bool(_FORM_RE.search(text)),
                "used_http": used_http,
                "ip_literal": bool(first and first.is_ip_literal),
                "punycode": bool(first and first.is_punycode),
                "bytes_read": len(body),
                "website_intel": site_intel,
            }
    except LinkError as exc:
        return {
            "valid": False,
            "ok": False,
            "error": exc.code,
            "final_url": None,
            "final_host": None,
        }
    raise LinkError("fetch_failed")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    _ = args
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        url = payload.get("url")
        timeout = payload.get("timeout_seconds", DEFAULT_TIMEOUT)
        if not isinstance(url, str):
            raise ValueError("url required")
        allowed_raw = payload.get("allowed_hosts")
        allowed = (
            [str(item).lower() for item in allowed_raw] if isinstance(allowed_raw, list) else None
        )
        result = analyze_url(url, timeout=float(timeout), allowed_hosts=allowed)
    except (ValueError, TypeError, json.JSONDecodeError):
        result = {"valid": False, "ok": False, "error": "invalid_input"}
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
