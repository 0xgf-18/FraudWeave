"""Bounded TTL cache for content-addressed fast-path decisions."""

from __future__ import annotations

import time
from dataclasses import dataclass

from app.domain.decisions import DecisionRecord

_MAX_ENTRIES = 2048


@dataclass
class _Entry:
    record: DecisionRecord
    expires_at: float


class InMemoryDecisionCache:
    def __init__(self, ttl_seconds: int = 300, max_entries: int = _MAX_ENTRIES) -> None:
        self._ttl = ttl_seconds
        self._max = max_entries
        self._data: dict[str, _Entry] = {}

    def get(self, key: str) -> DecisionRecord | None:
        entry = self._data.get(key)
        if entry is None:
            return None
        if entry.expires_at <= time.monotonic():
            self._data.pop(key, None)
            return None
        return entry.record.model_copy(deep=True)

    def set(self, key: str, record: DecisionRecord) -> None:
        if len(self._data) >= self._max:
            now = time.monotonic()
            expired = [k for k, v in self._data.items() if v.expires_at <= now]
            for k in expired:
                self._data.pop(k, None)
            if len(self._data) >= self._max:
                self._data.pop(next(iter(self._data)))
        self._data[key] = _Entry(
            record=record.model_copy(deep=True), expires_at=time.monotonic() + self._ttl
        )

    def clear(self) -> None:
        self._data.clear()
