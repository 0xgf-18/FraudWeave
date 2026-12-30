"""Append-only hash chain for security-relevant audit events (W6)."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditEvent


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _utc_iso(value: datetime) -> str:
    aware = value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    return aware.isoformat()


def compute_entry_hash(
    prev_hash: str | None,
    *,
    actor_type: str,
    action: str,
    resource: str,
    payload: dict[str, Any],
    occurred_at: datetime,
) -> str:
    material = canonical_json(
        {
            "prev_hash": prev_hash,
            "actor_type": actor_type,
            "action": action,
            "resource": resource,
            "payload": payload,
            "occurred_at": _utc_iso(occurred_at),
        }
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


async def append_audit_event(
    session: AsyncSession,
    *,
    actor_type: str,
    actor_id: str,
    action: str,
    resource: str,
    payload: dict[str, Any] | None = None,
) -> AuditEvent:
    bind = session.get_bind()
    if bind.dialect.name == "postgresql":
        # Serialize chain appends across workers; lock releases at transaction end.
        await session.execute(text("SELECT pg_advisory_xact_lock(734002001)"))
    previous = await session.scalar(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(1))
    prev_hash = previous.entry_hash if previous is not None else None
    occurred_at = datetime.now(UTC)
    body = {**(payload or {}), "actor_id": actor_id}
    event = AuditEvent(
        occurred_at=occurred_at,
        actor_type=actor_type,
        action=action,
        resource=resource,
        payload=body,
        prev_hash=prev_hash,
        entry_hash=compute_entry_hash(
            prev_hash,
            actor_type=actor_type,
            action=action,
            resource=resource,
            payload=body,
            occurred_at=occurred_at,
        ),
    )
    session.add(event)
    await session.flush()
    return event


async def verify_audit_chain(session: AsyncSession) -> dict[str, Any]:
    events = list(await session.scalars(select(AuditEvent).order_by(AuditEvent.id.asc())))
    previous_hash: str | None = None
    for event in events:
        if event.prev_hash != previous_hash:
            return {
                "ok": False,
                "checked": len(events),
                "broken_at": event.id,
                "reason": "prev_hash_mismatch",
            }
        expected = compute_entry_hash(
            event.prev_hash,
            actor_type=event.actor_type,
            action=event.action,
            resource=event.resource,
            payload=event.payload,
            occurred_at=event.occurred_at,
        )
        if expected != event.entry_hash:
            return {
                "ok": False,
                "checked": len(events),
                "broken_at": event.id,
                "reason": "entry_hash_mismatch",
            }
        previous_hash = event.entry_hash
    return {"ok": True, "checked": len(events), "broken_at": None, "reason": None}
