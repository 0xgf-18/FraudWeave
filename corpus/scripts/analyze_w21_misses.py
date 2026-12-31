"""Diagnostic feature dump for all 55 W21 locked real-dataset false negatives.
Read-only: does not modify W21 reports, labels, digests, or detector rules.
"""
from __future__ import annotations
import json, re, sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
import eval_w21 as e
from app.worker.website_intel import analyze_website
OUT = ROOT / "corpus" / "w22" / "diagnostics"
FREE_HOSTS = ("blogspot.", "blogger.com", "github.io", "pages.dev", "workers.dev", "web.app", "netlify.app", "vercel.app",
              "weebly.com", "wixsite.com", "godaddysites.com", "wordpress.com", "sharepoint.com", "blob.core.windows.net",
              "r2.dev", "s3.amazonaws.com", "000webhostapp.com", "glitch.me", "repl.co", "firebaseapp.com", "webflow.io")
REDIRECT_PARAMS = ("url", "redirect", "redirect_uri", "next", "to", "r", "target", "dest", "link", "goto", "continue", "u")
SHORTENERS = ("bit.ly", "t.co", "goo.gl", "tinyurl.com", "cutt.ly", "is.gd", "rb.gy", "ow.ly", "shorturl.at", "rebrand.ly", "bit.do")
def host_flags(host: str, path: str, query: str, scheme: str) -> dict:
    host = (host or "").lower()
    return {"host": host, "scheme": scheme, "free_host": next((f for f in FREE_HOSTS if host.endswith(f) or ("." + f) in host), ""),
            "blogspot": "blogspot" in host, "shortener": next((s for s in SHORTENERS if host == s or host.endswith("." + s)), ""),
            "ip_literal": bool(re.fullmatch(r"[0-9.]+", host)), "punycode": "xn--" in host,
            "subdomain_depth": max(0, host.count(".") - 1), "path_depth": len([p for p in path.split("/") if p]),
            "long_token_segment": any(len(p) >= 24 or bool(re.fullmatch(r"[0-9a-f]{16,}", p)) for p in path.split("/")),
            "redirect_param": sorted({k for k in REDIRECT_PARAMS if re.search(rf"(?:^|&){re.escape(k)}=", query, re.I)}),
            "http": scheme == "http", "query_len": len(query)}
def dump_row(row: dict, rep_item: dict) -> dict:
    url = row["url"]; u = urlsplit(url); html = e.load_html(row).decode("utf-8", errors="replace")
    s = analyze_website(url, url, html)
    forms = []
    for f in s.get("forms", [])[:6]:
        forms.append({"action_host": f.get("action_host"), "cross_reg": f.get("cross_registrable_domain"),
                      "external": f.get("external_host"), "insecure": f.get("insecure_http"), "method": f.get("method"),
                      "cred": f.get("credential_fields"), "otp": f.get("otp_fields"),
                      "inputs": [(x.get("type"), x.get("name"), x.get("kind"), x.get("hidden")) for x in f.get("inputs", [])[:8]]})
    return {"item_id": row["item_id"], "url": url, "host_flags": host_flags(u.hostname or "", u.path or "", u.query or "", u.scheme),
            "source_id": row.get("source_id"), "source_target": row.get("target_brand"),
            "title": s.get("title", ""), "text": re.sub(r"\s+", " ", s.get("visible_text_excerpt", ""))[:520],
            "dom": s.get("dom"), "credential_fields": s.get("credential_fields"), "otp_fields": s.get("otp_fields"),
            "hidden_credential_fields": s.get("hidden_credential_fields"), "forms": forms,
            "brands": s.get("brands"), "external": s.get("external_resources"), "behaviors": s.get("behaviors"),
            "downloads": s.get("downloads"), "payment": s.get("payment"), "redirects": s.get("redirects"),
            "signals": s.get("signals"), "findings": [(f.get("code"), f.get("confidence"), f.get("evidence_ref")) for f in s.get("findings", [])],
            "w21_risk_band": rep_item.get("risk_band"), "w21_reason_codes": rep_item.get("reason_codes"),
            "w21_predicted_categories": rep_item.get("predicted_categories")}
def main() -> int:
    rows, lock = e.load_rows("locked")
    assert lock == "e3df57833edabf464d58275cd6a55de524d1a2809591a5cc610ebd3d84c89e93"
    rep = json.loads((ROOT / "corpus" / "w21" / "reports" / "locked_static.json").read_text(encoding="utf-8"))
    by_id = {r["item_id"]: r for r in rows}; rep_by_id = {it["item_id"]: it for it in rep["items"]}
    misses = [r for r in rows if r.get("source_id") == "phreshphish" and r.get("label") == "malicious" and not rep_by_id[r["item_id"]]["predicted"]]
    out = []
    for r in misses:
        d = dump_row(r, rep_by_id[r["item_id"]]); out.append(d)
        hf = d["host_flags"]; br = d["brands"]; ex = d["external"]
        print("|".join([d["item_id"], d["url"][:115], f"kind={hf['free_host'] or ('short:'+hf['shortener'] if hf['shortener'] else '')} http={hf['http']} depth={hf['subdomain_depth']}/{hf['path_depth']} token={hf['long_token_segment']} rparam={','.join(hf['redirect_param'])} puny={hf['punycode']}",
            f"title={d['title'][:60]}", f"text={d['text'][:170]}", f"forms={len(d['forms'])} cred={d['credential_fields']} otp={d['otp_fields']} hidden={d['hidden_credential_fields']}",
            f"brand_claim={[(c.get('brand'),c.get('claim_source')) for c in br.get('claimed',[])][:3]} target={d['source_target'] or '-'}",
            f"ext={len(ex.get('script_domains',[]))}s/{len(ex.get('iframe_domains',[]))}i/{len(ex.get('resource_domains',[]))}r beh={d['behaviors']['indicators'][:3]} sig={d['signals']}"]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "w21_miss_features.json").write_text(json.dumps({"lock": "e3df57833edabf464d58275cd6a55de524d1a2809591a5cc610ebd3d84c89e93", "count": len(out), "items": out}, indent=2) + "\n", encoding="utf-8")
    print(f"TOTAL_MISSES={len(out)}")
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
