"""Reviewer credential verification for the Security Center dashboard."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import re
import struct
import time
from collections.abc import Mapping
from dataclasses import dataclass

_REVIEWER_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")
_MIN_SECRET_CHARS = 24
_TOTP_STEP = 30
_TOTP_DIGITS = 6
_TOTP_WINDOW = 1


@dataclass(frozen=True)
class ReviewerContext:
    reviewer_id: str


def totp_code(secret: bytes, counter: int) -> str:
    digest = hmac.new(secret, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 10**_TOTP_DIGITS:0{_TOTP_DIGITS}d}"


def verify_totp(secret: bytes, code: str | None, now: float | None = None) -> bool:
    if not code or not re.fullmatch(r"\d{6}", code.strip()):
        return False
    counter = int((now if now is not None else time.time()) // _TOTP_STEP)
    candidate = code.strip().encode("ascii")
    matched = False
    for drift in range(-_TOTP_WINDOW, _TOTP_WINDOW + 1):
        if hmac.compare_digest(candidate, totp_code(secret, counter + drift).encode("ascii")):
            matched = True
    return matched


def _decode_totp_secrets(raw: str) -> dict[str, bytes]:
    if not raw:
        return {}
    decoded = json.loads(raw)
    if not isinstance(decoded, dict):
        raise ValueError("SCAMSTOP_REVIEWER_TOTP_SECRETS must be a JSON object")
    result: dict[str, bytes] = {}
    for reviewer_id, encoded in decoded.items():
        if not _REVIEWER_ID_RE.fullmatch(str(reviewer_id)):
            raise ValueError(f"invalid reviewer id in TOTP map: {reviewer_id!r}")
        try:
            secret = base64.b64decode(str(encoded), validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("TOTP secret must be valid base64") from exc
        if len(secret) < 20:
            raise ValueError("TOTP secret must decode to >= 20 bytes")
        result[str(reviewer_id)] = secret
    return result


class ReviewerAuthenticator:
    """Constant-time reviewer key check with optional RFC 6238 TOTP MFA."""

    def __init__(
        self,
        keys: Mapping[str, str],
        totp_secrets: Mapping[str, bytes] | None = None,
        require_totp: bool = False,
    ) -> None:
        if not keys:
            raise ValueError("reviewer key map is empty")
        for reviewer_id, secret in keys.items():
            if not _REVIEWER_ID_RE.fullmatch(reviewer_id):
                raise ValueError(f"invalid reviewer id: {reviewer_id!r}")
            if len(secret) < _MIN_SECRET_CHARS:
                raise ValueError("reviewer secret must be >= 24 characters")
        self._keys = dict(keys)
        self._totp = dict(totp_secrets or {})
        unknown = set(self._totp) - set(self._keys)
        if unknown:
            raise ValueError(f"TOTP secret for unknown reviewer: {sorted(unknown)}")
        self._require_totp = require_totp or bool(self._totp)
        if self._require_totp and set(self._totp) != set(self._keys):
            raise ValueError("TOTP secrets must cover every configured reviewer")

    @classmethod
    def from_json(
        cls, raw: str, totp_raw: str = "", require_totp: bool = False
    ) -> ReviewerAuthenticator:
        if not raw:
            raise ValueError("SCAMSTOP_REVIEWER_KEYS is not configured")
        decoded = json.loads(raw)
        if not isinstance(decoded, dict):
            raise ValueError("SCAMSTOP_REVIEWER_KEYS must be a JSON object")
        return cls(
            {str(k): str(v) for k, v in decoded.items()},
            _decode_totp_secrets(totp_raw),
            require_totp=require_totp,
        )

    @property
    def requires_totp(self) -> bool:
        return self._require_totp

    def authenticate(
        self,
        presented: str | None,
        totp: str | None = None,
        now: float | None = None,
    ) -> ReviewerContext | None:
        if not presented:
            return None
        candidate = presented.encode("utf-8")
        matched: str | None = None
        # Compare against every entry so timing does not reveal which id matched.
        for reviewer_id, secret in self._keys.items():
            if hmac.compare_digest(candidate, secret.encode("utf-8")):
                matched = reviewer_id
        if not matched:
            return None
        if self._require_totp:
            totp_secret = self._totp.get(matched)
            if totp_secret is None or not verify_totp(totp_secret, totp, now):
                return None
        return ReviewerContext(reviewer_id=matched)
