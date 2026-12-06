"""Centralized runtime configuration loaded from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    env: str = os.getenv("NETRA_ENV", "development").strip().lower()
    api_key: str = os.getenv("NETRA_API_KEY", "").strip()
    rbac_keys: str = os.getenv("NETRA_RBAC_KEYS", "").strip()
    webhook_secret: str = os.getenv("NETRA_WEBHOOK_SECRET", "").strip()
    cors_origins: tuple[str, ...] = tuple(
        o.strip()
        for o in os.getenv("NETRA_CORS_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",")
        if o.strip()
    )
    max_tokens: int = int(os.getenv("NETRA_MAX_TOKENS", "120000"))
    timeout_seconds: float = float(os.getenv("NETRA_TIMEOUT_SECONDS", "90.0"))
    max_job_workers: int = int(os.getenv("NETRA_MAX_JOB_WORKERS", "2"))
    rate_limit_per_min: int = int(os.getenv("NETRA_RATE_LIMIT_PER_MIN", "0"))
    docker_sandbox: bool = os.getenv("NETRA_DOCKER_SANDBOX", "").strip().lower() in ("1", "true", "yes")
    sandbox_image: str = os.getenv("NETRA_SANDBOX_IMAGE", "python:3.12-slim").strip()
    database_url: str = os.getenv("NETRA_DATABASE_URL", "").strip()
    qdrant_url: str = os.getenv("NETRA_QDRANT_URL", "").strip()
    qdrant_collection: str = os.getenv("NETRA_QDRANT_COLLECTION", "netra_memory").strip()
    embedding_model: str = os.getenv("NETRA_EMBEDDING_MODEL", "all-MiniLM-L6-v2").strip()


def get_settings() -> Settings:
    """Read current environment settings."""
    return Settings(
        env=os.getenv("NETRA_ENV", "development").strip().lower(),
        api_key=os.getenv("NETRA_API_KEY", "").strip(),
        rbac_keys=os.getenv("NETRA_RBAC_KEYS", "").strip(),
        webhook_secret=os.getenv("NETRA_WEBHOOK_SECRET", "").strip(),
        cors_origins=tuple(
            o.strip()
            for o in os.getenv("NETRA_CORS_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",")
            if o.strip()
        ),
        max_tokens=int(os.getenv("NETRA_MAX_TOKENS", "120000")),
        timeout_seconds=float(os.getenv("NETRA_TIMEOUT_SECONDS", "90.0")),
        max_job_workers=int(os.getenv("NETRA_MAX_JOB_WORKERS", "2")),
        rate_limit_per_min=int(os.getenv("NETRA_RATE_LIMIT_PER_MIN", "0")),
        docker_sandbox=os.getenv("NETRA_DOCKER_SANDBOX", "").strip().lower() in ("1", "true", "yes"),
        sandbox_image=os.getenv("NETRA_SANDBOX_IMAGE", "python:3.12-slim").strip(),
        database_url=os.getenv("NETRA_DATABASE_URL", "").strip(),
        qdrant_url=os.getenv("NETRA_QDRANT_URL", "").strip(),
        qdrant_collection=os.getenv("NETRA_QDRANT_COLLECTION", "netra_memory").strip(),
        embedding_model=os.getenv("NETRA_EMBEDDING_MODEL", "all-MiniLM-L6-v2").strip(),
    )
