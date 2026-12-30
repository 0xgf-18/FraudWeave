"""Citizen check endpoints: authenticated fast-path decisions with ownership checks."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_device, get_db_session
from app.core.errors import AppError
from app.db.models import DecisionRow
from app.domain.checks import CheckRequest
from app.domain.decisions import DecisionRecord
from app.services.auth import AuthContext
from app.services.risk_fastpath import evaluate_fast_path

router = APIRouter(prefix="/checks", tags=["checks"])


@router.post("", response_model=DecisionRecord, status_code=status.HTTP_201_CREATED)
async def create_check(
    body: CheckRequest,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> DecisionRecord:
    record = evaluate_fast_path(body)
    row = DecisionRow(
        decision_id=UUID(record.decision_id),
        device_id=ctx.device_id,
        artifact_hash=record.artifact_hash,
        status=record.status.value,
        risk_band=record.risk_band.value,
        payload=record.model_dump(mode="json"),
    )
    db.add(row)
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
