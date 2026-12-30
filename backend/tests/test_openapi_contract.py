from __future__ import annotations

import json
from pathlib import Path

from app.core.config import Settings
from app.main import create_app

SNAPSHOT = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def test_openapi_snapshot_matches_app() -> None:
    app = create_app(Settings(environment="test"))
    current = app.openapi()
    committed = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert current == committed, "OpenAPI contract changed; regenerate docs/openapi.json"


def test_contract_is_versioned_and_has_health_and_ready() -> None:
    spec = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert spec["openapi"].startswith("3.")
    assert spec["info"]["version"] == "0.1.0"
    assert {"get"} <= set(spec["paths"]["/healthz"])
    assert {"get"} <= set(spec["paths"]["/readyz"])
    for path in (
        "/api/v1/devices/register",
        "/api/v1/auth/refresh",
        "/api/v1/auth/revoke",
        "/api/v1/devices/me",
        "/api/v1/checks",
        "/api/v1/checks/{decision_id}",
        "/api/v1/intel/blocklist/delta",
        "/api/v1/evidence",
        "/api/v1/evidence/{evidence_id}",
        "/api/v1/evidence/{evidence_id}/analyze",
        "/api/v1/evidence/{evidence_id}/export",
        "/api/v1/audit/verify",
        "/api/v1/analyses/{job_id}",
        "/api/v1/analyses/{job_id}/run",
        "/api/v1/security/me",
        "/api/v1/security/events",
        "/api/v1/security/detections",
        "/api/v1/security/detections/{detection_id}",
        "/api/v1/security/detections/{detection_id}/status",
        "/api/v1/security/integrity",
        "/api/v1/security/devices",
        "/api/v1/security/devices/{device_id}/revoke",
    ):
        assert path in spec["paths"]
    assert spec["components"]["securitySchemes"]["HTTPBearer"]["scheme"] == "bearer"
