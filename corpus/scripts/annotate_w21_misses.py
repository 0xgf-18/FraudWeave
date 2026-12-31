"""Annotate all 55 W21 missed real rows from read-only feature dump."""
from __future__ import annotations
import json, re
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "corpus" / "w22" / "diagnostics"
FEAT = json.loads((D / "w21_miss_features.json").read_text(encoding="utf-8"))["items"]

def has(blob, pat): return bool(re.search(pat, blob, re.I))
def classify(d: dict) -> dict:
    hf = d["host_flags"]; t = (d["title"] + " " + d["text"]).strip(); b = t.lower()
    forms = d["forms"]; nforms = len(forms); cred = d["credential_fields"]; otp = d["otp_fields"]
    inames = " ".join(str(x[1]).lower() for f in forms for x in f.get("inputs", []))
    scripts = int((d.get("dom") or {}).get("script_count") or 0)
    iframes = int((d.get("dom") or {}).get("iframe_count") or 0)
    claimed = [c.get("brand") for c in (d["brands"].get("claimed") or [])]
    mismatch = d["brands"].get("mismatch") or []
    target = (d.get("source_target") or "").replace("_", " ").strip()
    ext = d["external"]; beh = (d["behaviors"].get("indicators") or [])
    sig = []
    # Threat categories (mutually exclusive primary + optional secondary)
    if has(b, r"ロボット認証|captcha|loading|vue admin template|^-?_?__|redirect|weiter zur anmeldung|being downloaded|phish-bypass|challenge|verification failed") or (not t and scripts > 0):
        cat, sec = "cloaked_redirect_or_antibot_shell", []; amb = "medium"
    elif has(b, r"connection timed out|error code 522|\bforbidden\b") or (not t and not nforms):
        cat, sec = "server_error_or_unavailable_shell", []; amb = "high"
    elif cred > 0 or otp > 0 or has(b + " " + inames, r"password|mot de passe|contrase|username|enter your email|sign in to access|page de connexion|iniciar sesi|document access|consent and permissions"):
        cat, sec = "brand_independent_credential_harvesting", []
        if claimed or mismatch or has(b, re.escape(target)) and target: sec = ["brand_impersonation"]; amb = "low"
        else: amb = "low"
    elif hf["blogspot"] or "weebly" in hf["free_host"]:
        cat, sec, amb = "legacy_blog_or_unrelated_hosted_content", [], "high"
    elif hf["host"].endswith(".shop") or (has(b, r"shop|store|clothing|apparel|denim|tienda|sale") and nforms >= 2):
        cat, sec, amb = "fake_storefront_clone", ["brand_impersonation"] if target else [], "medium"
    elif claimed or mismatch or (target and has(t.lower(), re.escape(target)) and (hf["free_host"] or has(b, r"login|sign in|appeal|verify|account|portal|official|web|explorer|business"))):
        cat, sec, amb = "brand_impersonation_landing", [], "low"
    elif has(b, r"\b(?:crypto|trade|investment|deposit|giveaway|casino|slot|roulette|bonus|profit|trading|bet)\b"):
        cat, sec, amb = "investment_crypto_or_gambling_lure", [], "medium"
        if target and has(b, re.escape(target)): sec.append("brand_impersonation")
    else:
        cat, sec, amb = "ambiguous_business_or_marketing_page", [], "high"
    if cat != "brand_independent_credential_harvesting" and re.search(r"login|sign in|appeal|verify|account", b) and not cred:
        sec = sorted(set(sec + ["possible_unrendered_login_landing"]))
    # Missing signal and visibility
    miss = []
    if cat == "brand_independent_credential_harvesting":
        miss.append("brandless_or_multilingual_credential_form_lacks_context_anchor" if cred else "credential_collection_only_visible_in_js_or_email_step")
        if forms and any(f.get("external") or f.get("cross_reg") or f.get("insecure") for f in forms): miss.append("suspicious_form_action_not_anchored")
        if d["brands"].get("mismatch") == [] and not claimed: miss.append("no_brand_claim_or_official-domain_comparison_available")
        if cred and not any(x in b for x in ("login", "sign in", "password", "connexion", "iniciar", "mot de passe")): miss.append("login_wording_multilingual_or_minimal")
    elif cat == "brand_impersonation_landing":
        miss += ["brand_text_not_captured_by_action_or_registry", "login_ui_not_rendered_or_below_brand_score_threshold"]
    elif cat == "cloaked_redirect_or_antibot_shell":
        miss += ["anti_bot_or_js_shell_requires_dynamic_or_challenge_handling", "no_static_form_or_payment_evidence"]
    elif cat == "server_error_or_unavailable_shell":
        miss += ["capture_is_error_or_empty_page", "no_rendered_content_available"]
    elif cat == "fake_storefront_clone":
        miss += ["storefront_clone_without_credential_or_payment_destination", "brand_domain_verification_not_triggered_by_title_action_rules"]
    elif cat == "legacy_blog_or_unrelated_hosted_content":
        miss += ["unrelated_blog_or_legacy_content_not_security_relevant", "no_financial_or_credential_evidence"]
    elif cat == "investment_crypto_or_gambling_lure":
        miss += ["lure_or_trading_language_without_payment_or_credential_destination", "no_actionable_form_or_brand_mismatch"]
    else:
        miss += ["normal_looking_business_or_marketing_copy", "no_threat_evidence_beyond_dataset_label"]
    if hf["free_host"] or hf["blogspot"]: miss.append("free_hosting_provenance_context")
    if hf["long_token_segment"] or hf["redirect_param"] or "phish-bypass" in d["url"].lower(): miss.append("obfuscated_or_tokenized_url_path")
    if hf["punycode"]: miss.append("punycode_host")
    if hf["http"]: miss.append("plain_http")
    if sr := (d.get("dom") or {}):
        if int(sr.get("script_count") or 0) > 0 and not cred: miss.append("inline_or_external_script_dependent_content")
    vis = ("not_observable_error_or_unavailable" if cat == "server_error_or_unavailable_shell" else
           "dynamic_required_or_blocked" if cat == "cloaked_redirect_or_antibot_shell" or (scripts > 0 and len(d["text"]) < 40 and not cred) else
           "static_observable_form" if (cred or otp or nforms) else "static_visible_no_detection_anchor")
    brand = (f"claimed={claimed}" if claimed else "no_registry_claim")
    if target: brand += f"; source_label_target={target}"
    if cred and not claimed: brand += "; brand_absent_from_form_text"
    if cat == "ambiguous_business_or_marketing_page": amb = "high"
    assessment = ("confirmed_security_relevant" if cat == "brand_independent_credential_harvesting" else
                  "suspected_phishing_landing_unconfirmed_static" if cat in ("brand_impersonation_landing", "cloaked_redirect_or_antibot_shell") else
                  "unconfirmed_clone_or_lure_do_not_treat_as_confirmed_fraud" if cat in ("fake_storefront_clone", "investment_crypto_or_gambling_lure") else
                  "likely_label_noise_or_unrelated_content")
    return {**{k: d[k] for k in ("item_id", "url")}, "threat_category": cat, "secondary_categories": sec,
            "missing_signals": list(dict.fromkeys(miss)), "static_vs_dynamic": vis, "url_redirect_features": hf,
            "brand_presence": brand, "dataset_label_ambiguity": amb, "dataset_label_assessment": assessment,
            "reason_codes_w21": d["w21_reason_codes"], "w21_risk_band": d["w21_risk_band"]}
def main() -> int:
    rows = [classify(d) for d in FEAT]
    assert len(rows) == 55
    counts = Counter(r["threat_category"] for r in rows)
    amb = Counter(r["dataset_label_ambiguity"] for r in rows)
    vis = Counter(r["static_vs_dynamic"] for r in rows)
    (D / "w21_miss_annotations.json").write_text(json.dumps({"count": len(rows), "category_counts": dict(counts),
        "ambiguity_counts": dict(amb), "visibility_counts": dict(vis), "items": rows}, indent=2) + "\n", encoding="utf-8")
    lines = ["# W21 Missed Malicious Examples - Full Analysis (55)", "",
             "Read-only diagnostic of the 55 real-row false negatives from `corpus/w21/reports/locked_static.json`.",
             "No detector rule or threshold is derived by URL/ID from these rows.", "",
             "## Counts", "", "| Threat category | N |", "|---|---:|"]
    lines += [f"| {k} | {v} |" for k, v in counts.most_common()]
    lines += ["", "| Ambiguity | N |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in amb.most_common()]
    lines += ["", "| Static/dynamic visibility | N |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in vis.most_common()]
    lines += ["", "## Per-example analysis", "", "| # | Item | Threat category | Missing detection signal | Static/dynamic | URL/redirect | Brand | Ambiguity | Label assessment |", "|---:|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        hf = r["url_redirect_features"]
        urlf = f"host={hf['host']}; http={hf['http']}; free={hf['free_host'] or '-'}; redir={','.join(hf['redirect_param']) or '-'}; token={hf['long_token_segment']}; sub={hf['subdomain_depth']}; path={hf['path_depth']}"
        lines.append(f"| {i} | {r['item_id']} | {r['threat_category']}{' + '+','.join(r['secondary_categories']) if r['secondary_categories'] else ''} | {'; '.join(r['missing_signals'])} | {r['static_vs_dynamic']} | {urlf} | {r['brand_presence']} | {r['dataset_label_ambiguity']} | {r['dataset_label_assessment']} |")
    (D / "w21_miss_analysis.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"categories": dict(counts), "ambiguity": dict(amb), "visibility": dict(vis)}, indent=2))
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
