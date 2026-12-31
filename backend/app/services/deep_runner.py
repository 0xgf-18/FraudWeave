"""DB-backed async job runner; invokes isolated per-job analyzer subprocesses.

Usage: python -m app.services.deep_runner --once [--interval 2.0]
The orchestrator process holds DB credentials; the link analyzer subprocess
receives only the target URL over stdin with a minimal env.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.services.deep_jobs import run_queued_jobs


async def run_once(settings: Settings, *, limit: int = 10) -> list[dict[str, Any]]:
    engine = create_async_engine(settings.database_url)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            jobs = await run_queued_jobs(session, settings, limit=limit)
            return [
                {"id": str(job.id), "status": job.status, "error_code": job.error_code}
                for job in jobs
            ]
    finally:
        await engine.dispose()


async def _main(once: bool, interval: float) -> None:
    settings = get_settings()
    while True:
        summary = await run_once(settings)
        print(json.dumps({"processed": summary}), flush=True)
        if once:
            return
        await asyncio.sleep(interval)


def main() -> int:
    parser = argparse.ArgumentParser(description="FraudWeave deep-analysis job runner")
    parser.add_argument("--once", action="store_true", help="drain currently queued jobs and exit")
    parser.add_argument("--interval", type=float, default=2.0)
    args = parser.parse_args()
    asyncio.run(_main(args.once, max(0.2, args.interval)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
