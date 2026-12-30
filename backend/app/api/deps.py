"""Shared API dependencies: auth, rate limiting, device context."""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.services.auth import AuthContext, AuthError, AuthService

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


async def auth_rate_limit(request: Request) -> None:
    settings = get_app_settings(request)
    limiter = request.app.state.auth_rate_limiter
    client = request.client.host if request.client else "unknown"
    allowed, retry_after = await limiter.check(
        f"auth:{client}", settings.auth_rate_limit, settings.auth_rate_window_seconds
    )
    if not allowed:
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
        raise AppError("missing_token", "Bearer access token required", 401)
    service = get_auth_service(request)
    try:
        return await service.authenticate(credentials.credentials)
    except AuthError as exc:
        raise AppError(exc.code, exc.message, exc.status_code) from exc
