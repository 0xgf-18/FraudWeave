"""Service entrypoint for optional isolated dynamic browser analysis.
Never executes page JavaScript in-process; launches browser_worker as a child process.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

from app.services.evidence_vault import BACKEND_ROOT, worker_env
from app.worker.website_intel import analyze_website

MAX_STATIC_HTML = 512_000


def analyze_dynamic(
    url: str, html: str, timeout_s: float = 12.0, redirect_chain: list[dict] | None = None
) -> dict:
    started = time.perf_counter()
    payload = json.dumps(
        {"url": url, "html": html[:MAX_STATIC_HTML], "timeout_s": timeout_s}
    ).encode("utf-8")
    try:
        env = worker_env()
        for key in (
            "SYSTEMROOT",
            "WINDIR",
            "TEMP",
            "TMP",
            "LOCALAPPDATA",
            "PROGRAMFILES",
            "PROGRAMFILES(X86)",
        ):
            if os.environ.get(key):
                env[key] = os.environ[key]
        proc = subprocess.run(
            [sys.executable, "-m", "app.worker.browser_worker"],
            cwd=str(BACKEND_ROOT),
            env=env,
            input=payload,
            capture_output=True,
            timeout=timeout_s + 15,
            check=False,
        )
        raw = proc.stdout[:1_000_000].decode("utf-8", errors="replace")
        dyn = (
            json.loads(raw) if raw.strip() else {"status": "error", "error": "empty_browser_output"}
        )
    except subprocess.TimeoutExpired:
        dyn = {"status": "timeout", "error": "browser_worker_timeout"}
    except Exception as exc:
        dyn = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
    rendered = str(dyn.get("html") or "")
    site = None
    if dyn.get("status") == "rendered" and rendered:
        site = analyze_website(url, url, rendered[:MAX_STATIC_HTML], redirect_chain or [])
        dyn["signals_after_render"] = site.get("signals", [])
        dyn["forms_after_render"] = site.get("dom", {}).get("form_count", 0)
    dyn.pop("html", None)
    dyn["service_elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
    return {"status": dyn.get("status"), "dynamic": dyn, "website_intel": site}


def merge_site_intel(static_site: dict, dynamic_site: dict) -> dict:
    """Additive hybrid: rendered DOM evidence plus static snapshot evidence (never drops meta/redirect signals)."""
    if not dynamic_site:
        return static_site
    if not static_site:
        return dynamic_site
    out = dict(dynamic_site)
    out["signals"] = list(
        dict.fromkeys([*(static_site.get("signals") or []), *(dynamic_site.get("signals") or [])])
    )
    seen = set()
    findings = []
    for f in [*(static_site.get("findings") or []), *(dynamic_site.get("findings") or [])]:
        key = (f.get("code"), f.get("evidence_ref"))
        if key in seen:
            continue
        seen.add(key)
        findings.append(f)
    out["findings"] = findings
    for key in ("credential_fields", "otp_fields", "hidden_credential_fields"):
        out[key] = max(int(static_site.get(key) or 0), int(dynamic_site.get(key) or 0))
    sb, db = static_site.get("brands") or {}, dynamic_site.get("brands") or {}
    out["brands"] = {
        "claimed": (sb.get("claimed") or [])
        + [c for c in (db.get("claimed") or []) if c not in (sb.get("claimed") or [])],
        "mismatch": list(dict.fromkeys([*(sb.get("mismatch") or []), *(db.get("mismatch") or [])])),
    }
    out["downloads"] = list(
        dict.fromkeys(
            [*(static_site.get("downloads") or []), *(dynamic_site.get("downloads") or [])]
        )
    )
    if len(static_site.get("forms") or []) > len(dynamic_site.get("forms") or []):
        out["forms"] = static_site.get("forms") or []
    out["redirects"] = static_site.get("redirects") or dynamic_site.get("redirects") or {}
    for k in ("behaviors", "external_resources", "payment"):
        sv, dv = static_site.get(k) or {}, dynamic_site.get(k) or {}
        if isinstance(sv, dict) and isinstance(dv, dict):
            merged = dict(sv)
            for kk, vv in dv.items():
                if isinstance(vv, list) and isinstance(merged.get(kk), list):
                    combined = []
                    for item in merged[kk] + vv:
                        if item not in combined:
                            combined.append(item)
                    merged[kk] = combined
                elif not merged.get(kk):
                    merged[kk] = vv
            out[k] = merged
    out["visible_text_excerpt"] = (
        (static_site.get("visible_text_excerpt") or "")[:600]
        + " "
        + (dynamic_site.get("visible_text_excerpt") or "")[:600]
    )
    return out
