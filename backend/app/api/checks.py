"""Citizen check endpoints: Risk Core fast path with cache and ownership checks."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_device, get_db_session
from app.core.errors import AppError
from app.db.models import AnalysisJob, DecisionRow, EvidenceItem, ImageAnalysisRun
from app.domain.checks import CheckKind, CheckRequest
from app.domain.decisions import DecisionRecord, Finding, ReasonCode
from app.services.audit_chain import append_audit_event
from app.services.auth import AuthContext
from app.services.decision_cache import InMemoryDecisionCache
from app.services.risk_core import decision_cache_key, evaluate_risk_core
from app.services.security_center import CHECK_HIGH_RISK, record_security_event

router = APIRouter(prefix="/checks", tags=["checks"])

_IMAGE_FINDING_MAP = {
    "provenance": ReasonCode.IMAGE_C2PA_PROVENANCE,
    "metadata": ReasonCode.IMAGE_METADATA_SIGNAL,
    "ocr": ReasonCode.IMAGE_OCR_FIELDS_EXTRACTED,
    "manipulation": ReasonCode.IMAGE_FORENSIC_SIGNAL,
    "ai_generation": ReasonCode.IMAGE_AI_GENERATION_SIGNAL,
    "payment": ReasonCode.IMAGE_PAYMENT_NOT_VERIFIED,
}


def _map_image_findings(run: ImageAnalysisRun) -> list[Finding]:
    mapped: list[Finding] = []
    seen: set[tuple[str, str | None]] = set()
    for raw in (run.findings or [])[:24]:
        category = str(raw.get("category") or "")
        code = _IMAGE_FINDING_MAP.get(category)
        if code is None:
            continue
        ev_ref = raw.get("evidence_ref")
        key = (code.value, ev_ref)
        if key in seen:
            continue
        seen.add(key)
        severity = (
            "suspicious"
            if code is ReasonCode.IMAGE_FORENSIC_SIGNAL and raw.get("corroborated")
            else "info"
        )
        mapped.append(
            Finding(
                code=code,
                layer="image_analysis",
                severity=severity,
                confidence=float(raw.get("confidence") or 0.0),
                evidence_ref=ev_ref,
                explanation=str(raw.get("explanation") or "")[:500],
                provenance=f"image_service:{run.ruleset_version}:{raw.get('detector_version', 'unknown')}",
                rule_version=run.ruleset_version,
            )
        )
    return mapped


@router.post("", response_model=DecisionRecord, status_code=status.HTTP_201_CREATED)
async def create_check(
    body: CheckRequest,
    request: Request,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> DecisionRecord:
    cache: InMemoryDecisionCache = request.app.state.decision_cache
    blocklist = request.app.state.blocklist
    key = f"{decision_cache_key(body)}:{blocklist.version}"
    record = cache.get(key)
    if record is None:
        record = evaluate_risk_core(
            body,
            blocklist=blocklist,
            identifiers=request.app.state.intel_identifiers,
            reputation_adapter=getattr(request.app.state, "reputation_adapter", None),
        )
        cache.set(key, record)
    else:
        now = datetime.now(UTC)
        record = record.model_copy(
            update={"decision_id": str(uuid4()), "created_at": now, "updated_at": now}
        )
    owned = None
    if body.evidence_id is not None:
        owned = await db.scalar(
            select(EvidenceItem).where(
                EvidenceItem.id == body.evidence_id,
                EvidenceItem.device_id == ctx.device_id,
            )
        )
        if owned is None:
            # Same response for missing and foreign evidence: no existence leak.
            raise AppError("not_found", "Evidence not found", 404)
        extra_refs: list[str] = []
        if body.kind is CheckKind.SCREENSHOT:
            image_run = await db.scalar(
                select(ImageAnalysisRun)
                .where(
                    ImageAnalysisRun.evidence_id == owned.id,
                    ImageAnalysisRun.device_id == ctx.device_id,
                    ImageAnalysisRun.status == "completed",
                )
                .order_by(ImageAnalysisRun.created_at.desc())
            )
            if image_run is not None:
                mapped = _map_image_findings(image_run)
                extra_refs = [f"image:{image_run.id}"] + [
                    f.evidence_ref
                    for f in mapped
                    if f.evidence_ref and f.evidence_ref not in extra_refs
                ]
                record = record.model_copy(update={"findings": [*record.findings, *mapped]})
        record = record.model_copy(
            update={
                "evidence_refs": [
                    *record.evidence_refs,
                    f"evidence:{body.evidence_id}",
                    *extra_refs,
                ]
            }
        )
    from app.api.ecg import tenant_scope
    from app.services.ecg_ingest import ingest_check_decision, ingest_evidence_analysis

    graph_scope = tenant_scope(request, ctx.device_id)
    if owned is not None:
        await ingest_evidence_analysis(db, graph_scope, owned)
    await ingest_check_decision(db, graph_scope, record, body)
    job: AnalysisJob | None = None
    if body.kind is CheckKind.LINK:
        job_id = uuid4()
        job = AnalysisJob(
            id=job_id,
            decision_id=UUID(record.decision_id),
            device_id=ctx.device_id,
            job_type="link_sandbox",
            target_url=body.url or "",
        )
        record = record.model_copy(
            update={"pending_jobs": [f"analysis:{job_id}"], "updated_at": datetime.now(UTC)}
        )
    row = DecisionRow(
        decision_id=UUID(record.decision_id),
        device_id=ctx.device_id,
        artifact_hash=record.artifact_hash,
        status=record.status.value,
        risk_band=record.risk_band.value,
        payload=record.model_dump(mode="json"),
    )
    db.add(row)
    if job is not None:
        db.add(job)
        await append_audit_event(
            db,
            actor_type="device",
            actor_id=str(ctx.device_id),
            action="analysis.queued",
            resource=f"decision:{record.decision_id}",
            payload={"job_id": str(job.id), "job_type": job.job_type},
        )
    if record.risk_band.value == "high":
        await record_security_event(
            db,
            event_type=CHECK_HIGH_RISK,
            severity="low",
            source="api",
            device_id=ctx.device_id,
            payload={"check_kind": body.kind.value},
        )
    await db.commit()
    return record


@router.get("/{decision_id}", response_model=DecisionRecord)
async def get_check(
    decision_id: UUID,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> DecisionRecord:
    row = await db.scalar(
        select(DecisionRow).where(
            DecisionRow.decision_id == decision_id,
            DecisionRow.device_id == ctx.device_id,
        )
    )
    if row is None:
        # Same response for missing and foreign decisions: no existence leak.
        raise AppError("not_found", "Check not found", 404)
    return DecisionRecord.model_validate(row.payload)
