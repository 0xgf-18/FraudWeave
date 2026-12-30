from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import make_client

REVIEWER_KEY = "reviewer-secret-key-0123456789abcdef"


def test_dashboard_assets_are_self_hosted_and_csp_hardened(tmp_path: Path) -> None:
    with make_client(tmp_path, reviewer_keys=json.dumps({"rev-1": REVIEWER_KEY})) as client:
        page = client.get("/dashboard/")
        assert page.status_code == 200
        html = page.text
        assert "Reviewer key" in html
        assert 'role="tablist"' in html
        assert 'aria-live="polite"' in html
        assert 'src="/dashboard/app.js"' in html
        assert 'href="/dashboard/style.css"' in html
        assert "<script>" not in html
        assert "onclick=" not in html
        assert "http://" not in html and "https://" not in html
        assert "default-src 'self'" in page.headers["content-security-policy"]
        assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
        assert page.headers["referrer-policy"] == "no-referrer"
        script = client.get("/dashboard/app.js")
        assert script.status_code == 200
        body = script.text
        assert "innerHTML" not in body
        assert "localStorage" not in body
        assert "eval(" not in body
        assert "X-Reviewer-Key" in body
        assert "sessionStorage" in body
        assert "textContent" in body
        style = client.get("/dashboard/style.css")
        assert style.status_code == 200
        assert "focus-visible" in style.text
        assert "default-src 'self'" in style.headers["content-security-policy"]
