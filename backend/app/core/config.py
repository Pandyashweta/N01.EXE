"""Backend configuration for N01 Web Platform."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from pydantic import BaseModel, model_validator


_default_base = Path("/tmp/n01") if os.getenv("VERCEL") else (Path.cwd() / "workspace")


class WebSettings(BaseModel):
    app_name: str = "N01 Web Platform"
    environment: str = os.getenv("N01_ENV", "development")
    jwt_secret: str = os.getenv("N01_JWT_SECRET") or secrets.token_urlsafe(32)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = int(os.getenv("N01_JWT_EXPIRE_MINUTES", "720"))
    cors_origins: list[str] = [
        o.strip()
        for o in os.getenv(
            "N01_CORS_ORIGINS",
            "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173",
        ).split(",")
        if o.strip()
    ]

    database_url: str = os.getenv(
        "N01_DATABASE_URL",
        f"sqlite:///{(_default_base / 'web' / 'n01_web.db').as_posix()}",
    )
    redis_url: str = os.getenv("N01_REDIS_URL", "")
    s3_endpoint: str = os.getenv("N01_S3_ENDPOINT", "")
    s3_access_key: str = os.getenv("N01_S3_ACCESS_KEY", "")
    s3_secret_key: str = os.getenv("N01_S3_SECRET_KEY", "")
    s3_bucket: str = os.getenv("N01_S3_BUCKET", "n01-artifacts")

    workspaces_root: Path = Path(os.getenv("N01_WORKSPACES_ROOT", str(_default_base / "users"))).resolve()
    storage_root: Path = Path(os.getenv("N01_STORAGE_ROOT", str(_default_base / "object_storage"))).resolve()

    max_repos_per_user: int = int(os.getenv("N01_MAX_REPOS_PER_USER", "5"))
    max_concurrent_jobs_per_user: int = int(os.getenv("N01_MAX_CONCURRENT_JOBS_PER_USER", "2"))
    rate_limit_per_minute: int = int(os.getenv("N01_RATE_LIMIT_PER_MIN", "120"))

    @model_validator(mode="after")
    def validate_prod_secrets(self) -> "WebSettings":
        if self.environment.lower() == "production":
            if not os.getenv("N01_JWT_SECRET") or self.jwt_secret == "change-me-in-production":
                raise ValueError("N01_JWT_SECRET must be explicitly set to a strong secret in production.")
        return self


web_settings = WebSettings()
web_settings.workspaces_root.mkdir(parents=True, exist_ok=True)
web_settings.storage_root.mkdir(parents=True, exist_ok=True)
(_default_base / "web").mkdir(parents=True, exist_ok=True)
