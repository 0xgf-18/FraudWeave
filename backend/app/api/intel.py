"""Pseudonymous blocklist delta feed for authorized devices."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel

from app.api.deps import get_current_device

router = APIRouter(prefix="/intel", tags=["intel"])


class AddedIndicator(BaseModel):
    kind: str
    token: str
    category: str
    weight: int


class RemovedIndicator(BaseModel):
    kind: str
    token: str


class BlocklistDelta(BaseModel):
    version: str
    since: str | None
    full: bool
    added: list[AddedIndicator]
    removed: list[RemovedIndicator]


@router.get("/blocklist/delta", response_model=BlocklistDelta)
async def blocklist_delta(
    request: Request,
    since: str | None = Query(default=None, max_length=64),
    _: object = Depends(get_current_device),
) -> dict[str, Any]:
    delta: dict[str, Any] = request.app.state.blocklist.delta(since)
    return delta
