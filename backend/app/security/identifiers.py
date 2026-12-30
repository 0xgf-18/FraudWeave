"""Versioned, domain-separated HMAC identifiers for fraud indicators.

Outputs are pseudonymous lookup keys, never reversible identities.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

_DOMAIN = b"scamstop:identifier:v1"
_VERSION_RE = re.compile(r"^[a-z0-9_]{1,16}$")
_KEY_BYTES_MIN = 32


class IdentifierKind(StrEnum):
    PHONE = "phone"
    WALLET = "wallet"
    IBAN = "iban"
    DOMAIN = "domain"
    APK_HASH = "apk_hash"


def _normalize(kind: IdentifierKind, value: str) -> str:
    cleaned = value.strip().lower()
    if kind in {IdentifierKind.PHONE, IdentifierKind.WALLET, IdentifierKind.IBAN}:
        cleaned = re.sub(r"[\s\-()]", "", cleaned)
        if kind is IdentifierKind.IBAN:
            cleaned = cleaned.replace(" ", "")
    if kind is IdentifierKind.DOMAIN:
        cleaned = cleaned.rstrip(".").removeprefix("www.")
    if not cleaned or len(cleaned) > 256:
        raise ValueError("identifier value must be 1..256 characters")
    return cleaned


@dataclass(frozen=True)
class HmacKeyring:
    keys: Mapping[str, bytes]
    active_version: str

    def __post_init__(self) -> None:
        if not self.keys:
            raise ValueError("keyring requires at least one key")
        if self.active_version not in self.keys:
            raise ValueError("active_version is missing from keys")
        for version, key in self.keys.items():
            if not _VERSION_RE.fullmatch(version):
                raise ValueError(f"invalid key version: {version!r}")
            if len(key) < _KEY_BYTES_MIN:
                raise ValueError(f"HMAC key {version!r} must be >= 32 bytes")

    @classmethod
    def from_json(cls, raw: str, active_version: str) -> HmacKeyring:
        if not raw:
            raise ValueError("SCAMSTOP_HMAC_KEYS is not configured")
        decoded = json.loads(raw)
        if not isinstance(decoded, dict):
            raise ValueError("SCAMSTOP_HMAC_KEYS must be a JSON object")
        keys = {
            str(version): base64.b64decode(str(secret), validate=True)
            for version, secret in decoded.items()
        }
        return cls(keys=keys, active_version=active_version)


class HmacIdentifierService:
    """Stable pseudonym per (kind, purpose, raw value) under the active key."""

    def __init__(self, keyring: HmacKeyring, purpose: str = "graph") -> None:
        if not _VERSION_RE.fullmatch(purpose):
            raise ValueError("purpose must be a short lowercase token")
        self._keyring = keyring
        self._purpose = purpose

    def identifier(self, kind: IdentifierKind, value: str) -> str:
        normalized = _normalize(kind, value)
        key = self._keyring.keys[self._keyring.active_version]
        message = b"\x00".join(
            [
                _DOMAIN,
                kind.value.encode(),
                self._purpose.encode(),
                normalized.encode(),
            ]
        )
        digest = hmac.new(key, message, hashlib.sha256).digest()
        token = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        return f"{kind.value}:{self._keyring.active_version}:{token}"

    def subject(self, value: str) -> str:
        """Pseudonymous subject key for security telemetry (IP, token fingerprint)."""
        cleaned = value.strip().lower()
        if not cleaned or len(cleaned) > 256:
            raise ValueError("subject value must be 1..256 characters")
        key = self._keyring.keys[self._keyring.active_version]
        message = b"\x00".join(
            [_DOMAIN, b"security_subject", self._purpose.encode(), cleaned.encode()]
        )
        digest = hmac.new(key, message, hashlib.sha256).digest()
        token = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        return f"subject:{self._keyring.active_version}:{token}"
