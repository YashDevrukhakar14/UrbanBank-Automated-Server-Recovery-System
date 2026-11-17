"""Application configuration, loaded from environment variables only."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_SECRET = "insecure-development-secret-change-me-0000"  # noqa: S105 - rejected outside dev


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", case_sensitive=False)

    app_name: str = "UrbanBank"
    app_version: str = "2.0.0"
    app_env: Literal["development", "test", "staging", "production"] = "development"

    database_url: str = "sqlite+aiosqlite:///./urbanbank-dev.db"
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_echo: bool = False

    secret_key: str = INSECURE_DEFAULT_SECRET
    access_token_ttl_minutes: int = Field(default=60, ge=5, le=24 * 60)
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    login_rate_limit_per_minute: int = Field(default=10, ge=1)
    bcrypt_rounds: int = Field(default=12, ge=4, le=16)

    log_level: str = "INFO"
    log_json: bool = True

    # Monitoring worker
    monitor_interval_seconds: float = Field(default=5.0, gt=0)
    recovery_poll_seconds: float = Field(default=1.0, gt=0)
    sim_time_scale: float = Field(default=1.0, ge=0)
    worker_metrics_port: int = 9100
    raw_retention_days: int = Field(default=3, ge=1)
    hourly_retention_days: int = Field(default=90, ge=1)
    audit_retention_days: int = Field(default=365, ge=30)

    # Recovery adapter: "simulation" is the only adapter enabled by default.
    recovery_adapter: Literal["simulation", "allowlisted_http"] = "simulation"
    recovery_http_allowlist: str = ""  # comma-separated action names
    recovery_http_base_url: str = ""

    # Seed
    demo_user_password: str = ""
    seed_history_days: int = Field(default=14, ge=0, le=90)

    @field_validator("log_level")
    @classmethod
    def _upper(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def _production_guards(self) -> Settings:
        if self.app_env in {"staging", "production"}:
            if self.secret_key == INSECURE_DEFAULT_SECRET or len(self.secret_key) < 32:
                raise ValueError("SECRET_KEY must be set to a random value of at least 32 characters")
            if self.database_url.startswith("sqlite"):
                raise ValueError("SQLite is only supported for development and tests")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def http_allowlist(self) -> set[str]:
        return {a.strip() for a in self.recovery_http_allowlist.split(",") if a.strip()}

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
