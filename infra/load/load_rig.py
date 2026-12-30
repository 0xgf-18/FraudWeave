"""W15 local backend load rig (k6-equivalent when k6 is not installed).

Spawns uvicorn against a temporary SQLite database, seeds 100k evidence rows,
then measures cache-hit /checks and evidence GET latency through real HTTP.
Usage: python infra/load/load_rig.py --out docs/w15-load-report.json
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import httpx
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import create_async_engine

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.db.base import Base  # noqa: E402
from app.db.models import EvidenceItem  # noqa: E402

CHECK_N = 500
CHECK_CONCURRENCY = 10
CHECK_TARGET_P95_MS = 250.0
EVIDENCE_N = 1000
EVIDENCE_CONCURRENCY = 50
EVIDENCE_TARGET_P95_MS = 200.0
EVIDENCE_ROWS = 100_000


def pct(values: list[float], q: float) -> float:
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round(q * len(ordered) + 0.5)) - 1))
    return round(ordered[index], 2)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


async def init_db(url: str) -> None:
    engine = create_async_engine(url)
    try:
        async with engine.begin() as connection:
            await connection.exec_driver_sql("PRAGMA journal_mode=WAL")
            await connection.run_sync(Base.metadata.create_all)
    finally:
        await engine.dispose()


async def seed_evidence(url: str, device_id: str, count: int) -> str:
    engine = create_async_engine(url)
    now = datetime.now(UTC)
    first_id = uuid4()
    owner = UUID(device_id)
    rows: list[dict[str, Any]] = []
    for index in range(count):
        rows.append(
            {
                "id": first_id if index == 0 else uuid4(),
                "device_id": owner,
                "media_type": "text/plain",
                "original_filename": f"seed-{index}.txt",
                "size_bytes": 64,
                "sha256": f"{index:064x}",
                "status": "quarantined",
                "analysis": None,
                "storage_name": f"seed-{index}.bin",
                "created_at": now,
                "analyzed_at": None,
            }
        )
    try:
        async with engine.begin() as connection:
            for start in range(0, count, 5000):
                await connection.execute(insert(EvidenceItem), rows[start : start + 5000])
    finally:
        await engine.dispose()
    return first_id


def server_env(url: str, evidence_dir: str, port: int) -> dict[str, str]:
    env = dict(os.environ)
    env.update(
        {
            "SCAMSTOP_ENVIRONMENT": "test",
            "SCAMSTOP_DATABASE_URL": url,
            "SCAMSTOP_EVIDENCE_DIR": evidence_dir,
            "SCAMSTOP_LOG_LEVEL": "ERROR",
            "SCAMSTOP_JWT_SECRET": secrets.token_urlsafe(48),
            "SCAMSTOP_HMAC_KEYS": json.dumps({"v1": base64.b64encode(bytes(range(32))).decode()}),
            "SCAMSTOP_REVIEWER_KEYS": json.dumps({"load-rig": secrets.token_urlsafe(32)}),
            "SCAMSTOP_AUTH_RATE_LIMIT": "100000",
            "SCAMSTOP_AUTH_RATE_WINDOW_SECONDS": "60",
        }
    )
    return env


async def _timed(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    method: str,
    path: str,
    **kwargs: Any,
) -> tuple[float, int]:
    async with sem:
        started = time.perf_counter()
        response = await client.request(method, path, **kwargs)
        return round((time.perf_counter() - started) * 1000, 3), response.status_code


async def measure(base_url: str) -> dict[str, Any]:
    limits = httpx.Limits(max_connections=200, max_keepalive_connections=100)
    async with httpx.AsyncClient(
        base_url=base_url,
        timeout=httpx.Timeout(30.0),
        limits=limits,
        trust_env=False,
    ) as client:
        registered = await client.post(
            "/api/v1/devices/register", json={"platform": "test", "app_version": "load-rig"}
        )
        registered.raise_for_status()
        device_id = registered.json()["device_id"]
        headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
        evidence_id = await seed_evidence(os.environ["LOAD_RIG_DB_URL"], device_id, EVIDENCE_ROWS)
        evidence_path = f"/api/v1/evidence/{evidence_id}"
        body = {"kind": "message", "text": "Share OTP now, your bank account is blocked"}
        for _ in range(20):
            warm = await client.post("/api/v1/checks", headers=headers, json=body)
            warm.raise_for_status()
        scenarios = []
        for name, method, path, count, concurrency, target, kwargs in (
            (
                "check_cache_hit",
                "POST",
                "/api/v1/checks",
                CHECK_N,
                CHECK_CONCURRENCY,
                CHECK_TARGET_P95_MS,
                {"headers": headers, "json": body},
            ),
            (
                "evidence_query_n100k",
                "GET",
                evidence_path,
                EVIDENCE_N,
                EVIDENCE_CONCURRENCY,
                EVIDENCE_TARGET_P95_MS,
                {"headers": headers},
            ),
        ):
            sem = asyncio.Semaphore(concurrency)
            started = time.perf_counter()
            results = await asyncio.gather(
                *(_timed(client, sem, method, path, **kwargs) for _ in range(count))
            )
            wall_ms = round((time.perf_counter() - started) * 1000, 2)
            latencies = [ms for ms, _ in results]
            errors = sum(1 for _, status in results if status not in {200, 201})
            p95 = pct(latencies, 0.95)
            scenarios.append(
                {
                    "name": name,
                    "n": count,
                    "concurrency": concurrency,
                    "p50_ms": pct(latencies, 0.50),
                    "p95_ms": p95,
                    "p99_ms": pct(latencies, 0.99),
                    "max_ms": round(max(latencies), 2),
                    "errors": errors,
                    "wall_ms": wall_ms,
                    "target_p95_ms": target,
                    "pass": p95 <= target and errors == 0,
                }
            )
    return {"scenarios": scenarios}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "w15-load-report.json")
    args = parser.parse_args()
    workdir = Path(tempfile.mkdtemp(prefix="scamstop-load-"))
    db_url = f"sqlite+aiosqlite:///{(workdir / 'load.db').as_posix()}"
    port = free_port()
    asyncio.run(init_db(db_url))
    env = server_env(db_url, str(workdir / "evidence"), port)
    os.environ["LOAD_RIG_DB_URL"] = db_url
    process = subprocess.Popen(  # noqa: S603 - fixed interpreter/args, local rig only
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "error",
            "--workers",
            "4",
        ],
        cwd=str(BACKEND),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    base_url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 30
        healthy = False
        while time.time() < deadline:
            if process.poll() is not None:
                raise RuntimeError("uvicorn exited early")
            try:
                probe = httpx.get(f"{base_url}/healthz", timeout=1.0, trust_env=False)
                if probe.status_code == 200:
                    healthy = True
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.25)
        if not healthy:
            raise RuntimeError("uvicorn did not become healthy")
        started = time.perf_counter()
        result = asyncio.run(measure(base_url))
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
    scenarios = result["scenarios"]
    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "harness": "infra/load/load_rig.py (real HTTP, uvicorn, SQLite WAL; k6 script in infra/k6)",
        "dataset": {"evidence_rows": EVIDENCE_ROWS},
        "scenarios": scenarios,
        "gate_pass": all(item["pass"] for item in scenarios),
        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["gate_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
