from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.readiness import CheckResult
from app.db.base import Base
from app.main import create_app

TEST_JWT_SECRET = "test-secret-that-is-long-enough-for-hs256-signing"  # noqa: S105


class FakeProbe:
    def __init__(self, ok: bool = True) -> None:
        self.ok = ok

    async def check(self) -> list[CheckResult]:
        return [
            CheckResult("postgres", self.ok, "reachable" if self.ok else "unavailable"),
            CheckResult("redis", self.ok, "reachable" if self.ok else "unavailable"),
        ]


def make_client(tmp_path: Path, *, ok: bool = True, **overrides: object) -> TestClient:
    db_path = tmp_path / f"test-{id(overrides)}.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", poolclass=NullPool)

    async def init() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    asyncio.run(init())
    values: dict[str, object] = {
        "environment": "test",
        "jwt_secret": TEST_JWT_SECRET,
        "auth_rate_limit": 1000,
        "evidence_dir": str(tmp_path / "evidence"),
    }
    values.update(overrides)
    settings = Settings(**values)  # type: ignore[arg-type]
    app = create_app(settings, probe=FakeProbe(ok), engine=engine)
    return TestClient(app)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with make_client(tmp_path) as test_client:
        yield test_client


@pytest.fixture
def degraded_client(tmp_path: Path) -> Iterator[TestClient]:
    with make_client(tmp_path, ok=False) as test_client:
        yield test_client
