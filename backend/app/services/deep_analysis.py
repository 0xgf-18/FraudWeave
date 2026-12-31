"""Async deep-analysis orchestration: isolated link worker + provisional updates (W7-8)."""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import UTC, datetime
from typing import Any

from app.domain.decisions import (
    DecisionRecord,
    DecisionStatus,
    Finding,
    Reason,
    ReasonCode,
    RiskBand,
    transition,
)
from app.services.evidence_vault import BACKEND_ROOT, worker_env
from app.services.threat_taxonomy import classify_decision
from app.services.url_intel import assess_redirect_chain

_BAND_RANK = {RiskBand.LOW: 0, RiskBand.SUSPICIOUS: 1, RiskBand.HIGH: 2, RiskBand.UNKNOWN: 0}
_DEEP_WEIGHTS = {
    ReasonCode.CREDENTIAL_REQUEST: 35,
    ReasonCode.SHORTENER_CHAIN: 15,
    ReasonCode.URL_USES_HTTP: 10,
    ReasonCode.IP_LITERAL_URL: 25,
    ReasonCode.PUNYCODE_DOMAIN: 20,
}
_WEBSITE_WEIGHTS = {
    ReasonCode.WEBSITE_CREDENTIAL_HARVESTING: 35,
    ReasonCode.WEBSITE_OTP_HARVESTING: 35,
    ReasonCode.WEBSITE_FORM_ACTION_MISMATCH: 30,
    ReasonCode.WEBSITE_BRAND_IDENTITY_MISMATCH: 30,
    ReasonCode.WEBSITE_SUSPICIOUS_EXTERNAL_RESOURCE: 10,
    ReasonCode.WEBSITE_STRUCTURE_BEHAVIOR_ANOMALY: 20,
    ReasonCode.WEBSITE_REDIRECT_RISK: 10,
    ReasonCode.WEBSITE_PAYMENT_DESTINATION_RISK: 30,
    ReasonCode.WEBSITE_CONTENT_INCONSISTENCY: 15,
}


async def run_isolated_link_worker(
    url: str,
    *,
    job_timeout: float,
    link_timeout: float,
    allowed_hosts: list[str],
) -> dict[str, Any]:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.worker.link_analyzer",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env=worker_env(),
        cwd=str(BACKEND_ROOT),
    )
    payload = json.dumps(
        {"url": url, "timeout_seconds": link_timeout, "allowed_hosts": allowed_hosts}
    ).encode("utf-8")
    try:
        stdout, _ = await asyncio.wait_for(process.communicate(payload), timeout=job_timeout)
    except TimeoutError:
        process.kill()
        await process.wait()
        return {"valid": False, "ok": False, "error": "timeout"}
    if process.returncode != 0:
        return {"valid": False, "ok": False, "error": "analyzer_failed"}
    try:
        parsed = json.loads(stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"valid": False, "ok": False, "error": "analyzer_failed"}
    if not isinstance(parsed, dict):
        return {"valid": False, "ok": False, "error": "analyzer_failed"}
    return parsed


def _with_reason(reasons: list[Reason], code: ReasonCode, ref: str) -> list[Reason]:
    if any(item.code is code for item in reasons):
        return reasons
    return [*reasons, Reason(code=code, evidence_ref=ref)]


def apply_job_result(record: DecisionRecord, result: dict[str, Any]) -> DecisionRecord:
    now = datetime.now(UTC)
    ok = bool(result.get("ok")) and bool(result.get("valid"))
    if not ok:
        error = str(result.get("error") or "analyzer_unavailable")[:64]
        reasons = _with_reason(list(record.reasons), ReasonCode.ANALYZER_UNAVAILABLE, "deep:link")
        extra_limit = f"Deep link analysis failed ({error}); the provisional warning is not proof."
        limits = (
            [*record.limits, extra_limit]
            if extra_limit not in record.limits
            else list(record.limits)
        )
        if record.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}:
            return record.model_copy(
                update={
                    "reasons": reasons,
                    "pending_jobs": [],
                    "updated_at": now,
                    "limits": limits,
                    "recommended_next_step": (
                        "Deep link analysis could not complete; treat the existing advisory "
                        "warning as unconfirmed and verify independently."
                    ),
                }
            )
        failed = transition(
            record,
            DecisionStatus.INCONCLUSIVE,
            reasons=reasons,
            pending_jobs=[],
            limits=limits,
            recommended_next_step=(
                "Deep link analysis could not complete; treat the link as unknown and verify "
                "independently."
            ),
        )
        return failed.model_copy(update={"threat_classifications": classify_decision(failed)})
    reasons = list(record.reasons)
    findings = list(record.findings)
    seen_findings = {(f.code, f.evidence_ref) for f in findings}
    deep_score = 0
    website_weight = 0
    website_anchor = False
    chain_score, chain_hits, chain_findings = assess_redirect_chain(
        list(result.get("redirect_chain") or [])
    )
    for code, weight, _conf, _why, ref in chain_hits:
        reasons = _with_reason(reasons, code, ref)
        deep_score += weight
    for finding in chain_findings:
        key = (finding.code, finding.evidence_ref)
        if key not in seen_findings:
            findings.append(finding)
            seen_findings.add(key)
    site = result.get("website_intel") if isinstance(result.get("website_intel"), dict) else None
    if site is not None:
        for raw in list(site.get("findings") or [])[:40]:
            if not isinstance(raw, dict):
                continue
            try:
                code = ReasonCode(str(raw.get("code")))
            except ValueError:
                continue
            ref = str(raw.get("evidence_ref") or "website:unknown")[:200]
            weight = _WEBSITE_WEIGHTS.get(code, 0)
            conf = max(0.0, min(1.0, float(raw.get("confidence", 0.5))))
            if code is ReasonCode.WEBSITE_FORM_ACTION_MISMATCH and conf < 0.8:
                weight = 15
            if code is ReasonCode.WEBSITE_PAYMENT_DESTINATION_RISK and conf < 0.8:
                weight = 20
            if code is ReasonCode.WEBSITE_STRUCTURE_BEHAVIOR_ANOMALY:
                weight = 30 if conf >= 0.72 else 10
            if weight:
                reasons = _with_reason(reasons, code, ref)
                website_weight += weight
                if (
                    code
                    in {
                        ReasonCode.WEBSITE_CREDENTIAL_HARVESTING,
                        ReasonCode.WEBSITE_OTP_HARVESTING,
                        ReasonCode.WEBSITE_BRAND_IDENTITY_MISMATCH,
                    }
                    or (code is ReasonCode.WEBSITE_FORM_ACTION_MISMATCH and conf >= 0.8)
                    or (code is ReasonCode.WEBSITE_PAYMENT_DESTINATION_RISK and conf >= 0.8)
                    or (code is ReasonCode.WEBSITE_STRUCTURE_BEHAVIOR_ANOMALY and conf >= 0.72)
                    or (
                        code is ReasonCode.WEBSITE_REDIRECT_RISK
                        and (chain_score > 0 or ref == "website:meta_refresh_external")
                    )
                ):
                    website_anchor = True
            key = (code, ref)
            if key in seen_findings:
                continue
            try:
                finding = Finding(
                    code=code,
                    layer=str(raw.get("layer") or "website_intel")[:40],
                    severity=str(raw.get("severity") or "suspicious")[:24],
                    confidence=max(0.0, min(1.0, float(raw.get("confidence", 0.5)))),
                    evidence_ref=ref,
                    explanation=str(raw.get("explanation") or "Website evidence signal.")[:1000],
                    provenance=str(raw.get("provenance") or "derived:worker:website")[:80],
                    rule_version=str(raw.get("rule_version") or "")[:40] or None,
                )
            except (TypeError, ValueError):
                continue
            findings.append(finding)
            seen_findings.add(key)
        deep_score += website_weight if website_anchor else min(website_weight, 20)
    elif bool(result.get("has_password_form")):
        reasons = _with_reason(reasons, ReasonCode.CREDENTIAL_REQUEST, "deep:link:form")
        deep_score += _DEEP_WEIGHTS[ReasonCode.CREDENTIAL_REQUEST]
    if int(result.get("redirect_count") or 0) > 0:
        reasons = _with_reason(reasons, ReasonCode.SHORTENER_CHAIN, "deep:link:redirects")
        deep_score += _DEEP_WEIGHTS[ReasonCode.SHORTENER_CHAIN]
    if bool(result.get("used_http")):
        reasons = _with_reason(reasons, ReasonCode.URL_USES_HTTP, "deep:link:scheme")
        deep_score += _DEEP_WEIGHTS[ReasonCode.URL_USES_HTTP]
    if bool(result.get("ip_literal")):
        reasons = _with_reason(reasons, ReasonCode.IP_LITERAL_URL, "deep:link:host")
        deep_score += _DEEP_WEIGHTS[ReasonCode.IP_LITERAL_URL]
    if bool(result.get("punycode")):
        reasons = _with_reason(reasons, ReasonCode.PUNYCODE_DOMAIN, "deep:link:host")
        deep_score += _DEEP_WEIGHTS[ReasonCode.PUNYCODE_DOMAIN]
    deep_band = (
        RiskBand.HIGH
        if deep_score >= 60
        else RiskBand.SUSPICIOUS
        if deep_score >= 30
        else RiskBand.LOW
    )
    combined = max((record.risk_band, deep_band), key=lambda band: _BAND_RANK[band])
    existing_limits = list(record.limits)
    note = "Deep link analysis inspected a bounded snapshot; it cannot guarantee safety."
    limits = [*existing_limits, note] if note not in existing_limits else existing_limits
    summary = (
        f"deep:link status={result.get('status_code')} redirects={result.get('redirect_count')}"
    )
    if combined in {RiskBand.SUSPICIOUS, RiskBand.HIGH}:
        updated = transition(
            record,
            DecisionStatus.CONFIRMED,
            risk_band=combined,
            reasons=reasons,
            findings=findings,
            pending_jobs=[],
            limits=limits,
            recommended_next_step=(
                "Do not share codes, passwords, or money on this link; verify the organization "
                "through its official app or number."
            ),
        ).model_copy(update={"updated_at": now, "evidence_refs": [*record.evidence_refs, summary]})
    else:
        updated = transition(
            record,
            DecisionStatus.REJECTED,
            risk_band=RiskBand.LOW,
            reasons=reasons,
            findings=findings,
            pending_jobs=[],
            limits=limits,
            recommended_next_step=(
                "Deep link analysis did not substantiate a risk signal. This is not a guarantee; "
                "verify independently before sharing money or data."
            ),
        ).model_copy(update={"updated_at": now, "evidence_refs": [*record.evidence_refs, summary]})
    return updated.model_copy(
        update={"threat_classifications": classify_decision(updated, site=site)}
    )
