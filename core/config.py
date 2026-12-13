"""Centralized runtime configuration loaded from environment variables."""

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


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


def validate_env() -> dict:
    """Validate required environment configuration without exposing secret values."""
    s = get_settings()
    is_prod = s.env == "production"
    missing: list[str] = []
    warnings: list[str] = []
    has_gemini = bool(os.getenv("GEMINI_API_KEY", "").strip())
    has_openrouter = bool(os.getenv("OPENROUTER_API_KEY", "").strip())
    if not has_gemini and not has_openrouter:
        missing.append("GEMINI_API_KEY or OPENROUTER_API_KEY")
    if is_prod and not (s.api_key or s.rbac_keys):
        missing.append("NETRA_API_KEY or NETRA_RBAC_KEYS (required in production)")
    if not is_prod and not (s.api_key or s.rbac_keys):
        warnings.append("Running in local development mode without RBAC API keys")
    return {
        "ok": len(missing) == 0,
        "env": s.env,
        "providers_configured": [
            p for p, ok in (("gemini", has_gemini), ("openrouter", has_openrouter)) if ok
        ],
        "missing": missing,
        "warnings": warnings,
    }


def require_valid_production_env() -> None:
    """Fail startup in production when authentication credentials are missing."""
    s = get_settings()
    if s.env == "production" and not (s.api_key or s.rbac_keys):
        raise RuntimeError(
            "Refusing to start in production (NETRA_ENV=production) without NETRA_API_KEY or NETRA_RBAC_KEYS."
        )
