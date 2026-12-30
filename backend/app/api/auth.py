"""Device registration, refresh rotation, revocation, and identity check."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import auth_rate_limit, get_auth_service, get_current_device
from app.core.errors import AppError
from app.services.auth import AuthContext, AuthError, AuthService

router = APIRouter(tags=["auth"])


class DeviceRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: Literal["android", "ios", "web", "test"]
    app_version: str | None = Field(default=None, min_length=1, max_length=32)


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: str = Field(min_length=20, max_length=256)


class TokenResponse(BaseModel):
    device_id: str
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth token type, not a secret
    expires_in: int
    refresh_token: str
    refresh_expires_in: int


class RevokeResponse(BaseModel):
    revoked_sessions: int


class MeResponse(BaseModel):
    device_id: str
    session_id: str


@router.post(
    "/devices/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(auth_rate_limit)],
)
async def register_device(
    body: DeviceRegisterRequest, service: AuthService = Depends(get_auth_service)
) -> TokenResponse:
    pair = await service.register(body.platform, body.app_version)
    return TokenResponse(**pair.__dict__)


@router.post("/auth/refresh", response_model=TokenResponse)
async def refresh_tokens(
    body: RefreshRequest,
    _: None = Depends(auth_rate_limit),
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    try:
        pair = await service.refresh(body.refresh_token)
    except AuthError as exc:
        raise AppError(exc.code, exc.message, exc.status_code) from exc
    return TokenResponse(**pair.__dict__)


@router.post("/auth/revoke", response_model=RevokeResponse)
async def revoke_device(
    ctx: AuthContext = Depends(get_current_device),
    service: AuthService = Depends(get_auth_service),
) -> RevokeResponse:
    count = await service.revoke_device(ctx.device_id)
    return RevokeResponse(revoked_sessions=count)


@router.get("/devices/me", response_model=MeResponse)
async def device_identity(ctx: AuthContext = Depends(get_current_device)) -> MeResponse:
    return MeResponse(device_id=str(ctx.device_id), session_id=str(ctx.session_id))
