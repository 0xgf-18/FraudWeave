"""Short-lived access JWTs and opaque, hashed refresh tokens."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt

_ALGORITHM = "HS256"


@dataclass(frozen=True)
class AccessClaims:
    device_id: UUID
    session_id: UUID
    jti: str
    expires_at: datetime


class TokenService:
    def __init__(
        self, secret: str, *, access_ttl_seconds: int = 900, refresh_ttl_seconds: int = 2_592_000
    ) -> None:
        if len(secret.encode()) < 32:
            raise ValueError("JWT secret must be at least 32 bytes")
        self._secret = secret
        self.access_ttl_seconds = access_ttl_seconds
        self.refresh_ttl_seconds = refresh_ttl_seconds

    def issue_access(self, device_id: UUID, session_id: UUID, now: datetime | None = None) -> str:
        issued = now or datetime.now(UTC)
        payload = {
            "iss": "scamstop",
            "aud": "scamstop-api",
            "typ": "access",
            "sub": str(device_id),
            "sid": str(session_id),
            "jti": str(uuid4()),
            "iat": int(issued.timestamp()),
            "exp": int((issued + timedelta(seconds=self.access_ttl_seconds)).timestamp()),
        }
        return jwt.encode(payload, self._secret, algorithm=_ALGORITHM)

    def decode_access(self, token: str) -> AccessClaims:
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[_ALGORITHM],
                audience="scamstop-api",
                issuer="scamstop",
                options={"require": ["exp", "iat", "sub", "sid", "jti", "typ"]},
            )
            if payload.get("typ") != "access":
                raise jwt.InvalidTokenError("wrong token type")
            return AccessClaims(
                device_id=UUID(str(payload["sub"])),
                session_id=UUID(str(payload["sid"])),
                jti=str(payload["jti"]),
                expires_at=datetime.fromtimestamp(int(payload["exp"]), UTC),
            )
        except (jwt.PyJWTError, ValueError, KeyError) as exc:
            raise ValueError("invalid access token") from exc

    @staticmethod
    def new_refresh_token() -> tuple[str, str]:
        raw = secrets.token_urlsafe(48)
        return raw, hash_refresh_token(raw)

    def refresh_expiry(self, now: datetime | None = None) -> datetime:
        return (now or datetime.now(UTC)) + timedelta(seconds=self.refresh_ttl_seconds)


def hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def refresh_matches(raw: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_refresh_token(raw), expected_hash)
