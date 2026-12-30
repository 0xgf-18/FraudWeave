"""Execute one queued deep-analysis job and update its provisional decision (W7-8)."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import AnalysisJob, DecisionRow
from app.domain.decisions import DecisionRecord
from app.services.audit_chain import append_audit_event
from app.services.deep_analysis import apply_job_result, run_isolated_link_worker
from app.services.security_center import (
    SSRF_BLOCKED,
    SSRF_ERROR_CODES,
    record_security_event,
)

LinkAnalyzer = Callable[..., Awaitable[dict[str, Any]]]


def parse_allowlist(raw: str) -> list[str]:
    return [item.strip().lower().rstrip(".") for item in raw.split(",") if item.strip()]


async def execute_queued_job(
    session: AsyncSession,
    settings: Settings,
    job: AnalysisJob,
    analyzer: LinkAnalyzer = run_isolated_link_worker,
) -> AnalysisJob:
    now = datetime.now(UTC)
    job.status = "running"
    job.attempts += 1
    job.started_at = now
    job.error_code = None
    await session.commit()
    if job.job_type != "link_sandbox":
        result: dict[str, Any] = {"valid": False, "ok": False, "error": "unsupported_job_type"}
    else:
        try:
            result = await asyncio.wait_for(
                analyzer(
                    job.target_url,
                    job_timeout=settings.deep_job_timeout_seconds,
                    link_timeout=settings.deep_link_timeout_seconds,
                    allowed_hosts=parse_allowlist(settings.deep_host_allowlist),
                ),
                timeout=settings.deep_job_timeout_seconds + 0.25,
            )
        except TimeoutError:
            result = {"valid": False, "ok": False, "error": "timeout"}
        except Exception:
            result = {"valid": False, "ok": False, "error": "analyzer_failed"}
        if not isinstance(result, dict):
            result = {"valid": False, "ok": False, "error": "analyzer_failed"}
    ok = bool(result.get("ok")) and bool(result.get("valid"))
    finished = datetime.now(UTC)
    job.finished_at = finished
    job.result = result
    job.status = "succeeded" if ok else "failed"
    job.error_code = None if ok else str(result.get("error") or "analyzer_failed")[:64]
    row = await session.get(DecisionRow, job.decision_id)
    if row is None or row.device_id != job.device_id:
        job.status = "failed"
        job.error_code = "decision_missing"
        await session.commit()
        return job
    record = DecisionRecord.model_validate(row.payload)
    updated = apply_job_result(record, result)
    row.payload = updated.model_dump(mode="json")
    row.status = updated.status.value
    row.risk_band = updated.risk_band.value
    row.updated_at = finished
    await append_audit_event(
        session,
        actor_type="device",
        actor_id=str(job.device_id),
        action="analysis.finished",
        resource=f"decision:{job.decision_id}",
        payload={
            "job_id": str(job.id),
            "job_status": job.status,
            "error": job.error_code,
            "decision_status": updated.status.value,
            "risk_band": updated.risk_band.value,
            "reason_codes": [reason.code.value for reason in updated.reasons],
        },
    )
    if job.error_code in SSRF_ERROR_CODES:
        await record_security_event(
            session,
            event_type=SSRF_BLOCKED,
            severity="medium",
            source="worker",
            device_id=job.device_id,
            payload={"error": job.error_code, "job_id": str(job.id)},
        )
    await session.commit()
    await session.refresh(job)
    return job


async def run_queued_jobs(
    session: AsyncSession,
    settings: Settings,
    analyzer: LinkAnalyzer = run_isolated_link_worker,
    *,
    limit: int = 10,
) -> list[AnalysisJob]:
    from sqlalchemy import select

    jobs = list(
        await session.scalars(
            select(AnalysisJob)
            .where(AnalysisJob.status == "queued")
            .order_by(AnalysisJob.created_at.asc())
            .limit(limit)
        )
    )
    done: list[AnalysisJob] = []
    for job in jobs:
        done.append(await execute_queued_job(session, settings, job, analyzer))
    return done
