import os
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CAMPUS_",
        env_file=Path(__file__).resolve().parents[3] / ".env",
        extra="ignore",
    )
    deployment: Literal["local", "cloud"] = "local"
    database_url: str = Field(default="sqlite:///./campustwin.db", repr=False)
    migration_database_url: str | None = Field(default=None, repr=False)
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    demo_seed: int = 25
    log_level: str = "INFO"
    admin_username: str = "demo-admin"
    admin_password: SecretStr = SecretStr("")
    session_secret: SecretStr = SecretStr("")
    session_minutes: int = Field(default=30, ge=1, le=60)
    login_limit: int = Field(default=5, ge=1, le=10000)
    write_limit: int = Field(default=60, ge=1, le=10000)
    reset_limit: int = Field(default=3, ge=1, le=10000)
    read_limit: int = Field(default=120, ge=1, le=20000)
    telemetry_limit: int = Field(default=10000, ge=306, le=50000)
    operation_limit: int = Field(default=1000, ge=1, le=5000)
    history_limit: int = Field(default=200, ge=1, le=1000)
    simulation_lease_seconds: int = Field(default=120, ge=15, le=300)
    stream_limit: int = Field(default=8, ge=1, le=20)

    @property
    def cloud(self) -> bool:
        # Render must never silently fall back to local SQLite if a flag was omitted.
        return self.deployment == "cloud" or os.environ.get("RENDER", "").lower() == "true"

    @property
    def migration_url(self) -> str:
        return self.migration_database_url or self.database_url

    def validate_runtime(self) -> None:
        """Fail with fixed, secret-free messages before any cloud connection is made."""
        if not self.cloud:
            return
        if not self.migration_database_url:
            raise RuntimeError("Cloud configuration requires CAMPUS_MIGRATION_DATABASE_URL")
        endpoints = []
        for name, value in (
            ("CAMPUS_DATABASE_URL", self.database_url),
            ("CAMPUS_MIGRATION_DATABASE_URL", self.migration_database_url),
        ):
            try:
                parsed = make_url(value)
                host = parsed.host or ""
                valid = (
                    parsed.drivername in {"postgres", "postgresql", "postgresql+psycopg"}
                    and host.endswith(".neon.tech")
                    and parsed.query.get("sslmode") in {"require", "verify-full"}
                    and bool(parsed.database and parsed.username and parsed.password)
                )
            except Exception:
                valid = False
            if not valid:
                raise RuntimeError(f"{name} requires a complete Neon PostgreSQL TLS URL")
            endpoints.append((host.replace("-pooler.", "."), parsed.database, parsed.port))
        if "-pooler." not in (make_url(self.database_url).host or ""):
            raise RuntimeError("Cloud runtime requires a Neon pooled connection")
        if "-pooler." in (make_url(self.migration_database_url).host or ""):
            raise RuntimeError("Cloud migrations require a Neon direct connection")
        if endpoints[0] != endpoints[1]:
            raise RuntimeError("Runtime and migration URLs must target the same Neon database")
        if not self.cors_origins:
            raise RuntimeError("Cloud configuration requires an exact HTTPS CORS origin")
        for origin in self.cors_origins:
            parsed_origin = urlsplit(origin)
            if (
                parsed_origin.scheme != "https"
                or not parsed_origin.hostname
                or not parsed_origin.hostname.endswith(".pages.dev")
                or parsed_origin.netloc != parsed_origin.hostname
                or parsed_origin.path
                or parsed_origin.query
                or parsed_origin.fragment
                or "*" in origin
            ):
                raise RuntimeError("Cloud CORS origins must be exact HTTPS Pages origins")
        if not self.admin_username or len(self.admin_username) > 64:
            raise RuntimeError("CAMPUS_ADMIN_USERNAME must contain 1 to 64 characters")
        if len(self.admin_password.get_secret_value()) < 20:
            raise RuntimeError("CAMPUS_ADMIN_PASSWORD requires 20+ characters in cloud mode")
        if len(self.session_secret.get_secret_value()) < 32:
            raise RuntimeError("CAMPUS_SESSION_SECRET requires 32+ characters in cloud mode")


@lru_cache
def get_settings() -> Settings:
    return Settings()
