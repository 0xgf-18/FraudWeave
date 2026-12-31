"""Phase 1 deterministic message intent intelligence (rules, not a probability)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.domain.decisions import Finding, ReasonCode
from app.services.text_normalizer import normalize_text, skeleton_text, strip_safe_context

RULESET_VERSION = "message-intel-0.3.0"
_A = r"(?<![a-z])(?:share|send|tell|reply|provide|enter|confirm|forward|install|download|click|transfer|pay|deposit|bhejo|bhej\w*|batao|bata\w*|karo|karein|dena|do|بھیج\w*|بتا\w*|شیئر\w*|درج\w*|کریں|دیں)(?![a-z])"
_OTP = r"(?<![a-z])(?:otp|one[\s-]?time\s*(?:code|password|pin)|verification\s*code|code|pin|او\s*ٹی\s*پی|اوٹیپی|کوڈ|پن\s*کوڈ)(?![a-z])"
_CRED = r"(?<![a-z])(?:password|passcode|mpin|cvv|card\s*(?:number|details)|screen\s*shar\w*|remote\s*access|anydesk|teamviewer|پاس\s*ورڈ|کارڈ\s*نمبر|اسکرین\s*شیئر)(?![a-z])"
_S = r"[^.!?\n۔]{0,45}"
_OTP_RE = re.compile(rf"(?:{_A}{_S}{_OTP}|{_OTP}{_S}{_A})", re.I)
_CRED_RE = re.compile(rf"(?:{_A}{_S}{_CRED}|{_CRED}{_S}{_A})", re.I)
_AUTH_RE = re.compile(
    r"(?:bank|official|support|team|police|fia|nadra|fbr|pta|courier|helpline|account|wallet|easypaisa|jazzcash|بینک|سرکاری|اکاؤنٹ|ہیلپ\s*لائن|کورئیر)",
    re.I,
)
_PRESSURE_RE = re.compile(
    r"(?:urgent|immediately|within\s+\d+\s*(?:minutes|hours)|last\s+(?:warning|chance)|blocked|suspend(?:ed)?|freeze|expire|warna|foran|abhi|jaldi|act\s+now|today\s+only|آج\s*ہی|فوری|ابھی|جلد|ورنہ|بلاک|بند)",
    re.I,
)
_BENIGN_RE = re.compile(
    r"(?:transaction\s+(?:alert|confirm\w*)|payment\s+(?:received|successful|confirmation)|account\s+statement|no\s+action\s+required|automated\s+(?:alert|message)|do\s+not\s+share|never\s+share|not\s+even\s+(?:bank|staff)|keep\s+(?:this\s+)?(?:otp|code|pin|password)\s+(?:private|secret)|bank\s+never\s+(?:asks|ask)|official\s+(?:number|app)|if\s+you\s+did\s+not\s+(?:authorize|make|recognize)|kisi\s+ke\s+(?:sath|saath)\s+share\s+na|share\s+na\s+karein|کبھی\s*شیئر\s*نہ|خود\s*شیئر\s*نہ|کسی\s*کے\s*ساتھ\s*شیئر\s*نہ|بینک\s*کبھی)",
    re.I,
)


@dataclass(frozen=True)
class MessageIntel:
    hits: tuple[tuple[ReasonCode, int, float, str, str], ...]
    findings: tuple[Finding, ...]
    suppressed: tuple[str, ...]
    actions: tuple[str, ...]
    signals: tuple[str, ...]


def _forms(raw: str) -> tuple[str, ...]:
    stripped = strip_safe_context(raw)
    out: list[str] = []
    for value in (normalize_text(stripped), skeleton_text(stripped)):
        if value and value not in out:
            out.append(value)
    return tuple(out)


def analyze_message(raw: str) -> MessageIntel:
    forms = _forms(raw)
    findings: list[Finding] = []
    hits: list[tuple[ReasonCode, int, float, str, str]] = []
    actions: list[str] = []
    signals: list[str] = []
    otp_match = next((m for f in forms if (m := _OTP_RE.search(f))), None)
    cred_match = next((m for f in forms if (m := _CRED_RE.search(f))), None)
    pressure = any(_PRESSURE_RE.search(f) for f in forms)
    authority = any(_AUTH_RE.search(f) for f in forms)
    benign = any(_BENIGN_RE.search(f) for f in (normalize_text(raw), skeleton_text(raw)))

    def add(code: ReasonCode, weight: int, conf: float, why: str, ref: str) -> None:
        hits.append((code, weight, conf, why, ref))
        findings.append(
            Finding(
                code=code,
                layer="message_intent",
                severity="suspicious",
                confidence=conf,
                evidence_ref=ref,
                explanation=why,
                provenance="derived:text",
                rule_version=RULESET_VERSION,
            )
        )

    if "otp" in raw.casefold() or "او" in raw or "کوڈ" in raw:
        actions.append("otp_or_code")
    if _OTP_RE.search(normalize_text(raw)):
        actions.append("request_otp_or_code")
    if _CRED_RE.search(normalize_text(raw)):
        actions.append("request_credentials")
    if otp_match is not None and not any(h[0] is ReasonCode.OTP_REQUESTED for h in hits):
        add(
            ReasonCode.OTP_REQUESTED,
            35,
            0.78,
            "Requested action targets a one-time code/PIN.",
            f"text:action:otp:{otp_match.group(0)[:60]}",
        )
    if cred_match is not None:
        add(
            ReasonCode.CREDENTIAL_REQUEST,
            30,
            0.80,
            "Requested action targets password, card or remote-access credentials.",
            f"text:action:credential:{cred_match.group(0)[:60]}",
        )
    if pressure:
        signals.append("pressure")
    if authority:
        signals.append("authority")
    if otp_match is not None or cred_match is not None:
        signals.append("sensitive_request")
    chain = (
        pressure
        and (otp_match is not None or cred_match is not None)
        and (authority or _OTP_RE.search(normalize_text(raw)) is not None)
    )
    if chain:
        stages = "+".join(
            s for s in ("authority" if authority else "", "pressure", "sensitive_request") if s
        )
        signals.append("intent_chain")
        add(
            ReasonCode.INTENT_CHAIN_SOCIAL_ENGINEERING,
            30,
            0.82,
            f"Intent chain: authority/pressure plus sensitive request ({stages}).",
            f"text:intent_chain:{stages}",
        )
    suppressed: list[str] = []
    if benign and not chain:
        suppressed.append(ReasonCode.IMPERSONATION_LANGUAGE.value)
        if otp_match is None:
            suppressed.append(ReasonCode.OTP_REQUESTED.value)
        if cred_match is None:
            suppressed.append(ReasonCode.CREDENTIAL_REQUEST.value)
    return MessageIntel(
        tuple(hits),
        tuple(findings),
        tuple(suppressed),
        tuple(dict.fromkeys(actions)),
        tuple(signals),
    )
