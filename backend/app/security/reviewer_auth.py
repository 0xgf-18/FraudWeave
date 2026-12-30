"""Reviewer credential verification for the Security Center dashboard."""

from __future__ import annotations

import hmac
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass

_REVIEWER_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")
_MIN_SECRET_CHARS = 24


@dataclass(frozen=True)
class ReviewerContext:
    reviewer_id: str


class ReviewerAuthenticator:
    """Constant-time comparison against a reviewer-id -> secret map."""

    def __init__(self, keys: Mapping[str, str]) -> None:
        if not keys:
            raise ValueError("reviewer key map is empty")
        for reviewer_id, secret in keys.items():
            if not _REVIEWER_ID_RE.fullmatch(reviewer_id):
                raise ValueError(f"invalid reviewer id: {reviewer_id!r}")
            if len(secret) < _MIN_SECRET_CHARS:
                raise ValueError("reviewer secret must be >= 24 characters")
        self._keys = dict(keys)

    @classmethod
    def from_json(cls, raw: str) -> ReviewerAuthenticator:
        if not raw:
            raise ValueError("SCAMSTOP_REVIEWER_KEYS is not configured")
        decoded = json.loads(raw)
        if not isinstance(decoded, dict):
            raise ValueError("SCAMSTOP_REVIEWER_KEYS must be a JSON object")
        return cls({str(k): str(v) for k, v in decoded.items()})

    def authenticate(self, presented: str | None) -> ReviewerContext | None:
        if not presented:
            return None
        candidate = presented.encode("utf-8")
        matched: str | None = None
        # Compare against every entry so timing does not reveal which id matched.
        for reviewer_id, secret in self._keys.items():
            if hmac.compare_digest(candidate, secret.encode("utf-8")):
                matched = reviewer_id
        return ReviewerContext(reviewer_id=matched) if matched else None
