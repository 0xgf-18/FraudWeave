"""Security Center: append-only events, deterministic detections, integrity checks."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Detection, SecurityEvent
from app.services.audit_chain import append_audit_event, verify_audit_chain

logger = logging.getLogger("scamstop.security")

Severity = Literal["info", "low", "medium", "high", "critical"]
SEVERITIES: tuple[str, ...] = ("info", "low", "medium", "high", "critical")
DETECTION_STATUSES: tuple[str, ...] = ("open", "acknowledged", "resolved", "false_positive")

AUTH_FAILURE = "auth.failure"
RATE_LIMIT_HIT = "rate_limit.hit"
REFRESH_REUSE = "auth.refresh_reuse"
EVIDENCE_UPLOADED = "evidence.uploaded"
EVIDENCE_ANALYZED = "evidence.analyzed"
EVIDENCE_REJECTED = "evidence.rejected"
CHECK_HIGH_RISK = "check.high_risk"
SSRF_BLOCKED = "worker.ssrf_blocked"
AUDIT_INTEGRITY_FAILURE = "audit.integrity_failure"
REVIEWER_AUTH_FAILURE = "reviewer.auth_failure"
SESSION_REVOKED = "session.revoked"

SSRF_ERROR_CODES = frozenset(
    {"ssrf_blocked", "host_allowlist_denied", "port_not_allowed", "unsupported_scheme"}
)
DETECTION_RULES_VERSION = "v1"


@dataclass(frozen=True)
class DetectionRule:
    rule_id: str
    title: str
    severity: Severity
    event_type: str
    threshold: int
    window_seconds: int
    subject: Literal["device", "subject", "global"]
    immediate: bool = False


# The eight W13 detections. Non-immediate rules count events in [t-window, t].
DETECTION_RULES: tuple[DetectionRule, ...] = (
    DetectionRule(
        "auth_failure_burst",
        "Repeated authentication failures",
        "high",
        AUTH_FAILURE,
        5,
        300,
        "subject",
    ),
    DetectionRule(
        "refresh_token_reuse",
        "Refresh token reuse detected",
        "critical",
        REFRESH_REUSE,
        1,
        300,
        "global",
        immediate=True,
    ),
    DetectionRule(
        "rate_limit_burst",
        "Authentication rate limit hit repeatedly",
        "medium",
        RATE_LIMIT_HIT,
        3,
        300,
        "subject",
    ),
    DetectionRule(
        "evidence_upload_burst",
        "Evidence upload burst",
        "medium",
        EVIDENCE_UPLOADED,
        10,
        300,
        "device",
    ),
    DetectionRule(
        "evidence_rejection_spree",
        "Repeated rejected evidence uploads",
        "high",
        EVIDENCE_REJECTED,
        3,
        900,
        "device",
    ),
    DetectionRule(
        "high_risk_check_burst",
        "High-risk check burst from one device",
        "medium",
        CHECK_HIGH_RISK,
        10,
        600,
        "device",
    ),
    DetectionRule(
        "ssrf_attempt_blocked",
        "Link analyzer blocked an unsafe target",
        "high",
        SSRF_BLOCKED,
        1,
        1,
        "device",
        immediate=True,
    ),
    DetectionRule(
        "audit_integrity_failure",
        "Audit chain integrity failure",
        "critical",
        AUDIT_INTEGRITY_FAILURE,
        1,
        1,
        "global",
        immediate=True,
    ),
)


def _subject_key(rule: DetectionRule, event: SecurityEvent) -> str | None:
    if rule.subject == "global":
        return "global"
    if rule.subject == "device":
        return f"device:{event.device_id}" if event.device_id is not None else None
    return f"subject:{event.subject_hash}" if event.subject_hash else None


async def _window_count(db: AsyncSession, rule: DetectionRule, event: SecurityEvent) -> int:
    start = event.occurred_at - timedelta(seconds=rule.window_seconds)
    statement = (
        select(func.count())
        .select_from(SecurityEvent)
        .where(
            SecurityEvent.event_type == rule.event_type,
            SecurityEvent.occurred_at >= start,
            SecurityEvent.occurred_at <= event.occurred_at,
        )
    )
    if rule.subject == "device":
        statement = statement.where(SecurityEvent.device_id == event.device_id)
    elif rule.subject == "subject":
        statement = statement.where(SecurityEvent.subject_hash == event.subject_hash)
    value = await db.scalar(statement)
    return int(value or 0)


async def _upsert_detection(
    db: AsyncSession,
    rule: DetectionRule,
    event: SecurityEvent,
    subject_key: str,
    observed: int,
) -> Detection:
    summary: dict[str, object] = {
        "event_type": rule.event_type,
        "observed": observed,
        "threshold": rule.threshold,
        "window_seconds": rule.window_seconds,
        "rules_version": DETECTION_RULES_VERSION,
    }
    existing = await db.scalar(
        select(Detection).where(
            Detection.rule_id == rule.rule_id, Detection.subject_key == subject_key
        )
    )
    if existing is None:
        detection = Detection(
            rule_id=rule.rule_id,
            subject_key=subject_key,
            title=rule.title,
            severity=rule.severity,
            status="open",
            device_id=event.device_id if rule.subject == "device" else None,
            summary=summary,
            occurrence_count=1,
            first_seen_at=event.occurred_at,
            last_seen_at=event.occurred_at,
        )
        db.add(detection)
        await db.flush()
        await append_audit_event(
            db,
            actor_type="system",
            actor_id="security-center",
            action="detection.created",
            resource=f"detection:{detection.id}",
            payload={
                "rule_id": rule.rule_id,
                "severity": rule.severity,
                "subject_key": subject_key,
            },
        )
        return detection
    existing.occurrence_count += 1
    last_seen = existing.last_seen_at
    if last_seen.tzinfo is None and event.occurred_at.tzinfo is not None:
        last_seen = last_seen.replace(tzinfo=UTC)
    if event.occurred_at > last_seen:
        existing.last_seen_at = event.occurred_at
    existing.summary = summary
    if existing.status in {"resolved", "false_positive"}:
        existing.status = "open"
        existing.status_updated_by = "system"
        existing.status_updated_at = event.occurred_at
    await db.flush()
    await append_audit_event(
        db,
        actor_type="system",
        actor_id="security-center",
        action="detection.updated",
        resource=f"detection:{existing.id}",
        payload={
            "rule_id": rule.rule_id,
            "severity": rule.severity,
            "occurrence_count": existing.occurrence_count,
        },
    )
    return existing


async def _evaluate_rules(db: AsyncSession, event: SecurityEvent) -> list[Detection]:
    touched: list[Detection] = []
    for rule in DETECTION_RULES:
        if rule.event_type != event.event_type:
            continue
        subject_key = _subject_key(rule, event)
        if subject_key is None:
            continue
        observed = 1 if rule.immediate else await _window_count(db, rule, event)
        if observed < rule.threshold:
            continue
        touched.append(await _upsert_detection(db, rule, event, subject_key, observed))
    return touched


async def record_security_event(
    db: AsyncSession,
    *,
    event_type: str,
    severity: Severity,
    source: str,
    device_id: UUID | None = None,
    subject_hash: str | None = None,
    payload: dict[str, object] | None = None,
    occurred_at: datetime | None = None,
) -> SecurityEvent:
    """Persist an event and evaluate detection rules in the caller's transaction."""
    event = SecurityEvent(
        occurred_at=occurred_at or datetime.now(UTC),
        event_type=event_type,
        severity=severity,
        source=source,
        device_id=device_id,
        subject_hash=subject_hash,
        payload=payload or {},
    )
    db.add(event)
    await db.flush()
    await _evaluate_rules(db, event)
    return event


async def emit_security_event(
    session_factory: Any,
    *,
    event_type: str,
    severity: Severity,
    source: str,
    device_id: UUID | None = None,
    subject_hash: str | None = None,
    payload: dict[str, object] | None = None,
) -> None:
    """Best-effort emission outside an existing transaction (never breaks the request)."""
    try:
        async with session_factory() as db, db.begin():
            await record_security_event(
                db,
                event_type=event_type,
                severity=severity,
                source=source,
                device_id=device_id,
                subject_hash=subject_hash,
                payload=payload,
            )
    except Exception:
        logger.warning("security_event_emit_failed", extra={"event_type": event_type})


async def check_integrity(
    db: AsyncSession,
    *,
    signer_key_id: str | None,
    blocklist_version: str,
) -> dict[str, Any]:
    chain = await verify_audit_chain(db)
    checks: list[dict[str, object]] = [
        {
            "name": "audit_chain",
            "ok": bool(chain["ok"]),
            "detail": "ok" if chain["ok"] else str(chain.get("reason")),
        },
        {
            "name": "detection_rules",
            "ok": len(DETECTION_RULES) >= 8,
            "detail": f"{DETECTION_RULES_VERSION}:{len(DETECTION_RULES)} rules",
        },
        {
            "name": "evidence_signer",
            "ok": bool(signer_key_id),
            "detail": signer_key_id or "missing",
        },
        {
            "name": "blocklist",
            "ok": bool(blocklist_version),
            "detail": blocklist_version,
        },
    ]
    return {
        "ok": all(bool(item["ok"]) for item in checks),
        "checks": checks,
        "audit_chain": chain,
        "detection_rules_version": DETECTION_RULES_VERSION,
        "detection_rule_count": len(DETECTION_RULES),
    }


async def record_integrity_failure(db: AsyncSession, *, reason: str) -> SecurityEvent:
    return await record_security_event(
        db,
        event_type=AUDIT_INTEGRITY_FAILURE,
        severity="critical",
        source="system",
        payload={"reason": reason[:64]},
    )
