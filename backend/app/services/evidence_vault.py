"""Evidence Vault storage, isolated worker invocation, and export bundle builder (W6)."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from app.core.config import Settings
from app.db.models import AuditEvent, EvidenceItem
from app.services.evidence_signing import b64e

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ALLOWED_MEDIA_TYPES = {"image/png", "image/jpeg", "text/plain", "application/pdf"}
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._()\- ]+")


def vault_dir(settings: Settings) -> Path:
    root = Path(settings.evidence_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def safe_filename(name: str | None) -> str | None:
    if not name:
        return None
    base = Path(name.replace("\\", "/")).name
    cleaned = _SAFE_NAME_RE.sub("_", base).strip(" .")[:120]
    return cleaned or None


def iso_utc(value: datetime) -> str:
    aware = value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    return aware.isoformat()


def worker_env() -> dict[str, str]:
    """Minimal env: no DB URL, JWT secret, HMAC keys, Redis URL, or API tokens."""
    return {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": str(BACKEND_ROOT),
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }


async def run_isolated_worker(path: Path, media_type: str, timeout: float) -> dict[str, Any]:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.worker.evidence_analyzer",
        str(path),
        media_type,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env=worker_env(),
        cwd=str(BACKEND_ROOT),
    )
    try:
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except TimeoutError:
        process.kill()
        await process.wait()
        return {"valid": False, "reason": "worker_timeout", "sha256": None, "size_bytes": 0}
    if process.returncode != 0:
        return {"valid": False, "reason": "worker_failed", "sha256": None, "size_bytes": 0}
    try:
        parsed: dict[str, Any] = json.loads(stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"valid": False, "reason": "worker_bad_output", "sha256": None, "size_bytes": 0}
    return parsed


def build_export_bundle(
    item: EvidenceItem,
    raw: bytes,
    audit_events: list[AuditEvent],
    *,
    exported_at: datetime,
) -> dict[str, Any]:
    entries = [
        {
            "id": event.id,
            "occurred_at": iso_utc(event.occurred_at),
            "actor_type": event.actor_type,
            "action": event.action,
            "resource": event.resource,
            "payload": event.payload,
            "prev_hash": event.prev_hash,
            "entry_hash": event.entry_hash,
        }
        for event in audit_events
    ]
    return {
        "bundle_version": "1.0",
        "exported_at": exported_at.isoformat(),
        "evidence": {
            "id": str(item.id),
            "media_type": item.media_type,
            "original_filename": item.original_filename,
            "size_bytes": item.size_bytes,
            "sha256": item.sha256,
            "artifact_role": item.artifact_role,
            "original_sha256": item.original_sha256,
            "original_media_type": item.original_media_type,
            "original_size_bytes": item.original_size_bytes,
            "normalization": item.normalization,
            "status": item.status,
            "analysis": item.analysis,
            "created_at": iso_utc(item.created_at),
            "analyzed_at": iso_utc(item.analyzed_at) if item.analyzed_at else None,
        },
        "file": {
            "content_b64": base64.urlsafe_b64encode(raw).decode("ascii"),
            "size_bytes": len(raw),
            "sha256": item.sha256,
        },
        "audit_entries": entries,
    }


def decode_b64(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def evidence_id(raw: str) -> UUID | None:
    try:
        return UUID(raw)
    except ValueError:
        return None


__all__ = [
    "ALLOWED_MEDIA_TYPES",
    "BACKEND_ROOT",
    "b64e",
    "build_export_bundle",
    "decode_b64",
    "evidence_id",
    "iso_utc",
    "run_isolated_worker",
    "safe_filename",
    "vault_dir",
    "worker_env",
]
