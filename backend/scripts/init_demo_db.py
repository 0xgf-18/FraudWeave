"""Create the SQLite demo schema (tables only; seed intel loads at app startup)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.models import AuditEvent  # noqa: F401,E402


async def create_schema(url: str) -> int:
    engine = create_async_engine(url)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
    finally:
        await engine.dispose()
    return len(Base.metadata.sorted_tables)


def main() -> int:
    settings = get_settings()
    if not settings.database_url.startswith("sqlite"):
        print("Refusing to create_all on a non-SQLite database; use alembic upgrade head.")
        return 2
    tables = asyncio.run(create_schema(settings.database_url))
    print(f"schema ready: {tables} tables at {settings.database_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
