import asyncio
import os
import random
import re
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types

from core.telemetry import record_latency, record_retry, record_tokens

load_dotenv()
_client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(timeout=45_000),
)
MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
TIERS = {
    "balanced": MODELS,
    "fast": list(reversed(MODELS)),
    "pro": ["gemini-3.5-pro", *MODELS],
}

_TRANSIENT_MARKERS = (
    "429",
    "500",
    "502",
    "503",
    "504",
    "rate",
    "quota",
    "resource_exhausted",
    "timeout",
    "timed out",
    "unavailable",
    "connection",
    "reset",
)


def _is_transient(err: Exception) -> bool:
    msg = str(err).lower()
    return any(m in msg for m in _TRANSIENT_MARKERS)


def _retry_delay(err: Exception, attempt: int) -> float:
    msg = str(err)
    m = re.search(r"retry(?:\s+after|\s+in)?\s*[:=]?\s*(\d+(?:\.\d+)?)\s*s?", msg, re.I)
    if m:
        return min(6.0, max(0.2, float(m.group(1))))
    return min(3.0, 0.35 * (attempt + 1) + random.uniform(0.0, 0.15))


def _record_usage(obj, model: str) -> None:
    meta = getattr(obj, "usage_metadata", None)
    if meta is None:
        return
    p_tok = getattr(meta, "prompt_token_count", 0) or 0
    c_tok = getattr(meta, "candidates_token_count", 0) or 0
    if p_tok or c_tok:
        record_tokens(p_tok, c_tok, model=model)


def generate(contents, config=None, tier: str = "balanced"):
    """Call Gemini with bounded transient-only retry, rate-limit backoff, and model fallback."""
    last = None
    t_start = time.perf_counter()
    for model in TIERS.get(tier, MODELS):
        for attempt in range(2):
            try:
                resp = _client.models.generate_content(
                    model=model, contents=contents, config=config
                )
                record_latency("gemini_api_ms", (time.perf_counter() - t_start) * 1000.0)
                _record_usage(resp, model)
                return resp
            except Exception as e:
                last = e
                if not _is_transient(e):
                    break
                if attempt == 0:
                    record_retry()
                    time.sleep(_retry_delay(e, attempt))
    raise RuntimeError(f"LLM failed: {last}")


async def agenerate(contents, config=None, tier: str = "balanced"):
    """Async Gemini generation with bounded transient-only retry and model fallback."""
    last = None
    t_start = time.perf_counter()
    for model in TIERS.get(tier, MODELS):
        for attempt in range(2):
            try:
                resp = await _client.aio.models.generate_content(
                    model=model, contents=contents, config=config
                )
                record_latency("gemini_api_ms", (time.perf_counter() - t_start) * 1000.0)
                _record_usage(resp, model)
                return resp
            except Exception as e:
                last = e
                if not _is_transient(e):
                    break
                if attempt == 0:
                    record_retry()
                    await asyncio.sleep(_retry_delay(e, attempt))
    raise RuntimeError(f"LLM failed: {last}")


def generate_stream(contents, config=None, tier: str = "balanced"):
    """Yield text chunks from Gemini streaming API with TTFT telemetry and safe fallback."""
    last = None
    t_start = time.perf_counter()
    for model in TIERS.get(tier, MODELS):
        yielded = False
        last_chunk = None
        try:
            stream = _client.models.generate_content_stream(
                model=model, contents=contents, config=config
            )
            for chunk in stream:
                last_chunk = chunk
                txt = getattr(chunk, "text", None)
                if txt:
                    if not yielded:
                        record_latency("ttft_ms", (time.perf_counter() - t_start) * 1000.0)
                        yielded = True
                    yield txt
            if yielded:
                record_latency("gemini_api_ms", (time.perf_counter() - t_start) * 1000.0)
                _record_usage(last_chunk, model)
                return
        except Exception as e:
            last = e
            if yielded:
                record_latency("gemini_api_ms", (time.perf_counter() - t_start) * 1000.0)
                _record_usage(last_chunk, model)
                return
            if _is_transient(e):
                record_retry()
    raise RuntimeError(f"LLM stream failed: {last}")


async def agenerate_stream(contents, config=None, tier: str = "balanced"):
    """Async generator yielding text chunks from Gemini streaming API."""
    last = None
    t_start = time.perf_counter()
    for model in TIERS.get(tier, MODELS):
        yielded = False
        last_chunk = None
        try:
            stream = await _client.aio.models.generate_content_stream(
                model=model, contents=contents, config=config
            )
            async for chunk in stream:
                last_chunk = chunk
                txt = getattr(chunk, "text", None)
                if txt:
                    if not yielded:
                        record_latency("ttft_ms", (time.perf_counter() - t_start) * 1000.0)
                        yielded = True
                    yield txt
            if yielded:
                record_latency("gemini_api_ms", (time.perf_counter() - t_start) * 1000.0)
                _record_usage(last_chunk, model)
                return
        except Exception as e:
            last = e
            if yielded:
                record_latency("gemini_api_ms", (time.perf_counter() - t_start) * 1000.0)
                _record_usage(last_chunk, model)
                return
            if _is_transient(e):
                record_retry()
    raise RuntimeError(f"LLM stream failed: {last}")


def ask(prompt: str, tier: str = "balanced") -> str:
    try:
        return generate(prompt, tier=tier).text or ""
    except Exception as e:
        return f"LLM error: {e}"


async def aask(prompt: str, tier: str = "balanced") -> str:
    try:
        resp = await agenerate(prompt, tier=tier)
        return resp.text or ""
    except Exception as e:
        return f"LLM error: {e}"
