from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ECG_TABLES = {
    "ecg_nodes",
    "ecg_evidence",
    "ecg_edges",
    "ecg_submissions",
    "ecg_campaigns",
    "ecg_campaign_evidence",
}


def _alembic(db: Path, *args: str) -> None:
    env = os.environ.copy()
    env["SCAMSTOP_DATABASE_URL"] = f"sqlite+aiosqlite:///{db.as_posix()}"
    subprocess.run(  # noqa: S603 - fixed local alembic command, no shell
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", *args],
        cwd=BACKEND,
        env=env,
        check=True,
    )


def test_ecg_migration_runs_on_fresh_database_and_keeps_existing_tables(tmp_path: Path) -> None:
    db = tmp_path / "fresh-ecg.db"
    _alembic(db, "upgrade", "head")
    con = sqlite3.connect(db)
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert ECG_TABLES <= tables and {"decisions", "evidence_items", "audit_events"} <= tables
    cols = {r[1] for r in con.execute("PRAGMA table_info(ecg_edges)")}
    assert {
        "evidence_ref",
        "provenance",
        "observed_at",
        "edge_type",
        "confidence",
        "rule_version",
        "independence_group",
        "valid_to",
        "status",
    } <= cols
    indexes = {r[1] for r in con.execute("PRAGMA index_list(ecg_edges)")}
    assert any("scope_src" in ix for ix in indexes)
    con.close()
    _alembic(db, "downgrade", "0006_evidence_artifact_schema")
    con = sqlite3.connect(db)
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert not (ECG_TABLES & tables) and {"decisions", "evidence_items", "audit_events"} <= tables
    con.close()
    _alembic(db, "upgrade", "head")
