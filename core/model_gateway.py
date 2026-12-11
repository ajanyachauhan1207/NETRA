"""Provider-independent Model Gateway supporting OpenRouter (primary) and Gemini fallback."""

import json
import os
import time
from typing import Any, AsyncIterator
import httpx
from pydantic import BaseModel, Field

from core.model_registry import ModelRegistry, ModelRole, ModelSpec, get_model_registry
from core.observability import get_observability
from core.reliability import CircuitBreaker, retry_async
from core.resource_manager import get_resource_manager

_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class GatewayRequest(BaseModel):
    prompt: str
    system_prompt: str = ""
    role: ModelRole = "primary"
    model_id: str | None = None
    max_tokens: int = 2048
    temperature: float = 0.2
    requires_tools: bool = False
    requires_vision: bool = False
    timeout_s: float = 45.0


class GatewayResponse(BaseModel):
    text: str
    model_id: str
    provider: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    fallback_used: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelGateway:
    """Centralized async/streaming Model Gateway with circuit breakers and fallback."""

    def __init__(self, registry: ModelRegistry | None = None) -> None:
        self._registry = registry or get_model_registry()
        self._breakers: dict[str, CircuitBreaker] = {
            "openrouter": CircuitBreaker("openrouter", failure_threshold=3, recovery_timeout_s=20.0),
            "gemini": CircuitBreaker("gemini", failure_threshold=3, recovery_timeout_s=20.0),
        }

    def available_providers(self) -> list[str]:
        providers: list[str] = []
        if os.getenv("OPENROUTER_API_KEY", "").strip():
            providers.append("openrouter")
        if os.getenv("GEMINI_API_KEY", "").strip():
            providers.append("gemini")
        return providers

    def _resolve_chain(self, req: GatewayRequest) -> list[ModelSpec]:
        chain: list[ModelSpec] = []
        avail = self.available_providers()
        preferred = "openrouter" if "openrouter" in avail else ("gemini" if "gemini" in avail else "openrouter")
        if req.model_id:
            for spec in self._registry.list_models():
                if spec.model_id == req.model_id:
                    chain.append(spec)
                    break
        primary = self._registry.select(
            role=req.role,
            provider=preferred,  # type: ignore[arg-type]
            requires_tools=req.requires_tools,
            requires_vision=req.requires_vision,
        )
        if primary and all(s.model_id != primary.model_id for s in chain):
            chain.append(primary)
        fallback = self._registry.select(
            role="fallback",
            provider=preferred,  # type: ignore[arg-type]
        )
        if fallback and all(s.model_id != fallback.model_id for s in chain):
            chain.append(fallback)
        return chain

    async def _call_openrouter(self, spec: ModelSpec, req: GatewayRequest) -> GatewayResponse:
        api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("401 OPENROUTER_API_KEY is not configured")
        messages = []
        if req.system_prompt:
            messages.append({"role": "system", "content": req.system_prompt})
        messages.append({"role": "user", "content": req.prompt})
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": os.getenv("OPENROUTER_SITE_URL", "http://127.0.0.1:8000"),
            "X-Title": "NETRA 2.0",
        }
        payload = {
            "model": spec.model_id,
            "messages": messages,
            "max_tokens": min(req.max_tokens, spec.max_output_tokens),
            "temperature": req.temperature,
        }
        t0 = time.perf_counter()
        async with httpx.AsyncClient(timeout=req.timeout_s) as client:
            resp = await client.post(_OPENROUTER_URL, headers=headers, json=payload)
            if resp.status_code >= 400:
                raise RuntimeError(f"OpenRouter HTTP {resp.status_code}: {resp.text[:240]}")
            data = resp.json()
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        text = str(data["choices"][0]["message"]["content"] or "")
        usage = data.get("usage") or {}
        in_tok = int(usage.get("prompt_tokens") or 0)
        out_tok = int(usage.get("completion_tokens") or 0)
        cost = round((in_tok * spec.input_cost_per_1m + out_tok * spec.output_cost_per_1m) / 1_000_000.0, 6)
        return GatewayResponse(
            text=text,
            model_id=spec.model_id,
            provider="openrouter",
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=ms,
            cost_usd=cost,
        )

    async def _call_gemini(self, spec: ModelSpec, req: GatewayRequest) -> GatewayResponse:
        from google.genai import types
        from core.llm import _client

        t0 = time.perf_counter()
        cfg = types.GenerateContentConfig(
            system_instruction=req.system_prompt or None,
            max_output_tokens=min(req.max_tokens, spec.max_output_tokens),
            temperature=req.temperature,
        )
        resp = await _client.aio.models.generate_content(
            model=spec.model_id,
            contents=req.prompt,
            config=cfg,
        )
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        usage = getattr(resp, "usage_metadata", None)
        in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
        out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
        cost = round((in_tok * spec.input_cost_per_1m + out_tok * spec.output_cost_per_1m) / 1_000_000.0, 6)
        return GatewayResponse(
            text=resp.text or "",
            model_id=spec.model_id,
            provider="gemini",
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=ms,
            cost_usd=cost,
        )

    async def agenerate(
        self,
        req: GatewayRequest,
        *,
        deadline_monotonic: float | None = None,
    ) -> GatewayResponse:
        chain = self._resolve_chain(req)
        if not chain:
            raise RuntimeError("No enabled models available in ModelRegistry")

        obs = get_observability()
        res_mgr = get_resource_manager()
        last_err: Exception | None = None
        for idx, spec in enumerate(chain):
            breaker = self._breakers.get(spec.provider)

            async def _invoke() -> GatewayResponse:
                async with res_mgr.acquire(timeout_s=req.timeout_s):
                    if spec.provider == "openrouter":
                        return await self._call_openrouter(spec, req)
                    return await self._call_gemini(spec, req)

            try:
                res = await retry_async(
                    _invoke,
                    deadline_monotonic=deadline_monotonic,
                    max_attempts=2,
                    breaker=breaker,
                )
                res.fallback_used = idx > 0
                res_mgr.record_success(res.latency_ms, res.cost_usd)
                obs.record_model_call(
                    model_id=res.model_id,
                    latency_ms=res.latency_ms,
                    input_tokens=res.input_tokens,
                    output_tokens=res.output_tokens,
                    cost_usd=res.cost_usd,
                    failed=False,
                )
                return res
            except Exception as exc:
                last_err = exc
                if "429" in str(exc) or "rate" in str(exc).lower():
                    res_mgr.record_rate_limit()
                obs.record_model_call(
                    model_id=spec.model_id,
                    latency_ms=0.0,
                    input_tokens=0,
                    output_tokens=0,
                    cost_usd=0.0,
                    failed=True,
                )
        raise RuntimeError(f"ModelGateway exhausted fallbacks: {last_err}")

    async def astream(self, req: GatewayRequest) -> AsyncIterator[str]:
        """Yield incremental text deltas from OpenRouter SSE or Gemini fallback."""
        chain = self._resolve_chain(req)
        if not chain:
            raise RuntimeError("No enabled models available in ModelRegistry")
        spec = chain[0]
        if spec.provider == "openrouter":
            api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
            if not api_key:
                raise RuntimeError("401 OPENROUTER_API_KEY is not configured")
            messages = []
            if req.system_prompt:
                messages.append({"role": "system", "content": req.system_prompt})
            messages.append({"role": "user", "content": req.prompt})
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": os.getenv("OPENROUTER_SITE_URL", "http://127.0.0.1:8000"),
                "X-Title": "NETRA 2.0",
            }
            payload = {"model": spec.model_id, "messages": messages, "stream": True, "temperature": req.temperature}
            async with httpx.AsyncClient(timeout=req.timeout_s) as client:
                async with client.stream("POST", _OPENROUTER_URL, headers=headers, json=payload) as resp:
                    if resp.status_code >= 400:
                        raise RuntimeError(f"OpenRouter stream HTTP {resp.status_code}")
                    async for line in resp.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        raw = line[6:].strip()
                        if raw == "[DONE]":
                            break
                        try:
                            chunk = json.loads(raw)
                            delta = chunk["choices"][0]["delta"].get("content")
                            if delta:
                                yield str(delta)
                        except Exception:
                            continue
            return

        from core.llm import agenerate_stream

        prompt = f"{req.system_prompt}\n\n{req.prompt}".strip() if req.system_prompt else req.prompt
        async for delta in agenerate_stream(prompt, tier="fast" if req.role == "fallback" else "balanced"):
            yield delta

    def health_status(self) -> dict[str, Any]:
        return {
            "available_providers": self.available_providers(),
            "circuit_breakers": {k: b.status() for k, b in self._breakers.items()},
            "models": [m.model_dump() for m in self._registry.list_models()],
        }


_DEFAULT_GATEWAY = ModelGateway()


def get_model_gateway() -> ModelGateway:
    """Return the process-wide ModelGateway singleton."""
    return _DEFAULT_GATEWAY
