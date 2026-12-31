"""API v1 router; mounted under settings.api_v1_prefix."""

from fastapi import APIRouter

from app.api import analyses, auth, checks, ecg, evidence, intel, security

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(checks.router)
api_router.include_router(intel.router)
api_router.include_router(evidence.router)
api_router.include_router(evidence.audit_router)
api_router.include_router(analyses.router)
api_router.include_router(security.router)
api_router.include_router(ecg.router)
api_router.include_router(ecg.review_router)
