"""Base agent: plan, call tools, observe, repeat. Every run is logged."""

import time
from dataclasses import dataclass, field
from typing import Callable

from google.genai import types

from core.llm import generate
from core.policies import approval_reason, create_approval, requires_approval
from core.trace import emit_progress, log_run, prompt_hash

_ERROR_PREFIXES = (
    "Tool error",
    "Unknown tool",
    "Search error",
    "Search failed",
    "Fetch error",
    "Error:",
)


@dataclass
class Step:
    kind: str  # tool_call | tool_result | final
    name: str
    data: str


@dataclass
class AgentResult:
    answer: str
    steps: list[Step] = field(default_factory=list)
    seconds: float = 0.0
    tokens: int = 0
    tool_errors: int = 0
    status: str = "completed"
    approval_id: str | None = None


def _is_error(out: str) -> bool:
    if out.startswith(_ERROR_PREFIXES):
        return True
    return out.startswith("exit=") and not out.startswith("exit=0")


class BaseAgent:
    name = "base"
    system_prompt = "You are a helpful agent."
    max_steps = 8
    max_tokens = 120_000
    timeout_seconds = 90.0

    def __init__(self, tools: list[Callable] | None = None):
        self.tools = {t.__name__: t for t in (tools or [])}
        self.last_result = None

    def _call_tool(self, name: str, args: dict) -> str:
        if name not in self.tools:
            return f"Unknown tool: {name}"
        try:
            return str(self.tools[name](**args))
        except Exception as e:
            return f"Tool error: {e}"

    def _finish(
        self,
        task,
        answer,
        steps,
        start,
        tokens,
        errors,
        status: str = "completed",
        approval_id: str | None = None,
        tier: str = "balanced",
    ):
        result = AgentResult(
            answer=answer,
            steps=steps,
            seconds=time.time() - start,
            tokens=tokens,
            tool_errors=errors,
            status=status,
            approval_id=approval_id,
        )
        self.last_result = result
        log_run(
            self.name,
            task,
            result,
            tier=tier,
            prompt_ver=prompt_hash(self.system_prompt),
        )
        try:
            from cie import get_cie_metrics

            get_cie_metrics().record_execution(
                agent_id=self.name,
                input_tokens=max(0, tokens // 2),
                output_tokens=max(0, tokens - (tokens // 2)),
                latency_ms=result.seconds * 1000.0,
                completed=(status == "completed" and not answer.startswith("Stopped:")),
                rework=(errors > 0),
                tier=tier,
            )
        except Exception:
            pass
        return result

    def run(
        self,
        task: str,
        require_approval: bool = False,
        approval_callback: Callable[[str, dict, str], bool] | None = None,
        tier: str = "balanced",
    ) -> AgentResult:
        start = time.time()
        steps: list[Step] = []
        tokens = errors = 0
        style_note = (
            ""
            if "[Response depth: detailed" in task
            else "\n\nOutput style: Keep your final answer simple, clear, and direct in plain language. "
            "Use short sentences or brief bullets, avoid verbose tool-by-tool logs, and give only the essential result."
        )
        config = types.GenerateContentConfig(
            system_instruction=self.system_prompt + style_note,
            tools=list(self.tools.values()) or None,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=True
            ),
        )
        contents = [types.Content(role="user", parts=[types.Part(text=task)])]

        for _ in range(self.max_steps):
            if time.time() - start >= self.timeout_seconds:
                return self._finish(
                    task,
                    "Stopped: timeout exceeded.",
                    steps,
                    start,
                    tokens,
                    errors,
                )
            if tokens >= self.max_tokens:
                return self._finish(
                    task,
                    "Stopped: token budget exceeded.",
                    steps,
                    start,
                    tokens,
                    errors,
                )
            resp = generate(contents, config, tier=tier)
            usage = getattr(resp, "usage_metadata", None)
            tokens += int(getattr(usage, "total_token_count", 0) or 0)
            calls = resp.function_calls
            if not calls:
                text = resp.text or ""
                steps.append(Step("final", self.name, text))
                return self._finish(task, text, steps, start, tokens, errors, tier=tier)

            contents.append(resp.candidates[0].content)
            parts = []
            for call in calls:
                args = dict(call.args or {})
                steps.append(Step("tool_call", call.name, str(args)))
                emit_progress("tool_call", {"agent": self.name, "tool": call.name})
                if requires_approval(call.name):
                    reason = approval_reason(call.name)
                    if approval_callback is not None:
                        if not approval_callback(call.name, args, reason):
                            out = f"Tool error: denied by approval policy ({call.name})"
                            errors += 1
                            steps.append(Step("tool_result", call.name, out))
                            parts.append(
                                types.Part.from_function_response(
                                    name=call.name, response={"result": out}
                                )
                            )
                            continue
                    elif require_approval:
                        rec = create_approval(self.name, call.name, args, task)
                        msg = (
                            f"Approval required ({rec.approval_id}) before calling "
                            f"{call.name}: {rec.reason}"
                        )
                        steps.append(Step("final", self.name, msg))
                        return self._finish(
                            task,
                            msg,
                            steps,
                            start,
                            tokens,
                            errors,
                            status="awaiting_approval",
                            approval_id=rec.approval_id,
                        )
                out = self._call_tool(call.name, args)
                err = _is_error(out)
                errors += err
                emit_progress("tool_result", {"agent": self.name, "tool": call.name, "error": bool(err)})
                steps.append(Step("tool_result", call.name, out[:12000]))
                parts.append(
                    types.Part.from_function_response(
                        name=call.name, response={"result": out}
                    )
                )
            contents.append(types.Content(role="user", parts=parts))

        return self._finish(
            task, "Stopped: max steps reached.", steps, start, tokens, errors
        )

    async def arun(
        self,
        task: str,
        require_approval: bool = False,
        approval_callback: Callable[[str, dict, str], bool] | None = None,
        tier: str = "balanced",
    ) -> AgentResult:
        """Async wrapper running BaseAgent without blocking the asyncio event loop."""
        import asyncio

        return await asyncio.to_thread(
            self.run,
            task,
            require_approval=require_approval,
            approval_callback=approval_callback,
            tier=tier,
        )
