"""W19 independent evaluation of existing URL/brand, website extraction, redirect and evidence correlation."""
from __future__ import annotations
import json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
from app.services.url_intel import analyze_url, assess_redirect_chain  # noqa: E402
from app.domain.decisions import ReasonCode  # noqa: E402
V19 = ROOT / "corpus" / "v19"; NORM = V19 / "normalized"


def load(name):
    p = NORM / f"{name}.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def main():
    ph = load("phreshphish_websites")
    brand = Counter(); hits_by_label = Counter()
    for r in ph:
        label = r.get("source_label", "unknown")
        intel = analyze_url(r.get("url", ""))
        codes = {c for c, *_ in intel.hits} if hasattr(intel, "hits") else set()
        if ReasonCode.BRAND_IMPERSONATION_DOMAIN in codes:
            brand[label] += 1
        hits_by_label[label] += bool(codes)
    chains = [
        ("cross_domain_phish", [{"url": "https://www.hbl.com/", "host": "www.hbl.com", "status": 302}, {"url": "https://hbl-secure.example/login", "host": "hbl-secure.example", "status": 200}]),
        ("same_host_benign", [{"url": "https://www.hbl.com/help", "host": "www.hbl.com", "status": 302}, {"url": "https://www.hbl.com/contact", "host": "www.hbl.com", "status": 200}]),
    ]
    redirect = []
    for name, chain in chains:
        score, hits, *_ = assess_redirect_chain(chain)
        redirect.append({"fixture": name, "score": score, "codes": sorted({h[0].value for h in hits})})
    out = {
        "phreshphish_records": len(ph),
        "html_form_extraction": {
            "with_title": sum(bool(r.get("title")) for r in ph),
            "with_forms": sum(bool(r.get("forms")) for r in ph),
            "with_password_input": sum("password" in r.get("input_field_types", []) for r in ph),
            "with_external_form_action": sum(any(f.get("external_action") for f in r.get("forms", [])) for r in ph),
            "with_external_scripts": sum(bool(r.get("external_script_domains")) for r in ph),
            "note": "extraction coverage only; no standalone HTML-form classifier exists, accuracy not claimed",
        },
        "brand_impersonation_on_phresh_urls": {"brand_hits_by_source_label": dict(brand), "any_url_rule_hits_by_label": dict(hits_by_label),
                                               "prevalence_note": "descriptive, not a binary phishing classifier; no overall accuracy claim"},
        "redirect_fixture_evaluation": redirect,
    }
    (V19 / "eval_extras.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out, sort_keys=True))


if __name__ == "__main__":
    main()
