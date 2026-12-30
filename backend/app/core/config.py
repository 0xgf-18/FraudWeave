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

    app_name: str = "ScamStop API"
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


@lru_cache
def get_settings() -> Settings:
    return Settings()
