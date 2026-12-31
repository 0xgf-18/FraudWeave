"""Security Center API: event ingestion, detections, device revocation, integrity."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_auth_service,
    get_current_reviewer,
    get_db_session,
    get_reviewer_authenticator,
    get_security_identifiers,
)
from app.core.errors import AppError
from app.db.models import Detection, Device, SecurityEvent
from app.security.identifiers import HmacIdentifierService
from app.security.reviewer_auth import ReviewerContext
from app.services.audit_chain import append_audit_event
from app.services.auth import AuthService
from app.services.security_center import (
    DETECTION_STATUSES,
    SESSION_REVOKED,
    check_integrity,
    record_security_event,
)

router = APIRouter(prefix="/security", tags=["security"])
Severity = Literal["info", "low", "medium", "high", "critical"]
EventSource = Literal["api", "worker", "dashboard", "system", "device"]
DetectionStatus = Literal["open", "acknowledged", "resolved", "false_positive"]
_MAX_PAYLOAD_BYTES = 4096


class SecurityEventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_type: str = Field(pattern=r"^[a-z][a-z0-9_.]{2,63}$")
    severity: Severity
    source: EventSource
    subject: str | None = Field(default=None, min_length=1, max_length=128)
    device_id: UUID | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def payload_within_cap(self) -> SecurityEventCreate:
        encoded = json.dumps(self.payload, sort_keys=True, separators=(",", ":"))
        if len(encoded.encode("utf-8")) > _MAX_PAYLOAD_BYTES:
            raise ValueError("payload exceeds 4096 bytes")
        return self


class SecurityEventRead(BaseModel):
    id: str
    occurred_at: datetime
    event_type: str
    severity: str
    source: str
    device_id: str | None
    subject_hash: str | None
    payload: dict[str, Any]
    created_at: datetime


class DetectionStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: DetectionStatus


class DetectionRead(BaseModel):
    id: str
    rule_id: str
    subject_key: str
    title: str
    severity: str
    status: str
    device_id: str | None
    summary: dict[str, Any]
    occurrence_count: int
    first_seen_at: datetime
    last_seen_at: datetime
    status_updated_by: str | None
    status_updated_at: datetime | None


class DeviceRead(BaseModel):
    device_id: str
    platform: str
    app_version: str | None
    created_at: datetime
    revoked_at: datetime | None


class RevokeResponse(BaseModel):
    device_id: str
    revoked_sessions: int


class ReviewerMe(BaseModel):
    reviewer_id: str


def _event_read(event: SecurityEvent) -> SecurityEventRead:
    return SecurityEventRead(
        id=str(event.id),
        occurred_at=event.occurred_at,
        event_type=event.event_type,
        severity=event.severity,
        source=event.source,
        device_id=str(event.device_id) if event.device_id else None,
        subject_hash=event.subject_hash,
        payload=event.payload,
        created_at=event.created_at,
    )


def _detection_read(item: Detection) -> DetectionRead:
    return DetectionRead(
        id=str(item.id),
        rule_id=item.rule_id,
        subject_key=item.subject_key,
        title=item.title,
        severity=item.severity,
        status=item.status,
        device_id=str(item.device_id) if item.device_id else None,
        summary=item.summary,
        occurrence_count=item.occurrence_count,
        first_seen_at=item.first_seen_at,
        last_seen_at=item.last_seen_at,
        status_updated_by=item.status_updated_by,
        status_updated_at=item.status_updated_at,
    )


@router.get("/me", response_model=ReviewerMe)
async def reviewer_identity(
    reviewer: ReviewerContext = Depends(get_current_reviewer),
) -> ReviewerMe:
    return ReviewerMe(reviewer_id=reviewer.reviewer_id)


@router.post("/events", response_model=SecurityEventRead, status_code=201)
async def ingest_security_event(
    body: SecurityEventCreate,
    reviewer: ReviewerContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db_session),
    identifiers: HmacIdentifierService = Depends(get_security_identifiers),
) -> SecurityEventRead:
    _ = reviewer
    subject_hash = identifiers.subject(body.subject) if body.subject else None
    event = await record_security_event(
        db,
        event_type=body.event_type,
        severity=body.severity,
        source=body.source,
        device_id=body.device_id,
        subject_hash=subject_hash,
        payload=body.payload,
    )
    await db.commit()
    await db.refresh(event)
    return _event_read(event)


@router.get("/events", response_model=list[SecurityEventRead])
async def list_security_events(
    event_type: str | None = Query(default=None, max_length=64),
    severity: Severity | None = Query(default=None),
    device_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _: ReviewerContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db_session),
) -> list[SecurityEventRead]:
    statement = select(SecurityEvent).order_by(
        SecurityEvent.occurred_at.desc(), SecurityEvent.id.desc()
    )
    if event_type:
        statement = statement.where(SecurityEvent.event_type == event_type)
    if severity:
        statement = statement.where(SecurityEvent.severity == severity)
    if device_id:
        statement = statement.where(SecurityEvent.device_id == device_id)
    rows = list(await db.scalars(statement.limit(limit)))
    return [_event_read(row) for row in rows]


@router.get("/detections", response_model=list[DetectionRead])
async def list_detections(
    status_filter: DetectionStatus | None = Query(default=None, alias="status"),
    severity: Severity | None = Query(default=None),
    rule_id: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=50, ge=1, le=200),
    _: ReviewerContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db_session),
) -> list[DetectionRead]:
    statement = select(Detection).order_by(Detection.last_seen_at.desc(), Detection.id.desc())
    if status_filter:
        statement = statement.where(Detection.status == status_filter)
    if severity:
        statement = statement.where(Detection.severity == severity)
    if rule_id:
        statement = statement.where(Detection.rule_id == rule_id)
    rows = list(await db.scalars(statement.limit(limit)))
    return [_detection_read(row) for row in rows]


async def _detection_or_404(db: AsyncSession, raw_id: str) -> Detection:
    try:
        detection_id = UUID(raw_id)
    except ValueError as exc:
        raise AppError("not_found", "Detection not found", 404) from exc
    item = await db.get(Detection, detection_id)
    if item is None:
        raise AppError("not_found", "Detection not found", 404)
    return item


@router.get("/detections/{detection_id}", response_model=DetectionRead)
async def get_detection(
    detection_id: str,
    _: ReviewerContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db_session),
) -> DetectionRead:
    return _detection_read(await _detection_or_404(db, detection_id))


@router.patch("/detections/{detection_id}/status", response_model=DetectionRead)
async def update_detection_status(
    detection_id: str,
    body: DetectionStatusUpdate,
    reviewer: ReviewerContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db_session),
) -> DetectionRead:
    item = await _detection_or_404(db, detection_id)
    if body.status not in DETECTION_STATUSES:
        raise AppError("invalid_status", "Unsupported detection status", 422)
    if item.status == body.status:
        return _detection_read(item)
    previous = item.status
    item.status = body.status
    item.status_updated_by = reviewer.reviewer_id
    item.status_updated_at = datetime.now(UTC)
    await append_audit_event(
        db,
        actor_type="reviewer",
        actor_id=reviewer.reviewer_id,
        action="detection.status_changed",
        resource=f"detection:{item.id}",
        payload={"from": previous, "to": body.status},
    )
    await db.commit()
    await db.refresh(item)
    return _detection_read(item)


@router.get("/integrity")
async def security_integrity(
    request: Request,
    _: ReviewerContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    signer = request.app.state.evidence_signer
    blocklist = request.app.state.blocklist
    return await check_integrity(
        db,
        signer_key_id=getattr(signer, "key_id", None),
        blocklist_version=str(getattr(blocklist, "version", "")) or "unknown",
    )


@router.get("/devices", response_model=list[DeviceRead])
async def list_devices(
    limit: int = Query(default=100, ge=1, le=500),
    _: ReviewerContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db_session),
) -> list[DeviceRead]:
    rows = list(await db.scalars(select(Device).order_by(Device.created_at.desc()).limit(limit)))
    return [
        DeviceRead(
            device_id=str(row.id),
            platform=row.platform,
            app_version=row.app_version,
            created_at=row.created_at,
            revoked_at=row.revoked_at,
        )
        for row in rows
    ]


@router.post("/devices/{device_id}/revoke", response_model=RevokeResponse)
async def revoke_device_sessions(
    device_id: UUID,
    request: Request,
    reviewer: ReviewerContext = Depends(get_current_reviewer),
    approver_key: str | None = Header(default=None, alias="X-Approver-Key"),
    approver_totp: str | None = Header(default=None, alias="X-Approver-TOTP"),
    db: AsyncSession = Depends(get_db_session),
    service: AuthService = Depends(get_auth_service),
) -> RevokeResponse:
    if not approver_key:
        raise AppError(
            "four_eyes_required", "A second, distinct reviewer approval is required", 403
        )
    approver = get_reviewer_authenticator(request).authenticate(approver_key, approver_totp)
    if approver is None:
        raise AppError("invalid_approver", "Approver credentials are invalid", 401)
    if approver.reviewer_id == reviewer.reviewer_id:
        raise AppError("four_eyes_required", "Approver must be a different reviewer", 403)
    device = await db.get(Device, device_id)
    if device is None:
        raise AppError("not_found", "Device not found", 404)
    count = await service.revoke_device(device_id)
    await append_audit_event(
        db,
        actor_type="reviewer",
        actor_id=reviewer.reviewer_id,
        action="device.sessions_revoked",
        resource=f"device:{device_id}",
        payload={"revoked_sessions": count, "approved_by": approver.reviewer_id},
    )
    await record_security_event(
        db,
        event_type=SESSION_REVOKED,
        severity="low",
        source="dashboard",
        device_id=device_id,
        payload={
            "revoked_sessions": count,
            "reviewer_id": reviewer.reviewer_id,
            "approved_by": approver.reviewer_id,
        },
    )
    await db.commit()
    return RevokeResponse(device_id=str(device_id), revoked_sessions=count)
