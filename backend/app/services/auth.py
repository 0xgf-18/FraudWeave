"""Device registration, refresh-token rotation, and revocation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Device, DeviceSession
from app.security.tokens import TokenService, hash_refresh_token


class AuthError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 401) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class AuthContext:
    device_id: UUID
    session_id: UUID


@dataclass(frozen=True)
class TokenPair:
    device_id: str
    access_token: str
    expires_in: int
    refresh_token: str
    refresh_expires_in: int
    token_type: str = "bearer"  # noqa: S105 - OAuth token type, not a secret


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


class AuthService:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession], tokens: TokenService):
        self._sessions = session_factory
        self._tokens = tokens

    async def _issue(self, db: AsyncSession, device_id: UUID) -> TokenPair:
        raw, token_hash = self._tokens.new_refresh_token()
        session = DeviceSession(
            id=uuid4(),
            device_id=device_id,
            refresh_token_hash=token_hash,
            expires_at=self._tokens.refresh_expiry(),
        )
        db.add(session)
        await db.flush()
        access = self._tokens.issue_access(device_id, session.id)
        return TokenPair(
            device_id=str(device_id),
            access_token=access,
            expires_in=self._tokens.access_ttl_seconds,
            refresh_token=raw,
            refresh_expires_in=self._tokens.refresh_ttl_seconds,
        )

    async def register(self, platform: str, app_version: str | None) -> TokenPair:
        async with self._sessions() as db, db.begin():
            device = Device(id=uuid4(), platform=platform, app_version=app_version)
            db.add(device)
            await db.flush()
            return await self._issue(db, device.id)

    async def _revoke_all(self, db: AsyncSession, device_id: UUID, now: datetime) -> None:
        await db.execute(
            update(DeviceSession)
            .where(DeviceSession.device_id == device_id, DeviceSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )

    async def refresh(self, raw_refresh: str) -> TokenPair:
        if not raw_refresh:
            raise AuthError("invalid_refresh_token", "Refresh token is required")
        now = datetime.now(UTC)
        async with self._sessions() as db:
            row = await db.scalar(
                select(DeviceSession)
                .where(DeviceSession.refresh_token_hash == hash_refresh_token(raw_refresh))
                .with_for_update()
            )
            if row is None:
                raise AuthError("invalid_refresh_token", "Refresh token is invalid")
            if row.revoked_at is not None or row.rotated_at is not None:
                # Reuse of an already-rotated/revoked token: kill the family, then commit.
                await self._revoke_all(db, row.device_id, now)
                await db.commit()
                raise AuthError("refresh_token_reused", "Session family revoked")
            if _aware(row.expires_at) <= now:
                raise AuthError("refresh_token_expired", "Refresh token expired")
            device = await db.get(Device, row.device_id)
            if device is None or device.revoked_at is not None:
                raise AuthError("device_revoked", "Device is revoked")
            row.revoked_at = now
            row.rotated_at = now
            pair = await self._issue(db, row.device_id)
            await db.commit()
            return pair

    async def authenticate(self, access_token: str) -> AuthContext:
        try:
            claims = self._tokens.decode_access(access_token)
        except ValueError as exc:
            raise AuthError("invalid_token", "Access token is invalid or expired") from exc
        now = datetime.now(UTC)
        async with self._sessions() as db:
            session = await db.get(DeviceSession, claims.session_id)
            if (
                session is None
                or session.device_id != claims.device_id
                or session.revoked_at is not None
                or _aware(session.expires_at) <= now
            ):
                raise AuthError("session_revoked", "Session is no longer active")
            device = await db.get(Device, claims.device_id)
            if device is None or device.revoked_at is not None:
                raise AuthError("device_revoked", "Device is revoked")
        return AuthContext(device_id=claims.device_id, session_id=claims.session_id)

    async def revoke_device(self, device_id: UUID) -> int:
        now = datetime.now(UTC)
        async with self._sessions() as db, db.begin():
            result = await db.execute(
                update(DeviceSession)
                .where(DeviceSession.device_id == device_id, DeviceSession.revoked_at.is_(None))
                .values(revoked_at=now)
                .returning(DeviceSession.id)
            )
            return len(result.scalars().all())
