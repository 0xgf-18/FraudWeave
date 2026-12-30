"""Deterministic, high-precision fast-path rules for preliminary warnings.

Output is provisional and advisory. It is not a calibrated probability and
never claims a person or account is fraudulent.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from app.domain.checks import CheckRequest
from app.domain.decisions import DecisionRecord, DecisionStatus, Reason, ReasonCode, RiskBand
from app.services.text_normalizer import strip_safe_context, variants
from app.services.url_normalizer import extract_urls, normalize_url_for_matching

RULESET_VERSION = "rules-fastpath-0.1.0"
MODEL_VERSION = "none-rules-only"
POLICY_VERSION = "pac-1.0"

_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_SHORTENERS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "cutt.ly",
    "rb.gy",
    "is.gd",
    "ow.ly",
    "buff.ly",
    "shorturl.at",
    "s.id",
    "tiny.cc",
}
_RULES: list[tuple[ReasonCode, int, re.Pattern[str]]] = [
    (
        ReasonCode.OTP_REQUESTED,
        35,
        re.compile(
            r"\b(?:(?:share|sharing|send|sending|bhej\w*|bata\w*|confirm|reply\s+with|"
            r"provide|forward|enter)\b[^.!?\n]{0,40}\b(?:otp|one[\s-]?time\s+(?:code|password|pin)|"
            r"verification code|code|pin)\b|(?:otp|one[\s-]?time\s+(?:code|password|pin)|"
            r"verification code|code|pin)\b[^.!?\n]{0,25}\b(?:share|sharing|send|"
            r"bhej\w*|bata\w*|confirm|provide|forward)\b)",
            re.IGNORECASE,
        ),
    ),
    (
        ReasonCode.CREDENTIAL_REQUEST,
        25,
        re.compile(
            r"\b(?:(?:share|sharing|send|sending|bhej\w*|bata\w*|confirm|provide|forward)\b"
            r"[^.!?\n]{0,40}\b(?:password|mpin|pin|cvv|card number|screen\s*shar\w*)\b|"
            r"(?:password|mpin|pin|cvv|card number)\b[^.!?\n]{0,25}\b(?:share|bhej\w*|"
            r"bata\w*|send|confirm|provide|forward)\b|screen\s*shar\w*|remote\s+access|"
            r"anydesk|teamviewer|install\s+(?:this\s+)?app)\b",
            re.IGNORECASE,
        ),
    ),
    (
        ReasonCode.IMPERSONATION_LANGUAGE,
        15,
        re.compile(
            r"\b(bank|easypaisa|jazzcash|nadra|fia|pta|helpline|account\s+(block|suspend|freeze)|"
            r"sim\s+(block|band)|official)\b",
            re.IGNORECASE,
        ),
    ),
    (
        ReasonCode.PRIZE_OR_INVESTMENT_LURE,
        15,
        re.compile(
            r"\b(lucky\s*draw|prize|inaam|inam|lottery|investment|profit|double|bonus)\b",
            re.IGNORECASE,
        ),
    ),
    (
        ReasonCode.URGENCY_LANGUAGE,
        10,
        re.compile(
            r"\b(urgent|foran|abhi|immediately|within\s+\d+\s+(minutes|hours)|"
            r"last\s+warning|warna)\b",
            re.IGNORECASE,
        ),
    ),
]
_HIGH = 60
_SUSPICIOUS = 30


def _url_reasons(url: str) -> tuple[int, list[Reason]]:
    score = 0
    reasons: list[Reason] = []
    url = normalize_url_for_matching(url)
    try:
        parts = urlsplit(url)
    except ValueError:
        return 20, [Reason(code=ReasonCode.SHORTENER_CHAIN, evidence_ref="url:parse_error")]
    host = (parts.hostname or "").lower()
    if parts.scheme.lower() == "http":
        score += 10
        reasons.append(Reason(code=ReasonCode.URL_USES_HTTP, evidence_ref="url:scheme"))
    if host in _SHORTENERS:
        score += 30
        reasons.append(Reason(code=ReasonCode.SHORTENER_CHAIN, evidence_ref="url:host"))
    netloc = (parts.netloc or "").lower()
    if host.startswith("xn--") or ".xn--" in host or "xn--" in netloc:
        score += 20
        reasons.append(Reason(code=ReasonCode.PUNYCODE_DOMAIN, evidence_ref="url:host"))
    if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host) or ":" in host:
        score += 25
        reasons.append(Reason(code=ReasonCode.IP_LITERAL_URL, evidence_ref="url:host"))
    if parts.username or "@" in (parts.netloc or ""):
        score += 20
        reasons.append(Reason(code=ReasonCode.URL_USERINFO, evidence_ref="url:netloc"))
    return score, reasons


def _artifact_hash(kind: str, payload: str) -> str:
    import hashlib

    digest = hashlib.sha256(f"{kind}\n{payload.strip()}".encode()).hexdigest()
    return f"sha256:{digest}"


def score_components(
    request: CheckRequest,
) -> tuple[list[tuple[ReasonCode, int]], int, list[Reason]]:
    """Return base text rule hits (deduped by reason), URL score, URL reasons."""
    payload = _payload(request)
    hits: list[tuple[ReasonCode, int]] = []
    url_score = 0
    url_reasons: list[Reason] = []
    if request.kind.value in ("message", "screenshot"):
        text_forms = variants(strip_safe_context(payload))
        for code, weight, pattern in _RULES:
            if any(pattern.search(form) for form in text_forms):
                hits.append((code, weight))
        urls = extract_urls(payload)
        if urls:
            url_score, url_reasons = _url_reasons(urls[0])
    else:
        url_score, url_reasons = _url_reasons(payload)
    return hits, url_score, url_reasons


def _payload(request: CheckRequest) -> str:
    """Scored payload per kind: text for message/screenshot, url for link.

    A screenshot check with no accompanying text scores against its evidence
    reference so the decision stays reproducible from the request alone.
    """
    if request.kind.value == "link":
        payload = request.url
    else:
        payload = request.text
        if payload is None and request.evidence_id is not None:
            payload = f"evidence:{request.evidence_id}"
    if payload is None:
        raise ValueError("check payload missing")
    return payload


def score_fast_path(request: CheckRequest) -> tuple[int, list[Reason]]:
    hits, url_score, url_reasons = score_components(request)
    score = sum(weight for _, weight in hits) + url_score
    reasons = [Reason(code=code, evidence_ref="text:rule") for code, _ in hits] + url_reasons
    return min(score, 100), reasons


def evaluate_fast_path(
    request: CheckRequest, *, artifact_hash: str | None = None
) -> DecisionRecord:
    payload = _payload(request)
    score, reasons = score_fast_path(request)
    limits = [
        "rule-based fast path; no deep analysis or link fetch; not proof of fraud; not a guarantee"
    ]
    digest = artifact_hash or _artifact_hash(request.kind.value, payload)
    if score >= _HIGH:
        band = RiskBand.HIGH
        step = "Do not share codes, install apps, or pay. Verify in your own wallet/bank app."
    elif score >= _SUSPICIOUS:
        band = RiskBand.SUSPICIOUS
        step = "Slow down: check the sender independently and confirm money in your own account."
    else:
        band = RiskBand.LOW
        step = "No scam indicators matched. This is not a guarantee; verify money in your own app."
    return DecisionRecord(
        artifact_hash=digest,
        status=DecisionStatus.PROVISIONAL,
        risk_band=band,
        confidence=None,
        reasons=reasons,
        recommended_next_step=step,
        limits=limits + ([] if reasons else ["no indicators matched"]),
        ruleset_version=RULESET_VERSION,
        model_version=MODEL_VERSION,
        policy_version=POLICY_VERSION,
        feature_snapshot_hash=None,
    )
