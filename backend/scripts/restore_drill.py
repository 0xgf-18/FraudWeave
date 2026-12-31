"""Executable backup/restore drill (W13).

Dumps every table to a checksummed JSON backup, restores it into a fresh
database, and verifies row content plus the audit hash chain. Designed to run
against SQLite in CI/tests and as a repeatable drill against a restored copy;
the PostgreSQL production procedure lives in docs/runbook-backup-restore.md.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    async_sessionmaker,
    create_async_engine,
)

from app.db.base import Base
from app.db.models import AuditEvent  # noqa: F401 - registers all tables
from app.services.audit_chain import canonical_json, verify_audit_chain

BACKUP_FORMAT = "scamstop-backup-v1"


def _encode(value: Any) -> Any:
    if isinstance(value, datetime):
        aware = value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
        return {"$dt": aware.isoformat()}
    if isinstance(value, UUID):
        return {"$uuid": str(value)}
    if isinstance(value, dict):
        return {str(key): _encode(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_encode(item) for item in value]
    if isinstance(value, bytes):
        return {"$b64": base64.b64encode(value).decode("ascii")}
    return value


def _decode(value: Any) -> Any:
    if isinstance(value, dict):
        if set(value) == {"$dt"}:
            return datetime.fromisoformat(str(value["$dt"]))
        if set(value) == {"$uuid"}:
            return UUID(str(value["$uuid"]))
        if set(value) == {"$b64"}:
            return base64.b64decode(str(value["$b64"]))
        return {key: _decode(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_decode(item) for item in value]
    return value


async def dump_tables(connection: AsyncConnection) -> dict[str, list[dict[str, Any]]]:
    tables: dict[str, list[dict[str, Any]]] = {}
    for table in Base.metadata.sorted_tables:
        rows = (await connection.execute(select(table))).mappings().all()
        tables[table.name] = [
            {key: _encode(value) for key, value in dict(row).items()} for row in rows
        ]
    return tables


def write_backup(path: Path, tables: dict[str, list[dict[str, Any]]]) -> str:
    payload = {
        "format": BACKUP_FORMAT,
        "created_at": datetime.now(UTC).isoformat(),
        "tables": tables,
    }
    raw = canonical_json(payload).encode("utf-8")
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    path.with_name(path.name + ".sha256").write_text(digest + "\n", encoding="ascii")
    return digest


def verify_backup(path: Path) -> dict[str, Any]:
    manifest = path.with_name(path.name + ".sha256")
    if not manifest.is_file():
        raise ValueError("backup_manifest_missing")
    expected = manifest.read_text(encoding="ascii").strip()
    raw = path.read_bytes()
    if not expected or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("backup_checksum_mismatch")
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict) or payload.get("format") != BACKUP_FORMAT:
        raise ValueError("backup_format_unsupported")
    return payload


async def restore_tables(
    connection: AsyncConnection, tables: dict[str, list[dict[str, Any]]]
) -> None:
    for table in Base.metadata.sorted_tables:
        rows = tables.get(table.name, [])
        if not rows:
            continue
        decoded = [{key: _decode(value) for key, value in row.items()} for row in rows]
        await connection.execute(table.insert(), decoded)


def _table_counts(tables: dict[str, list[dict[str, Any]]]) -> dict[str, int]:
    return {name: len(rows) for name, rows in sorted(tables.items())}


async def run_restore_drill(
    source_url: str,
    work_dir: Path,
    report_path: Path | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    work_dir.mkdir(parents=True, exist_ok=True)
    backup_path = work_dir / "backup.json"
    backup_path.unlink(missing_ok=True)
    target_path = work_dir / "restored.db"
    target_path.unlink(missing_ok=True)
    source_engine = create_async_engine(source_url)
    target_engine = create_async_engine(f"sqlite+aiosqlite:///{target_path}")
    checks: list[dict[str, object]] = []
    try:
        async with source_engine.connect() as connection:
            tables = await dump_tables(connection)
        digest = write_backup(backup_path, tables)
        payload = verify_backup(backup_path)
        checks.append(
            {
                "name": "backup_checksum",
                "ok": payload["tables"] == tables,
                "detail": digest[:16],
            }
        )
        tampered = work_dir / "tampered.json"
        raw = backup_path.read_bytes()
        tampered.write_bytes(raw[:-1] + bytes([raw[-1] ^ 0x01]))
        tampered.with_name("tampered.json.sha256").write_text(
            backup_path.with_name("backup.json.sha256").read_text(encoding="ascii"),
            encoding="ascii",
        )
        tamper_detected = False
        try:
            verify_backup(tampered)
        except ValueError as exc:
            tamper_detected = str(exc) == "backup_checksum_mismatch"
        tampered.unlink(missing_ok=True)
        checks.append(
            {
                "name": "tamper_detected",
                "ok": tamper_detected,
                "detail": "modified backup rejected by checksum",
            }
        )
        restore_started = time.perf_counter()
        async with target_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            await restore_tables(connection, payload["tables"])
        restore_ms = round((time.perf_counter() - restore_started) * 1000, 2)
        async with target_engine.connect() as connection:
            restored = await dump_tables(connection)
        round_trip = canonical_json(restored) == canonical_json(tables)
        checks.append(
            {
                "name": "content_round_trip",
                "ok": round_trip,
                "detail": "canonical table dump matches source",
            }
        )
        async with async_sessionmaker(target_engine)() as session:
            chain = await verify_audit_chain(session)
        checks.append(
            {
                "name": "audit_chain",
                "ok": bool(chain["ok"]),
                "detail": f"checked={chain['checked']}",
            }
        )
        source_chain: dict[str, Any]
        async with async_sessionmaker(source_engine)() as session:
            source_chain = await verify_audit_chain(session)
        checks.append(
            {
                "name": "source_audit_chain",
                "ok": bool(source_chain["ok"]),
                "detail": f"checked={source_chain['checked']}",
            }
        )
    finally:
        await source_engine.dispose()
        await target_engine.dispose()
    report: dict[str, Any] = {
        "format": BACKUP_FORMAT,
        "generated_at": datetime.now(UTC).isoformat(),
        "ok": all(bool(check["ok"]) for check in checks),
        "checks": checks,
        "backup_sha256": digest,
        "source_counts": _table_counts(tables),
        "restored_counts": _table_counts(restored),
        "audit_chain_restored": chain,
        "tamper_detected": tamper_detected,
        "restore_ms": restore_ms,
        "total_ms": round((time.perf_counter() - started) * 1000, 2),
    }
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(canonical_json(report) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the FraudWeave backup/restore drill")
    parser.add_argument("--source-url", required=True, help="SQLAlchemy async URL of source DB")
    parser.add_argument("--workdir", default="data/restore-drill")
    parser.add_argument("--report-out", default=None)
    args = parser.parse_args(argv)
    report = asyncio.run(
        run_restore_drill(
            args.source_url,
            Path(args.workdir),
            Path(args.report_out) if args.report_out else None,
        )
    )
    print(canonical_json(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
