"""Shared API dependencies: device/reviewer auth, rate limiting, security context."""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.security.identifiers import HmacIdentifierService
from app.security.reviewer_auth import ReviewerAuthenticator, ReviewerContext
from app.services.auth import AuthContext, AuthError, AuthService
from app.services.security_center import (
    AUTH_FAILURE,
    RATE_LIMIT_HIT,
    emit_security_event,
)

_bearer = HTTPBearer(auto_error=False)


def get_auth_service(request: Request) -> AuthService:
    service: AuthService = request.app.state.auth_service
    return service


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    factory = request.app.state.session_factory
    async with factory() as session:
        yield session


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_security_identifiers(request: Request) -> HmacIdentifierService:
    identifiers: HmacIdentifierService = request.app.state.security_identifiers
    return identifiers


def client_subject(request: Request) -> str:
    client = request.client.host if request.client else "unknown"
    return get_security_identifiers(request).subject(client)


async def _emit_auth_failure(request: Request, *, code: str, source: str) -> None:
    await emit_security_event(
        request.app.state.session_factory,
        event_type=AUTH_FAILURE,
        severity="low",
        source=source,
        subject_hash=client_subject(request),
        payload={"code": code[:64]},
    )


async def auth_rate_limit(request: Request) -> None:
    settings = get_app_settings(request)
    limiter = request.app.state.auth_rate_limiter
    client = request.client.host if request.client else "unknown"
    allowed, retry_after = await limiter.check(
        f"auth:{client}", settings.auth_rate_limit, settings.auth_rate_window_seconds
    )
    if not allowed:
        await emit_security_event(
            request.app.state.session_factory,
            event_type=RATE_LIMIT_HIT,
            severity="low",
            source="api",
            subject_hash=client_subject(request),
            payload={},
        )
        raise AppError(
            "rate_limited",
            "Too many authentication attempts",
            429,
            {"retry_after_seconds": retry_after},
        )


async def get_current_device(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> AuthContext:
    if credentials is None or credentials.scheme.lower() != "bearer":
        if request.headers.get("X-Reviewer-Key"):
            raise AppError("forbidden_role", "Device credentials required", 403)
        raise AppError("missing_token", "Bearer access token required", 401)
    service = get_auth_service(request)
    try:
        return await service.authenticate(credentials.credentials)
    except AuthError as exc:
        await _emit_auth_failure(request, code=exc.code, source="api")
        raise AppError(exc.code, exc.message, exc.status_code) from exc


def get_reviewer_authenticator(request: Request) -> ReviewerAuthenticator:
    authenticator: ReviewerAuthenticator = request.app.state.reviewer_authenticator
    return authenticator


async def get_current_reviewer(
    request: Request,
    reviewer_key: str | None = Header(default=None, alias="X-Reviewer-Key"),
    reviewer_totp: str | None = Header(default=None, alias="X-Reviewer-TOTP"),
) -> ReviewerContext:
    if not reviewer_key:
        if request.headers.get("Authorization"):
            raise AppError("forbidden_role", "Reviewer credentials required", 403)
        raise AppError("missing_reviewer_key", "Reviewer key required", 401)
    context = get_reviewer_authenticator(request).authenticate(reviewer_key, reviewer_totp)
    if context is None:
        await _emit_auth_failure(request, code="invalid_reviewer_key", source="dashboard")
        raise AppError("invalid_reviewer_key", "Reviewer key or TOTP is invalid", 401)
    return context
