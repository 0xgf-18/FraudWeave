"""Modular domain-reputation adapters (offline-only; no network I/O here)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Protocol

from app.domain.decisions import Finding, ReasonCode


@dataclass(frozen=True)
class ReputationVerdict:
    provider: str
    listed: bool | None
    reason: str = ""
    provenance: str = "adapter"


class DomainReputationAdapter(Protocol):
    name: str

    def lookup(self, host: str) -> ReputationVerdict | None: ...


class DictReputationAdapter:
    """Deterministic in-memory adapter for feeds/fixtures (suffix match)."""

    name = "dict"

    def __init__(self, records: dict[str, ReputationVerdict] | None = None) -> None:
        self._records = {k.lower().rstrip("."): v for k, v in (records or {}).items()}

    def lookup(self, host: str) -> ReputationVerdict | None:
        key = host.lower().rstrip(".")
        labels = key.split(".")
        for i in range(len(labels) - 1):
            verdict = self._records.get(".".join(labels[i:]))
            if verdict is not None:
                return verdict
        return None


class CachedReputationAdapter:
    name = "cached"

    def __init__(
        self, inner: DomainReputationAdapter, ttl_seconds: float = 600.0, clock=time.monotonic
    ) -> None:
        self._inner = inner
        self._ttl = ttl_seconds
        self._clock = clock
        self._cache: dict[str, tuple[float, ReputationVerdict | None]] = {}
        self.name = f"cached:{getattr(inner, 'name', 'adapter')}"

    def lookup(self, host: str) -> ReputationVerdict | None:
        key = host.lower().rstrip(".")
        now = self._clock()
        cached = self._cache.get(key)
        if cached is not None and cached[0] > now:
            return cached[1]
        verdict = self._inner.lookup(key)
        self._cache[key] = (now + self._ttl, verdict)
        return verdict


def apply_reputation(
    host: str, adapter: DomainReputationAdapter | None
) -> tuple[int, Finding | None, str | None]:
    if adapter is None or not host:
        return 0, None, None
    verdict = adapter.lookup(host)
    if verdict is None or verdict.listed is not True:
        return 0, None, None
    detail = verdict.reason or "listed by reputation provider"
    finding = Finding(
        code=ReasonCode.DOMAIN_REPUTATION_MATCH,
        layer="domain_reputation",
        severity="suspicious",
        confidence=0.85,
        evidence_ref=f"reputation:{verdict.provider}:{host}",
        explanation=f"Domain listed by {verdict.provider}: {detail}",
        provenance=verdict.provenance,
        rule_version=getattr(adapter, "name", "adapter"),
    )
    return 30, finding, detail
