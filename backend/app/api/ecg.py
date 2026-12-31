"""Evidence Correlation Graph API (Phase 3, additive under /api/v1/ecg)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_device, get_current_reviewer, get_db_session
from app.core.errors import AppError
from app.db.models import ECGCampaign, ECGNode, ECGSubmission
from app.domain.ecg import (
    CampaignReport,
    CampaignSummary,
    ConfidenceOrdinal,
    EdgeType,
    GraphEdgeRead,
    GraphNodeRead,
    NodeType,
    SubmissionCreate,
    SubmissionRead,
)
from app.security.reviewer_auth import ReviewerContext
from app.services.audit_chain import append_audit_event
from app.services.auth import AuthContext
from app.services.ecg_campaigns import correlate_scope
from app.services.ecg_graph import expire_evidence, iso, now_utc, scoped_edges, set_evidence_status
from app.services.ecg_ingest import create_submission, verify_submission

router = APIRouter(prefix="/ecg", tags=["ecg"])
review_router = APIRouter(prefix="/security/ecg", tags=["security", "ecg"])


class GraphQueryResponse(BaseModel):
    scope: str
    node_count: int
    edge_count: int
    truncated: bool
    nodes: list[GraphNodeRead]
    edges: list[GraphEdgeRead]


class RecomputeResponse(BaseModel):
    scope: str
    campaign_count: int
    campaigns: list[CampaignSummary]


class StatusUpdate(BaseModel):
    status: str
    reason: str | None = None


class SubmissionVerifyBody(BaseModel):
    confirm: bool = True
    notes: str | None = None


def tenant_scope(request: Request, device_id: UUID) -> str:
    subject = request.app.state.security_identifiers.subject(str(device_id))
    return "tenant:" + subject[:48]


def _summary(row: ECGCampaign) -> CampaignSummary:
    rep = row.report_json or {}
    return CampaignSummary(
        campaign_id=str(row.id),
        campaign_key=row.campaign_key,
        assessment=row.assessment,
        activity_status=row.activity_status,
        confidence=row.confidence,
        title=row.title,
        first_observed=rep.get("first_observed"),
        last_observed=rep.get("last_observed"),
        independent_report_count=row.independent_report_count,
        evidence_count=row.evidence_count,
        related_domain_count=len(rep.get("related_domains") or []),
    )


def _submission(row: ECGSubmission) -> SubmissionRead:
    return SubmissionRead(
        id=str(row.id),
        status=row.status,
        report_kind=row.report_kind,
        indicators=row.indicators or [],
        created_at=iso(row.created_at) or "",
        verified_at=iso(row.verified_at),
        verification_notes=row.verification_notes,
        message=(
            "Unverified community submissions are quarantined and do not enter trusted graph "
            "correlation."
        ),
    )


@router.post("/submissions", response_model=SubmissionRead, status_code=201)
async def submit_report(
    body: SubmissionCreate,
    request: Request,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> SubmissionRead:
    scope = tenant_scope(request, ctx.device_id)
    try:
        row = await create_submission(db, scope, body)
    except ValueError as exc:
        raise AppError("invalid_submission", str(exc), 422) from exc
    await append_audit_event(
        db,
        actor_type="device",
        actor_id=str(ctx.device_id),
        action="ecg.submission.created",
        resource=f"ecg_submission:{row.id}",
        payload={"indicator_count": len(row.indicators), "status": row.status},
    )
    await db.commit()
    await db.refresh(row)
    return _submission(row)


@router.get("/submissions/{submission_id}", response_model=SubmissionRead)
async def get_submission(
    submission_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> SubmissionRead:
    scope = tenant_scope(request, ctx.device_id)
    row = await db.scalar(
        select(ECGSubmission).where(
            ECGSubmission.id == submission_id, ECGSubmission.scope_key == scope
        )
    )
    if row is None:
        raise AppError("not_found", "Submission not found", 404)
    return _submission(row)


@router.get("/campaigns", response_model=list[CampaignSummary])
async def list_campaigns(
    request: Request,
    assessment: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> list[CampaignSummary]:
    scope = tenant_scope(request, ctx.device_id)
    q = select(ECGCampaign).where(
        ECGCampaign.status == "active",
        or_(ECGCampaign.scope_key == scope, ECGCampaign.scope_key == "global"),
    )
    if assessment:
        q = q.where(ECGCampaign.assessment == assessment)
    rows = list(
        await db.scalars(q.order_by(ECGCampaign.last_observed.desc().nullslast()).limit(limit))
    )
    return [_summary(r) for r in rows]


@router.get("/campaigns/{campaign_id}", response_model=CampaignReport)
async def get_campaign(
    campaign_id: str,
    request: Request,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> CampaignReport:
    scope = tenant_scope(request, ctx.device_id)
    try:
        row = await db.scalar(
            select(ECGCampaign).where(
                ECGCampaign.id == UUID(campaign_id),
                or_(ECGCampaign.scope_key == scope, ECGCampaign.scope_key == "global"),
            )
        )
    except ValueError:
        row = await db.scalar(
            select(ECGCampaign).where(
                ECGCampaign.campaign_key == campaign_id[:64],
                or_(ECGCampaign.scope_key == scope, ECGCampaign.scope_key == "global"),
            )
        )
    if row is None or row.status != "active":
        raise AppError("not_found", "Campaign not found", 404)
    return CampaignReport(campaign_id=str(row.id), **row.report_json)


@router.post("/campaigns/recompute", response_model=RecomputeResponse)
async def recompute_own(
    request: Request,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> RecomputeResponse:
    scope = tenant_scope(request, ctx.device_id)
    reports = await correlate_scope(db, scope)
    await append_audit_event(
        db,
        actor_type="device",
        actor_id=str(ctx.device_id),
        action="ecg.campaigns.recomputed",
        resource="ecg_scope:self",
        payload={"campaign_count": len(reports)},
    )
    await db.commit()
    rows = list(
        await db.scalars(
            select(ECGCampaign).where(
                ECGCampaign.scope_key == scope, ECGCampaign.status == "active"
            )
        )
    )
    return RecomputeResponse(
        scope="tenant", campaign_count=len(rows), campaigns=[_summary(r) for r in rows]
    )


@router.get("/graph", response_model=GraphQueryResponse)
async def query_graph(
    request: Request,
    scope: str = Query(default="tenant", pattern="^(tenant|global)$"),
    node_id: str | None = None,
    depth: int = Query(default=2, ge=1, le=4),
    since_days: int | None = Query(default=None, ge=1, le=3650),
    limit: int = Query(default=200, ge=1, le=500),
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> GraphQueryResponse:
    scope_key = "global" if scope == "global" else tenant_scope(request, ctx.device_id)
    since = datetime.now(UTC) - timedelta(days=since_days) if since_days else None
    edges = await scoped_edges(db, scope_key, since=since, limit=min(limit * 5, 5000))
    truncated = len(edges) >= min(limit * 5, 5000)
    if node_id:
        try:
            start = UUID(node_id)
        except ValueError as exc:
            raise AppError("invalid_node", "Invalid node id", 422) from exc
        keep = {start}
        frontier = {start}
        for _ in range(depth):
            nxt = set()
            for e in edges:
                if e.src_node_id in frontier:
                    nxt.add(e.dst_node_id)
                if e.dst_node_id in frontier:
                    nxt.add(e.src_node_id)
            frontier = nxt - keep
            if not frontier:
                break
            keep |= frontier
        edges = [e for e in edges if e.src_node_id in keep and e.dst_node_id in keep]
    if len(edges) > limit:
        edges = edges[:limit]
        truncated = True
    ids = {e.src_node_id for e in edges} | {e.dst_node_id for e in edges}
    nodes = (
        list(
            await db.scalars(
                select(ECGNode).where(ECGNode.scope_key == scope_key, ECGNode.id.in_(ids))
            )
        )
        if ids
        else []
    )
    return GraphQueryResponse(
        scope=scope_key if scope == "global" else "tenant",
        node_count=len(nodes),
        edge_count=len(edges),
        truncated=truncated,
        nodes=[
            GraphNodeRead(
                id=str(n.id),
                node_type=NodeType(n.node_type),
                label=n.label,
                identity_hash=n.identity_hash,
                first_seen_at=iso(n.first_seen_at) or "",
                last_seen_at=iso(n.last_seen_at) or "",
                status=n.status,
                metadata=n.metadata_json or {},
            )
            for n in nodes
        ],
        edges=[
            GraphEdgeRead(
                id=str(e.id),
                src_id=str(e.src_node_id),
                dst_id=str(e.dst_node_id),
                edge_type=EdgeType(e.edge_type),
                evidence_ref=e.evidence_ref,
                provenance=e.provenance,
                observed_at=iso(e.observed_at) or "",
                first_seen_at=iso(e.first_seen_at) or "",
                last_seen_at=iso(e.last_seen_at) or "",
                valid_to=iso(e.valid_to),
                independence_group=e.independence_group,
                confidence=ConfidenceOrdinal(e.confidence),
                rule_version=e.rule_version,
                verified=e.provenance.endswith(":verified_report"),
                attributes=e.attributes or {},
            )
            for e in edges
        ],
    )


@router.post("/evidence/{evidence_id}/withdraw", response_model=dict)
async def withdraw_evidence(
    evidence_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    scope = tenant_scope(request, ctx.device_id)
    ev = await set_evidence_status(db, scope, str(evidence_id), "withdrawn")
    if ev is None:
        raise AppError("not_found", "Evidence not found", 404)
    await append_audit_event(
        db,
        actor_type="device",
        actor_id=str(ctx.device_id),
        action="ecg.evidence.withdrawn",
        resource=f"ecg_evidence:{ev.id}",
        payload={"status": ev.status},
    )
    await correlate_scope(db, scope)
    await db.commit()
    return {
        "evidence_id": str(ev.id),
        "status": ev.status,
        "note": "Campaign assessments recomputed.",
    }


@review_router.get("/submissions", response_model=list[SubmissionRead])
async def review_submissions(
    status: str = Query(default="unverified", pattern="^(unverified|verified|rejected|revoked)$"),
    limit: int = Query(default=100, ge=1, le=500),
    ctx: ReviewerContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db_session),
) -> list[SubmissionRead]:
    rows = list(
        await db.scalars(
            select(ECGSubmission)
            .where(ECGSubmission.status == status)
            .order_by(ECGSubmission.created_at.asc())
            .limit(limit)
        )
    )
    return [_submission(r) for r in rows]


@review_router.post("/submissions/{submission_id}/verify", response_model=SubmissionRead)
async def review_verify_submission(
    submission_id: UUID,
    body: SubmissionVerifyBody,
    ctx: ReviewerContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db_session),
) -> SubmissionRead:
    row = await db.scalar(select(ECGSubmission).where(ECGSubmission.id == submission_id))
    if row is None:
        raise AppError("not_found", "Submission not found", 404)
    if row.status != "unverified":
        raise AppError("invalid_state", "Submission already reviewed", 409)
    await verify_submission(db, row, ctx.reviewer_id, body.notes, body.confirm)
    await append_audit_event(
        db,
        actor_type="reviewer",
        actor_id=ctx.reviewer_id,
        action="ecg.submission.verified" if body.confirm else "ecg.submission.rejected",
        resource=f"ecg_submission:{row.id}",
        payload={"status": row.status, "confirmed": body.confirm},
    )
    if body.confirm:
        await correlate_scope(db, "global")
    await db.commit()
    await db.refresh(row)
    return _submission(row)


@review_router.post("/campaigns/recompute", response_model=RecomputeResponse)
async def review_recompute_global(
    ctx: ReviewerContext = Depends(get_current_reviewer), db: AsyncSession = Depends(get_db_session)
) -> RecomputeResponse:
    reports = await correlate_scope(db, "global")
    await append_audit_event(
        db,
        actor_type="reviewer",
        actor_id=ctx.reviewer_id,
        action="ecg.campaigns.recomputed",
        resource="ecg_scope:global",
        payload={"campaign_count": len(reports)},
    )
    await db.commit()
    rows = list(
        await db.scalars(
            select(ECGCampaign).where(
                ECGCampaign.scope_key == "global", ECGCampaign.status == "active"
            )
        )
    )
    return RecomputeResponse(
        scope="global", campaign_count=len(rows), campaigns=[_summary(r) for r in rows]
    )


@review_router.post("/evidence/{evidence_id}/status", response_model=dict)
async def review_evidence_status(
    evidence_id: UUID,
    body: StatusUpdate,
    ctx: ReviewerContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    if body.status not in {"active", "withdrawn", "expired", "corrected", "revoked"}:
        raise AppError("invalid_status", "Unsupported evidence status", 422)
    ev = await set_evidence_status(db, "global", str(evidence_id), body.status)
    if ev is None:
        raise AppError("not_found", "Global evidence not found", 404)
    await append_audit_event(
        db,
        actor_type="reviewer",
        actor_id=ctx.reviewer_id,
        action="ecg.evidence.status_changed",
        resource=f"ecg_evidence:{ev.id}",
        payload={"status": body.status, "reason": (body.reason or "")[:160]},
    )
    await correlate_scope(db, "global")
    await db.commit()
    return {"evidence_id": str(ev.id), "status": ev.status, "recalculated": True}


@review_router.post("/expire", response_model=dict)
async def review_expire(
    days: int = Query(default=90, ge=1, le=3650),
    ctx: ReviewerContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    count = await expire_evidence(db, "global", now_utc() - timedelta(days=days))
    await append_audit_event(
        db,
        actor_type="reviewer",
        actor_id=ctx.reviewer_id,
        action="ecg.evidence.expired",
        resource="ecg_scope:global",
        payload={"expired": count, "older_than_days": days},
    )
    await correlate_scope(db, "global")
    await db.commit()
    return {"expired_evidence": count, "older_than_days": days, "recalculated": True}


# END_API4
