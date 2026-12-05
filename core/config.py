"""Centralized runtime configuration loaded from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    api_key: str = os.getenv("NETRA_API_KEY", "").strip()
    cors_origins: tuple[str, ...] = tuple(
        o.strip()
        for o in os.getenv("NETRA_CORS_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",")
        if o.strip()
    )
    max_tokens: int = int(os.getenv("NETRA_MAX_TOKENS", "120000"))
    timeout_seconds: float = float(os.getenv("NETRA_TIMEOUT_SECONDS", "90.0"))
    max_job_workers: int = int(os.getenv("NETRA_MAX_JOB_WORKERS", "2"))


def get_settings() -> Settings:
    """Read current environment settings."""
    return Settings(
        api_key=os.getenv("NETRA_API_KEY", "").strip(),
        cors_origins=tuple(
            o.strip()
            for o in os.getenv("NETRA_CORS_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",")
            if o.strip()
        ),
        max_tokens=int(os.getenv("NETRA_MAX_TOKENS", "120000")),
        timeout_seconds=float(os.getenv("NETRA_TIMEOUT_SECONDS", "90.0")),
        max_job_workers=int(os.getenv("NETRA_MAX_JOB_WORKERS", "2")),
    )
