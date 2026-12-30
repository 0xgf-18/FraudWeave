"""Pseudonymous blocklist built from seed indicators via domain-separated HMAC."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.security.identifiers import HmacIdentifierService, IdentifierKind


@dataclass(frozen=True)
class Indicator:
    token: str
    kind: IdentifierKind
    category: str
    weight: int


class BlocklistStore:
    def __init__(
        self,
        *,
        version: str,
        previous_version: str,
        entries: dict[str, Indicator],
        added_since_previous: list[Indicator],
        removed_since_previous: list[Indicator],
    ) -> None:
        self.version = version
        self.previous_version = previous_version
        self._entries = entries
        self._added = added_since_previous
        self._removed = removed_since_previous

    @classmethod
    def from_seed(cls, path: Path, identifiers: HmacIdentifierService) -> BlocklistStore:
        raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        entries: dict[str, Indicator] = {}
        added: list[Indicator] = []
        for item in raw.get("indicators", []):
            kind = IdentifierKind(item["kind"])
            token = identifiers.identifier(kind, item["value"])
            indicator = Indicator(
                token=token, kind=kind, category=str(item["category"]), weight=int(item["weight"])
            )
            entries[token] = indicator
            added.append(indicator)
        removed: list[Indicator] = []
        for item in raw.get("removed_raw", []):
            kind = IdentifierKind(item["kind"])
            removed.append(
                Indicator(
                    token=identifiers.identifier(kind, item["value"]),
                    kind=kind,
                    category="removed",
                    weight=0,
                )
            )
        return cls(
            version=str(raw["version"]),
            previous_version=str(raw["previous_version"]),
            entries=entries,
            added_since_previous=added,
            removed_since_previous=removed,
        )

    def lookup(
        self, kind: IdentifierKind, value: str, ids: HmacIdentifierService
    ) -> Indicator | None:
        token = ids.identifier(kind, value)
        return self._entries.get(token)

    def delta(self, since: str | None) -> dict[str, Any]:
        if since == self.version:
            added: list[Indicator] = []
            removed: list[Indicator] = []
            full = False
        elif since == self.previous_version:
            added, removed, full = self._added, self._removed, False
        else:
            added = list(self._entries.values())
            removed = []
            full = True
        return {
            "version": self.version,
            "since": since,
            "full": full,
            "added": [
                {
                    "kind": i.kind.value,
                    "token": i.token,
                    "category": i.category,
                    "weight": i.weight,
                }
                for i in added
            ],
            "removed": [{"kind": i.kind.value, "token": i.token} for i in removed],
        }
