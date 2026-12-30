"""API v1 router; mounted under settings.api_v1_prefix."""

from fastapi import APIRouter

from app.api import auth, checks

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(checks.router)
