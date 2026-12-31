"""FastAPI application factory for FraudWeave."""

from __future__ import annotations

import json
import logging
import re
import secrets
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from starlette.middleware.base import BaseHTTPMiddleware

from app import __version__
from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging
from app.core.readiness import DependencyProbe, ReadinessProbe
from app.security.identifiers import HmacIdentifierService, HmacKeyring
from app.security.rate_limit import InMemoryRateLimiter
from app.security.reviewer_auth import ReviewerAuthenticator
from app.security.tokens import TokenService
from app.services.auth import AuthService
from app.services.blocklist import BlocklistStore
from app.services.decision_cache import InMemoryDecisionCache
from app.services.deep_analysis import run_isolated_link_worker
from app.services.evidence_signing import load_signer

logger = logging.getLogger("scamstop.request")
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        incoming = request.headers.get("X-Request-ID", "")
        request_id = incoming if _REQUEST_ID_RE.fullmatch(incoming) else uuid4().hex
        request.state.request_id = request_id
        started = time.perf_counter()
        response: Response
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.exception(
                "request_failed",
                extra={
                    "request_id": request_id,
                    "path": request.url.path,
                    "method": request.method,
                    "duration_ms": duration_ms,
                },
            )
            raise
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/dashboard"):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self'; "
                "connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
                "base-uri 'none'; form-action 'none'"
            )
            response.headers["Cache-Control"] = "no-store"
        logger.info(
            "request_completed",
            extra={
                "request_id": request_id,
                "path": request.url.path,
                "method": request.method,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response


def create_app(
    settings: Settings | None = None,
    probe: ReadinessProbe | None = None,
    engine: AsyncEngine | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    configure_logging(app_settings.log_level)
    jwt_secret = app_settings.jwt_secret
    if not jwt_secret:
        if app_settings.environment in {"staging", "production"}:
            raise RuntimeError("SCAMSTOP_JWT_SECRET is required outside dev/test")
        jwt_secret = secrets.token_urlsafe(48)
    db_engine = engine or create_async_engine(app_settings.database_url, pool_pre_ping=True)
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)
    auth_service = AuthService(
        session_factory,
        TokenService(
            jwt_secret,
            access_ttl_seconds=app_settings.access_ttl_seconds,
            refresh_ttl_seconds=app_settings.refresh_ttl_seconds,
        ),
    )
    if app_settings.hmac_keys:
        keyring = HmacKeyring.from_json(app_settings.hmac_keys, app_settings.hmac_active_version)
    elif app_settings.environment in {"staging", "production"}:
        raise RuntimeError("SCAMSTOP_HMAC_KEYS is required outside dev/test")
    else:
        keyring = HmacKeyring(
            keys={app_settings.hmac_active_version: secrets.token_bytes(32)},
            active_version=app_settings.hmac_active_version,
        )
    intel_identifiers = HmacIdentifierService(keyring, purpose="intel_blocklist")
    security_identifiers = HmacIdentifierService(keyring, purpose="security_subject")
    require_reviewer_totp = app_settings.environment in {"staging", "production"}
    if require_reviewer_totp and not app_settings.reviewer_totp_secrets:
        raise RuntimeError("SCAMSTOP_REVIEWER_TOTP_SECRETS is required outside dev/test")
    if app_settings.reviewer_keys:
        reviewer_authenticator = ReviewerAuthenticator.from_json(
            app_settings.reviewer_keys,
            app_settings.reviewer_totp_secrets,
            require_totp=require_reviewer_totp,
        )
    elif app_settings.environment in {"staging", "production"}:
        raise RuntimeError("SCAMSTOP_REVIEWER_KEYS is required outside dev/test")
    else:
        reviewer_authenticator = ReviewerAuthenticator({"dev-reviewer": secrets.token_urlsafe(24)})
    seed_path = Path(app_settings.blocklist_data_path)
    if seed_path.exists():
        blocklist = BlocklistStore.from_seed(seed_path, intel_identifiers)
    else:
        blocklist = BlocklistStore(
            version="empty",
            previous_version="empty",
            entries={},
            added_since_previous=[],
            removed_since_previous=[],
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        redis: Redis | None = None
        if app.state.probe is None:
            redis = Redis.from_url(app_settings.redis_url, decode_responses=True)
            app.state.probe = DependencyProbe(db_engine, redis)
        try:
            yield
        finally:
            if redis is not None:
                await redis.aclose()
            await db_engine.dispose()

    app = FastAPI(
        title=app_settings.app_name,
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if app_settings.environment != "production" else None,
    )
    app.state.settings = app_settings
    app.state.probe = probe
    app.state.session_factory = session_factory
    app.state.auth_service = auth_service
    app.state.auth_rate_limiter = InMemoryRateLimiter()
    app.state.blocklist = blocklist
    app.state.intel_identifiers = intel_identifiers
    app.state.security_identifiers = security_identifiers
    app.state.reviewer_authenticator = reviewer_authenticator
    app.state.evidence_signer = load_signer(app_settings)
    app.state.link_analyzer = run_isolated_link_worker
    app.state.decision_cache = InMemoryDecisionCache(
        ttl_seconds=app_settings.decision_cache_ttl_seconds
    )
    app.add_middleware(RequestContextMiddleware)
    install_error_handlers(app)
    app.include_router(api_router, prefix=app_settings.api_v1_prefix)
    dashboard_dir = Path(__file__).parent / "dashboard"
    app.mount("/dashboard", StaticFiles(directory=str(dashboard_dir), html=True), name="dashboard")

    @app.get("/healthz", tags=["ops"], summary="Liveness (no dependencies)")
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "service": "scamstop-api", "version": __version__}

    @app.get("/readyz", tags=["ops"], summary="Readiness (database + redis)")
    async def readyz(request: Request) -> Response:
        active_probe: ReadinessProbe = request.app.state.probe
        checks = await active_probe.check()
        ready = bool(checks) and all(check.ok for check in checks)
        body = {
            "status": "ready" if ready else "not_ready",
            "checks": [{"name": c.name, "ok": c.ok, "detail": c.detail} for c in checks],
        }
        return Response(
            content=json.dumps(body),
            status_code=200 if ready else 503,
            media_type="application/json",
        )

    return app


app = create_app()
