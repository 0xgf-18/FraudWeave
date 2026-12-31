"""Evidence Vault API: quarantined upload, isolated analysis, signed export (W6)."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_current_device, get_db_session
from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import AuditEvent, EvidenceItem, ImageAnalysisRun
from app.services.audit_chain import append_audit_event, verify_audit_chain
from app.services.auth import AuthContext
from app.services.evidence_signing import EvidenceSigner
from app.services.evidence_vault import (
    ALLOWED_MEDIA_TYPES,
    build_export_bundle,
    run_isolated_worker,
    safe_filename,
    vault_dir,
)
from app.services.image_analysis import (
    RULESET_VERSION,
    build_findings,
    build_summary,
    register_normalized_artifact,
    run_image_pipeline,
)
from app.services.payment_verification import (
    PaymentClaim,
    verify_payment_claim,
)
from app.services.security_center import (
    EVIDENCE_ANALYZED,
    EVIDENCE_REJECTED,
    EVIDENCE_UPLOADED,
    record_integrity_failure,
    record_security_event,
)

router = APIRouter(prefix="/evidence", tags=["evidence"])
audit_router = APIRouter(prefix="/audit", tags=["audit"])


class EvidenceRead(BaseModel):
    id: str
    media_type: str
    original_filename: str | None
    size_bytes: int
    sha256: str
    artifact_role: str = "original"
    original_sha256: str | None = None
    original_media_type: str | None = None
    original_size_bytes: int | None = None
    normalization: str | None = None
    parent_artifact_id: str | None = None
    provenance: dict[str, Any] | None = None
    transformation_metadata: dict[str, Any] | None = None
    processing_history: list[dict[str, Any]] | None = None
    status: str
    analysis: dict[str, Any] | None
    created_at: datetime
    analyzed_at: datetime | None


class ImageAnalyzeRequest(BaseModel):
    ocr_languages: Literal["mixed", "en", "ur"] = "mixed"
    include_ai_tiles: bool = True


class ImageAnalysisRead(BaseModel):
    id: str
    evidence_id: str
    status: str
    error: str | None = None
    ruleset_version: str
    metadata: dict[str, Any] | None = None
    ocr: dict[str, Any] | None = None
    forensics: dict[str, Any] | None = None
    ai_detection: dict[str, Any] | None = None
    payment_verification: dict[str, Any] | None = None
    findings: list[dict[str, Any]] | None = None
    summary: dict[str, Any] | None = None
    derived_artifact_ids: list[str] | None = None
    processing_ms: int = 0
    created_at: datetime
    completed_at: datetime | None = None


class EvidenceArtifactsRead(BaseModel):
    root: EvidenceRead
    artifacts: list[EvidenceRead]


class PaymentClaimRequest(BaseModel):
    transaction_id: str | None = None
    amount: str | None = None
    currency: str | None = None
    sender: str | None = None
    recipient: str | None = None
    reference: str | None = None
    provider: str | None = None


def _analysis_read(run: ImageAnalysisRun) -> ImageAnalysisRead:
    return ImageAnalysisRead(
        id=str(run.id),
        evidence_id=str(run.evidence_id),
        status=run.status,
        error=run.error,
        ruleset_version=run.ruleset_version,
        metadata=run.metadata_json,
        ocr=run.ocr,
        forensics=run.forensics,
        ai_detection=run.ai_detection,
        payment_verification=run.payment_verification,
        findings=run.findings,
        summary=run.summary,
        derived_artifact_ids=run.derived_artifact_ids,
        processing_ms=run.processing_ms,
        created_at=run.created_at,
        completed_at=run.completed_at,
    )


def _to_read(item: EvidenceItem) -> EvidenceRead:
    return EvidenceRead(
        id=str(item.id),
        media_type=item.media_type,
        original_filename=item.original_filename,
        size_bytes=item.size_bytes,
        sha256=item.sha256,
        artifact_role=item.artifact_role,
        original_sha256=item.original_sha256,
        original_media_type=item.original_media_type,
        original_size_bytes=item.original_size_bytes,
        normalization=item.normalization,
        parent_artifact_id=str(item.parent_artifact_id) if item.parent_artifact_id else None,
        provenance=item.provenance,
        transformation_metadata=item.transformation_metadata,
        processing_history=item.processing_history,
        status=item.status,
        analysis=item.analysis,
        created_at=item.created_at,
        analyzed_at=item.analyzed_at,
    )


async def _owned_item(db: AsyncSession, ctx: AuthContext, raw_id: str) -> EvidenceItem:
    try:
        item_id = UUID(raw_id)
    except ValueError as exc:
        raise AppError("not_found", "Evidence not found", 404) from exc
    item = await db.scalar(
        select(EvidenceItem).where(
            EvidenceItem.id == item_id, EvidenceItem.device_id == ctx.device_id
        )
    )
    if item is None:
        raise AppError("not_found", "Evidence not found", 404)
    return item


def _item_path(settings: Settings, item: EvidenceItem) -> Path:
    return vault_dir(settings) / "quarantine" / Path(item.storage_name).name


def _artifact_headers(
    request: Request, default_sha: str, default_media: str, default_size: int
) -> tuple[str, str, str, int, str | None]:
    role = (request.headers.get("X-Evidence-Artifact-Role") or "original").strip().lower()
    if role not in {"original", "derived"}:
        raise AppError("invalid_artifact_metadata", "Unsupported artifact role", 422)
    orig_sha = (request.headers.get("X-Evidence-Original-Sha256") or default_sha).strip().lower()
    if len(orig_sha) != 64 or any(ch not in "0123456789abcdef" for ch in orig_sha):
        raise AppError("invalid_artifact_metadata", "Invalid original SHA-256", 422)
    orig_media = (
        (request.headers.get("X-Evidence-Original-Media-Type") or default_media).strip().lower()
    )
    if not orig_media or len(orig_media) > 64:
        raise AppError("invalid_artifact_metadata", "Invalid original media type", 422)
    raw_size = request.headers.get("X-Evidence-Original-Size-Bytes")
    try:
        orig_size = int(raw_size) if raw_size is not None else default_size
    except ValueError as exc:
        raise AppError("invalid_artifact_metadata", "Invalid original size", 422) from exc
    if orig_size < 0 or orig_size > settings_evidence_hard_cap():
        raise AppError("invalid_artifact_metadata", "Invalid original size", 422)
    normalization = (request.headers.get("X-Evidence-Normalization") or "").strip().lower() or None
    if normalization is not None and (
        len(normalization) > 64 or not normalization.replace("_", "").replace("-", "").isalnum()
    ):
        raise AppError("invalid_artifact_metadata", "Invalid normalization tag", 422)
    return role, orig_sha, orig_media, orig_size, normalization


def settings_evidence_hard_cap() -> int:
    return 32 * 1024 * 1024


@router.post("", response_model=EvidenceRead, status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    request: Request,
    response: Response,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> EvidenceRead:
    media_type = request.headers.get("X-Evidence-Media-Type", "").split(";")[0].strip().lower()
    if media_type not in ALLOWED_MEDIA_TYPES:
        raise AppError("unsupported_media_type", "Unsupported evidence media type", 415)
    limit = settings.evidence_max_upload_bytes
    declared_length = request.headers.get("content-length", "")
    if declared_length.isdigit() and int(declared_length) > limit:
        raise AppError("payload_too_large", "Evidence upload too large", 413, {"max_bytes": limit})
    quarantine = vault_dir(settings) / "quarantine"
    quarantine.mkdir(parents=True, exist_ok=True)
    new_id = uuid4()
    storage_name = f"{new_id.hex}.bin"
    dest = quarantine / storage_name
    hasher = hashlib.sha256()
    size = 0
    try:
        with dest.open("xb") as handle:
            async for chunk in request.stream():
                if not chunk:
                    continue
                size += len(chunk)
                if size > limit:
                    raise AppError(
                        "payload_too_large", "Evidence upload too large", 413, {"max_bytes": limit}
                    )
                hasher.update(chunk)
                handle.write(chunk)
        if size == 0:
            raise AppError("empty_upload", "Evidence file is empty", 422)
        role, orig_sha, orig_media, orig_size, normalization = _artifact_headers(
            request, hasher.hexdigest(), media_type, size
        )
        if role == "derived" and orig_sha == hasher.hexdigest():
            raise AppError(
                "invalid_artifact_metadata",
                "Derived artifact must reference a distinct original hash",
                422,
            )
        parent_id = None
        raw_parent = (request.headers.get("X-Evidence-Parent-Artifact-Id") or "").strip()
        if raw_parent:
            try:
                parent_uuid = UUID(raw_parent)
            except ValueError as exc:
                raise AppError(
                    "invalid_artifact_metadata", "Invalid parent artifact id", 422
                ) from exc
            parent = await db.scalar(
                select(EvidenceItem).where(
                    EvidenceItem.id == parent_uuid, EvidenceItem.device_id == ctx.device_id
                )
            )
            if parent is None:
                raise AppError("invalid_artifact_metadata", "Parent artifact not found", 422)
            if role == "derived" and orig_sha != parent.sha256:
                raise AppError(
                    "invalid_artifact_metadata",
                    "Derived original SHA-256 must match parent artifact",
                    422,
                )
            parent_id = parent.id
        uploaded_at = datetime.now(UTC)
        provenance = {
            "source": "device_upload",
            "artifact_role": role,
            "parent_artifact_id": str(parent_id) if parent_id else None,
            "uploaded_at": uploaded_at.isoformat(),
        }
        transformation = (
            {
                "headers": {
                    "role": role,
                    "original_sha256": orig_sha,
                    "original_media_type": orig_media,
                    "original_size_bytes": orig_size,
                    "normalization": normalization,
                }
            }
            if role == "derived"
            else None
        )
        history = [
            {
                "step": 1,
                "action": "device_upload",
                "at": uploaded_at.isoformat(),
                "actor": f"device:{ctx.device_id}",
                "detail": {
                    "sha256": hasher.hexdigest(),
                    "size_bytes": size,
                    "media_type": media_type,
                    "parent_artifact_id": str(parent_id) if parent_id else None,
                },
            }
        ]
        item = EvidenceItem(
            id=new_id,
            device_id=ctx.device_id,
            media_type=media_type,
            original_filename=safe_filename(request.headers.get("X-Evidence-Filename")),
            size_bytes=size,
            sha256=hasher.hexdigest(),
            artifact_role=role,
            original_sha256=orig_sha,
            original_media_type=orig_media,
            original_size_bytes=orig_size,
            normalization=normalization,
            parent_artifact_id=parent_id,
            provenance=provenance,
            transformation_metadata=transformation,
            processing_history=history,
            status="quarantined",
            storage_name=storage_name,
        )
        db.add(item)
        await append_audit_event(
            db,
            actor_type="device",
            actor_id=str(ctx.device_id),
            action="evidence.uploaded",
            resource=f"evidence:{new_id}",
            payload={
                "sha256": item.sha256,
                "size_bytes": size,
                "media_type": media_type,
                **(
                    {
                        "artifact_role": role,
                        "original_sha256": orig_sha,
                        "normalization": normalization,
                    }
                    if role == "derived" or orig_sha != item.sha256
                    else {}
                ),
            },
        )
        await record_security_event(
            db,
            event_type=EVIDENCE_UPLOADED,
            severity="info",
            source="api",
            device_id=ctx.device_id,
            payload={"media_type": media_type, "size_bytes": size},
        )
        await db.commit()
        await db.refresh(item)
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    response.headers["Location"] = f"{settings.api_v1_prefix}/evidence/{new_id}"
    return _to_read(item)


@router.get("/{evidence_id}", response_model=EvidenceRead)
async def get_evidence(
    evidence_id: str,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> EvidenceRead:
    return _to_read(await _owned_item(db, ctx, evidence_id))


@router.post("/{evidence_id}/analyze", response_model=EvidenceRead)
async def analyze_evidence(
    evidence_id: str,
    request: Request,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> EvidenceRead:
    item = await _owned_item(db, ctx, evidence_id)
    path = _item_path(settings, item)
    if not path.is_file():
        raise AppError("evidence_missing", "Stored evidence file is missing", 409)
    result = await run_isolated_worker(
        path, item.media_type, settings.evidence_worker_timeout_seconds
    )
    intact = result.get("sha256") == item.sha256 and result.get("size_bytes") == item.size_bytes
    verified = bool(result.get("valid")) and intact
    item.status = "verified" if verified else "rejected"
    item.analysis = result if intact else {**result, "reason": "quarantine_integrity_mismatch"}
    item.analyzed_at = datetime.now(UTC)
    from app.api.ecg import tenant_scope
    from app.services.ecg_ingest import ingest_evidence_analysis

    await ingest_evidence_analysis(db, tenant_scope(request, ctx.device_id), item)
    await append_audit_event(
        db,
        actor_type="device",
        actor_id=str(ctx.device_id),
        action="evidence.analyzed",
        resource=f"evidence:{item.id}",
        payload={
            "status": item.status,
            "reason": result.get("reason"),
            "worker": "isolated_single_job",
        },
    )
    await record_security_event(
        db,
        event_type=EVIDENCE_ANALYZED,
        severity="info",
        source="api",
        device_id=ctx.device_id,
        payload={"status": item.status, "reason": result.get("reason")},
    )
    if item.status == "rejected":
        await record_security_event(
            db,
            event_type=EVIDENCE_REJECTED,
            severity="medium",
            source="api",
            device_id=ctx.device_id,
            payload={"reason": str(result.get("reason") or "rejected")[:64]},
        )
    await db.commit()
    await db.refresh(item)
    return _to_read(item)


@router.post("/{evidence_id}/image/analyze", response_model=ImageAnalysisRead)
async def analyze_image_evidence(
    evidence_id: str,
    payload: ImageAnalyzeRequest | None = None,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> ImageAnalysisRead:
    opts = payload or ImageAnalyzeRequest()
    item = await _owned_item(db, ctx, evidence_id)
    if item.media_type not in {"image/png", "image/jpeg", "image/webp"}:
        raise AppError("unsupported_media_type", "Image analysis requires PNG, JPEG, or WebP", 415)
    path = _item_path(settings, item)
    if not path.is_file():
        raise AppError("evidence_missing", "Stored evidence file is missing", 409)
    started = time.perf_counter()
    run_id = uuid4()
    tmp_dir = vault_dir(settings) / "derived_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    normalized_tmp = tmp_dir / f"{run_id}.png"
    try:
        results = await run_image_pipeline(
            path,
            item.media_type,
            normalized_out=normalized_tmp,
            ocr_languages=opts.ocr_languages,
            include_ai_tiles=opts.include_ai_tiles,
        )
        meta = results.get("metadata") or {}
        if meta.get("sha256") not in (None, item.sha256) or meta.get("size_bytes") not in (
            None,
            item.size_bytes,
        ):
            raise AppError(
                "evidence_tampered", "Quarantine bytes changed before image analysis", 409
            )
        if results.get("failed"):
            raise AppError("image_analysis_failed", "Image could not be decoded safely", 422)
        derived_ids: list[str] = []
        derived = await register_normalized_artifact(
            db,
            item,
            meta.get("normalized_copy") or {},
            normalized_tmp,
            run_id,
            ctx.device_id,
            settings,
        )
        if derived is not None:
            derived_ids.append(str(derived.id))
        completed_at = datetime.now(UTC)
        results["derived_artifact_ids"] = derived_ids
        findings = build_findings(str(run_id), results, completed_at.isoformat())
        summary = build_summary(results, findings)
        run = ImageAnalysisRun(
            id=run_id,
            evidence_id=item.id,
            device_id=ctx.device_id,
            status="completed",
            ruleset_version=RULESET_VERSION,
            metadata_json=results.get("metadata"),
            ocr=results.get("ocr"),
            forensics=results.get("forensics"),
            ai_detection=results.get("ai_detection"),
            payment_verification=results.get("payment_verification"),
            findings=findings,
            summary=summary,
            derived_artifact_ids=derived_ids,
            processing_ms=int((time.perf_counter() - started) * 1000),
            completed_at=completed_at,
        )
        db.add(run)
        await append_audit_event(
            db,
            actor_type="device",
            actor_id=str(ctx.device_id),
            action="image.analyzed",
            resource=f"evidence:{item.id}",
            payload={
                "run_id": str(run_id),
                "ruleset_version": RULESET_VERSION,
                "c2pa_status": (meta.get("c2pa") or {}).get("status"),
                "derived_artifact_ids": derived_ids,
                "payment_status": (results.get("payment_verification") or {}).get("status"),
            },
        )
        await record_security_event(
            db,
            event_type=EVIDENCE_ANALYZED,
            severity="info",
            source="api",
            device_id=ctx.device_id,
            payload={"stage": "image", "run_id": str(run_id), "ruleset_version": RULESET_VERSION},
        )
        await db.commit()
        await db.refresh(run)
        return _analysis_read(run)
    finally:
        normalized_tmp.unlink(missing_ok=True)


@router.get("/{evidence_id}/image/analysis", response_model=ImageAnalysisRead)
async def get_image_analysis(
    evidence_id: str,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> ImageAnalysisRead:
    item = await _owned_item(db, ctx, evidence_id)
    run = await db.scalar(
        select(ImageAnalysisRun)
        .where(ImageAnalysisRun.evidence_id == item.id, ImageAnalysisRun.device_id == ctx.device_id)
        .order_by(ImageAnalysisRun.created_at.desc())
    )
    if run is None:
        raise AppError("not_found", "No image analysis exists for this evidence", 404)
    return _analysis_read(run)


@router.get("/{evidence_id}/artifacts", response_model=EvidenceArtifactsRead)
async def get_evidence_artifacts(
    evidence_id: str,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> EvidenceArtifactsRead:
    root = await _owned_item(db, ctx, evidence_id)
    children = list(
        await db.scalars(
            select(EvidenceItem)
            .where(
                EvidenceItem.device_id == ctx.device_id, EvidenceItem.parent_artifact_id == root.id
            )
            .order_by(EvidenceItem.created_at.asc())
        )
    )
    return EvidenceArtifactsRead(root=_to_read(root), artifacts=[_to_read(c) for c in children])


@router.post("/{evidence_id}/payment/verify")
async def verify_evidence_payment(
    evidence_id: str,
    payload: PaymentClaimRequest,
    request: Request,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    item = await _owned_item(db, ctx, evidence_id)
    claim = PaymentClaim(
        transaction_id=(payload.transaction_id or "")[:128] or None,
        amount=(payload.amount or "")[:32] or None,
        currency=(payload.currency or "")[:8] or None,
        sender=(payload.sender or "")[:160] or None,
        recipient=(payload.recipient or "")[:160] or None,
        reference=(payload.reference or "")[:128] or None,
        provider=(payload.provider or "")[:64] or None,
    )
    adapter = getattr(request.app.state, "payment_adapter", None)
    result = (await verify_payment_claim(claim, adapter)).to_dict()
    await append_audit_event(
        db,
        actor_type="device",
        actor_id=str(ctx.device_id),
        action="payment.verified",
        resource=f"evidence:{item.id}",
        payload={
            "status": result["status"],
            "provider": result["provider"],
            "requires_authorized_provider": True,
            "screenshot_appearance_used": False,
        },
    )
    await db.commit()
    return result


@router.get("/{evidence_id}/export")
async def export_evidence(
    evidence_id: str,
    request: Request,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> Response:
    from fastapi.responses import JSONResponse

    item = await _owned_item(db, ctx, evidence_id)
    if item.status != "verified":
        raise AppError("evidence_not_verified", "Only verified evidence can be exported", 409)
    path = _item_path(settings, item)
    if not path.is_file():
        raise AppError("evidence_missing", "Stored evidence file is missing", 409)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != item.sha256:
        raise AppError("evidence_tampered", "Stored evidence failed integrity check", 409)
    events = list(
        await db.scalars(
            select(AuditEvent)
            .where(AuditEvent.resource == f"evidence:{item.id}")
            .order_by(AuditEvent.id.asc())
        )
    )
    bundle = build_export_bundle(item, raw, events, exported_at=datetime.now(UTC))
    signer: EvidenceSigner = request.app.state.evidence_signer
    envelope = signer.sign_bundle(bundle)
    await append_audit_event(
        db,
        actor_type="device",
        actor_id=str(ctx.device_id),
        action="evidence.exported",
        resource=f"evidence:{item.id}",
        payload={
            "key_id": signer.key_id,
            "bundle_sha256": hashlib.sha256(
                json.dumps(bundle, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest(),
        },
    )
    await db.commit()
    return JSONResponse(
        content=envelope,
        headers={"Content-Disposition": f'attachment; filename="evidence-{item.id}.json"'},
    )


@audit_router.get("/verify")
async def audit_verify(
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    result = await verify_audit_chain(db)
    if not result["ok"]:
        await record_integrity_failure(db, reason=str(result.get("reason") or "unknown"))
        await db.commit()
    _ = ctx
    return result
