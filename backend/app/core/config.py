"""Typed settings loaded from environment; no secrets in source."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SCAMSTOP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "FraudWeave API"
    environment: Literal["dev", "test", "staging", "production"] = "dev"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    database_url: str = "postgresql+asyncpg://scamstop:scamstop_dev_only@localhost:5432/scamstop"
    redis_url: str = "redis://localhost:6379/0"
    hmac_active_version: str = "v1"
    hmac_keys: str = ""  # JSON map: {"v1": "<base64 32-byte key>"}
    jwt_secret: str = ""  # empty = ephemeral dev key; required outside dev/test
    access_ttl_seconds: int = 900
    refresh_ttl_seconds: int = 2_592_000
    auth_rate_limit: int = 20
    auth_rate_window_seconds: int = 60
    blocklist_data_path: str = "data/seed_intel.json"
    decision_cache_ttl_seconds: int = 300
    evidence_dir: str = "data/evidence"
    evidence_max_upload_bytes: int = 5 * 1024 * 1024
    evidence_worker_timeout_seconds: float = 10.0
    evidence_signing_key: str = ""  # base64 Ed25519 seed; empty = ephemeral dev/test key
    reviewer_keys: str = ""  # JSON map {"reviewer-id": "<24+ char secret>"}
    reviewer_totp_secrets: str = ""  # JSON map {"reviewer-id": "<base64 >=20-byte TOTP secret>"}
    deep_job_timeout_seconds: float = 8.0
    deep_link_timeout_seconds: float = 5.0
    deep_host_allowlist: str = ""  # comma-separated suffixes; empty = public internet


@lru_cache
def get_settings() -> Settings:
    return Settings()
