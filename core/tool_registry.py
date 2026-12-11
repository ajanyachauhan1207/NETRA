"""Module 6: Centralized Tool Registry with strict schemas, permissions, deadlines, and audit logs."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
import threading
import time
from typing import Any, Callable, Literal
from pydantic import BaseModel, ValidationError

from core.policies import requires_approval
from core.rbac import record_audit

RiskTier = Literal["read_only", "workspace_write", "sandboxed_exec", "external_network", "destructive"]


class ToolSpec(BaseModel):
    name: str
    description: str
    risk_tier: RiskTier = "read_only"
    timeout_s: float = 20.0
    max_output_chars: int = 12_000
    requires_approval: bool = False


class ToolExecutionResult(BaseModel):
    tool: str
    ok: bool
    output: str
    latency_ms: float
    error: str = ""


class ToolRegistry:
    """Centralized schema-validated, permission-checked, deadline-bounded ToolRegistry."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._specs: dict[str, ToolSpec] = {}
        self._handlers: dict[str, Callable[..., Any]] = {}
        self._schemas: dict[str, type[BaseModel]] = {}
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="netra-tool")

    def register(
        self,
        *,
        name: str,
        handler: Callable[..., Any],
        schema: type[BaseModel],
        description: str,
        risk_tier: RiskTier = "read_only",
        timeout_s: float = 20.0,
        max_output_chars: int = 12_000,
    ) -> None:
        with self._lock:
            self._specs[name] = ToolSpec(
                name=name,
                description=description,
                risk_tier=risk_tier,
                timeout_s=timeout_s,
                max_output_chars=max_output_chars,
                requires_approval=requires_approval(name) or risk_tier == "destructive",
            )
            self._handlers[name] = handler
            self._schemas[name] = schema

    def list_tools(self) -> list[dict[str, Any]]:
        with self._lock:
            return [s.model_dump() for s in self._specs.values()]

    def execute(
        self,
        name: str,
        args: dict[str, Any],
        *,
        actor: str = "agent",
        role: str = "runner",
        approved: bool = False,
    ) -> ToolExecutionResult:
        t0 = time.perf_counter()
        with self._lock:
            spec = self._specs.get(name)
            handler = self._handlers.get(name)
            schema = self._schemas.get(name)
        if spec is None or handler is None or schema is None:
            return ToolExecutionResult(tool=name, ok=False, output="", latency_ms=0.0, error=f"Unknown tool: {name}")

        if spec.requires_approval and not approved:
            record_audit(actor, role, f"tool_blocked:{name}", "approval_required")
            return ToolExecutionResult(tool=name, ok=False, output="", latency_ms=0.0, error=f"Authorization required for {name}")

        try:
            validated = schema(**(args or {}))
        except ValidationError as exc:
            return ToolExecutionResult(tool=name, ok=False, output="", latency_ms=0.0, error=f"Schema validation failed: {exc}")

        fut = self._pool.submit(handler, **validated.model_dump())
        try:
            raw = str(fut.result(timeout=spec.timeout_s))
            clipped = raw[: spec.max_output_chars]
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            record_audit(actor, role, f"tool_exec:{name}", f"ok:{ms}ms")
            return ToolExecutionResult(tool=name, ok=True, output=clipped, latency_ms=ms)
        except FutureTimeout:
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            record_audit(actor, role, f"tool_timeout:{name}", f"{spec.timeout_s}s")
            return ToolExecutionResult(tool=name, ok=False, output="", latency_ms=ms, error=f"Tool timed out after {spec.timeout_s}s")
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            record_audit(actor, role, f"tool_error:{name}", str(exc)[:120])
            return ToolExecutionResult(tool=name, ok=False, output="", latency_ms=ms, error=str(exc))


class _QueryArgs(BaseModel):
    query: str


class _PathArgs(BaseModel):
    path: str


class _WriteArgs(BaseModel):
    path: str
    content: str


class _PyArgs(BaseModel):
    code: str


def build_default_tool_registry() -> ToolRegistry:
    from core import tools

    reg = ToolRegistry()
    reg.register(name="web_search", handler=tools.web_search, schema=_QueryArgs, description="Search public web", risk_tier="external_network", timeout_s=15.0)
    reg.register(name="read_file", handler=tools.read_file, schema=_PathArgs, description="Read workspace file", risk_tier="read_only", timeout_s=5.0)
    reg.register(name="write_file", handler=tools.write_file, schema=_WriteArgs, description="Write workspace file", risk_tier="workspace_write", timeout_s=5.0)
    reg.register(name="run_python", handler=tools.run_python, schema=_PyArgs, description="Execute Python in isolated workspace/Docker", risk_tier="sandboxed_exec", timeout_s=25.0)
    return reg


_DEFAULT_TOOL_REGISTRY = build_default_tool_registry()


def get_tool_registry() -> ToolRegistry:
    return _DEFAULT_TOOL_REGISTRY
