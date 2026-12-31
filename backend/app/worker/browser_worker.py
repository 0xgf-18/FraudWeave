"""Optional isolated dynamic browser worker (stdlib only).
Runs a disposable headless Chromium/Edge against a loopback replay of already-fetched HTML.
No direct external network: all browser traffic goes through an allowlist proxy that only
serves the loopback replay authority; DNS is disabled for every non-loopback host.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

VERSION = "browser-dynamic-1.0.0"
MAX_HTML_BYTES = 512_000
MAX_RENDER_BYTES = 768_000
DEFAULT_TIMEOUT_S = 12.0


class _QuietServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        return


def start_replay_server(html_bytes: bytes):
    server = _QuietServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    port = server.server_address[1]
    authority = f"127.0.0.1:{port}"
    stats = {"allowed": 0, "blocked": 0}
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            return

        def _respond(self, code: int, body: bytes, ctype: str = "text/plain"):
            try:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)
            except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                pass

        def _allow(self, absolute: str) -> tuple[bool, str]:
            if absolute.startswith("/"):
                return self.headers.get("Host", "") == authority, absolute
            parts = urlsplit(absolute)
            if parts.scheme not in ("http", "https"):
                return False, "/"
            host = (parts.hostname or "") + (f":{parts.port}" if parts.port else "")
            return parts.scheme == "http" and host == authority, parts.path or "/"

        def _handle(self, allow_body: bool = False):
            raw = self.path
            ok, route = self._allow(raw)
            with lock:
                stats["allowed" if ok else "blocked"] += 1
            if not ok:
                self._respond(403, b"blocked by egress policy")
                return
            if not allow_body or self.command not in ("GET", "HEAD", "POST"):
                self._respond(405, b"method not allowed")
                return
            if self.command == "POST":
                length = min(int(self.headers.get("Content-Length") or 0), 4096)
                if length > 0:
                    self.rfile.read(length)
                self._respond(403, b"form submission blocked")
                return
            if route not in ("/", "/index.html"):
                self._respond(404, b"not in replay snapshot")
                return
            self._respond(200, html_bytes, "text/html; charset=utf-8")

        def do_GET(self):
            self._handle(True)

        def do_HEAD(self):
            self._handle(True)

        def do_POST(self):
            self._handle(True)

        def do_CONNECT(self):
            with lock:
                stats["blocked"] += 1
            self._respond(403, b"CONNECT blocked by egress policy")

        def do_OPTIONS(self):
            with lock:
                stats["blocked"] += 1
            self._respond(403, b"options blocked")

    server.RequestHandlerClass = Handler
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port, authority, stats, lock


def find_browser() -> str | None:
    env = os.environ.get("SCAMSTOP_BROWSER_EXE", "").strip()
    if env and Path(env).is_file():
        return env
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    return next((p for p in candidates if Path(p).is_file()), None)


def _echo(stream, cap: int, sink: list[bytes]) -> None:
    total = 0
    try:
        while total < cap:
            chunk = stream.read(min(4096, cap - total))
            if not chunk:
                break
            sink.append(chunk)
            total += len(chunk)
    except Exception:
        pass
    finally:
        try:
            stream.close()
        except Exception:
            pass


def run_browser(url: str, profile: Path, timeout_s: float) -> dict:
    exe = find_browser()
    if not exe:
        return {"status": "unavailable", "error": "browser_executable_not_found"}
    args = [
        exe,
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--disable-background-networking",
        "--disable-component-update",
        "--disable-sync",
        "--disable-translate",
        "--disable-default-apps",
        "--disable-breakpad",
        "--disable-domain-reliability",
        "--disable-client-side-phishing-detection",
        "--no-pings",
        "--metrics-recording-only",
        "--disable-dev-shm-usage",
        "--renderer-process-limit=1",
        "--js-flags=--max-old-space-size=64",
        "--proxy-server=" + url["proxy"],
        "--proxy-bypass-list=<-loopback>",
        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
        "--user-data-dir=" + str(profile),
        "--virtual-time-budget=2000",
        "--dump-dom",
        url["target"],
    ]
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "SYSTEMROOT",
            "WINDIR",
            "TEMP",
            "TMP",
            "PATH",
            "LOCALAPPDATA",
            "APPDATA",
            "PROGRAMFILES",
            "PROGRAMFILES(X86)",
        }
    }
    proc = subprocess.Popen(
        args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, stdin=subprocess.DEVNULL
    )
    out_parts: list[bytes] = []
    err_parts: list[bytes] = []
    t_out = threading.Thread(
        target=_echo, args=(proc.stdout, MAX_RENDER_BYTES, out_parts), daemon=True
    )
    t_err = threading.Thread(target=_echo, args=(proc.stderr, 8192, err_parts), daemon=True)
    t_out.start()
    t_err.start()
    timed_out = False
    limit_hit = False
    start = time.perf_counter()
    deadline = start + timeout_s
    while proc.poll() is None and time.perf_counter() < deadline:
        if sum(len(x) for x in out_parts) >= MAX_RENDER_BYTES:
            limit_hit = True
            break
        time.sleep(0.05)
    if proc.poll() is None:
        timed_out = not limit_hit
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=10
            )
        else:
            proc.kill()
    try:
        proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    t_out.join(timeout=1)
    t_err.join(timeout=1)
    return {
        "status": "rendered" if out_parts else "error",
        "process_exit": proc.returncode,
        "timed_out": timed_out,
        "limit_hit": limit_hit,
        "elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
        "html": b"".join(out_parts).decode("utf-8", errors="replace"),
        "stderr": b"".join(err_parts).decode("utf-8", errors="replace")[:1000],
    }


def analyze_dynamic(url: str, html: str, timeout_s: float = DEFAULT_TIMEOUT_S) -> dict:
    started = time.perf_counter()
    time.monotonic()
    if urlsplit(url).scheme not in ("http", "https"):
        return {"status": "blocked", "error": "unsupported_url_scheme", "version": VERSION}
    body = html.encode("utf-8", errors="replace")[:MAX_HTML_BYTES]
    server, port, _authority, stats, _lock = start_replay_server(body)
    tmp = Path(tempfile.mkdtemp(prefix="scamstop-browser-"))
    profile = tmp / "profile"
    profile.mkdir(parents=True, exist_ok=True)
    result: dict = {}
    try:
        replay = f"http://127.0.0.1:{port}/"
        result = run_browser(
            {"target": replay, "proxy": f"http://127.0.0.1:{port}"},
            profile,
            max(1.0, min(float(timeout_s), 30.0)),
        )
        result.update(
            {
                "version": VERSION,
                "egress_allowed": stats["allowed"],
                "egress_blocked": stats["blocked"],
                "total_elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
            }
        )
        result["rendered_bytes"] = len(result.get("html", "").encode("utf-8", errors="replace"))
        result["html"] = result.get("html", "")[:MAX_RENDER_BYTES]
        return result
    finally:
        server.shutdown()
        server.server_close()
        shutil.rmtree(tmp, ignore_errors=True)
        result["profile_disposed"] = not tmp.exists()


def main() -> int:
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        raw = sys.stdin.read(1_200_000)
        payload = json.loads(raw)
        result = analyze_dynamic(
            str(payload.get("url") or ""),
            str(payload.get("html") or ""),
            float(payload.get("timeout_s") or DEFAULT_TIMEOUT_S),
        )
    except Exception as exc:
        result = {"status": "error", "error": f"{type(exc).__name__}: {exc}", "version": VERSION}
    sys.stdout.write(json.dumps(result, ensure_ascii=False))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
