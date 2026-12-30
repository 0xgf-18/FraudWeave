"""Rule catalog, overlap report, and decision consistency checks (W5)."""

from __future__ import annotations

from typing import Any

from app.domain.decisions import DecisionRecord, DecisionStatus, ReasonCode, RiskBand
from app.services.risk_core import _EXTRA_RULES, RULESET_VERSION
from app.services.risk_fastpath import _RULES


def rule_catalog() -> dict[str, Any]:
    rules: list[dict[str, Any]] = []
    for index, (code, weight, _pattern) in enumerate(_RULES):
        rules.append(
            {"id": f"base_{index:02d}", "source": "base", "reason": code.value, "weight": weight}
        )
    for index, (code, weight, _pattern) in enumerate(_EXTRA_RULES):
        rules.append(
            {
                "id": f"extra_{index:02d}",
                "source": "extended",
                "reason": code.value,
                "weight": weight,
            }
        )
    return {"ruleset_version": RULESET_VERSION, "count": len(rules), "rules": rules}


def overlap_report() -> dict[str, list[str]]:
    by_reason: dict[str, list[str]] = {}
    for rule in rule_catalog()["rules"]:
        by_reason.setdefault(rule["reason"], []).append(rule["id"])
    return {reason: ids for reason, ids in by_reason.items() if len(ids) > 1}


def contradiction_codes(record: DecisionRecord) -> list[str]:
    """Return machine-readable invariant violations; empty means consistent."""
    issues: list[str] = []
    codes = [reason.code for reason in record.reasons]
    if record.status is DecisionStatus.INCONCLUSIVE:
        if record.risk_band is not RiskBand.UNKNOWN:
            issues.append("inconclusive_non_unknown_band")
        if record.pending_jobs:
            issues.append("inconclusive_with_pending_jobs")
    elif record.risk_band is RiskBand.UNKNOWN:
        issues.append("non_inconclusive_unknown_band")
    if record.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH} and not codes:
        issues.append("positive_band_without_reasons")
    if ReasonCode.REPORTED_INDICATOR in codes and record.risk_band is RiskBand.LOW:
        issues.append("blocklist_hit_low_band")
    if (
        record.risk_band is RiskBand.HIGH
        and ReasonCode.OTP_REQUESTED not in codes
        and ReasonCode.CREDENTIAL_REQUEST not in codes
        and ReasonCode.REPORTED_INDICATOR not in codes
        and len(codes) < 2
    ):
        issues.append("high_band_single_weak_reason")
    seen: set[tuple[str, str | None]] = set()
    for reason in record.reasons:
        key = (reason.code.value, reason.evidence_ref)
        if key in seen:
            issues.append("duplicate_reason_entry")
        seen.add(key)
    return issues
