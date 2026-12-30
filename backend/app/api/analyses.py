"""Deep-analysis job API: owner-scoped status and on-demand worker run (W7-8)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_current_device, get_db_session
from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import AnalysisJob
from app.services.auth import AuthContext
from app.services.deep_jobs import LinkAnalyzer, execute_queued_job

router = APIRouter(prefix="/analyses", tags=["analyses"])


class AnalysisJobRead(BaseModel):
    id: str
    decision_id: str
    job_type: str
    status: str
    attempts: int
    max_attempts: int
    error_code: str | None
    result: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


def _to_read(job: AnalysisJob) -> AnalysisJobRead:
    return AnalysisJobRead(
        id=str(job.id),
        decision_id=str(job.decision_id),
        job_type=job.job_type,
        status=job.status,
        attempts=job.attempts,
        max_attempts=job.max_attempts,
        error_code=job.error_code,
        result=job.result,
        created_at=job.created_at,
        updated_at=job.updated_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


async def _owned_job(db: AsyncSession, ctx: AuthContext, raw_id: str) -> AnalysisJob:
    try:
        job_id = UUID(raw_id)
    except ValueError as exc:
        raise AppError("not_found", "Analysis job not found", 404) from exc
    job = await db.scalar(
        select(AnalysisJob).where(AnalysisJob.id == job_id, AnalysisJob.device_id == ctx.device_id)
    )
    if job is None:
        raise AppError("not_found", "Analysis job not found", 404)
    return job


@router.get("/{job_id}", response_model=AnalysisJobRead)
async def get_analysis_job(
    job_id: str,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
) -> AnalysisJobRead:
    return _to_read(await _owned_job(db, ctx, job_id))


@router.post("/{job_id}/run", response_model=AnalysisJobRead)
async def run_analysis_job(
    job_id: str,
    request: Request,
    ctx: AuthContext = Depends(get_current_device),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AnalysisJobRead:
    job = await _owned_job(db, ctx, job_id)
    if job.status == "succeeded":
        return _to_read(job)
    if job.status == "running":
        raise AppError("job_running", "Analysis job is already running", 409)
    if job.status == "failed":
        raise AppError("job_failed", "Analysis job already failed; start a new check", 409)
    analyzer: LinkAnalyzer = request.app.state.link_analyzer
    job = await execute_queued_job(db, settings, job, analyzer)
    return _to_read(job)
