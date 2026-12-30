from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.readiness import CheckResult
from app.main import create_app


class FakeProbe:
    def __init__(self, ok: bool = True) -> None:
        self.ok = ok

    async def check(self) -> list[CheckResult]:
        return [
            CheckResult("postgres", self.ok, "reachable" if self.ok else "unavailable"),
            CheckResult("redis", self.ok, "reachable" if self.ok else "unavailable"),
        ]


@pytest.fixture
def client() -> Iterator[TestClient]:
    app = create_app(Settings(environment="test"), probe=FakeProbe(ok=True))
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def degraded_client() -> Iterator[TestClient]:
    app = create_app(Settings(environment="test"), probe=FakeProbe(ok=False))
    with TestClient(app) as test_client:
        yield test_client
