"""Readiness probes for dependencies; liveness stays separate."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    detail: str


class ReadinessProbe(Protocol):
    async def check(self) -> list[CheckResult]: ...


class DependencyProbe:
    """Pings PostgreSQL and Redis. Used only by /readyz, never by /healthz."""

    def __init__(self, engine: AsyncEngine, redis: Redis) -> None:
        self._engine = engine
        self._redis = redis

    async def check(self) -> list[CheckResult]:
        results: list[CheckResult] = []
        try:
            async with self._engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
            results.append(CheckResult("postgres", True, "reachable"))
        except Exception as exc:  # noqa: BLE001 - probe must report, not crash
            results.append(CheckResult("postgres", False, type(exc).__name__))
        try:
            pong = await self._redis.ping()
            results.append(CheckResult("redis", bool(pong), "reachable" if pong else "no pong"))
        except Exception as exc:  # noqa: BLE001
            results.append(CheckResult("redis", False, type(exc).__name__))
        return results
