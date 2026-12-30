from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from scripts.restore_drill import run_restore_drill, verify_backup, write_backup
from tests.conftest import TEST_JWT_SECRET, FakeProbe


def _seed_source(tmp_path: Path) -> tuple[str, Path]:
    db_path = tmp_path / "source.db"
    url = f"sqlite+aiosqlite:///{db_path}"
    engine = create_async_engine(url)

    async def init() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    asyncio.run(init())
    settings = Settings(
        environment="test",
        jwt_secret=TEST_JWT_SECRET,
        auth_rate_limit=1000,
        evidence_dir=str(tmp_path / "evidence"),
    )
    app = create_app(settings, probe=FakeProbe(True), engine=engine)
    with TestClient(app) as client:
        registered = client.post("/api/v1/devices/register", json={"platform": "test"})
        headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
        check = client.post(
            "/api/v1/checks",
            headers=headers,
            json={"kind": "message", "text": "URGENT! Your bank account block ho jayega. OTP."},
        )
        assert check.status_code == 201
        upload = client.post(
            "/api/v1/evidence",
            headers={
                **headers,
                "X-Evidence-Media-Type": "text/plain",
                "X-Evidence-Filename": "receipt.txt",
            },
            content=b"payment receipt 42",
        )
        assert upload.status_code == 201
        second = client.post(
            "/api/v1/evidence",
            headers={
                **headers,
                "X-Evidence-Media-Type": "text/plain",
                "X-Evidence-Filename": "receipt-2.txt",
            },
            content=b"payment receipt 43",
        )
        assert second.status_code == 201
    return url, db_path


def test_backup_checksum_rejects_a_modified_file(tmp_path: Path) -> None:
    backup = tmp_path / "backup.json"
    write_backup(backup, {"devices": [{"id": "d1"}]})
    assert verify_backup(backup)["tables"] == {"devices": [{"id": "d1"}]}
    backup.write_bytes(backup.read_bytes().replace(b"d1", b"d2"))
    with pytest.raises(ValueError, match="backup_checksum_mismatch"):
        verify_backup(backup)


def test_full_restore_drill_round_trips_data_and_audit_chain(tmp_path: Path) -> None:
    url, db_path = _seed_source(tmp_path)
    work_dir = tmp_path / "drill"
    report_path = tmp_path / "restore-drill-report.json"
    report = asyncio.run(run_restore_drill(url, work_dir, report_path))
    assert report["ok"] is True
    assert report["tamper_detected"] is True
    assert report["source_counts"]["devices"] == 1
    assert report["source_counts"]["decisions"] == 1
    assert report["source_counts"]["evidence_items"] == 2
    assert report["source_counts"]["audit_events"] >= 2
    assert report["restored_counts"] == report["source_counts"]
    assert report["audit_chain_restored"]["ok"] is True
    assert report["audit_chain_restored"]["checked"] >= 2
    names = {check["name"] for check in report["checks"]}
    assert names == {
        "backup_checksum",
        "tamper_detected",
        "content_round_trip",
        "audit_chain",
        "source_audit_chain",
    }
    assert (work_dir / "restored.db").is_file()
    saved = json.loads(report_path.read_text(encoding="utf-8"))
    assert saved["ok"] is True
    assert saved["backup_sha256"] == report["backup_sha256"]
    # Source database was only read, never modified by the drill.
    assert db_path.is_file()
