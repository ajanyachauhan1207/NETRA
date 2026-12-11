"""Centralized provider-independent Model Registry for NETRA 2.0."""

import os
import threading
from typing import Literal
from pydantic import BaseModel, Field

ProviderName = Literal["openrouter", "gemini"]
ModelRole = Literal["primary", "fallback", "specialist"]


class ModelSpec(BaseModel):
    """Metadata and capability descriptor for a registered LLM."""

    model_id: str
    provider: ProviderName
    role: ModelRole
    context_window: int = 128_000
    max_output_tokens: int = 16_384
    supports_streaming: bool = True
    supports_tools: bool = True
    supports_vision: bool = False
    supports_structured_output: bool = True
    input_cost_per_1m: float = 0.0
    output_cost_per_1m: float = 0.0
    enabled: bool = True
    notes: str = ""


class ModelRegistry:
    """Thread-safe configurable registry of models across providers."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._models: dict[str, ModelSpec] = {}
        self._load_defaults()

    def _load_defaults(self) -> None:
        primary_or = os.getenv("NETRA_PRIMARY_MODEL", "google/gemini-2.5-flash")
        fallback_or = os.getenv("NETRA_FALLBACK_MODEL", "openai/gpt-4o-mini")
        spec_or = os.getenv("NETRA_SPECIALIST_MODEL", "anthropic/claude-3.7-sonnet")

        defaults = [
            ModelSpec(
                model_id=primary_or,
                provider="openrouter",
                role="primary",
                context_window=1_000_000,
                max_output_tokens=32_768,
                supports_tools=True,
                supports_vision=True,
                input_cost_per_1m=0.15,
                output_cost_per_1m=0.60,
                notes="Initial OpenRouter primary model (configurable via NETRA_PRIMARY_MODEL)",
            ),
            ModelSpec(
                model_id=fallback_or,
                provider="openrouter",
                role="fallback",
                context_window=128_000,
                max_output_tokens=16_384,
                supports_tools=True,
                supports_vision=True,
                input_cost_per_1m=0.15,
                output_cost_per_1m=0.60,
                notes="Initial OpenRouter fallback model (configurable via NETRA_FALLBACK_MODEL)",
            ),
            ModelSpec(
                model_id=spec_or,
                provider="openrouter",
                role="specialist",
                context_window=200_000,
                max_output_tokens=32_768,
                supports_tools=True,
                supports_vision=True,
                input_cost_per_1m=3.00,
                output_cost_per_1m=15.00,
                notes="Optional OpenRouter specialist model for high-complexity coding/reasoning",
            ),
            ModelSpec(
                model_id="gemini-3.6-flash",
                provider="gemini",
                role="primary",
                context_window=1_048_576,
                max_output_tokens=65_536,
                supports_tools=True,
                supports_vision=True,
                notes="Validated Gemini balanced model when GEMINI_API_KEY is active",
            ),
            ModelSpec(
                model_id="gemini-3.5-flash-lite",
                provider="gemini",
                role="fallback",
                context_window=1_048_576,
                max_output_tokens=65_536,
                supports_tools=True,
                supports_vision=True,
                notes="Validated Gemini lightweight/fallback model",
            ),
            ModelSpec(
                model_id="gemini-3.8-flash",
                provider="gemini",
                role="specialist",
                context_window=1_048_576,
                max_output_tokens=65_536,
                supports_tools=True,
                supports_vision=True,
                input_cost_per_1m=0.75,
                output_cost_per_1m=3.75,
                notes="Validated Gemini specialist model for long-horizon coding",
            ),
        ]
        for spec in defaults:
            self._models[f"{spec.provider}:{spec.model_id}"] = spec

    def register(self, spec: ModelSpec) -> None:
        with self._lock:
            self._models[f"{spec.provider}:{spec.model_id}"] = spec

    def list_models(self, provider: ProviderName | None = None) -> list[ModelSpec]:
        with self._lock:
            items = list(self._models.values())
            if provider:
                items = [m for m in items if m.provider == provider]
            return [m.model_copy() for m in items]

    def select(
        self,
        *,
        role: ModelRole = "primary",
        provider: ProviderName | None = None,
        requires_tools: bool = False,
        requires_vision: bool = False,
    ) -> ModelSpec | None:
        with self._lock:
            candidates = [
                m
                for m in self._models.values()
                if m.enabled
                and (provider is None or m.provider == provider)
                and (not requires_tools or m.supports_tools)
                and (not requires_vision or m.supports_vision)
            ]
            for m in candidates:
                if m.role == role:
                    return m.model_copy()
            return candidates[0].model_copy() if candidates else None


_DEFAULT_REGISTRY = ModelRegistry()


def get_model_registry() -> ModelRegistry:
    """Return the centralized ModelRegistry singleton."""
    return _DEFAULT_REGISTRY
