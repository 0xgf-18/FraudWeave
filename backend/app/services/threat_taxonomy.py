"""Application-specific multi-label threat classifier over decision evidence.
Independent of source dataset labels; source labels are never overwritten.
"""

from __future__ import annotations

import re

from app.domain.decisions import DecisionRecord, ReasonCode, RiskBand
from app.domain.taxonomy import ThreatCategory as C
from app.domain.taxonomy import ThreatClassification

_FIN = re.compile(
    r"\b(?:bank|banking|wallet|payment|pay\b|card|credit|debit|easypaisa|jazzcash|hbl|meezan|ubl|paypal|binance|coinbase|metamask|crypto|iban)\b",
    re.I,
)
_SCAM = re.compile(
    r"\b(?:double your|guaranteed profit|profit guaranteed|guaranteed returns?|advance fee|security fee|release fee|processing fee|delivery fee|clearance fee|airdrop|lottery|wallet validation|send payment|pay now to claim|claim (?:your )?reward|claim prize|investment scheme)\b",
    re.I,
)
_PROMO = re.compile(
    r"\b(?:buy now|discount|% off|sale\b|limited offer|coupon|cashback|promo code|free shipping|best price|cheap|deal of the day|subscribe now)\b",
    re.I,
)
_SPAM = re.compile(
    r"\b(?:generator|free robux|robux|free spins|casino|slot|betting|porn|cams?\b|seo\b|backlinks?|buy links|vip escorts?|monopoly go generator|crack|keygen|mod apk|free download)\b",
    re.I,
)
_MALWARE = re.compile(
    r"\b(?:download|install|update now|setup|installer|crack|keygen|mod apk|\.apk\b|\.exe\b|\.msi\b|\.scr\b|\.bat\b|\.zip\b)\b",
    re.I,
)


def _mk(cat: C, conf: float, refs: list[str], why: str) -> ThreatClassification:
    return ThreatClassification(
        category=cat,
        confidence=round(max(0.0, min(1.0, conf)), 2),
        evidence_refs=list(dict.fromkeys(r for r in refs if r))[:12],
        rationale=why,
        provenance="derived:taxonomy",
    )


def _refs(record: DecisionRecord, codes: set[ReasonCode]) -> list[str]:
    return [f.evidence_ref or f.code.value for f in record.findings if f.code in codes]


def _conf(record: DecisionRecord, codes: set[ReasonCode], default: float = 0.65) -> float:
    vals = [f.confidence for f in record.findings if f.code in codes]
    return max(vals) if vals else default


def classify_decision(
    record: DecisionRecord, site: dict | None = None, text: str = ""
) -> list[ThreatClassification]:
    site = site if isinstance(site, dict) else {}
    codes = {f.code for f in record.findings} | {r.code for r in record.reasons}
    behaviors = [str(x) for x in (site.get("behaviors") or {}).get("indicators", [])]
    ext = site.get("external_resources") or {}
    blob = " ".join(
        [
            text or "",
            str(site.get("title") or ""),
            str(site.get("visible_text_excerpt") or ""),
            " ".join(behaviors),
            " ".join(ext.get("suspicious_scripts") or []),
            " ".join(ext.get("suspicious_iframes") or [])[:400],
            " ".join(str(x) for x in (site.get("downloads") or []))[:400],
        ]
    )
    refs_site = list(site.get("signals") or [])
    out: list[ThreatClassification] = []
    cred = bool({ReasonCode.WEBSITE_CREDENTIAL_HARVESTING, ReasonCode.CREDENTIAL_REQUEST} & codes)
    otp = bool({ReasonCode.WEBSITE_OTP_HARVESTING, ReasonCode.OTP_REQUESTED} & codes)
    brand_codes = {
        ReasonCode.WEBSITE_BRAND_IDENTITY_MISMATCH,
        ReasonCode.BRAND_IMPERSONATION_DOMAIN,
    }
    brand_hit = bool(brand_codes & codes) or bool((site.get("brands") or {}).get("mismatch"))
    if cred:
        out.append(
            _mk(
                C.CREDENTIAL_HARVESTING,
                _conf(
                    record,
                    {ReasonCode.WEBSITE_CREDENTIAL_HARVESTING, ReasonCode.CREDENTIAL_REQUEST},
                ),
                _refs(
                    record,
                    {ReasonCode.WEBSITE_CREDENTIAL_HARVESTING, ReasonCode.CREDENTIAL_REQUEST},
                )
                + refs_site,
                "Credential-collection form or credential request evidence.",
            )
        )
    if otp:
        out.append(
            _mk(
                C.OTP_HARVESTING,
                _conf(record, {ReasonCode.WEBSITE_OTP_HARVESTING, ReasonCode.OTP_REQUESTED}),
                _refs(record, {ReasonCode.WEBSITE_OTP_HARVESTING, ReasonCode.OTP_REQUESTED})
                + refs_site,
                "OTP/verification-code collection or request evidence.",
            )
        )
    if brand_hit:
        out.append(
            _mk(
                C.BRAND_IMPERSONATION,
                _conf(record, brand_codes, 0.82),
                _refs(record, brand_codes) + refs_site,
                "Brand claim conflicts with registered domain.",
            )
        )
    fin = _FIN.search(blob)
    if fin and (cred or otp or brand_hit):
        out.append(
            _mk(
                C.FINANCIAL_PHISHING,
                _conf(
                    record,
                    brand_codes
                    | {ReasonCode.WEBSITE_CREDENTIAL_HARVESTING, ReasonCode.WEBSITE_OTP_HARVESTING},
                    0.78,
                ),
                _refs(record, brand_codes) + ["website:content:financial"],
                f"Financial context '{fin.group(0)}' combined with phishing indicators.",
            )
        )
    scam = _SCAM.search(blob)
    pay_risk = ReasonCode.WEBSITE_PAYMENT_DESTINATION_RISK in codes
    if pay_risk or (scam and (site or text)):
        why = (
            "Payment destination risk evidence."
            if pay_risk
            else f"Payment/investment lure language '{scam.group(0)}'."
        )
        out.append(
            _mk(
                C.PAYMENT_INVESTMENT_SCAM,
                _conf(record, {ReasonCode.WEBSITE_PAYMENT_DESTINATION_RISK}, 0.72),
                _refs(record, {ReasonCode.WEBSITE_PAYMENT_DESTINATION_RISK})
                + refs_site
                + ["website:content:payment_investment"],
                why,
            )
        )
    mal = _MALWARE.search(blob)
    obf = any("js_obfuscated" in b or "js_redirect" in b for b in behaviors)
    direct_exec = bool(re.search(r"\.(?:apk|exe|msi|scr|bat|cmd)\b", blob, re.I))
    if mal and (direct_exec or obf):
        out.append(
            _mk(
                C.MALWARE_DISTRIBUTION,
                0.70,
                refs_site + ["website:content:malware"],
                f"Download/install lure '{mal.group(0)}' with executable or obfuscated delivery evidence.",
            )
        )
    redir = site.get("redirects") or {}
    redirect_behavior = any(
        b
        in {
            "inline_js_obfuscated_redirect",
            "double_encoded_nested_link",
            "meta_refresh_script_scheme",
        }
        for b in behaviors
    )
    if (
        redir.get("suspicious")
        or ReasonCode.WEBSITE_REDIRECT_RISK in codes
        or redirect_behavior
        or (ReasonCode.REDIRECT_CROSS_DOMAIN in codes and ReasonCode.URL_USES_HTTP in codes)
    ):
        out.append(
            _mk(
                C.MALICIOUS_REDIRECT,
                0.72,
                _refs(
                    record,
                    {
                        ReasonCode.WEBSITE_REDIRECT_RISK,
                        ReasonCode.REDIRECT_CROSS_DOMAIN,
                        ReasonCode.REDIRECT_CHAIN_EXCESSIVE,
                    },
                )
                + ["website:redirects"],
                "Cross-domain or insecure redirect behavior.",
            )
        )
    compromised_behavior = (
        any(("js_obfuscated" in b or "external_base_href" in b) for b in behaviors)
        and not redirect_behavior
    )
    if (
        (compromised_behavior or ReasonCode.WEBSITE_CONTENT_INCONSISTENCY in codes)
        and not (cred or otp or brand_hit)
        and not (mal and (direct_exec or obf))
    ):
        out.append(
            _mk(
                C.COMPROMISED_WEBSITE,
                0.55,
                refs_site + ["website:behavior:injection"],
                "Injection-like page behavior on a page without brand/credential intent.",
            )
        )
    spam = _SPAM.search(blob)
    if spam:
        out.append(
            _mk(
                C.SPAM_SEO,
                0.70,
                ["website:content:spam_seo"],
                f"Spam/SEO or low-quality lure term '{spam.group(0)}'.",
            )
        )
    promo = _PROMO.search(blob)
    if promo and not (cred or otp or brand_hit):
        out.append(
            _mk(
                C.UNWANTED_PROMOTIONAL,
                0.62,
                ["website:content:promotional"],
                f"Promotional content marker '{promo.group(0)}'.",
            )
        )
    if not out:
        unknown_reason = {
            ReasonCode.ANALYZER_UNAVAILABLE,
            ReasonCode.INSUFFICIENT_EVIDENCE,
            ReasonCode.MANUAL_REVIEW_REQUIRED,
            ReasonCode.SHORT_MESSAGE_ABSTAIN,
            ReasonCode.MODEL_UNCERTAIN,
        }
        if record.risk_band is RiskBand.LOW and not (unknown_reason & codes):
            out.append(
                _mk(C.BENIGN, 0.72, ["decision:low_risk"], "No threat evidence retained; low risk.")
            )
        else:
            out.append(
                _mk(
                    C.UNKNOWN,
                    0.60,
                    ["decision:insufficient_evidence"],
                    "Insufficient evidence or unknown risk.",
                )
            )
    return out


def primary_category(classes: list[ThreatClassification]) -> ThreatClassification:
    return sorted(classes, key=lambda x: (x.confidence, x.category is not C.UNKNOWN), reverse=True)[
        0
    ]


# END4
