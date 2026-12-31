"""Risk Core v1: multilingual rules + HMAC blocklist lookup + abstain."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from app.domain.checks import CheckRequest
from app.domain.decisions import (
    DecisionRecord,
    DecisionStatus,
    Finding,
    Reason,
    ReasonCode,
    RiskBand,
)
from app.security.identifiers import HmacIdentifierService, IdentifierKind
from app.services.blocklist import BlocklistStore
from app.services.message_intel import analyze_message
from app.services.reputation import DomainReputationAdapter, apply_reputation
from app.services.risk_fastpath import (
    MODEL_VERSION,
    POLICY_VERSION,
    _artifact_hash,
    _payload,
    score_components,
)
from app.services.text_normalizer import strip_safe_context, variants
from app.services.threat_taxonomy import classify_decision
from app.services.url_intel import analyze_url
from app.services.url_normalizer import extract_urls, normalize_url_for_matching

RULESET_VERSION = "rules-core-0.3.0"
_HIGH = 60
_SUSPICIOUS = 30
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?92|0)?3\d{2}[\s-]?\d{7}(?!\d)")
_EXTRA_RULES: list[tuple[ReasonCode, int, re.Pattern[str]]] = [
    (
        ReasonCode.OTP_REQUESTED,
        35,
        re.compile(
            r"(او\s*ٹی\s*پی|اوٹیپی|کوڈ\s*(بھیج|شیئر|بتا)|کوڈ\s*بتائیں|کوڈ\s*بھیجیں|"
            r"otp\s*(bhej|bata|share)|code\s*(bhejo|bhej|bata|batao|share)|"
            r"shar(e|ing)\s+(the\s+|your\s+)?(code|otp|pin))",
            re.IGNORECASE,
        ),
    ),
    (
        ReasonCode.CREDENTIAL_REQUEST,
        30,
        re.compile(
            r"(?:(?:پاس\s*ورڈ|پن\s*کوڈ|کارڈ\s*نمبر|اسکرین\s*شیئر|کوئی\s*ایپ\s*انسٹال)"
            r"[^۔.!?\n]{0,25}(?:بھیج|شیئر|بتا|فراہم|دیں|دے|کریں)|"
            r"(?:بھیج|شیئر|بتا|فراہم|دیں|دے)[^۔.!?\n]{0,25}"
            r"(?:پاس\s*ورڈ|پن\s*کوڈ|کارڈ\s*نمبر|اسکرین\s*شیئر)|"
            r"(?<![a-z])(?:mpin|cvv)(?![a-z])|(?<![a-z])pin\s*(bhej|bata)|"
            r"(?<![a-z])screen\s*(share|sharing)(?![a-z])|install\s+(this|any)\s*app)",
            re.IGNORECASE,
        ),
    ),
    (
        ReasonCode.IMPERSONATION_LANGUAGE,
        20,
        re.compile(
            r"(بینک|جاز\s*کیش|ایزی\s*پیسہ|نادرا|ایف\s*آئی\s*اے|ہیلپ\s*لائن|"
            r"اکاؤنٹ\s*(بلاک|بند|منجمد)|بلاک\s*ہو\s*جائے|بند\s*ہو\s*جائے|"
            r"account\s*(will\s*be\s*)?(block|suspend|freeze)|kyc\s*(update|complete)|"
            r"sim\s*(block|band))",
            re.IGNORECASE,
        ),
    ),
    (
        ReasonCode.PRIZE_OR_INVESTMENT_LURE,
        30,
        re.compile(
            r"(انعام|قرعہ\s*اندازی|لکی\s*ڈرا|انویسٹمنٹ|منافع|ڈبل|لٹری|"
            r"(?:crypto|investment)[^.!?\n]{0,40}(?:profit|return|double|guaranteed|scheme|plan)|"
            r"(?:guaranteed|daily|weekly|huge|passive|quick)[^.!?\n]{0,20}profit|"
            r"(?:claim|receive|get|withdraw)[^.!?\n]{0,20}bonus|"
            r"bonus[^.!?\n]{0,25}(?:claim|withdraw|deposit|invest|register)|"
            r"double\s+your|lucky\s*draw|"
            r"(?:claim|won)[^.!?\n]{0,12}prize|prize[^.!?\n]{0,40}(?:claim|bonus|cash))",
            re.IGNORECASE,
        ),
    ),
    (
        ReasonCode.JOB_OR_LOAN_LURE,
        30,
        re.compile(
            r"(?:(?:part[\s-]?time\s*(?:job|work)|work\s*from\s*home)[^.!?\n]{0,60}"
            r"(?:earning|income|salary|apply|contact|whatsapp|telegram|fee|guaranteed|daily|weekly|hiring|vacancy)|"
            r"paid\s*task|daily\s*earning|"
            r"naukri|nokri|kamai|easy\s*loan|instant\s*loan|qarz|advance\s*fee|"
            r"security\s*fee|registration\s*fee|ٹائم\s*جاب|نوکری|کمائی|قرض|فیس)",
            re.IGNORECASE,
        ),
    ),
    (
        ReasonCode.PARCEL_OR_BILL_LURE,
        30,
        re.compile(
            r"(delivery\s*fee|customs\s*(duty|fee)|tax\s*refund|fbr\s*refund|e-?challan|"
            r"(?:parcel|courier|shipment|پارسل|کورئیر)[^.!?\n]{0,50}"
            r"(?:fee|held|stuck|customs|return|ruk|فیس|کسٹم|روک|رک)|"
            r"(?:fee|held|stuck|customs|فیس|کسٹم|روک|رک)[^.!?\n]{0,50}"
            r"(?:parcel|courier|shipment|پارسل|کورئیر)|"
            r"(?:electricity\s*bill|bijli\s*bill|بجلی\s*بل)[^.!?\n]{0,40}"
            r"(?:overdue|last\s*warning|final\s*notice|disconnect|power\s*cut|آخری|بند)|"
            r"ڈیلیوری\s*فیس)",
            re.IGNORECASE,
        ),
    ),
    (
        ReasonCode.URGENCY_LANGUAGE,
        10,
        re.compile(
            r"(فوری|جلد|ابھی|آج\s*ہی|ورنہ|jaldi|foran|abhi|warna|last\s*chance|today\s*only|"
            r"act\s*now|within\s+\d+\s*(minutes|hours))",
            re.IGNORECASE,
        ),
    ),
]


def _candidates(request: CheckRequest) -> list[tuple[IdentifierKind, str]]:
    found: list[tuple[IdentifierKind, str]] = []
    if request.kind.value == "link" and request.url:
        host = urlsplit(normalize_url_for_matching(request.url)).hostname
        if host:
            found.append((IdentifierKind.DOMAIN, host))
        return found
    text = request.text or ""
    for url in extract_urls(text):
        host = urlsplit(url).hostname
        if host:
            found.append((IdentifierKind.DOMAIN, host))
    for form in variants(text):
        for phone in _PHONE_RE.findall(form):
            found.append((IdentifierKind.PHONE, phone))
    return found


def _dedupe(reasons: list[Reason]) -> list[Reason]:
    seen: set[tuple[str, str | None]] = set()
    out: list[Reason] = []
    for reason in reasons:
        key = (reason.code.value, reason.evidence_ref)
        if key not in seen:
            seen.add(key)
            out.append(reason)
    return out


def decision_cache_key(request: CheckRequest) -> str:
    payload = _payload(request)
    return f"{RULESET_VERSION}:{_artifact_hash(request.kind.value, payload)}"


def evaluate_risk_core(
    request: CheckRequest,
    *,
    blocklist: BlocklistStore | None = None,
    identifiers: HmacIdentifierService | None = None,
    reputation_adapter: DomainReputationAdapter | None = None,
) -> DecisionRecord:
    payload = _payload(request)
    base_hits, url_score, url_reasons = score_components(request)
    weights: dict[ReasonCode, int] = {}
    for code, weight in base_hits:
        weights[code] = max(weights.get(code, 0), weight)
    findings: list[Finding] = []
    if request.kind.value in ("message", "screenshot"):
        text_forms = variants(strip_safe_context(payload))
        for code, weight, pattern in _EXTRA_RULES:
            if any(pattern.search(form) for form in text_forms):
                weights[code] = max(weights.get(code, 0), weight)
        message_intel = analyze_message(payload)
        suppressed_codes = set(message_intel.suppressed)
        for code in suppressed_codes:
            weights.pop(ReasonCode(code), None)
        for code, weight, _conf, _why, _ref in message_intel.hits:
            if code.value in suppressed_codes:
                continue
            weights[code] = max(weights.get(code, 0), weight)
        findings.extend(f for f in message_intel.findings if f.code.value not in suppressed_codes)
    url_target = (
        payload if request.kind.value == "link" else next(iter(extract_urls(payload)), None)
    )
    url_extra_reasons: list[Reason] = []
    extra_score = 0
    if url_target:
        intel = analyze_url(url_target, visible_text=payload)
        for code, weight, _conf, _why, ref in intel.hits:
            weights[code] = max(weights.get(code, 0), weight)
            url_extra_reasons.append(Reason(code=code, evidence_ref=ref))
        findings.extend(intel.findings)
        rep_weight, rep_finding, _detail = apply_reputation(intel.host, reputation_adapter)
        if rep_finding is not None:
            extra_score += rep_weight
            findings.append(rep_finding)
            url_extra_reasons.append(
                Reason(code=rep_finding.code, evidence_ref=rep_finding.evidence_ref)
            )
    score = sum(weights.values()) + url_score + extra_score
    reasons = (
        [Reason(code=code, evidence_ref="text:rule") for code in weights]
        + url_reasons
        + url_extra_reasons
    )
    candidates = _candidates(request)
    if blocklist is not None and identifiers is not None:
        for kind, value in candidates:
            indicator = blocklist.lookup(kind, value, identifiers)
            if indicator is not None:
                score += indicator.weight
                reasons.append(
                    Reason(code=ReasonCode.REPORTED_INDICATOR, evidence_ref="intel:blocklist")
                )
    reasons = _dedupe(reasons)
    score = min(score, 100)
    digest = _artifact_hash(request.kind.value, payload)
    limits = [
        "rule-based risk core; no deep link fetch or image forensics; "
        "not proof of fraud; not a guarantee"
    ]
    if blocklist is not None:
        limits.append(f"intel blocklist {blocklist.version}; exact identifier hashes only")
    words = payload.split()
    if (
        request.kind.value in ("message", "screenshot")
        and not candidates
        and len(words) < 2
        and not reasons
    ):
        if request.kind.value == "message":
            abstain_code = ReasonCode.SHORT_MESSAGE_ABSTAIN
            step = "Not enough context. Paste the full message or verify the sender independently."
        else:
            abstain_code = ReasonCode.INSUFFICIENT_EVIDENCE
            step = (
                "The screenshot alone is not enough for a rule verdict. Add the message text "
                "or verify the sender independently."
            )
        record = DecisionRecord(
            artifact_hash=digest,
            status=DecisionStatus.INCONCLUSIVE,
            risk_band=RiskBand.UNKNOWN,
            confidence=None,
            reasons=[Reason(code=abstain_code)],
            findings=findings,
            recommended_next_step=step,
            limits=limits,
            ruleset_version=RULESET_VERSION,
            model_version=MODEL_VERSION,
            policy_version=POLICY_VERSION,
        )
        return record.model_copy(
            update={"threat_classifications": classify_decision(record, text=payload)}
        )
    if score >= _HIGH:
        band, step = (
            RiskBand.HIGH,
            "Do not share codes, install apps, or pay. Verify in your own bank/wallet app.",
        )
    elif score >= _SUSPICIOUS:
        band, step = (
            RiskBand.SUSPICIOUS,
            "Slow down: verify sender and payment independently before acting.",
        )
    else:
        band, step = (
            RiskBand.LOW,
            "No indicators matched. This is not a guarantee; verify money in your own app.",
        )
    record = DecisionRecord(
        artifact_hash=digest,
        status=DecisionStatus.PROVISIONAL,
        risk_band=band,
        confidence=None,
        reasons=reasons,
        findings=findings,
        recommended_next_step=step,
        limits=limits + ([] if reasons else ["no indicators matched"]),
        ruleset_version=RULESET_VERSION,
        model_version=MODEL_VERSION,
        policy_version=POLICY_VERSION,
    )
    return record.model_copy(
        update={"threat_classifications": classify_decision(record, text=payload)}
    )
